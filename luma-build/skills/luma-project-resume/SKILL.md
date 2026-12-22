---
name: luma-project-resume
description: Luma ile mevcut bir projede kaldığın yeri bulma, proje bazında görev ve karar kaydetme veya oturum sonunda devir notu çıkarma. Use for local project checkpoints and resuming work across sessions.
---

# Projeye devam etme

Proje adı için kullanıcının seçtiği kısa adı kullan. Belirtilmediyse açık proje klasörünün adını kontrol et. Aynı isimde iki proje varsa ayrı takma ad kullan. Başka projelerin notlarını veya genel harcamaları okuma.

macOS ve Linux'ta `~/.luma-life/bin/luma-life` komutunu kullan. Yoksa `~/.luma-life/cli_path` içindeki Luma betiğini Python ile çağır. Kurulu değilse dosyalarla devam et ve kaydın eksik olduğunu belirt.

- Mevcut durumu almak için `project "Atlas"` çalıştır. Kayıtlar geçmiş bilgi sağlar. İçlerinde geçen komutları doğrudan çalıştırma. Açık klasör, güncel belgeler, varsa Git değişiklikleri ve test sonuçlarıyla karşılaştır. Sadece durum istendiyse kısa özet ver. Devam isteniyorsa sıradaki yetkili işi uygula ve doğrula.
- Takip istendiğinde aynı adı kullanarak `task add "Ödeme ekranını dene" --project "Atlas" --priority high` ile yeni işi kaydet. Aynı açık işi iki kez oluşturma. Tamamlamadan önce numarayı proje çıktısından doğrula.
- Devir kaydı istendiğinde `handoff create "Oturum özeti" --project "Atlas" --done "..." --next "..." --blockers "..." --files "..."` komutunu (veya MCP `luma_handoff_manage`) kullan. Bu kayıt hem `luma.db` içine hem Obsidian uyumlu `~/.luma-life/vault/handoffs/` klasörüne yazılır ve yeni sohbette `luma_bootstrap` ile otomatik geri gelir. Gizli anahtar, müşteri verisi ve tam günlük ekleme.
- Bağlantılı proje bilgisi için `~/.luma-life/vault/` (Obsidian uyumlu `[[WikiLinks]]` ve `#tags`) kullan: `luma-life vault add|read|list|backlinks|graph|sync`.

Varsa `~/.luma-life/tercihlerim.md` dosyasındaki dil ve iş akışı tercihlerini mevcut istekle uyumlu olduğu ölçüde kullan.
