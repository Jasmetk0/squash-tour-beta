"""Build the separate, optional MatchEngine trial with the canonical writer toolchain."""
import hashlib
import os
from pathlib import Path
import runpy
import subprocess
import sys
import sysconfig
from tempfile import TemporaryDirectory

PACKAGE = Path(__file__).resolve().parents[1] / "src/beta_engine/experiment_gen2"
PROBE = """
import importlib.util
import random
import sys

spec = importlib.util.spec_from_file_location('_g2_segment', sys.argv[1])
kernel = importlib.util.module_from_spec(spec)
spec.loader.exec_module(kernel)
if kernel.SAMPLER_API != 1 or kernel.PY_MINOR != sys.version_info.minor:
    raise RuntimeError("Unexpected segment kernel ABI")
keys = [2**96 + j**19 for j in range(6)] + [2**128 - 1]
packed = b''.join(k.to_bytes(16, 'big') for k in keys)
if kernel.first_draws(packed) != tuple(random.Random(k).random() for k in keys):
    raise RuntimeError("Incompatible first sample")
if kernel.first_draws(bytes(112)) is not None:
    raise RuntimeError("Unexpected short integer handling")
"""


def main():
    if not runpy.run_path(str(PACKAGE / "native_target.py"))["supported_target"]():
        raise RuntimeError("Unsupported local target")
    output = PACKAGE / ("_g2_segment" + sysconfig.get_config_var("EXT_SUFFIX"))
    if output.is_symlink() or output.exists():
        raise RuntimeError("Refusing to overwrite an existing extension")
    compile_local = runpy.run_path(str(Path(__file__).with_name("build_gen2_canonical.py")))["compile_writer"]
    with TemporaryDirectory(dir=PACKAGE, prefix=".gen2-segment-") as directory:
        staged = Path(directory) / output.name
        compile_local(staged, source=PACKAGE / "segment_sampler.cpp")
        subprocess.run([sys.executable, "-I", "-c", PROBE, str(staged)], check=True)
        os.link(staged, output)
    print("Segment kernel", output.name, hashlib.sha256(output.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
