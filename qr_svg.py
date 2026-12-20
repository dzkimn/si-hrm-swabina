"""
Generator QR Code ISO/IEC 18004 (Byte Mode, Error Correction Level L, Versi 1-4)
murni Python tanpa dependensi eksternal — menghasilkan SVG presisi untuk ID Card Digital (SRS-F-02.3).
"""

from __future__ import annotations

from html import escape

# Kapasitas Versi 1-4 EC-Level L: (size, total_data_cw, ec_cw, align_centers)
_QR_SPEC = {
    1: (21, 19, 7, ()),
    2: (25, 34, 10, (6, 18)),
    3: (29, 55, 15, (6, 22)),
    4: (33, 80, 20, (6, 26)),
}

# Tabel eksponen & logaritma GF(256) polinomial 0x11D
_GF_EXP = [0] * 512
_GF_LOG = [0] * 256
_x = 1
for _i in range(255):
    _GF_EXP[_i] = _x
    _GF_EXP[_i + 255] = _x
    _GF_LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D


def _gf_mul(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 0
    return _GF_EXP[_GF_LOG[a] + _GF_LOG[b]]


def _rs_generator(ec_len: int) -> list[int]:
    poly = [1]
    for i in range(ec_len):
        nxt = [0] * (len(poly) + 1)
        factor = _GF_EXP[i]
        for j, coef in enumerate(poly):
            nxt[j] ^= coef
            nxt[j + 1] ^= _gf_mul(coef, factor)
        poly = nxt
    return poly


def _rs_encode(data: list[int], ec_len: int) -> list[int]:
    gen = _rs_generator(ec_len)
    rem = list(data) + [0] * ec_len
    for i in range(len(data)):
        coef = rem[i]
        if coef != 0:
            for j in range(len(gen)):
                rem[i + j] ^= _gf_mul(gen[j], coef)
    return rem[len(data) :]


def _choose_version(byte_len: int) -> int:
    for v in (1, 2, 3, 4):
        cap_bits = _QR_SPEC[v][1] * 8
        # Mode(4) + Count(8) + payload(8*N) <= cap_bits
        if 12 + byte_len * 8 <= cap_bits:
            return v
    raise ValueError("Payload ID Card melebihi kapasitas QR Versi 4.")


def _encode_data_codewords(payload_bytes: bytes, ver: int) -> list[int]:
    _, data_cw, ec_cw, _ = _QR_SPEC[ver]
    bits: list[int] = []

    def push(val: int, width: int) -> None:
        for shift in range(width - 1, -1, -1):
            bits.append((val >> shift) & 1)

    push(0b0100, 4)  # Byte mode indicator
    push(len(payload_bytes), 8)  # Character count indicator (v1-9 = 8 bits)
    for b in payload_bytes:
        push(b, 8)

    cap_bits = data_cw * 8
    term = min(4, cap_bits - len(bits))
    for _ in range(term):
        bits.append(0)
    while len(bits) % 8 != 0:
        bits.append(0)

    cws: list[int] = []
    for i in range(0, len(bits), 8):
        byte_val = 0
        for b in bits[i : i + 8]:
            byte_val = (byte_val << 1) | b
        cws.append(byte_val)

    pad_bytes = (0xEC, 0x11)
    idx = 0
    while len(cws) < data_cw:
        cws.append(pad_bytes[idx % 2])
        idx += 1

    ec = _rs_encode(cws, ec_cw)
    return cws + ec


def _format_bits(mask: int) -> int:
    # EC Level L = 01 (bits: 01xxx)
    data = (0b01 << 3) | (mask & 0b111)
    rem = data << 10
    poly = 0b10100110111
    for i in range(14, 9, -1):
        if (rem >> i) & 1:
            rem ^= poly << (i - 10)
    return ((data << 10) | rem) ^ 0b101010000010010


def _build_matrix(ver: int, all_cws: list[int], mask: int) -> list[list[bool]]:
    size, _, _, align = _QR_SPEC[ver]
    modules: list[list[bool | None]] = [[None] * size for _ in range(size)]
    is_func: list[list[bool]] = [[False] * size for _ in range(size)]

    def set_func(r: int, c: int, val: bool) -> None:
        modules[r][c] = val
        is_func[r][c] = True

    def draw_finder(top: int, left: int) -> None:
        for dr in range(-1, 8):
            for dc in range(-1, 8):
                r, c = top + dr, left + dc
                if not (0 <= r < size and 0 <= c < size):
                    continue
                if 0 <= dr <= 6 and 0 <= dc <= 6:
                    dark = dr in (0, 6) or dc in (0, 6) or (2 <= dr <= 4 and 2 <= dc <= 4)
                else:
                    dark = False
                set_func(r, c, dark)

    draw_finder(0, 0)
    draw_finder(0, size - 7)
    draw_finder(size - 7, 0)

    # Alignment patterns
    if align:
        for cr in align:
            for cc in align:
                if (cr == 6 and cc == 6) or (cr == 6 and cc == size - 7) or (cr == size - 7 and cc == 6):
                    continue
                for dr in range(-2, 3):
                    for dc in range(-2, 3):
                        dark = abs(dr) == 2 or abs(dc) == 2 or (dr == 0 and dc == 0)
                        set_func(cr + dr, cc + dc, dark)

    # Timing patterns
    for i in range(8, size - 8):
        val = (i % 2) == 0
        if not is_func[6][i]:
            set_func(6, i, val)
        if not is_func[i][6]:
            set_func(i, 6, val)

    # Dark module & format info placeholders
    set_func(size - 8, 8, True)
    for i in range(9):
        if not is_func[8][i]:
            set_func(8, i, False)
        if not is_func[i][8]:
            set_func(i, 8, False)
    for i in range(size - 8, size):
        if not is_func[8][i]:
            set_func(8, i, False)
    for i in range(size - 7, size):
        if not is_func[i][8]:
            set_func(i, 8, False)

    # Data bit stream + mask
    all_bits: list[int] = []
    for cw in all_cws:
        for shift in range(7, -1, -1):
            all_bits.append((cw >> shift) & 1)

    mask_fns = [
        lambda r, c: (r + c) % 2 == 0,
        lambda r, c: r % 2 == 0,
        lambda r, c: c % 3 == 0,
        lambda r, c: (r + c) % 3 == 0,
        lambda r, c: ((r // 2) + (c // 3)) % 2 == 0,
        lambda r, c: ((r * c) % 2 + (r * c) % 3) == 0,
        lambda r, c: (((r * c) % 2 + (r * c) % 3) % 2) == 0,
        lambda r, c: (((r + c) % 2 + (r * c) % 3) % 2) == 0,
    ]
    mfn = mask_fns[mask]

    bit_idx = 0
    upward = True
    col = size - 1
    while col > 0:
        if col == 6:
            col -= 1
        rows = range(size - 1, -1, -1) if upward else range(size)
        for r in rows:
            for dc in (0, -1):
                c = col + dc
                if not is_func[r][c]:
                    bit = bool(all_bits[bit_idx]) if bit_idx < len(all_bits) else False
                    bit_idx += 1
                    modules[r][c] = bit ^ mfn(r, c)
        upward = not upward
        col -= 2

    # Format bits (15-bit)
    fmt = _format_bits(mask)
    for i in range(6):
        set_func(8, i, bool((fmt >> i) & 1))
    set_func(8, 7, bool((fmt >> 6) & 1))
    set_func(8, 8, bool((fmt >> 7) & 1))
    set_func(7, 8, bool((fmt >> 8) & 1))
    for i in range(9, 15):
        set_func(14 - i, 8, bool((fmt >> i) & 1))

    for i in range(8):
        set_func(8, size - 1 - i, bool((fmt >> i) & 1))
    for i in range(8, 15):
        set_func(size - 15 + i, 8, bool((fmt >> i) & 1))

    return [[bool(cell) for cell in row] for row in modules]


def _penalty(mat: list[list[bool]]) -> int:
    n = len(mat)
    score = 0
    for r in range(n):
        run_c, prev = 0, None
        for c in range(n):
            v = mat[r][c]
            run_c = run_c + 1 if v == prev else 1
            prev = v
            if run_c == 5:
                score += 3
            elif run_c > 5:
                score += 1
    for c in range(n):
        run_c, prev = 0, None
        for r in range(n):
            v = mat[r][c]
            run_c = run_c + 1 if v == prev else 1
            prev = v
            if run_c == 5:
                score += 3
            elif run_c > 5:
                score += 1
    for r in range(n - 1):
        for c in range(n - 1):
            v = mat[r][c]
            if mat[r][c + 1] == v and mat[r + 1][c] == v and mat[r + 1][c + 1] == v:
                score += 3
    dark = sum(1 for row in mat for v in row if v)
    pct = (dark * 100) / (n * n)
    score += int(abs(pct - 50) // 5) * 10
    return score


def generate_qr_matrix(text: str) -> list[list[bool]]:
    """Bangun matriks boolean QR Code teroptimal untuk string UTF-8 (hingga ~78 byte)."""
    raw = text.encode("utf-8")[:75]
    ver = _choose_version(len(raw))
    cws = _encode_data_codewords(raw, ver)
    best_mat = None
    best_score = 10**9
    for mask in range(8):
        mat = _build_matrix(ver, cws, mask)
        sc = _penalty(mat)
        if sc < best_score:
            best_score = sc
            best_mat = mat
    return best_mat  # type: ignore[return-value]


def generate_qr_svg(text: str, size_px: int = 132, color: str = "#111827") -> str:
    """Render matriks QR Code menjadi markup SVG vektor tajam siap cetak PDF."""
    mat = generate_qr_matrix(text)
    n = len(mat)
    quiet = 2
    vb = n + quiet * 2
    rects = []
    for r in range(n):
        for c in range(n):
            if mat[r][c]:
                rects.append(f'<rect x="{c + quiet}" y="{r + quiet}" width="1" height="1"/>')
    body = "".join(rects)
    safe_label = escape(text)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {vb} {vb}" '
        f'width="{size_px}" height="{size_px}" role="img" aria-label="QR Code {safe_label}" '
        f'shape-rendering="crispEdges">'
        f'<rect width="{vb}" height="{vb}" fill="#ffffff"/>'
        f'<g fill="{color}">{body}</g>'
        f"</svg>"
    )
