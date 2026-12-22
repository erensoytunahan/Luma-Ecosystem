---
name: luma-qa-test
description: Practical bug hunting, unit/smoke test writing, edge-case verification, and pre-delivery quality checks. Use when testing a feature, hunting bugs, or verifying a fix.
---

# Luma QA & Test

Use this skill to verify that code, scripts, or projects actually work reliably before calling them done.

## Verification Checklist
1. **Normal Use (Happy Path):** Confirm the main user flow succeeds cleanly.
2. **Edge Cases:** Test empty inputs, invalid formats, missing files, and boundary values.
3. **Automated Basic Tests:** Write or run lightweight unit/smoke tests and verify they pass with real terminal output.
4. **Bug Triage:** List any failing case clearly with reproduction steps, severity, and a direct fix recommendation.

Arayüzde ana akışı dar ve geniş ekranda, klavyeyle ve mümkünse boş, dolu, hata durumlarında dene. Veri yazan testleri geçici bir alanda çalıştır. Hata düzeltmelerinde eski hatayı yeniden üreten bir test ekle. Test komutu, gözlenen sonuç ve doğrulanamayan ortamları ayrı belirt.

Varsa `~/.luma-life/tercihlerim.md` dosyasındaki dil ve iş akışı tercihlerini mevcut istekle uyumlu olduğu ölçüde kullan.

Python projelerinde proje linter'ı yoksa kurulu olduğunda ~/.luma-life/tools/ruff-0.17.8/bin/ruff check --isolated --no-cache --select F821,F811,F823 -- DOSYA ile ad hatalarını kontrol et. Otomatik düzeltme yapma.

Proje kökünde `python3 ~/.agents/skills/luma-qa-test/scripts/cargo_checks.py scripts/example.py` ile statik kontrol yapıp test önerisi alabilirsin. İsteğe bağlı `test-rules.local.json` dosyasına örneğin `{"example":"example example_api"}` yazabilirsin. Bu dosyayı Git dışında tut.
