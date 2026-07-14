from __future__ import annotations

from dataclasses import dataclass
from typing import List

SYNC = 0xAA
TYPE_DATA = 0x01
TYPE_ACK = 0x06
TYPE_NAK = 0x15

# Fixed payload size per frame type. There is no LEN field on the wire: this
# protocol only ever carries a 6-byte DATA payload or an empty ACK/NAK, so the
# size is implied by TYPE. A frame type missing from this map can't be sized
# and is treated as unrecognized/malformed.
PAYLOAD_SIZE = {TYPE_DATA: 6, TYPE_ACK: 0, TYPE_NAK: 0}


@dataclass
class Frame:
    type: int
    seq: int
    payload: bytes


def crc8(data: bytes, init: int = 0x00, poly: int = 0x07) -> int:
    crc = init
    for byte in data:
        crc ^= byte
        for _ in range(8):
            if crc & 0x80:
                crc = ((crc << 1) ^ poly) & 0xFF
            else:
                crc = (crc << 1) & 0xFF
    return crc


def encode_frame(frame: Frame) -> bytes:
    body = bytes([frame.type, frame.seq]) + frame.payload
    checksum = crc8(body)
    return bytes([SYNC, frame.type, frame.seq]) + frame.payload + bytes([checksum])


def pack_ints(a: int, b: int) -> bytes:
    return a.to_bytes(3, "big") + b.to_bytes(3, "big")


def unpack_ints(payload: bytes) -> tuple[int, int]:
    if len(payload) != 6:
        raise ValueError("payload must be 6 bytes")
    return int.from_bytes(payload[:3], "big"), int.from_bytes(payload[3:], "big")


class FrameParser:
    def __init__(self) -> None:
        self.buffer = b""
        self.frames_ok = 0
        self.crc_errors = 0
        self.resyncs = 0
        self.last_corruption_seq = None

    def feed(self, data: bytes) -> list[Frame]:
        self.buffer += data
        frames: list[Frame] = []

        while True:
            start = self.buffer.find(bytes([SYNC]))
            if start < 0:
                self.buffer = b""
                break
            if start > 0:
                self.buffer = self.buffer[start:]
                self.resyncs += 1
            if len(self.buffer) < 3:
                break
            frame_type = self.buffer[1]
            seq = self.buffer[2]
            length = PAYLOAD_SIZE.get(frame_type)
            if length is None:
                self.buffer = self.buffer[1:]
                self.resyncs += 1
                continue
            payload_start = 3
            total_len = payload_start + length + 1
            if len(self.buffer) < total_len:
                break
            payload = self.buffer[payload_start:payload_start + length]
            checksum = self.buffer[total_len - 1]
            body = self.buffer[1:total_len - 1]
            if crc8(body) != checksum:
                self.crc_errors += 1
                self.last_corruption_seq = seq
                self.buffer = self.buffer[1:]
                self.resyncs += 1
                continue
            frame = Frame(frame_type, seq, payload)
            frames.append(frame)
            self.frames_ok += 1
            self.buffer = self.buffer[total_len:]
        return frames
