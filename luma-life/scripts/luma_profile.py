#!/usr/bin/env python3
"""Luma Profile — Local-first adaptive user profile & AI-tool detector."""

from __future__ import annotations

import datetime as dt
import json
import os
import tempfile
from pathlib import Path
from typing import Any

VALID_LEVELS = ("beginner", "learner", "pro")
VALID_TONES = ("plain", "concise", "detailed")
VALID_BUDGET_MODES = ("balanced", "eco")
EDITABLE_FIELDS = ("name", "language", "skill_level", "domain", "tone", "currency", "budget_mode")

DEFAULT_PROFILE: dict[str, Any] = {
    "name": "",
    "language": "tr",
    "skill_level": "beginner",
    "domain": "general",
    "tone": "plain",
    "budget_mode": "balanced",
    "currency": "TRY",
    "ai_tools": [],
    "goals": [],
    "learned_preferences": [],
    "updated_at": "",
}


def state_dir() -> Path:
    custom = os.environ.get("LUMA_LIFE_HOME")
    base = Path(custom).expanduser() if custom else (Path.home() / ".luma-life")
    base.mkdir(parents=True, exist_ok=True)
    return base


def profile_path() -> Path:
    return state_dir() / "profile.json"


def now_iso() -> str:
    return dt.datetime.now().isoformat(timespec="seconds")


def detect_system_language() -> str:
    for env_key in ("LC_ALL", "LC_MESSAGES", "LANG"):
        raw = os.environ.get(env_key, "").strip().lower()
        if raw.startswith("tr"):
            return "tr"
        if raw.startswith("en"):
            return "en"
    return "tr"


def detect_ai_tools(home: Path | None = None) -> list[str]:
    base = home if home is not None else Path.home()
    candidates = [
        ("antigravity", base / ".gemini" / "config" / "plugins"),
        ("antigravity", base / ".gemini"),
        ("codex", base / ".codex"),
        ("claude-code", base / ".claude"),
        ("cursor", base / ".cursor"),
        ("windsurf", base / ".codeium" / "windsurf"),
        ("agents-standard", base / ".agents" / "skills"),
    ]
    found: list[str] = []
    for name, path in candidates:
        if path.exists() and name not in found:
            found.append(name)
    return found


def profile_exists() -> bool:
    return profile_path().is_file()


def load_profile() -> dict[str, Any]:
    path = profile_path()
    data = dict(DEFAULT_PROFILE)
    data["ai_tools"] = detect_ai_tools()
    if not path.is_file():
        return data
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            for key, default_val in DEFAULT_PROFILE.items():
                if key in raw and raw[key] is not None:
                    data[key] = raw[key]
    except (OSError, ValueError):
        return data
    if not data.get("ai_tools"):
        data["ai_tools"] = detect_ai_tools()
    return data


def save_profile(profile: dict[str, Any]) -> Path:
    path = profile_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = dict(DEFAULT_PROFILE)
    payload.update(profile)
    payload["updated_at"] = now_iso()
    fd, tmp_name = tempfile.mkstemp(prefix=".profile.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
    return path


def normalize_language(lang: str) -> str:
    cleaned = lang.strip().lower().split("_")[0].split("-")[0]
    if not cleaned or not cleaned.isalpha() or len(cleaned) > 8:
        raise ValueError("Language code must be a short alphabetic code (e.g. tr, en).")
    return cleaned


def init_profile(
    *,
    name: str = "",
    language: str = "",
    skill_level: str = "beginner",
    domain: str = "general",
    tone: str = "plain",
    currency: str = "TRY",
    budget_mode: str = "balanced",
    goals: list[str] | None = None,
) -> dict[str, Any]:
    lang = normalize_language(language) if language else detect_system_language()
    level = skill_level.strip().lower()
    if level not in VALID_LEVELS:
        raise ValueError(f"Invalid skill_level '{skill_level}'. Choose one of: {', '.join(VALID_LEVELS)}.")
    tone_clean = tone.strip().lower()
    if tone_clean not in VALID_TONES:
        raise ValueError(f"Invalid tone '{tone}'. Choose one of: {', '.join(VALID_TONES)}.")
    budget_clean = budget_mode.strip().lower()
    if budget_clean not in VALID_BUDGET_MODES:
        raise ValueError(f"Invalid budget_mode '{budget_mode}'. Choose one of: {', '.join(VALID_BUDGET_MODES)}.")
    cur_clean = currency.strip().upper()
    if not cur_clean or len(cur_clean) > 6 or not cur_clean.isalpha():
        raise ValueError("Currency must be a short code (e.g. TRY, USD, EUR).")

    existing = load_profile() if profile_exists() else {}
    profile: dict[str, Any] = {
        "name": name.strip(),
        "language": lang,
        "skill_level": level,
        "domain": domain.strip().lower() or "general",
        "tone": tone_clean,
        "budget_mode": budget_clean,
        "currency": cur_clean,
        "ai_tools": detect_ai_tools(),
        "goals": [g.strip() for g in (goals or existing.get("goals") or []) if g.strip()],
        "learned_preferences": existing.get("learned_preferences", []),
    }
    save_profile(profile)
    return load_profile()


def set_field(key: str, value: str) -> dict[str, Any]:
    field = key.strip().lower()
    if field not in EDITABLE_FIELDS:
        raise ValueError(f"Unsupported profile field '{key}'. Editable: {', '.join(EDITABLE_FIELDS)}.")
    profile = load_profile()
    val = value.strip()
    if field == "language":
        val = normalize_language(val)
    elif field == "skill_level":
        val = val.lower()
        if val not in VALID_LEVELS:
            raise ValueError(f"Invalid skill_level '{value}'. Choose: {', '.join(VALID_LEVELS)}.")
    elif field == "tone":
        val = val.lower()
        if val not in VALID_TONES:
            raise ValueError(f"Invalid tone '{value}'. Choose: {', '.join(VALID_TONES)}.")
    elif field == "budget_mode":
        val = val.lower()
        if val not in VALID_BUDGET_MODES:
            raise ValueError(f"Invalid budget_mode '{value}'. Choose: {', '.join(VALID_BUDGET_MODES)}.")
    elif field == "currency":
        val = val.upper()
        if not val or not val.isalpha() or len(val) > 6:
            raise ValueError("Currency must be a short alphabetic code (e.g. TRY, USD, EUR).")
    elif field == "domain":
        val = val.lower() or "general"
    profile[field] = val
    profile["ai_tools"] = detect_ai_tools()
    save_profile(profile)
    return load_profile()


def add_learned_preference(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    if not cleaned:
        raise ValueError("Preference text cannot be empty.")
    profile = load_profile()
    prefs = list(profile.get("learned_preferences") or [])
    if not any(isinstance(p, dict) and p.get("text", "").lower() == cleaned.lower() for p in prefs):
        prefs.append({"text": cleaned, "added_at": now_iso()})
    profile["learned_preferences"] = prefs
    save_profile(profile)
    return load_profile()


def reset_profile() -> None:
    path = profile_path()
    if path.exists():
        path.unlink()


def starter_prompts(profile: dict[str, Any]) -> list[str]:
    lang = str(profile.get("language", "tr")).lower()
    domain = str(profile.get("domain", "general")).lower()
    level = str(profile.get("skill_level", "beginner")).lower()

    if lang == "en":
        if "bio" in domain or "research" in domain:
            return [
                "Summarize this paper with key methods, findings, and limitations.",
                "Create a clean lab checklist and note what needs verification.",
                "Turn my rough notes into a clear structured summary.",
            ]
        if "game" in domain:
            return [
                "Turn this game idea into a 1-page design outline and first milestone.",
                "Organize my asset folder without deleting anything first.",
                "Help me prioritize these bugs into quick wins and deep fixes.",
            ]
        if "journal" in domain or "media" in domain:
            return [
                "Fact-check these claims and list which sources still need confirmation.",
                "Clean up my interview notes into key quotes and open questions.",
                "Draft a short neutral summary for readers in plain language.",
            ]
        if level == "beginner":
            return [
                "Look at my Downloads folder and show a safe cleanup plan before moving anything.",
                "Explain this topic in plain language with a simple everyday example.",
                "Help me plan my week in 3 simple priorities.",
            ]
        return [
            "Compare these 3 options in a sourced table with clear tradeoffs.",
            "Plan this idea as a 1-page scope with testable milestones.",
            "Review my recent notes and suggest one workflow improvement.",
        ]

    # Turkish defaults
    if "biyo" in domain or "bio" in domain or "arastir" in domain:
        return [
            "Bu makaleyi yöntem, bulgu ve sınırlılık başlıklarıyla özetle.",
            "Bu deney için sade bir kontrol listesi ve doğrulama notları çıkar.",
            "Dağınık notlarımı düzenli ve kaynaklı bir özete çevir.",
        ]
    if "oyun" in domain or "game" in domain:
        return [
            "Bu oyun fikrini 1 sayfalık taslak ve ilk milestone planına dönüştür.",
            "Asset klasörümü hiçbir şeyi silmeden düzenleme planıyla incele.",
            "Bu hata listesini hızlı düzeltmeler ve kritik işler olarak sırala.",
        ]
    if "gazet" in domain or "journal" in domain or "medya" in domain:
        return [
            "Bu iddiaları kaynaklarıyla kontrol et ve teyit gerekenleri ayır.",
            "Röportaj notlarımdan ana alıntıları ve eksik soruları çıkar.",
            "Bu olayı sade ve tarafsız bir kısa haber taslağına çevir.",
        ]
    if level == "beginner":
        return [
            "İndirilenler klasörümü incele, hiçbir şeyi silmeden düzenleme planı göster.",
            "Bu konuyu teknik terim kullanmadan günlük bir örnekle anlat.",
            "Bu haftamı en önemli 3 önceliğe göre sade bir listeye dök.",
        ]
    return [
        "Bu 3 seçeneği güncel bilgiler ve kaynaklarla tablo halinde karşılaştır.",
        "Bu fikri 1 sayfalık plan ve test edilebilir adımlara dönüştür.",
        "Son notlarıma bakıp bana uygun bir iş akışı iyileştirmesi öner.",
    ]


def format_profile_summary(profile: dict[str, Any], lang: str | None = None) -> str:
    use_lang = (lang or str(profile.get("language", "tr"))).lower()
    tools = ", ".join(profile.get("ai_tools") or []) or ("none detected" if use_lang == "en" else "algılanmadı")
    prefs = profile.get("learned_preferences") or []
    if use_lang == "en":
        lines = [
            "# Luma Profile",
            f"- Name        : {profile.get('name') or '(not set)'}",
            f"- Language    : {profile.get('language', 'en')}",
            f"- Skill level : {profile.get('skill_level', 'beginner')}",
            f"- Domain      : {profile.get('domain', 'general')}",
            f"- Tone        : {profile.get('tone', 'plain')}",
            f"- Budget mode : {profile.get('budget_mode', 'balanced')}",
            f"- Currency    : {profile.get('currency', 'USD')}",
            f"- AI tools    : {tools}",
            f"- Learned     : {len(prefs)} preference(s)",
        ]
        for p in prefs[-5:]:
            if isinstance(p, dict) and p.get("text"):
                lines.append(f"  * {p['text']}")
        return "\n".join(lines) + "\n"

    lines = [
        "# Luma Profili",
        f"- İsim          : {profile.get('name') or '(belirlenmedi)'}",
        f"- Dil           : {profile.get('language', 'tr')}",
        f"- Seviye        : {profile.get('skill_level', 'beginner')}",
        f"- Alan          : {profile.get('domain', 'general')}",
        f"- Anlatım tarzı : {profile.get('tone', 'plain')}",
        f"- Kota modu     : {profile.get('budget_mode', 'balanced')}",
        f"- Para birimi   : {profile.get('currency', 'TRY')}",
        f"- AI araçları   : {tools}",
        f"- Öğrenilenler  : {len(prefs)} tercih",
    ]
    for p in prefs[-5:]:
        if isinstance(p, dict) and p.get("text"):
            lines.append(f"  * {p['text']}")
    return "\n".join(lines) + "\n"
