"""ABI boundary shared by the explicit builder and the optional L5 writer."""
import platform
import sys
import sysconfig


def supported_target():
    if sys.implementation.name != "cpython" or sys.version_info[:2] not in {(3, 11), (3, 12)}:
        return False
    if sys.maxsize != (1 << 63) - 1 or sysconfig.get_config_var("Py_DEBUG"):
        return False
    machine = platform.machine().lower()
    if sys.platform == "win32":
        return machine in {"amd64", "x86_64"} and sysconfig.get_platform() == "win-amd64"
    return sys.platform == "linux" and machine in {"amd64", "x86_64", "aarch64"}
