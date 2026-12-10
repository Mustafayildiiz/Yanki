# Set A: etiketli alt metin seti (SRS §8.1)

168 görsel ve alt metin çifti. Model seçimi (SRS §8.3) ve NFR-03 ölçümü (makro F1 ≥ 0,80) bu setle yapılır:

```bash
docker compose run --rm yanki python experiments/alt_eval.py --skip-bc --verbose          # geliştirme yarısı
docker compose run --rm yanki python experiments/alt_eval.py --skip-bc --split test       # ayrılmış yarı
docker compose run --rm yanki python experiments/alt_eval.py --skip-bc --grid --download  # §8.3 adayları
```

`--grid` BLIP-2'yi de içerir. SRS §8.3 ağır karşılaştırmayı Colab ya da Kaggle GPU'suna bırakır; yerelde CPU'da çalıştırmayın. Colab (T4 GPU) için defter: [experiments/colab_blip2.ipynb](../../experiments/colab_blip2.ipynb). Defter `9bc2986` commit'ini çalıştırır; 2026-12-10 koşusunun özeti `CLAUDE.md` içindedir.

## Nasıl üretildi (sınırları okunmadan sonuç aktarılmamalı)

SRS §8.1 iki kişinin bağımsız etiketlemesini ister. Bu set **öyle üretilmedi**:

- **Etiketler yapıma göredir.** Her görsele sınıf, sabit tohumla rastgele atandı; alt metin sonra o sınıfa uyacak biçimde yazıldı. Metinleri ve `label_a` sütununu bir yapay zeka asistanı (Claude) yazdı (kullanıcı kararı, 2026-12-10).
- **İkinci etiketleyici yalnızca bir alt kümeye bakar** (60 satır, aşağıda). Bu yüzden kappa, iki insanın uyuşması değil, bir insanın yapım etiketiyle uyuşmasıdır; **vekil ölçüm** olarak raporlanır. `eksik` satırları alt kümede yoktur.
- Alt metinler gerçek sitelerden toplanmadı. Gerçek hataların dağılımı ve zorluğu farklı olabilir; bu setteki F1, Set D'deki başarıyı kanıtlamaz.
- Metinleri yazan, modülün bilinen zayıflıklarını (tek kelimelik genel ifadeler, çeviri hataları) biliyordu. Set bu örnekleri ne dışladı ne de onlara göre ayarlandı; ama bileşim (aşağıda) F1'i doğrudan etkiler.
- Görsellerin çoğu tek ve belirgin özneli fotoğraflardır. Grafik, logo, simge, bağlantı görseli ve metin ağırlıklı görsel neredeyse yoktur.

## Bileşim

| Sınıf | Satır | Alt tür (`variant`) |
| --- | --- | --- |
| uygun | 48 | `ayrintili` 39, `kisa` 9 |
| yetersiz | 38 | `kapsayici` 38 (ilgili ama genel) |
| uyumsuz | 58 | `yakin` 29 (yakın konu, yanlış özne), `uzak` 19, `genel_ifade` 10 (dosya adı, "resim", "photo") |
| eksik | 24 | `alt_yok` |

Sayılar uzlaşılmış `label` sütununa göredir. Yapımda (`label_a`) üç model sınıfı 48'erdi ve her sınıf yarı yarıya `dev` ve `test` olarak ayrıldı; `genel_ifade` satırlarının sınıfı sonradan değiştiği için (dev 4, test 6) uzlaşılmış sınıflarda ayrım tam eşit değildir. Toplam 84 + 84'tür. Sayfa dili 126 satırda `tr`, 42 satırda `en`'dir.

**`test` yarısı eşik ayarlamak ya da model seçmek için kullanılmaz.** Kalibrasyon ve §8.3 karşılaştırması `dev` üzerinde yapılır; NFR-03 kabulü `test` üzerinde raporlanır.

## İkinci etiketleyici için

1. `blind/index.html` dosyasını tarayıcıda açın. `labels.csv` dosyasına **bakmayın** (cevaplar orada).
2. 60 sorunun her birine bir sınıf seçin. Seçimler tarayıcıda saklanır; ara verebilirsiniz.
3. "Cevapları indir" ile inen `labels_b.csv` dosyasını bu klasöre (`labels.csv`'nin yanına) koyun.
4. `alt_eval.py` kappa'yı yalnızca bu 60 satır üzerinden hesaplar. Dosya yoksa kappa "bekliyor" yazılır.

Uyuşmazlık olan satırlar danışmanla görüşülüp `label` sütununda uzlaşılan değer yazılır; `label_a` ve `labels_b.csv` değiştirilmez.

## Kör etiketleme sonucu ve uzlaşma (2026-12-10)

- **Cohen kappa = 0,70** (60 satır, 48 uyuşma; `eksik` satırları yok). Bu, **tek bir insan ile yapım etiketi** arasındaki vekil ölçümdür.
- İkinci etiketleyici proje sahibidir; setin nasıl kurulduğunu gösteren çalışmayı görmüş olabilir, yani tam kör sayılmaz.
- Kappa uzlaşmadan **önceki** etiketlerle hesaplanır ve uzlaşmayla yükseltilmez.
- Kararlar (proje sahibi):
  - Dosya adı ve boş ifadeler **uyumsuz** (10 satırın hepsi; kural kodu da buna göre değişti). Sayfada o sırada "yetersiz" yazıyordu; 5 uyuşmazlık bundandır.
  - Kapsayıcı ve belirsiz ifadeler ("Bir an", "Günlük hayat") **yetersiz** kalır.
  - Yakın konulu 4 satır ve 1 ayrıntılı İngilizce açıklama için yapım etiketi kalır.
- Danışman onayı henüz alınmadı.

**Sıra:** önce ikinci etiketleme ve uzlaşma, sonra eşik kalibrasyonu. Tersi yapılırsa eşikler sonradan değişebilecek etiketlere ayarlanmış olur.

`blind/index.html` bir veri seti aracıdır; Yankı'nın arayüzü ya da raporu değildir ve NFR-10 kapsamında sayılmaz. Görsellerinin alt metni bilerek açıklayıcı değildir ("Soru N için etiketlenecek görsel"), çünkü açıklama cevabı verirdi. Bu yüzden Yankı ile taranınca kural ve klavye bulgusu çıkmaz, ama 60 görselin hepsi alt metin bulgusu üretir (10 kesin "uyumsuz"). Bu yer tutucunun "yetersiz" yerine çoğu kez "uyumsuz" çıkması, ölçümde görülen sınıf karışıklığının bir örneğidir.

## Biçim

- Görseller `images/` altındadır (JPEG, en fazla 512 piksel).
- `labels.csv` UTF-8 kodlu, başlık satırlı ve virgülle ayrılmıştır.

| Sütun | Açıklama |
| --- | --- |
| `image` | Bu klasöre göre görsel yolu |
| `alt` | Değerlendirilen alt metin. **Boş bırakılırsa** "alt özniteliği yok" sayılır; beklenen sınıf `eksik` olur. |
| `page_lang` | Sayfanın dili (`tr`, `en`). Boşsa `tr` sayılır. |
| `context` | Görselin sayfadaki bağlamı (başlık). Şimdilik yalnızca kayıt içindir. |
| `label_a` | Yapım etiketi |
| `label_b` | İkinci etiketleyicinin sınıfı (boş bırakılır; `labels_b.csv` kullanılır) |
| `label` | Uzlaşılmış son sınıf; ölçümde bu kullanılır |
| `split` | `dev` ya da `test` |
| `variant` | Satırın nasıl kurulduğu (hata çözümlemesi için) |

Sınıflar `uygun`, `yetersiz`, `uyumsuz` ve `eksik` değerlerinden biridir (ALT-06).

## Sınıf tanımları (varsayım, danışmanla doğrulanmalı)

SRS sınıfları tanımlamıyor. `fixtures/` beklentileri ve etiketleme için şu tanımlar kullanılır:

- **uygun:** Alt metin görselin içeriğini ya da sayfadaki işlevini aktarıyor. Bağlantılı logoda "X ana sayfa" uygundur.
- **yetersiz:** Alt metin görselle ilgili ama içeriği ya da işlevi aktarmayacak kadar genel ("Hayvanlar", "Bina").
- **uyumsuz:** Alt metin görselle anlamca ilgisiz (köpek fotoğrafına "kırmızı spor araba") ya da ana özneyi yanlış söylüyor. Konu yakın olsa da (kedi yerine köpek) uyumsuzdur. Dosya adı ve boş ifadeler ("resim", "image1.png") görsel hakkında hiçbir şey söylemediği için bu sınıftadır.
- **eksik:** Bilgi verici görselin alt metni ve erişilebilir adı yok.

Dekoratif görseller (`alt=""`) Set A'ya konmaz (ALT-02).

## Lisans

Görseller Wikimedia Commons'tandır (CC0 ya da kamu malı). Kaynak, yazar, lisans ve içerik karması [SOURCES.md](SOURCES.md) içindedir.

## Karşılaştırmayı yeniden üretmek

`CLAUDE.md` içindeki §8.3 tablosu (BLIP-2 hariç) `17edda2` commit'indeki kod ve etiketlerle, yapılandırmadaki varsayılan tohumla şu komuttan çıkar. Sonuç dosyası `reports/` altındadır ve depoya girmez.

```bash
docker compose run --rm yanki python experiments/alt_eval.py --skip-bc --grid --skip-captioner blip2-opt-2.7b --download --verbose --json reports/set_a_grid.json
```

## Kabul ölçümü (`test` yarısı, 2026-12-10)

`de3d0bf` commit'inde bir kez çalıştırıldı. Yapı ve geçme ölçütü koşudan önce `CLAUDE.md` içine yazıldı.

```bash
docker compose run --rm yanki python experiments/alt_eval.py --skip-bc --split test --verbose --json reports/set_a_test.json
```

| Sınıf | precision | recall | F1 | satır |
| --- | --- | --- | --- | --- |
| uygun | 0,81 | 0,92 | 0,86 | 24 |
| yetersiz | 0,68 | 0,94 | 0,79 | 18 |
| uyumsuz | 1,00 | 0,67 | 0,80 | 30 |
| eksik | 1,00 | 1,00 | 1,00 | 12 |

Makro F1 **0,863** (%95 aralık 0,79-0,93; `eksik` hariç 0,818). Aralık 84 satırın yeniden örneklenmesindendir; etiketleme yöntemindeki belirsizliği kapsamaz. Bu yarı artık kullanıldı; sonradan değiştirilen bir eşik ya da kural burada tarafsız ölçülemez.

