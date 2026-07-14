"""Creates a virtual serial pair for the demo, using Python's own pty module
instead of socat (both are named as acceptable options in the assignment).

Creates two linked PTYs and forwards bytes between their slave ends, the same
job `socat -d -d pty,raw,echo=0 pty,raw,echo=0` does. Prints the two slave
device paths, then blocks forwarding bytes until killed (Ctrl-C). POSIX only
(uses the pty module) — run it under WSL/Linux/macOS, not native Windows.
"""
import os
import pty
import select

m1, s1 = pty.openpty()
m2, s2 = pty.openpty()

print(os.ttyname(s1), flush=True)
print(os.ttyname(s2), flush=True)

try:
    while True:
        r, _, _ = select.select([m1, m2], [], [])
        if m1 in r:
            os.write(m2, os.read(m1, 4096))
        if m2 in r:
            os.write(m1, os.read(m2, 4096))
except KeyboardInterrupt:
    pass
