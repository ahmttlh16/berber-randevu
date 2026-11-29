// Giriş ve kayıt sayfaları

import { login, register } from "../session.js";
import { createForm, el, inputField } from "../ui.js";

function authLayout({ title, activeHash, form }) {
  const tab = (hash, label) =>
    el("a", { class: "segment", href: hash, "aria-current": hash === activeHash ? "page" : null }, label);

  return el(
    "div",
    { class: "auth" },
    el(
      "aside",
      { class: "auth-brand" },
      el("span", { class: "auth-pole", "aria-hidden": "true" }),
      el(
        "div",
        { class: "auth-text" },
        el("a", { class: "brand", href: "#/" }, "Berber Randevu"),
        el(
          "div",
          {},
          el("p", { class: "auth-slogan" }, "Berberini seç, saatini ayır."),
          el(
            "p",
            { class: "auth-description" },
            "Boş saatleri gör, randevunu al. Gerekirse başlangıcına 2 saat kalana kadar iptal et.",
          ),
        ),
        el("a", { class: "auth-link", href: "#/" }, "Boş saatlere bak"),
      ),
    ),
    el(
      "section",
      { class: "auth-content" },
      el(
        "div",
        { class: "auth-form" },
        el(
          "div",
          { class: "segments" },
          tab("#/giris", "Giriş yap"),
          tab("#/kayit", "Kayıt ol"),
        ),
        el("h1", { tabindex: "-1" }, title),
        form,
      ),
    ),
  );
}

export function loginView({ navigate }) {
  const form = createForm({
    fields: [
      inputField({ label: "E-posta", name: "username", type: "email", autocomplete: "username" }),
      inputField({ label: "Şifre", name: "password", type: "password", autocomplete: "current-password" }),
    ],
    submitLabel: "Giriş yap",
    onSubmit: async (data) => {
      await login(data.get("username"), data.get("password"));
      navigate("#/");
    },
  });
  return authLayout({ title: "Hesabına giriş yap", activeHash: "#/giris", form });
}

export function registerView({ navigate }) {
  // Kayıt olup giriş yapılamazsa aynı bilgilerle ikinci kez kayıt denenmez.
  let registeredEmail = null;

  const form = createForm({
    fields: [
      inputField({ label: "Ad soyad", name: "full_name", autocomplete: "name" }),
      inputField({ label: "E-posta", name: "email", type: "email", autocomplete: "username" }),
      inputField({
        label: "Telefon",
        name: "phone",
        type: "tel",
        autocomplete: "tel",
        hint: "Örnek: 0555 000 00 00",
      }),
      inputField({
        label: "Şifre",
        name: "password",
        type: "password",
        autocomplete: "new-password",
        hint: "En az 8 karakter",
      }),
    ],
    submitLabel: "Kayıt ol",
    onSubmit: async (data) => {
      const details = Object.fromEntries(data);
      if (registeredEmail !== details.email) {
        await register(details);
        registeredEmail = details.email;
      }
      await login(details.email, details.password);
      navigate("#/");
    },
  });
  return authLayout({ title: "Yeni hesap oluştur", activeHash: "#/kayit", form });
}
