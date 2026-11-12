"""Biểu đồ SVG cho tài liệu (không cần matplotlib): cột, cột nhóm, đường, sơ đồ walk-forward, sơ đồ luồng.

Quy ước theo hướng dẫn vẽ biểu đồ của dự án:
- màu dữ liệu: xanh #2a78d6 (chuỗi 1), cam #eb6834 (chuỗi 2); số âm/dương dùng cặp phân kỳ xanh ↔ đỏ;
- chữ luôn dùng màu chữ, không dùng màu dữ liệu; lưới mảnh 1px, liền nét;
- cột rộng tối đa 24px, đầu cột bo 4px, gốc cột vuông; khe 2px giữa các cột sát nhau;
- chỉ ghi số ở vài cột quan trọng, phần còn lại đọc bằng trục và bảng số liệu trong bài.
"""
from __future__ import annotations

import html
import math

INK, INK2, MUTED, GRID, BASE = "#0b0b0b", "#52514e", "#8a8984", "#e6e5e1", "#9b9a95"
BLUE, ORANGE, RED, GRAY = "#2a78d6", "#eb6834", "#e34948", "#c9c8c2"
LIGHT_BLUE, LIGHT_GRAY = "#9ec5f4", "#e9e8e4"
FONT = "Calibri, 'Segoe UI', Arial, sans-serif"


def vn(x: float, d: int = 1, sign: bool = False, unit: str = "") -> str:
    """Số kiểu Việt Nam: dấu phẩy thập phân, dấu trừ thật."""
    s = f"{x:+.{d}f}" if sign else f"{x:.{d}f}"
    return s.replace("-", "−").replace(".", ",") + unit


def _esc(s: str) -> str:
    return html.escape(str(s), quote=True)


def _nice_ticks(lo: float, hi: float, n: int = 5) -> list[float]:
    span = hi - lo or abs(hi) or 1.0
    raw = span / n
    mag = 10 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)
    start = math.floor(lo / step) * step
    ticks, t = [], start
    while t <= hi + step * 1e-9:
        ticks.append(round(t, 10))
        t += step
    if ticks[0] > lo:
        ticks.insert(0, ticks[0] - step)
    if ticks[-1] < hi:
        ticks.append(ticks[-1] + step)
    return ticks


def _svg(w: int, h: int, body: list[str], label: str) -> str:
    return (f'<svg class="chart" viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="{_esc(label)}" '
            f'xmlns="http://www.w3.org/2000/svg" style="font-family:{FONT}">' + "".join(body) + "</svg>")


def _text(x, y, s, size=11, color=INK2, anchor="middle", weight="normal", baseline="auto") -> str:
    lines = str(s).split("\n")
    out = []
    for k, line in enumerate(lines):
        dy = (k - (len(lines) - 1) / 2) * (size + 2) if baseline == "middle" else k * (size + 2)
        out.append(f'<text x="{x:.1f}" y="{y + dy:.1f}" font-size="{size}" fill="{color}" text-anchor="{anchor}" '
                   f'font-weight="{weight}"' + (' dominant-baseline="middle"' if baseline == "middle" else "")
                   + f">{_esc(line)}</text>")
    return "".join(out)


def _bar_path(x: float, w: float, y0: float, y1: float, r: float = 4.0) -> str:
    """Cột từ đường gốc y0 tới y1, bo tròn ở đầu (phía y1), gốc vuông."""
    h = abs(y1 - y0)
    r = min(r, w / 2, h)
    if y1 <= y0:   # cột dương: đầu ở trên
        return (f"M{x:.1f},{y0:.1f} L{x:.1f},{y1 + r:.1f} Q{x:.1f},{y1:.1f} {x + r:.1f},{y1:.1f} "
                f"L{x + w - r:.1f},{y1:.1f} Q{x + w:.1f},{y1:.1f} {x + w:.1f},{y1 + r:.1f} L{x + w:.1f},{y0:.1f} Z")
    return (f"M{x:.1f},{y0:.1f} L{x:.1f},{y1 - r:.1f} Q{x:.1f},{y1:.1f} {x + r:.1f},{y1:.1f} "
            f"L{x + w - r:.1f},{y1:.1f} Q{x + w:.1f},{y1:.1f} {x + w:.1f},{y1 - r:.1f} L{x + w:.1f},{y0:.1f} Z")


class _Frame:
    """Khung trục tung chung: tính toạ độ, vẽ lưới và nhãn trục."""

    def __init__(self, w, h, lo, hi, unit="", decimals=0, left=46, right=14, top=18, bottom=40, ticks=None):
        self.w, self.h, self.unit, self.decimals = w, h, unit, decimals
        self.left, self.right, self.top, self.bottom = left, right, top, bottom
        self.ticks = ticks or _nice_ticks(min(lo, 0), max(hi, 0))
        self.lo, self.hi = self.ticks[0], self.ticks[-1]

    @property
    def plot_w(self):
        return self.w - self.left - self.right

    def y(self, v):
        return self.top + (self.hi - v) / (self.hi - self.lo) * (self.h - self.top - self.bottom)

    def axis(self) -> list[str]:
        out = []
        for t in self.ticks:
            y = self.y(t)
            color = BASE if abs(t) < 1e-12 else GRID
            out.append(f'<line x1="{self.left}" x2="{self.w - self.right}" y1="{y:.1f}" y2="{y:.1f}" '
                       f'stroke="{color}" stroke-width="1"/>')
            out.append(_text(self.left - 6, y + 4, vn(t, self.decimals, unit=self.unit), 10.5, MUTED, "end"))
        return out


def bars(items: list[tuple[str, float]], *, unit="%", decimals=1, tick_decimals=0, label=(), ref=None,
         ref_pos="right", colors="diverging", width=640, height=230, label_text="", ticks=None) -> str:
    """Biểu đồ cột một chuỗi. label: chỉ số các cột ghi số; ref: (giá trị, chú thích) cho đường tham chiếu.

    ref_pos="legend" đưa chú thích đường tham chiếu lên đầu biểu đồ, dùng khi cột cao che mất chỗ ghi ở cuối đường.
    """
    values = [v for _, v in items] + ([ref[0]] if ref else [])
    top = 34 if ref and ref_pos == "legend" else 18
    f = _Frame(width, height, min(values), max(values), unit, tick_decimals, ticks=ticks, top=top)
    body = f.axis()
    slot = f.plot_w / len(items)
    bw = min(24.0, slot * 0.55)
    for i, (name, v) in enumerate(items):
        x = f.left + slot * i + (slot - bw) / 2
        color = (BLUE if v >= 0 else RED) if colors == "diverging" else colors
        body.append(f'<path d="{_bar_path(x, bw, f.y(0), f.y(v))}" fill="{color}"/>')
        body.append(_text(x + bw / 2, height - f.bottom + 16, name, 11, INK2))
        if i in label:
            y = f.y(v) - 6 if v >= 0 else f.y(v) + 15
            body.append(_text(x + bw / 2, y, vn(v, decimals, sign=True, unit=unit), 11, INK, weight="bold"))
    if ref:
        y = f.y(ref[0])
        body.append(f'<line x1="{f.left}" x2="{width - f.right}" y1="{y:.1f}" y2="{y:.1f}" stroke="{INK2}" '
                    f'stroke-width="1.5"/>')
        if ref_pos == "legend":
            body.append(f'<line x1="{f.left}" x2="{f.left + 18}" y1="13" y2="13" stroke="{INK2}" stroke-width="1.5"/>')
            body.append(_text(f.left + 24, 17, ref[1], 11, INK2, "start"))
        else:
            body.append(_text(width - f.right, y - 6, ref[1], 11, INK, "end", "bold"))
    return _svg(width, height, body, label_text)


def grouped(categories: list[str], series: list[tuple[str, list[float]]], *, unit="%", decimals=1,
            tick_decimals=0, label=(), width=640, height=250, label_text="", ticks=None) -> str:
    """Cột nhóm, tối đa 2–3 chuỗi. label: các cặp (chuỗi, chỉ số) được ghi số."""
    palette = [BLUE, ORANGE, "#1baf7a"]
    allv = [v for _, vals in series for v in vals]
    f = _Frame(width, height, min(allv), max(allv), unit, tick_decimals, top=34, ticks=ticks)
    body = f.axis()
    lx = f.left
    for k, (name, _) in enumerate(series):         # chú giải ở trên, chữ màu chữ, ô màu đánh dấu chuỗi
        body.append(f'<rect x="{lx}" y="8" width="10" height="10" rx="2" fill="{palette[k]}"/>')
        body.append(_text(lx + 15, 17, name, 11, INK2, "start"))
        lx += 15 + len(name) * 5.6 + 22
    slot = f.plot_w / len(categories)
    n = len(series)
    bw = min(20.0, (slot * 0.7 - 2 * (n - 1)) / n)
    group_w = n * bw + 2 * (n - 1)
    for i, cat in enumerate(categories):
        x0 = f.left + slot * i + (slot - group_w) / 2
        for k, (_, vals) in enumerate(series):
            v = vals[i]
            x = x0 + k * (bw + 2)
            body.append(f'<path d="{_bar_path(x, bw, f.y(0), f.y(v))}" fill="{palette[k]}"/>')
            if (k, i) in label:
                y = f.y(v) - 5 if v >= 0 else f.y(v) + 14
                body.append(_text(x + bw / 2, y, vn(v, decimals, sign=True, unit=unit), 10.5, INK, weight="bold"))
        body.append(_text(x0 + group_w / 2, height - f.bottom + 16, cat, 11, INK2))
    return _svg(width, height, body, label_text)


def small_multiples(panels: list[tuple[str, list[tuple[str, float]]]], *, unit="%", decimals=1, ticks=None,
                    width=640, height=200, label_text="") -> str:
    """Nhiều biểu đồ cột nhỏ cạnh nhau, dùng chung một trục tung để so sánh công bằng."""
    allv = [v for _, items in panels for _, v in items]
    ticks = ticks or _nice_ticks(min(min(allv), 0), max(allv))
    gap, left = 16, 44
    pw = (width - left - gap * (len(panels) - 1) - 8) / len(panels)
    f = _Frame(width, height, ticks[0], ticks[-1], unit, 0, left=left, right=8, top=30, bottom=38, ticks=ticks)
    body = f.axis()
    for p, (title, items) in enumerate(panels):
        px = left + p * (pw + gap)
        body.append(_text(px + pw / 2, 16, title, 11.5, INK, weight="bold"))
        slot = pw / len(items)
        bw = min(22.0, slot * 0.55)
        for i, (name, v) in enumerate(items):
            x = px + slot * i + (slot - bw) / 2
            body.append(f'<path d="{_bar_path(x, bw, f.y(0), f.y(v))}" fill="{BLUE if v >= 0 else RED}"/>')
            body.append(_text(x + bw / 2, height - f.bottom + 15, name, 10.5, INK2))
            y = f.y(v) - 5 if v >= 0 else f.y(v) + 14
            body.append(_text(x + bw / 2, y, vn(v, decimals, unit=unit), 10, INK))
    return _svg(width, height, body, label_text)


def area(dates: list, values: list[float], *, unit="%", note=None, width=640, height=220, label_text="",
         ticks=None) -> str:
    """Đường + vùng tô nhạt (ví dụ đường sụt giảm). dates: pandas Timestamp; note: (chỉ số, chú thích)."""
    f = _Frame(width, height, min(values), max(values + [0]), unit, 0, bottom=28, ticks=ticks)
    body = f.axis()
    t0, t1 = dates[0].value, dates[-1].value

    def x(d):
        return f.left + (d.value - t0) / (t1 - t0) * f.plot_w

    pts = " ".join(f"{x(d):.1f},{f.y(v):.1f}" for d, v in zip(dates, values))
    body.append(f'<polygon points="{x(dates[0]):.1f},{f.y(0):.1f} {pts} {x(dates[-1]):.1f},{f.y(0):.1f}" '
                f'fill="{BLUE}" fill-opacity="0.14"/>')
    body.append(f'<polyline points="{pts}" fill="none" stroke="{BLUE}" stroke-width="1.6" stroke-linejoin="round"/>')
    for year in range(dates[0].year + 1, dates[-1].year + 1):
        import pandas as pd
        xx = x(pd.Timestamp(f"{year}-01-01"))
        body.append(_text(xx, height - 10, str(year), 10.5, MUTED))
    if note:
        i, text = note
        cx, cy = x(dates[i]), f.y(values[i])
        body.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="4" fill="{BLUE}" stroke="#ffffff" stroke-width="2"/>')
        body.append(_text(cx + 8, cy + 4, text, 11, INK, "start", "bold"))
    return _svg(width, height, body, label_text)


def walk_forward(folds: list[tuple], *, width=640, label_text="") -> str:
    """folds: (train_start, train_end, test_start, test_end) dạng pandas Timestamp."""
    import pandas as pd
    left, right, top, row, gap = 54, 12, 30, 11, 5
    height = top + len(folds) * (row + gap) + 26
    t0 = pd.Timestamp(f"{folds[0][0].year}-01-01").value
    t1 = pd.Timestamp(f"{folds[-1][3].year + 1}-01-01").value

    def x(d):
        return left + (d.value - t0) / (t1 - t0) * (width - left - right)

    body = []
    legend = [("Train (3 năm)", LIGHT_BLUE), ("Khoảng đệm 11 phiên", INK2), ("Test (6 tháng, ngoài mẫu)", ORANGE)]
    lx = left
    for name, color in legend:
        body.append(f'<rect x="{lx}" y="8" width="10" height="10" rx="2" fill="{color}"/>')
        body.append(_text(lx + 15, 17, name, 11, INK2, "start"))
        lx += 15 + len(name) * 5.6 + 24
    for year in range(pd.Timestamp(t0).year, pd.Timestamp(t1).year + 1):
        xx = x(pd.Timestamp(f"{year}-01-01"))
        body.append(f'<line x1="{xx:.1f}" x2="{xx:.1f}" y1="{top - 4}" y2="{height - 22}" stroke="{GRID}"/>')
        body.append(_text(xx, height - 8, str(year), 10.5, MUTED))
    for k, (a, b, c, d) in enumerate(folds):
        y = top + k * (row + gap)
        body.append(_text(left - 8, y + row - 2, f"Fold {k + 1}", 10.5, INK2, "end"))
        body.append(f'<rect x="{x(a):.1f}" y="{y}" width="{x(b) - x(a):.1f}" height="{row}" rx="2" fill="{LIGHT_BLUE}"/>')
        body.append(f'<rect x="{x(b) + 1:.1f}" y="{y + row / 2 - 1:.1f}" width="{max(x(c) - x(b) - 2, 1):.1f}" '
                    f'height="2" fill="{INK2}"/>')
        body.append(f'<rect x="{x(c):.1f}" y="{y}" width="{max(x(d) - x(c), 2):.1f}" height="{row}" rx="2" '
                    f'fill="{ORANGE}"/>')
    return _svg(width, height, body, label_text)


def flow(rows: list[list[tuple[str, str]]], *, width=640, label_text="", box_h=50) -> str:
    """Sơ đồ luồng nhiều hàng; mỗi bước (tiêu đề, dòng phụ). Hàng sau nối từ cuối hàng trước bằng đường gấp khúc."""
    gap_x, gap_y, top = 18, 30, 6
    n = max(len(r) for r in rows)
    bw = (width - 4 - gap_x * (n - 1)) / n
    height = top + len(rows) * box_h + (len(rows) - 1) * gap_y + 6
    body = [f'<defs><marker id="arr" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" '
            f'orient="auto"><path d="M0,0 L8,4 L0,8 Z" fill="{INK2}"/></marker></defs>']
    centers = []
    for r, steps in enumerate(rows):
        y = top + r * (box_h + gap_y)
        for i, (title, sub) in enumerate(steps):
            x = 2 + i * (bw + gap_x)
            body.append(f'<rect x="{x:.1f}" y="{y}" width="{bw:.1f}" height="{box_h}" rx="6" fill="#f4f3ef" '
                        f'stroke="{GRID}" stroke-width="1"/>')
            body.append(_text(x + bw / 2, y + 20, title, 11.5, INK, weight="bold"))
            body.append(_text(x + bw / 2, y + 36, sub, 10, INK2))
            if i:
                body.append(f'<line x1="{x - gap_x + 2:.1f}" x2="{x - 3:.1f}" y1="{y + box_h / 2}" '
                            f'y2="{y + box_h / 2}" stroke="{INK2}" stroke-width="1.3" marker-end="url(#arr)"/>')
            centers.append((r, i, x, y))
        if r:
            last = [c for c in centers if c[0] == r - 1][-1]
            first = [c for c in centers if c[0] == r][0]
            x1, y1 = last[2] + bw / 2, last[3] + box_h
            x2, y2 = first[2] + bw / 2, first[3]
            ym = y1 + gap_y / 2
            body.append(f'<path d="M{x1:.1f},{y1} L{x1:.1f},{ym:.1f} L{x2:.1f},{ym:.1f} L{x2:.1f},{y2 - 3}" '
                        f'fill="none" stroke="{INK2}" stroke-width="1.3" marker-end="url(#arr)"/>')
    return _svg(width, height, body, label_text)
