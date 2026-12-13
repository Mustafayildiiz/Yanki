# Üçüncü taraf bileşenler ve lisanslar

Bu liste NFR-15 için tutulur. Bağımlılıklar `requirements.lock` dosyasında kesin sürüm ve hash ile sabitlenmiştir. Yeni bir bağımlılık eklendiğinde lisansı kontrol edilir ve bu tabloya eklenir. `tests/test_project.py`, kilitli her paketin burada listelenmesini zorunlu kılar.

Tablo `scripts/list_licenses.py` ile üretilir; belirsiz satırlar elle doğrulanır.

## Gömülü bileşenler

| Bileşen | Sürüm | Lisans | Konum | Doğrulama |
| --- | --- | --- | --- | --- |
| axe-core | 4.14.0 | MPL-2.0 | `yanki/core/vendor/axe.min.js` (lisans metni: `axe-core.LICENSE`) | npm tarball `dist.integrity` (sha512) ile doğrulandı. Dosyanın SHA-256 değeri `yanki/core/rules.py` içinde sabitlidir ve testle denetlenir. |

axe-core değiştirilmeden, özgün lisans başlığıyla dağıtılır. MPL-2.0 dosya düzeyinde bir copyleft lisansıdır. Dosyanın kendisi değiştirilirse değişiklikler aynı lisansla yayımlanmalıdır.

## Çalışma ortamı

| Bileşen | Sürüm | Lisans | Not |
| --- | --- | --- | --- |
| Playwright Docker imajı | `mcr.microsoft.com/playwright/python:v1.65.2-noble` | Apache-2.0 (Playwright). İmajdaki Ubuntu paketleri kendi lisanslarıyla gelir. | Chromium 159.0.8154.6 içerir (BSD-3-Clause ve bileşenleri). |

## Python paketleri (`requirements.lock`)

| Paket | Sürüm | Lisans | Not |
| --- | --- | --- | --- |
| altair | 6.4.0 | BSD-3-Clause | API/arayüz bağımlılığı |
| annotated-doc | 0.0.6 | MIT |  |
| annotated-types | 0.8.0 | MIT |  |
| attrs | 26.1.0 | MIT | API/arayüz bağımlılığı |
| certifi | 2026.11.20 | MPL-2.0 | Mozilla CA listesi |
| charset-normalizer | 3.5.3 | MIT | API/arayüz bağımlılığı |
| colorama | 0.4.6 | BSD-3-Clause | Yalnızca Windows (`sys_platform == 'win32'`); lisans elle doğrulandı |
| coverage | 7.17.3 | Apache-2.0 | geliştirme |
| fastapi | 0.168.0 | MIT | REST API (API-01..05) |
| greenlet | 3.5.6 | MIT AND PSF-2.0 |  |
| httpcore | 1.0.9 | BSD-3-Clause | API/arayüz bağımlılığı |
| httpx | 0.29.0 | BSD-3-Clause | geliştirme (API testleri) |
| iniconfig | 2.3.1 | MIT | geliştirme |
| itsdangerous | 2.2.0 | BSD-3-Clause | API/arayüz bağımlılığı |
| jinja2 | 3.1.6 | BSD-3-Clause | HTML rapor (RAP-01); torch da kullanır |
| jsonschema | 4.26.0 | MIT | API/arayüz bağımlılığı |
| jsonschema-specifications | 2025.9.1 | MIT | API/arayüz bağımlılığı |
| markdown-it-py | 4.3.0 | MIT |  |
| markupsafe | 3.0.4 | BSD-3-Clause | jinja2 kaçışlaması |
| mdurl | 0.1.2 | MIT |  |
| narwhals | 2.31.0 | MIT | API/arayüz bağımlılığı |
| opentelemetry-api | 1.46.1 | Apache-2.0 | API/arayüz bağımlılığı |
| packaging | 26.3 | Apache-2.0 OR BSD-2-Clause | geliştirme |
| pandas | 3.1.2 | BSD-3-Clause | API/arayüz bağımlılığı |
| playwright | 1.65.2 | Apache-2.0 | Docker taban imajıyla aynı sürüm |
| pluggy | 1.7.0 | MIT | geliştirme |
| protobuf | 7.37.0 | BSD-3-Clause | API/arayüz bağımlılığı |
| pyarrow | 26.0.1 | Apache-2.0 | API/arayüz bağımlılığı |
| pydantic | 2.14.3 | MIT |  |
| pydantic-core | 2.50.4 | MIT |  |
| pydeck | 0.9.4 | Apache-2.0 | API/arayüz bağımlılığı |
| pygments | 2.21.0 | BSD-2-Clause |  |
| pytest | 9.2.0 | MIT | geliştirme |
| pytest-cov | 7.1.0 | MIT | geliştirme |
| python-dateutil | 4.0.0 | BSD-3-Clause | API/arayüz bağımlılığı |
| python-multipart | 0.0.34 | Apache-2.0 | API/arayüz bağımlılığı |
| referencing | 0.37.0 | MIT | API/arayüz bağımlılığı |
| requests | 2.34.2 | Apache-2.0 | API/arayüz bağımlılığı |
| rich | 15.0.0 | MIT |  |
| rpds-py | 2026.9.1 | MIT | API/arayüz bağımlılığı |
| ruff | 0.17.5 | MIT | geliştirme |
| shellingham | 1.5.4 | ISC |  |
| starlette | 1.10.0 | BSD-3-Clause | API/arayüz bağımlılığı |
| streamlit | 1.68.0 | Apache-2.0 | Demo arayüzü (UI-01) |
| typer | 0.29.1 | MIT |  |
| typing-extensions | 4.16.0 | PSF-2.0 |  |
| typing-inspection | 0.4.5 | MIT |  |
| tzdata | 2026.6 | Apache-2.0 | API/arayüz bağımlılığı |
| urllib3 | 2.8.0 | MIT | API/arayüz bağımlılığı |
| uvicorn | 0.56.0 | BSD-3-Clause | API sunucusu |
| watchdog | 7.1.1 | Apache-2.0 | API/arayüz bağımlılığı |
| websockets | 17.4 | BSD-3-Clause | API/arayüz bağımlılığı |

## Python paketleri, ML ekstrası (`requirements-ml.lock`, yalnızca Linux)

Docker imajı `requirements-ml.lock` dosyasını kurar. Bu kilit yukarıdaki paketlere ek olarak alt metin modelleri (Faz 2) için aşağıdakileri içerir (bir kısmı API ve arayüz eklenince temel kilitte de yer alır). `torch`, CPU indeksinden (`download.pytorch.org/whl/cpu`) gelir; CUDA paketleri kurulmaz. Ham metadata'daki belirsiz lisans adları SPDX'e çevrilip elle doğrulandı.

| Paket | Sürüm | Lisans | Not |
| --- | --- | --- | --- |
| anyio | 4.16.0 | MIT | huggingface-hub bağımlılığı |
| click | 8.5.1 | BSD-3-Clause | |
| filelock | 4.2.10 | MIT | |
| fsspec | 2026.9.0 | BSD-3-Clause | |
| h11 | 0.16.0 | MIT | |
| hf-xet | 1.8.0 | Apache-2.0 | Model indirme |
| httpcore2 | 2.16.2 | BSD-3-Clause | |
| httpx2 | 2.16.2 | BSD-3-Clause | |
| huggingface-hub | 2.4.0 | Apache-2.0 | Model indirme; yalnızca `yanki models download` ağa çıkar |
| idna | 3.20 | BSD-3-Clause | |
| mpmath | 1.3.0 | BSD-3-Clause | |
| networkx | 3.6.1 / 3.7 | BSD-3-Clause | Python sürümüne göre |
| numpy | 2.4.6 / 2.5.5 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 | Python sürümüne göre |
| pillow | 13.0.0 | MIT-CMU | Görsel çözme ve küçük resim |
| pyyaml | 6.0.3 | MIT | |
| regex | 2026.11.15 | Apache-2.0 AND CNRI-Python | |
| safetensors | 0.8.0 | Apache-2.0 | |
| sentencepiece | 0.2.3 | Apache-2.0 | MarianMT ve E5 belirteçleyicisi |
| setuptools | 84.2.1 | MIT | |
| sympy | 1.14.0 | BSD-3-Clause | |
| tokenizers | 0.23.3 | Apache-2.0 | |
| torch | 2.15.0+cpu | Apache-2.0 AND Apache-2.0 WITH LLVM-exception AND BSD-2-Clause AND BSD-3-Clause AND BSL-1.0 AND ISC AND MIT AND Zlib | Metadata `License-Expression` |
| tqdm | 4.70.1 | MPL-2.0 AND MIT | |
| transformers | 5.23.0 | Apache-2.0 | |
| truststore | 0.10.5 | MIT | |

## Model ağırlıkları (dağıtılmaz; `yanki models download` ile indirilir)

Ağırlıklar imaja ve depoya girmez; `HF_HOME` (`/models` volume'ü) altına indirilir. Her model sabit bir revizyonla (commit SHA) yüklenir; revizyon `yanki/config.py` içindedir ve rapora yazılır (NFR-06). Lisanslar 2026-11-16'da model kartlarından ve kaynak depolardan doğrulandı.

| Model | Revizyon | Lisans | Kullanım ve kart notları |
| --- | --- | --- | --- |
| `Salesforce/blip-image-captioning-base` | `82a3776` | BSD-3-Clause | Varsayılan görsel açıklama (ALT-05). Kart: "This release is for research purposes only in support of an academic paper." Kaynak depo (salesforce/BLIP) Mart 2026'da arşivlendi. |
| `Salesforce/blip2-opt-2.7b` | `59a1ef6` | Kart: MIT. İçindeki dil modeli `facebook/opt-2.7b`: `license: other`, `commercial: false` | Aday görsel açıklama (SRS §8.3), varsayılan değil; yalnızca araştırma karşılaştırmasında kullanılır (2026-12-10'da kontrol edildi). Meta'nın OPT lisans metni (metaseq `projects/OPT/MODEL_LICENSE.md`, başlığı "OPT-175B License Agreement") yalnızca ticari olmayan araştırmaya izin verir; yazılımın ve ürettiği verinin ticari ya da üretim amaçlı kullanımını yasaklar. Kart ayrıca "research purposes only" der. Varsayılan yapılacaksa önce danışmanla değerlendirilmeli (proje lisansı açık sorusuyla birlikte). |
| `Helsinki-NLP/opus-mt-tr-en` | `19c6542` | Apache-2.0 | Varsayılan çeviri (ALT-04). |
| `Helsinki-NLP/opus-mt-tc-big-tr-en` | `2261c8f` | CC-BY-4.0 | Aday çeviri modeli (SRS §8.3), varsayılan değil. Kullanılırsa atıf zorunlu: Tiedemann & Thottingal (2020), "OPUS-MT — Building open translation services for the World"; kart "Please, cite if you use this model" der. |
| `intfloat/multilingual-e5-small` | `614241f` | MIT | Aday (SRS §8.3), varsayılan değil. |
| `intfloat/multilingual-e5-base` | `d128750` | MIT | Varsayılan anlamsal benzerlik (ALT-04, ana sinyal; 2026-12-10'dan itibaren). |
| `openai/clip-vit-base-patch32` | `3d74acf` | MIT (openai/CLIP deposu, "Copyright (c) 2021 OpenAI") | Görsel–metin benzerliği (ALT-04, ek sinyal). HF kartında lisans alanı yok. Model kartı: "Any deployed use case of the model - whether commercial or not - is currently out of scope." ve yalnızca İngilizce. Danışmanla değerlendirilmeli (açık soru). |
| `sentence-transformers/clip-ViT-B-32-multilingual-v1` | `58edf8c` | Apache-2.0 | Doğrudan çok dilli yol (ALT-04, `approach = "multilingual"`). Görsel kodlayıcısı OpenAI CLIP'tir; yukarıdaki kart notları geçerli. sentence-transformers kütüphanesi olmadan, düz transformers ile yüklenir. |

## Fixture görselleri

`fixtures/images/` altındaki fotoğraflar Wikimedia Commons'tan alınan CC0 ya da kamu malı dosyalardır. Kaynak, yazar ve lisansları [fixtures/images/SOURCES.md](../fixtures/images/SOURCES.md) dosyasında listelenir. SVG'ler proje katkısıdır (CC0).

## Araçlar (dağıtılmaz)

| Araç | Sürüm | Lisans | Kullanım |
| --- | --- | --- | --- |
| uv | 0.13.8 | MIT OR Apache-2.0 | Kilit dosyasını üretir (`scripts/lock.sh`) |
| hatchling | 1.33.0 | MIT | Derleme arka ucu (`pyproject.toml` `[build-system]`) |
