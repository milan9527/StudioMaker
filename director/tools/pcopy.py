"""Fast reading from EFS, which is quick only with many reads at once: pcopy.py cat FILE > ...   |   pcopy.py tree SOURCE TARGET"""
import os, sys
from collections import deque
from concurrent.futures import ThreadPoolExecutor
C, X = 16 << 20, ThreadPoolExecutor(24)
def read(f, at, n):
    b = bytearray()
    while len(b) < n:
        d = os.pread(f, n - len(b), at + len(b))
        if not d: break
        b += d
    return b
if sys.argv[1] == "cat":
    f = os.open(sys.argv[2], os.O_RDONLY); size = os.fstat(f).st_size; q = deque(); at = 0
    while at < size or q:
        while at < size and len(q) < 32: q.append(X.submit(read, f, at, min(C, size - at))); at += C
        sys.stdout.buffer.write(q.popleft().result())
else:
    src, dst = sys.argv[2:4]; jobs = []
    def piece(a, b, at, n):
        i, o = os.open(a, os.O_RDONLY), os.open(b, os.O_WRONLY); d = read(i, at, n); os.pwrite(o, d, at); os.close(i); os.close(o)
    for d, _, F in os.walk(src, followlinks=True):
        t = os.path.join(dst, os.path.relpath(d, src)); os.makedirs(t, exist_ok=True)
        for n in F:
            a, b = os.path.join(d, n), os.path.join(t, n); size = os.path.getsize(a)
            with open(b, "wb") as o: o.truncate(size)
            jobs += [X.submit(piece, a, b, k, min(C, size - k)) for k in range(0, size, C)]
    [j.result() for j in jobs]
