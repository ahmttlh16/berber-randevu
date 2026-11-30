# Berber Randevu Sistemi

Berber dükkânları için geliştirilmiş, web arayüzlü bir randevu sistemi. Müşteriler kayıt olur, berberlerin boş saatlerini görür, randevu alır ve iptal eder. Admin ise berberleri, hizmetleri, çalışma saatlerini ve izinleri yönetir.

Aynı berberin onaylı randevularının çakışması, istekler aynı anda gelse bile **PostgreSQL tarafından** engellenir. Web arayüzünü ve API'yi aynı FastAPI uygulaması sunar. API, tarayıcıda Swagger arayüzüyle de denenebilir.

Proje şu anda canlı bir adreste yayınlanmıyor. Denemek için [kurulum adımlarını](#kurulum) izleyip kendi bilgisayarınızda çalıştırabilirsiniz.

## Ekran görüntüleri

### Swagger arayüzü

![Swagger arayüzünde API endpoint'leri](docs/images/swagger.png)

### Test sonuçları

![pytest test sonuçları](docs/images/tests.png)

## Özellikler

- **Web arayüzü:** Türkçe, mobil uyumlu müşteri ve admin sayfaları
- **Hesaplar:** Kayıt, giriş (JWT), Argon2 ile şifre hash'leme, müşteri ve admin rolleri
- **Berberler:** Günlere göre çalışma saatleri, gün içi mola ve tam gün izinler
- **Hizmetler:** Süre (dakika) ve fiyat
- **Boş saatler:** Seçilen berber, gün ve hizmet için 15 dakikalık adımlarla uygun saatler
- **Randevular:** Oluşturma, filtreli ve sayfalı listeleme, iptal
- **Tutarlı hatalar:** Ortak yanıt biçimi ve Türkçe mesajlar
- **Testler:** Gerçek PostgreSQL üzerinde, eşzamanlılık testleri dahil

### Temel kurallar

- Randevular gelecekteki bir saate, bugünden en fazla 30 gün sonrasına alınabilir.
- Randevu tek bir çalışma aralığına sığmalıdır. Molaya, kapanış sonrasına veya izin gününe denk gelemez.
- Bitiş saatini ve fiyatı sunucu belirler. Hizmet sonradan değişse de mevcut randevu aynı kalır.
- Müşteri başlangıca en az 2 saat kala, admin randevu başlayana kadar iptal edebilir. İptal edilen saat yeniden açılır.
- Gelecek randevusu olan berber pasifleştirilemez. Gelecek randevu bulunan günlere izin eklenemez.
- Berber ve hizmetler API üzerinden silinmez, pasifleştirilir.

## Kullanılan teknolojiler

| Alan | Teknoloji |
|---|---|
| Dil ve API | Python 3.13, FastAPI, Uvicorn |
| Veritabanı | PostgreSQL (Neon), psycopg 3 |
| Web arayüzü | HTML, CSS ve JavaScript (Node.js veya build aracı gerekmez) |
| ORM ve migration | SQLModel, SQLAlchemy 2, Alembic |
| Ayarlar ve doğrulama | pydantic-settings, Pydantic |
| Güvenlik | PyJWT, pwdlib (Argon2) |
| Test | pytest, httpx (FastAPI `TestClient`) |

## Kurulum

Komutlar Windows PowerShell içindir ve proje klasöründe çalıştırılır. Python 3.13 ve bir [Neon](https://neon.tech) hesabı gerekir. Docker veya yerel PostgreSQL gerekmez.

### 1. Neon veritabanları

1. Neon'da bir proje oluşturun.
2. Biri uygulama, diğeri testler için **iki ayrı veritabanı** oluşturun (ör. `berber` ve `berber_test`).
3. İkisinin de bağlantı adresini **connection pooling kapalıyken** kopyalayın. Adreslerde `sslmode=require` bulunmalıdır.

### 2. Paketler

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

Sanal ortamı etkinleştirmek gerekmez. Testleri çalıştırmayacaksanız `requirements.txt` yeterlidir.

> **Not:** Windows Akıllı Uygulama Denetimi, SQLAlchemy'nin derlenmiş paketini engelleyebilir. Bu yüzden `requirements.txt`, aynı sürümün resmi saf Python paketini SHA-256 özetiyle sabitler. Korumayı kapatmanız gerekmez.

### 3. `.env` dosyası

Aşağıdaki komut, `.env` yoksa örnek dosyadan oluşturur. Varsa üzerine yazmaz:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
```

| Değişken | Açıklama |
|---|---|
| `DATABASE_URL` | Uygulama veritabanının adresi (zorunlu) |
| `TEST_DATABASE_URL` | Test veritabanının adresi (yalnızca testler için zorunlu) |
| `JWT_SECRET_KEY` | Token imza anahtarı, en az 32 bayt (zorunlu) |
| `ADMIN_EMAIL` | Seed'in ekleyeceği adminin e-postası (varsayılan `admin@example.com`) |
| `ADMIN_PASSWORD` | Adminin şifresi, 8-128 karakter (yalnızca seed için zorunlu) |

`JWT_SECRET_KEY` için rastgele bir değer üretin ve `.env` dosyasına yapıştırın:

```powershell
py -3.13 -c "import secrets; print(secrets.token_urlsafe(48))"
```

`ADMIN_PASSWORD` içinde `#`, `$`, `\`, tırnak veya boşluk kullanmayın, bunlar `.env` dosyasında farklı okunabilir. `.env` dosyasını **commit'lemeyin ve paylaşmayın**. Dosya `.gitignore` içindedir.

### 4. Migration

Tabloları, `btree_gist` eklentisini ve çakışma kuralını `DATABASE_URL` veritabanında oluşturur:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
```

> **Dikkat:** İlk migration'ı geri almak (`alembic downgrade base`) bütün uygulama tablolarını verileriyle birlikte siler.

### 5. Başlangıç verileri

```powershell
.\.venv\Scripts\python.exe -m app.scripts.seed
```

`DATABASE_URL` veritabanına 1 admin, çalışma saatleriyle 2 örnek berber ve 3 hizmet ekler:

| Hizmet | Süre | Örnek fiyat |
|---|---|---|
| Saç kesimi | 30 dk | 400 TL |
| Sakal | 15 dk | 200 TL |
| Saç + sakal | 45 dk | 550 TL |

Örnek verileri seed'den önce `app/services/seed.py` içinde değiştirebilirsiniz. Script tekrar çalıştırılırsa mevcut kayıtları değiştirmez. `.env` içindeki şifreyi değiştirmek de mevcut adminin şifresini güncellemez.

### 6. Yerel çalıştırma

Uygulamayı başlatın:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Aşağıdaki adresler yalnızca kendi bilgisayarınızda, **uygulamayı çalıştırdıktan sonra** açılır:

```text
Web arayüzü:     http://127.0.0.1:8000/
Swagger arayüzü: http://127.0.0.1:8000/docs
Durum kontrolü:  http://127.0.0.1:8000/health
```

[Örnek istekleri](#örnek-istekler) denemek için, **uygulamayı çalıştırdıktan sonra** ikinci bir PowerShell penceresinde API adresini tanımlayın:

<!-- ornek -->
```powershell
$api = "http://127.0.0.1:8000/api/v1"
```

Swagger'da giriş yapmak için **Authorize** düğmesine basın, `username` alanına e-posta adresinizi yazın. Uygulamayı `Ctrl+C` ile durdurabilirsiniz.

## Web arayüzü

Uygulamayı çalıştırdıktan sonra [Yerel çalıştırma](#6-yerel-çalıştırma) bölümündeki web arayüzü adresini açın. Arayüz `DATABASE_URL` veritabanını kullanır, yapılan işlemler gerçek kayıt oluşturur.

- **Misafir:** Berber, hizmet ve tarih seçip boş saatleri görür. Saat seçip onaylamak istediğinde giriş sayfası açılır. Giriş yapınca veya kayıt olunca seçimleri korunur, randevuyu yine kendisi onaylar.
- **Müşteri:** Boş bir saat seçer, bilgileri randevu fişinde görür ve randevuyu orada onaylar. **Randevularım** sayfasında yaklaşan, geçmiş ve iptal edilen randevularını görür, uygun olanları iptal eder.
- **Admin:** Admin hesabıyla giriş yapınca **Tüm randevular** ve **Yönetim** sayfaları açılır. Randevuları filtreler ve iptal eder, çalışma saatleriyle birlikte berber ve yeni hizmet ekler.

Arayüzde bulunmayan işlemler (ör. izin ekleme, mevcut çalışma saatlerini değiştirme, pasifleştirme) Swagger üzerinden yapılabilir. API randevularla birlikte müşteri adını döndürmediği için admin sayfasında müşteri numarası görünür. Müşteri, pasif berber ve hizmetlerin adı yerine numarasını görür.

## Testler

```powershell
.\.venv\Scripts\python.exe -m pytest
```

Testler **yalnızca `TEST_DATABASE_URL`** üzerinde çalışır. Bu adres tanımlı değilse veya `DATABASE_URL` ile aynı veritabanını gösteriyorsa, veritabanına bağlanmadan durur. Test veritabanının şeması Alembic ile otomatik kurulur.

Testler buluttaki veritabanına bağlandığı için birkaç dakika sürebilir. Aynı test veritabanında aynı anda birden fazla test çalıştırması başlatmayın.

## API

`/health` dışındaki adresler `/api/v1` ile başlar.

| Metot | Adres | Yetki | Açıklama |
|---|---|---|---|
| GET | `/health` | Herkes | Uygulama ve veritabanı durumu |
| POST | `/auth/register` | Herkes | Müşteri kaydı |
| POST | `/auth/login` | Herkes | Giriş, 60 dakikalık JWT döndürür |
| GET | `/users/me` | Giriş yapan | Profil |
| GET | `/barbers` | Herkes | Aktif berberler* |
| GET | `/barbers/{barber_id}` | Herkes | Berber ve çalışma saatleri |
| GET | `/barbers/{barber_id}/availability` | Herkes | Boş saatler (`date` ve `service_id` zorunlu) |
| POST | `/barbers` | Admin | Berber ekleme |
| PATCH | `/barbers/{barber_id}` | Admin | Güncelleme, yeniden aktifleştirme |
| DELETE | `/barbers/{barber_id}` | Admin | Pasifleştirme |
| PUT | `/barbers/{barber_id}/working-hours` | Admin | Haftalık programın tamamını değiştirme |
| GET | `/barbers/{barber_id}/time-off` | Admin | İzinleri listeleme |
| POST | `/barbers/{barber_id}/time-off` | Admin | İzin ekleme |
| DELETE | `/barbers/{barber_id}/time-off/{time_off_id}` | Admin | İzin silme |
| GET | `/services` | Herkes | Aktif hizmetler* |
| GET | `/services/{service_id}` | Herkes | Hizmet ayrıntısı |
| POST | `/services` | Admin | Hizmet ekleme |
| PATCH | `/services/{service_id}` | Admin | Güncelleme, yeniden aktifleştirme |
| DELETE | `/services/{service_id}` | Admin | Pasifleştirme |
| POST | `/appointments` | Müşteri | Randevu oluşturma |
| GET | `/appointments` | Giriş yapan | Müşteri kendi randevularını, admin hepsini görür |
| GET | `/appointments/{appointment_id}` | Sahibi veya admin | Randevu ayrıntısı |
| POST | `/appointments/{appointment_id}/cancel` | Sahibi veya admin | İptal |

\* Admin, `include_inactive=true` ile pasif kayıtları da görebilir.

Randevular `status` (`confirmed` veya `cancelled`), `date_from`, `date_to`, `limit` (varsayılan 50, en fazla 100) ve `offset` ile filtrelenip sayfalanabilir. `barber_id` ve `customer_id` filtrelerini yalnızca admin kullanabilir.

### Örnek istekler

Önce uygulamayı çalıştırın. Sonra [Yerel çalıştırma](#6-yerel-çalıştırma) bölümündeki gibi **ikinci bir PowerShell penceresinde** `$api` değişkenini tanımlayın ve örnekleri **aynı pencerede** sırayla çalıştırın. Örnekler seed verilerini kullanır ve `DATABASE_URL` veritabanına **gerçek kayıt ekler**. Randevu sonda iptal edilir ama müşteri ve randevu kayıtları veritabanında kalır. Örnekleri tekrar çalıştırırken kayıt adımını atlayın, yoksa aynı e-posta için 409 alırsınız.

**1. Müşteri kaydı**

<!-- ornek -->
```powershell
$json = "application/json; charset=utf-8"

$kayit = @{
    email     = "musteri@example.com"
    full_name = "Deneme Musteri"
    phone     = "05550000000"
    password  = "deneme-sifre-1"
} | ConvertTo-Json
Invoke-RestMethod "$api/auth/register" -Method Post -ContentType $json -Body $kayit
```

**2. Giriş** (JSON değil, form verisi gönderilir)

<!-- ornek -->
```powershell
$giris = Invoke-RestMethod "$api/auth/login" -Method Post -Body @{
    username = "musteri@example.com"
    password = "deneme-sifre-1"
}
$yetki = @{ Authorization = "Bearer $($giris.access_token)" }
```

**3. Boş saatler** (önümüzdeki 7 gün içindeki ilk boş saati bulur)

<!-- ornek -->
```powershell
$berber = (Invoke-RestMethod "$api/barbers")[0]
$hizmet = (Invoke-RestMethod "$api/services") |
    Where-Object { $_.duration_minutes -eq 30 } | Select-Object -First 1

$saat = $null
foreach ($gun in 1..7) {
    $tarih = (Get-Date).AddDays($gun).ToString("yyyy-MM-dd")
    $adres = "$api/barbers/$($berber.id)/availability?date=$tarih&service_id=$($hizmet.id)"
    $saat = (Invoke-RestMethod $adres).slots | Select-Object -First 1
    if ($saat) { break }
}
$saat
```

**4. Randevu oluşturma**

<!-- ornek -->
```powershell
$istek = @{
    barber_id  = $berber.id
    service_id = $hizmet.id
    starts_at  = $saat.starts_at
} | ConvertTo-Json
$randevu = Invoke-RestMethod "$api/appointments" -Method Post -Headers $yetki -ContentType $json -Body $istek
$randevu
```

Örnek yanıt (`201 Created`):

```json
{
  "id": 1,
  "customer_id": 2,
  "barber_id": 1,
  "service_id": 1,
  "starts_at": "2030-01-14T10:00:00+03:00",
  "ends_at": "2030-01-14T10:30:00+03:00",
  "price": "400.00",
  "status": "confirmed",
  "cancelled_at": null,
  "created_at": "2030-01-07T09:00:00+03:00"
}
```

**5. Listeleme ve iptal** (randevuya 2 saatten az kaldıysa iptal 409 döner)

<!-- ornek -->
```powershell
Invoke-RestMethod "$api/appointments?status=confirmed" -Headers $yetki
Invoke-RestMethod "$api/appointments/$($randevu.id)/cancel" -Method Post -Headers $yetki
```

### Hata yanıtları

Bütün hatalarda `detail` bulunur:

```json
{ "detail": "Seçilen saat dolu" }
```

Alan doğrulama hatalarına `errors` listesi de eklenir. Gönderilen değerler (ör. şifre) yanıta yazılmaz:

```json
{
  "detail": "Gönderilen bilgiler geçersiz",
  "errors": [
    { "field": "starts_at", "message": "UTC farkı içermeli (ör. +03:00)" }
  ]
}
```

| Kod | Anlamı |
|---|---|
| 401 | Giriş yapılmamış, token geçersiz veya giriş bilgileri hatalı |
| 403 | Kullanıcının rolü bu işlem için yetersiz |
| 404 | Adres veya kayıt bulunamadı, ya da randevu başka bir müşteriye ait |
| 405 | Adres bu HTTP metodunu desteklemiyor |
| 409 | İşlem mevcut durumla çakışıyor (ör. dolu saat, mesai dışı, izin, pasif kayıt, iptal süresi, kayıtlı e-posta) |
| 422 | Alanlar geçersiz veya tarih izin verilen aralığın dışında |
| 500 | Beklenmeyen hata |
| 503 | Veritabanına ulaşılamıyor |

Herkese açık ayrıntı ve boş saat adreslerinde pasif kayıtlar bulunamadı sayılır (404). Pasif bir berber veya hizmetle randevu oluşturmak ise 409 döner.

## Veritabanı şeması

Tablolar ve aralarındaki ilişkiler aşağıdadır. Silme kuralları ve diyagramda gösterilemeyen kısıtlar [ER diyagramı belgesinde](docs/er-diagram.md) açıklanır.

```mermaid
erDiagram
    users ||--o{ appointments : "customer_id"
    barbers ||--o{ appointments : "barber_id"
    services ||--o{ appointments : "service_id"
    barbers ||--o{ working_hours : "barber_id"
    barbers ||--o{ time_offs : "barber_id"

    users {
        integer id PK
        timestamptz created_at
        varchar email UK "küçük harfli"
        varchar full_name
        varchar phone
        varchar hashed_password "Argon2"
        varchar role "customer veya admin"
        boolean is_active
    }

    barbers {
        integer id PK
        timestamptz created_at
        varchar full_name
        boolean is_active
    }

    services {
        integer id PK
        timestamptz created_at
        varchar name UK
        integer duration_minutes "5-480 dakika"
        numeric price "sıfır veya üzeri"
        boolean is_active
    }

    appointments {
        integer id PK
        timestamptz created_at
        integer customer_id FK
        integer barber_id FK
        integer service_id FK
        timestamptz starts_at
        timestamptz ends_at
        numeric price "randevu alındığındaki fiyat"
        varchar status "confirmed veya cancelled"
        timestamptz cancelled_at "boş olabilir"
    }

    working_hours {
        integer id PK
        timestamptz created_at
        integer barber_id FK
        integer weekday "0 Pazartesi, 6 Pazar"
        time start_time
        time end_time
    }

    time_offs {
        integer id PK
        timestamptz created_at
        integer barber_id FK
        date start_date "izne dahil"
        date end_date "izne dahil"
        varchar reason "boş olabilir"
    }
```

## Teknik detaylar

### Çakışmaların exclusion constraint ile engellenmesi

"Saat boş mu?" diye bakıp sonra kayıt eklemek tek başına güvenli değildir: iki istek de saati aynı anda boş görebilir. Bu yüzden son kararı veritabanındaki kural verir:

```sql
ALTER TABLE appointments
ADD CONSTRAINT ex_appointments_barber_overlap
EXCLUDE USING gist (
    barber_id WITH =,
    tstzrange(starts_at, ends_at, '[)') WITH &&
)
WHERE (status = 'confirmed');
```

- **`barber_id WITH =` ve `WITH &&`:** Berberi aynı olan ve zaman aralıkları kesişen iki kayıt birlikte bulunamaz. Kısmi çakışmalar da engellenir: 10:00-10:45 doluyken 10:30'a randevu alınamaz.
- **`btree_gist`:** `barber_id` gibi tam sayıların GiST indeksinde `=` ile karşılaştırılmasını sağlar.
- **`[)`:** Başlangıç aralığa dahildir, bitiş değildir. 10:00-10:30 ile 10:30-11:00 çakışmaz.
- **`WHERE`:** Kural yalnızca onaylı randevulara uygulanır. İptal edilen randevu saati kapatmaz.

Uygulama da kayıttan önce saati kontrol eder, ama bu kontrol anlaşılır bir hata mesajı vermek içindir. Boş saat listesi ve randevu oluşturma aynı kontrolleri kullanır (`app/services/availability.py`). Constraint ihlali, hata türü ve constraint adı doğrulandıktan sonra 409'a çevrilir. Başka bütünlük hataları "saat dolu" olarak gösterilmez.

Alembic'in otomatik karşılaştırması bu constraint'i denetlemez. `btree_gist` ve constraint ilk migration'a elle eklenmiştir.

### Eşzamanlılık

| Durum | Çözüm |
|---|---|
| Aynı saate birden fazla istek | Exclusion constraint yalnızca birini kabul eder, diğerleri 409 alır |
| Eklemeler sırasında deadlock | İşlem geri alınır ve toplamda en fazla 3 kez denenir |
| Randevu alınırken izin, program veya berberin durumu değişirse | Randevu oluşturma berber satırını `FOR SHARE`, yönetim işlemleri `FOR UPDATE` ile kilitler |
| Aynı randevu için iki iptal isteği | Randevu satırı `FOR UPDATE` ile kilitlenir, yalnızca biri başarılı olur |

`FOR SHARE` kilitleri birbirini engellemez, bu yüzden bir berberin farklı saatlerine aynı anda randevu alınabilir. `FOR UPDATE` ise bu kilitlerle çakışır, yani randevu ve yönetim işlemleri birbirini bekler. Uygunluk kontrolleri **kilit alındıktan sonra** yapılır. Böylece bekleyen işlem, önceki işlemin kaydettiği değişiklikleri görür.

Eşzamanlılık testleri ayrı bağlantılar ve gerçek commit'ler kullanır. Çakışma testinde dört istek, ön kontrolü geçtikten sonra bir bariyerde bekletilir ve birlikte bırakılır. Böylece test, çakışmayı veritabanının engellediğini doğrular. Testler sonunda yalnızca kendi ekledikleri kayıtları siler. Deadlock sonrası yeniden deneme, yapay bir hatayla ayrıca test edilir.

### Saat dilimi yönetimi

- **Saklama:** Randevu zamanları `timestamptz` olarak tutulur. Bu tür belirli bir anı saklar, gönderilen UTC farkını ayrıca kaydetmez.
- **İstekler:** `starts_at` UTC farkı içermelidir. `2030-01-14T10:00:00+03:00` ile `2030-01-14T07:00:00Z` aynı andır. UTC farkı olmayan tarih ve saat metinleri 422 ile reddedilir.
- **Yerel kurallar:** Çalışma saatleri, izinler, "bugün", 30 gün sınırı ve tarih filtreleri `Europe/Istanbul` saatine göre yorumlanır. Örneğin 14 Ocak 2030, UTC'ye göre 13 Ocak 21:00'de başlar.
- **Hesaplamalar:** Yerel gün ve saatler UTC'ye çevrilir, aralıklar UTC üzerinden karşılaştırılır. UTC farkı koda sabit yazılmaz, `zoneinfo` ile bulunur. Windows'ta gereken saat dilimi verisini `tzdata` paketi sağlar.
- **Yanıtlar:** Anlar İstanbul saatiyle ve UTC farkıyla döner (ör. `+03:00`).
- **Testler:** İş kuralları şu anki zamanı `clock.utc_now()` ile alır. Zamana bağlı testler saati burada sabitler, böylece sonuçlar çalıştırıldıkları güne göre değişmez.

### Web arayüzü

- **Yapı:** Arayüz, tarayıcının doğrudan çalıştırdığı JavaScript modüllerinden oluşur. Sayfalar `#/randevularim` gibi adreslerle, sayfa yeniden yüklenmeden değişir.
- **İş kuralları:** Kuralları ve yetkileri her istekte API denetler. Arayüz yalnızca kullanıcıya uygun sayfaları gösterir, 30 günlük takvim sınırı gibi kolaylıklar sağlar ve API'nin mesajlarını iletir.
- **Oturum:** Token `sessionStorage` içinde tutulur. Sayfa yenilenince oturum korunur, sekme kapatılınca sona erer. Token'ın süresi dolunca kullanıcıdan yeniden giriş yapması istenir.
- **Güvenlik:** API'den gelen metinler HTML olarak yorumlanmaz. Content Security Policy, yalnızca bu sunucudaki script'lere izin verir.
- **Yazı tipi:** Archivo, dış bir siteye istek gönderilmeden `app/static/fonts/` klasöründen yüklenir. Lisansı (SIL Open Font License 1.1) aynı klasördeki `OFL.txt` dosyasındadır.

### Proje yapısı

```
app/
├── main.py        Uygulama ve router kayıtları
├── core/          Ayarlar, veritabanı, güvenlik, saat, süre sınırları, hata sınıfları
├── models/        Veritabanı tabloları
├── schemas/       İstek ve yanıt şemaları
├── services/      İş kuralları ve transaction'lar
├── api/           Router'lar, bağımlılıklar ve hata yakalayıcılar
├── scripts/       Seed script'i
└── static/        Web arayüzü (HTML, CSS, JavaScript)
alembic/           Veritabanı migration'ları
docs/              ER diyagramı ve ekran görüntüleri
tests/             API, servis ve eşzamanlılık testleri
```

İstekler `router → service → veritabanı` sırasını izler. Router'lar yalnızca HTTP ile ilgilenir. Servisler FastAPI'ye bağımlı değildir, fırlattıkları hatalar `app/api/errors.py` içinde HTTP yanıtına çevrilir.
