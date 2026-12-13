"""LG A/C IR codes (remote AKB73455713) and the Tuya IR format the blaster takes.

Bit layout, learned from the real remote on 2026-12-14 (see ir/LG_AC_NOTES.md):
27-20 0x88 | 19-18 power (0 on, 3 off) | 15 change-while-on flag |
14-12 mode | 11-8 temperature - 15 | 7-4 fan | 3-0 checksum (sum of nibbles).
Timing is LG's 28-bit format with an 8500/4250 µs header.
"""
from __future__ import annotations

import base64
import struct

MODE_COOL, MODE_DRY, MODE_FAN, MODE_AUTO = 0, 1, 2, 3
FAN_LOW, FAN_MID, FAN_HIGH, FAN_AUTO = 0, 2, 4, 5
OFF = 0x88C0051
SWING_ON = 0x8813149
SWING_OFF = 0x881315A
SWING_H_ON = 0x881316B  # 좌우 스윙, learned 2026-12-14
SWING_H_OFF = 0x881317C
JET = 0x8810089  # 파워냉방, learned 2026-12-14
AUTO_TEMP = 17  # the remote sends this temperature field in auto mode

HDR_MARK, HDR_SPACE, BIT_MARK, ONE, ZERO = 8500, 4250, 550, 1600, 550


def checksum(code: int) -> int:
    rest = code >> 4
    return sum((rest >> (4 * i)) & 0xF for i in range(4)) & 0xF


def state_code(turning_on: bool, mode: int, temp: int, fan: int) -> int:
    """Full state: sent to switch on (turning_on) or to change settings."""
    temp = max(16, min(30, temp))
    code = (0x88 << 20) | (0 if turning_on else 1 << 15) | (mode & 7) << 12 | ((temp - 15) & 0xF) << 8 | (fan & 0xF) << 4
    return code | checksum(code)


def pulses(code: int) -> list[int]:
    out = [HDR_MARK, HDR_SPACE]
    for bit in range(27, -1, -1):
        out += [BIT_MARK, ONE if code >> bit & 1 else ZERO]
    out.append(BIT_MARK)
    return out


def tuya(code: int) -> str:
    """Tuya/Moes IR code: little-endian µs durations, stored as literal runs."""
    raw = struct.pack(f"<{len(p := pulses(code))}H", *p)
    out = bytearray()
    for i in range(0, len(raw), 32):
        chunk = raw[i : i + 32]
        out.append(len(chunk) - 1)
        out += chunk
    return base64.b64encode(bytes(out)).decode()
