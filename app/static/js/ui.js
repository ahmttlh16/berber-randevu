// Sayfaların ortak kullandığı arayüz parçaları.

import { ApiError } from "./api.js";

const TOAST_MS = 8_000;
let nextId = 0;

/**
 * Yeni bir HTML öğesi oluşturur. Metinler HTML olarak yorumlanmaz, bu yüzden
 * kullanıcıların girdiği adlar sayfaya kod ekleyemez.
 */
export function el(tag, attributes = {}, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attributes)) {
    if (value === false || value === null || value === undefined) {
      continue;
    }
    if (typeof value === "function") {
      node.addEventListener(name, value);
    } else {
      node.setAttribute(name, value === true ? "" : value);
    }
  }
  node.append(...children.flat().filter((child) => child !== null && child !== false));
  return node;
}

export function pageIntro(title, description) {
  return el(
    "div",
    { class: "page-intro" },
    el("h1", { tabindex: "-1" }, title),
    description ? el("p", { class: "muted" }, description) : null,
  );
}

/** Adın ve soyadın baş harfleri. Adın yanında göründüğü için ekran okuyucu okumaz. */
export function avatar(name) {
  const words = name.split(/\s+/).filter(Boolean);
  const initials = [words[0], words.length > 1 ? words.at(-1) : ""]
    .map((word) => [...(word ?? "")][0] ?? "")
    .join("");
  return el("span", { class: "avatar", "aria-hidden": "true" }, initials.toLocaleUpperCase("tr-TR"));
}

export function errorMessage(error) {
  if (!(error instanceof ApiError)) {
    console.error(error);
    return "Beklenmeyen bir hata oluştu. Sayfayı yenileyip tekrar deneyin.";
  }
  if (error.fields.length > 0) {
    return `${error.message}: ${error.fields.map(({ message }) => message).join(", ")}`;
  }
  return error.message;
}

// Bildirimler

export function showToast(message, type = "success") {
  const toast = el(
    "div",
    { class: `toast ${type}`, role: type === "error" ? "alert" : "status" },
    el("p", {}, message),
    el(
      "button",
      { type: "button", class: "toast-close", "aria-label": "Bildirimi kapat", click: () => toast.remove() },
      "×",
    ),
  );
  document.querySelector("#toasts").append(toast);
  setTimeout(() => toast.remove(), TOAST_MS);
}

export function showError(error) {
  // Oturum süresi dolduğunda bildirimi main.js bir kez gösterir.
  if (!error.sessionExpired) {
    showToast(errorMessage(error), "error");
  }
}

/** Onay penceresini açar, kullanıcı onaylarsa true döndürür. */
export function confirmAction({ title, details, confirmLabel, danger = false }) {
  const titleId = `dialog-${nextId++}`;
  const dialog = el(
    "dialog",
    { "aria-labelledby": titleId },
    el(
      "form",
      { method: "dialog" },
      el("h2", { id: titleId }, title),
      el("div", {}, details.map((detail) => el("p", {}, detail))),
      el(
        "div",
        { class: "actions" },
        el("button", { class: "button", value: "cancel" }, "Vazgeç"),
        el("button", { class: `button ${danger ? "danger solid" : "primary"}`, value: "confirm" }, confirmLabel),
      ),
    ),
  );
  document.body.append(dialog);
  // Sayfa değişirse (ör. geri tuşu) pencere önceki sayfanın işlemi için açık kalmaz.
  const closeOnNavigation = () => dialog.close("cancel");
  window.addEventListener("hashchange", closeOnNavigation);
  return new Promise((resolve) => {
    dialog.addEventListener("close", () => {
      window.removeEventListener("hashchange", closeOnNavigation);
      dialog.remove();
      resolve(dialog.returnValue === "confirm");
    });
    dialog.showModal();
  });
}

// Yükleme

const currentLoads = new WeakMap();

/**
 * `load` sonucunu kapsayıcıda gösterir, hata olursa tekrar deneme düğmesi ekler.
 * Daha yeni bir yükleme başladıysa eski sonucu göstermez ve false döndürür.
 */
export async function loadInto(container, load) {
  const loadId = Symbol("load");
  currentLoads.set(container, loadId);
  container.setAttribute("aria-busy", "true");
  container.replaceChildren(el("p", { class: "muted" }, "Yükleniyor…"));

  let content;
  let succeeded = true;
  try {
    content = await load();
  } catch (error) {
    succeeded = false;
    content = el(
      "div",
      { class: "notice error", role: "alert" },
      el("p", {}, errorMessage(error)),
      el("button", { type: "button", class: "button", click: () => loadInto(container, load) }, "Tekrar dene"),
    );
  }
  if (currentLoads.get(container) !== loadId) {
    return false;
  }
  container.removeAttribute("aria-busy");
  container.replaceChildren(...[content].flat());
  return succeeded;
}

/** Bekleyen yüklemenin sonucunu yok sayar ve verilen içeriği gösterir. */
export function showContent(container, content) {
  currentLoads.delete(container);
  container.removeAttribute("aria-busy");
  container.replaceChildren(content);
}

/** İşlem sürerken düğmeyi kapatır, böylece istek iki kez gönderilmez. */
export async function withBusy(button, action) {
  const label = button.textContent;
  button.disabled = true;
  button.textContent = "Bekleyin…";
  try {
    return await action();
  } finally {
    button.disabled = false;
    button.textContent = label;
  }
}

// Formlar

export function inputField({ label, name, hint, ...attributes }) {
  const id = `field-${nextId++}`;
  const hintId = hint ? `${id}-hint` : null;
  return el(
    "div",
    { class: "field" },
    el("label", { for: id }, label),
    el("input", {
      id,
      name,
      type: "text",
      "aria-describedby": [hintId, `${id}-error`].filter(Boolean).join(" "),
      ...attributes,
    }),
    hint ? el("p", { class: "hint", id: hintId }, hint) : null,
    el("p", { class: "field-error", id: `${id}-error`, hidden: true }),
  );
}

/** `options`: [değer, metin] çiftleri */
export function selectField({ label, name, options, value = "" }) {
  const id = `field-${nextId++}`;
  return el(
    "div",
    { class: "field" },
    el("label", { for: id }, label),
    el(
      "select",
      { id, name },
      options.map(([optionValue, text]) =>
        el("option", { value: optionValue, selected: String(optionValue) === String(value) }, text)),
    ),
  );
}

/** Kaydı gönderir, hataları ilgili alanların altında veya formun sonunda gösterir. */
export function createForm({ fields, submitLabel, onSubmit }) {
  const summary = el("p", { class: "form-error", role: "alert", hidden: true });
  const button = el("button", { type: "submit", class: "button primary" }, submitLabel);
  const form = el("form", { novalidate: true }, fields, summary, button);

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (button.disabled) {
      return;
    }
    clearErrors(form, summary);
    // Eski bildirimler mobilde formun hata mesajını kapatmasın.
    document.querySelector("#toasts").replaceChildren();
    await withBusy(button, async () => {
      try {
        await onSubmit(new FormData(form), form);
      } catch (error) {
        showFormError(form, summary, error);
      }
    });
  });
  return form;
}

function clearErrors(form, summary) {
  summary.hidden = true;
  for (const input of form.querySelectorAll("[aria-invalid]")) {
    input.removeAttribute("aria-invalid");
  }
  for (const message of form.querySelectorAll(".field-error")) {
    message.hidden = true;
  }
}

function showFormError(form, summary, error) {
  if (error.sessionExpired) {
    return;
  }
  const unmatched = [];
  let firstInvalid = null;
  for (const { field, message } of error.fields ?? []) {
    const input = [...form.elements].find((element) => element.name === field);
    const output = input && document.getElementById(`${input.id}-error`);
    if (!output) {
      unmatched.push(message);
      continue;
    }
    input.setAttribute("aria-invalid", "true");
    output.textContent = input.value.trim() === "" ? "Bu alan zorunlu" : message;
    output.hidden = false;
    firstInvalid ??= input;
  }

  if (firstInvalid === null) {
    summary.textContent = errorMessage(error);
  } else {
    summary.textContent = ["Lütfen işaretli alanları düzeltin.", ...unmatched].join(" ");
    firstInvalid.focus();
  }
  summary.hidden = false;
}
