// Admin: bütün randevular

import { request } from "../api.js";
import { appointmentCard, createNames } from "../appointments.js";
import { el, inputField, loadInto, pageIntro, selectField } from "../ui.js";

const PAGE_SIZE = 20;
const INCLUDE_INACTIVE = { auth: true, query: { include_inactive: true } };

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
    pageIntro("Tüm randevular", "Randevular eskiden yeniye sıralanır. Başlamamış randevuları iptal edebilirsin."),
    content,
  );
}

function appointmentList(barbers, names) {
  const results = el("div", { class: "stack" });
  let page = 0;

  const filters = el(
    "form",
    {
      class: "card",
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
    const items = found.slice(0, PAGE_SIZE).map((appointment) =>
      appointmentCard(appointment, { names, showCustomer: true, onChange: () => showPage(page) }));
    const pager = el(
      "div",
      { class: "actions" },
      el("button", { type: "button", class: "button", disabled: page === 0, click: () => showPage(page - 1) }, "Önceki"),
      el("span", {}, `Sayfa ${page + 1}`),
      el("button", { type: "button", class: "button", disabled: !hasNext, click: () => showPage(page + 1) }, "Sonraki"),
    );
    return [el("ul", { class: "list" }, items), page > 0 || hasNext ? pager : ""];
  }

  showPage(0);
  return [filters, results];
}
