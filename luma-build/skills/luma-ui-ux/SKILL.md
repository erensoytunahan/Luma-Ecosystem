---
name: luma-ui-ux
description: Ekran tasarımı, etkileşim, erişilebilirlik ve tasarım tutarlılığı.
---

# luma-ui-ux

Önce projenin mevcut bileşenlerini ve tasarım değişkenlerini incele. Yazı boyutu, renk, etiketsiz düğme ve kırpılma adaylarını kontrol et. Görsel QA çıktısı varsa yeniden kullan. Dar ve geniş ekranda odak sırası, klavye, kontrast, yükleniyor, boş ve hata durumlarını ayrıca dene. Özel platformlarda eşdeğer yerel önizleme kullan. Yalnız güvenilir, yan etkisiz yerel test sayfasında çalıştır. GET veri yazabilir. Gerçek kullanıcı verisi içeren görüntüleri saklama. Çıktı için yeni geçici dizin adı kullan.

Proje kökünde örnek komutu gerçek girdilere uyarla.

```sh
~/.luma-life/bin/luma-suite visual inceleme http://127.0.0.1:8080/ --ready main
```

Araç yoksa proje içi eşdeğer kontrolü uygula ve doğrulama sınırını belirt.
