"""Frames of a Zigbee command: IEEE 802.15.4 MAC, network layer (NWK), application layer (APS), cluster library (ZCL).

The layout follows the public structure of the standards, written down from knowledge. No frame was recorded in the laboratory.
All numbers with more than one byte are sent with the low byte first.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESCCM

PROFILE_HOME = 0x0104
CLUSTERS = {0x0006: "on/off", 0x0008: "level", 0x0300: "colour"}
COMMANDS = {(0x0006, 0): "off", (0x0006, 1): "on", (0x0006, 2): "toggle", (0x0008, 4): "level", (0x0300, 7): "colour", (0x0300, 10): "white"}
NUMBERS = {name: key for key, name in COMMANDS.items()}
PAYLOAD = {"off": (), "on": (), "toggle": (), "level": (1, 2), "colour": (2, 2, 2), "white": (2, 2)}   # bytes of every argument
PHY_BYTES = 6            # preamble 4, start of frame 1, length 1
MAX_MAC_FRAME = 127
BYTE_US = 32             # 250 kbit/s


class FrameError(ValueError):
    """The bytes are not a frame that this program understands."""


@dataclass(frozen=True)
class Command:
    """One command on its way over one hop. mac_* changes at every hop, src and dst stay."""

    name: str = "toggle"
    args: tuple[int, ...] = ()
    pan: int = 0x1A62
    mac_src: int = 0x5B21
    mac_dst: int = 0x3C07
    src: int = 0x5B21
    dst: int = 0x0000
    mac_seq: int = 0x2F
    nwk_seq: int = 0x90
    aps_counter: int = 0x11
    zcl_seq: int = 0x05
    radius: int = 30
    src_ep: int = 1
    dst_ep: int = 1

    def hop(self, mac_src: int, mac_dst: int, mac_seq: int) -> Command:
        return replace(self, mac_src=mac_src, mac_dst=mac_dst, mac_seq=mac_seq, radius=self.radius - 1)


@dataclass(frozen=True)
class Security:
    """Key of the network and the two things that make every nonce new: address of the sender and a counter."""

    key: bytes
    address: int = 0x02_00_00_00_00_00_00_01
    counter: int = 1
    key_number: int = 0


@dataclass(frozen=True)
class Field:
    layer: str
    start: int
    size: int
    name: str
    value: str
    words: str


def _table() -> list[int]:
    out = []
    for i in range(256):
        for _ in range(8):
            i = (i >> 1) ^ 0x8408 if i & 1 else i >> 1
        out.append(i)
    return out


_CRC = _table()


def fcs(data: bytes) -> int:
    """Checksum of the MAC layer: x^16 + x^12 + x^5 + 1, starts with 0, low bit first."""
    c = 0
    for b in data:
        c = (c >> 8) ^ _CRC[(c ^ b) & 0xFF]
    return c


def _le(value: int, size: int) -> bytes:
    return value.to_bytes(size, "little")


def _aps_zcl(c: Command) -> bytes:
    cluster, number = NUMBERS[c.name]
    sizes = PAYLOAD[c.name]
    if len(sizes) != len(c.args):
        raise FrameError(f"{c.name} needs {len(sizes)} numbers")
    aps = bytes([0x00, c.dst_ep]) + _le(cluster, 2) + _le(PROFILE_HOME, 2) + bytes([c.src_ep, c.aps_counter])
    return aps + bytes([0x01, c.zcl_seq, number]) + b"".join(_le(a, s) for a, s in zip(c.args, sizes, strict=True))


def _nonce(s: Security) -> bytes:
    return _le(s.address, 8) + _le(s.counter, 4) + bytes([0x2D])


def build(c: Command, security: Security | None = None) -> bytes:
    """Bytes from the frame control of the MAC layer to the checksum."""
    mac = _le(0x8861, 2) + bytes([c.mac_seq]) + _le(c.pan, 2) + _le(c.mac_dst, 2) + _le(c.mac_src, 2)
    nwk = _le(0x0048 | (0x0200 if security else 0), 2) + _le(c.dst, 2) + _le(c.src, 2) + bytes([c.radius, c.nwk_seq])
    body = _aps_zcl(c)
    if security:
        s = security
        aux = _le(s.counter, 4) + _le(s.address, 8) + bytes([s.key_number])
        # In the air the level of security is sent as 0 (byte 0x28). For the calculation it is 5: encrypted, 4 bytes of signature.
        body = AESCCM(s.key, tag_length=4).encrypt(_nonce(s), body, nwk + b"\x2d" + aux)
        nwk += b"\x28" + aux
    out = mac + nwk + body
    out += _le(fcs(out), 2)
    if len(out) > MAX_MAC_FRAME:
        raise FrameError("longer than 127 bytes")
    return out


def airtime_us(frame: bytes | int) -> int:
    """Time on the air, with preamble and length byte."""
    return ((frame if isinstance(frame, int) else len(frame)) + PHY_BYTES) * BYTE_US


def explain(data: bytes, key: bytes | None = None) -> tuple[Command, list[Field]]:
    """Takes a frame apart. Raises FrameError for a wrong checksum, an unknown structure or a wrong key."""
    if len(data) < 5 or len(data) > MAX_MAC_FRAME:
        raise FrameError("length does not fit")
    if fcs(data[:-2]) != int.from_bytes(data[-2:], "little"):
        raise FrameError("checksum is wrong, the frame was damaged")
    fields: list[Field] = []
    buf, pos, end = data, 0, len(data) - 2

    def take(layer: str, size: int, name: str, words, show: str = "") -> int:
        nonlocal pos
        if pos + size > end:
            raise FrameError(f"ends before {name}")
        v = int.from_bytes(buf[pos:pos + size], "little")
        text = words(v) if callable(words) else words
        fields.append(Field(layer, pos, size, name, show or f"0x{v:0{2 * size}X}", text))
        pos += size
        return v

    if take("MAC", 2, "frame control", "data, please confirm, short addresses, one network") != 0x8861:
        raise FrameError("only data frames with short addresses are understood")
    mac_seq = take("MAC", 1, "number", "the confirmation repeats it")
    pan = take("MAC", 2, "network", "number of this Zigbee network")
    mac_dst = take("MAC", 2, "next hop", "who has to receive this frame now")
    mac_src = take("MAC", 2, "from", "who sends it on this hop")
    control = take("NWK", 2, "frame control", lambda v: "data, version 2, may look for a route" + (", encrypted" if v & 0x200 else ""))
    if control & ~0x0200 != 0x0048:
        raise FrameError("unknown network frame")
    dst = take("NWK", 2, "to", lambda v: "the bridge, always 0x0000" if v == 0 else "last receiver")
    src = take("NWK", 2, "from", "first sender")
    radius = take("NWK", 1, "radius", lambda v: f"at most {v} more hops")
    nwk_seq = take("NWK", 1, "number", "stays the same on all hops")
    if control & 0x0200:
        head = buf[9:pos]
        aux_at = pos
        if take("SEC", 1, "control", "key of the network, address follows") != 0x28:
            raise FrameError("unknown kind of security")
        counter = take("SEC", 4, "counter", "grows with every frame, an old one is refused")
        address = take("SEC", 8, "address", "long address of the sender")
        number = take("SEC", 1, "key number", "which key of the network")
        if key is None:
            raise FrameError("encrypted, the key of the network is needed")
        s = Security(key, address, counter, number)
        try:
            plain = AESCCM(key, tag_length=4).decrypt(_nonce(s), buf[pos:end], head + b"\x2d" + buf[aux_at + 1:pos])
        except InvalidTag as e:
            raise FrameError("the signature does not fit the key") from e
        buf, end = buf[:pos] + plain + buf[end - 4:], end - 4
    if take("APS", 1, "frame control", "data for one device") != 0x00:
        raise FrameError("unknown application frame")
    dst_ep = take("APS", 1, "to part", "part of the device, for example one socket of two")
    cluster = take("APS", 2, "cluster", lambda v: f"subject: {CLUSTERS.get(v, 'unknown')}")
    if take("APS", 2, "profile", "home automation") != PROFILE_HOME:
        raise FrameError("unknown profile")
    src_ep = take("APS", 1, "from part", "part of the sender")
    aps_counter = take("APS", 1, "counter", "finds repeated frames")
    if take("ZCL", 1, "frame control", "command of this cluster") != 0x01:
        raise FrameError("unknown cluster frame")
    zcl_seq = take("ZCL", 1, "number", "an answer repeats it")
    name = COMMANDS.get((cluster, take("ZCL", 1, "command", lambda v: COMMANDS.get((cluster, v), "unknown"))))
    if name is None:
        raise FrameError("unknown command")
    labels = {"level": ("brightness", "time"), "colour": ("colour x", "colour y", "time"), "white": ("warmth", "time")}.get(name, ())
    args = tuple(take("ZCL", s, label, "tenths of a second" if label == "time" else {"brightness": "0 to 254", "warmth": "million / kelvin"}.get(label, "share of 65536"))
                 for s, label in zip(PAYLOAD[name], labels, strict=True))
    if pos != end:
        raise FrameError("bytes left over")
    if control & 0x0200:
        fields.append(Field("SEC", pos, 4, "signature", data[pos:pos + 4].hex(" ").upper(), "shows that nobody changed the frame"))
        pos += 4
    fields.append(Field("MAC", pos, 2, "checksum", f"0x{int.from_bytes(data[-2:], 'little'):04X}", "finds damage from the radio"))
    return Command(name, args, pan, mac_src, mac_dst, src, dst, mac_seq, nwk_seq, aps_counter, zcl_seq, radius, src_ep, dst_ep), fields


def parse(data: bytes, key: bytes | None = None) -> Command:
    return explain(data, key)[0]


def undetected_errors(size: int) -> dict[str, int]:
    """Exact number of damages with 1 to 4 wrong bits in a frame of this size that the checksum does not see.

    The checksum is linear: the damage is unseen when the checksums of its single bits cancel each other.
    """
    bits = []
    for i in range(size * 8):
        e = bytearray(size)
        e[i // 8] = 1 << (i % 8)
        bits.append(fcs(bytes(e[:-2])) ^ int.from_bytes(e[-2:], "little"))
    n = len(bits)
    where = {b: i for i, b in enumerate(bits)}
    pairs: dict[int, int] = {}
    three = 0
    for i in range(n):
        for j in range(i):
            x = bits[i] ^ bits[j]
            pairs[x] = pairs.get(x, 0) + 1
            three += where.get(x, -1) > i
    four = sum(k * (k - 1) // 2 for k in pairs.values()) // 3   # every unseen set of four is counted in three ways
    return {"bits": n, "1": bits.count(0), "2": pairs.get(0, 0), "3": three, "4": four, "4_possible": n * (n - 1) * (n - 2) * (n - 3) // 24}
