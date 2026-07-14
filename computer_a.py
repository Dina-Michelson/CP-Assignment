from __future__ import annotations

import argparse
import random
import sys
import time

from protocol import Frame, FrameParser, TYPE_ACK, TYPE_NAK, encode_frame, pack_ints, unpack_ints
from transport import FaultyTransport, SerialTransport


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("port")
    parser.add_argument("a", type=int)
    parser.add_argument("b", type=int)
    parser.add_argument("--corrupt", action="store_true")
    args = parser.parse_args()

    if not 0 <= args.a <= 16_777_215 or not 0 <= args.b <= 16_777_215:
        print("integers must be in range 0..16777215", file=sys.stderr)
        return 2

    transport = SerialTransport(args.port, timeout=0.2)
    if args.corrupt:
        transport = FaultyTransport(transport, 1.0)

    try:
        payload = pack_ints(args.a, args.b)
        # A is a one-shot CLI with no persisted counter across invocations, so
        # SEQ is randomized per run; a long-running A would increment instead.
        seq = random.randrange(256)
        frame = Frame(0x01, seq, payload)
        transport.send(encode_frame(frame))

        parser = FrameParser()
        deadline = time.time() + 2.0
        while time.time() < deadline:
            data = transport.recv()
            if not data:
                time.sleep(0.05)
                continue
            for parsed in parser.feed(data):
                if parsed.type in {TYPE_ACK, TYPE_NAK}:
                    print("ACK" if parsed.type == TYPE_ACK else "NAK")
                    return 0 if parsed.type == TYPE_ACK else 1
        print("no response")
        return 3
    finally:
        transport.close()


if __name__ == "__main__":
    raise SystemExit(main())
