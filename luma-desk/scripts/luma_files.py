#!/usr/bin/env python3
"""Luma Files — Safe local folder analyzer, duplicate finder, and dry-run organizer."""

from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import sys
from collections import defaultdict
from pathlib import Path

CATEGORY_MAP = {
    "Documents": {".pdf", ".doc", ".docx", ".txt", ".md", ".rtf", ".odt", ".pages"},
    "Spreadsheets": {".xls", ".xlsx", ".csv", ".tsv", ".numbers", ".ods"},
    "Presentations": {".ppt", ".pptx", ".key", ".odp"},
    "Images": {".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".heic", ".bmp"},
    "Audio": {".mp3", ".wav", ".m4a", ".flac", ".aac", ".ogg"},
    "Video": {".mp4", ".mov", ".mkv", ".avi", ".webm"},
    "Archives": {".zip", ".tar", ".gz", ".7z", ".rar"},
    "Installers": {".dmg", ".pkg", ".exe", ".msi", ".deb"},
}


def human_size(num_bytes: int) -> str:
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024.0 or unit == "TB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024.0
    return f"{num_bytes} B"


def classify(path: Path) -> str:
    ext = path.suffix.lower()
    for category, exts in CATEGORY_MAP.items():
        if ext in exts:
            return category
    return "Other"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def iter_files(root: Path, recursive: bool) -> list[Path]:
    files = []
    for folder, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("node_modules", "__pycache__")
                   and not (Path(folder) / d).is_symlink()]
        for name in names:
            path = Path(folder) / name
            if not name.startswith(".") and not path.is_symlink() and path.is_file():
                files.append(path)
        if not recursive:
            break
    return files


def cmd_scan(args: argparse.Namespace) -> int:
    target = Path(args.path).expanduser().resolve()
    if not target.is_dir():
        print(f"[ERR] Klasör bulunamadı: {target}", file=sys.stderr)
        return 2

    files = iter_files(target, recursive=args.recursive)
    total_size = 0
    by_cat: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    sized_files: list[tuple[int, Path]] = []

    for f in files:
        try:
            st = f.stat().st_size
        except OSError:
            continue
        total_size += st
        cat = classify(f)
        by_cat[cat][0] += 1
        by_cat[cat][1] += st
        sized_files.append((st, f))

    sized_files.sort(key=lambda item: item[0], reverse=True)

    print(f"# Klasör Analizi: {target}")
    print(f"- Toplam dosya : {len(sized_files)}")
    print(f"- Toplam boyut : {human_size(total_size)}")
    if by_cat:
        print("\n## Kategori Dağılımı")
        for cat, (cnt, sz) in sorted(by_cat.items(), key=lambda kv: kv[1][1], reverse=True):
            print(f"- {cat}: {cnt} dosya ({human_size(sz)})")

    if sized_files:
        print("\n## En Büyük Dosyalar (İlk 10)")
        for sz, path in sized_files[:10]:
            rel = path.relative_to(target)
            print(f"- {human_size(sz):>9}  {rel}")
    return 0


def cmd_duplicates(args: argparse.Namespace) -> int:
    target = Path(args.path).expanduser().resolve()
    if not target.is_dir():
        print(f"[ERR] Klasör bulunamadı: {target}", file=sys.stderr)
        return 2

    files = iter_files(target, recursive=args.recursive)
    by_size: dict[int, list[Path]] = defaultdict(list)
    for f in files:
        try:
            sz = f.stat().st_size
        except OSError:
            continue
        if sz > 0:
            by_size[sz].append(f)

    groups: list[tuple[int, list[Path]]] = []
    for sz, candidates in by_size.items():
        if len(candidates) < 2:
            continue
        by_hash: dict[str, list[Path]] = defaultdict(list)
        for path in candidates:
            try:
                digest = sha256_file(path)
            except OSError:
                continue
            by_hash[digest].append(path)
        for dup_list in by_hash.values():
            if len(dup_list) >= 2:
                groups.append((sz, sorted(dup_list)))

    groups.sort(key=lambda item: item[0] * (len(item[1]) - 1), reverse=True)

    if not groups:
        print(f"[OK] Kopya dosya bulunamadı: {target}")
        return 0

    reclaimable = sum(sz * (len(paths) - 1) for sz, paths in groups)
    print(f"# Kopya Dosya Raporu: {target}")
    print(f"- Kopya grup sayısı     : {len(groups)}")
    print(f"- Kazanılabilir alan    : {human_size(reclaimable)}")
    for idx, (sz, paths) in enumerate(groups, start=1):
        print(f"\nGrup #{idx} ({human_size(sz)} x {len(paths)}):")
        for p in paths:
            print(f"  - {p.relative_to(target)}")
    return 0


def unique_destination(dest_dir: Path, filename: str) -> Path:
    candidate = dest_dir / filename
    if not candidate.exists() and not candidate.is_symlink():
        return candidate
    stem = Path(filename).stem
    suffix = Path(filename).suffix
    counter = 1
    while True:
        alt = dest_dir / f"{stem}_{counter}{suffix}"
        if not alt.exists() and not alt.is_symlink():
            return alt
        counter += 1


def cmd_plan(args: argparse.Namespace) -> int:
    target = Path(args.path).expanduser().resolve()
    if not target.is_dir():
        print(f"[ERR] Klasör bulunamadı: {target}", file=sys.stderr)
        return 2

    files = sorted(iter_files(target, recursive=False))
    if not files:
        print(f"[OK] Düzenlenecek üst düzey dosya yok: {target}")
        return 0

    for category in {classify(src) for src in files}:
        folder = target / category
        if folder.is_symlink() or (folder.exists() and not folder.is_dir()):
            print(f"[ERR] Uygun olmayan hedef klasör: {folder}", file=sys.stderr)
            return 2

    mode = "UYGULAMA" if args.apply else "ÖNİZLEME (dry-run)"
    print(f"# Düzenleme Planı [{mode}]: {target}")
    moved = 0
    for src in files:
        cat = classify(src)
        dest_dir = target / cat
        dest_path = unique_destination(dest_dir, src.name)
        print(f"- {src.name}  ->  {cat}/{dest_path.name}")
        if args.apply:
            dest_dir.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dest_path))
            moved += 1

    if args.apply:
        print(f"\n[OK] {moved} dosya kategori klasörlerine taşındı (hiçbir dosya silinmedi).")
    else:
        print("\nNot: Hiçbir dosya taşınmadı. Uygulamak için '--apply' ekleyin.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="luma-files", description="Luma Desk güvenli dosya analiz ve düzenleme aracı")
    sub = parser.add_subparsers(dest="command", required=True)

    p_scan = sub.add_parser("scan", help="Klasör ve boyut dağılımını analiz et")
    p_scan.add_argument("path", help="İncelenecek klasör yolu")
    p_scan.add_argument("-r", "--recursive", action="store_true", help="Alt klasörleri de tara")
    p_scan.set_defaults(func=cmd_scan)

    p_dup = sub.add_parser("duplicates", help="Birebir kopya dosyaları SHA-256 ile bul")
    p_dup.add_argument("path", help="İncelenecek klasör yolu")
    p_dup.add_argument("-r", "--recursive", action="store_true", help="Alt klasörleri de tara")
    p_dup.set_defaults(func=cmd_duplicates)

    p_plan = sub.add_parser("plan", help="Üst düzey dosyalar için kategori düzenleme planı oluştur")
    p_plan.add_argument("path", help="Düzenlenecek klasör yolu")
    p_plan.add_argument("--apply", action="store_true", help="Önizleme yerine dosyaları kategori klasörlerine taşı")
    p_plan.set_defaults(func=cmd_plan)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
