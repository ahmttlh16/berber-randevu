// "Randevularım" sayfası

import { request } from "../api.js";
import {
  cancelButton,
  createNames,
  describeAppointment,
  isUpcoming,
  statusBadge,
} from "../appointments.js";
import { el, loadInto, pageIntro } from "../ui.js";

const PAGE_SIZE = 100; // API'nin izin verdiği en yüksek değer

async function loadAllAppointments() {
  const appointments = [];
  let page;
  do {
    page = await request("/appointments", {
      auth: true,
      query: { limit: PAGE_SIZE, offset: appointments.length },
    });
    appointments.push(...page);
  } while (page.length === PAGE_SIZE);
  return appointments;
}

/** En yakın randevu, randevu fişi olarak gösterilir. */
function nextAppointment(appointment, context) {
  const { day, starts, ends, barber, service, price } = describeAppointment(appointment, context.names);
  const detail = (label, value) => el("div", {}, el("dt", {}, label), el("dd", { class: "tabular" }, value));
  return el(
    "li",
    { class: "next-appointment" },
    el("div", { class: "next-when" }, el("p", { class: "next-time" }, starts), el("p", {}, day)),
    el(
      "div",
      { class: "next-body" },
      el(
        "dl",
        { class: "details" },
        detail("Hizmet", service),
        detail("Berber", barber),
        detail("Bitiş", ends),
        detail("Ücret", price),
      ),
      el("div", { class: "next-actions" }, statusBadge(appointment), cancelButton(appointment, context)),
    ),
  );
}

function appointmentRow(appointment, context, className = "") {
  const { day, hours, barber, service, price } = describeAppointment(appointment, context.names);
  return el(
    "li",
    { class: `appointment ${className}` },
    el(
      "div",
      { class: "appointment-when" },
      el("p", { class: "appointment-time" }, hours),
      el("p", { class: "muted" }, day),
    ),
    el(
      "div",
      { class: "appointment-what" },
      el("p", {}, el("strong", {}, service)),
      el("p", { class: "muted" }, `${barber}, ${price}`),
    ),
    el("div", { class: "actions" }, statusBadge(appointment), cancelButton(appointment, context)),
  );
}

export function myAppointmentsView() {
  const content = el("div", { class: "view" });

  function reload() {
    return loadInto(content, async () => {
      const [appointments, barbers, services] = await Promise.all([
        loadAllAppointments(),
        request("/barbers"),
        request("/services"),
      ]);
      const context = { names: createNames(barbers, services), onChange: reload };
      // API eskiden yeniye sıralar, geçmişte en yeni randevu önce gösterilir.
      const [next, ...later] = appointments.filter(isUpcoming);
      const past = appointments.filter((appointment) => !isUpcoming(appointment)).reverse();

      return [
        el(
          "section",
          { class: "stack" },
          el("h2", {}, "Yaklaşan"),
          next
            ? el(
              "ul",
              { class: "list" },
              nextAppointment(next, context),
              later.map((appointment) => appointmentRow(appointment, context, "panel")),
            )
            : el("p", { class: "notice" }, "Yaklaşan randevun yok."),
        ),
        el(
          "section",
          { class: "stack" },
          el("h2", {}, "Geçmiş ve iptal edilen"),
          past.length > 0
            ? el(
              "ul",
              { class: "list joined panel" },
              past.map((appointment) => appointmentRow(appointment, context)),
            )
            : el("p", { class: "muted" }, "Henüz geçmiş randevun yok."),
        ),
      ];
    });
  }

  reload();
  return el(
    "section",
    { class: "view" },
    el(
      "div",
      { class: "page-head" },
      pageIntro("Randevularım", "Randevunu, başlangıcına en az 2 saat kala iptal edebilirsin."),
      el("a", { class: "button primary", href: "#/" }, "Yeni randevu"),
    ),
    content,
  );
}
