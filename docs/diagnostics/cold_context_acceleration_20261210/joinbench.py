import time, sys
pieces = [("x" * 4096) for _ in range(27000)]  # ~110 MB
t = time.perf_counter()
for _ in range(20):
    s = "".join(pieces)
    del s
el = time.perf_counter() - t
print(f"{el/20*1000:.1f} ms per 110MB join, {110*20/el/1000:.2f} GB/s")
