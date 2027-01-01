"""U2 Linux-only compiler parity and sanitizer checks. No benchmark or engine run."""

import ctypes as ct
import hashlib
import json
import os
import platform
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
U = LAB.parent / "phase2_u_lossless_footprint"
BLOCK = 4 << 20
SOURCES = [str(LAB / "encoder/encode.cpp"), str(HERE / "decode.cpp")]
STRICT = ["-std=c++17", "-Wall", "-Wextra", "-Werror", "-pedantic"]
MIB = 1 << 20


def require(condition, context):
    if not condition:
        raise AssertionError(context)


class Native:
    def __init__(self, path):
        lib = ct.CDLL(str(path))
        for name, magic in [("encoder", 0x55324501), ("decoder", 0x55324401)]:
            abi = getattr(lib, f"u2_{name}_abi")
            abi.argtypes, abi.restype = [], ct.c_uint
            require(abi() == magic, f"wrong {name} ABI")
        self.zlib = {}
        for label in ["build", "runtime"]:
            version = getattr(lib, "u2_zlib_" + label)
            version.argtypes, version.restype = [], ct.c_char_p
            self.zlib[label] = version().decode("ascii")
        common = [ct.c_char_p, ct.c_size_t, ct.c_void_p, ct.c_size_t]
        self.encode = lib.u2_encode
        self.encode.argtypes = common + [ct.POINTER(ct.c_size_t), ct.c_uint]
        self.encode.restype = ct.c_int
        self.decode = lib.u2_decode
        self.decode.argtypes, self.decode.restype = common, ct.c_int

    def member(self, raw, mode, capacity=None, expected_code=0):
        size = len(raw)
        cap = size + (size >> 10) + 32 if capacity is None else capacity
        out = ct.create_string_buffer(cap + 2)
        out[0] = out[cap + 1] = b"!"
        used = ct.c_size_t(0xFFFF)
        code = self.encode(raw, size, ct.byref(out, 1), cap, ct.byref(used), mode)
        require(code == expected_code, ("encode status", size, mode, cap, code))
        require(out[0] == out[cap + 1] == b"!", "encoded outside capacity")
        require(used.value <= cap and bool(used.value) == (code == 0), "invalid used")
        return out[1:1 + used.value]

    def check_decode(self, member, expected_size, target):
        out = ct.create_string_buffer(expected_size + 2)
        out[0] = out[expected_size + 1] = b"!"
        code = self.decode(member, len(member), ct.byref(out, 1), expected_size)
        require(out[0] == out[expected_size + 1] == b"!", "decoded outside capacity")
        if target is None:
            require(code == 3, ("malformed not rejected", code, len(member)))
        else:
            require(code == 0 and out[1:-1] == target,
                    ("decode mismatch", expected_size, code))


def samples():
    yield b""
    yield b"\0\xff\0\x01"
    yield '{"name":"příliš 🏸","x":false}'.encode() * 5
    yield rb'{"s":"\u0000\"","a":0,"x":null,"n":-0.00e+07,"skip":[1]}' * 80
    yield (b'{"b_hash":"Y","a_hash":"X","x":"abc","z_hash":"","n":1.0},'
           b'{"a_hash":"B","x":"c","n":-7,"b_hash":"C","z_hash":"K"}') * 90
    # Frequency ties at the 255th dictionary position must use first occurrence.
    for repeats in (2, 4, 17):
        fields = [f'"{i:04d}":{i}'.encode() for i in reversed(range(270))]
        yield (b"{" + b",".join(fields) + b"}") * repeats
    for n in (1, 63, 64):
        key = b'"' + b"x" * n + b'":'
        yield (key + b"0," + key + b'"A",') * 45
    for n in (127, 128, 129, 191, 192, 193):
        yield (b'"long_key":' + b"5" * n + b',"other_key":"' + b"5" * n + b'",') * 35
    yield b'{"ok":1,"embedded":{"n":2},"empty":"","hidden":+e7}' * 256 + b'\xff'
    unit = b'{"a_hash":"73","b_hash":"FF","_":10.00,"flag":false}\n'
    yield (unit * (BLOCK // len(unit) + 1))[:BLOCK]


def malformed(native, reference):
    # Compare accept/reject AND reconstructed bytes. Some mutations are valid data.
    raw = b'{"one_hash":"A","two_hash":"B","x":-4.0}' * 25
    body = reference._separate(raw)
    size = len(raw)
    require(len(body) < size, "need a transformed block")
    count = rejected = 0

    def compare(member):
        nonlocal count, rejected
        try:
            inflated = reference._inflate(member, size)
            target = inflated if len(inflated) == size else bytes(
                reference._restore(inflated, size, True))
        except ValueError:
            target = None
        for lib in native:
            lib.check_decode(member, size, target)
        count += 1
        rejected += target is None

    original = zlib.compress(body, 6)
    for i in range(len(original)):
        compare(original[:i])
    compare(original + b"\0")
    compare(original + original)
    compare(zlib.compress(raw + b"!", 6))
    for i in range(len(body)):
        compare(zlib.compress(body[:i], 6))
        changed = bytearray(body)
        changed[i] ^= 1 << (i % 8)
        compare(zlib.compress(changed, 6))
    require(rejected >= len(original) + len(body) + 3, "missing prefix rejection")
    return {"mutations": count, "rejected": rejected}


def parity(libs):
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(U))
    import variants as reference

    require(Path(reference.__file__).resolve() == U / "variants.py", "wrong U reference")
    require("U_ENCODER" not in os.environ and "U_NATIVE" not in os.environ,
            "unset U_ENCODER and U_NATIVE for independent checks")
    digest = hashlib.sha256()
    cases = 0
    for raw in samples():
        size = len(raw)
        header = b"UC4" + struct.pack(">I", size)
        frame = reference.encode("wide", raw)
        require(frame[:7] == header and struct.unpack(">I", frame[7:11])[0] == len(frame) - 11,
                "reference must be exactly one UC4 block")
        fixed = frame[11:]
        literal = zlib.compress(raw, 6)
        adaptive = min((literal, fixed), key=len)
        for mode in range(3):
            members = [lib.member(raw, mode) for lib in libs]
            member = members[0]
            require(all(other == member for other in members), ("build mismatch", cases, mode))
            if mode != 2:
                require(member == (fixed, adaptive)[mode], ("U mismatch", cases, mode))
            else:
                require(len(member) <= len(adaptive), "pruning increased size")
            for lib in libs:
                lib.check_decode(member, size, raw)
                if size < 32768:
                    require(lib.member(raw, mode, len(member)) == member, "exact capacity")
                    lib.member(raw, mode, len(member) - 1, 6)
            frame = header + struct.pack(">I", len(member)) + member
            require(reference.decode("wide", frame, size) == raw, "U failed to decode")
            digest.update(frame)
        cases += 1
    return {"cases": cases, "strategies": 3, "frames_sha256": digest.hexdigest(),
            "reference_sha256": hashlib.sha256((U / "variants.py").read_bytes()).hexdigest(),
            **malformed(libs, reference)}


def invoke(argv, work, sanitized=False):
    import resource

    def limits():
        for key, budget in [(resource.RLIMIT_CPU, 90), (resource.RLIMIT_CORE, 0),
                            (resource.RLIMIT_FSIZE, 128 * MIB)]:
            _, hard = resource.getrlimit(key)
            cap = budget if hard == resource.RLIM_INFINITY else min(hard, budget)
            resource.setrlimit(key, (cap, cap))
        if not sanitized:  # ASan reserves large virtual address ranges.
            _, hard = resource.getrlimit(resource.RLIMIT_AS)
            cap = 2048 * MIB if hard == resource.RLIM_INFINITY else min(hard, 2048 * MIB)
            resource.setrlimit(resource.RLIMIT_AS, (cap, cap))

    env = dict(os.environ, TMPDIR=str(work), ASAN_OPTIONS="halt_on_error=1:hard_rss_limit_mb=2048",
               UBSAN_OPTIONS="halt_on_error=1:print_stacktrace=1")
    with subprocess.Popen(argv, cwd=work, env=env, stdout=subprocess.PIPE,
                          preexec_fn=limits, start_new_session=True, text=True) as process:
        try:
            stdout, _ = process.communicate(timeout=120)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
            raise
        if process.returncode:
            raise subprocess.CalledProcessError(process.returncode, argv)
        return stdout.strip()


def check(work, report):
    import resource

    require(shutil.disk_usage(work).free >= 512 * MIB, "less than 512 MiB free")
    libs = []
    for compiler in ("g++", "clang++"):
        cxx = shutil.which(compiler)
        if cxx is None:
            report[compiler] = {"status": "SKIP", "reason": "compiler unavailable"}
            continue
        row = report[compiler] = {"status": "FAIL"}
        exe = work / (compiler + ".san")
        try:
            row["version"] = invoke([cxx, "--version"], work).splitlines()[0]
            so = work / (compiler + ".so")
            cmd = [cxx, *STRICT, *SOURCES]
            invoke([*cmd, "-O3", "-fPIC", "-shared", "-fvisibility=hidden",
                    "-lz", "-o", str(so)], work)
            lib = Native(so)
            libs.append(lib)
            row["zlib"] = lib.zlib
            row["shared_sha256"] = hashlib.sha256(so.read_bytes()).hexdigest()
            invoke([*cmd, str(HERE / "smoke.cpp"), "-O1", "-fno-omit-frame-pointer",
                    "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
                    "-lz", "-o", str(exe)], work)
            row["sanitizers"] = invoke([str(exe)], work, sanitized=True)
            row["status"] = "PASS"
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
            row["failed_stage"] = ("run sanitizer" if exc.cmd[0] == str(exe)
                                   else "compile" if "-o" in exc.cmd else "version")
            row["result"] = getattr(exc, "returncode", "timeout")
    failed = any(report[c]["status"] == "FAIL" for c in ("g++", "clang++"))
    if not libs:
        if failed:
            return 1
        report["status"] = "NOT RUN"
        return 2
    # Limit the in-process Python differential after the ASan children exit.
    for key, budget in [(resource.RLIMIT_AS, 2048 * MIB), (resource.RLIMIT_CPU, 120)]:
        soft, hard = resource.getrlimit(key)
        cap = budget if soft == resource.RLIM_INFINITY else min(soft, budget)
        resource.setrlimit(key, (cap, hard))
    report["parity"] = parity(libs)
    report["cross_build"] = "PASS" if len(libs) > 1 else "SKIP"
    if failed:
        return 1
    report["status"] = "PASS"
    return 0


def main():
    report = {"status": "FAIL", "python": sys.version, "host": platform.platform(),
              "python_zlib": [zlib.ZLIB_VERSION, zlib.ZLIB_RUNTIME_VERSION],
              "size_t": ct.sizeof(ct.c_size_t)}
    try:
        if not sys.platform.startswith("linux"):
            report["status"] = "NOT RUN"
            return 2
        with tempfile.TemporaryDirectory(prefix="u2-native-") as work:
            return check(Path(work).resolve(), report)
    finally:
        print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    raise SystemExit(main())
