# Puanlama ve rapor (PUA-01..05, RAP-01..06)

Kod: `yanki/core/scoring.py`, `yanki/core/report/`. Ağırlıklar `[scoring]` ayarlarıyla değiştirilir ve rapora yazılır.

## Formül (PUA-04)

```text
S_m = 100 * (1 - min(1, toplam(w_i * c_i) / N_m))
P   = toplam(a_m * S_m) / toplam(a_m)      yalnızca puanı olan modüller
P   = min(P, 60)                           kesin ve kritik bir bulgu varsa
```

| Parametre | Başlangıç değeri |
| --- | --- |
| w: kritik / önemli / orta / düşük | 1,0 / 0,6 / 0,3 / 0,1 |
| a: kural / içerik / klavye | 0,30 / 0,30 / 0,40 |
| Kritik tavanı | 60 |

`c_i` güven skorudur (kural bulgularında 1). `N_m`:

| Modül | `N_m` |
| --- | --- |
| Kural | axe'ın bir kuraldan geçirdiği ya da kaldırdığı farklı öğe sayısı |
| İçerik | Denetlenen görsel ile bağlantı/düğme sayısı; analiz edilemeyen görseller hariç |
| Klavye | İleri Tab gezisindeki farklı durak sayısı |

Alt puanlar ve genel puan bir ondalığa yuvarlanır; genel puan yuvarlanmamış alt puanlardan hesaplanır. Aynı sürüm ve girdi aynı puanı verir.

## Kararlar (kullanıcı, 2026-12-10)

- **"Elle incele" bulguları puana girmez** (PUA-05). Sayıları ayrıca gösterilir; kritik tavanı, `--min-score` ve `--fail-on` yalnızca kesin bulgulara bakar.
- **Eksik alt metin bir kez sayılır.** axe (`image-alt` ve benzerleri) ile ALT-01 aynı öğeyi bildirirse bulgu içerik modülünde sayılır. İki bulgu da raporda kalır.
- **Çalışamayan ya da denetleyecek öğesi olmayan modülün puanı yoktur.** Ağırlık kalan modüllere dağıtılır ve rapor bunu söyler. Model ağırlıkları yoksa içerik puanı verilmez.

## Eşikler ve çıkış kodları (CLI-03, RAP-04)

`--min-score N`: genel puan N'nin altındaysa (ya da hesaplanamadıysa) çıkış kodu 1. `--fail-on <ciddiyet>`: o ciddiyette ya da daha ağır kesin bulgu varsa 1. Raporlar eşik aşılsa da yazılır. Bazı modüller puansızsa `--min-score` uyarı verir: eksik modülle hesaplanan puan geçebilir.

## Raporun sınırları

- PDF etiketli, dil bildirimli ve içindekiler listeli üretilir; testler yalnızca bu yapının **varlığını** denetler. PDF/UA uygunluğu (SRS RAP-01 "ayrıca doğrulanmalı") **henüz doğrulanmadı**; veraPDF gibi bir araç gerektirir.
- HTML rapor Yankı ile taranınca kesin kritik ya da önemli bulgu çıkmaz (NFR-10). Gerçek modellerle, raporun kendi kanıt görüntüsü "elle incele" bulgusu alabilir.
- `yanki compare` eşlemeyi öğe seçicisiyle yapar: sayfa yapısı değişirse aynı sorun hem giderilmiş hem yeni görünebilir.

## Puan ve bilinen hata yükü (Spearman, SRS §7.2, §8.2)

`python experiments/score_eval.py`, 2026-12-12, gerçek modeller, Set B + Set C (21 sayfa). Yük tanımı koşudan önce commit edildi.

| Yük tanımı | Tavanlı puan | Tavansız puan |
| --- | --- | --- |
| Ciddiyet ağırlıklı (ana) | **-0,945** | -0,930 |
| Hata sayısı | -0,843 | -0,840 |

Yön beklendiği gibi (yük arttıkça puan düşüyor). SRS bir eşik vermiyor. Bu sonuç zayıf bir sınamadır:

- Ana tanım puanla aynı ciddiyet ağırlıklarını kullanır; korelasyonun bir kısmı yapıdan gelir.
- 21 sayfanın 9'unda yük sıfırdır (biri dışında hepsinde puan 100).
- Fixture'lar küçüktür, çoğu tek hata türü içerir ve dedektörlerin testinde de kullanılır.
- Sıralama her zaman sezgiye uymaz: hata yükü 1,5 olan `modal_broken` 71,5 alırken, yükü 3,6 olan `alt_generic` 87,2 alır. Klavye modülünde durak sayısı az olduğu için tek bulgu puanı çok düşürür.

Ağırlıklar bu sonuca göre **ayarlanmadı**. Kalibrasyon gerçek sitelerle (Set D) ve danışmanla yapılmalıdır.
