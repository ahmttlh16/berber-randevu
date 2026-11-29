// Admin: berber ve hizmet ekleme

import { ApiError, request } from "../api.js";
import { formatPrice } from "../format.js";
import { avatar, createForm, el, inputField, loadInto, pageIntro, selectField, showToast } from "../ui.js";
import { WEEKDAYS } from "../weekdays.js";

const SUNDAY = 6;
const INCLUDE_INACTIVE = { auth: true, query: { include_inactive: true } };

// API yalnızca 15 dakikanın katlarını kabul eder: 00:00, 00:15, ... 23:45
const TIME_OPTIONS = Array.from({ length: 24 * 4 }, (_, index) => {
  const hour = String(Math.floor(index / 4)).padStart(2, "0");
  const minute = String((index % 4) * 15).padStart(2, "0");
  return [`${hour}:${minute}`, `${hour}:${minute}`];
});

export function adminCatalogView() {
  // Sekme değişince diğer formdaki bilgiler silinmez, bölüm yalnızca gizlenir.
  const sections = [
    { label: "Berberler", content: barberSection() },
    { label: "Hizmetler", content: serviceSection() },
  ];
  const buttons = sections.map(({ label }, index) =>
    el("button", { type: "button", class: "segment", click: () => show(index) }, label));

  function show(selected) {
    sections.forEach(({ content }, index) => {
      content.hidden = index !== selected;
      buttons[index].setAttribute("aria-pressed", String(index === selected));
    });
  }

  show(0);
  return el(
    "section",
    { class: "view" },
    el(
      "div",
      { class: "page-head" },
      pageIntro("Berberler ve hizmetler", "Eklediğin kayıtlar müşterilere hemen görünür."),
      el("div", { class: "segments" }, buttons),
    ),
    sections.map(({ content }) => content),
  );
}

function catalogSection({ listTitle, formTitle, createFields, emptyText, path, renderItem }) {
  const list = el("div");
  function reload() {
    return loadInto(list, async () => {
      const items = await request(path, INCLUDE_INACTIVE);
      if (items.length === 0) {
        return el("p", { class: "panel-body muted" }, emptyText);
      }
      return el(
        "ul",
        { class: "list joined" },
        items.map((item) =>
          el(
            "li",
            { class: "catalog-item" },
            renderItem(item),
            item.is_active ? null : el("span", { class: "badge neutral" }, "Pasif"),
          )),
      );
    });
  }
  reload();

  const panel = (title, content) =>
    el("section", { class: "panel" }, el("h2", { class: "panel-title" }, title), content);
  return el(
    "div",
    { class: "split" },
    panel(listTitle, list),
    panel(formTitle, el("div", { class: "panel-body" }, createFields(reload))),
  );
}

function barberSection() {
  return catalogSection({
    listTitle: "Kayıtlı berberler",
    formTitle: "Berber ekle",
    path: "/barbers",
    emptyText: "Henüz berber yok.",
    renderItem: ({ full_name: name }) => [
      avatar(name),
      el("span", { class: "catalog-text" }, el("strong", {}, name)),
    ],
    createFields: barberForm,
  });
}

function readIntervals(data) {
  const days = data.getAll("weekday").map(Number);
  const [opens, closes] = [data.get("opens"), data.get("closes")];
  if (days.length === 0) {
    throw new ApiError("En az bir çalışma günü seç.");
  }
  // HH:MM biçimindeki saatler metin olarak da doğru sıralanır.
  if (opens >= closes) {
    throw new ApiError("Açılış saati kapanıştan önce olmalı.");
  }
  let periods = [[opens, closes]];
  if (data.has("has_break")) {
    const [breakStarts, breakEnds] = [data.get("break_starts"), data.get("break_ends")];
    if (!(opens < breakStarts && breakStarts < breakEnds && breakEnds < closes)) {
      throw new ApiError("Mola, çalışma saatlerinin içinde olmalı ve başlangıcı bitişinden önce gelmeli.");
    }
    periods = [[opens, breakStarts], [breakEnds, closes]];
  }
  return days.flatMap((weekday) =>
    periods.map(([start, end]) => ({ weekday, start_time: start, end_time: end })));
}

function barberForm(reload) {
  // Berber eklenip saatleri kaydedilemezse tekrar denemede ikinci berber eklenmez.
  let savedBarber = null;

  const nameField = inputField({ label: "Ad soyad", name: "full_name", autocomplete: "off" });
  const nameInput = nameField.querySelector("input");
  const breakFields = el(
    "div",
    { class: "field-row" },
    selectField({ label: "Mola başlangıcı", name: "break_starts", options: TIME_OPTIONS, value: "13:00" }),
    selectField({ label: "Mola bitişi", name: "break_ends", options: TIME_OPTIONS, value: "14:00" }),
  );

  async function saveBarber(data, form) {
    const intervals = readIntervals(data);
    if (savedBarber === null) {
      savedBarber = await request("/barbers", {
        method: "POST",
        auth: true,
        json: { full_name: data.get("full_name") },
      });
      nameInput.readOnly = true;
    }
    try {
      await request(`/barbers/${savedBarber.id}/working-hours`, {
        method: "PUT",
        auth: true,
        json: { intervals },
      });
    } catch (error) {
      if (error.sessionExpired) {
        throw error;
      }
      reload();
      throw new ApiError(
        `${savedBarber.full_name} eklendi ama çalışma saatleri kaydedilemedi. `
        + `Bu sayfadan ayrılmadan tekrar dene. (${error.message})`,
      );
    }
    showToast(`${savedBarber.full_name} eklendi.`);
    savedBarber = null;
    nameInput.readOnly = false;
    form.reset();
    breakFields.hidden = false;
    reload();
  }

  return createForm({
    fields: [
      nameField,
      el(
        "fieldset",
        {},
        el("legend", {}, "Çalışma günleri"),
        el(
          "div",
          { class: "weekdays" },
          WEEKDAYS.map(({ short, full }, index) =>
            el(
              "label",
              { class: "weekday" },
              el("input", {
                type: "checkbox",
                name: "weekday",
                value: index,
                checked: index !== SUNDAY,
                "aria-label": full,
              }),
              el("span", { "aria-hidden": "true" }, short),
            )),
        ),
      ),
      el(
        "div",
        { class: "field-row" },
        selectField({ label: "Açılış", name: "opens", options: TIME_OPTIONS, value: "09:00" }),
        selectField({ label: "Kapanış", name: "closes", options: TIME_OPTIONS, value: "19:00" }),
      ),
      el(
        "label",
        { class: "check" },
        el("input", {
          type: "checkbox",
          name: "has_break",
          checked: true,
          change: (event) => {
            breakFields.hidden = !event.target.checked;
          },
        }),
        "Mola var",
      ),
      breakFields,
      el("p", { class: "hint" }, "Saatler, seçilen bütün günler için geçerli olur."),
    ],
    submitLabel: "Berber ekle",
    onSubmit: saveBarber,
  });
}

/** Türkçe yazımı da kabul eder: "1.250,50" değeri "1250.50" olur. */
function normalizePrice(value) {
  const price = value.trim();
  return price.includes(",") ? price.replaceAll(".", "").replace(",", ".") : price;
}

function serviceSection() {
  return catalogSection({
    listTitle: "Kayıtlı hizmetler",
    formTitle: "Hizmet ekle",
    path: "/services",
    emptyText: "Henüz hizmet yok.",
    renderItem: ({ name, duration_minutes: minutes, price }) => [
      el(
        "span",
        { class: "catalog-text" },
        el("strong", {}, name),
        el("span", { class: "hint" }, `${minutes} dk`),
      ),
      el("strong", {}, formatPrice(price)),
    ],
    createFields: (reload) =>
      createForm({
        fields: [
          inputField({ label: "Hizmet adı", name: "name", autocomplete: "off" }),
          el(
            "div",
            { class: "field-row" },
            inputField({ label: "Süre (dakika)", name: "duration_minutes", inputmode: "numeric", hint: "Örnek: 30" }),
            inputField({ label: "Fiyat (TL)", name: "price", inputmode: "decimal", hint: "Örnek: 400 veya 400,50" }),
          ),
        ],
        submitLabel: "Hizmet ekle",
        onSubmit: async (data, form) => {
          const service = await request("/services", {
            method: "POST",
            auth: true,
            json: {
              name: data.get("name"),
              duration_minutes: data.get("duration_minutes").trim(),
              price: normalizePrice(data.get("price")),
            },
          });
          showToast(`${service.name} eklendi (${formatPrice(service.price)}).`);
          form.reset();
          reload();
        },
      }),
  });
}
