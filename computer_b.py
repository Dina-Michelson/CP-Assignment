from __future__ import annotations

import argparse

from protocol import Frame, FrameParser, TYPE_ACK, TYPE_DATA, TYPE_NAK, encode_frame, unpack_ints
from transport import SerialTransport


def main() -> int:
    arg_parser = argparse.ArgumentParser()
    arg_parser.add_argument("port")
    args = arg_parser.parse_args()

    transport = SerialTransport(args.port, timeout=0.5)
    parser = FrameParser()
    try:
        while True:
            data = transport.recv()
            if not data:
                continue
            for frame in parser.feed(data):
                if frame.type != TYPE_DATA:
                    continue
                a, b = unpack_ints(frame.payload)
                print(f"received {a} {b}")
                reply = Frame(TYPE_ACK, frame.seq, b"")
                transport.send(encode_frame(reply))
            if parser.last_corruption_seq is not None:
                print("NAK corrupted frame")
                reply = Frame(TYPE_NAK, parser.last_corruption_seq, b"")
                transport.send(encode_frame(reply))
                parser.last_corruption_seq = None
    except KeyboardInterrupt:
        pass
    finally:
        transport.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
