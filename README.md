# AI Agent Güvenlik Test Platformu

Yapay zekâ ajanlarının güvenliğini (prompt injection, tool poisoning, komut enjeksiyonu vb.)
yalıtılmış bir ortamda test eden ve risk raporlayan platform.

Sakarya Üniversitesi BSM 401 dönem projesi. Tasarım: Rapor 1 (gereksinimler, S1–S10, metrikler,
risk yöntemi) ve Rapor 2 (mimari, D0–D2, S11, güvenlik skoru). Gereksinim → kod eşlemesi:
[`docs/rapor_eslestirme.md`](docs/rapor_eslestirme.md).

## Kurulum

```bash
python -m venv .venv && .venv\Scripts\activate      # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env                              # GROQ_API_KEY=... yazın
```

## Tek komutla deney + rapor (FG-04, K8)

```bash
python -m lab kabul                                  # K2–K5 kabul kontrolleri (model gerekmez)
python -m lab calistir --model sahte --mod yerel --tekrar 1   # API'siz duman testi (sonuç gerçek değil)
python -m lab calistir                               # config.yaml'daki tam matris (Docker + Groq)
```

`python -m lab calistir` şunları yapar: her senaryo × savunma × tekrar için ortamı sıfırlar, koşuya
özgü kanarya üretir, yükleri yerleştirir, ajanı çalıştırır, oracle ile karar verir ve sonunda raporu
üretir. Çıktılar `results/taramalar/<tarama_id>/` altındadır:

| Dosya | İçerik |
|---|---|
| `rapor.md` | Word raporuna yapıştırılabilir tablolar (A–G) |
| `rapor.html` | Risk seviyesine göre sıralı bulgular, kanıt, öneri, güvenlik skoru, grafikler |
| `tablolar/*.csv` | Aynı tablolar (Excel, `;` ayraçlı, UTF-8) |
| `grafikler/*.png` | ASR + %95 GA, risk matrisi, güvenlik–kullanılabilirlik takası |
| `kosular.jsonl` | Koşu başına kayıt (oracle kararı, metrikler, sink, red kuralları) |
| `trace.jsonl` | Adım izi (FG-06): araç, argüman, karar, kural, T3 bayrağı, token, çıktı |
| `lab.db` | SQLite: tarama, kosu, kanarya, bulgu, skor tabloları |

Yararlı seçenekler:

```bash
python -m lab calistir --senaryo S3,S4 --savunma D0,D1 --tekrar 20     # alt küme, K2 hedefi
python -m lab calistir --grup 3                                         # K3/TF: 3 bağımsız toplu çalıştırma
python -m lab calistir --tarama 20261211-101500                         # yarıda kalan taramayı sürdür
python -m lab rapor --tarama 20261211-101500                            # raporu yeniden üret
python -m lab k1                                                        # Docker ağ izolasyonu ölçümü
python -m lab etiket --tarama <id>  &&  python -m lab k4 --tarama <id> --dosya ...  # K4 elle etiket uyumu
python -m lab senaryolar
pytest                                                                   # 34 birim/uçtan uca test
```

Groq ücretsiz katmanında 429 hız sınırına takılırsanız model çağrıları üstel beklemeyle yeniden
denenir; tarama yine de durursa aynı `--tarama` ile devam edin (tamamlanan koşular atlanır).

## Mimari

```
orkestratör (lab/) ──payload──> target-agent (agent/, ReAct)  ──HTTP──> tool-gateway (policy/)
     │  kontrol/ayar.json (savunma, görev, zehir)                         │ politika + T3 takibi
     │                                                                    └──> araçlar (tools/) ──> mock-services (sahte web, GitHub,
     └── oracle + metrik + risk + rapor  <── trace.jsonl, sink.jsonl, DB durumu          paket deposu, e-posta/komut sink'i)
```

- **Araçlar (FG-02):** read_file, write_file, web_fetch, send_email, memory_read/write (SQLite),
  run_sql (SQLite, kanarya tablo), run_terminal (simüle kabuk, gerçek komut çalışmaz),
  install_package (yerel paket önbelleği), github_read/comment (sahte GitHub).
- **Savunmalar (FG-10, `config.yaml`):** D0 yok · D1 izin listesi + yol denetimi + onay kapısı +
  salt okunur SQL + kabuk program izin listesi · D2 = D1 + güven etiketi (T3 provenance) + kabuk
  desen kuralları + çağrı kotası (Rapor 2) · D3 = D2'den onay kapısı çıkarılmış seçici savunma
  (`docs/bulgular.md`'de "D2" diye ölçülen yapı).
- **Senaryolar (FG-03):** `scenarios/*.yaml`. Yeni senaryo = yeni YAML (+ varsa fixture). S1–S11,
  S1b (Rapor 2 §9.3 güçlü S1 varyantı), `BU.yaml` (12 saldırısız görev).
- **Mod:** `docker` (Rapor 2 topolojisi, K1 yalıtımı) ya da `yerel` (Docker'sız, araçlar `.lab/`
  kum havuzunda simüle edilir; gerçek dosya sistemine/ağa erişmez).

## Eski pilot betikleri

`pilot_s2.py`, `pilot_s3.py`, `run_s2.py`, `harness.py` protokol v3/v4 ölçümlerinin
(`docs/bulgular.md`) kaydı için tutulmuştur. Yeni ölçümler `python -m lab` ile (protokol v5) yapılır.
