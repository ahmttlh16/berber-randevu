// Tarih, saat ve fiyat biçimleri. Saatler cihazın değil, İstanbul'un saatine göredir.

const TIME_ZONE = "Europe/Istanbul";

const dayFormat = new Intl.DateTimeFormat("tr-TR", {
  timeZone: TIME_ZONE,
  day: "numeric",
  month: "long",
  year: "numeric",
  weekday: "long",
});
const dayMonthFormat = new Intl.DateTimeFormat("tr-TR", { timeZone: TIME_ZONE, day: "numeric", month: "long" });
const weekdayFormat = new Intl.DateTimeFormat("tr-TR", { timeZone: TIME_ZONE, weekday: "short" });
const timeFormat = new Intl.DateTimeFormat("tr-TR", {
  timeZone: TIME_ZONE,
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
});
const dateParts = new Intl.DateTimeFormat("en-US", {
  timeZone: TIME_ZONE,
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
});

export function formatDay(value) {
  return dayFormat.format(new Date(value));
}

/** YYYY-AA-GG biçimindeki günün gösterimleri. Öğle saati, günün kaymasını önler. */
export function describeDate(date) {
  const noon = new Date(`${date}T12:00:00Z`);
  return {
    full: dayFormat.format(noon),
    dayMonth: dayMonthFormat.format(noon),
    weekday: weekdayFormat.format(noon),
    number: String(noon.getUTCDate()),
  };
}

export function formatTime(value) {
  return timeFormat.format(new Date(value));
}

export function formatPrice(value) {
  const amount = Number(value);
  return new Intl.NumberFormat("tr-TR", {
    style: "currency",
    currency: "TRY",
    minimumFractionDigits: Number.isInteger(amount) ? 0 : 2,
    maximumFractionDigits: 2,
  }).format(amount);
}

/** İstanbul'da bugünden `days` gün sonrasını YYYY-AA-GG olarak döndürür. */
export function dateFromToday(days = 0) {
  const parts = Object.fromEntries(
    dateParts.formatToParts(new Date()).map(({ type, value }) => [type, value]),
  );
  const day = new Date(Date.UTC(Number(parts.year), Number(parts.month) - 1, Number(parts.day) + days));
  return day.toISOString().slice(0, 10);
}
