// API istekleri, oturum token'ı ve ortak hata biçimi.

const API_ROOT = "/api/v1";
const TOKEN_KEY = "berber-randevu-token";
const TIMEOUT_MS = 30_000;

// Token yalnızca bu sekmede saklanır, sekme kapanınca silinir.
let token = readStoredToken();

function readStoredToken() {
  try {
    return sessionStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function hasToken() {
  return token !== null;
}

export function setToken(value) {
  token = value;
  try {
    if (value === null) {
      sessionStorage.removeItem(TOKEN_KEY);
    } else {
      sessionStorage.setItem(TOKEN_KEY, value);
    }
  } catch {
    // Tarayıcı depolamaya izin vermiyorsa oturum, sayfa yenilenene kadar sürer.
  }
}

export class ApiError extends Error {
  constructor(message, { status = 0, fields = [], sessionExpired = false } = {}) {
    super(message);
    this.status = status;
    // Alan doğrulama hataları: [{ field, message }]
    this.fields = fields;
    this.sessionExpired = sessionExpired;
  }
}

/**
 * API'ye istek gönderir, hata olursa ApiError fırlatır.
 * `json` JSON gövdesi, `form` form verisi gönderir. Boş `query` değerleri eklenmez.
 */
export async function request(path, { method = "GET", query = {}, json, form, auth = false } = {}) {
  const url = new URL(API_ROOT + path, location.origin);
  for (const [name, value] of Object.entries(query)) {
    if (value !== "" && value !== null && value !== undefined) {
      url.searchParams.set(name, value);
    }
  }

  const headers = {};
  const sentToken = auth ? token : null;
  if (sentToken !== null) {
    headers.Authorization = `Bearer ${sentToken}`;
  }
  let body;
  if (json !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(json);
  } else if (form !== undefined) {
    body = new URLSearchParams(form);
  }

  let response;
  let text;
  try {
    response = await fetch(url, {
      method,
      headers,
      body,
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
    text = await response.text();
  } catch (error) {
    throw connectionError(error, method);
  }

  const content = parseJson(text);
  if (response.ok) {
    if (content === undefined) {
      throw new ApiError("Sunucudan beklenmeyen bir yanıt geldi.", { status: response.status });
    }
    return content;
  }

  const sessionExpired = response.status === 401 && sentToken !== null;
  // Bu sırada yeniden giriş yapıldıysa yeni oturum kapatılmaz.
  if (sessionExpired && sentToken === token) {
    setToken(null);
    window.dispatchEvent(new Event("session-expired"));
  }
  throw new ApiError(content?.detail ?? "Beklenmeyen bir hata oluştu. Lütfen tekrar deneyin.", {
    status: response.status,
    fields: content?.errors ?? [],
    sessionExpired,
  });
}

function parseJson(text) {
  try {
    return JSON.parse(text);
  } catch {
    return undefined;
  }
}

function connectionError(error, method) {
  const reason = error.name === "TimeoutError"
    ? "Sunucu zamanında yanıt vermedi."
    : "Sunucuya ulaşılamadı. Bağlantınızı kontrol edin.";
  // Yanıt gelmese de sunucu değişikliği kaydetmiş olabilir.
  const advice = method === "GET"
    ? "Lütfen tekrar deneyin."
    : "İşlem yapılmış olabilir, tekrar denemeden önce kontrol edin.";
  return new ApiError(`${reason} ${advice}`);
}
