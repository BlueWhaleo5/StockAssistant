"""Dựng tài liệu PDF từ các chương Markdown trong chapters/.

Cần: Python có markdown-it-py, pygments, pymupdf, pandas, pyarrow; trình duyệt Chrome hoặc Edge.
    pip install markdown-it-py pygments pymupdf pandas pyarrow

Chạy từ thư mục gốc dự án:
    python docs/handbook/build.py            → docs/handbook/TaiLieu_TraderDinhLuong.pdf
    python docs/handbook/build.py --keep     → giữ lại file HTML trung gian để soi lỗi trình bày

Cú pháp mở rộng trong Markdown:
    :::loai Tiêu đề         hộp ghi chú; loai ∈ du-an, loi, bai-hoc, bai-tap, phong-van, luu-y, cong-thuc
    ...nội dung Markdown...
    :::
    {{fig:ten|Chú thích}}   hình vẽ từ figures.py
Dựng hai lượt: lượt 1 đo số trang của từng mục, lượt 2 điền số trang vào mục lục. Sau đó đóng số trang
ở chân trang, gắn bookmark và metadata bằng PyMuPDF.
"""
from __future__ import annotations

import argparse
import html
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import fitz  # PyMuPDF
from markdown_it import MarkdownIt
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import TextLexer, get_lexer_by_name
from pygments.util import ClassNotFound

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import figures  # noqa: E402

OUT = HERE / "TaiLieu_TraderDinhLuong.pdf"
TITLE = "Giao dịch định lượng: từ nền tảng đến dự án StockAssistant"
SHORT = "Giao dịch định lượng · StockAssistant"
VERSION = "Phiên bản 1.0 · 06/11/2026"
BROWSERS = [
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
]
FOOTER_FONT = Path(r"C:\Windows\Fonts\calibri.ttf")
BOX_LABELS = {"du-an": "Ứng dụng trong dự án", "loi": "Lỗi đã gặp", "bai-hoc": "Bài học", "bai-tap": "Bài tập",
              "phong-van": "Phỏng vấn", "luu-y": "Lưu ý", "cong-thuc": "Công thức"}
BOX_RE = re.compile(r"^:::([\w-]+)[ \t]*(.*?)\n(.*?)\n:::[ \t]*$", re.M | re.S)
FIG_RE = re.compile(r"^\{\{fig:(\w+)\|(.*?)\}\}[ \t]*$", re.M)


# ------------------------------------------------------------------ Markdown → HTML

def _highlight(code: str, lang: str, _attrs) -> str:
    lang = (lang or "").strip()
    classes = ["code"]
    if lang == "output":
        classes.append("output")
        body = html.escape(code)
    else:
        try:
            lexer = get_lexer_by_name(lang) if lang else TextLexer()
        except ClassNotFound:
            lexer = TextLexer()
        body = highlight(code, lexer, HtmlFormatter(nowrap=True))
    if code.count("\n") <= 28:
        classes.append("keep")
    return f'<pre class="{" ".join(classes)}"><code>{body.rstrip()}</code></pre>\n'


def _md() -> MarkdownIt:
    return MarkdownIt("commonmark", {"html": True, "highlight": _highlight}).enable(["table", "strikethrough"])


def render(text: str, headings: list | None = None, counter: list | None = None) -> str:
    """Markdown → HTML; gắn id cho h1/h2 và ghi vào headings nếu được truyền vào."""
    blocks: dict[str, str] = {}

    def box(m: re.Match) -> str:
        kind, title, body = m.group(1), m.group(2).strip(), m.group(3)
        key = f"XBOX{len(blocks)}X"
        label = BOX_LABELS.get(kind, kind)
        title_html = f'<span class="t">{render_inline(title)}</span>' if title else ""
        keep = " keep" if len(body) < 1400 else ""        # hộp vừa phải: không tách khỏi trang
        blocks[key] = (f'<div class="box {kind}{keep}"><div class="box-label">{label}{title_html}</div>'
                       f"{render(body)}</div>")
        return f"\n\n{key}\n\n"

    def fig(m: re.Match) -> str:
        key = f"XFIG{len(blocks)}X"
        svg = figures.FIGURES[m.group(1)]()
        blocks[key] = f"<figure>{svg}<figcaption>{render_inline(m.group(2))}</figcaption></figure>"
        return f"\n\n{key}\n\n"

    text = BOX_RE.sub(box, text)
    text = FIG_RE.sub(fig, text)
    md = _md()
    tokens = md.parse(text)
    if headings is not None:
        for i, tok in enumerate(tokens):
            if tok.type == "heading_open" and tok.tag in ("h1", "h2"):
                counter[0] += 1
                hid = f"s{counter[0]}"
                tok.attrSet("id", hid)
                headings.append((int(tok.tag[1]), tokens[i + 1].content, hid))
    out = md.renderer.render(tokens, md.options, {})
    for key, value in blocks.items():
        out = out.replace(f"<p>{key}</p>", value)
    out = re.sub(r'<h1 id="(s\d+)">((?:Chương \d+|Phụ lục [A-Z]))\. (.*?)</h1>',
                 r'<h1 id="\1"><span class="num">\2</span>\3</h1>', out)
    return out


def render_inline(text: str) -> str:
    return _md().renderInline(text)


# ------------------------------------------------------------------ trang bìa, mục lục, ghép

def cover() -> str:
    art = figures.vn30_drawdown().replace('class="chart"', 'class="chart" style="opacity:.55"')
    return f"""
<section class="cover">
  <div class="band"></div>
  <div class="inner">
    <div class="kicker">Tài liệu học kèm dự án</div>
    <div class="title">Giao dịch định lượng:<br>từ nền tảng đến dự án StockAssistant</div>
    <div class="sub">Kiến thức cốt lõi của một trader định lượng, cách từng khái niệm được dùng trong dự án,
    các lỗi đã gặp, bài học rút ra, bài tập chạy trên dữ liệu thật và phần chuẩn bị phỏng vấn.</div>
    <div class="learn"><b>Bạn sẽ làm được sau khi học xong:</b>
      <ul>
        <li>đọc hiểu và tự viết lại từng phần của StockAssistant;</li>
        <li>tự đánh giá một yếu tố, một mô hình, một danh mục mà không tự lừa mình;</li>
        <li>bắt đầu một dự án định lượng mới và trình bày nó trong buổi phỏng vấn.</li>
      </ul>
    </div>
  </div>
  <div class="art">{art}</div>
  <div class="meta"><span>{VERSION}</span><span>Tài liệu học tập, không phải khuyến nghị đầu tư</span></div>
</section>"""


def toc(headings: list, pages: dict[str, int]) -> str:
    rows = []
    in_appendix = False
    for level, title, hid in headings:
        if level == 1:
            in_appendix = title.startswith("Phụ lục")
        if level == 2 and in_appendix:
            continue
        pg = pages.get(hid, 0)
        rows.append(f'<a class="l{level}" href="#{hid}"><span class="tt">{render_inline(title)}</span>'
                    f'<span class="dots"></span><span class="pg">{pg if pg else "00"}</span></a>')
    return f'<section class="toc-page"><h1 class="toc-title">Mục lục</h1><nav class="toc">{"".join(rows)}</nav></section>'


def assemble(body: str, headings: list, pages: dict[str, int]) -> str:
    css = (HERE / "style.css").read_text(encoding="utf-8")
    return (f'<!doctype html><html lang="vi"><head><meta charset="utf-8"><title>{html.escape(TITLE)}</title>'
            f"<style>{css}</style></head><body>{cover()}{toc(headings, pages)}{body}</body></html>")


# ------------------------------------------------------------------ PDF

def browser() -> Path:
    for p in BROWSERS:
        if p.exists():
            return p
    found = shutil.which("chrome") or shutil.which("msedge") or shutil.which("chromium")
    if not found:
        sys.exit("Không tìm thấy Chrome hoặc Edge")
    return Path(found)


def print_pdf(html_text: str, workdir: Path, name: str) -> Path:
    src = workdir / f"{name}.html"
    src.write_text(html_text, encoding="utf-8")
    pdf = workdir / f"{name}.pdf"
    cmd = [str(browser()), "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
           "--disable-extensions", f"--user-data-dir={workdir / 'profile'}", "--no-pdf-header-footer",
           "--virtual-time-budget=20000", f"--print-to-pdf={pdf}", src.as_uri()]
    subprocess.run(cmd, check=True, timeout=300, capture_output=True)
    if not pdf.exists():
        sys.exit("Trình duyệt không tạo được PDF")
    return pdf


def heading_pages(pdf: Path, headings: list) -> dict[str, int]:
    """Số trang (bắt đầu từ 1) của từng mục, đọc từ liên kết trong mục lục của bản dựng lượt 1."""
    doc = fitz.open(pdf)
    wanted = [hid for level, title, hid in headings
              if not (level == 2 and _appendix_of(headings, hid))]
    links = []
    for pno in range(1, min(8, doc.page_count)):           # mục lục nằm ngay sau trang bìa
        page = doc[pno]
        for link in page.get_links():
            if link.get("kind") in (fitz.LINK_GOTO, fitz.LINK_NAMED):
                links.append((pno, link["from"].y0, link))
    links.sort(key=lambda t: (t[0], t[1]))
    pages: dict[str, int] = {}
    named = {}
    try:
        named = doc.resolve_names()
    except Exception:  # noqa: BLE001 - PyMuPDF cũ
        pass
    for hid, (_, _, link) in zip(wanted, links):
        if link.get("kind") == fitz.LINK_GOTO and link.get("page", -1) >= 0:
            pages[hid] = link["page"] + 1
        else:
            name = link.get("nameddest") or link.get("name") or hid
            if name in named:
                pages[hid] = named[name]["page"] + 1
    if len(pages) != len(wanted):
        print(f"Cảnh báo: chỉ xác định được số trang của {len(pages)}/{len(wanted)} mục", file=sys.stderr)
    return pages


def _appendix_of(headings: list, hid: str) -> bool:
    current = False
    for level, title, h in headings:
        if level == 1:
            current = title.startswith("Phụ lục")
        if h == hid:
            return current
    return False


def finish(pdf: Path, headings: list, pages: dict[str, int], out: Path) -> int:
    doc = fitz.open(pdf)
    chapters = sorted((pages[hid], re.sub(r"^(Chương \d+|Phụ lục [A-Z])\. ", r"\1 · ", title))
                      for level, title, hid in headings if level == 1 and hid in pages)
    font = fitz.Font(fontfile=str(FOOTER_FONT)) if FOOTER_FONT.exists() else fitz.Font("helv")
    for pno in range(1, doc.page_count):                   # trang bìa không đánh số
        page = doc[pno]
        w, h = page.rect.width, page.rect.height
        current = [t for p, t in chapters if p <= pno + 1]
        left = current[-1] if current else SHORT
        if len(left) > 80:
            left = left[:78] + "…"
        num = str(pno + 1)
        y = h - 9.5 * 72 / 25.4
        kw = {"fontsize": 8, "color": (0.45, 0.45, 0.43)}
        if FOOTER_FONT.exists():
            kw.update(fontname="calibri", fontfile=str(FOOTER_FONT))
        page.insert_text((18 * 72 / 25.4, y), left, **kw)
        page.insert_text((w - 18 * 72 / 25.4 - font.text_length(num, 8), y), num, **kw)
    outline = []
    for level, title, hid in headings:
        if hid in pages and not (level == 2 and _appendix_of(headings, hid)):
            outline.append([level, title.replace("**", ""), pages[hid]])
    doc.set_toc(outline)
    doc.set_metadata({"title": TITLE, "author": "StockAssistant", "subject": "Tài liệu học giao dịch định lượng",
                      "keywords": "quant, HOSE, backtest, factor, LightGBM, StockAssistant",
                      "creator": "docs/handbook/build.py", "producer": "Chrome + PyMuPDF"})
    doc.save(out, garbage=4, deflate=True)
    return doc.page_count


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", action="store_true", help="giữ thư mục tạm chứa HTML/PDF trung gian")
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()

    headings: list = []
    counter = [0]
    parts = [render(p.read_text(encoding="utf-8"), headings, counter)
             for p in sorted((HERE / "chapters").glob("*.md"))]
    body = "\n".join(parts)

    workdir = Path(tempfile.mkdtemp(prefix="handbook_"))
    try:
        first = print_pdf(assemble(body, headings, {}), workdir, "pass1")
        pages = heading_pages(first, headings)
        second = print_pdf(assemble(body, headings, pages), workdir, "pass2")
        check = heading_pages(second, headings)
        if check != pages:
            print("Cảnh báo: số trang thay đổi giữa hai lượt, dựng thêm một lượt", file=sys.stderr)
            pages = check
            second = print_pdf(assemble(body, headings, pages), workdir, "pass3")
        n = finish(second, headings, pages, Path(args.out))
        print(f"Đã tạo {args.out}: {n} trang, {len([h for h in headings if h[0] == 1])} chương/phụ lục")
    finally:
        if args.keep:
            print(f"File trung gian: {workdir}")
        else:
            shutil.rmtree(workdir, ignore_errors=True)


if __name__ == "__main__":
    main()
