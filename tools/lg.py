"""LG A/C 28-bit codes: build, check, turn into pulses and back."""
HDR = {"lg": (8500, 4250), "lg2": (3200, 9900)}
BIT_MARK = {"lg": 550, "lg2": 480}
ONE, ZERO, GAP = 1600, 550, 39750

def checksum(code: int) -> int:
    v = code >> 4
    return sum((v >> (4 * i)) & 0xF for i in range(4)) & 0xF

def valid(code: int) -> bool:
    return checksum(code) == code & 0xF

def build(power_on=True, mode=0, temp=24, fan=2) -> int:
    """mode: 0 cool 1 dry 2 fan 3 auto 4 heat; fan: 0 lowest 1 low 2 mid 4 max 5 auto."""
    code = 0x88 << 20 | (0 if power_on else 3) << 18 | (mode & 7) << 12 | ((temp - 15) & 0xF) << 8 | (fan & 0xF) << 4
    return code | checksum(code)

def pulses(code: int, variant="lg2") -> list[int]:
    hm, hs = HDR[variant]; bm = BIT_MARK[variant]
    out = [hm, hs]
    for i in range(27, -1, -1):
        out += [bm, ONE if code >> i & 1 else ZERO]
    out += [bm]
    return out

def parse(p: list[int]):
    """Find a 28-bit LG frame in a pulse list -> (variant, code) or None."""
    for i in range(len(p) - 58):
        m, s = p[i], p[i + 1]
        if 7000 < m < 10000 and 3500 < s < 5000: var = "lg"
        elif 2500 < m < 4000 and 8500 < s < 11500: var = "lg2"
        else: continue
        bits = p[i + 2:i + 2 + 56]
        if len(bits) < 56: return None
        code = 0
        for k in range(28):
            code = code << 1 | (bits[2 * k + 1] > 1000)
        return var, code
    return None

def describe(code: int) -> str:
    sig = code >> 20; pw = code >> 18 & 3; mode = code >> 12 & 7; t = code >> 8 & 0xF; fan = code >> 4 & 0xF
    return f"0x{code:07X} sig={sig:02X} pw={pw} b17-15={code>>15&7} mode={mode} temp={t+15} fan={fan} sum_ok={valid(code)}"
