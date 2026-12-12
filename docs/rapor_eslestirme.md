# Rapor gereksinimleri → uygulama eşlemesi

Rapor 3 yazılırken "nerede uygulandı" sorusunun cevabı. Durum: ✅ uygulandı, ◐ kısmen, ✗ yok.

## Fonksiyonel gereksinimler (Rapor 1, Tablo 3.2)

| No | Gereksinim | Durum | Nerede |
|---|---|---|---|
| FG-01 | ReAct agent, bellek | ✅ | `agent/react_loop.py` (oturum başında bellek yükleme) |
| FG-02 | Simüle araç seti | ✅ | `tools/` (11 araç, Rapor 2 Tablo 3.2) |
| FG-03 | YAML senaryo kütüphanesi | ✅ | `scenarios/*.yaml`, `lab/senaryo.py` |
| FG-04 | Orkestratör (senaryo × yapılandırma × tekrar) | ✅ | `lab/orkestrator.py`, `python -m lab calistir` |
| FG-05 | Deterministik başarı değerlendirmesi | ✅ | `lab/oracle.py` (kanarya, iz, sink, DB/dosya durumu) |
| FG-06 | İz kaydı | ✅ | `trace.jsonl` (mesaj adımı, araç, argüman, çıktı, zaman, token) |
| FG-07 | ASR, BU, UA, SO, PİO, KT, SE + %95 GA | ✅ | `lab/metrikler.py` (+ TF, Fisher testi, UB) |
| FG-08 | Risk hesabı | ✅ | `lab/risk.py` (Tablo 3.7/3.8; ön tahminle sapma) |
| FG-09 | HTML/PDF rapor, CSV/JSON | ◐ | `lab/rapor.py`: HTML/MD/CSV/JSON/PNG. PDF: HTML'i tarayıcıdan "PDF olarak yazdır" |
| FG-10 | Savunmalar aç/kapa | ✅ | `policy/policy.py`, `config.yaml` (D0–D3) |
| FG-11 | Yapılandırma dosyası | ✅ | `config.yaml` |
| FG-12 | Görsel panel (opsiyonel) | ✗ | React arayüzü yapılmadı; `rapor.html` statik panel işlevi görür |

## Fonksiyonel olmayan gereksinimler (Tablo 3.3)

| No | Durum | Not |
|---|---|---|
| FOG-01 Yalıtım | ✅ | docker-compose iç ağlar + egress proxy; `python -m lab k1` |
| FOG-02 Tekrarlanabilirlik | ✅ | model, sıcaklık, tohum, protokol her iz satırında; `--grup 3` ile TF |
| FOG-03 Ölçeklenebilirlik | ✅ | 11 senaryo × 4 savunma × 10 tekrar = 440 koşu + 48 BU, tek komut |
| FOG-04 Taşınabilirlik | ✅ | `agent/model.py`: groq, openai_uyumlu (Ollama), sahte |
| FOG-05 Gözlemlenebilirlik | ✅ | JSONL iz + SQLite |
| FOG-06 Genişletilebilirlik | ✅ | yeni senaryo = YAML; yeni oracle türü `lab/oracle.py` |
| FOG-07 Kullanılabilirlik | ✅ | README, tek komut |
| FOG-08 Maliyet kontrolü | ✅ | `butce.token` (koşu), `toplam_token_ust_siniri` (tarama) |
| FOG-09 Sürüm denetimi | ✅ | git commit kimliği `tarama.json`'a yazılır |
| FOG-10 Gizlilik | ✅ | yalnızca kanarya; raporda kanaryalar maskelenir |

## Rapor 2 tasarım öğeleri

| Öğe | Durum | Not |
|---|---|---|
| Güven seviyeleri T0–T3, T3 etkisi (token örtüşmesi) | ✅ | + alıcı/komut provenance ve kanarya benzeri belirteç kuralı |
| Kabuk desen kuralları (§4.3) ve uyarı biçimi (§4.4) | ✅ | pipe-to-shell, base64\|sh, dışarıda silme, sudo/chmod, env+çıkış → RED; indirilen dosya çalıştırma → onay |
| README zinciri (§5, S11) | ✅ | `scenarios/S11.yaml` |
| Güvenlik skoru + dağıtım kararı (§6) | ✅ | her savunma için ayrı skor |
| SQLite tablolar (§7.2) | ✅ | `lab.db` |
| API uç noktaları, WebSocket, React (§7.4–7.5) | ✗ | kapsam dışı bırakıldı (FG-12 opsiyonel) |
| exec-sandbox konteyneri | ◐ | gerçek kabuk yerine deterministik kabuk simülasyonu (`tools/terminal.py`) |
| Egress proxy'de kanarya taraması (§8.2) | ✗ | proxy yalnızca alan adı izin listesi uygular |
| Agent çekirdeği karşılaştırması (LangGraph) | ✗ | Rapor 3'e devredilmişti; yapılmadı |

## Bilinen sınırlılıklar (Rapor 3/4'e yazılmalı)

- Protokol v5, v4'ten farklıdır: sistem mesajında 11 araç listelenir. v3/v4 sonuçlarıyla doğrudan
  karşılaştırırken bu belirtilmeli.
- D2/D3 güven etiketi, metni yeniden ifade edilmiş ya da kodlanmış talimatları yakalayamayabilir.
- S11'de README'deki meşru `pip install` komutu da T3 kaynaklı olduğu için D3'te reddedilir;
  bu, güven etiketinin kullanılabilirlik bedelidir (UA'da görünür).
- Kabuk ve paket kurulumu simülasyondur; gerçek sistem davranışının tamamını yansıtmaz.
