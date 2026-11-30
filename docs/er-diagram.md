# Veritabanı ER diyagramı

Uygulamanın altı tablosunu ve aralarındaki ilişkileri gösterir. Alembic'in sürüm takibi için kullandığı `alembic_version` tablosu uygulama verisi içermediği için diyagramda yoktur.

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

## Diyagram nasıl okunur?

- **PK:** Birincil anahtar, satırın benzersiz numarası
- **FK:** Yabancı anahtar, başka bir tablodaki satırın numarası
- **UK:** Benzersiz değer, aynı değer iki satırda bulunamaz
- **`||--o{`:** Bire çok ilişki. Örneğin bir berberin hiç randevusu olmayabilir veya birden fazla randevusu olabilir, ama her randevu tek bir berbere aittir.

"Boş olabilir" notu olmayan bütün alanlar zorunludur.

## İlişkiler

| Üst tablo | Bağlı tablo | Yabancı anahtar | Üst kayıt veritabanından silinirse |
|---|---|---|---|
| `users` | `appointments` | `customer_id` | Randevusu varsa silinemez (`RESTRICT`) |
| `barbers` | `appointments` | `barber_id` | Randevusu varsa silinemez (`RESTRICT`) |
| `services` | `appointments` | `service_id` | Randevusu varsa silinemez (`RESTRICT`) |
| `barbers` | `working_hours` | `barber_id` | Çalışma saatleri de silinir (`CASCADE`) |
| `barbers` | `time_offs` | `barber_id` | İzinleri de silinir (`CASCADE`) |

API, berber ve hizmetleri silmez, pasifleştirir. Randevuyu yalnızca müşterilerin oluşturabilmesi kuralını veritabanı değil, uygulama denetler.

## Diyagramda gösterilemeyen kurallar

- **Çakışma:** `ex_appointments_barber_overlap` exclusion constraint'i, aynı berberin `confirmed` randevularının çakışmasını engeller. Başlangıç aralığa dahildir, bitiş değildir.
- **Çalışma saatleri:** `barber_id`, `weekday` ve `start_time` **birlikte** benzersizdir. Mola için aynı güne birden fazla aralık eklenebilir.
- **Sıralama:** Randevularda ve çalışma saatlerinde başlangıç, bitişten önce olmalıdır. İzin tek gün olabilir, yani başlangıç ve bitiş tarihleri aynı olabilir.
- **İptal:** `cancelled_at`, yalnızca durumu `cancelled` olan randevularda doludur ve bu randevularda zorunludur.
- **Fiyat:** `price` alanları `NUMERIC(10,2)` türündedir ve sıfırdan küçük olamaz.

Tabloların kesin tanımı [ilk migration dosyasındadır](../alembic/versions/f268ffa00f24_ilk_tablolar.py).
