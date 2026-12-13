"""Independent, standard-library-only ABI and byte equivalence probe."""

import concurrent.futures
import hashlib
import importlib
import json
import math
import os
from pathlib import Path
import platform
import random
import struct
import subprocess
import sys
import sysconfig


def compile_local():
    source = Path("src/beta_engine/experiment_gen2/canonical_writer.cpp")
    include = sysconfig.get_path("include")
    output = "_g2_canonical" + sysconfig.get_config_var("EXT_SUFFIX")
    print(sys.version, platform.platform(), platform.machine(), output)
    source_digest = hashlib.sha256(source.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    print("SOURCE_SHA256", source_digest)
    assert source_digest == "82a5fd8322dc6f78a8f48178412d2799b88aa6ddc58f6433f0d61023de5407ad"
    if sys.platform == "win32":
        locator = Path(os.environ["ProgramFiles(x86)"]) / "Microsoft Visual Studio/Installer/vswhere.exe"
        vs = subprocess.check_output(
            [str(locator), "-latest", "-products", "*", "-requires",
             "Microsoft.VisualStudio.Component.VC.Tools.x86.x64", "-property", "installationPath"],
            text=True,
        ).strip()
        batch = Path("compile_local.cmd")
        dev = Path(vs) / "VC/Auxiliary/Build/vcvars64.bat"
        batch.write_text(
            f'call "{dev}" || exit /b 1\n'
            f'cl /O2 /MD /std:c++17 /EHsc /utf-8 /LD /I"{include}" "{source}" '
            f'/link /LIBPATH:"{Path(sys.base_prefix) / "libs"}" /OUT:"{output}"\n',
            encoding="utf-8",
        )
        subprocess.run(["cmd.exe", "/d", "/c", str(batch)], check=True)
    else:
        subprocess.run(["c++", "--version"], check=True)
        subprocess.run(
            ["c++", "-std=c++17", "-O3", "-Wall", "-Wextra", "-Werror",
             "-Wno-missing-field-initializers", "-fPIC", "-shared", f"-I{include}",
             str(source), "-o", output],
            check=True,
        )
    sys.path.insert(0, str(Path.cwd()))
    writer = importlib.import_module("_g2_canonical")
    assert Path(writer.__file__).resolve() == Path(output).resolve()
    return writer.encode


def corpus(seed):
    rng = random.Random(seed)
    controls = "".join(map(chr, range(128)))
    names = ["score", "week", "player", "e\u0301", "\u00e9", "a\x00", "a", "", "\U00010111", "\ufffe", controls]
    yield [None, True, False, -0.0, 0.0, 1.0, 5e-324, sys.float_info.max, -2**63, 2**63 - 1]
    yield {key: key for key in names}
    yield [{}, {"a": 0}, {}, [], (), [0, "x"], {"b": 1, "a": []}, {"a": 2, "b": []}]
    for n in range(2500):
        rows = []
        for i in range(6):
            number, = struct.unpack("!d", rng.getrandbits(64).to_bytes(8, "big"))
            random_key = chr(rng.randrange(0x10000, 0x110000))
            keys = names[:4] if i % 3 else rng.sample(names, 4)
            rows.append(dict(zip(keys, [number if math.isfinite(number) else -0.0,
                                        rng.randrange(-2**63, 2**63), [n, i, random_key], i % 2 == 0])))
        yield rows


def check_stream(encode, seed):
    digest = hashlib.sha256()
    size = 0
    for index, value in enumerate(corpus(seed)):
        reference = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
        raw = encode(value)
        if raw != reference:
            raise RuntimeError(f"Different canonical bytes for stream {seed}, case {index}")
        digest.update(len(raw).to_bytes(8, "big"))
        digest.update(raw)
        size += len(raw)
    return index + 1, size, digest.digest()


def main():
    encode = compile_local()
    cycle = []
    cycle.append(cycle)
    deep = 1
    for _ in range(63):
        deep = [deep]
    assert encode(deep) == b"[" * 63 + b"1" + b"]" * 63
    for value in (cycle, [deep], {0: 1}, float("inf"), float("nan"), 2**63, -(2**63) - 1):
        assert encode(value) is None
    try:
        encode("\ud800")
    except UnicodeEncodeError:
        pass
    else:
        raise AssertionError("Lone surrogate accepted")
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda i: check_stream(encode, i), [11, 37, 73, 101]))
    count = sum(x[0] for x in results)
    size = sum(x[1] for x in results)
    marker = hashlib.sha256(b"".join(x[2] for x in results)).hexdigest()
    assert count == 10012 and size == 7677421
    assert marker == "fde74b60b3f15a8a8652a84dbf925d9b8c3d3fb78eb1d997a00f41a36a2f5160"
    print("VERIFIED", count, size, marker)


if __name__ == "__main__":
    main()
