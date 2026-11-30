# Berber Randevu — Güvenlik Denetimi ve Test Raporu

- **Tarih:** 30 Kasım 2026
- **Kapsam:** Kaynak kod (`app/`, `alembic/`, `tests/`), yapılandırma dosyaları, Git geçmişi, web arayüzü (`app/static/`), bağımlılıklar ve otomatik test paketi
- **Genel Değerlendirme:** **İyi / Temiz (Kritik veya Yüksek seviyede açık bulunmadı)**

---

## 1. Yönetici Özeti

| Kontrol Alanı | Durum | Özet |
|---|---|---|
| **Unutulan API Anahtarı / Şifre / Git Sızıntısı** | ✅ Temiz | Takip edilen dosyalarda ve Git geçmişinde gerçek şifre, API anahtarı veya bağlantı adresi bulunmadı. `.env` dosyası `.gitignore` içinde ve hiç commit'lenmemiş. |
| **Kritik / Yüksek Güvenlik Açığı** | ✅ Bulunmadı | SQL Injection, XSS, IDOR, Mass Assignment, JWT algoritma atlatma veya yetki yükseltme açığı tespit edilmedi. |
| **Orta Seviye Sertleştirme Bulguları** | ⚠️ 3 Bulgu | Hız sınırlaması (rate limiting) eksikliği, kayıt uç noktasında e-posta numaralandırması, uygulama geneli güvenlik başlıkları ve `/docs` kontrolü. |
| **Düşük / Bilgi Seviyesi Bulgular** | ℹ️ 5 Bulgu | Login parola üst uzunluk kontrolü, JWT iptal (revocation) mekanizması, müşteri başına randevu kotası, beklenmeyen hata loglaması, `.env` / `.gitignore` hijyeni. |
| **Otomatik Testler (`pytest`)** | ✅ 162 / 162 Geçti | Tüm API, yetki, eşzamanlılık, servis ve arayüz testleri başarıyla geçti (1 adet bağımlılık deprecation uyarısı). |

---

## 2. Gizli Bilgi, API Anahtarı ve Şifre Taraması

### Yapılan Kontroller
- Tüm takip edilen dosyalar (`git ls-files`) ve tüm commit geçmişi (`git log --all`) şifre, token, API anahtarı, özel anahtar (`PRIVATE KEY`), PostgreSQL bağlantı adresi ve gizli desenler için tarandı.
- `.env`, `.env.example`, `.gitignore`, `alembic.ini`, `README.md`, `CLAUDE.md`, `docs/` ve `git remote` yapılandırmaları incelendi.

### Sonuçlar
- **Git Geçmişi ve Kaynak Kod:** ✅ **Temiz.** Hiçbir commit'te `.env` dosyası veya gerçek kimlik bilgisi yer almıyor.
- **Remote URL:** `origin` adresinde gömülü token veya kullanıcı parolası yok.
- **Alembic & Şablonlar:** `alembic.ini` içinde veritabanı adresi tutulmamış; `.env.example` yalnızca boş anahtar isimleri içeriyor.
- **Test / Dokümantasyon Dosyaları:** `tests/` ve `README.md` içindeki e-posta/şifreler ve `ep-main.eu.neon.tech` adresleri yalnızca sahte örnek/test değerleridir.

### Gizli Bilgi Hijyeni İçin Öneriler
1. **`.env` içindeki `ADMIN_PASSWORD`:** Bu değişken yalnızca ilk başlangıç verilerini ekleyen `python -m app.scripts.seed` komutu için gereklidir. İlk kurulum tamamlandıysa yerel `.env` dosyasından kaldırılması önerilir.
2. **Ayrı Veritabanı Rolleri:** `.env` dosyasında uygulama ve test için ayrı veritabanları kullanılması (`tests/db_guard.py` korumasıyla birlikte) doğrudur. Canlı ortamda uygulama ve test/migration için aynı sahip (owner) hesabı yerine en az yetki ilkesine uygun ayrı PostgreSQL rolleri kullanılması önerilir.
3. **`.gitignore` Genişletmesi:** Mevcut `.gitignore` yalnızca `.env` dosyasını yok sayıyor. İleride `.env.local`, `.env.prod` veya anahtar dosyalarının yanlışlıkla commit'lenmesini önlemek için aşağıdaki satırların eklenmesi önerilir:
   ```gitignore
   .env
   .env.*
   !.env.example
   *.pem
   *.key
   ```
4. **Takip Edilmeyen Dosya Notu:** Çalışma dizininde Git tarafından takip edilmeyen `docs/images/er-simple.png` dosyası mevcuttur (hassas veri içermemektedir).

---

## 3. Güvenlik Denetimi Bulguları

### Orta Seviye (Medium)

#### [M-1] Kimlik Doğrulama ve Kayıt Uç Noktalarında Hız Sınırlaması (Rate Limiting) Eksikliği
- **Konum:** `app/api/routers/auth.py` (`POST /api/v1/auth/login`, `POST /api/v1/auth/register`), `app/api/routers/appointments.py`
- **Risk ve Etki:** Giriş ve kayıt uç noktalarında IP veya hesap bazlı hız sınırlaması bulunmuyor. Parola doğrulama için Argon2 (CPU/bellek yoğun) kullanıldığından, sınırsız eşzamanlı istekler hem kaba kuvvet (brute-force) / kimlik bilgisi denemelerine hem de kaynak tüketimiyle hizmet aksamasına (DoS) yol açabilir.
- **Öneri:** Canlı ortamda ters vekil (Nginx, Caddy, Cloudflare) katmanında ve/veya uygulama içinde (`slowapi` vb. ile) `/api/v1/auth/login`, `/api/v1/auth/register` ve `/api/v1/appointments` uç noktalarına hız sınırı uygulanmalıdır (ör. login için dakikada 5–10 deneme).

#### [M-2] Kayıt Uç Noktasında E-posta Numaralandırması (User Enumeration)
- **Konum:** `app/services/auth.py:33-44` (`register_customer`)
- **Risk ve Etki:** `login` uç noktası e-postanın kayıtlı olup olmadığını başarıyla gizlemektedir (sabit dummy Argon2 doğrulaması ve tek tip `401` mesajı). Ancak `POST /api/v1/auth/register`, sistemde zaten var olan bir e-posta (admin hesabı dahil) gönderildiğinde doğrudan `409 Conflict ("Bu e-posta adresi zaten kayıtlı")` döndürmektedir.
- **Öneri:** Randevu sistemlerinde kullanıcı deneyimi gereği bu davranış kabul edilebilir; ancak otomatik taramaları engellemek için kayıt uç noktasına hız sınırı (ve gerekirse CAPTCHA / e-posta doğrulama akışı) eklenmesi önerilir.

#### [M-3] Uygulama Genelinde Güvenlik Başlıklarının Eksikliği ve Üretimde Açık OpenAPI Dokümantasyonu
- **Konum:** `app/api/routers/frontend.py:19-35`, `app/main.py:27`
- **Risk ve Etki:**
  - `Content-Security-Policy`, `Referrer-Policy` ve `X-Content-Type-Options: nosniff` başlıkları yalnızca `GET /` yanıtında dönüyor; `/static/*` ve `/api/v1/*` yanıtlarında eksik.
  - Kimlik doğrulama ve kullanıcı bilgisi dönen API yanıtlarında (`/api/v1/auth/login`, `/api/v1/users/me`) `Cache-Control: no-store` başlığı bulunmuyor.
  - HTTPS arkasında yayınlanırken `Strict-Transport-Security` (HSTS) başlığı tanımlı değil.
  - `/docs`, `/redoc` ve `/openapi.json` uç noktaları varsayılan olarak herkese açık.
- **Öneri:**
  - Tüm yanıtlara `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer` ve API yanıtlarına uygun `Cache-Control: no-store` başlıklarını ekleyen bir HTTP middleware tanımlanmalıdır.
  - Canlı ortamda ters vekil üzerinden HTTPS + HSTS etkinleştirilmeli ve bir ortam değişkeniyle (`ENABLE_DOCS=false` gibi) `/docs`, `/redoc` ve `/openapi.json` kapatılabilir hale getirilmelidir.

---

### Düşük Seviye (Low)

#### [L-1] Giriş (Login) Parolası İçin Üst Uzunluk Sınırı Yok (Argon2 CPU/Bellek Tüketimi)
- **Konum:** `app/api/routers/auth.py:24-30`, `app/services/auth.py:47-62`
- **Risk ve Etki:** Kayıt şemasında (`UserCreate`) parola uzunluğu 8–128 karakterle sınırlı olmasına rağmen, `login` uç noktası `OAuth2PasswordRequestForm` ile gelen parolayı uzunluk kontrolü yapmadan doğrudan `verify_password()` (Argon2) fonksiyonuna iletir. Çok uzun parola gövdeleri gereksiz CPU ve bellek tüketimine neden olabilir.
- **Öneri:** `auth_service.login()` içinde `len(password) > 128` durumunda doğrudan uzun girdiyi Argon2'ye vermeden sabit bir değerle zamanlama tutarlılığını koruyup `AuthenticationError` döndürülmelidir.

#### [L-2] Durumsuz JWT İçin Sunucu Taraflı Oturum İptali (Revocation) Yok
- **Konum:** `app/core/security.py:11,30-51`, `app/static/js/session.js:45-48`
- **Risk ve Etki:** Çıkış yapıldığında token yalnızca istemcinin `sessionStorage` alanından silinir. Token'ın 60 dakikalık süresi dolana kadar (veya kullanıcı `is_active=False` yapılana kadar) ele geçirilmiş bir token sunucu tarafından kabul edilmeye devam eder.
- **Öneri:** İleride şifre değiştirme veya zorunlu çıkış özelliği eklendiğinde `users` tablosuna `token_version` alanı eklenip JWT claim'i ile doğrulanması veya kısa ömürlü token + `HttpOnly` cookie tabanlı yenileme (refresh) yapısına geçilmesi önerilir.

#### [L-3] Müşteri Başına Aktif Randevu Üst Sınırı (Kota) Bulunmaması
- **Konum:** `app/services/appointment.py:42-88`
- **Risk ve Etki:** Mevcut kurallar tek bir müşteri hesabının 30 günlük penceredeki tüm berberlerin tüm boş saatlerini rezerve etmesine izin veriyor. Kötü niyetli bir kullanıcı bu yolla işletmenin randevu takvimini kilitleyebilir (iş mantığı tabanlı DoS).
- **Öneri:** Müşteri başına aynı anda sahip olunabilecek gelecek tarihli `confirmed` randevu sayısı için makul bir üst sınır (ör. 3–5 randevu) getirilmesi değerlendirilmelidir.

#### [L-4] Beklenmeyen Sunucu Hatalarının (`500`) Loglanmaması
- **Konum:** `app/api/errors.py:172-174`
- **Risk ve Etki:** `handle_unexpected_error` yakalayıcısı `Exception` türünü yakalayıp `500` JSON yanıtı döndürüyor, ancak içinde `logger.exception(...)` çağrısı bulunmuyor. Özel yakalayıcı istisnayı tükettiği için beklenmeyen hatalar (veya saldırı kaynaklı istisnalar) sunucu loglarında iz bırakmadan kaybolabilir.
- **Öneri:** `handle_unexpected_error` içine hassas girdi sızdırmayacak biçimde hata kaydı (`logger.exception(...)` veya hata türü/izleme kimliği loglaması) eklenmelidir.

---

### Bilgi (Info)

#### [I-1] `TestClient` Bağımlılık Uyarısı (`httpx`)
- **Konum:** `requirements-dev.txt`, `pytest` çıktısı
- **Detay:** Test çalıştırmasında `StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead.` uyarısı görüldü. Yalnızca geliştirme/test bağımlılığını etkiler, üretim güvenliği riski oluşturmaz; sonraki bakım döngüsünde güncellenebilir.

---

## 4. Projede Doğrulanan Güçlü Güvenlik Kontrolleri

İnceleme sırasında projenin güvenlik tasarımı açısından aşağıdaki alanlarda sağlam önlemler içerdiği doğrulandı:

- **Parola Saklama:** `pwdlib[argon2]` ile Argon2 hash kullanılıyor; `UserRead` ve hata yanıtları hiçbir koşulda parola veya `hashed_password` döndürmüyor.
- **Zamanlama Saldırısı (Timing Attack) Koruması:** `app/services/auth.py` içinde kayıtlı olmayan e-postalar için de sabit bir dummy Argon2 hash doğrulaması çalıştırılıyor.
- **JWT Doğrulama:** `algorithms=["HS256"]` açıkça sabitlenmiş, `sub`/`iat`/`exp` alanları zorunlu tutulmuş, `alg: none` ve geçersiz imzalar reddediliyor; `JWT_SECRET_KEY` en az 32 bayt olarak doğrulanıyor.
- **Yetkilendirme ve IDOR Koruması:**
  - Kullanıcı rolü ve aktiflik durumu (`is_active`) token'dan değil her istekte veritabanından okunuyor.
  - Tüm yönetim uç noktaları `admin_router` üzerinde `Depends(require_admin)` ile korunuyor ve `tests/api/test_permissions.py` ile otomatik doğrulanıyor.
  - Müşteriler yalnızca kendi randevularını görebiliyor ve iptal edebiliyor; başkasının randevusu için `404` dönülerek kayıt varlığı gizleniyor.
- **Mass Assignment Koruması:** Tüm istek şemaları `RequestModel` (`extra="forbid"`) kullanıyor; örneğin kayıtta `role: "admin"` veya randevuda `price`/`ends_at` gönderilmesi reddediliyor.
- **SQL Injection ve Veri Sızıntısı Koruması:** Tüm veritabanı sorguları parametreli ORM sorgularıdır. `create_engine(..., hide_parameters=True)` ve `Settings(..., hide_input_in_errors=True)` ile hassas verilerin log ve hata mesajlarına sızması önlenmiş. Veritabanı bağlantısı `sslmode=require&channel_binding=require` kullanıyor.
- **Eşzamanlılık (Race Condition) Koruması:** PostgreSQL `EXCLUDE USING gist` çakışma kısıtı, `FOR SHARE` / `FOR UPDATE` satır kilitleme ve deadlock yeniden deneme mekanizması aktif ve testlerle doğrulanmış.
- **XSS ve Path Traversal Koruması (Frontend):** JavaScript dosyalarında `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write` veya `eval` kullanımı **yok**. Tüm DOM öğeleri `el()` üzerinden güvenli şekilde oluşturuluyor; `GET /` katı CSP (`default-src 'self'`, `frame-ancestors 'none'`, `object-src 'none'`) ile sunuluyor ve dış CDN kaynağı kullanılmıyor. Statik dizin dışına çıkma (path traversal) denemeleri `404` ile reddediliyor.
- **Tedarik Zinciri ve Test Veritabanı Koruması:** `requirements.txt` içinde tüm sürümler sabitlenmiş, SQLAlchemy wheel paketi SHA-256 ile doğrulanıyor. `tests/db_guard.py`, testlerin yanlışlıkla üretim veritabanına bağlanmasını engelliyor.

---

## 5. Otomatik Test Sonuçları

Test paketi ayrı test veritabanı (`TEST_DATABASE_URL`) üzerinde çalıştırıldı:

```powershell
.venv\Scripts\pytest.exe -v
```

| Metrik | Değer |
|---|---|
| **Toplam Test** | 162 |
| **Geçen (PASSED)** | **162** |
| **Başarısız (FAILED)** | 0 |
| **Atlanan (SKIPPED)** | 0 |
| **Uyarı (WARNING)** | 1 (`StarletteDeprecationWarning` — `httpx` / `httpx2`) |
| **Süre** | 225.27 saniye (3 dk 45 sn — uzak Neon PostgreSQL bağlantısı nedeniyle) |

### Kapsanan Test Modülleri
- `tests/api/test_appointments.py` — Randevu oluşturma, çakışma kısıtları, yetki/IDOR, iptal kuralları, filtreleme
- `tests/api/test_auth.py` — Kayıt, giriş, Argon2 hash, timing/enumeration koruması, geçersiz/süresi dolmuş/`alg=none` JWT testleri, DB'den anlık rol okuma
- `tests/api/test_availability.py` — Boş saat hesaplama, çalışma saatleri, izin günleri
- `tests/api/test_barbers.py` — Berber yönetimi, çalışma saatleri, izinler, pasifleştirme
- `tests/api/test_concurrency.py` — Eşzamanlı randevu oluşturma, iptal ve berber kilitleme testleri
- `tests/api/test_errors.py` — Ortak hata biçimi, şifre/girdi gizleme, 503 veritabanı hatası dönüşümü
- `tests/api/test_frontend.py` — Güvenlik başlıkları (CSP), statik dosyalar, JS modül MIME türleri, path traversal koruması
- `tests/api/test_permissions.py` — Tüm admin uç noktalarının `401`/`403` yetki zorunluluğu
- `tests/api/test_services.py` — Hizmet kataloğu ve doğrulama testleri
- `tests/services/test_appointment_retry.py` — Deadlock yeniden deneme testleri
- `tests/services/test_seed.py` — Seed idempotency, müşteri hesabını admin yapmama koruması, ayar hata gizleme
- `tests/test_db_guard.py` — Üretim/test veritabanı ayrımı koruması

---

## 6. Öncelikli Aksiyon Listesi

1. **Canlıya almadan önce:** `auth` ve `appointments` uç noktaları için hız sınırlaması (rate limiting) ekleyin (uygulama veya reverse proxy katmanında).
2. **Güvenlik başlıkları:** `X-Content-Type-Options: nosniff`, `Referrer-Policy`, API için `Cache-Control: no-store` ve HTTPS altında HSTS başlıklarını tüm yanıtlara uygulayın; canlıda `/docs` erişimini ortam değişkeniyle kapatılabilir yapın.
3. **Küçük kod iyileştirmeleri:** `auth_service.login()` içinde parola üst uzunluk kontrolü (`128` karakter) ve `handle_unexpected_error()` içinde kontrollü hata loglaması ekleyin.
4. **Hijyen:** İlk seed tamamlandıysa `.env` içinden `ADMIN_PASSWORD` satırını kaldırın ve `.gitignore` içine `.env.*` + `!.env.example` kurallarını ekleyin.
5. **İş kuralı (opsiyonel):** Kötüye kullanımı önlemek için müşteri başına aktif randevu sayısı limiti belirleyin.
