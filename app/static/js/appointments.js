// Müşteri ve admin sayfalarının ortak kullandığı randevu kartı ve iptal işlemi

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

function statusBadge(appointment) {
  if (appointment.status === "cancelled") {
    return el("span", { class: "badge cancelled" }, "İptal edildi");
  }
  if (!isUpcoming(appointment)) {
    return el("span", { class: "badge neutral" }, "Geçmiş");
  }
  const started = new Date(appointment.starts_at) <= new Date();
  return el("span", { class: "badge" }, started ? "Devam ediyor" : "Onaylı");
}

export function appointmentCard(appointment, { names, onChange, showCustomer = false }) {
  const day = formatDay(appointment.starts_at);
  const hours = `${formatTime(appointment.starts_at)}–${formatTime(appointment.ends_at)}`;
  const barber = names.barber(appointment.barber_id);
  const service = names.service(appointment.service_id);
  // 2 saat kuralını backend denetler, düğme başlamamış bütün randevularda görünür.
  const canTryCancel = appointment.status === "confirmed" && new Date(appointment.starts_at) > new Date();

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
    "li",
    { class: "card appointment" },
    el(
      "div",
      { class: "appointment-info" },
      el("p", { class: "appointment-time" }, `${day}, `, el("span", { class: "nowrap" }, hours)),
      el("p", {}, `${service}, ${barber}`),
      el(
        "p",
        { class: "muted" },
        [
          formatPrice(appointment.price),
          showCustomer ? `Müşteri no: ${appointment.customer_id}` : null,
          showCustomer ? `Randevu no: ${appointment.id}` : null,
        ].filter(Boolean).join(", "),
      ),
    ),
    el(
      "div",
      { class: "actions" },
      statusBadge(appointment),
      canTryCancel
        ? el("button", { type: "button", class: "button danger", click: cancel }, "İptal et")
        : null,
    ),
  );
}
