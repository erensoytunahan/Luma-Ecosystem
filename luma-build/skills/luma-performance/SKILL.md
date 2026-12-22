---
name: luma-performance
description: Yavaş SQLite sorgusu, API gecikmesi veya web yükleme süresi analizi.
---

# luma-performance

SQLite için EXPLAIN QUERY PLAN ile tarama ve indeks kullanımını belirle. Web için visual çıktısındaki loadMs ilk göstergedir. Yan etkisiz yerel test uç noktalarında aynı girdilerle ısınma ve en az beş tekrar yap. Medyan ve en kötü süreyi önce ve sonra karşılaştır. Sonuç eşitliğini doğrula. Üretim yük testi yapma.

Proje kökünde örnek komutu gerçek girdilere uyarla.

```sh
~/.luma-life/bin/luma-suite performance ornek.sqlite3 "SELECT * FROM tablo WHERE id=1"
```

Araç yoksa proje içi eşdeğer kontrolü uygula ve doğrulama sınırını belirt.

Mevcut yerel HAR kaydını ağ isteği yapmadan incelemek için `~/.luma-life/bin/luma-suite timings kayit.har /api/items --method GET` kullan. Tam yol ve yöntem eşleşir, farklı alan adları ve sorgu parametreleri birlikte sayılır. Tek sunucu ve karşılaştırılabilir girdiler kullan. HAR dosyası hassas veri içerebilir, paylaşma.
