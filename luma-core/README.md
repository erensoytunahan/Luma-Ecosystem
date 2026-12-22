# Luma Core

Yerel durum ve arşivler `~/.luma-life` altında tutulur. `Luma Pano.command` panoyu açar. Core oturum açıldığında ve 30 dakikada bir panoyu yeniler. Açık sayfayı tekrar yükle. Yeni uyarılar macOS bildirimlerine bir kez gönderilir. Sistem ayarları bildirimin görünmesini engelleyebilir.

| Komut | İşlev |
|---|---|
| `luma-core health --refresh` | Zamanlayıcıyı, durum kayıtlarını ve Gemini kotasını kontrol eder. |
| `luma-core models` | Kota yoksa Codex, varsa Gemini Helium High önerir. |
| `luma-core ask "anonim soru"` | Açıkça istenen ikinci görüş için kotayı kontrol eder. Kota yoksa 3 koduyla çıkar ve mevcut Codex sohbeti devam eder. |
| `luma-core memory` | Geçerli projedeki son 10 ortak kararı okur. |
| `luma-core memory "karar ve gerekçesi"` | Yalnızca açıkça istenen, paylaşılabilir kararı yerel `luma-suite` hafızasına ekler. Codex ve Antigravity aynı klasörde aynı komutu kullanabilir. |

## Yedekler

Her gün bir kez yerel ZIP oluşturulur. Son 14 günlük arşiv saklanır. `projects`, `custom-skills`, `custom-templates`, `custom-rules`, `extensions`, SQLite (`luma.db`), `profile.json` ve Luma tercihleri dahildir. Parola, oturum çerezi, Python ortamı ve sistem Anahtar Zinciri dahil değildir. ZIP şifreli değildir. Aynı disk üzerindeki kopya disk arızasına karşı korumaz.

`luma-core backup --dry-run` kapsamı sayar. `luma-core restore YYYY-MM-DD YENİ_KLASÖR --dry-run` arşivi sınar. Son seçeneği kaldırarak boş bir konuma çıkar. Mevcut klasörün üzerine yazılmaz.

## Kişisel Eklentiler (`~/.luma-life/extensions/`)

Belirli bir kuruma, hesaba veya kişisel iş akışına özel betikleri ortak Git reposu yerine `~/.luma-life/extensions/` altında tut. Bu klasör Git dışında kalır ve günlük yerel yedeklere otomatik dahil edilir.

## Zamanlama

macOS görevi `local.luma.core` kullanıcı oturumunda 30 dakikada bir çalışır. Gemini kotasını altı saatte bir yeniler.

Görevi durdurmak için `launchctl bootout gui/$(id -u) ~/Library/LaunchAgents/local.luma.core.plist` kullan. Oturum açılışında da kapalı tutmak için ilgili plist dosyasını LaunchAgents dışına taşı. Core kurulumu tekrar çalıştırılarak servis başlatılabilir.

## Yerel Qwen araçları

Qwen yalnızca bağımsız Luma arka plan otomasyonları ve çevrimdışı kullanım içindir.

Yerel Qwen kuruluysa `luma-fikir 'Python listesinde sırayı koruyarak tekrarları nasıl kaldırırım?'`
veya `printf '%s' 'Bir sınır durumu öner' | luma-fikir -` kullan.
Komut `~/.local/bin/ollama` ve önceden indirilmiş `qwen2.5-coder:7b` gerektirir.
Sunucu kapalıysa yalnızca istek süresince başlatılır. Açık sunucu kapatılmaz.
Soru en fazla 4000 karakter, yanıt en fazla 512 tokendir. Komut dosya taramaz,
model çıktısını çalıştırmaz ve hata durumunda buluta geçmez.

## Terminalden yerel görev çalıştırma

Terminalde `luma-core local 'Bu cümleyi sadeleştir: ...'` kullan.
Standart girdi için soru yerine `-` ver. Python dosyası için örnek:

    luma-core local 'İki sayıyı toplayan fonksiyon ve testlerini yaz' toplam.py

Komut sadece yerel Qwen modeline gider. Token sayıları stderr üzerinden raporlanır. Yeni Python dosyasının sözdizimi kontrol edilir. Var olan dosyalar değiştirilmez. Üretilen kodu çalıştırmadan önce incele.
