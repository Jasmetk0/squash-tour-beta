"""Peak physical resident memory of the current driver, in KiB."""
import sys


def peak_kib():
    if sys.platform != "win32":
        import resource
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss

    import ctypes as c
    from ctypes import wintypes

    class Counters(c.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD),
                    ("peak", c.c_size_t), ("working", c.c_size_t),
                    ("other", c.c_size_t * 6)]

    current = c.windll.kernel32.GetCurrentProcess
    current.restype = wintypes.HANDLE
    read = c.windll.psapi.GetProcessMemoryInfo
    read.argtypes = [wintypes.HANDLE, c.POINTER(Counters), wintypes.DWORD]
    read.restype = wintypes.BOOL
    mem = Counters()
    mem.cb = c.sizeof(mem)
    if not read(current(), c.byref(mem), mem.cb):
        raise c.WinError()
    return mem.peak // 1024
