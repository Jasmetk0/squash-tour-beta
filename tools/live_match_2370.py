"""Private #2370 diagnostic only. No application imports this module.

One caller, up to four clean interpreters, one outstanding match per pipe.
No pickle, inherited server, database handle, roster, checkpoint or result cache.
"""
import json
import os
import subprocess
import sys
import threading
import time
import zlib
from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress
from hashlib import sha256
from types import SimpleNamespace

from beta_engine.core import DeterministicRng
from beta_engine.core.types import SeedScope
from beta_engine.domain.matches import MatchContext, MatchEngine
from beta_engine.domain.matches.health import EffectiveMatchHealthSnapshot
from beta_engine.domain.matches.models import MatchResult
from beta_engine.experiment_gen2.native_encoding import active_writer, configured_writer

MAX_INPUT = 64 * 1024
MAX_REPLY = 8 * 1024 * 1024
# Allow bounded zlib framing overhead without relaxing the decoded limit.
MAX_WIRE_REPLY = MAX_REPLY + 64 * 1024
REPLY_CODECS = ("raw", "zlib1")
_LIMIT = threading.Lock()


def pack(binding, context, seed, anchor, health):
    return json.dumps([binding, context.model_dump_json(), seed, anchor, health.model_dump_json()],
                      ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()


def simulate(request):
    _, context, seed, anchor, health = json.loads(request)
    ctx = MatchContext.model_validate_json(context, strict=True)
    state = EffectiveMatchHealthSnapshot.model_validate_json(health, strict=True)
    if type(seed) is not int or ctx.model_dump_json() != context or state.model_dump_json() != health:
        raise ValueError("Lossy live input")
    result = MatchEngine(DeterministicRng(seed)).simulate(
        ctx, log_anchor_hash=anchor, effective_match_health=state)
    return seal(request, result.model_dump_json().encode())


def seal(request, payload):
    digest = sha256(request)
    digest.update(payload)
    return digest.digest() + payload


def validate(request, reply):
    payload = reply[32:]
    if not payload or len(reply) > MAX_REPLY or seal(request, payload) != reply:
        raise ValueError("Mismatched live result")
    _, context, seed, anchor, _ = json.loads(request)
    ctx = MatchContext.model_validate_json(context, strict=True)
    result = MatchResult.model_validate_json(payload, strict=True)
    a, b = ctx.player_a.player.player_id, ctx.player_b.player.player_id
    log = result.rally_log
    if (result.match_id, result.player_a_id, result.player_b_id, result.best_of,
            result.games_to, result.win_by) != (
            ctx.match_id, a, b, ctx.best_of, ctx.games_to, ctx.win_by) or (
            not log or log.schema_version != "match_rally_log.v6" or log.input_snapshot_hash != anchor
            or not result.timeline_log or result.timeline_log.schema_version != "match_timeline_log.v2"
            or not result.stamina_log or result.stamina_log.schema_version != "match_stamina_log.v3"
            or result.model_dump_json().encode() != payload):
        raise ValueError("Foreign or incomplete match")
    rng = DeterministicRng(seed).branch(SeedScope.MATCH, ctx.match_id, a, b)
    sets = {}
    for event in log.events:
        if event.set_number not in sets:
            sets[event.set_number] = rng.branch(SeedScope.MATCH, "set", event.set_number)
        expected = sets[event.set_number].derive(SeedScope.MATCH, "rally-detail", event.rally_in_set)
        if str(expected.value) != event.rally_seed:
            raise ValueError("Foreign simulation seed")
    return result


def _read(stream, limit):
    header = stream.read(4)
    if not header:
        raise EOFError
    n = int.from_bytes(header, "big")
    if len(header) != 4 or not 0 < n <= limit:
        raise ValueError("Invalid live frame")
    data = stream.read(n)
    if len(data) != n:
        raise ValueError("Incomplete live frame")
    return data


def _write(stream, data, limit):
    if not 0 < len(data) <= limit:
        raise ValueError("Live frame exceeds budget")
    stream.write(len(data).to_bytes(4, "big"))
    stream.write(data)
    stream.flush()


def _encode_compressed_reply(reply):
    if not 0 < len(reply) <= MAX_REPLY:
        raise ValueError("Invalid uncompressed live reply")
    encoded = zlib.compress(reply, level=1)
    if not 0 < len(encoded) <= MAX_WIRE_REPLY:
        raise ValueError("Compressed live reply exceeds wire budget")
    return encoded


def _decode_compressed_reply(encoded):
    if not 0 < len(encoded) <= MAX_WIRE_REPLY:
        raise ValueError("Invalid compressed live frame")
    decoder = zlib.decompressobj()
    try:
        # Never materialize more than the decoded budget plus one sentinel
        # byte. Reject truncation, appended data and concatenated streams.
        reply = decoder.decompress(encoded, MAX_REPLY + 1)
    except zlib.error as exc:
        raise ValueError("Invalid compressed live reply") from exc
    if (not 0 < len(reply) <= MAX_REPLY or not decoder.eof
            or decoder.unused_data or decoder.unconsumed_tail):
        raise ValueError("Incomplete, oversized or trailing compressed live reply")
    return reply


def worker(reply_codec="raw"):
    if reply_codec not in REPLY_CODECS:
        raise ValueError("Unsupported live reply codec")
    stats = {}
    writer = configured_writer(SimpleNamespace(serial_encoding_stats=stats))
    if writer is None:
        raise RuntimeError("Native writer required")
    with active_writer(writer):
        while True:
            try:
                request = _read(sys.stdin.buffer, MAX_INPUT)
            except EOFError:
                return
            before = stats.get("calls", 0)
            reply = simulate(request)
            if stats.get("fallback") or stats.get("calls", 0) <= before:
                raise RuntimeError("Inactive native writer")
            if reply_codec == "zlib1":
                _write(sys.stdout.buffer, _encode_compressed_reply(reply), MAX_WIRE_REPLY)
            else:
                _write(sys.stdout.buffer, reply, MAX_REPLY)


def _exchange(child, request):
    _write(child.stdin, request, MAX_INPUT)
    return _read(child.stdout, MAX_REPLY)


def _exchange_compressed(child, request):
    _write(child.stdin, request, MAX_INPUT)
    encoded = _read(child.stdout, MAX_WIRE_REPLY)
    return _decode_compressed_reply(encoded), len(encoded)


class Pool:
    def __init__(self, workers, *, reply_codec="raw"):
        if sys.platform not in ("win32", "linux") or type(workers) is not int or workers not in (2, 4):
            raise ValueError("Unsupported experiment")
        if reply_codec not in REPLY_CODECS:
            raise ValueError("Unsupported live reply codec")
        self.workers = workers
        self.reply_codec = reply_codec
        self.children = []
        self.executor = None
        self.busy = threading.Lock()
        self.sent = self.received = self.decoded_received = self.matches = 0
        self.validation = 0.0

    def __enter__(self):
        if not _LIMIT.acquire(blocking=False):
            raise RuntimeError("A live experiment already owns the worker budget")
        try:
            self.executor = ThreadPoolExecutor(self.workers)
            # Windows venv python.exe redirects through a second process. Own
            # the real worker handle for termination, CPU and tree accounting.
            python, env = sys.executable, os.environ.copy()
            if sys.platform == "win32" and sys.prefix != sys.base_prefix:
                python = sys._base_executable
                env["__PYVENV_LAUNCHER__"] = sys.executable
            args = [python, "-m", "tools.live_match_2370"]
            if self.reply_codec != "raw":
                args.append(self.reply_codec)
            for _ in range(self.workers):
                self.children.append(subprocess.Popen(
                    args, env=env, stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, close_fds=True,
                    creationflags=getattr(subprocess, "DETACHED_PROCESS", 0)))
            return self
        except BaseException:
            # __exit__ is not called when __enter__ raises. Release the
            # process-wide budget even if startup cleanup itself fails.
            try:
                self.close()
            finally:
                _LIMIT.release()
            raise

    def close(self):
        for child in self.children:
            if child.poll() is None:
                child.kill()
        if self.executor:
            self.executor.shutdown(cancel_futures=True)
        for child in self.children:
            child.wait(timeout=5)
            # Closing a buffered stream after worker death can itself flush
            # to a broken pipe. Drain all handles without masking the failure.
            with suppress(OSError):
                child.stdin.close()
            with suppress(OSError):
                child.stdout.close()
        self.children.clear()

    def __exit__(self, *_):
        try:
            self.close()
        finally:
            _LIMIT.release()

    def ordered(self, requests):
        if not self.busy.acquire(blocking=False):
            raise RuntimeError("Overlapping batches")
        try:
            if not self.children or type(requests) is not tuple or not self.workers <= len(requests) <= 128:
                raise ValueError("Invalid live batch")
            if any(type(r) is not bytes or not 0 < len(r) <= MAX_INPUT for r in requests):
                raise ValueError("Invalid live request")
            if len(set(requests)) != len(requests):
                raise ValueError("Duplicate live task")
            pending = {}
            exchange = _exchange_compressed if self.reply_codec == "zlib1" else _exchange

            def submit(index):
                data = requests[index]
                child = self.children[index % self.workers]
                pending[index] = self.executor.submit(exchange, child, data)
                self.sent += 4 + len(data)

            for i in range(self.workers):
                submit(i)
            for i, request in enumerate(requests):
                response = pending.pop(i).result(timeout=30)
                if self.reply_codec == "zlib1":
                    reply, wire_size = response
                else:
                    reply, wire_size = response, len(response)
                self.received += 4 + wire_size
                self.decoded_received += 4 + len(reply)
                if i + self.workers < len(requests):
                    submit(i + self.workers)
                start = time.perf_counter()
                result = validate(request, reply)
                self.validation += time.perf_counter() - start
                self.matches += 1
                yield result
        except BaseException:
            self.close()
            raise
        finally:
            self.busy.release()


if __name__ == "__main__":
    worker(*sys.argv[1:])
