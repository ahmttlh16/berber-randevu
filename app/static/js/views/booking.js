// Randevu alma sayfası: seçim adımları ve randevu fişi

import { request } from "../api.js";
import { dateFromToday, describeDate, formatDay, formatPrice, formatTime } from "../format.js";
import {
  avatar,
  el,
  loadInto,
  pageIntro,
  showContent,
  showError,
  showToast,
  withBusy,
} from "../ui.js";
import { summarizeWeekdays } from "../weekdays.js";

// Backend'deki sınır. Yalnızca gösterilecek günleri belirler.
const MAX_ADVANCE_DAYS = 30;
const DAYS_PER_PAGE = 7;

const SLOT_GROUPS = [
  { title: "Sabah", until: 12 },
  { title: "Öğleden sonra", until: 17 },
  { title: "Akşam", until: 24 },
];

const EMPTY_SELECTION = { barberId: null, serviceId: null, date: null, startsAt: null };

// Misafir giriş yapıp dönünce seçimleri korunur, randevuyu yine kendisi onaylar.
const selection = { ...EMPTY_SELECTION };

export function resetBooking() {
  Object.assign(selection, EMPTY_SELECTION);
}

export function bookingView({ user, navigate }) {
  const content = el("div");
  loadInto(content, async () => {
    const [barbers, services] = await Promise.all([request("/barbers"), request("/services")]);
    if (barbers.length === 0 || services.length === 0) {
      return el("p", { class: "notice" }, "Şu anda randevu alınamıyor. Lütfen daha sonra tekrar deneyin.");
    }
    return bookingLayout({ barbers, services, user, navigate });
  });
  return el(
    "section",
    { class: "view" },
    pageIntro("Randevu al", "Berberini, hizmeti ve günü seç. Sana uyan saati fişte onayla."),
    content,
  );
}

function bookingLayout({ barbers, services, user, navigate }) {
  const slotsArea = el("div", { class: "stack" });
  let slots = [];
  let booked = null; // Onaylanan randevu, yeni bir seçim yapılana kadar fişte kalır.
  let latestLoad = 0;

  // Bu sırada pasifleştirilmiş kayıtlar ve geçmiş günler seçili kalmaz.
  const dates = Array.from({ length: MAX_ADVANCE_DAYS + 1 }, (_, index) => dateFromToday(index));
  if (!barbers.some(({ id }) => id === selection.barberId)) {
    selection.barberId = null;
  }
  if (!services.some(({ id }) => id === selection.serviceId)) {
    selection.serviceId = null;
  }
  if (!dates.includes(selection.date)) {
    Object.assign(selection, { date: dates[0], startsAt: null });
  }

  const ticket = createTicket(confirmBooking);

  function currentChoice() {
    return {
      barber: barbers.find(({ id }) => id === selection.barberId),
      service: services.find(({ id }) => id === selection.serviceId),
      slot: slots.find(({ starts_at: startsAt }) => startsAt === selection.startsAt),
    };
  }

  function updateTicket() {
    ticket.update({
      ...(booked ?? currentChoice()),
      date: selection.date,
      isBooked: booked !== null,
      isGuest: user === null,
    });
  }

  function select(changes) {
    booked = null;
    Object.assign(selection, changes, { startsAt: null });
    showSlots();
  }

  function selectSlot(slot) {
    booked = null;
    selection.startsAt = slot.starts_at;
    updateTicket();
  }

  function showSlots() {
    const { barberId, serviceId, date } = selection;
    latestLoad += 1;
    slots = [];
    updateTicket();
    if (barberId === null || serviceId === null) {
      showContent(slotsArea, el("p", { class: "muted" }, "Boş saatleri görmek için berber ve hizmet seç."));
      return;
    }
    loadInto(slotsArea, async () => {
      latestLoad += 1;
      const loadId = latestLoad;
      const availability = await request(`/barbers/${barberId}/availability`, {
        query: { date, service_id: serviceId },
      });
      // Seçim bu sırada değiştiyse eski yanıt fişi etkilemez.
      if (loadId === latestLoad) {
        slots = availability.slots;
        if (selection.startsAt !== null && !currentChoice().slot) {
          selection.startsAt = null;
          if (slotsArea.isConnected) {
            showToast("Seçtiğin saat artık boş değil. Lütfen başka bir saat seç.", "error");
          }
        }
        updateTicket();
      }
      return slotButtons(availability.slots, selection.startsAt, selectSlot);
    });
  }

  async function confirmBooking(button) {
    if (user === null) {
      showToast("Randevuyu onaylamak için giriş yap veya kayıt ol.");
      navigate("#/giris");
      return;
    }
    const choice = currentChoice();
    // İstek sürerken seçim değişirse fişte başka bir randevu görünürdü.
    steps.inert = true;
    try {
      await withBusy(button, () =>
        request("/appointments", {
          method: "POST",
          auth: true,
          json: {
            barber_id: choice.barber.id,
            service_id: choice.service.id,
            starts_at: choice.slot.starts_at,
          },
        }));
      booked = choice;
    } catch (error) {
      showError(error);
      if (error.sessionExpired) {
        // Seçim korunur, kullanıcı giriş yapınca kaldığı yerden devam eder.
        return;
      }
    } finally {
      steps.inert = false;
    }
    selection.startsAt = null;
    if (slotsArea.isConnected) {
      // Başarılıysa saat listeden kalkar, hata olduysa liste güncellenir.
      showSlots();
      if (booked !== null) {
        ticket.focusResult();
      }
    }
  }

  const steps = el(
    "div",
    { class: "panel" },
    step("Berber", barberChoices(barbers, (barberId) => select({ barberId }))),
    step("Hizmet", serviceChoices(services, (serviceId) => select({ serviceId }))),
    step("Gün", dayPicker(dates, (date) => select({ date }))),
    step("Saat", slotsArea),
  );

  showSlots();
  return el("div", { class: "booking" }, steps, ticket.element);
}

function step(title, content) {
  return el("section", { class: "step" }, el("h2", { class: "step-title" }, title), content);
}

function choice({ name, id, checked, onSelect }, ...content) {
  return el(
    "label",
    { class: "choice" },
    el("input", { type: "radio", name, value: id, checked, change: () => onSelect(id) }),
    el("span", { class: "choice-body" }, content),
  );
}

function barberChoices(barbers, onSelect) {
  return el(
    "div",
    { class: "choices", role: "radiogroup", "aria-label": "Berber" },
    barbers.map(({ id, full_name: name }) => {
      const days = el("span", { class: "choice-meta choice-days" });
      showWorkingDays(id, days);
      return choice(
        { name: "barber", id, checked: id === selection.barberId, onSelect },
        avatar(name),
        el("span", { class: "choice-text" }, el("span", { class: "choice-title" }, name), days),
      );
    }),
  );
}

async function showWorkingDays(barberId, output) {
  try {
    const barber = await request(`/barbers/${barberId}`);
    output.textContent = summarizeWeekdays(barber.working_hours);
  } catch {
    // Günler ek bilgidir, yüklenemezse randevu yine alınabilir.
  }
}

function serviceChoices(services, onSelect) {
  return el(
    "div",
    { class: "choices compact", role: "radiogroup", "aria-label": "Hizmet" },
    services.map(({ id, name, duration_minutes: minutes, price }) =>
      choice(
        { name: "service", id, checked: id === selection.serviceId, onSelect },
        el(
          "span",
          { class: "choice-text" },
          el("span", { class: "choice-title" }, name),
          el("span", { class: "choice-meta" }, el("span", {}, `${minutes} dk`), el("strong", {}, formatPrice(price))),
        ),
      )),
  );
}

/** Aynı gruptaki düğmelerden yalnızca birini seçili gösterir. */
function press(container, button) {
  for (const other of container.querySelectorAll("[aria-pressed]")) {
    other.setAttribute("aria-pressed", String(other === button));
  }
}

function dayPicker(dates, onSelect) {
  let page = Math.floor(dates.indexOf(selection.date) / DAYS_PER_PAGE);
  const lastPage = Math.ceil(dates.length / DAYS_PER_PAGE) - 1;
  const range = el("span", { "aria-live": "polite" });
  const days = el("div", { class: "days" });

  const arrow = (label, symbol, change) =>
    el("button", { type: "button", class: "button icon-button", "aria-label": label, click: () => showPage(page + change) }, symbol);
  const previous = arrow("Önceki günler", "‹", -1);
  const next = arrow("Sonraki günler", "›", 1);

  function showPage(newPage) {
    page = newPage;
    const visible = dates.slice(page * DAYS_PER_PAGE, (page + 1) * DAYS_PER_PAGE);
    range.textContent = `${describeDate(visible[0]).dayMonth} – ${describeDate(visible.at(-1)).dayMonth}`;
    previous.disabled = page === 0;
    next.disabled = page === lastPage;
    days.replaceChildren(...visible.map((date) => {
      const { full, weekday, number } = describeDate(date);
      return el(
        "button",
        {
          type: "button",
          class: "day",
          "data-date": date,
          "aria-label": full,
          "aria-pressed": String(date === selection.date),
          click: (event) => {
            press(days, event.currentTarget);
            onSelect(date);
          },
        },
        el("span", {}, weekday),
        el("strong", {}, number),
      );
    }));
    days.scrollLeft = 0;
  }

  showPage(page);
  return el(
    "div",
    {},
    el("div", { class: "day-nav" }, range, el("span", { class: "actions" }, previous, next)),
    days,
  );
}

function slotButtons(slots, selectedStart, onSelect) {
  if (slots.length === 0) {
    return el("p", { class: "notice" }, "Bu gün için boş saat yok. Başka bir gün veya berber seç.");
  }
  const groups = el("div", { class: "stack" });
  let from = 0;
  for (const { title, until } of SLOT_GROUPS) {
    const start = from;
    from = until;
    const group = slots.filter((slot) => {
      const hour = Number(formatTime(slot.starts_at).slice(0, 2));
      return hour >= start && hour < until;
    });
    if (group.length === 0) {
      continue;
    }
    groups.append(el(
      "div",
      { class: "slot-group" },
      el("h3", {}, title),
      el(
        "div",
        { class: "slots" },
        group.map((slot) =>
          el(
            "button",
            {
              type: "button",
              class: "slot",
              "aria-pressed": String(slot.starts_at === selectedStart),
              click: (event) => {
                press(groups, event.currentTarget);
                onSelect(slot);
              },
            },
            formatTime(slot.starts_at),
          )),
      ),
    ));
  }
  return groups;
}

function createTicket(onConfirm) {
  const title = el("h2", { class: "ticket-title" });
  const time = el("p", { class: "ticket-time" });
  const date = el("span");
  const mobileBarber = el("span", { class: "ticket-barber" });
  const barberName = el("dd");
  const serviceName = el("dd");
  const ends = el("dd", { class: "tabular" });
  const price = el("strong");
  const button = el("button", { type: "button", class: "button", click: () => onConfirm(button) });
  const link = el("a", { class: "button", href: "#/randevularim" }, "Randevularıma git");
  const row = (label, value) => el("div", {}, el("dt", {}, label), value);

  const element = el(
    "aside",
    { class: "ticket", "aria-label": "Randevu fişi" },
    el(
      "div",
      { class: "ticket-head", "aria-live": "polite" },
      title,
      time,
      el("p", { class: "ticket-date" }, date, mobileBarber),
    ),
    el("dl", { class: "ticket-rows" }, row("Berber", barberName), row("Hizmet", serviceName), row("Bitiş", ends)),
    el("div", { class: "ticket-tear", "aria-hidden": "true" }, el("span")),
    el(
      "div",
      { class: "ticket-foot" },
      el("p", { class: "ticket-price" }, el("span", {}, "Ücret"), price),
      button,
      link,
      el("p", { class: "ticket-note hint" }, "Randevunu, başlangıcına en az 2 saat kala iptal edebilirsin."),
    ),
  );

  function update({ barber, service, slot, date: selectedDate, isBooked, isGuest }) {
    title.textContent = isBooked ? "Randevun alındı" : "Randevu fişi";
    time.textContent = slot ? formatTime(slot.starts_at) : "--:--";
    date.textContent = slot ? formatDay(slot.starts_at) : describeDate(selectedDate).full;
    mobileBarber.textContent = barber?.full_name ?? "";
    barberName.textContent = barber?.full_name ?? "Seçilmedi";
    serviceName.textContent = service?.name ?? "Seçilmedi";
    ends.textContent = slot ? formatTime(slot.ends_at) : "Saat seçilmedi";
    price.textContent = service ? formatPrice(service.price) : "–";

    button.hidden = isBooked;
    link.hidden = !isBooked;
    button.disabled = !slot;
    if (slot) {
      button.textContent = isGuest ? "Giriş yap ve onayla" : "Randevuyu onayla";
    } else {
      button.textContent = barber && service ? "Önce saat seç" : "Önce berber ve hizmet seç";
    }
  }

  return { element, update, focusResult: () => link.focus({ preventScroll: true }) };
}
