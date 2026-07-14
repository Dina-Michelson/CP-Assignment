from __future__ import annotations

import random

import serial


class SerialTransport:
    def __init__(self, port: str, timeout: float = 1.0) -> None:
        self.ser = serial.Serial(port, 9600, timeout=timeout)

    def send(self, data: bytes) -> None:
        self.ser.write(data)

    def recv(self, size: int = 1024) -> bytes:
        return self.ser.read(size)

    def close(self) -> None:
        self.ser.close()


class FaultyTransport:
    def __init__(self, transport: SerialTransport, probability: float) -> None:
        self.transport = transport
        self.probability = probability

    def send(self, data: bytes) -> None:
        if random.random() < self.probability:
            # Flip a bit past the header (SYNC/TYPE/SEQ) so the frame stays
            # recognizable as a plausible header and B detects it via CRC failure
            # instead of silently dropping it as noise.
            low = 3 if len(data) > 3 else 0
            index = random.randrange(low, len(data))
            data = bytearray(data)
            data[index] ^= 1 << random.randrange(8)
            data = bytes(data)
        self.transport.send(data)

    def recv(self, size: int = 1024) -> bytes:
        return self.transport.recv(size)

    def close(self) -> None:
        self.transport.close()
