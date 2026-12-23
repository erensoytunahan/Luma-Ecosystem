#!/usr/bin/env python3
"""Luma Voice DNA — Local-first personal writing style fingerprint & card builder.

Pure Python 3.9+ stdlib. Never stores raw user prose in `voice_dna.json`; saves
only numerical/structural style metrics and PII-checked short user rules so any
connected AI (Claude, Codex, Cursor, Antigravity) can align with the author's
authentic voice without using detector-bypass or "humanizer" tricks.
"""

from __future__ import annotations

import datetime as dt
import json
import math
import os
import re
import stat
import sys
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any

_SCRIPT_DIR = str(Path(__file__).resolve().parent)
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

import luma_memory  # noqa: E402

STYLE_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")
MAX_SAMPLE_BYTES = 512_000
MAX_RULE_BYTES = 240
MAX_RULES_PER_STYLE = 20

TR_TRANSITIONS: tuple[str, ...] = (
    "ancak", "fakat", "ama", "yani", "dolayısıyla", "özellikle",
    "pratikte", "kısaca", "sonuçta", "örneğin", "üstelik", "bununla birlikte",
    "ayrıca", "öte yandan", "açıkçası",
)

EN_TRANSITIONS: tuple[str, ...] = (
    "however", "though", "still", "therefore", "specifically", "in practice",
    "shortly", "for example", "moreover", "on the other hand", "meanwhile",
    "instead", "actually", "overall", "because",
)

_TR_CHARS_RE = re.compile(r"[çğıöşüÇĞİÖŞÜ]")
_FENCE_RE = re.compile(r"^\s*(```|~~~)")
_LIST_ITEM_RE = re.compile(r"^\s*(?:[-*+]|\d+\.)\s+")
_HEADING_RE = re.compile(r"^\s*#{1,6}\s+")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")
_WORD_RE = re.compile(r"[A-Za-zÇĞİÖŞÜçğıöşü0-9]+")
_FIRST_SING_RE = re.compile(r"\b(?:ben|benim|bana|bende|i|my|me)\b", re.IGNORECASE)
_FIRST_PLUR_RE = re.compile(r"\b(?:biz|bizim|bize|bizde|we|our|us)\b", re.IGNORECASE)

_EMAIL_RE = re.compile(r"[^\s@<>\"'(),;:/\\]{1,64}@[^\s@<>\"'(),;:/\\]{1,253}\.[^\s@<>\"'(),;:/\\.]{2,24}")
_HOME_PATH_RE = re.compile(r"(?:/Users/[^/\s\"']+|/home/[^/\s\"']+)")
_CRED_RE = re.compile(r"\b(?:sk-[A-Za-z0-9_-]{12,}|ghp_[A-Za-z0-9]{12,}|AKIA[0-9A-Z]{12,})\b")


def _redact_pii(value: str) -> str:
    out = _EMAIL_RE.sub("[REDACTED_EMAIL]", value)
    out = _HOME_PATH_RE.sub("/Users/[REDACTED]", out)
    out = _CRED_RE.sub("[REDACTED_SECRET]", out)
    return out


def _tr_lower(value: str) -> str:
    return value.replace("İ", "i").replace("I", "ı").lower()


def _detect_lang(text: str, requested: str = "auto") -> str:
    if requested in ("tr", "en"):
        return requested
    if _TR_CHARS_RE.search(text):
        return "tr"
    low = _tr_lower(text)
    tr_hits = sum(1 for kw in (" ve ", " bir ", " için ", " olan ", " bu ", " ile ") if kw in low)
    en_hits = sum(1 for kw in (" the ", " and ", " for ", " with ", " that ", " this ") if kw in low)
    return "tr" if tr_hits > en_hits else "en"


def _strip_code_blocks(text: str) -> str:
    out: list[str] = []
    in_fence = False
    marker = ""
    for line in str(text or "").splitlines():
        m = _FENCE_RE.match(line)
        if m:
            tok = m.group(1)
            if not in_fence:
                in_fence = True
                marker = tok
            elif tok == marker:
                in_fence = False
                marker = ""
            continue
        if not in_fence:
            out.append(line)
    return "\n".join(out)


def _contains_pii(value: str) -> bool:
    return bool(
        _EMAIL_RE.search(value)
        or _HOME_PATH_RE.search(value)
        or _CRED_RE.search(value)
    )


def validate_style(style: str = "default") -> str:
    clean = (style or "default").strip().lower()
    if not clean:
        return "default"
    if not STYLE_RE.match(clean):
        raise ValueError(f"Invalid voice style '{style}'. Use lowercase letters, digits, '-' or '_' (max 32 chars).")
    return clean


def voice_path() -> Path:
    path = luma_memory.state_dir() / "voice_dna.json"
    if path.is_symlink():
        raise ValueError("Refusing to access symlinked voice_dna.json.")
    return path


def load_store() -> dict[str, Any]:
    path = luma_memory.state_dir() / "voice_dna.json"
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(str(path), flags)
    except FileNotFoundError:
        return {"version": 1, "styles": {}}
    except OSError as exc:
        raise ValueError("voice_dna.json is unreadable or a symlink; refusing to overwrite.") from exc
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise ValueError("voice_dna.json is not a regular file; refusing to overwrite.")
        chunks: list[bytes] = []
        while True:
            chunk = os.read(fd, 65_536)
            if not chunk:
                break
            chunks.append(chunk)
        raw = b"".join(chunks).decode("utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise ValueError("voice_dna.json could not be decoded; refusing to overwrite.") from exc
    finally:
        os.close(fd)

    try:
        data = json.loads(raw)
    except ValueError as exc:
        raise ValueError("voice_dna.json contains invalid JSON; refusing to overwrite.") from exc
    if not isinstance(data, dict) or not isinstance(data.get("styles"), dict):
        raise ValueError("voice_dna.json has an invalid schema; refusing to overwrite.")
    return data


def _save_store(store: dict[str, Any]) -> None:
    path = voice_path()
    encoded = json.dumps(store, indent=2, ensure_ascii=False) + "\n"
    fd, tmp_name = tempfile.mkstemp(prefix=".voice.", suffix=".tmp", dir=str(path.parent))
    try:
        if os.name == "posix" and hasattr(os, "fchmod"):
            os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(encoded)
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            try:
                os.unlink(tmp_name)
            except OSError:
                pass


def extract_metrics(text: str, *, lang: str = "auto") -> dict[str, Any]:
    raw = str(text or "")
    if len(raw.encode("utf-8")) > MAX_SAMPLE_BYTES:
        raise ValueError(f"Sample text exceeds size limit ({MAX_SAMPLE_BYTES} bytes).")
    prose = _strip_code_blocks(raw)
    detected_lang = _detect_lang(prose, lang)

    non_empty_lines = [ln for ln in prose.splitlines() if ln.strip() and not _HEADING_RE.match(ln)]
    bullet_lines = sum(1 for ln in non_empty_lines if _LIST_ITEM_RE.match(ln))
    bullet_ratio = round(bullet_lines / len(non_empty_lines), 3) if non_empty_lines else 0.0

    # Paragraphs split on blank lines
    paragraphs: list[str] = []
    cur: list[str] = []
    for ln in prose.splitlines():
        if not ln.strip():
            if cur:
                paragraphs.append(" ".join(cur))
                cur = []
            continue
        if _HEADING_RE.match(ln):
            if cur:
                paragraphs.append(" ".join(cur))
                cur = []
            continue
        cur.append(ln.strip())
    if cur:
        paragraphs.append(" ".join(cur))

    words = [_tr_lower(w) for w in _WORD_RE.findall(prose)]
    word_count = len(words)
    unique_count = len(set(words))
    lexical_diversity = round(unique_count / word_count, 3) if word_count else 0.0

    sent_lengths: list[int] = []
    para_sent_counts: list[int] = []
    for para in paragraphs:
        sents = [s.strip() for s in _SENTENCE_SPLIT_RE.split(para) if len(_WORD_RE.findall(s)) >= 2]
        if sents:
            para_sent_counts.append(len(sents))
            for s in sents:
                sent_lengths.append(len(_WORD_RE.findall(s)))

    sentence_count = len(sent_lengths)
    avg_sent = round(sum(sent_lengths) / sentence_count, 2) if sentence_count else 0.0
    if sentence_count >= 2:
        var = sum((x - avg_sent) ** 2 for x in sent_lengths) / sentence_count
        stdev = round(math.sqrt(var), 2)
    else:
        stdev = 0.0

    short_ratio = round(sum(1 for x in sent_lengths if x <= 8) / sentence_count, 3) if sentence_count else 0.0
    long_ratio = round(sum(1 for x in sent_lengths if x >= 22) / sentence_count, 3) if sentence_count else 0.0
    avg_sents_para = round(sum(para_sent_counts) / len(para_sent_counts), 2) if para_sent_counts else 0.0

    scale = 1000.0 / max(1, word_count)
    em_dash_per_1k = round(prose.count("—") * scale, 2)
    colon_per_1k = round(prose.count(":") * scale, 2)
    paren_per_1k = round(prose.count("(") * scale, 2)
    question_per_1k = round(prose.count("?") * scale, 2)

    low_prose = _tr_lower(prose)
    sing_hits = len(_FIRST_SING_RE.findall(low_prose))
    plur_hits = len(_FIRST_PLUR_RE.findall(low_prose))
    if sing_hits >= 2 and sing_hits > plur_hits * 1.2:
        perspective = "first_singular"
    elif plur_hits >= 2 and plur_hits >= sing_hits:
        perspective = "first_plural"
    else:
        perspective = "impersonal"

    lexicon = TR_TRANSITIONS if detected_lang == "tr" else EN_TRANSITIONS
    trans_counts: Counter[str] = Counter()
    for phrase in lexicon:
        cnt = len(re.findall(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", low_prose))
        if cnt > 0:
            trans_counts[phrase] = cnt
    top_transitions = [p for p, _ in trans_counts.most_common(5)]

    return {
        "lang": detected_lang,
        "word_count": word_count,
        "sentence_count": sentence_count,
        "paragraph_count": len(paragraphs),
        "avg_sentence_words": avg_sent,
        "sentence_stdev": stdev,
        "short_sentence_ratio": short_ratio,
        "long_sentence_ratio": long_ratio,
        "avg_sentences_per_paragraph": avg_sents_para,
        "bullet_line_ratio": bullet_ratio,
        "em_dash_per_1k": em_dash_per_1k,
        "colon_per_1k": colon_per_1k,
        "paren_per_1k": paren_per_1k,
        "question_per_1k": question_per_1k,
        "lexical_diversity": lexical_diversity,
        "perspective": perspective,
        "top_transitions": top_transitions,
    }


def learn_from_texts(
    texts: list[str],
    *,
    style: str = "default",
    lang: str = "auto",
) -> dict[str, Any]:
    style_key = validate_style(style)
    cleaned = [str(t or "") for t in texts if str(t or "").strip()]
    if not cleaned:
        raise ValueError("Provide at least one non-empty writing sample.")
    merged = "\n\n".join(cleaned)
    if len(merged.encode("utf-8")) > MAX_SAMPLE_BYTES:
        raise ValueError(f"Combined samples exceed size limit ({MAX_SAMPLE_BYTES} bytes).")

    metrics = extract_metrics(merged, lang=lang)
    if metrics["word_count"] < 20:
        raise ValueError("Need at least 20 words of writing samples to learn a Voice DNA profile.")

    store = load_store()
    existing = store["styles"].get(style_key) or {}
    rules = existing.get("rules") if isinstance(existing.get("rules"), list) else []

    record = {
        "style": style_key,
        "lang": metrics["lang"],
        "samples_count": len(cleaned),
        "updated_at": dt.datetime.now().isoformat(timespec="seconds"),
        "metrics": metrics,
        "rules": rules,
    }
    store["styles"][style_key] = record
    _save_store(store)
    return {"ok": True, "profile": record}


def _read_regular_utf8(path: str | Path, *, max_bytes: int = MAX_SAMPLE_BYTES) -> str:
    target = Path(path).expanduser()
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(str(target), flags)
    except OSError as exc:
        raise ValueError(f"File not found, symlink, or unreadable: {target.name}") from exc
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise ValueError(f"Target is not a regular file: {target.name}")
        if st.st_size > max_bytes:
            raise ValueError(f"File exceeds size limit ({max_bytes} bytes): {target.name}")
        chunks: list[bytes] = []
        total = 0
        while total <= max_bytes:
            chunk = os.read(fd, min(65_536, max_bytes + 1 - total))
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
        if total > max_bytes:
            raise ValueError(f"File exceeds size limit ({max_bytes} bytes): {target.name}")
        raw_bytes = b"".join(chunks)
    finally:
        os.close(fd)
    try:
        return raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(f"File must be valid UTF-8 text: {target.name}") from exc


def learn_from_files(
    paths: list[str | Path],
    *,
    style: str = "default",
    lang: str = "auto",
    max_bytes: int = MAX_SAMPLE_BYTES,
) -> dict[str, Any]:
    if not paths:
        raise ValueError("Provide at least one sample file path.")
    texts = [_read_regular_utf8(p, max_bytes=max_bytes) for p in paths]
    return learn_from_texts(texts, style=style, lang=lang)


def add_rule(rule: str, *, style: str = "default") -> dict[str, Any]:
    style_key = validate_style(style)
    clean = str(rule or "").strip()
    if not clean:
        raise ValueError("Voice rule cannot be empty.")
    if "\x00" in clean or "\n" in clean or "\r" in clean:
        raise ValueError("Voice rule must be a single line without NUL bytes.")
    if len(clean.encode("utf-8")) > MAX_RULE_BYTES:
        raise ValueError(f"Voice rule exceeds {MAX_RULE_BYTES} bytes.")
    if _contains_pii(clean):
        raise ValueError("Voice rule contains PII or secret material and was rejected.")

    store = load_store()
    record = store["styles"].get(style_key) or {
        "style": style_key,
        "lang": "auto",
        "samples_count": 0,
        "updated_at": dt.datetime.now().isoformat(timespec="seconds"),
        "metrics": {},
        "rules": [],
    }
    rules = list(record.get("rules") or [])
    if clean not in rules:
        if len(rules) >= MAX_RULES_PER_STYLE:
            raise ValueError(f"Maximum {MAX_RULES_PER_STYLE} rules per style reached.")
        rules.append(clean)
    record["rules"] = rules
    record["updated_at"] = dt.datetime.now().isoformat(timespec="seconds")
    store["styles"][style_key] = record
    _save_store(store)
    return {"ok": True, "style": style_key, "rules": rules}


def get_style(style: str = "default") -> dict[str, Any] | None:
    style_key = validate_style(style)
    store = load_store()
    rec = store["styles"].get(style_key)
    return rec if isinstance(rec, dict) else None


def list_styles() -> list[str]:
    store = load_store()
    return sorted(str(k) for k in store["styles"].keys())


def reset_style(style: str = "default", *, all_styles: bool = False) -> dict[str, Any]:
    store = load_store()
    if all_styles:
        store["styles"] = {}
        _save_store(store)
        return {"ok": True, "removed": "all"}
    style_key = validate_style(style)
    removed = store["styles"].pop(style_key, None) is not None
    _save_store(store)
    return {"ok": True, "style": style_key, "removed": removed}


def build_voice_card(style: str = "default") -> dict[str, Any]:
    style_key = validate_style(style)
    rec = get_style(style_key)
    if not rec:
        return {
            "ok": True,
            "style": style_key,
            "found": False,
            "metrics": {},
            "rules": [],
            "card_lines": [],
            "card_text": "",
        }
    m = rec.get("metrics") or {}
    rules = [_redact_pii(str(r)) for r in (rec.get("rules") or [])]
    lang = str(rec.get("lang") or m.get("lang") or "en")
    lines: list[str] = []
    if m:
        if lang == "tr":
            lines.append(
                f"Stil ({style_key}): ort. {m.get('avg_sentence_words', 0)} kelime/cümle "
                f"(sapma {m.get('sentence_stdev', 0)} — kısa ve uzun cümleleri karıştır)."
            )
            lines.append(
                f"Yapı: paragraf başına ~{m.get('avg_sentences_per_paragraph', 0)} cümle, "
                f"madde oranı %{int(round(float(m.get('bullet_line_ratio', 0)) * 100))}, "
                f"perspektif={m.get('perspective', 'impersonal')}."
            )
            lines.append(
                f"Noktalama (1000 kelimede): em-dash={m.get('em_dash_per_1k', 0)}, "
                f"iki nokta={m.get('colon_per_1k', 0)}, parantez={m.get('paren_per_1k', 0)}."
            )
            if m.get("top_transitions"):
                lines.append(f"Doğal geçişlerin: {', '.join(m['top_transitions'])}.")
        else:
            lines.append(
                f"Style ({style_key}): avg {m.get('avg_sentence_words', 0)} words/sentence "
                f"(stdev {m.get('sentence_stdev', 0)} — mix short and long sentences)."
            )
            lines.append(
                f"Structure: ~{m.get('avg_sentences_per_paragraph', 0)} sentences/paragraph, "
                f"bullet ratio {int(round(float(m.get('bullet_line_ratio', 0)) * 100))}%, "
                f"perspective={m.get('perspective', 'impersonal')}."
            )
            lines.append(
                f"Punctuation (per 1k words): em-dash={m.get('em_dash_per_1k', 0)}, "
                f"colon={m.get('colon_per_1k', 0)}, parens={m.get('paren_per_1k', 0)}."
            )
            if m.get("top_transitions"):
                lines.append(f"Preferred transitions: {', '.join(m['top_transitions'])}.")
    for r in rules:
        lines.append(f"Rule: {r}" if lang == "en" else f"Kural: {r}")

    return {
        "ok": True,
        "style": style_key,
        "found": True,
        "lang": lang,
        "samples_count": int(rec.get("samples_count") or 0),
        "metrics": m,
        "rules": rules,
        "card_lines": lines,
        "card_text": "\n".join(lines),
    }


def compare_text_to_style(text: str, *, style: str = "default") -> list[dict[str, Any]]:
    """Compare prose against a saved Voice DNA style and return read-only drift findings."""
    style_key = validate_style(style)
    rec = get_style(style_key)
    if not rec:
        return []
    ref = rec.get("metrics") or {}
    if not ref:
        return []
    cur = extract_metrics(text, lang=str(rec.get("lang") or "auto"))
    if cur["word_count"] < 40:
        return []

    lang = str(rec.get("lang") or cur["lang"])
    findings: list[dict[str, Any]] = []

    ref_avg = float(ref.get("avg_sentence_words") or 0.0)
    ref_stdev = float(ref.get("sentence_stdev") or 0.0)
    cur_avg = float(cur["avg_sentence_words"])
    cur_stdev = float(cur["sentence_stdev"])

    if abs(cur_avg - ref_avg) >= 6.0 or (
        ref_stdev >= 4.0 and cur_stdev <= 2.2 and cur["sentence_count"] >= 4
    ):
        msg = (
            f"Voice drift ({style_key}): normal avg is {ref_avg:.1f} words (stdev {ref_stdev:.1f}), "
            f"draft is {cur_avg:.1f} words (stdev {cur_stdev:.1f})."
            if lang == "en"
            else f"Stil sapması ({style_key}): normal ortalaman {ref_avg:.1f} kelime (sapma {ref_stdev:.1f}), "
            f"bu metin {cur_avg:.1f} kelime (sapma {cur_stdev:.1f})."
        )
        findings.append(
            {
                "code": "VOICE_DRIFT_CADENCE",
                "severity": "medium",
                "line": 1,
                "snippet": f"avg {cur_avg:.1f} vs profile {ref_avg:.1f}",
                "message": msg,
            }
        )

    ref_em = float(ref.get("em_dash_per_1k") or 0.0)
    cur_em = float(cur["em_dash_per_1k"])
    em_count = text.count("—")
    if ref_em < 1.0 and cur_em >= 4.0 and em_count >= 3:
        msg = (
            f"Voice drift ({style_key}): your profile rarely uses em-dashes ({ref_em:.1f}/1k), "
            f"but this draft has {em_count} ({cur_em:.1f}/1k)."
            if lang == "en"
            else f"Stil sapması ({style_key}): normalde uzun tire kullanmıyorsun ({ref_em:.1f}/1k), "
            f"bu metinde {em_count} adet var ({cur_em:.1f}/1k)."
        )
        findings.append(
            {
                "code": "VOICE_DRIFT_PUNCTUATION",
                "severity": "low",
                "line": 1,
                "snippet": f"{em_count} em-dashes ({cur_em:.1f}/1k)",
                "message": msg,
            }
        )

    ref_bul = float(ref.get("bullet_line_ratio") or 0.0)
    cur_bul = float(cur["bullet_line_ratio"])
    non_empty_lines = sum(1 for ln in text.splitlines() if ln.strip() and not _HEADING_RE.match(ln))
    if non_empty_lines >= 4 and (
        (ref_bul <= 0.20 and cur_bul >= 0.55) or (ref_bul >= 0.60 and cur_bul <= 0.10)
    ):
        msg = (
            f"Voice drift ({style_key}): normal bullet ratio is {int(round(ref_bul * 100))}%, "
            f"draft is {int(round(cur_bul * 100))}%."
            if lang == "en"
            else f"Stil sapması ({style_key}): normal madde oranın %{int(round(ref_bul * 100))}, "
            f"bu metin %{int(round(cur_bul * 100))}."
        )
        findings.append(
            {
                "code": "VOICE_DRIFT_STRUCTURE",
                "severity": "low",
                "line": 1,
                "snippet": f"bullets {int(round(cur_bul * 100))}% vs profile {int(round(ref_bul * 100))}%",
                "message": msg,
            }
        )

    return findings
