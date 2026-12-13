"""Tuya IR code <-> pulse list (microseconds)."""
import base64, struct, io

def decompress(data: bytes) -> bytes:
    out = bytearray(); i = 0
    while i < len(data):
        h = data[i]; i += 1
        if h >> 5 == 0:  # literal run
            n = (h & 31) + 1
            out += data[i:i+n]; i += n
        else:
            length = h >> 5
            if length == 7:
                length += data[i]; i += 1
            length += 2
            dist = ((h & 31) << 8 | data[i]) + 1; i += 1
            for _ in range(length):
                out.append(out[-dist])
    return bytes(out)

def decode(code: str) -> list[int]:
    raw = decompress(base64.b64decode(code))
    return list(struct.unpack(f"<{len(raw)//2}H", raw))

def compress_literal(data: bytes) -> bytes:
    out = bytearray()
    for i in range(0, len(data), 32):
        chunk = data[i:i+32]
        out.append(len(chunk) - 1); out += chunk
    return bytes(out)

def encode(pulses: list[int]) -> str:
    raw = struct.pack(f"<{len(pulses)}H", *pulses)
    return base64.b64encode(compress_literal(raw)).decode()
