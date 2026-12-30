"""Deterministic fault injectors for this lab's own disposable processes.

This module is imported only by tests. A gate controls a single spawned worker
while the ordinary receive thread, sender, checksum and queue remain in use.
"""

import hashlib
import multiprocessing
import pickle
from dataclasses import dataclass
from functools import partial
from unittest.mock import patch

from beta_engine.experiment_gen2 import match_workers as mw

from . import guard


@dataclass
class Gate:
    reached: object
    release: object

    @classmethod
    def create(cls):
        context = multiprocessing.get_context("spawn")
        # A terminated process cannot acknowledge a Condition notification.
        # One-way semaphores never wait on a worker during cleanup.
        return cls(context.Semaphore(0), context.Semaphore(0))

    def pause(self):
        self.reached.release()
        if not self.release.acquire(timeout=mw.MATCH_SECONDS):
            raise TimeoutError("Test did not release its worker")

    def wait(self):
        if not self.reached.acquire(timeout=mw.MATCH_SECONDS):
            raise TimeoutError("Worker did not reach the fault gate")

    def resume(self):
        self.release.release()


class _Wire:
    """Intercept exactly one frame from the real engine worker."""

    def __init__(self, pipe, fault, gate):
        self.pipe, self.fault, self.gate = pipe, fault, gate
        self.greeting = True

    def recv_bytes(self):
        task = self.pipe.recv_bytes()
        if self.fault == "held-task":
            self.gate.pause()
        return task

    def send_bytes(self, frame):
        if self.greeting:
            self.greeting = False
            if self.fault == "held-greeting":
                self.gate.pause()
            if self.fault == "bad-greeting":
                frame = b"wrong-version"
        elif self.fault:
            fault, self.fault = self.fault, None
            if fault == "held-answer":
                self.gate.pause()
            elif fault == "damaged":
                frame = bytes([frame[0] ^ 1]) + frame[1:]
            elif fault == "duplicate":
                self.pipe.send_bytes(frame)
            elif fault in {"bad-fingerprint", "bad-tag", "wrong-type"}:
                frame = _alter(frame, fault)
        self.pipe.send_bytes(frame)


def _alter(frame, fault):
    """Change one well-transported answer, keeping the transport checksum valid."""
    body = frame[32:]
    if fault == "bad-fingerprint":
        body = bytes([body[0] ^ 1]) + body[1:]
    elif fault == "bad-tag":
        body = body[:32] + b"?" + body[33:]
    elif fault == "wrong-type":
        body = body[:32] + mw._PICKLE + pickle.dumps(None, pickle.HIGHEST_PROTOCOL)
    return hashlib.sha256(body).digest() + body


def _serve(pipe, *, fault, gate):
    # This function is a spawn target. The child's mw._serve is unpatched.
    try:
        mw._serve(_Wire(pipe, fault, gate))
    finally:
        pipe.close()


def injected_child(fault, gate):
    """Use only with the production 'spawn' start method in a private test process."""
    with patch.object(mw, "_serve", partial(_serve, fault=fault, gate=gate)):
        return mw._Child()


class GuardedWorkers(mw.MatchWorkers):
    """Exercise the wire guard in isolation from the scheduling policy."""

    def _result(self, task, reply, verify, codec, finished):
        guard.strict_reply(reply, codec)
        result = super()._result(task, reply, verify, codec, finished)
        try:
            return guard.check_result(task, reply, result, verified=verify)
        except BaseException:
            self.played -= 1
            raise
