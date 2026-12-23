#!/usr/bin/env python3
"""Luma Editorial — Read-only anti-slop prose and evidence discipline linter.

Pure Python stdlib. Never rewrites or "humanizes" text automatically; it only
reports measurable clarity, cliché, cadence, and citation issues with line numbers
so the author remains in full control of their own voice and arguments.
"""

from __future__ import annotations

import math
import os
import re
import stat
from pathlib import Path
from typing import Any

VALID_MODES = ("general", "academic")
VALID_LANGS = ("auto", "tr", "en")
MAX_INPUT_BYTES = 512_000
MAX_FINDINGS = 200

TR_CLICHES: tuple[str, ...] = (
    "günümüzün hızla değişen dünyasında",
    "günümüz hızla değişen dünyasında",
    "önemli bir rol oynamaktadır",
    "kritik bir rol oynamaktadır",
    "büyük bir öneme sahiptir",
    "sonuç olarak özetlemek gerekirse",
    "özetlemek gerekirse",
    "şüphesiz ki",
    "bu bağlamda ele alındığında",
    "derinlemesine incelediğimizde",
    "hiç şüphesiz",
    "inkar edilemez bir gerçektir",
)

EN_CLICHES: tuple[str, ...] = (
    "in today's fast-paced world",
    "in today’s fast-paced world",
    "plays a crucial role",
    "plays a pivotal role",
    "it is worth noting that",
    "it's worth noting that",
    "delve into",
    "in conclusion, to summarize",
    "a testament to",
    "rich tapestry",
    "ever-evolving landscape",
    "at the end of the day",
    "needless to say",
)

TR_CLAIM_PHRASES: tuple[str, ...] = (
    "araştırmalara göre",
    "çalışmalar göstermektedir",
    "uzmanlar belirtmektedir",
    "istatistiklere göre",
    "yapılan araştırmalar",
)

EN_CLAIM_PHRASES: tuple[str, ...] = (
    "studies show",
    "research shows",
    "research proves",
    "according to experts",
    "statistics show",
    "data proves",
)

_TR_CHARS_RE = re.compile(r"[çğıöşüÇĞİÖŞÜ]")
_BOLD_BULLET_RE = re.compile(r"^\s*[-*+]\s+\*\*[^*]{2,80}(?::\*\*|\*\*\s*:)")
_LIST_ITEM_RE = re.compile(r"^\s*(?:[-*+]|\d+\.)\s+")
_HEADING_RE = re.compile(r"^\s*#{1,6}\s+")
_TABLE_RE = re.compile(r"^\s*\|")
_QUOTE_RE = re.compile(r"^\s*>")
_CITATION_RE = re.compile(
    r"(\[\d+(?:\s*[-,]\s*\d+)*\]"
    r"|\([A-ZÇĞİÖŞÜa-zçğıöşü][^)]{1,40},\s*(?:19|20)\d{2}[a-z]?\)"
    r"|https?://\S+"
    r"|\bdoi\s*:\s*\S+"
    r"|\[\[[^\]]+\]\]"
    r"|\bkaynak\s*:\s*\S+"
    r"|\bsource\s*:\s*\S+)",
    re.IGNORECASE,
)
_EMAIL_REDACT_RE = re.compile(r"[^\s@<>\"'(),;:/\\]{1,64}@[^\s@<>\"'(),;:/\\]{1,253}\.[^\s@<>\"'(),;:/\\.]{2,24}")
_HOME_REDACT_RE = re.compile(r"(?:/Users/[^/\s\"']+|/home/[^/\s\"']+)")
_CRED_REDACT_RE = re.compile(r"\b(?:sk-[A-Za-z0-9_-]{12,}|ghp_[A-Za-z0-9]{12,}|AKIA[0-9A-Z]{12,})\b")
_YEAR_RE = re.compile(r"\b(?:19|20)\d{2}\b")
_NUM_RE = re.compile(r"\b\d+(?:[.,]\d+)?\b")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")
_WORD_RE = re.compile(r"[A-Za-zÇĞİÖŞÜçğıöşü0-9]+")
_FENCE_RE = re.compile(r"^\s*(```|~~~)")


def _tr_lower(value: str) -> str:
    return value.replace("İ", "i").replace("I", "ı").lower()


def _detect_lang(text: str, requested: str) -> str:
    if requested != "auto":
        return requested
    if _TR_CHARS_RE.search(text):
        return "tr"
    low = _tr_lower(text)
    tr_hits = sum(1 for kw in (" ve ", " bir ", " için ", " olan ", " bu ", " ile ") if kw in low)
    en_hits = sum(1 for kw in (" the ", " and ", " for ", " with ", " that ", " this ") if kw in low)
    return "tr" if tr_hits > en_hits else "en"


def _redact_pii_line(value: str) -> str:
    out = _EMAIL_REDACT_RE.sub("[REDACTED_EMAIL]", value)
    out = _HOME_REDACT_RE.sub("/Users/[REDACTED]", out)
    out = _CRED_REDACT_RE.sub("[REDACTED_SECRET]", out)
    return out


def _snippet(line: str, limit: int = 96) -> str:
    # Always redact PII BEFORE truncating so partial emails/secrets never leak.
    clean = " ".join(_redact_pii_line(line).strip().split())
    if len(clean) <= limit:
        return clean
    return clean[: limit - 3] + "..."


def _has_percent_stat(line: str) -> bool:
    """Linear-time check for '%12' or '12%' without backtracking regex risk."""
    if "%" not in line:
        return False
    n = len(line)
    for idx, ch in enumerate(line):
        if ch != "%":
            continue
        # Check digit after '%' (allow optional whitespace)
        j = idx + 1
        while j < n and line[j].isspace():
            j += 1
        if j < n and line[j].isdigit():
            return True
        # Check digit before '%' (allow optional whitespace)
        k = idx - 1
        while k >= 0 and line[k].isspace():
            k -= 1
        if k >= 0 and line[k].isdigit():
            return True
    return False


def _has_dated_stat(line: str) -> bool:
    """Detect academic claims pairing a 4-digit year with another numeric quantity."""
    if not _YEAR_RE.search(line):
        return False
    without_years = _YEAR_RE.sub(" ", line)
    return bool(_NUM_RE.search(without_years))


def _mask_code_blocks(lines: list[str]) -> tuple[list[tuple[int, str]], int]:
    """Return non-code (1-based line_no, text) pairs and count of code lines."""
    prose_lines: list[tuple[int, str]] = []
    in_fence = False
    fence_marker = ""
    code_count = 0
    for idx, line in enumerate(lines, start=1):
        match = _FENCE_RE.match(line)
        if match:
            marker = match.group(1)
            if not in_fence:
                in_fence = True
                fence_marker = marker
            elif marker == fence_marker:
                in_fence = False
                fence_marker = ""
            code_count += 1
            continue
        if in_fence:
            code_count += 1
            continue
        prose_lines.append((idx, line))
    return prose_lines, code_count


def _group_paragraphs(prose_lines: list[tuple[int, str]]) -> list[list[tuple[int, str]]]:
    paragraphs: list[list[tuple[int, str]]] = []
    current: list[tuple[int, str]] = []
    prev_line_no = -1
    for line_no, text in prose_lines:
        is_blank = not text.strip()
        if is_blank or (prev_line_no > 0 and line_no != prev_line_no + 1):
            if current:
                paragraphs.append(current)
                current = []
            if is_blank:
                prev_line_no = line_no
                continue
        current.append((line_no, text))
        prev_line_no = line_no
    if current:
        paragraphs.append(current)
    return paragraphs


def _is_plain_prose_paragraph(para: list[tuple[int, str]]) -> bool:
    for _, text in para:
        if (
            _HEADING_RE.match(text)
            or _LIST_ITEM_RE.match(text)
            or _TABLE_RE.match(text)
            or _QUOTE_RE.match(text)
        ):
            return False
    return True


def _add_finding(
    findings: list[dict[str, Any]],
    *,
    code: str,
    severity: str,
    line: int,
    snippet: str,
    message: str,
) -> None:
    findings.append(
        {
            "code": code,
            "severity": severity,
            "line": int(line),
            "snippet": snippet,
            "message": message,
        }
    )


def analyze_text(
    text: str,
    *,
    mode: str = "general",
    lang: str = "auto",
    max_bytes: int = MAX_INPUT_BYTES,
    voice_style: str = "",
) -> dict[str, Any]:
    if mode not in VALID_MODES:
        raise ValueError(f"Invalid mode '{mode}'. Choose from: {', '.join(VALID_MODES)}")
    if lang not in VALID_LANGS:
        raise ValueError(f"Invalid lang '{lang}'. Choose from: {', '.join(VALID_LANGS)}")

    raw_text = str(text or "")
    if len(raw_text.encode("utf-8")) > max_bytes:
        raise ValueError(f"Text exceeds size limit ({max_bytes} bytes).")
    lines = raw_text.splitlines()
    prose_lines, _ = _mask_code_blocks(lines)
    non_code_text = "\n".join(line for _, line in prose_lines)
    detected_lang = _detect_lang(non_code_text, lang)

    cliches = TR_CLICHES + EN_CLICHES
    claims = TR_CLAIM_PHRASES + EN_CLAIM_PHRASES
    findings: list[dict[str, Any]] = []

    # 1) Cliché phrases per non-code line
    for line_no, line in prose_lines:
        low = _tr_lower(line)
        for phrase in cliches:
            if phrase in low:
                msg = (
                    f"Boilerplate cliché phrase detected: '{phrase}'. Replace with a direct, specific statement."
                    if detected_lang == "en"
                    else f"Klişe ifade algılandı: '{phrase}'. Doğrudan ve somut bir cümleyle değiştir."
                )
                _add_finding(
                    findings,
                    code="CLICHE_PHRASE",
                    severity="medium",
                    line=line_no,
                    snippet=_snippet(line),
                    message=msg,
                )
                break

    # 2) Robotic consecutive **Bold:** bullet lists (3+ in a row)
    run_start = 0
    run_len = 0
    prev_no = -1
    for line_no, line in prose_lines:
        if _BOLD_BULLET_RE.match(line):
            if run_len == 0 or line_no != prev_no + 1:
                if run_len >= 3:
                    _add_finding(
                        findings,
                        code="ROBOTIC_LIST_TEMPLATE",
                        severity="medium",
                        line=run_start,
                        snippet=f"{run_len} consecutive '**Label:**' bullets",
                        message=(
                            "3+ consecutive bold-label bullets feel templated. Mix prose paragraphs or vary structure."
                            if detected_lang == "en"
                            else "3+ ardışık '**Başlık:**' maddesi şablon görünümü veriyor. Düz paragraf veya farklı yapı kullan."
                        ),
                    )
                run_start = line_no
                run_len = 1
            else:
                run_len += 1
            prev_no = line_no
        else:
            if run_len >= 3:
                _add_finding(
                    findings,
                    code="ROBOTIC_LIST_TEMPLATE",
                    severity="medium",
                    line=run_start,
                    snippet=f"{run_len} consecutive '**Label:**' bullets",
                    message=(
                        "3+ consecutive bold-label bullets feel templated. Mix prose paragraphs or vary structure."
                        if detected_lang == "en"
                        else "3+ ardışık '**Başlık:**' maddesi şablon görünümü veriyor. Düz paragraf veya farklı yapı kullan."
                    ),
                )
            run_len = 0
            prev_no = line_no
    if run_len >= 3:
        _add_finding(
            findings,
            code="ROBOTIC_LIST_TEMPLATE",
            severity="medium",
            line=run_start,
            snippet=f"{run_len} consecutive '**Label:**' bullets",
            message=(
                "3+ consecutive bold-label bullets feel templated. Mix prose paragraphs or vary structure."
                if detected_lang == "en"
                else "3+ ardışık '**Başlık:**' maddesi şablon görünümü veriyor. Düz paragraf veya farklı yapı kullan."
            ),
        )

    # 3) Unsupported claims & 4) Flat sentence cadence per paragraph
    paragraphs = _group_paragraphs(prose_lines)
    total_sentences = 0
    total_words = len(_WORD_RE.findall(non_code_text))
    claim_severity = "high" if mode == "academic" else "medium"

    for para in paragraphs:
        para_text = " ".join(text.strip() for _, text in para)
        para_has_citation = bool(_CITATION_RE.search(para_text))

        # Unsupported quantitative or authority claims
        for line_no, line in para:
            if _HEADING_RE.match(line):
                continue
            low = _tr_lower(line)
            has_stat = _has_percent_stat(line) or (mode == "academic" and _has_dated_stat(line))
            has_claim = any(phrase in low for phrase in claims)
            if (has_stat or has_claim) and not (_CITATION_RE.search(line) or para_has_citation):
                msg = (
                    "[SOURCE NEEDED] Quantitative or authority claim without a citation in the sentence or paragraph."
                    if detected_lang == "en"
                    else "[KAYNAK GEREKLİ] Sayısal veya genel iddia için cümlede ya da paragrafta atıf/kaynak yok."
                )
                _add_finding(
                    findings,
                    code="UNSUPPORTED_CLAIM",
                    severity=claim_severity,
                    line=line_no,
                    snippet=_snippet(line),
                    message=msg,
                )

        # Sentence stats + flat cadence detection on prose paragraphs
        if _is_plain_prose_paragraph(para):
            sents = [s.strip() for s in _SENTENCE_SPLIT_RE.split(para_text) if len(_WORD_RE.findall(s)) >= 3]
            total_sentences += len(sents)
            if len(sents) >= 5:
                lengths = [len(_WORD_RE.findall(s)) for s in sents]
                mean_len = sum(lengths) / len(lengths)
                if mean_len >= 10.0:
                    variance = sum((x - mean_len) ** 2 for x in lengths) / len(lengths)
                    stdev = math.sqrt(variance)
                    if stdev < 2.2:
                        _add_finding(
                            findings,
                            code="FLAT_CADENCE",
                            severity="low",
                            line=para[0][0],
                            snippet=_snippet(para_text),
                            message=(
                                f"Uniform sentence rhythm ({len(sents)} sentences, avg {mean_len:.1f} words, stdev {stdev:.2f}). Vary short and long sentences."
                                if detected_lang == "en"
                                else f"Tekdüze cümle ritmi ({len(sents)} cümle, ort. {mean_len:.1f} kelime, sapma {stdev:.2f}). Kısa ve uzun cümleleri karıştır."
                            ),
                        )

    # 5) Excessive em-dash density
    em_dash_count = non_code_text.count("—")
    char_len = max(1, len(non_code_text))
    if em_dash_count >= 4 and (em_dash_count * 1000.0 / char_len) > 4.0:
        first_em_line = next((ln for ln, txt in prose_lines if "—" in txt), 1)
        _add_finding(
            findings,
            code="EXCESS_EM_DASH",
            severity="low",
            line=first_em_line,
            snippet=f"{em_dash_count} em-dashes in {char_len} chars",
            message=(
                f"High em-dash density ({em_dash_count} '—' characters). Replace some with periods or parentheses."
                if detected_lang == "en"
                else f"Aşırı uzun tire kullanımı ({em_dash_count} adet '—'). Bir kısmını nokta veya virgülle sadeleştir."
            ),
        )

    # 6) Optional Voice DNA drift comparison (read-only)
    voice_key = ""
    if voice_style and str(voice_style).strip():
        import luma_voice

        voice_key = luma_voice.validate_style(str(voice_style))
        findings.extend(luma_voice.compare_text_to_style(non_code_text, style=voice_key))

    truncated = len(findings) > MAX_FINDINGS
    if truncated:
        findings = findings[:MAX_FINDINGS]

    counts = {"high": 0, "medium": 0, "low": 0, "total": len(findings)}
    for item in findings:
        counts[item["severity"]] += 1

    score = max(0, 100 - counts["high"] * 15 - counts["medium"] * 8 - counts["low"] * 4)
    if score >= 85 and counts["high"] == 0:
        verdict = "clean"
    elif score >= 65 and counts["high"] <= 1:
        verdict = "review"
    else:
        verdict = "needs_revision"

    guidance = (
        [
            "Read-only check: edit the flagged lines in your own words; do not run auto-rewriters.",
            "Replace [SOURCE NEEDED] items with real references or soften/remove unverified claims.",
        ]
        if detected_lang == "en"
        else [
            "Salt-okunur kontrol: işaretlenen satırları kendi cümlelerinle düzelt; otomatik yeniden yazıcı kullanma.",
            "[KAYNAK GEREKLİ] uyarılarını gerçek kaynakla destekle ya da doğrulanamayan iddiayı çıkar.",
        ]
    )

    result: dict[str, Any] = {
        "ok": True,
        "mode": mode,
        "lang": detected_lang,
        "score": score,
        "verdict": verdict,
        "stats": {
            "lines": len(lines),
            "words": total_words,
            "sentences": total_sentences,
            "paragraphs": len(paragraphs),
        },
        "counts": counts,
        "findings": findings,
        "truncated": truncated,
        "guidance": guidance,
    }
    if voice_key:
        result["voice_style"] = voice_key
    return result


def analyze_file(
    path: str | Path,
    *,
    mode: str = "general",
    lang: str = "auto",
    max_bytes: int = MAX_INPUT_BYTES,
    allowed_root: str | Path | None = None,
    voice_style: str = "",
) -> dict[str, Any]:
    target = Path(path).expanduser()
    # Reject symlinks on the target and parent chain inside allowed_root when set.
    if allowed_root is not None:
        root_real = Path(allowed_root).expanduser().resolve()
        try:
            target_abs = target.absolute()
            rel = target_abs.relative_to(root_real)
        except ValueError as exc:
            raise ValueError(f"Path is outside allowed root: {target.name}") from exc
        cur = root_real
        for part in rel.parts:
            cur = cur / part
            if cur.is_symlink():
                raise ValueError(f"Refusing to traverse symlink: {part}")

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
        read_total = 0
        while read_total <= max_bytes:
            chunk = os.read(fd, min(65_536, max_bytes + 1 - read_total))
            if not chunk:
                break
            chunks.append(chunk)
            read_total += len(chunk)
        if read_total > max_bytes:
            raise ValueError(f"File exceeds size limit ({max_bytes} bytes): {target.name}")
        raw_bytes = b"".join(chunks)
    finally:
        os.close(fd)

    try:
        raw = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(f"File must be valid UTF-8 text: {target.name}") from exc

    result = analyze_text(raw, mode=mode, lang=lang, max_bytes=max_bytes, voice_style=voice_style)
    result["file"] = target.name
    return result


def format_report(result: dict[str, Any]) -> str:
    label = f" ({result['file']})" if result.get("file") else ""
    counts = result["counts"]
    lines = [
        f"Luma Editorial Check{label} — {result['score']}/100 ({result['verdict']})",
        f"Mode: {result['mode']} | Lang: {result['lang']} | "
        f"Findings: {counts['total']} (high={counts['high']}, medium={counts['medium']}, low={counts['low']})",
    ]
    if not result["findings"]:
        lines.append("No editorial issues detected.")
        return "\n".join(lines) + "\n"

    lines.append("")
    for item in result["findings"]:
        lines.append(
            f"- L{item['line']} [{item['severity'].upper()}] {item['code']}: {item['message']}"
        )
        if item.get("snippet"):
            lines.append(f"  > {item['snippet']}")
    if result.get("guidance"):
        lines.append("")
        for tip in result["guidance"]:
            lines.append(f"* {tip}")
    return "\n".join(lines) + "\n"
