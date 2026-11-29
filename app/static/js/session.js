// Giriş yapan kullanıcı. Yetki kontrolünü her istekte backend yapar, buradaki rol
// yalnızca hangi sayfaların gösterileceğini belirler.

import { hasToken, request, setToken } from "./api.js";

let user = null;

export function currentUser() {
  return user;
}

export async function login(email, password) {
  const { access_token: accessToken } = await request("/auth/login", {
    method: "POST",
    form: { username: email, password },
  });
  setToken(accessToken);
  try {
    user = await request("/users/me", { auth: true });
  } catch (error) {
    logout();
    throw error;
  }
}

export function register(details) {
  return request("/auth/register", { method: "POST", json: details });
}

/** Sayfa yenilendiğinde saklanan oturumu geri yükler. */
export async function restoreSession() {
  if (!hasToken()) {
    return;
  }
  try {
    user = await request("/users/me", { auth: true });
  } catch (error) {
    // Süresi dolmuş oturumla sayfa misafir olarak açılır.
    if (!error.sessionExpired) {
      throw error;
    }
  }
}

export function logout() {
  setToken(null);
  user = null;
}
