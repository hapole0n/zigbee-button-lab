import binascii
import random

import pytest

from beelab.frames import (
    AESCCM,
    Command,
    FrameError,
    Security,
    airtime_us,
    build,
    explain,
    fcs,
    parse,
    undetected_errors,
)

KEY = bytes(range(0xC0, 0xD0))
SEC = Security(KEY, counter=7)
ALL = [Command("toggle"), Command("on"), Command("off"), Command("level", (64, 10)), Command("colour", (11469, 5243, 5)), Command("white", (370, 5))]


def test_checksum_known_answers():
    assert fcs(b"123456789") == 0x2189                    # catalogue value of CRC-16/KERMIT
    assert fcs(bytes([0x02, 0x00, 0x6A])) == 0x79E4       # confirmation frame, the example of IEEE 802.15.4


def test_encryption_known_answer():
    """Test vector of CCM* in the annex of IEEE 802.15.4 and of the Zigbee specification."""
    nonce = bytes.fromhex("A0A1A2A3A4A5A6A70302010006")
    out = AESCCM(KEY, tag_length=8).encrypt(nonce, bytes(range(0x08, 0x1F)), bytes(range(8)))
    assert out.hex().upper() == "1A55A36ABB6C610D066B3375649CEF10D4664ECAD854A80A895CC1D8FF9469"


@pytest.mark.parametrize(("c", "counter", "whole"), [
    (Command("toggle"), 1, "61882F621A073C215B48020000215B1E9028010000000100000000000002002932BF30EC47748BC9E7475CB00609CC53"),
    (Command("colour", (11469, 5243, 5)), 7, "61882F621A073C215B48020000215B1E9028070000000100000000000002001F37B1269DC1E523385D2B0812D2479A52FAA57ADBF6C8"),
])
def test_whole_encrypted_frame_from_a_second_implementation(c, counter, whole):
    """Both frames come from another program with its own AES and CCM*. build and explain alone would not notice a wrong nonce, they share it."""
    assert build(c, Security(KEY, counter=counter)).hex().upper() == whole
    assert parse(bytes.fromhex(whole), KEY) == c


@pytest.mark.parametrize("c", ALL)
@pytest.mark.parametrize("security", [None, SEC])
def test_there_and_back(c, security):
    frame = build(c, security)
    back, fields = explain(frame, KEY if security else None)
    assert back == c
    assert sum(f.size for f in fields) == len(frame)
    assert [f.start for f in fields] == [sum(g.size for g in fields[:i]) for i in range(len(fields))]


def test_random_commands_there_and_back():
    r = random.Random(1)
    for _ in range(500):
        c = Command("colour", (r.randrange(65536), r.randrange(65536), r.randrange(65536)), *[r.randrange(65536) for _ in range(5)], *[r.randrange(256) for _ in range(7)])
        s = Security(r.randbytes(16), r.randrange(2**64), r.randrange(2**32), r.randrange(256))
        assert parse(build(c, s), s.key) == c


def test_sizes_and_time():
    assert len(build(Command())) == 30
    assert len(build(Command(), SEC)) == 48               # 14 bytes of security header and 4 of signature more
    assert airtime_us(build(Command(), SEC)) == (48 + 6) * 32


def test_encrypted_command_is_not_readable():
    a, b = build(Command("on"), SEC), build(Command("off"), SEC)
    assert build(Command("on"))[17:28] not in a and a != b
    with pytest.raises(FrameError, match="key"):
        parse(a)
    with pytest.raises(FrameError, match="signature"):
        parse(a, bytes(16))


def test_forged_bit_with_a_correct_checksum_is_refused():
    frame = bytearray(build(Command("off"), SEC))
    for i in range(9, len(frame) - 2):
        bad = bytearray(frame)
        bad[i] ^= 1
        bad[-2:] = fcs(bytes(bad[:-2])).to_bytes(2, "little")
        with pytest.raises(FrameError):
            parse(bytes(bad), KEY)


def test_random_damage_never_gives_another_command():
    r, frame = random.Random(2), build(Command("off"), SEC)
    for _ in range(3000):
        bad = bytearray(frame)
        for _ in range(r.randint(1, 12)):
            bad[r.randrange(len(bad))] ^= 1 << r.randrange(8)
        if bytes(bad) == frame:
            continue
        with pytest.raises(FrameError):
            parse(bytes(bad), KEY)
    for n in range(len(frame)):
        with pytest.raises(FrameError):
            parse(frame[:n], KEY)


def test_checksum_sees_every_damage_up_to_three_bits():
    u = undetected_errors(12)
    assert (u["1"], u["2"], u["3"]) == (0, 0, 0)
    import itertools
    bits = [fcs((1 << i).to_bytes(12, "little")) for i in range(96)]          # the slow way to count, as a second method
    pairs = {}
    for i, j in itertools.combinations(range(96), 2):
        pairs.setdefault(bits[i] ^ bits[j], []).append({i, j})
    sets = {frozenset(a | b) for v in pairs.values() for a, b in itertools.combinations(v, 2)}
    assert u["4"] == len(sets)


def test_checksum_against_another_implementation():
    """The standard library has the mirrored variant of the same polynomial."""
    r = random.Random(3)

    def mirrored(value, bits):
        return int(f"{value:0{bits}b}"[::-1], 2)

    for _ in range(300):
        data = r.randbytes(r.randint(1, 120))
        assert fcs(data) == mirrored(binascii.crc_hqx(bytes(mirrored(b, 8) for b in data), 0), 16)
