// Sayfa geçişleri ve menü. Adresler # ile başlar, sayfa yeniden yüklenmez.

import { currentUser, logout, restoreSession } from "./session.js";
import { el, loadInto, showToast } from "./ui.js";
import { adminAppointmentsView } from "./views/admin-appointments.js";
import { adminCatalogView } from "./views/admin-catalog.js";
import { loginView, registerView } from "./views/auth.js";
import { bookingView, forgetPendingBooking } from "./views/booking.js";
import { myAppointmentsView } from "./views/my-appointments.js";

// `roles`: sayfayı görebilenler. Bu kontrol yalnızca arayüz içindir, yetkiyi API denetler.
const ROUTES = {
  "#/": { title: "Randevu al", view: bookingView, roles: ["guest", "customer"] },
  "#/randevularim": { title: "Randevularım", view: myAppointmentsView, roles: ["customer"] },
  "#/admin/randevular": { title: "Tüm randevular", view: adminAppointmentsView, roles: ["admin"] },
  "#/admin/yonetim": { title: "Yönetim", view: adminCatalogView, roles: ["admin"] },
  "#/giris": { title: "Giriş yap", view: loginView, roles: ["guest"] },
  "#/kayit": { title: "Kayıt ol", view: registerView, roles: ["guest"] },
};

const main = document.querySelector("#main");
const nav = document.querySelector("#nav");

function currentRole() {
  return currentUser()?.role ?? "guest";
}

function navigate(hash) {
  if (location.hash === hash) {
    render();
  } else {
    location.hash = hash;
  }
}

function findRoute() {
  const role = currentRole();
  const hash = location.hash || "#/";
  if (ROUTES[hash]?.roles.includes(role)) {
    return hash;
  }
  if (role === "admin") {
    return "#/admin/randevular";
  }
  // Misafir, giriş gerektiren bir sayfayı açmak isterse giriş sayfasına yönlendirilir.
  return role === "guest" && ROUTES[hash] ? "#/giris" : "#/";
}

function renderNav(activeHash) {
  const role = currentRole();
  const links = Object.entries(ROUTES)
    .filter(([, route]) => route.roles.includes(role))
    .map(([hash, route]) =>
      el(
        "a",
        { class: "nav-link", href: hash, "aria-current": hash === activeHash ? "page" : null },
        route.title,
      ));
  const logoutButton = el(
    "button",
    {
      type: "button",
      class: "nav-link",
      click: () => {
        logout();
        forgetPendingBooking();
        navigate("#/");
      },
    },
    "Çıkış yap",
  );
  nav.replaceChildren(...links, ...(role === "guest" ? [] : [logoutButton]));
}

function render() {
  const hash = findRoute();
  if (hash !== (location.hash || "#/")) {
    // Geçersiz adres geçmişte kalmaz, geri tuşu aynı sayfaya takılmaz.
    history.replaceState(null, "", hash);
  }
  const route = ROUTES[hash];
  document.title = `${route.title} | Berber Randevu`;
  renderNav(hash);
  main.replaceChildren(route.view({ user: currentUser(), navigate }));
  window.scrollTo(0, 0);
  // Ekran okuyucu, sayfanın değiştiğini yeni başlıktan anlar.
  main.querySelector("h1").focus({ preventScroll: true });
}

async function start() {
  const startup = el("div");
  main.replaceChildren(startup);
  // Bağlantı hatasında oturum silinmez, tekrar deneme düğmesi gösterilir.
  await loadInto(startup, async () => {
    await restoreSession();
    window.addEventListener("hashchange", render);
    setTimeout(render);
    return "";
  });
}

window.addEventListener("session-expired", () => {
  const wasLoggedIn = currentUser() !== null;
  logout();
  forgetPendingBooking();
  showToast("Oturumunun süresi doldu. Lütfen tekrar giriş yap.", "error");
  if (wasLoggedIn) {
    navigate("#/giris");
  }
});

start();
