"""Local project tools. Run from the project root."""

import argparse
import csv
import hashlib
import json
import os
import shutil
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

os.umask(0o077)
root = Path.cwd()
state = (
    Path.home() / ".luma-life/projects" / hashlib.sha256(os.fsencode(root)).hexdigest()
)
stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")


def rows(path, sheet=None):
    if path.suffix.lower() == ".xlsx":
        from openpyxl import load_workbook

        book = load_workbook(path, read_only=True, data_only=True)
        try:
            yield from (book[sheet] if sheet else book.active).values
        finally:
            book.close()
    else:
        with path.open(encoding="utf-8-sig", newline="") as f:
            sample = f.read(4096)
            f.seek(0)
            try:
                sep = csv.Sniffer().sniff(sample, delimiters=",;\t").delimiter
            except csv.Error:
                sep = ","
            yield from csv.reader(f, delimiter=sep)


def quality(a):
    data = rows(a.file, a.sheet)
    header = [str(x or "").strip() for x in next(data, [])]
    if not header or "" in header or len(set(header)) != len(header):
        sys.exit("Missing or duplicate headers")
    missing = set(a.required + a.key) - set(header)
    if missing:
        sys.exit("Missing columns: " + str(sorted(missing)))
    seen = set()
    counts = {"rows": 0, "width": 0, "blank": 0, "duplicate": 0}
    for row in data:
        counts["rows"] += 1
        if len(row) != len(header):
            counts["width"] += 1
            continue
        item = dict(zip(header, ("" if x is None else str(x).strip() for x in row)))
        if any(not item[k] for k in a.required + a.key):
            counts["blank"] += 1
        key = tuple(item[k] for k in a.key)
        if key and all(key):
            counts["duplicate"] += key in seen
            seen.add(key)
    print(json.dumps(counts))
    return int(
        not counts["rows"] or any(counts[k] for k in ("width", "blank", "duplicate"))
    )


def local(name):
    p = Path(name)
    if (
        p.is_absolute()
        or ".." in p.parts
        or not p.name
        or any(q.is_symlink() for q in (p, *p.parents))
        or any(
            x.startswith(".") or x in ("node_modules", "venv", "secrets")
            for x in p.parts
        )
    ):
        sys.exit("Use regular relative source paths")
    if p.suffix.lower() not in [
        ".py",
        ".js",
        ".cjs",
        ".mjs",
        ".ts",
        ".tsx",
        ".jsx",
        ".vue",
        ".css",
        ".scss",
        ".html",
        ".md",
        ".go",
        ".java",
        ".swift",
        ".rs",
        ".sql",
        ".rb",
        ".php",
        ".kt",
        ".dart",
        ".svelte",
        ".cs",
        ".cpp",
        ".h",
        ".sh",
    ]:
        sys.exit("Unsupported source type")
    return p


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def backup(a):
    dest = state / "backups" / stamp
    paths = list(dict.fromkeys(map(local, a.files)))
    if any(not p.is_file() or p.stat().st_size > 10_000_000 for p in paths):
        sys.exit("Missing or oversized source")
    manifest = {}
    for p in paths:
        print(p)
        if a.apply:
            target = dest / p
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, target)
            manifest[str(p)] = digest(target)
            if digest(p) != manifest[str(p)]:
                sys.exit("File changed during snapshot")
    if a.apply:
        (dest / "manifest.json").write_text(json.dumps(manifest))
        print(stamp)


def restore(a):
    if not a.snapshot.isalnum():
        sys.exit("Invalid snapshot")
    src = state / "backups" / a.snapshot
    files = json.loads((src / "manifest.json").read_text())
    for name, checksum in files.items():
        p = local(name)
        if digest(src / p) != checksum:
            sys.exit("Checksum mismatch")
        print("existing" if p.exists() else "missing", p)
    if a.apply:
        existing = [n for n in files if Path(n).exists()]
        if existing:
            backup(argparse.Namespace(files=existing, apply=True))
        for name in files:
            p = local(name)
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp = p.with_name(".luma-" + stamp)
            with tmp.open("xb") as f:
                f.write((src / p).read_bytes())
            shutil.copymode(src / p, tmp)
            tmp.replace(p)


def memory(a):
    path = state / "notes.jsonl"
    if a.save:
        state.mkdir(parents=True, exist_ok=True)
        with path.open("a") as f:
            print(
                json.dumps({"time": stamp, "note": a.save}, ensure_ascii=False), file=f
            )
    if path.exists():
        from collections import deque

        with path.open() as f:
            print("".join(deque(f, 10)))


def timings(a):
    from statistics import median

    entries = json.loads(a.file.read_text(encoding="utf-8-sig"))["log"]["entries"]
    samples = [
        e
        for e in entries
        if urlsplit(e["request"]["url"]).path == a.path
        and e["request"]["method"] == a.method
        and e["time"] >= 0
    ]
    if not samples:
        sys.exit("No matching timings")
    times = [e["time"] for e in samples]
    print(
        json.dumps(
            {
                "samples": len(times),
                "median_ms": median(times),
                "max_ms": max(times),
                "errors": sum(
                    not 200 <= e["response"]["status"] < 400 for e in samples
                ),
            }
        )
    )


def performance(a):
    if not a.sql.lstrip().lower().startswith(("select ", "with ")):
        sys.exit("Use SELECT")
    db = sqlite3.connect(a.file.resolve().as_uri() + "?mode=ro", uri=True)
    db.execute("PRAGMA query_only=ON")
    for row in db.execute("EXPLAIN QUERY PLAN " + a.sql):
        print(row[-1])


def visual(a):
    from PIL import Image, ImageChops
    from playwright.sync_api import sync_playwright

    u = urlsplit(a.url)
    if u.scheme != "http" or u.hostname not in ("localhost", "127.0.0.1", "::1"):
        sys.exit("Local HTTP only")
    a.out.mkdir(parents=True, exist_ok=False)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        for width in (390, 1440):
            page = browser.new_page(
                viewport={"width": width, "height": 900}, service_workers="block"
            )
            page.route(
                "**/*",
                lambda r: (
                    r.continue_()
                    if r.request.method in ("GET", "HEAD")
                    and urlsplit(r.request.url).netloc == u.netloc
                    else r.abort()
                ),
            )
            response = page.goto(a.url, timeout=15000)
            if not response.ok:
                sys.exit(str(response.status))
            if a.ready:
                page.locator(a.ready).first.wait_for(timeout=10000)
            page.evaluate("document.fonts.ready")
            info = page.evaluate("""() => {
              const els=[...document.querySelectorAll('body *')].filter(e=>e.offsetWidth);
              const styles=els.map(e=>getComputedStyle(e));
              return {overflow:document.documentElement.scrollWidth-innerWidth,
                clipped:els.filter((e,i)=>e.scrollWidth>e.clientWidth+1 && styles[i].overflowX==='hidden').slice(0,12).map(e=>e.id||e.tagName),
                unlabeled:els.filter(e=>e.matches('button,a[href]') && !e.innerText.trim() && !e.ariaLabel && !e.hasAttribute('aria-labelledby')).length,
                fontSizes:[...new Set(styles.map(s=>s.fontSize))],
                colors:[...new Set(styles.map(s=>s.color))].slice(0,25),
                loadMs:performance.getEntriesByType('navigation')[0].loadEventEnd}
            }""")
            path = a.out / f"{width}.png"
            page.screenshot(path=path, animations="disabled")
            if a.baseline:
                diff = ImageChops.difference(
                    Image.open(path).convert("RGB"),
                    Image.open(a.baseline / path.name).convert("RGB"),
                )
                info["changedBox"] = diff.getbbox()
                diff.save(a.out / f"{width}-diff.png")
            print(width, json.dumps(info))
            page.close()
        browser.close()


def report(a):
    from itertools import islice

    from openpyxl import Workbook
    from pptx import Presentation
    from pptx.util import Inches, Pt
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfgen.canvas import Canvas

    data = list(islice(rows(a.file, a.sheet), 102))
    if not 2 <= len(data) <= 101 or any(len(row) != 2 for row in data):
        sys.exit("Use a two-column summary with header and 1–100 metrics")
    font = Path(os.getenv("LUMA_FONT", "/System/Library/Fonts/Supplemental/Arial.ttf"))
    pdfmetrics.registerFont(TTFont("Body", str(font)))
    if any(
        pdfmetrics.stringWidth(str(x), "Body", 14) > limit
        for row in data
        for x, limit in zip(row, (320, 180))
    ):
        sys.exit("Shorten metric labels or values")
    a.out.mkdir(parents=True, exist_ok=False)
    book = Workbook()
    sheet = book.active
    sheet.freeze_panes = "A2"
    sheet.column_dimensions["A"].width = 56
    sheet.column_dimensions["B"].width = 32
    for row in data:
        sheet.append(row)
        for cell in sheet[sheet.max_row]:
            if cell.data_type == "f":
                cell.data_type = "s"
    book.save(a.out / "metrics.xlsx")
    deck = Presentation()
    pdf = Canvas(str(a.out / "metrics.pdf"), pagesize=(640, 480))
    for start in range(1, len(data), 9):
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        for i, row in enumerate([data[0]] + data[start : start + 9]):
            y = 426 - i * 42
            pdf.setFillColorRGB(*((0.05, 0.21, 0.32) if i == 0 else (0.94, 0.97, 0.98)))
            pdf.rect(32, y - 10, 576, 36, fill=1, stroke=0)
            pdf.setFillColorRGB(*((1, 1, 1) if not i else (0.05, 0.21, 0.32)))
            pdf.setFont("Body", 14)
            for x, val in zip((48, 400), row):
                txt = "" if val is None else str(val)
                pdf.drawString(x, y, txt)
                box = slide.shapes.add_textbox(
                    Inches(x / 64),
                    Inches((450 - y) / 64),
                    Inches(5.4 if x == 48 else 3.4),
                    Inches(0.5),
                )
                para = box.text_frame.paragraphs[0]
                para.text = txt
                para.font.size = Pt(15)
                para.font.bold = i == 0
        pdf.showPage()
    pdf.save()
    deck.save(a.out / "metrics.pptx")


def main():
    parser = argparse.ArgumentParser()
    cmds = parser.add_subparsers(required=True)
    for fn in (timings, quality, report, visual, backup, restore, memory, performance):
        sub = cmds.add_parser(fn.__name__)
        sub.set_defaults(run=fn)
        if fn in (timings, quality, report, performance):
            sub.add_argument("file", type=Path)
        if fn == timings:
            sub.add_argument("path")
            sub.add_argument("--method", default="GET")
        if fn in (quality, report):
            sub.add_argument("--sheet")
        if fn in (visual, report):
            sub.add_argument("out", type=Path)
        if fn in (backup, restore):
            sub.add_argument("--apply", action="store_true")
        if fn == quality:
            sub.add_argument("--key", action="append", default=[])
            sub.add_argument("--required", action="append", default=[])
        if fn == backup:
            sub.add_argument("files", nargs="+")
        if fn == restore:
            sub.add_argument("snapshot")
        if fn == memory:
            sub.add_argument("--save")
        if fn == performance:
            sub.add_argument("sql")
        if fn == visual:
            sub.add_argument("url")
            sub.add_argument("--baseline", type=Path)
            sub.add_argument("--ready")
    a = parser.parse_args()
    sys.exit(a.run(a))


if __name__ == "__main__":
    main()
