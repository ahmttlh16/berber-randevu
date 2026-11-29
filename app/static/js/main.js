// Sayfa geçişleri ve menü. Adresler # ile başlar, sayfa yeniden yüklenmez.

import { currentUser, logout, restoreSession } from "./session.js";
import { el, loadInto, showToast } from "./ui.js";
import { adminAppointmentsView } from "./views/admin-appointments.js";
import { adminCatalogView } from "./views/admin-catalog.js";
import { loginView, registerView } from "./views/auth.js";
import { bookingView, resetBooking } from "./views/booking.js";
import { myAppointmentsView } from "./views/my-appointments.js";

// `roles`: sayfayı görebilenler. Bu kontrol yalnızca arayüz içindir, yetkiyi API denetler.
// `layout`: styles.css içindeki sayfa düzeni (wide: geniş, auth: üst menüsüz).
const ROUTES = {
  "#/": { title: "Randevu al", view: bookingView, roles: ["guest", "customer"] },
  "#/randevularim": { title: "Randevularım", view: myAppointmentsView, roles: ["customer"] },
  "#/admin/randevular": { title: "Tüm randevular", view: adminAppointmentsView, roles: ["admin"], layout: "wide" },
  "#/admin/yonetim": { title: "Yönetim", view: adminCatalogView, roles: ["admin"], layout: "wide" },
  "#/giris": { title: "Giriş yap", view: loginView, roles: ["guest"], layout: "auth" },
  "#/kayit": { title: "Kayıt ol", view: registerView, roles: ["guest"], layout: "auth" },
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
        resetBooking();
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
  document.body.dataset.layout = route.layout ?? "default";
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
  showToast("Oturumunun süresi doldu. Lütfen tekrar giriş yap.", "error");
  if (wasLoggedIn) {
    navigate("#/giris");
  }
});

start();
