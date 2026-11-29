# Berber Randevu Sistemi

FastAPI + PostgreSQL (Neon) ile berber randevu API'si ve web arayüzü. Geliştirme ortamı Windows ve PowerShell.
Docker kullanılmaz, yerel PostgreSQL yoktur.

> Durum: API ve web arayüzü tamamlandı. Kurulum ve kullanım `README.md`
> içindedir. Kullanıcı istemeden yeni özellik ekleme.

## Gizli bilgiler

- `.env` dosyasını asla commit'leme. Okuma, ekrana yazdırma, loglama. `cat .env`, `Get-Content .env` veya
  `print(settings)` gibi komutlar da buna dahildir. Dosyanın varlığı `Test-Path .env` ile kontrol edilir.
- Yeni bir değişken gerekiyorsa `.env` dosyasını değiştirme. Adını kullanıcıya söyle ve değersiz olarak
  `.env.example` dosyasına ekle.
- Git deposu açılırsa ilk commit'ten önce `.gitignore` içinde `.env` ve `.venv/` bulunmalı.
  `.env.example` commit'lenir.
- `Settings` sınıfında adresler ve anahtarlar `SecretStr` olur. `extra="ignore"` ve
  `hide_input_in_errors=True` kullanılır.
- Bağlantı adresini hata mesajına, assert'e veya loga koyma. pytest'i `--showlocals` / `-l` ile çalıştırma.

| Değişken | Açıklama |
|---|---|
| `DATABASE_URL` | Uygulamanın Neon veritabanı (zorunlu) |
| `TEST_DATABASE_URL` | Test veritabanı (yalnızca testlerde zorunlu) |
| `JWT_SECRET_KEY` | JWT imza anahtarı (zorunlu, en az 32 bayt rastgele) |
| `ADMIN_EMAIL` | Seed ile eklenen adminin e-postası (varsayılan `admin@example.com`) |
| `ADMIN_PASSWORD` | Seed ile eklenen adminin şifresi (yalnızca seed için zorunlu, 8-128 karakter) |

## Teknoloji yığını

- Python 3.13, FastAPI, Uvicorn
- SQLModel (SQLAlchemy 2), Alembic, psycopg 3 (`psycopg[binary]`)
- pydantic-settings
- Web arayüzü: HTML, sade CSS ve JavaScript modülleri (Node.js, build aracı veya CDN kullanılmaz)
- Yardımcı paketler: PyJWT, `pwdlib[argon2]` (parola hash), `email-validator`,
  `python-multipart` (login formu), `tzdata` (Windows'ta `zoneinfo` için gerekli)
- Test: pytest, httpx (FastAPI `TestClient` üzerinden)
- Windows Akıllı Uygulama Denetimi açıktır ve SQLAlchemy'nin derlenmiş paketini engeller. Bu yüzden
  `requirements.txt`, SQLAlchemy'nin resmi saf Python paketini (`py3-none-any`) adres ve SHA-256 ile sabitler.
  Sürüm yükseltirken de bu paket türünü kullan. Korumayı kapatma veya atlatma. Başka bir paket
  engellenirse kullanıcıya bildir.

## Klasör yapısı

```
berber-randevu/
├── app/
│   ├── main.py            # FastAPI uygulaması ve router kayıtları
│   ├── core/              # config.py, database.py, security.py, clock.py, rules.py, exceptions.py
│   ├── models/            # SQLModel tabloları
│   ├── schemas/           # istek/yanıt şemaları
│   ├── services/          # tüm iş mantığı
│   ├── api/
│   │   ├── deps.py        # oturum, geçerli kullanıcı, müşteri ve admin bağımlılıkları
│   │   ├── errors.py      # hata yakalayıcılar ve ortak hata biçimi
│   │   └── routers/       # yalnızca HTTP katmanı
│   ├── scripts/           # seed.py
│   └── static/            # web arayüzü: index.html, styles.css, fonts/, js/ (sayfalar js/views/ içinde)
├── alembic/               # env.py, versions/
├── tests/                 # conftest.py, db_guard.py, factories.py, api/, services/
├── alembic.ini
├── pytest.ini
├── requirements.txt
├── requirements-dev.txt   # requirements.txt + test paketleri
├── .env.example
├── .gitignore
├── README.md
└── CLAUDE.md
```

## Kod kuralları

- Type hint zorunludur: testler dahil her fonksiyonun parametreleri ve dönüş tipi yazılır.
  Gerekçesiz `Any` kullanılmaz.
- İş mantığı yalnızca `app/services/` içinde bulunur. Router isteği alır, servisi çağırır ve yanıtı döndürür.
  Router içinde sorgu, iş kuralı veya `commit` bulunmaz.
- Servisler FastAPI'ye bağımlı değildir ve `HTTPException` fırlatmaz. `core/exceptions.py` içindeki
  alan hatalarını fırlatır, HTTP koduna dönüşüm `api/errors.py` içindeki yakalayıcılarda yapılır.
- Transaction'ı servis yönetir. Bir iş işlemi tek transaction'dır, hata olursa rollback yapılır.
- Tablo modelleri (`table=True`) girdi doğrulamaz ve doğrudan istek/yanıt olarak kullanılmaz.
  Doğrulama `schemas/` içindedir. `hashed_password` hiçbir yanıtta yer almaz.
- İlişki içeren model dosyalarında `from __future__ import annotations` kullanılmaz (SQLModel ilişkilerini bozar).
- Endpoint'ler ve veritabanı erişimi senkrondur (`def`, `Session`). Async psycopg, Windows'un varsayılan
  `ProactorEventLoop`'u ile çalışmaz.
- Yönetim endpoint'leri, tamamı `require_admin` isteyen `admin_router`'lara eklenir. Yeni bir yönetim
  endpoint'i `tests/api/test_permissions.py` listesine de eklenir.
- İstek şemaları `RequestModel`, yanıt şemaları `ResponseModel` sınıfından türetilir. Doğrulama hataları
  gönderilen değerleri (ör. şifreyi) yanıtta geri döndürmez.
- İş kurallarında şu anki zaman `clock.utc_now()` ile alınır, testler saati burada sabitler.
- Süre sınırları (15 dk adım, 30 gün, 2 saat) `core/rules.py` içindedir. Boş saat listesi ve randevu
  oluşturma, `services/availability.py` içindeki aynı uygunluk kontrollerini kullanır.
- Bütün hatalar `{"detail": "..."}` biçimindedir, alan doğrulama hatalarına (422) `errors` listesi eklenir.
  Yeni endpoint'ler döndürebilecekleri hataları `responses=error_responses(...)` ile belirtir.
- Kod tanımlayıcıları İngilizce, hata mesajları Türkçedir. Yeni bir Pydantic doğrulama türü
  kullanılırsa mesajı `api/errors.py` içine eklenir.

## Web arayüzü kuralları

- Arayüz yalnızca mevcut API'yi kullanır. İş kuralları ve yetki backend'de denetlenir, arayüze taşınmaz.
- Öğeler `ui.js` içindeki `el()` ile oluşturulur. API'den gelen metinler `innerHTML` ile eklenmez.
- CSP nedeniyle satır içi script ve stil ile dış kaynak (CDN, font) kullanılmaz.
- Renkler `styles.css` başındaki değişkenlerden alınır. Kırmızı, berber direği dışında yalnızca hata ve
  iptallerde kullanılır. Yazı tipi Archivo'dur, `fonts/` klasöründen yüklenir ve `OFL.txt` silinmez.
- Arayüzde backend'de olmayan özellikler (ör. hatırlatma, randevu kodu) gösterilmez.
- API istekleri `api.js` içindeki `request()` ile yapılır. Hatalar Türkçe gösterilir.
- Saatler `format.js` ile, cihazın değil İstanbul'un saatine göre gösterilir.
- Değişiklikler mobil genişlikte (320 ve 390 px) ve masaüstünde tarayıcıda denenir. Denemeler asıl
  veritabanına kayıt eklememelidir.

## Veritabanı kuralları

- Şema yalnızca Alembic ile değişir. Uygulamada ve testlerde `create_all()` kullanılmaz.
- Autogenerate çıktısı uygulanmadan önce okunur. `btree_gist` eklentisi ve exclusion constraint
  migration'a elle yazılır. Uygulanmış bir migration değiştirilmez, yenisi eklenir.
- `postgresql://` adresleri kodda `postgresql+psycopg://` biçimine çevrilir, `sslmode=require` korunur.
- Neon boştayken uyuyabildiği için engine'de `pool_pre_ping=True` kullanılır.
- Alembic adresi `alembic.ini` dosyasından almaz. `env.py`, testlerin verdiği bağlantıyı kullanır,
  bağlantı verilmemişse `DATABASE_URL` ile bağlanır. `alembic.ini` yalnızca ASCII karakter içerir.
- Anlar `timestamptz` olarak saklanır. İstekteki tarih-saatlerde UTC farkı zorunludur.
  Çalışma saatleri ve izin günleri `Europe/Istanbul` saatine göre yorumlanır.
- Para `Decimal` / `NUMERIC(10,2)` ile tutulur, `float` kullanılmaz.

### Randevu çakışması

Son söz veritabanınındır. Servisteki ön kontrol yalnızca anlaşılır hata mesajı içindir,
constraint'in yerine geçmez ve constraint kaldırılmaz:

```sql
CONSTRAINT ex_appointments_barber_overlap EXCLUDE USING gist (
    barber_id WITH =,
    tstzrange(starts_at, ends_at, '[)') WITH &&
) WHERE (status = 'confirmed')
```

- `[)` sayesinde 10:00-10:30 ve 10:30-11:00 randevuları çakışmaz. İptal edilen randevu saati kapatmaz.
- `IntegrityError` yalnızca asıl hata psycopg `ExclusionViolation` ise ve constraint adı eşleşiyorsa
  409'a çevrilir. Diğer bütünlük hataları çakışma gibi gösterilmez.
- Eşzamanlı eklemelerde PostgreSQL bunun yerine deadlock (`DeadlockDetected`) bildirebilir. Bu durumda
  rollback yapılır ve işlem sınırlı sayıda yeniden denenir.
- Randevu oluşturma, berber satırını `FOR SHARE` ile kilitler. Çalışma saati, izin ve pasifleştirme
  işlemleri `FOR UPDATE` kullanır. Kontroller kilit alındıktan sonra yapılır.

## Test kuralları

- **Testler SADECE `TEST_DATABASE_URL` üzerinde çalışır.** `DATABASE_URL` yedek olarak kullanılmaz.
- `tests/conftest.py`, veritabanına bağlanmadan önce şu durumlarda testleri durdurur:
  - `TEST_DATABASE_URL` tanımlı değilse,
  - iki adres aynı veritabanını gösteriyorsa. Karşılaştırma ham metinle değil, host (`-pooler` eki
    çıkarılarak), port ve veritabanı adıyla yapılır.
- Uygulamanın oturum bağımlılığı ve Alembic, testlerde test veritabanına yönlendirilir.
  Bu yönlendirme doğrulanmadan migration veya temizlik çalıştırılmaz.
- Şema `alembic upgrade head` ile kurulur, böylece exclusion constraint de test edilir.
- Normal testler geri alınan bir transaction içinde çalışır. Eşzamanlılık testleri ayrı bağlantılar ve
  gerçek commit kullanır, ardından yalnızca test veritabanını temizler.
- SQLite veya sahte veritabanı kullanılmaz. Testler aynı test veritabanında paralel çalıştırılmaz.
- Her iş kuralının başarılı ve başarısız durumları test edilir. Çakışma constraint'i, servisteki ön kontrol
  atlanarak da test edilir. Zamana bağlı testlerde saat sabitlenir.

## Komutlar (PowerShell, proje kökünde)

Sanal ortamı etkinleştirmek gerekmez.

```powershell
# Kurulum
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt

# Migration (DATABASE_URL üzerinde çalışır, upgrade öncesinde kullanıcıdan onay al)
.\.venv\Scripts\python.exe -m alembic revision --autogenerate -m "aciklama"
.\.venv\Scripts\python.exe -m alembic upgrade head

# Başlangıç verileri (DATABASE_URL'e yazar, kullanıcı kendisi çalıştırır, tekrar çalıştırılabilir)
.\.venv\Scripts\python.exe -m app.scripts.seed

# Uygulama (arayüz: http://127.0.0.1:8000/, Swagger: http://127.0.0.1:8000/docs)
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload

# Testler (yalnızca TEST_DATABASE_URL)
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m pytest tests/api/test_auth.py -v
```

## Çalışma şekli

- Onaylanan kapsamın dışına çıkma. İş kuralı veya şema değişikliği gerekiyorsa önce sor.
- `DATABASE_URL` üzerinde veri silen veya şemayı geri alan bir işlemi (`downgrade`, `DROP`, `TRUNCATE`)
  açık onay olmadan çalıştırma.
- Testleri çalıştırmadan işi tamamlandı sayma. Çalıştırılamayan testleri açıkça belirt.
