# Luma Ecosystem

> **Türkçe** | [English](./README.en.md)

Günlük yaşam, web araştırması, masaüstü otomasyonu, belge/sunum üretimi ve sade teknik destek için tasarlanmış **yerel-öncelikli kişisel AI araç ekosistemi**.

**Antigravity**, **Codex**, **Claude Code**, **Cursor** ve **Windsurf** ile yerel olarak çalışır; **macOS**, **Linux** ve **Windows** desteklidir.

> **İlk kez mi açıyorsun?** 3 dakikada kurulum için **[BASLANGIC.md](./BASLANGIC.md)**, teknik olmayan kullanım & kendi kendine özelleştirme rehberi için **[LUMA_REHBERI.md](./LUMA_REHBERI.md)**, 25+ hazır istem için **[PROMPT_BOOK.md](./PROMPT_BOOK.md)** ve hazır şablonlar için **[templates/](./templates/)** klasörüne bakabilirsin.

---

## v3.6.1-way-of-avci Yenilikleri
- **Çapraz Platform Haftalık Ar-Ge Zamanlayıcı (`luma-life schedule`):** macOS (`launchd`), Linux (`cron`) ve Windows (`schtasks`) için **yalnızca rapor + öneri** üreten güvenli zamanlayıcı (`enable`, `disable`, `status`, `--dry-run`). Otomatik uygulama (`--auto-apply`) zamanlanmış görevde kilitli/kapalıdır.
- **Windows `install.ps1` Eşitliği:** `gate_cli_path`, `mcp_server_path` ve `mcp-config` çıktısı macOS/Linux `install.sh` ile eşitlendi.
- **Modüler Kod Hijyeni & Sürüm Senkronu:** Statik HTML pano [`luma_dashboard.py`](./luma-life/scripts/luma_dashboard.py) modülüne ayrıldı (`luma_life.py` küçüldü), `luma-core/qwen_mcp.py` modernize edildi, SQLite bağlantı sızıntıları (`closing(...)`) kapatıldı ve tüm `plugin.json` / MCP sürümleri `3.6.1` (`25` native MCP aracı + taşınabilir kök `.mcp.json`) olarak eşitlendi.
- **Güncellenmiş Rehberler:** [BASLANGIC.md](./BASLANGIC.md), [LUMA_REHBERI.md](./LUMA_REHBERI.md) ve [PROMPT_BOOK.md](./PROMPT_BOOK.md) Pulse, Vault, Plans, Friction, Pack ve Schedule akışlarıyla yenilendi.
- **Editör Disiplini & Anti-Slop Kontrolü (`luma-life editorial check` + `luma-editorial` skill):** Rapor, makale ve uzun metinler için salt-okunur TR/EN klişe, şablon maddeleme, kaynaksız iddia (`[KAYNAK GEREKLİ]`) ve cümle ritmi kontrolü (`--mode academic` destekli). Metni otomatik yeniden yazmaz; MCP üzerinden `luma_editorial_check` olarak erişilebilir.
- **İki Aşamalı Kişisel Ar-Ge & Budama (`luma-life evolve brief` / `review`):** Son 14 günün pasif sinyallerinden **harcamalar hariç** PII’siz brif çıkarır (`luma_evolve_brief`), AI’ın ürettiği kişiye özel öneriyi PII + `luma-gate` kontrolüyle yalnızca `pending` olarak Inbox’a alır (`luma_evolve_propose`) ve 14 gün sonra etki/budama kontrolü yapar (`luma_evolve_review`).
- **Voice DNA & Stil Sapması (`luma-life voice learn` / `card` + `--voice`):** Kendi yazılarından ham metin saklamadan yalnızca sayısal stil parmak izi (`voice_dna.json`) çıkarır (`default`, `academic`, `work` gibi alt stiller), MCP üzerinden `luma_voice_card` verir ve `editorial check --voice` ile kendi sesinden sapmaları raporlar.
- **Teknik Olmayan Kullanıcı Başlatıcıları & Web UX:** Terminal açmadan canlı uygulamayı başlatmak için macOS'ta `Luma-Baslat.command`, Windows'ta `Luma-Baslat.bat`. Yerel web uygulamasında **Yazı & Tarzım** sekmesi (`/api/editorial/check`, `/api/voice/learn`, `/api/voice/card`) ve **1-Tıkla Hazır Görev Kartları** eklendi.

## v3.5.0-way-of-avci Yenilikleri
- **Sekmeli Web Uygulaması + `Cmd/Ctrl+K` Komut Paleti (`luma_ui.py`):** `luma_server.py`'den ayrılmış modüler arayüz (`All`, `Today & Pulse`, `Plans`, `Vault & Graph`, `Evolve & R&D`), canlı hızlı arama (`Cmd/Ctrl+K`), Koyu/Açık tema hafızası ve sıfır `.innerHTML`.
- **Kapalı Döngü Sürtünme Takibi (`luma-life friction`):** Aynı `(project, fingerprint)` **2+ farklı oturumda** tekrarlandığında otomatik olarak haftalık Ar-Ge kuyruğuna düşer; çözüm sonrası yeni bir oturumda tekrarlarsa otomatik yeniden açılır.
- **Kişiye Özel Haftalık Otomatik Ar-Ge (`luma-life pulse weekly [--auto-apply]`):** Profil + son 7 günün verisi + tekrarlanan sürtünmelerden `vault/weekly/YYYY-Www.md` raporu üretir. `--auto-apply` ile önce snapshot alıp `luma-gate` (`>= 90/100`) geçen önerileri izole `~/.luma-life/custom-*` altına uygular.
- **Paylaşılabilir Paket Sistemi (`luma-life pack export/import`):** `custom-skills`, `custom-templates`, `custom-rules` dosyalarını SHA-256, Zip-Slip, symlink, PII ve `luma-gate` duvarından geçirerek `.luma-pack.zip` olarak paylaşır.
- **Sertleştirme & MCP PII Maskeleme (`v3.5.0`):** `18` yerli MCP aracı (`luma_pulse_weekly`, `luma_friction_log`, `luma_friction_candidates` eklendi), otomatik PII/secret maskeleme ve `state_dir`/`vault_dir` symlink kaçış koruması.

---

## Bileşenler

| Modül | Rol | Kapsam |
| :--- | :--- | :--- |
| **`luma-web`** | Akıllı web tarama, çok kaynaklı araştırma, alışveriş & seyahat planlama, uzun içerik özetleme ve bilgi doğrulama | 5 skill, 1 ajan (`luma-web/`) |
| **`luma-desk`** | Dosya & uygulama organizasyonu (`luma_files.py`), PDF/Excel yardımı, sorun giderme, otomasyon ve yaratıcı belge/sunum desteği | 6 skill, 2 ajan (`luma-desk/`) |
| **`luma-build`** | Sade proje başlatma, 1 sayfalık PRD & milestone planlama, temiz kodlama, bug testi ve deterministik **Luma Gate** (`luma-gate`) | 12 skill, 3 ajan (`luma-build/`) |
| **`luma-life`** | Zero-dep **STDIO MCP** sunucusu (`luma-mcp`, `25` araç), Türkçe uyumlu **SQLite FTS5 hafıza**, adaptif profil (`eco` kota modu), güvenli Ar-Ge kutusu, canlı `127.0.0.1` web uygulaması, görev/not/bütçe | 8 skill, 1 ajan (`luma-life/`) |

---

## Hızlı Kurulum

**Gereksinim:** `luma-life` CLI ve `doctor.py` için **Python 3.9+** gerekir.

> **Not:** Kurulum klasör bağlantıları (symlink/junction) kullanır. `Luma-Ecosystem` klasörünü ileride başka bir yere taşırsanız kurulum betiğini yeni konumdan tekrar çalıştırmanız yeterlidir.

### macOS / Linux

```bash
printf "Depo adresi: " && read -r repo
git clone --single-branch --branch way_of_avci "$repo" Luma-Ecosystem
cd Luma-Ecosystem
bash install.sh
```

`install.sh` makinenizde kurulu AI araçlarını (`antigravity`, `codex`, `claude`, `cursor`, `windsurf`) otomatik algılar. Yalnızca belirli araçlar için kurmak isterseniz:

```bash
bash install.sh antigravity codex
bash install.sh claude cursor windsurf
```

Kaldırmak için:

```bash
bash install.sh --uninstall
```

### Windows (PowerShell)

```powershell
$repo = Read-Host "Depo adresi"
git clone --single-branch --branch way_of_avci "$repo" Luma-Ecosystem
cd Luma-Ecosystem
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

Yalnızca belirli bir platform için:

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1 -Targets antigravity
powershell -ExecutionPolicy Bypass -File .\install.ps1 -Targets codex
```

Kaldırmak için:

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1 -Uninstall
```

---

## Kişiselleştirme, Kişisel Ar-Ge ve Güncelleme

- **Canlı Yerel Uygulama (`luma-life app`):** Statik HTML yerine sadece kendi bilgisayarınızda (`127.0.0.1`, CSRF korumalı) çalışan etkileşimli arayüz — tarayıcıdan görev ekle/tikle, not al, bütçe gir, **tıklanabilir Mini-Obsidian okuyucu/düzenleyici**, tek tıkla **Oturumu Kapat (Pulse)** ve Geliştirme Kutusunu yönet.
  ```bash
  luma-life app
  ```
- **Tek Tıkla Oturum Açılış & Kapanış (`luma-life pulse open` / `close`):** `open`, son devir notunu, öncelikli 3 görevi, sıradaki milestone'u ve `anti_loop` uyarılarını tek bir kota dostu `eco_prompt` olarak verir; `close`, günün özetini devir notu + Obsidian vault'una kaydeder ve planları eşitler. Web uygulamasında tek adımlık **İlk Kurulum Sihirbazı**, birleşik **Vault araması** ve akıllı `[[WikiLink]]` önerileri de hazırdır.
  ```bash
  luma-life pulse open --project Atlas
  luma-life pulse close --project Atlas
  ```
- **Oturum Devir Notu (`luma-life handoff`) & Obsidian Uyumlu Vault (`luma-life vault`):** Uzun sohbeti kapatıp kotadan tasarruf etmek için devir notu al (`done`/`next`/`blockers`); `~/.luma-life/vault/` klasörünü doğrudan **Obsidian** ile açıp `[[WikiLinks]]`, `#tags`, **backlink** ve canlı uygulamadaki tıklanabilir SVG bilgi grafiğini kullan.
  ```bash
  luma-life handoff create "Sprint sonu" --project Atlas --done "API tamam" --next "Test ekle"
  luma-life vault add "Mimari" "Bkz. [[Atlas]] #design" --project Atlas
  luma-life vault sync
  ```
- **Kişiye Özel Plan, PRD & Milestone (`luma-life plan`):** Profilindeki alan ve seviyeye göre otomatik `prd`, `gdd`, `research_plan`, `story_brief`, `roadmap`, `goal_plan` veya istediğin özel türde plan oluşturur; özel başlık, milestone ve göreve dönüştürme destekler.
  ```bash
  luma-life plan create "Yeni Proje" --project Atlas
  luma-life plan section 1 --heading "Özel Kısıt" --content "Sade tut"
  luma-life plan export 1 --output docs/PLAN.md
  ```
- **Adaptif Profil (`luma-life init` / `profile`):** Dil (`tr`/`en`), deneyim seviyesi (`beginner`/`learner`/`pro`), meslek/alan ve üslup tercihinizi yerel `~/.luma-life/profile.json` dosyasında tutar.
  ```bash
  luma-life init
  luma-life profile show
  luma-life profile learn "Yanıtları kısa ve maddeli ver"
  ```
- **Güvenli Kişisel Ar-Ge (`luma-life evolve`):** Profil ve yerel görev yoğunluğunu analiz edip (`analyze`) alanınıza özel skill/şablon/kural önerileri üretir. Onaylanan skill'ler otomatik **snapshot** alınarak uygulanır ve algılanan AI araçlarınıza (`~/.agents/skills/`, `~/.claude/skills/`, Windsurf) otomatik bağlanır; geri alınca bağlantılar da temizlenir.
  ```bash
  luma-life evolve analyze
  luma-life evolve inbox
  luma-life evolve apply <proposal-id>
  luma-life evolve rollback <snapshot-id>
  ```
- **Tek Komutla Güncelleme (`luma-update`):** `~/.luma-life/` verilerinizin yedeğini alıp ortak çekirdeği `way_of_avci` dalından günceller ve testlerle doğrular.
  ```bash
  python3 luma_update.py --check
  python3 luma_update.py
  ```

---

## Sağlık Kontrolü ve Testler

Kurulumun, tüm modüllerin ve yerel yardımcı araçların sorunsuz çalıştığını doğrulamak için:

```bash
python3 doctor.py --test
```

Kırık bağlantıları temizleyip eksik yerel klasörleri onarmak için:

```bash
python3 doctor.py --heal
```

*(Windows'ta `python doctor.py --test` veya `py -3 doctor.py --test`)*

---

## Örnek Kullanım İstemleri

Kurulumdan sonra Antigravity veya Codex içinde doğrudan doğal dille kullanabilirsiniz:

- *"Hafta sonu için hava durumuna göre 2 günlük bir plan çıkar ve notlarıma kaydet."*
- *"Şu 3 dizüstü bilgisayarı güncel fiyatları, pil ömrü ve kullanıcı yorumlarıyla karşılaştırıp kaynaklı özet çıkar."*
- *"İndirilenler klasörümü incele, dosya türlerine göre nasıl düzenleyebileceğimizi ve kopya dosyaları göster."*
- *"Bu uzun PDF'i özetle ve 6 slaytlık temiz bir sunum taslağına dönüştür."*
- *"Bu küçük Python betiğindeki hatayı bul, düzelt ve temel bir test ekleyip çalıştır."*
- *"Bulut depolama ve yerel yedekleme arasındaki farkları teknik jargona boğmadan anlat; benim için hangisi mantıklı?"*

---

## Kişisel Veriler Nerede Tutulur?

Tüm kişisel notlar, görevler ve harcama kayıtları kendi bilgisayarınızda `~/.luma-life/luma.db` dosyasında yerel SQLite veritabanı olarak saklanır; harici bir sunucuya veya bulut veritabanına gönderilmez. (AI asistanınızla paylaştığınız içerikler kullandığınız AI uygulamasının kendi gizlilik kurallarına tabidir.)

## Codex görev seçimi

Codex görev yönlendirme kuralları `templates/codex-routing.md` içindedir. Yeni makinede `~/.codex/AGENTS.md` ile birleştir. `install.sh` kullanıcı kurallarını değiştirmez. Kaldırırken ilgili bölümü ayrıca sil.

Python kodunu denetlemek için isteğe bağlı olarak Ruff kurabilirsiniz.

```sh
python3 -m pip install --no-deps --only-binary=:all: --target "$HOME/.luma-life/tools/ruff-0.17.8" ruff==0.17.8
```

## Ortak proje araçları

macOS'ta Chrome ve Arial ile test edildi. Ek ortamı yeni bilgisayarda kurmak için Luma kökünde çalıştır.

```sh
bash install.sh codex
python3 -m venv ~/.luma-life/tools/suite
~/.luma-life/tools/suite/bin/python -m pip install -r luma-build/scripts/suite-requirements.txt
python3 doctor.py --test
```

Komutları ilgili projenin kökünde kullan. Girdileri kendi dosyalarınla değiştir. Görsel test için yan etkisiz yerel test sunucusu ve yeni çıktı dizini gerekir. Harici kaynaklar engellenir. PDF için LUMA_FONT ile Türkçe destekleyen bir TTF seçilebilir.

```sh
tool="$HOME/.luma-life/bin/luma-suite"
"$tool" quality kaynak.xlsx --key id --required fiyat
"$tool" visual once http://127.0.0.1:8080/
"$tool" visual sonra http://127.0.0.1:8080/ --baseline once
"$tool" report ozet.csv raporlar
"$tool" performance ornek.db 'SELECT * FROM orders WHERE id=1'
"$tool" timings kayit.har /api/orders
"$tool" memory
"$tool" backup src/app.js
"$tool" restore KIMLIK
```

Yedek ve geri yükleme varsayılan olarak önizlemedir. Yazmak için --apply gerekir. Yalnız seçili kaynak dosyaları desteklenir. Notlar ve yedekler ~/.luma-life/projects altında mutlak dizin yoluna göre ayrılır. Taşınan projeye otomatik aktarılmaz. Şifrelenmez ve kendiliğinden silinmez. Hafızaya yazmak için memory --save kullanılır.

Açık kaynak bağımlılıkları paket dağıtımlarından kurulur. Görsel kontroller [Playwright](https://github.com/microsoft/playwright-python) ve [Pillow](https://github.com/python-pillow/Pillow), raporlar [python-pptx](https://github.com/scanny/python-pptx), openpyxl ve ReportLab kullanır.

## Luma Core (macOS)

Önce normal Luma kurulumunu çalıştır. Yerel zamanlayıcı ve günlük otomatik yedekler için `bash install.sh --core --dry-run` ile önizle, ardından `bash install.sh --core` çalıştır. Kişisel eklentilerini Git dışında `~/.luma-life/extensions/` altında tutabilirsin. Ayrıntılar [Core rehberinde](luma-core/README.md).
