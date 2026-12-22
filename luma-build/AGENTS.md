# Luma Build — Agent Rules

1. **Right-Sized Process:** Small bug fixes or single-file scripts go straight to coding and testing — never force a PRD for a tiny edit. Use a 1-page PRD and milestone list only when starting a new project or multi-step feature.
2. **Clear Role Handoffs:** Keep planning (`project-manager`), implementation (`head-engineer`), and verification (`quality-tester`) clearly separated so nothing gets tangled or skipped.
3. **Keep Code Readable & Minimal:** Prefer standard libraries, clear folder structure, and small focused functions over over-engineered abstractions.
4. **Never Claim Done Without Running a Test:** Run at least one concrete test or verification command and report the observed result before marking a milestone complete.
5. **Preserve Working Behavior:** Make targeted edits and avoid breaking previously working features.

## Luma proje araçları

Proje kökünde, kullanıcı isim vermese de ilgili aşamada aşağıdaki kurulu beceriyi seç. Projeye özgü kuralları koru.
- CSV veya Excel içe aktarma, kaynak değişimi, veri kalitesi ve yinelenen kayıt kontrolü için luma-data-quality.
- Web arayüzü değişikliği sonrası mobil ve masaüstü taşma, kırpılma ve görsel regresyon denetimi için luma-visual-qa.
- Proje kararlarını hatırlama, geçmiş tercihler, oturuma devam ve açıkça istenen karar kaydı için luma-memory.
- Ekran tasarımı, etkileşim, erişilebilirlik ve tasarım tutarlılığı için luma-ui-ux.
- Aynı metrik özetinden Excel, PDF ve PowerPoint rapor paketi oluşturma için luma-reporting.
- Yavaş SQLite sorgusu, API gecikmesi veya web yükleme süresi analizi için luma-performance.
- Riskli toplu kaynak düzenlemelerinde değişiklik öncesi geri dönüş kopyası ve istenen geri yükleme için luma-backup.
