---
name: luma-data-quality
description: CSV veya Excel içe aktarma, kaynak değişimi, veri kalitesi ve yinelenen kayıt kontrolü.
---

# luma-data-quality

Kaynak sözleşmesinden zorunlu alanları ve satır düzeyini çıkar. Bileşik anahtar için --key tekrarlanır. Benzersizliği bilinmeyen alanı anahtar seçme. Eksik, tekrarlı başlık, satır genişliği, boş zorunlu değer ve mükerrer anahtar hatalarında içe aktarmayı durdur. Sıfır geçerlidir. Formüller için önbellek eksik olabilir. Tarih, birim ve toplamları ayrıca doğrula.

Proje kökünde örnek komutu gerçek girdilere uyarla.

```sh
~/.luma-life/bin/luma-suite quality kaynak.xlsx --sheet Sayfa1 --key Kimlik --required Tutar
```

Araç yoksa proje içi eşdeğer kontrolü uygula ve doğrulama sınırını belirt.
