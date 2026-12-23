# 3 Dakikada Luma Ecosystem'e Başla

Hoş geldin! Teknik detaylara boğulmadan 3 dakikada kurup hemen kullanmaya başlayabilirsin.

---

## Günlük kullanım

Kurulum yapıldıysa doğrudan Codex veya Antigravity’ye Türkçe yaz. Bir örnek seçip kendi projenin adını kullan.

- **Araştırma** — “Bu üç kaynağın aynı yaş grubunu ve dönemi kullanıp kullanmadığını kontrol et. Tablo ve sayfa bağlantılarını ver.”
- **Dosyalar ve içerik** — “İndirilenler’deki kopyaları göster. Hiçbir şeyi taşıma.” veya “Bu taslağı sunumda anlatabileceğim altı başlığa dönüştür.”
- **Proje** — “Atlas projesi için tasarımı test etme görevini kaydet.” Sonra “Atlas’ta nerede kaldık?” diye sor. Kayıtlar proje adına göre ayrılır.
- **Günlük plan** — “Açık işlerimi tarihe göre sırala ve kişisel panomu aç.” Tarih kaydı kendiliğinden bildirim oluşturmaz.

Pano için **Luma Pano.command** dosyasına çift tıkla veya yeni Terminal penceresinde `luma-life dashboard` yaz. Canlı arayüzü (Yazı Kontrolü, Yazım Tarzım, Hazır Görev Kartları dahil) terminal açmadan başlatmak için macOS'ta **`Luma-Baslat.command`**, Windows'ta **`Luma-Baslat.bat`** dosyasına çift tıklayabilirsin. Pano son oluşturma anını gösterir. Güncellemek için tekrar aç. Proje filtresi ekrandaki açık görevleri ve en yeni 12 notu süzer. Tam görev listesi ve projenin son beş notu için `luma-life project "Atlas"` kullan.

Tercihler `~/.luma-life/tercihlerim.md` içinde. Aylık bütçe limiti sen belirleyene kadar kapalıdır. Proje dizinini taşımadan önce mevcut konumunda `bash install.sh --uninstall` çalıştır. Yeni konumda yeniden kur. Kayıtlar korunur.

## Adım 1 — Yeni kurulum

Terminal kullanmak istemiyorsan doğrudan **`Luma-Kur.command`** (macOS) veya **`Luma-Kur.bat`** (Windows) dosyasına çift tıklayabilirsin. Yalnızca bu klasörü Antigravity/Codex/Cursor içinde açsan bile kök `AGENTS.md` sayesinde Luma otomatik tanınır.

**macOS / Linux:**
```bash
printf "Depo adresi: " && read -r repo
git clone --single-branch --branch way_of_avci "$repo" Luma-Ecosystem
cd Luma-Ecosystem
bash install.sh
```

**Windows (PowerShell):**
```powershell
$repo = Read-Host "Depo adresi"
git clone --single-branch --branch way_of_avci "$repo" Luma-Ecosystem
cd Luma-Ecosystem
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

---

## Adım 2 — Her Şey Hazır mı Kontrol Et (15 saniye)

```bash
python3 doctor.py --test
```
*(Windows'ta `python doctor.py --test`)*

Modül kontrollerinin yanında bağlantı sayılarına da bak. Kurduğun araca göre Antigravity için `4/4`, Codex / Claude Code / Windsurf için `28/28` skill ve Codex kullanıyorsan GitHub ekleri için `3/3` beklenir. İlk kurulumda `luma-life init` ile dil ve profil tercihlerini belirleyebilirsin. Yeni oturumda görünmezse uygulamayı yeniden aç. Komut PATH içinde bulunmazsa `~/.luma-life/bin/luma-life` tam yolunu kullan.

---

## Adım 3 — İlk 5 Eğlenceli Deneme

Kurulum bittikten sonra Antigravity veya Codex'e şu 5 cümleden birini doğrudan kopyalayıp dene:

1. **İnternette Akıllı Karşılaştırma (`luma-web`):**
   > *"Şu an piyasadaki en iyi 3 kablosuz kulaklığı güncel fiyat, pil ömrü ve kullanıcı yorumlarıyla kaynaklı tablo halinde karşılaştır."*

2. **Bilgisayarda Güvenli Temizlik Planı (`luma-desk`):**
   > *"İndirilenler klasörümü incele, kopya dosyaları bul ve hiçbir şeyi silmeden önce bana düzenleme planını göster."*

3. **Kişisel Görsel Panonu Aç (`luma-life`):**
   > *"Bugün için 2 örnek görev ekle, sonra `luma-life dashboard` ile tarayıcıda kişisel panomu aç."*

4. **5 Dakikada Konu Öğren (`luma-life`):**
   > *"Bulut yedekleme ile harici disk yedekleme farkını teknik jargona boğmadan benzetmelerle anlat, bana en mantıklı çözümü öner."*

5. **Fikrini Düzenli Projeye Çevir (`luma-build`):**
   > *"Küçük bir günlük gider takip aracı yapmak istiyorum. Önce `project-manager` ile 1 sayfalık sade plan ve milestone çıkaralım."*

---

## Daha Fazlası Nerede?
- Teknik olmayan kullanım ve Luma'yı kendi kendine özelleştirme/geliştirme rehberi: **[LUMA_REHBERI.md](./LUMA_REHBERI.md)**
- 25+ hazır kopyala-yapıştır istem için: **[PROMPT_BOOK.md](./PROMPT_BOOK.md)**
- Hazır belge, seyahat, bütçe, tercih ve sade proje şablonları için: **[templates/](./templates/)**
- Tüm teknik detaylar için: **[README.md](./README.md)**

---

## v3.6 Hızlı Günlük Akış (3 Dakika)
```bash
# 1) Canlı web uygulamasını aç (ilk açılışta 1 adımlı kurulum sihirbazı çıkar)
python3 luma-life/scripts/luma_life.py app

# 2) Güne başlarken: kısa, kota-dostu Eco-Prompt
python3 luma-life/scripts/luma_life.py pulse open

# 3) Oturum biterken: otomatik devir notu + Obsidian uyumlu Vault senkronu
python3 luma-life/scripts/luma_life.py pulse close --project my-app --next "Sıradaki adım"

# 4) Haftalık Ar-Ge raporu (yalnızca rapor + öneri, kullanıcı onayı olmadan uygula yok)
python3 luma-life/scripts/luma_life.py pulse weekly
python3 luma-life/scripts/luma_life.py schedule enable --day sun --hour 20

# 5) MCP ayarını herhangi bir AI aracına bağla
python3 luma-life/scripts/luma_life.py mcp-config
```
