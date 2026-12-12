# CLAUDE.md

Bu dosya, Yankı deposunda çalışan Claude Code (ve diğer agent'lar) için çalışma talimatıdır.

## Proje

**Yankı**, web sayfalarının erişilebilirliğini (WCAG 2.2) denetleyen ve sonucu tek bir puanda toplayan, yapay zeka destekli bir araçtır. Üç modülü vardır:

1. **Kural kontrolü:** axe-core ile baz çizgisi.
2. **Alt metin analizi:** Alt metnin görsele ve sayfaya anlamsal uyumu.
3. **Klavye testi:** Tab, Enter ve Escape ile gezinme; odak sırası, klavye tuzağı, modal davranışı.

Hedef kitle profesyonellerdir. Bu yüzden her bulgu kanıt, güven skoru ve WCAG ölçütü taşır. Ayırt edici iddia, kural tabanlı araçların kaçırdığı hataları **yeni yanlış alarm üretmeden** yakalamaktır. Her tasarım kararı bu iddiayı ölçülebilir kılacak şekilde verilir.

## Ana kaynak

- **[docs/SRS.md](docs/SRS.md) bağlayıcıdır.** Gereksinim numaraları (TAR-01, ALT-04, KLV-08, NFR-03 …) oradan gelir.
- Bu dosya ile SRS çelişirse **SRS geçerlidir**. Çelişkiyi kullanıcıya bildir.
- SRS'te olmayan bir özellik ekleme. Gerekli görüyorsan önce öner.

## Mevcut durum

- **Faz 4 (API ve arayüz) tamam (2026-12-12).** `yanki/api/` (FastAPI, SQLite, tek iş parçacıklı sıralı tarama; `docker compose up api ui`), `yanki/ui/` (Streamlit; yalnızca API'yi çağırır, çekirdeği içe aktarmaz). Kararlar: SRS listesinde olmayan `GET /scans/{id}/evidence/{ad}` UI-03 için eklendi (kullanıcı kararı); kimlik doğrulama yok, portlar yalnızca 127.0.0.1; yerel ağ izni yalnızca sunucu yapılandırmasında. SRS §7.1'deki öğe, görsel analizi ve klavye adımı kayıtları ayrı tablo değil, tarama klasöründeki `report.json` içindedir. **Arayüzde sayfa kaynaklı metin yalnızca `st.text` ile yazılır** (markdown çıplak adresi bağlantıya çevirir); başlıklar `st.markdown` ile yazılmaz (görünmeyen bağlantı ekler). NFR-17 (TR/EN) ve NFR-18 (günlük) yapılmadı. Sonrasında Faz 5.
- **Faz 3 (puanlama ve rapor) tamam (2026-12-12).** Ayrıntı, kararlar ve sınırlar [docs/PUANLAMA.md](docs/PUANLAMA.md). Puan `core/scoring.py`; HTML/PDF `core/report/`; `yanki scan -f json,html,pdf --min-score --fail-on --device`, `yanki compare` (RAP-06, SRS komut listesinde yoktur). CLI-02 (`batch`) Faz 5'e alındı. PDF/UA uygunluğu doğrulanmadı. Spearman -0,945 (zayıf sınama). 
- **Faz 2 (alt metin) `main`'de (PR #1, 2026-12-10); NFR-03 Set A `test` yarısında tutuyor (makro F1 0,863), sınırlarıyla** (aşağıda). `yanki scan <hedef>` Playwright + axe-core ile tarar, görsel baytlarını toplar, klavye testini (`yanki/core/keyboard/`) çalıştırır, tarayıcı kapandıktan sonra alt metin analizini (`yanki/core/alttext/`) yapar ve JSON rapor üretir.
- Faz 0 test sayfaları `tests/pages/` altındadır. Set B `fixtures/known_issues/` (8 klavye + 7 alt metin sayfası), Set C `fixtures/clean/` (4 klavye + 2 alt metin sayfası) altındadır; her sayfanın yanında `*.expected.json` vardır. Üst düzey `expected` klavye içindir; alt metin beklentileri `alt_text` bölümündedir. Model gerektirenler `requires_models: true` ile işaretlidir; ek olarak `failed`, `decorative` ve `skipped` listeleri bulunur. Eşleme anahtarı `(rule, evidence.check, selector)`. Ölçüm: `python experiments/keyboard_eval.py` (Faz 1 sonu: Set B duyarlılık 21/21 = 20 kesin + 1 "elle incele" (`skip_link_missing`); Set C kesin yanlış alarm 0, elle incele 0).
- **Alt metin modülü (Faz 2):**
  - **Kullanıcı kararları:** PyTorch CPU + transformers. ML paketleri `ml` ekstrasındadır ve yalnızca Linux'a özel `requirements-ml.lock` ile kilitlenir. Docker imajı bunu kurar; native CI işleri torch kurmaz.
  - **Testler:** Sahte arka uç (`backend = "fake"`) gerçek arka uçla aynı sözleşmeyi uygular ama doğruluk ölçmez. Gerçek modelli testler `pytest -m models` ile çalışır (varsayılan koşuda seçilmez) ve gece çalışan `.github/workflows/models.yml` işinde koşar. `tests/conftest.py`, `models` işareti olmayan testlerde `YANKI_MODELS_DIR`'i boş bir dizine yönlendirir; böylece yereldeki ağırlıklar varsayılan testleri etkilemez.
  - **Ağırlıklar:** `yanki models download` ile sabit revizyonla indirilir. Tarama sırasında indirme yapılmaz; ağırlık yoksa kural tabanlı adımlar çalışır, model görselleri `failed/models_unavailable` olur.
  - **Görsel baytları:** Yeni ağ isteği yapılmaz. Baytlar sayfanın kendi yanıtlarından (`ImageCapture`, gezinmeden önce bağlanır, klavye testinden önce ayrılır) ya da `data:` URI'den alınır; SVG ve koklanamayan biçimler için öğe ekran görüntüsü kullanılır. Yüklenemeyen `<img>` (`naturalWidth == 0`) için ekran görüntüsü alınmaz.
  - **Kanıt:** Kural bulgularında öğe ekran görüntüsü, model bulgularında Pillow ile PNG'ye yeniden kodlanmış küçük resim kullanılır.
  - **Ölçüm (Faz 2 sonu, `python experiments/alt_eval.py`, kalibre edilmemiş eşikler):**
    - Set B alt metin duyarlılığı 20/24; model gerektirenlerde 5/9 (yetersiz 1/4, uyumsuz 4/5).
    - Set C'de 1 kesin yanlış alarm: `#c-bridge`, çeviri hatası ("asma köprü" → "drawbridge").
    - NFR-01: CPU'da görsel başına 1,58 sn (model yükleme hariç).
    - **2026-12-10, CLIP kuralı ve E5-base ile:** Set B 23/24 (model gerektirenler 8/9), Set C kesin yanlış alarm 1 (`#c-bridge`, değişmedi), elle incele 5, NFR-01 1,86 sn. `pytest -m models` 2 sapma yüzünden kırmızı: `#x-horses` "uyumsuz" yerine "yetersiz" (elle incele) ve `#c-bridge`. `#x-horses` yeni kuralın getirdiği bir **gerilemedir** (eski yapıda yakalanıyordu); eski yapıda aynı biçimde kaçan `#x-car` ise artık yakalanıyor (eski yapı aynı gün yeniden koşuldu: 20/24). Set A dev'de güven eşiğinden "elle incele" 34 model bulgusunun 17'sinden 38'inin 14'üne indi (kesin bulgu 17 → 24). Çok dilli yolun CLIP eşiği ayrıca seçilmedi. Yukarıdaki üç satır eski yapıya aittir.
    - Eşikler bu fixture'lara göre **ayarlanmadı**; kalibrasyon Set A ile yapılacak. `pytest -m models` bu 3 sapma yüzünden kırmızıdır; bu bilerek gizlenmedi.
    - Çok dilli yol (`approach = "multilingual"`, ALT-04) da uçtan uca çalıştırıldı. `alt_mismatch`'te 5/5 uyumsuz ya da yetersiz bulgusu verdi, bunların 2'si "elle incele"; `alt_ok`'ta kesin yanlış alarm 0. Yaklaşım seçimi Set A'da §8.3 protokolüyle yapılacak. `yanki models download --all` iki yolun modellerini de indirir.
  - **Bilinen sınırlar (Faz 2):** Tek kelimelik genel alt metinler ("Hayvanlar", "Bina") E5'te yüksek benzerlik alır ve "uygun" çıkar. Çeviri hataları bulgu üretebilir. CSS arka plan görselleri analiz edilmez. ALT-12 dil tespiti yalnızca TR/EN durak sözcüğü sezgiselidir. Önbellek `.yanki/cache` (ya da `YANKI_CACHE_DIR`) altındadır.
  - **Ölçümün sınırı:** Set B/C fixture'ları dedektörlerden *sonra* yazıldı; 21/21 bir üst sınırdır. Gerçek sitelerde (Set D) daha düşük çıkması beklenir. Faz 1 sonunda bulunan yanlış alarm kaynakları (tarih/saat alanı ve medya kontrolünde sahte tuzak, slider'da Enter/Boşluk sondası, modal olmayan dialogda modal kuralı, hover'ın tıklama etkisi sayılması) düzeltildi ve `widgets_ok.html`'e eklendi.
- **Faz 2 ve sonrası için ders:** fixture'lar ve `*.expected.json` dedektörden *önce* yazılır. Temiz set (Set C, Set A'nın "uygun" sınıfı) yanlış alarm üretmesi en olası örnekleri bilerek içerir; aksi hâlde "0 yanlış alarm" bir şey kanıtlamaz.
- **Set A (2026-12-10):** `fixtures/alt_text_labeled/` içinde 168 satır (uygun 48, yetersiz 38, uyumsuz 58, eksik 24; dev 84, test 84). **Etiketler yapıma göredir, Claude yazdı (kullanıcı kararı);** iki bağımsız etiketleyici yoktur. Proje sahibi 60 satırı kör sayfayla işaretledi: **kappa 0,70** (vekil ölçüm; tek insan ile yapım etiketi, uzlaşma öncesi). Kullanıcı kararı: dosya adı ve boş ifadeli alt metin **uyumsuz** (kural kodu dahil), belirsiz kapsayıcı ifade **yetersiz**. Ayrıntı ve sınırlar o klasörün README'sinde.
  - **§8.3 karşılaştırması (dev 84 satır, aynı eşikler, BLIP-base; BLIP-2 aşağıda).** Hiçbir aday **NFR-03'ü (≥ 0,80) tutmuyor**; farklar gürültü içinde (makro F1 %95 aralığı yaklaşık ±0,08). Model değiştirilmedi, seçim yapılmadı.

    | Yaklaşım / çeviri / E5 | makro F1 | AUC birleşik | sorunlu yakalanan | yanlış alarm | sn/görsel |
    | --- | --- | --- | --- | --- | --- |
    | translate / opus-mt / small (varsayılan) | 0,727 | 0,967 | 37/48 | 1/24 | 1,84 |
    | translate / tc-big / small | 0,727 | 0,962 | 35/48 | 1/24 | 1,44 |
    | multilingual / small | 0,738 | 0,963 | 44/48 | 3/24 | 1,21 |
    | translate / opus-mt / base | 0,705 | 0,975 | 41/48 | 1/24 | 1,62 |
    | translate / tc-big / base | 0,716 | 0,974 | 39/48 | 1/24 | 1,98 |
    | multilingual / base | 0,670 | 0,930 | 44/48 | 7/24 | 1,19 |

  - **Eşik ayarı tek başına yetmez (tanı; hiçbir ayar değiştirilmedi).** `ok`/`mismatch` eşikleri dev'de ayarlansa en iyi iyimser değer 0,798, çapraz doğrulamada en iyi 0,755. Aralıklar (`e5_range`, `clip_range`) ve ağırlıklar denenmedi. Skor "uygun"u sorunludan iyi ayırıyor (AUC ≈ 0,96); açık **yetersiz ile uyumsuz** ayrımında: yakın konulu 16 satırın her adayda yalnızca 2-3'ü "uyumsuz" çıkıyor.
  - **BLIP-2 tanı koşusu (Colab T4, 2026-12-10, 12 aday, dev; `reports/set_a_grid_colab.json`).** BLIP-base tahminleri CUDA'da yerel CPU ile satır satır aynı. BLIP-2 en iyi **0,770** (translate / opus-mt / small); NFR-03 yine tutmuyor. Aynı yapılandırmada BLIP-base'e fark -0,011 ile +0,043 arasında; eşli bootstrap %95 aralıklarının hepsi sıfırı içeriyor. Yakın konulu 16 satırın yalnızca 0-2'si "uyumsuz" (BLIP-base: 2-3): **darboğaz görsel açıklaması gibi görünmüyor.** `ok`/`mismatch` dev'de ayarlansa iyimser en iyi 0,798, 5 katlı çapraz doğrulamada (10 tohum ortalaması) en iyi 0,772; aynı yöntemle BLIP-base en iyi 0,740 (yukarıdaki 0,755 önceki, farklı bir analizdendir). Bootstrap ve bu çapraz doğrulama depoda olmayan tek seferlik bir betikle hesaplandı. Model seçimi değildir: OPT-2.7b lisansı yalnızca ticari olmayan araştırmaya izin verir (`docs/THIRD_PARTY_LICENSES.md`) ve CPU süresi (NFR-01) ölçülmedi. Koşu kullanıcı kararıyla Colab'da yapıldı (defter `experiments/colab_blip2.ipynb`). BLIP-2 yalnızca cuda'da fp16 yüklenir; ölçümde analiz edilemeyen satır yanlış tahmin sayılır.
  - **İki sinyalli karar kuralı: umut veren hipotez, sonuç değil (dev, 2026-12-10; ölçüldüğü anda kod değiştirilmemişti, sonra aşağıdaki ön kayıtla uygulandı).** Yetersiz/uyumsuz sınırında E5 rastgele ya da ters işliyor: P(yetersiz skoru > uyumsuz skoru) 0,29-0,54; ham CLIP'te 0,66-0,72 (TR satırlarında 0,61-0,67). Sınanan kural: birleşik skor ≥ `ok` ise uygun; değilse ham CLIP < c ise uyumsuz, değilse yetersiz. BLIP-base, 4 katlı çapraz doğrulama (3 tohum); parantez içi "uygun" satırlardaki yanlış alarm:

    | Yaklaşım / çeviri / E5 | şimdi | `ok` = 0,55 sabit | `ok` yeniden seçilir |
    | --- | --- | --- | --- |
    | translate / opus-mt / small (varsayılan) | 0,727 | 0,778 (1/24) | 0,809 (2,7/24) |
    | translate / tc-big / small | 0,727 | 0,784 (1/24) | 0,836 (2/24) |
    | multilingual / small | 0,738 | 0,801 (3/24) | 0,796 (2,7/24) |
    | translate / opus-mt / base | 0,705 | 0,814 (1/24) | 0,812 (2/24) |
    | translate / tc-big / base | 0,716 | 0,819 (1/24) | 0,839 (2,3/24) |
    | multilingual / base | 0,670 | 0,759 (7/24) | 0,742 (5,3/24) |

    Sınırlar: kuralın biçimi aynı 84 satıra bakıldıktan sonra seçildi (çapraz doğrulama yalnızca eşik seçimini korur); %95 aralık yaklaşık ±0,08; `eksik` hariç değerler yaklaşık 0,05-0,09 daha düşük; yakın konulu 16 satırın yalnızca 5-7'si yakalanıyor; analiz depoda olmayan tek seferlik betikle yapıldı. Uygulanırsa güven skoru, `needs_review` ve kanıt da CLIP kararını açıklamalı (çalışma kuralı 9); ALT-04 CLIP'i "ek sinyal" saydığı için bir sınıf sınırını tek başına belirlemesi danışmana bildirilmeli.
  - **`test` ön kaydı (2026-12-10, koşudan önce yazıldı).** Kural kullanıcı onayıyla uygulandı (commit `1ed3f53`). Dondurulan yapı: `translate` / opus-mt-tr-en / multilingual-e5-base / BLIP-base, `ok_threshold` 0,55, `mismatch_rule` clip, `clip_mismatch_cosine` 0,1778 (`alt_eval.py --skip-bc --calibrate` yeniden üretir). Dev: gerçek hat 0,830 (örneklem içi, iyimser), tahminler analizle 84/84 aynı; çapraz doğrulama tahmini 0,814 (yaklaşık 0,73-0,88). Daha ince bir eşik araması 0,195'te 0,840 buluyor; onaylanan prosedür değiştirilmedi. **Geçme ölçütü:** `test` yarısında dört sınıflı makro F1 ≥ 0,80. Koşu bir kez yapılır; sonuç görüldükten sonra eşik, model ve kural değiştirilmez; tutmazsa sapma raporlanır (SRS §8.4).
  - **`test` sonucu (bir kez koşuldu, `de3d0bf`, CPU; `reports/set_a_test.json`): makro F1 0,863 (%95 0,79-0,93), ölçüt tuttu.** `eksik` hariç 0,818 (0,72-0,90). Sorunlu alt metin 43/48 yakalandı; "uygun" satırlarda 2/24 yanlış alarm; TR 0,861, EN 0,866; NFR-01 2,74 sn/görsel. **Sınırlar:** yakın konulu yanlış öznenin 13 satırından 4'ü "uyumsuz", 5'i "yetersiz", 4'ü "uygun" çıktı; alt metinleri ve etiketleri Claude yazdı (§8.1 sapması), `test` yarısı aynı elden çıktığı için gerçek sitelerdeki başarıyı göstermez; kural biçimi `dev`'e bakılarak seçildi. `test` artık kullanıldı: yeni bir eşik ya da kural bu yarıda tarafsız ölçülemez.
- **Klavye modülü** taramada en son çalışır (sayfayı değiştirir). Sayfa yalnızca durum kirlendiyse `scan._navigate` ile, yani aynı proxy denetiminden geçerek yeniden yüklenir. Hatalar taramayı durdurmaz; uyarı + kısmi `keyboard` raporu olur (NFR-16).
  - **Etkinleştirme politikası temkinlidir (kullanıcı kararı):** form içindeki kontroller, submit/reset düğmeleri ve gerçek `href` bağlantılar asla etkinleştirilmez; sonda sınırı `max_probes`.
  - **Kanıt (KLV-10):** her klavye bulgusunda `evidence.steps` ve `evidence.screenshot` vardır. PNG'ler `ScanReport.artifacts` içinde tutulur (JSON'a girmez), içerik karmasıyla adlandırılır (`evidence/<sha16>.png`); CLI `-o` raporunun yanına yazar, stdout'ta uyarı verir.
  - **NFR-05 tanımı (kullanıcı kararı):** yanlış alarm = temiz sayfadaki `needs_review=false` klavye bulgusu; oran = yanlış alarm ÷ sekme durağı. "Elle incele" bulguları ayrı raporlanır.
  - Odak göstergesi (KLV-03) yeni bağımlılık olmadan, stdlib PNG çözücüyle (`keyboard/png.py`) odaklı/odaksız kırpım farkıyla ölçülür.
- **Bilinen sınırlar (Faz 1):** başka kökenli iframe'in içi gezilemez (odak orada tek adım sayılır); klavye JS'i de sayfanın ana dünyasında çalışır; "etki" DOM değişimi, gezinme ya da yeni dialog ile ölçülür (canvas gibi DOM'suz etkiler kaçabilir; kendiliğinden değişen sayfalarda mutasyon sinyali kapatılır); KLV-06 adayları `onclick`, kendinden başlayan `cursor:pointer` ya da etkileşimli rol ile seçilir, CDP dinleyici sorgusu kullanılmaz; temkinli politika form içindeki modal tetikleyicilerini test etmez.
- **Ağ koruması (NFR-08):** Chromium'un tüm trafiği `yanki/core/netguard.py` içindeki süreç içi proxy'den geçer. Proxy her bağlantıda adı kendisi çözer ve doğruladığı IP'ye bağlanır. `page.route` yönlendirme adımlarını yakalamadığı için politika için kullanılmaz.
- **Çekirdek async'tir** (`run_scan`). Klavye modülü aynı `Page` nesnesi üzerinde async çalışmalıdır.
- **CI** (`.github/workflows/ci.yml`) yalnızca `main`'e push'ta ve pull request'te çalışır; dal push'u tek başına tetiklemez. Faz 0 (PR #1) ve Faz 1 (PR #2) PR'larında docker işi ile Ubuntu, Windows ve macOS işleri geçti (NFR-11; klavye modülünün piksel ve konum denetimleri üç işletim sisteminde aynı sonucu verdi). CI durumu `gh` ile izlenir (`gh pr checks`).
- **Faz iş akışı:** her faz `faz-N-<konu>` dalında yapılır ve dal push edilir. **PR açmayı, CI'ı izlemeyi, birleştirmeyi (merge commit) ve dal silmeyi `gh` ile Claude yapar** (kullanıcı kararı, 2026-12-10); CI geçmeden birleştirilmez. Commit ve PR metinlerine Claude imzası ya da ortak yazar satırı eklenmez. Birleştirmeden sonra yerelde `main`'e geçilip `git pull --prune` yapılır.
- **Bilinen sınırlar (Faz 0):** iframe ve shadow DOM içindeki öğeler toplanmaz; axe ana dünyada çalışır, sayfa kodu onu bozabilir; WebRTC UDP yalnızca tarayıcı bayrağıyla kısıtlıdır; hız sınırı ve robots.txt uygulanmadı; macOS'ta `127.0.0.2` ulaşılamadığı için SSRF testleri orada gerçek bir sınama yapmaz.
- **Kural bulgusunda `rule` alanı** axe kural kimliğini taşır (`image-alt`); SRS §6.4 örneği burada gereksinim numarası kullanır. axe `incomplete` sonuçları bulgu değil, yalnızca `rules_summary` sayısıdır.
- Her fazın sonunda testler geçmelidir. Ardından kısa bir özet ver: ne yapıldı, hangi gereksinimler karşılandı, hangi sorular açık kaldı. Bir faz bitmeden sonrakine geçme.

| Faz | Kapsam | Gereksinimler |
| --- | --- | --- |
| 0 | Repo, `pyproject.toml`, kilit dosyası, CI, pytest; `yanki scan <url>` → Playwright + axe-core → ortak şema (JSON). Docker ortamı hazır. | TAR-01..05, KUR-01..03, RAP-01 (JSON), NFR-08, NFR-11, NFR-15 |
| 1 | Klavye modülü; `fixtures/known_issues` ve `fixtures/clean`, beklenen bulgularla birlikte | KLV-01..10, NFR-04, NFR-05 |
| 2 | Alt metin hattı (çeviri, BLIP, CLIP, E5), önbellek, sınıflandırma; `experiments/` karşılaştırma betiği | ALT-01..12, NFR-01, NFR-03, NFR-12, NFR-13 |
| 3 | Puanlama, HTML/PDF rapor, `--min-score` / `--fail-on`, çıkış kodları | PUA-01..05, RAP-01..06, CLI-01..04 |
| 4 | FastAPI + SQLite, arka plan taraması, ilerleme bilgisi; yalnızca API'yi çağıran Streamlit | API-01..05, UI-01, UI-03..06 |
| 5 | `yanki batch`, Lighthouse/WAVE içe aktarma, "yalnızca Yankı'nın bulduğu bulgular", CSV, tohum ve sürüm kaydı | KAR-01..05 |
| 6 | React + Vite (UI-02). **Yalnızca kullanıcı istediğinde başla.** | UI-02 |

## Mimari: altın kural

`yanki/core` **hiçbir arayüze bağımlı olmaz.** CLI (Typer), API (FastAPI) ve Streamlit yalnızca çekirdeği çağıran ince katmanlardır. React'e geçiş çekirdeğe dokunmayı gerektirmemelidir.

Hedeflenen yapı:

```text
yanki/core/{scan.py, rules.py, alttext/, keyboard/, scoring.py, report/, schema.py}
yanki/{cli.py, api/, ui/streamlit_app.py, config.py}
fixtures/{known_issues/, clean/, alt_text_labeled/}   # Set B, C, A
experiments/   tests/   docs/
```

## Teknoloji kararları

**Kesinleşmiş:**

- Python 3.11+
- Playwright (Chromium) ve enjekte edilen axe-core
- FastAPI, Typer, SQLite
- Jinja2 (autoescape açık) ve `page.pdf(tagged=True, outline=True)`
- Streamlit
- Docker, pytest
- Karşılaştırma için Lighthouse CLI ve WAVE API (yalnızca deneylerde)

**Model seçimi (kullanıcı kararı; yapılandırmayla değiştirilebilir kalır, NFR-13):**

- Görsel açıklama: **BLIP-base** (2026-12-12). BLIP-2 yalnızca GPU/Colab adayıydı, benimsenmedi.
- Uyum yöntemi: **`translate`**, önce İngilizceye çevirip standart CLIP (2026-12-12).
- E5 boyutu: **base** (2026-12-10, Set A dev; CLIP kuralıyla birlikte).
- Çeviri modeli: **`opus-mt-tr-en`** (2026-12-12).

Seçilen yapı, Set A `test` yarısında ölçülen yapıdır (makro F1 0,863). `dev`'deki §8.3 karşılaştırmasında adaylar arasında anlamlı fark çıkmamıştı; seçim bu yüzden "en iyi olduğu kanıtlandı" anlamına gelmez.

## Çalışma kuralları

1. **İzlenebilirlik:** Her modül, test ve commit mesajı ilgili gereksinim numarasını anar (ör. `KLV-05`).
2. **Test önce:** Her "Z" öncelikli gereksinim için en az bir otomatik test yazılır. Klavye ve alt metin modülleri `fixtures/` altındaki bilinen hatalı sayfalara karşı test edilir. Her fixture'ın yanında beklenen bulgular (`*.expected.json`) bulunur.
3. **CPU öncelikli:** Kod GPU olmadan çalışır. GPU varsa `--device cuda` ile seçilir. Geliştirme makinesinde GPU olduğunu varsayma (AMD RX 6700S, ROCm belirsiz).
4. **Yerel çıkarım (NFR-07):** Taranan sayfanın içeriği ve görselleri üçüncü taraf servislere gönderilmez. İnternetten yalnızca model ağırlıkları indirilir.
5. **Belirlenimcilik (NFR-06):** Aynı sürüm ve girdi aynı bulguları ve aynı puanı üretir. Tohumları sabitle. Tohum, araç sürümleri ve model sürümleri rapora yazılır.
6. **Dayanıklılık (NFR-16):** Tek bir görselin ya da öğenin hatası taramayı durdurmaz. Hata raporda "analiz edilemedi" olarak görünür.
7. **Güvenlik (NFR-08, NFR-09):**
   - Yalnızca `http` ve `https` kabul edilir.
   - Yerel ağ ve `localhost` varsayılan olarak engellidir (SSRF); açık bir ayarla izin verilir.
   - Taranan sayfanın kodu ana süreçte çalışmaz.
   - Raporlardaki sayfa kaynaklı metin her zaman kaçışlanır.
8. **Kendi erişilebilirliği (NFR-10):** Arayüz ve HTML rapor WCAG 2.2 AA'ya uyar. Yankı'nın kendi çıktısı Yankı ile taranır ve kritik ya da önemli bulgu kalmaz. Renk tek başına bilgi taşımaz.
9. **Yapay zeka bulguları:** Her bulgu 0–1 arası `confidence` taşır. Eşiğin altındakiler `needs_review: true` olur ve kesin bulgulardan ayrı gösterilir. Kural tabanlı sonuçlar yapay zeka bulgusu gibi sunulmaz; tersi de geçerlidir.
10. **Belirsizlikte dur:** Gereksinim eksik ya da çelişkiliyse varsayımını yaz ve kullanıcıya sor. Sayısal hedefleri (F1, duyarlılık vb.) kendin değiştirme.
11. **Bağımlılıklar (NFR-15):** Sürümler kilitlenir (`uv.lock` veya `requirements.lock`). Yeni bağımlılığın lisansı kontrol edilip belgelenir.

## Bulgu şeması

Bulgular pydantic ile doğrulanır (`yanki/core/schema.py`). Alanlar:

- `id`, `type`, `rule`, `severity`
- `wcag[]`, `selector`
- `evidence{alt, alt_translated, caption, similarity, screenshot, …}`
- `confidence`, `needs_review`, `recommendation`

Değer kümeleri:

- `type`: `rule` | `alt_text` | `keyboard`
- `severity`: `critical` | `important` | `moderate` | `low`

Özgün ve çevrilmiş alt metin kanıtta birlikte saklanır. Tam örnek [README.md](README.md#bulgu-şeması) ve SRS §6.4'te bulunur.

## Puanlama

```text
S_m = 100 * (1 - min(1, sum(w_i * c_i) / N_m))
P   = a_kural * S_kural + a_icerik * S_icerik + a_klavye * S_klavye
```

Başlangıç değerleri:

- `w` (critical / important / moderate / low): 1,0 / 0,6 / 0,3 / 0,1
- `a` (kural / içerik / klavye): 0,30 / 0,30 / 0,40
- Kritik bulgu tavanı: P ≤ 60

Hepsi `yanki/config.py` içinde yapılandırılabilir olur ve rapora yazılır. **Kodda sabitleme.** Değerler danışmanla görüşülüp güncellenecek.

## Kabul hedefleri (başlangıç değerleri)

- Set A'da makro F1 ≥ 0,80
- Set B'de klavye hatalarının ≥ %90'ı yakalanır
- Set C'de yanlış alarm sayfa başına ≤ %5
- CPU'da görsel başına ≤ 3 sn; ortalama sayfa ≤ 5 dk (8 çekirdek, 16 GB RAM)
- Puan sıralaması bilinen hata yüküyle uyumlu olmalı (Spearman)

Bir hedef tutmazsa gizleme; sapmayı ve olası nedenini raporla.

## Yapma

- Kullanıcıya sormadan model, kütüphane ya da mimari değiştirme.
- Bulguları sayfa verisiyle birlikte dış servise gönderme.
- GPU'ya bağımlı kod yazma.
- Test geçsin diye fixture beklentilerini gevşetme.
- Kapsam dışı özellik ekleme: Flutter arayüz, mobil uygulama denetimi, otomatik düzeltme, gerçek ekran okuyucu testi.

## Docker: birincil ortam

Proje **Docker içinde** çalıştırılır ve test edilir. Python, Playwright ve modelleri ana makineye (Windows) kurma. Testleri, taramaları ve betikleri konteynerde çalıştır.

- **Taban imaj:** `mcr.microsoft.com/playwright/python:v1.65.2-noble`. İmajda tarayıcılar (`/ms-playwright`) ve sistem bağımlılıkları hazırdır, ama Python `playwright` paketi **yoktur**; Faz 0'da kilit dosyasıyla `/opt/venv` içine kurulur. Faz 0'da `pyproject.toml` / kilit dosyasındaki `playwright` sürümü imaj etiketiyle **aynı** sabitlenmeli (`1.65.2`). Biri yükseltilirse diğeri de yükseltilir.
- **Python ortamı:** `/opt/venv` içindedir. `requirements-ml.lock` dosyasından (hash'li; temel + dev + ml, yalnızca Linux, torch CPU indeksinden) kurulur, ardından paket `pip install --no-deps -e .` ile kurulur. Torch'suz `requirements.lock` native CI işleri (Windows, Linux, macOS) içindir.
- **Kilit aracı: uv** (`uv pip compile --universal --generate-hashes --extra dev [--extra ml]`). İki kilit `scripts/lock.sh` ile konteynerde üretilir; ml kilidinin platform kısıtı pyproject'in geçici kopyasına eklenir (temel kilidi daraltmasın diye). Bağımlılık eklerken `pyproject.toml`'u güncelle, kilidi yeniden üret, `docs/THIRD_PARTY_LICENSES.md`'ye lisansı ekle (testle zorunlu), sonra `docker compose build`.
- **axe-core** `yanki/core/vendor/axe.min.js` olarak gömülüdür (4.14.0, MPL-2.0). Yükseltirken npm `dist.integrity` ile doğrula, `yanki/core/rules.py` içindeki `AXE_VERSION`/`AXE_SHA256` ve lisans listesini güncelle.
- **Kaynak kod:** `/app` dizinine bind mount ile bağlanır. Bağımlılık değişikliğinden sonra `docker compose build` gerekir.
- **Modeller:** `HF_HOME=/models` (`yanki-models` volume'ü).
- **Kullanıcı ve yetkiler:** Konteyner root olmayan `pwuser` ile, `cap_drop: ALL` ve `no-new-privileges` altında çalışır. Bu ayarları gevşetme. Gerekiyorsa önce sor.
- **`/dev/shm`:** `shm_size: 1gb` Chromium için gereklidir.
- **Yerel ağ:** Konteynerde `localhost` konteynerin kendisidir. Ana makinedeki bir sayfa `host.docker.internal` ile ve SSRF izin ayarı açılarak taranır. Fixture sayfaları ağ yerine dosya yoluyla (`file://`, TAR-01) ya da konteyner içi sunucuyla test edilir.
- **Satır sonları:** `.gitattributes` dosyası LF'yi zorlar; konteynerde çalışan betikler CRLF ile bozulmaz.

## Komutlar

```bash
docker compose build                                   # imajı oluştur / bağımlılık değişince yeniden oluştur
docker compose run --rm yanki                          # konteynerde kabuk
docker compose run --rm yanki pytest                   # testler
docker compose run --rm yanki pytest --cov             # testler + kapsam raporu
docker compose run --rm yanki ruff check .             # lint
docker compose run --rm yanki ruff format .            # biçimlendirme
docker compose run --rm yanki yanki scan <url|dosya> -o reports/sonuc.json
docker compose up api ui                               # REST API :8000, arayüz :8501
docker compose run --rm yanki yanki models download    # alt metin modellerini indir (/models)
docker compose run --rm yanki pytest -m models         # gerçek modelli testler
docker compose run --rm yanki python experiments/alt_eval.py      # alt metin ölçümü
docker compose run --rm yanki python experiments/keyboard_eval.py # klavye ölçümü
docker compose run --rm yanki bash scripts/lock.sh     # iki kilit dosyasını yeniden üret
```

Windows'ta Git Bash, `/app` gibi konteyner yollarını dönüştürür. Bu yüzden `-v` ve `-w` gibi argümanlarda `MSYS_NO_PATHCONV=1` ayarla ya da PowerShell kullan.

## Ortam

- Geliştirme makinesi Windows'tur. Docker sayesinde Linux konteynerinde çalışılır; kod yine de Windows, Linux ve macOS'ta çalışmalıdır (NFR-11). Yol işlemlerinde `pathlib` kullan.
- Docker Desktop AMD GPU'yu (RX 6700S) konteynere geçirmez. Konteyner her zaman CPU ile çalışır.
- Ağır model deneyleri Colab veya Kaggle GPU'sunda yapılır. Seçilen yapının CPU süresi ayrıca ölçülür.

## Açık sorular

1. SRS §6.4'teki şema örneğinde `evidence.alt_translated` yok. Oysa ALT-04 özgün ve çevrilmiş metnin birlikte saklanmasını istiyor ve agent talimatındaki şema bu alanı içeriyor. Şimdilik alan şemaya dahil edildi; SRS'in güncellenmesi gerekebilir.
2. CLI-04'ün (`--device cpu|cuda`) önceliği kaynak SRS'te belirtilmemiş.
3. ~~`opus-mt-tc-big-tr-en` lisansı~~ Kontrol edildi: CC-BY-4.0, atıf şartıyla aday olabilir (`docs/THIRD_PARTY_LICENSES.md`). Ancak model kartlarının kısıtları danışmanla değerlendirilmeli: OpenAI CLIP kartı "deployed use out of scope" der, BLIP kartı "research purposes only" der.
4. Proje lisansı henüz belirlenmedi.
5. axe `incomplete` sonuçları "elle incele" bulguları olarak (`needs_review`) raporlansın mı? Şimdilik yalnızca sayıları yazılıyor.
6. Hız sınırı ve robots.txt (README'de "planlanıyor") hangi fazda uygulanacak?
7. SRS'teki `rule` alanı kural bulgularında axe kimliği mi, gereksinim numarası mı olmalı? Şimdilik axe kimliği.
8. KLV-08 "Escape kapatmıyor" bulgusu APG desenine dayanır; WCAG'de doğrudan karşılığı yoktur. Şimdilik 2.1.1 ile eşlendi.
9. Klavye ciddiyet ve güven başlangıç değerleri (`KeyboardConfig.severity` / `confidence`; tuzak, odaklanamaz ve etkinleşmez öğe `critical`) danışmanla kalibre edilmeli. KLV-04 sapmasının seçicisi sıçramanın *vardığı* öğedir (pozitif tabindex'te suçlu olan önceki öğe `evidence.previous`'tadır).
10. Alt metin sınıfları SRS'te tanımlı değil. Tanımlar `fixtures/alt_text_labeled/README.md` içindedir; dosya adı ve boş ifade "uyumsuz" (kullanıcı kararı, 2026-12-10), yakın konuda yanlış özne "uyumsuz" (Claude'un eklediği varsayım). Danışmanla doğrulanmalı.
11. ~~ALT-01 ile axe çift sayımı~~ Karar verildi (kullanıcı, 2026-12-10): bir kez, içerik modülünde sayılır.
12. Alt metin ciddiyetleri (`AltTextConfig.severity`: eksik `critical`, genel ifade ve uyumsuz `important`, yetersiz `moderate`, ALT-11 ve ALT-12 `low`) ile `ok` eşiği, ağırlıklar ve aralıklar kalibre edilmemiş başlangıç değerleridir. CLIP eşiği (0,1778) ve E5 boyutu Set A `dev`'de seçildi.
13. Tek kelimelik genel alt metinleri "yetersiz" saymak için model dışı bir sinyal (ör. sözcük sayısı ile açıklamanın ayrıntısı) Set A'da denenebilir. Fixture'lara göre ayarlamamak için şimdilik eklenmedi.
14. **SRS §8.1 sapması (danışmana bildirilmeli):** Set A iki bağımsız etiketleyiciyle değil, yapıma göre etiketlendi (metinleri Claude yazdı); kappa (0,70) yalnızca 60 satırlık alt kümede, proje sahibi ile yapım etiketi arasındadır. Bu, NFR-03 sonucunun geçerliliğini sınırlar. Kabul edilebilir mi, yoksa iki insan etiketleyici mi gerekiyor?
15. **ALT-04 yorumu (danışmana bildirilmeli):** SRS, E5'i ana ve CLIP'i ek sinyal sayar. Uygulanan kuralda `uygun` kararı yine birleşik skorla verilir, ama yetersiz/uyumsuz sınırını CLIP tek başına belirler (kullanıcı kararı, 2026-12-10; `mismatch_rule = "score"` eski davranışı verir). Ayrıca BLIP-2 denemesi açığı kapatmadı; SRS risk tablosu öneri metninin sonuca göre güncellenmesini ister.
