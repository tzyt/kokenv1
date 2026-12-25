# Köken — Türkçe Kelime Kökeni Bilgi Yarışması (PWA + FastAPI + PostgreSQL)

Android, iOS (iPhone/iPad) ve masaüstü tarayıcılarda kurularak oynanabilen **Progressive Web App (PWA)** bilgi yarışması ve arkasındaki **10.000 kelimelik** Türkçe etimoloji REST API'si (**FastAPI + PostgreSQL 16 + SQLAlchemy 2.0**).

> **Veri Modeli:** 1.000 özenli temel kelime kesin ilk belgelenme yılıyla tüm 5 modda yer alır; açık kaynak Wiktionary (CC-BY-SA 4.0 / Kaikki.org) verisinden eklenen 9.000 kelime ise uydurma tarih olmadan **Köken Dili** ve **Farklı Olan** modlarında (ve Karışık/Günlük modların ilgili sorularında) oynanır.

## Özellikler

- **Mobil Uyumlu PWA (`/`)**:
  - Eskimiş beyaz (`#f6f1e7`) kâğıt tasarım + Google Fonts (`Lora`, `Source Sans 3`, `IBM Plex Mono`)
  - **4 Sekmeli Mobil Arayüz**: **Oyna** (Günlük Yarışma + 5 serbest mod + 50:50 ipucu + Wordle tarzı emoji paylaşımı), **Sözlük** (1.000 kelimelik arama & filtre), **Sıralama** (Günlük / Haftalık / Tüm Zamanlar) ve **Profil** (Seri / Streak istatistikleri, çevrimdışı paket yönetimi, ses/titreşim tercihleri)
  - **Çevrimdışı Çalışma**: Service Worker (`/sw.js`) + IndexedDB önbelleği sayesinde 1.000 kelimenin tamamı internetsiz oynanabilir; çevrimdışı skorlar internet gelince otomatik senkronize olur.
  - **Günlük Bildirim (Günde 1 — Web Push / VAPID)**: Profil sekmesinden saat seçilerek açılabilir; VAPID anahtarları ortam değişkeniyle verilmezse otomatik üretilip PostgreSQL'de saklanır. Her kullanıcıya yerel saatine göre günde en fazla 1 kez gönderilir ve bugünkü yarışmayı zaten çözenlere gönderilmez.
- **5 Oyun Modu**:
  - `origin`: *"Hangi dilden geçmiştir?"*
  - `year`: *"İlk kez hangi dönemde görülmüştür?"*
  - `odd_one_out`: *"4 kelimeden kökeni farklı olanı bul"*
  - `older`: *"4 kelimeden en eski olanı bul"*
  - `mixed`: 4 mod karışık
- **Geliştirici Arayüzleri**:
  - API Playground: `/playground`
  - Swagger UI: `/docs`
  - ReDoc: `/redoc`

## Docker Compose / Portainer ile Çalıştırma

```bash
docker compose up -d
```

`app/`, `static/` ve `data/words.json` dizinleri konteynere salt-okunur (`:ro`) olarak bağlanır ve `uvicorn --reload` çalışır. Bu sayede kod veya arayüz değişikliklerinde imajı yeniden derlemeye gerek kalmaz (`docker build` yalnızca `requirements.txt` değiştiğinde gerekir).

Adresler:
- **PWA Oyunu:** `http://localhost:8000/`
- **API Playground:** `http://localhost:8000/playground`
- **Swagger UI:** `http://localhost:8000/docs`
- **ReDoc:** `http://localhost:8000/redoc`

## Telefona Kurulum (Android & iOS)

> **Not:** Tarayıcılar güvenlik gereği PWA kurulumunu (ve Service Worker'ı) `http://localhost` veya **HTTPS** üzerinden açılan alan adlarında etkinleştirir. Telefondan yerel ağ IP'si yerine HTTPS (ör. Cloudflare Tunnel, Caddy veya Nginx Proxy Manager) üzerinden açtığınızda kurulum butonu aktif olur.

- **Android (Chrome):** Oyunu açtıktan sonra üstte çıkan **"Kur"** butonuna veya tarayıcı menüsünden **"Ana ekrana ekle / Uygulamayı yükle"** seçeneğine dokunun.
- **iPhone / iPad (Safari):** Sayfayı Safari'de açın, alt ortadaki **Paylaş** simgesine dokunun ve **"Ana Ekrana Ekle"** deyin.

## Testler

```bash
python3 scripts/generate_icons.py
python3 scripts/build_dataset.py
python3 -m unittest discover -s tests -v
```
