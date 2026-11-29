// Randevu alma sayfası

import { request } from "../api.js";
import { dateFromToday, formatDay, formatPrice, formatTime } from "../format.js";
import {
  confirmAction,
  el,
  inputField,
  loadInto,
  pageIntro,
  showContent,
  showError,
  showToast,
  withBusy,
} from "../ui.js";

// Backend'deki sınır. Yalnızca takvimde seçilebilecek günleri belirler.
const MAX_ADVANCE_DAYS = 30;

const SLOT_GROUPS = [
  { title: "Sabah", until: 12 },
  { title: "Öğleden sonra", until: 17 },
  { title: "Akşam", until: 24 },
];

// Misafir giriş yapıp dönünce seçimleri korunur.
const selection = { barberId: null, serviceId: null, date: null, pendingStart: null };

export function forgetPendingBooking() {
  selection.pendingStart = null;
}

export function bookingView({ user, navigate }) {
  if (user === null) {
    forgetPendingBooking();
  }
  const content = el("div", { class: "stack" });
  loadInto(content, async () => {
    const [barbers, services] = await Promise.all([request("/barbers"), request("/services")]);
    if (barbers.length === 0 || services.length === 0) {
      return el("p", { class: "notice" }, "Şu anda randevu alınamıyor. Lütfen daha sonra tekrar deneyin.");
    }
    return bookingSteps({ barbers, services, user, navigate });
  });
  return el(
    "section",
    { class: "view" },
    pageIntro("Randevu al", "Berberini ve hizmeti seç, sana uyan saate dokun."),
    content,
  );
}

function bookingSteps({ barbers, services, user, navigate }) {
  const slotsArea = el("div", { class: "stack" });

  // Bu sırada pasifleştirilmiş kayıtlar seçili kalmaz.
  if (!barbers.some(({ id }) => id === selection.barberId)) {
    selection.barberId = null;
  }
  if (!services.some(({ id }) => id === selection.serviceId)) {
    selection.serviceId = null;
  }
  const today = dateFromToday();
  if (selection.date === null || selection.date < today) {
    selection.date = today;
  }

  function select(changes) {
    Object.assign(selection, changes, { pendingStart: null });
    showSlots();
  }

  async function showSlots() {
    const { barberId, serviceId, date } = selection;
    if (barberId === null || serviceId === null || date === "") {
      showContent(slotsArea, el("p", { class: "muted" }, "Boş saatleri görmek için berber, hizmet ve tarih seç."));
      return;
    }
    let slots = [];
    const loaded = await loadInto(slotsArea, async () => {
      const availability = await request(`/barbers/${barberId}/availability`, {
        query: { date, service_id: serviceId },
      });
      slots = availability.slots;
      return slotButtons(slots, book);
    });
    if (loaded && slotsArea.isConnected) {
      continuePendingBooking(slots);
    }
  }

  function continuePendingBooking(slots) {
    const startsAt = selection.pendingStart;
    if (user === null || startsAt === null) {
      return;
    }
    forgetPendingBooking();
    const index = slots.findIndex((slot) => slot.starts_at === startsAt);
    if (index === -1) {
      showToast("Seçtiğin saat artık boş değil. Lütfen başka bir saat seç.", "error");
    } else {
      book(slots[index], slotsArea.querySelectorAll(".slot")[index]);
    }
  }

  async function book(slot, button) {
    if (user === null) {
      selection.pendingStart = slot.starts_at;
      showToast("Randevuyu tamamlamak için giriş yap veya kayıt ol.");
      navigate("#/giris");
      return;
    }
    const barber = barbers.find(({ id }) => id === selection.barberId);
    const service = services.find(({ id }) => id === selection.serviceId);
    const confirmed = await confirmAction({
      title: "Randevuyu onayla",
      details: [
        formatDay(slot.starts_at),
        `${formatTime(slot.starts_at)}–${formatTime(slot.ends_at)}, ${barber.full_name}`,
        `${service.name}, ${formatPrice(service.price)}`,
      ],
      confirmLabel: "Randevu al",
    });
    if (!confirmed) {
      return;
    }
    try {
      await withBusy(button, () =>
        request("/appointments", {
          method: "POST",
          auth: true,
          json: { barber_id: barber.id, service_id: service.id, starts_at: slot.starts_at },
        }));
    } catch (error) {
      showError(error);
      if (!error.sessionExpired && slotsArea.isConnected) {
        // Saat bu sırada dolmuş olabilir, liste yenilenir.
        showSlots();
      }
      return;
    }
    showToast(`Randevun alındı: ${formatDay(slot.starts_at)}, ${formatTime(slot.starts_at)}`);
    if (slotsArea.isConnected) {
      navigate("#/randevularim");
    }
  }

  const dateField = inputField({
    label: "Tarih",
    name: "date",
    type: "date",
    min: today,
    max: dateFromToday(MAX_ADVANCE_DAYS),
    value: selection.date,
    hint: `En fazla ${MAX_ADVANCE_DAYS} gün sonrasını seçebilirsin.`,
    change: (event) => select({ date: event.target.value }),
  });
  dateField.classList.add("date-field");

  showSlots();
  return [
    el(
      "div",
      { class: "card stack" },
      choices({
        legend: "Berber",
        name: "barber",
        items: barbers.map(({ id, full_name: title }) => ({ id, title })),
        selectedId: selection.barberId,
        onSelect: (barberId) => select({ barberId }),
      }),
      choices({
        legend: "Hizmet",
        name: "service",
        items: services.map((service) => ({
          id: service.id,
          title: service.name,
          description: `${service.duration_minutes} dk, ${formatPrice(service.price)}`,
        })),
        selectedId: selection.serviceId,
        onSelect: (serviceId) => select({ serviceId }),
      }),
      dateField,
    ),
    el("section", { class: "card stack" }, el("h2", {}, "Boş saatler"), slotsArea),
  ];
}

function choices({ legend, name, items, selectedId, onSelect }) {
  return el(
    "fieldset",
    {},
    el("legend", {}, legend),
    el(
      "div",
      { class: "choices" },
      items.map(({ id, title, description }) =>
        el(
          "label",
          { class: "choice" },
          el("input", { type: "radio", name, value: id, checked: id === selectedId, change: () => onSelect(id) }),
          el(
            "span",
            { class: "choice-body" },
            el("span", { class: "choice-title" }, title),
            description ? el("span", { class: "muted" }, description) : null,
          ),
        )),
    ),
  );
}

function slotButtons(slots, onSelect) {
  if (slots.length === 0) {
    return el("p", { class: "notice" }, "Bu gün için boş saat yok. Başka bir gün veya berber seç.");
  }
  let from = 0;
  return SLOT_GROUPS.map(({ title, until }) => {
    const start = from;
    from = until;
    const group = slots.filter((slot) => {
      const hour = Number(formatTime(slot.starts_at).slice(0, 2));
      return hour >= start && hour < until;
    });
    return { title, group };
  })
    .filter(({ group }) => group.length > 0)
    .map(({ title, group }) =>
      el(
        "div",
        { class: "slot-group" },
        el("h3", {}, title),
        el(
          "div",
          { class: "slots" },
          group.map((slot) =>
            el(
              "button",
              { type: "button", class: "button slot", click: (event) => onSelect(slot, event.currentTarget) },
              formatTime(slot.starts_at),
            )),
        ),
      ));
}
