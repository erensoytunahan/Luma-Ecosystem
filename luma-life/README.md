# Luma Life

**Luma Life**, günlük planlama, haftalık değerlendirme, kişisel notlar, görevler, basit harcama takibi, öğrenme koçluğu ve karmaşık teknik/mühendislik konularında anlaşılır kişisel danışmanlık sunan modüldür.

Tüm veriler yalnızca kendi bilgisayarınızda `~/.luma-life/luma.db` dosyasında saklanır.

## Yetenekler (6 Skill)

- **`luma-adapt`**: Yerel profiline (`~/.luma-life/profile.json`) göre dil, seviye (`beginner`/`learner`/`pro`) ve alan adaptasyonu; dağınık istekleri sade plana çevirir.
- **`luma-evolve`**: Alanına özel skill, şablon ve kural önerilerini ortak çekirdeği bozmadan güvenli Upgrade Inbox ve geri alınabilir snapshot ile yönetir.
- **`luma-daily`**: Günlük özetler, görevler, notlar, seyahat/alışveriş listeleri ve basit harcama takibi.
- **`luma-weekly-review`**: Haftalık kapanış, geciken işler, bütçe özeti ve gelecek haftanın ilk 3 önceliği.
- **`luma-advisor`**: Yazılım, mühendislik, donanım, güvenlik ve karmaşık teknik konularda sade açıklama ve karar desteği.
- **`luma-learning`**: Karmaşık konuları günlük benzetmeler, kısa çalışma planları ve pekiştirme sorularıyla öğreten kişisel koç.

## Uzman Ajan

- **`life-coordinator`**: Günlük planları, hatırlatmaları ve teknik/kişisel kararları tek bir sade akışta toplar.

## Hızlı CLI Komutları

### macOS / Linux

```bash
./bin/luma-life init
./bin/luma-life profile show
./bin/luma-life evolve inbox
./bin/luma-life brief
./bin/luma-life dashboard
./bin/luma-life weekly --save
./bin/luma-life task add "Fatura ödemesini kontrol et" --due 2026-12-20 --priority high
./bin/luma-life note add "Hafta sonu planı" --body "Cumartesi sabah yürüyüş + kahve" --tag kisisel
./bin/luma-life budget status
./bin/luma-life export --format md --output ~/Desktop/luma-yedek.md
```

### Windows

```powershell
.\bin\luma-life.cmd brief
.\bin\luma-life.cmd dashboard
.\bin\luma-life.cmd weekly --save
.\bin\luma-life.cmd budget status
```
