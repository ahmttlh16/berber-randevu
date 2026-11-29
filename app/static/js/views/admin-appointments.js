// Admin: bütün randevular

import { request } from "../api.js";
import { cancelButton, createNames, describeAppointment, statusBadge } from "../appointments.js";
import { el, inputField, loadInto, pageIntro, selectField } from "../ui.js";

const PAGE_SIZE = 20;
const INCLUDE_INACTIVE = { auth: true, query: { include_inactive: true } };
const COLUMNS = ["Tarih", "Saat", "Hizmet", "Berber", "Müşteri no", "Ücret", "Durum", "İşlem"];

export function adminAppointmentsView() {
  const content = el("div", { class: "stack" });
  loadInto(content, async () => {
    const [barbers, services] = await Promise.all([
      request("/barbers", INCLUDE_INACTIVE),
      request("/services", INCLUDE_INACTIVE),
    ]);
    return appointmentList(barbers, createNames(barbers, services));
  });
  return el(
    "section",
    { class: "view" },
    pageIntro("Tüm randevular", "Eskiden yeniye sıralanır. Başlamamış randevuları iptal edebilirsin."),
    content,
  );
}

function appointmentList(barbers, names) {
  const results = el("div", { class: "stack" });
  let page = 0;

  const filters = el(
    "form",
    {
      id: "appointment-filters",
      class: "panel filters",
      submit: (event) => event.preventDefault(),
      change: () => showPage(0),
      // Alanlar, reset olayından sonra temizlenir.
      reset: () => setTimeout(() => showPage(0)),
    },
    el(
      "div",
      { class: "field-row" },
      selectField({
        label: "Durum",
        name: "status",
        options: [["", "Tümü"], ["confirmed", "Onaylı"], ["cancelled", "İptal edildi"]],
      }),
      selectField({
        label: "Berber",
        name: "barber_id",
        options: [["", "Tümü"], ...barbers.map(({ id, full_name: name }) => [id, name])],
      }),
      inputField({ label: "Başlangıç tarihi", name: "date_from", type: "date" }),
      inputField({ label: "Bitiş tarihi", name: "date_to", type: "date" }),
    ),
    el("div", { class: "actions" }, el("button", { type: "reset", class: "button" }, "Filtreleri temizle")),
  );

  // Yalnızca dar ekranda görünür, geniş ekranda filtreler hep açıktır.
  const filterToggle = el(
    "button",
    {
      type: "button",
      class: "button filter-toggle",
      "aria-expanded": "false",
      "aria-controls": "appointment-filters",
      click: () => {
        const open = filters.classList.toggle("open");
        filterToggle.setAttribute("aria-expanded", String(open));
      },
    },
    "Filtrele",
  );

  function showPage(newPage) {
    page = newPage;
    const query = Object.fromEntries(new FormData(filters));
    return loadInto(results, async () => {
      let found = await loadPage(query, page);
      if (found.length === 0 && page > 0) {
        // Son sayfadaki son randevu iptal sonrası filtreden çıkmış olabilir.
        page -= 1;
        found = await loadPage(query, page);
      }
      return pageContent(found);
    });
  }

  function loadPage(query, pageNumber) {
    // Fazladan istenen bir kayıt, sonraki sayfanın olup olmadığını gösterir.
    return request("/appointments", {
      auth: true,
      query: { ...query, limit: PAGE_SIZE + 1, offset: pageNumber * PAGE_SIZE },
    });
  }

  function pageContent(found) {
    if (found.length === 0) {
      return el("p", { class: "notice" }, "Bu filtrelere uyan randevu yok.");
    }
    const hasNext = found.length > PAGE_SIZE;
    const table = appointmentTable(found.slice(0, PAGE_SIZE), { names, onChange: () => showPage(page) });
    const pager = el(
      "div",
      { class: "actions pager" },
      el("span", {}, `Sayfa ${page + 1}`),
      el("button", { type: "button", class: "button", disabled: page === 0, click: () => showPage(page - 1) }, "Önceki"),
      el("button", { type: "button", class: "button", disabled: !hasNext, click: () => showPage(page + 1) }, "Sonraki"),
    );
    return [table, page > 0 || hasNext ? pager : ""];
  }

  showPage(0);
  return [filterToggle, filters, results];
}

/**
 * Randevuları güne göre gruplar. Dar ekranda CSS tabloyu kartlara dönüştürür,
 * bu yüzden ekran okuyucular için tablo rolleri açıkça yazılır.
 */
function appointmentTable(appointments, context) {
  const groups = new Map();
  for (const appointment of appointments) {
    const details = describeAppointment(appointment, context.names);
    if (!groups.has(details.day)) {
      groups.set(details.day, []);
    }
    groups.get(details.day).push(tableRow(appointment, details, context));
  }

  return el(
    "div",
    { class: "table-panel" },
    el(
      "table",
      { class: "appointments-table", role: "table", "aria-label": "Randevular" },
      el(
        "thead",
        { role: "rowgroup" },
        el(
          "tr",
          { role: "row" },
          COLUMNS.map((title) =>
            el("th", { role: "columnheader", scope: "col", class: title === "Ücret" ? "head-price" : null }, title)),
        ),
      ),
      [...groups].map(([day, rows]) =>
        el(
          "tbody",
          { role: "rowgroup" },
          el(
            "tr",
            { role: "row", class: "day-row" },
            el("th", { role: "rowheader", scope: "rowgroup", colspan: COLUMNS.length }, day),
          ),
          rows,
        )),
    ),
  );
}

function tableRow(appointment, { day, hours, service, barber, price }, context) {
  const cell = (name, content) => el("td", { role: "cell", class: `cell-${name}` }, content);
  return el(
    "tr",
    { role: "row", class: "appointment-row" },
    cell("day", day),
    cell("time", hours),
    cell("service", service),
    cell("barber", barber),
    cell("customer", String(appointment.customer_id)),
    cell("price", price),
    cell("status", statusBadge(appointment)),
    cell("action", cancelButton(appointment, context)),
  );
}
