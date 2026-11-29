// Müşteri ve admin sayfalarının ortak kullandığı randevu bilgileri ve iptal işlemi

import { request } from "./api.js";
import { formatDay, formatPrice, formatTime } from "./format.js";
import { confirmAction, el, showError, showToast, withBusy } from "./ui.js";

/** Randevularda yalnızca numaralar bulunur, adlar berber ve hizmet listelerinden alınır. */
export function createNames(barbers, services) {
  const barberNames = new Map(barbers.map(({ id, full_name: name }) => [id, name]));
  const serviceNames = new Map(services.map(({ id, name }) => [id, name]));
  return {
    // Müşteri pasif kayıtların adını göremez, bu yüzden numara gösterilir.
    barber: (id) => barberNames.get(id) ?? `Berber (no: ${id})`,
    service: (id) => serviceNames.get(id) ?? `Hizmet (no: ${id})`,
  };
}

export function isUpcoming(appointment) {
  return appointment.status === "confirmed" && new Date(appointment.ends_at) > new Date();
}

/** Randevunun ekranda gösterilecek metinleri */
export function describeAppointment(appointment, names) {
  const starts = formatTime(appointment.starts_at);
  const ends = formatTime(appointment.ends_at);
  return {
    day: formatDay(appointment.starts_at),
    starts,
    ends,
    hours: `${starts}–${ends}`,
    barber: names.barber(appointment.barber_id),
    service: names.service(appointment.service_id),
    price: formatPrice(appointment.price),
  };
}

export function statusBadge(appointment) {
  if (appointment.status === "cancelled") {
    return el("span", { class: "badge cancelled" }, "İptal edildi");
  }
  if (!isUpcoming(appointment)) {
    return el("span", { class: "badge neutral" }, "Geçmiş");
  }
  const started = new Date(appointment.starts_at) <= new Date();
  return el("span", { class: "badge" }, started ? "Devam ediyor" : "Onaylı");
}

/** İptal düğmesini, randevu başladıysa veya iptal edildiyse null döndürür. */
export function cancelButton(appointment, { names, onChange }) {
  // 2 saat kuralını backend denetler, düğme başlamamış bütün randevularda görünür.
  if (appointment.status !== "confirmed" || new Date(appointment.starts_at) <= new Date()) {
    return null;
  }
  const { day, hours, barber, service } = describeAppointment(appointment, names);

  async function cancel(event) {
    const button = event.currentTarget;
    const confirmed = await confirmAction({
      title: "Randevu iptal edilsin mi?",
      details: [`${day}, ${hours}`, `${service}, ${barber}`],
      confirmLabel: "Randevuyu iptal et",
      danger: true,
    });
    if (!confirmed) {
      return;
    }
    try {
      await withBusy(button, () =>
        request(`/appointments/${appointment.id}/cancel`, { method: "POST", auth: true }));
      showToast("Randevu iptal edildi.");
    } catch (error) {
      showError(error);
      if (error.sessionExpired) {
        return;
      }
    }
    // Hata olsa da randevunun durumu değişmiş olabilir, liste yenilenir.
    onChange();
  }

  return el(
    "button",
    {
      type: "button",
      class: "button danger",
      "aria-label": `İptal et: ${day}, ${hours}, ${barber}`,
      click: cancel,
    },
    "İptal et",
  );
}
