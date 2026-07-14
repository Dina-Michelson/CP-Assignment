import pytest

from protocol import Frame, FrameParser, crc8, encode_frame, pack_ints, unpack_ints


def test_pack_unpack_boundary_values():
    assert pack_ints(0, 0) == b"\x00\x00\x00\x00\x00\x00"
    assert pack_ints(16_777_215, 16_777_215) == b"\xff\xff\xff\xff\xff\xff"
    assert unpack_ints(pack_ints(0, 16_777_215)) == (0, 16_777_215)
    assert unpack_ints(pack_ints(16_777_215, 0)) == (16_777_215, 0)


def test_encode_then_feed_round_trip():
    frame = Frame(0x01, 7, pack_ints(12, 34))
    encoded = encode_frame(frame)

    parser = FrameParser()
    parsed = parser.feed(encoded)

    assert len(parsed) == 1
    assert parsed[0].type == frame.type
    assert parsed[0].seq == frame.seq
    assert parsed[0].payload == frame.payload


def test_frame_split_across_feeds():
    frame = Frame(0x01, 3, pack_ints(9, 8))
    encoded = encode_frame(frame)

    parser = FrameParser()
    first = parser.feed(encoded[:4])
    second = parser.feed(encoded[4:])

    assert first == []
    assert len(second) == 1
    assert second[0].payload == frame.payload


def test_garbage_before_sync():
    frame = Frame(0x01, 5, pack_ints(1, 2))
    encoded = encode_frame(frame)
    parser = FrameParser()

    parsed = parser.feed(b"\x00\x01\x02" + encoded)

    assert len(parsed) == 1
    assert parsed[0].seq == 5
    assert parser.frames_ok == 1


def test_crc_failure_and_resync():
    good = Frame(0x01, 2, pack_ints(5, 6))
    encoded = bytearray(encode_frame(good))
    payload_start = 3  # SYNC, TYPE, SEQ
    encoded[payload_start] ^= 0x01
    bad = bytes(encoded)

    followup = Frame(0x01, 3, pack_ints(7, 8))
    stream = bad + b"\x00" + encode_frame(followup)

    parser = FrameParser()
    parsed = parser.feed(stream)

    assert parser.crc_errors == 1
    assert parser.resyncs >= 1
    assert len(parsed) == 1
    assert parsed[0].seq == followup.seq
    assert parsed[0].payload == followup.payload


def test_crc8_vectors():
    assert crc8(b"") == 0x00
    assert crc8(b"123456789") == 0xF4
