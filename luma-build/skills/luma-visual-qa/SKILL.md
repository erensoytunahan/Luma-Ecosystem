---
name: luma-visual-qa
description: Web arayüzü değişikliği sonrası mobil ve masaüstü taşma, kırpılma ve görsel regresyon denetimi.
---

# luma-visual-qa

Aynı ekranı düzenleme öncesinde --baseline olmadan onceki dizinine al. Sonrasında aynı fixture ve görünümle karşılaştır. 390 ve 1440 PNG dosyalarını incele. changedBox değişen piksel sınırıdır. Dinamik içerik ve amaçlı farkları ayır. Erişilemeyen ekranları bildirmeyi unutma. Yalnız güvenilir, yan etkisiz yerel test sayfasında çalıştır. GET veri yazabilir. Gerçek kullanıcı verisi içeren görüntüleri saklama. Çıktı için yeni geçici dizin adı kullan.

Proje kökünde örnek komutu gerçek girdilere uyarla.

```sh
~/.luma-life/bin/luma-suite visual yeni http://127.0.0.1:8080/ --ready main --baseline onceki
```

Araç yoksa proje içi eşdeğer kontrolü uygula ve doğrulama sınırını belirt.
