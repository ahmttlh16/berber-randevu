// Haftanın günleri. API'deki sırayla: 0 = Pazartesi, 6 = Pazar

export const WEEKDAYS = [
  { short: "Pzt", full: "Pazartesi" },
  { short: "Sal", full: "Salı" },
  { short: "Çar", full: "Çarşamba" },
  { short: "Per", full: "Perşembe" },
  { short: "Cum", full: "Cuma" },
  { short: "Cmt", full: "Cumartesi" },
  { short: "Paz", full: "Pazar" },
];

/** Çalışma saatlerindeki günleri özetler, ör. "Salı–Pazar" veya "Pzt, Çar, Cum". */
export function summarizeWeekdays(workingHours) {
  const days = [...new Set(workingHours.map(({ weekday }) => weekday))].sort((a, b) => a - b);
  if (days.length === 0) {
    return "Çalışma günü yok";
  }
  if (days.length === WEEKDAYS.length) {
    return "Her gün";
  }
  const [first, last] = [days[0], days.at(-1)];
  const consecutive = last - first === days.length - 1;
  if (consecutive && days.length > 2) {
    return `${WEEKDAYS[first].full}–${WEEKDAYS[last].full}`;
  }
  return days.map((day) => WEEKDAYS[day].short).join(", ");
}
