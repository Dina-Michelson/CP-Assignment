# UART-style serial protocol — write-up

## What I did

Computer A packs two unsigned integers (each 0–16,777,215, i.e. 3 bytes) into a 6-byte
payload, wraps it in a small framing header + CRC-8, and sends it over a serial link to
computer B. B parses the incoming byte stream, checks the frame is both well-formed and
uncorrupted, unpacks the two integers, and replies with an ACK (valid) or NAK (invalid).
A and B are two independent CLI processes (`computer_a.py`, `computer_b.py`), talking
over a real serial API (`pyserial`) via a virtual serial port pair.

## Why this approach

**Byte layout / framing** — `[SYNC 0xAA][TYPE][SEQ][payload][CRC-8]`. SYNC gives B a
fixed landmark to scan for in a raw byte stream, so it can find the start of a frame even
if it started listening mid-stream or after noise. TYPE (`DATA`/`ACK`/`NAK`) lets one
framing format carry both A's message and B's reply, and also tells B how many payload
bytes to expect (6 for DATA, 0 for ACK/NAK) — there's no separate length field, since
this protocol only ever carries those two fixed sizes. SEQ is echoed back by B so a reply can be matched to its request (not
exercised further here — A is one-shot per run — but it's the field that would let a
future retransmit/dedup scheme work).

**Endianness** — the two integers are packed as 3 raw bytes each, big-endian
(`int.to_bytes(3, "big")`), most-significant byte first. This is just the common
network/serial convention; either endianness would work as long as A and B agree, and
big-endian reads naturally in a hex dump.

**Payload budget** —  The header + CRC add 4 bytes of overhead, for a 10-byte DATA frame on the wire.

**Corruption/malformation detection** — B distinguishes three failure modes:
- *Not a frame at all* (noise before the first `0xAA`) — skipped by resyncing to the
  next SYNC byte.
- *Malformed* (TYPE isn't one of the known DATA/ACK/NAK values, so B has no way to know
  how many payload bytes to expect) — rejected, resync to the next SYNC byte.
- *Corrupted* (TYPE looks plausible, but the CRC-8 over TYPE+SEQ+payload doesn't match
  the trailing CRC byte) — this is the case that gets a NAK reply. B echoes back
  whatever SEQ byte it read from the corrupted frame's header: a best-effort value, not
  a guarantee, since the corruption could in principle have hit the SEQ byte itself
  rather than the payload — but it's accurate in the common case of a single-bit/single-byte
  fault landing outside the header (e.g. this project's `--corrupt` demo, which
  deliberately only flips bits past the header for exactly this reason).

CRC-8 (poly `0x07`, init `0x00`) was chosen over a plain checksum because it reliably
catches every single-bit error and short burst errors — the realistic failure mode on a
physical serial line — at a cost of one byte and a tiny loop, versus a cryptographic
hash which is built to resist a deliberate attack, not network corruption.


## Steps

These are the exact steps used to test this project, run in WSL (Ubuntu). Both
`computer_a.py`/`computer_b.py` and the virtual-port setup need a POSIX environment, so
on Windows run everything below inside WSL, not natively.

1. Install `pyserial`:
   ```bash
   python3 -m pip install --user pyserial
   ```
2. Create a virtual serial pair with `ptybridge.py` — uses Python's own `pty` module to
   link two PTYs and forward bytes between them, the same job
   `socat -d -d pty,raw,echo=0 pty,raw,echo=0` does (swap in the `socat` command if you
   have it installed, the rest of the steps are identical either way). Run it in the
   background so the rest of the steps can run in the same terminal, then read the two
   device paths it printed:
   ```bash
   python3 ptybridge.py > /tmp/ptypaths.txt 2>&1 &
   sleep 1
   cat /tmp/ptypaths.txt
   ```
   This prints two linked device paths, e.g. `/dev/pts/3` and `/dev/pts/4`. Whatever
   process opens one end sees everything written to the other end.
3. Start B in the background, listening on one of the two paths:
   ```bash
   python3 computer_b.py /dev/pts/4 &
   ```
4. Run A in the foreground, pointing at the other path, with the two integers to send:
   ```bash
   python3 computer_a.py /dev/pts/3 1 2
   ```
   A sends one DATA frame, waits up to 2 seconds for B's reply, prints `ACK`/`NAK`/
   `no response`, and exits. B keeps running in the background and can handle any number
   of A invocations.
5. To see the NAK path, add `--corrupt`, which forces a bit flip on the outgoing frame
   (in the payload/CRC region, so the header stays recognizable and B reliably detects
   it via CRC failure rather than silently dropping an unrecognizable frame):
   ```bash
   python3 computer_a.py /dev/pts/3 3 4 --corrupt
   ```
6. Clean up the background processes when done:
   ```bash
   pkill -f ptybridge.py; pkill -f computer_b.py
   ```

## Extension points deliberately left in, not implemented

SEQ enables retransmission/deduplication for a future long-running A; TYPE enables new
message kinds beyond DATA/ACK/NAK, though adding one also means registering its fixed
payload size in `PAYLOAD_SIZE` since there's no on-the-wire length field. Not
implemented: retransmission logic, a sliding window, a length field for variable-size
payloads, or byte-stuffing/COBS (an alternative way to guarantee the SYNC byte can't
appear inside payload data — unnecessary here since the payload size is always known
from TYPE, so a stray `0xAA` inside the payload can't be mistaken for a new frame
start).
