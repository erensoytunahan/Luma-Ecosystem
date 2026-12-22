---
name: luma-backup
description: Riskli toplu kaynak düzenlemelerinde değişiklik öncesi geri dönüş kopyası ve istenen geri yükleme.
---

# luma-backup

Kapsamlı yeniden yazım veya kaybolabilecek yerel düzenleme varsa yalnız etkilenen mevcut kaynakları önizle. Gizli içerik, veri, bağımlılık ve üretilen dosyaları hariç tut. Yetkili değişiklik öncesi aynı komuta --apply ekle ve kimliği bildir. restore KIMLIK önizlemedir. Yalnız açıkça istenen geri yüklemede --apply ekle. Mevcut dosyaların kopyası alınır. Yeni dosyalar silinmez.

Proje kökünde örnek komutu gerçek girdilere uyarla.

```sh
~/.luma-life/bin/luma-suite backup src/app.py src/view.js
```

Araç yoksa proje içi eşdeğer kontrolü uygula ve doğrulama sınırını belirt.
