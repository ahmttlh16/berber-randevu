// "Randevularım" sayfası

import { request } from "../api.js";
import { appointmentCard, createNames, isUpcoming } from "../appointments.js";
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

export function myAppointmentsView() {
  const content = el("div", { class: "stack" });

  function reload() {
    return loadInto(content, async () => {
      const [appointments, barbers, services] = await Promise.all([
        loadAllAppointments(),
        request("/barbers"),
        request("/services"),
      ]);
      const names = createNames(barbers, services);
      // API eskiden yeniye sıralar, geçmişte en yeni randevu önce gösterilir.
      const upcoming = appointments.filter(isUpcoming);
      const past = appointments.filter((appointment) => !isUpcoming(appointment)).reverse();

      function section(title, items, emptyContent) {
        return el(
          "section",
          { class: "stack" },
          el("h2", {}, title),
          items.length > 0
            ? el("ul", { class: "list" }, items.map((item) => appointmentCard(item, { names, onChange: reload })))
            : emptyContent,
        );
      }

      return [
        section(
          "Yaklaşan",
          upcoming,
          el(
            "div",
            { class: "notice" },
            el("p", {}, "Yaklaşan randevun yok."),
            el("a", { class: "button primary", href: "#/" }, "Randevu al"),
          ),
        ),
        section("Geçmiş ve iptal edilen", past, el("p", { class: "muted" }, "Henüz geçmiş randevun yok.")),
      ];
    });
  }

  reload();
  return el(
    "section",
    { class: "view" },
    pageIntro("Randevularım", "Randevunu, başlangıcına en az 2 saat kala iptal edebilirsin."),
    content,
  );
}
