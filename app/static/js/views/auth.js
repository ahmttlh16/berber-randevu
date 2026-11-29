// Giriş ve kayıt sayfaları

import { login, register } from "../session.js";
import { createForm, el, inputField, pageIntro } from "../ui.js";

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
  return el(
    "section",
    { class: "view narrow" },
    pageIntro("Giriş yap", "Randevu almak ve randevularını görmek için giriş yap."),
    el("div", { class: "card" }, form),
    el("p", {}, "Hesabın yok mu? ", el("a", { href: "#/kayit" }, "Kayıt ol")),
  );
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
  return el(
    "section",
    { class: "view narrow" },
    pageIntro("Kayıt ol", "Hesabını oluştur, hemen randevu al."),
    el("div", { class: "card" }, form),
    el("p", {}, "Zaten hesabın var mı? ", el("a", { href: "#/giris" }, "Giriş yap")),
  );
}
