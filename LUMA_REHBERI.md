# Luma Rehberi — Kullanım, Kişiselleştirme ve Geliştirme

Bu rehber, **hiç teknik bilgin olmasa bile** Luma Ecosystem'i günlük hayatında rahatça kullanabilmen, kendi tarzına göre uyarlayabilmen ve zamanla yeni özellikler ekleyebilmen için hazırlandı.

---

## 1. Luma Ecosystem Nedir? (4 Sade Parça)

Luma, yapay zeka asistanına (Antigravity veya Codex) **4 farklı uzmanlık alanı** kazandırır:

| Modül | Ne Zaman Kullanırsın? | Günlük Örnek |
| :--- | :--- | :--- |
| **`luma-web`** | İnternette araştırma, karşılaştırma, özetleme, seyahat/alışveriş | *"Bu 3 telefonu güncel fiyat ve yorumlarla karşılaştır."* |
| **`luma-desk`** | Bilgisayardaki dosyalar, PDF/Excel, sunum, e-posta, sorun giderme | *"İndirilenler klasörümü incele, kopyaları bul ama silmeden plan göster."* |
| **`luma-build`** | Küçük/orta proje fikrini planlama, kodlama ve test etme | *"Bu fikrimi 1 sayfalık plana döküp M1 adımını kodlayalım."* |
| **`luma-life`** | Günlük özet, görev/not/bütçe, görsel pano, öğrenme & teknik danışman | *"Günlük özetimi çıkar ve `luma-life dashboard` panomu aç."* |

> **Önemli:** Hangi modülü veya ajanı seçeceğini ezberlemene gerek yok. Normal bir insana anlatır gibi istediğini yazman yeterli; asistan uygun beceriyi seçebilir. İstersen beceri adını da yaz.

---

## 2. Nasıl Kullanırım? (3 Altın İpucu)

1. **Ne istediğini günlük dille söyle:** *"Bana şu konuda yardım et, sonucu kısa tablo/madde olarak ver"* demek yeterlidir.
2. **Hazır istemlerden başla:** Ne yazacağını bilemediğinde **[PROMPT_BOOK.md](./PROMPT_BOOK.md)** içindeki 26 hazır istemden birini kopyalayıp `[...]` yerlerini doldur.
3. **Tehlikeli işlerde korkma:** Yönergeler bu işlemler için onay istemeyi tarif eder. Komutları kendin çalıştırdığında örneğin `--apply` seçeneği dosyaları hemen taşır.

---

## 3. Luma'yı Kendine Göre Nasıl Özelleştirirsin?

Kod yazmadan Luma'yı kendi alışkanlıklarına göre uyarlamanın 3 kolay yolu var:

### A. Kişisel tercihler

Kişisel profilini `luma-life init` komutuyla oluşturabilir veya `~/.luma-life/profile.json` ve `~/.luma-life/tercihlerim.md` dosyalarını doğrudan güncelleyebilirsin. Paketteki [örnek](./templates/tercihlerim.md) paylaşılabilir durumda kalsın.

### B. Hazır Şablonları Değiştir (`templates/`)
`templates/` klasöründeki seyahat, bütçe, toplantı notu veya proje planı dosyaları düz metin (`.md` / `.csv`) dosyalarıdır. İstediğin başlığı ekleyip çıkarabilirsin; Luma güncellediğin şablonu kullanır.

### C. Mevcut Bir Özelliğin Davranışını Değiştir
Örneğin `luma-web/skills/luma-research/SKILL.md` dosyasını herhangi bir metin editörüyle açıp *"Her zaman TL fiyatları önceliklendir"* gibi tek bir satır eklersen, bundan sonraki tüm araştırmalar o kurala uyar.

---

## 4. Kod Yazmadan Yeni Özellik (Skill) Nasıl Eklersin?

Luma'ya kendi istediğin yepyeni bir özellik eklemek sadece 3 dakikanı alır. Örnek: **"Haftalık Yemek Planlayıcı"** eklemek istediğini düşünelim:

1. `luma-life/skills/` klasörüne gir ve `luma-yemek` adında yeni bir klasör aç.
2. İçine `SKILL.md` adında bir dosya oluştur ve şunu yaz:
   ```markdown
   ---
   name: luma-yemek
   description: Bütçeye ve sevdiğim yemeklere göre haftalık yemek planı ve market alışveriş listesi çıkarır.
   ---

   # Luma Yemek Planlayıcı

   1. Haftalık 7 günlük pratik akşam yemeği önerisi çıkar.
   2. Gerekli malzemeleri tek bir market listesinde topla.
   3. Hazırlaması 30 dakikayı geçmeyen tarifleri önceliklendir.
   ```
3. Kurulum betiğini bir kez tekrar çalıştır (`bash install.sh` veya Windows'ta `.\install.ps1`) ve `python3 doctor.py --test` ile kontrol et.

Artık Luma'nın yeni bir yeteneği var! İstersen bunu doğrudan asistana *"Luma'ya şöyle bir yeni skill ekle"* diyerek de yaptırabilirsin.

---

## 5. Verilerim Nerede ve Güvenlik Kuralları

- **Yerel Saklama:** Görevlerin, notların, haftalık raporların ve harcamaların yalnızca senin bilgisayarında `~/.luma-life/` klasöründe tutulur.
- **Yedek Alma:** İstediğin zaman `luma-life export --format md --output ~/Desktop/yedek.md` komutuyla tüm kayıtlarını tek dosyaya yedekleyebilirsin.
- **AI ile Paylaşılmaması Gerekenler:** Banka şifreleri, kredi kartı numaraları, T.C. kimlik numarası veya özel erişim anahtarlarını hiçbir AI sohbetine yazma.
- **Geri Alma / Kaldırma:** Luma'yı kaldırmak istersen macOS'ta `bash install.sh --uninstall`, Windows'ta `.\install.ps1 -Uninstall` çalıştırman yeterlidir; kişisel notların (`~/.luma-life/`) silinmez.

---

## v3.6 Yeni Yetenekler (Teknik Bilgi Gerekmeden Kullanım)
- **Canlı Pano & Komut Paleti (`luma-life app`):** Sekmeler (`Today & Pulse`, `Plans`, `Vault & Graph`, `Evolve & R&D`), `Cmd/Ctrl+K` hızlı arama ve Koyu/Açık tema.
- **Obsidian Uyumlu Vault (`~/.luma-life/vault/`):** Notların, devir notların ve haftalık raporların temiz Markdown + `[[WikiLinks]]` + otomatik geri bağlantı (backlink) olarak saklanır.
- **Uyarlanabilir Planlar (`luma-life plan`):** Yazılımcıysan PRD, oyun geliştiriciysen GDD, araştırmacıysan araştırma planı, öğrenciysen hedef planı olarak şekillenir.
- **Haftalık Rapor Zamanlayıcı (`luma-life schedule enable`):** Her Pazar akşamı (ya da seçtiğin günde) yalnızca **rapor ve öneri** üretir; önerileri sen onaylamadan asla otomatik uygulamaz.
- **Paylaşılabilir Paketler (`luma-life pack export/import`):** Kendi oluşturduğun skill/şablon/kural setlerini güvenlik duvarından (`luma-gate`, PII, Zip-Slip, SHA-256) geçirerek paylaşabilirsin.
