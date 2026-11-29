/* Cliente da API. A sessão fica num cookie httpOnly que o JavaScript não consegue ler:
   mesmo que um script malicioso rodasse na página, não teria como roubar o token. */

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

let onUnauthorized: () => void = () => {};
export const setUnauthorizedHandler = (fn: () => void) => { onUnauthorized = fn; };

function messageFrom(body: unknown, status: number): string {
  const detail = (body as { detail?: unknown })?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length) {
    const first = detail[0] as { msg?: string; loc?: string[] };
    const field = String(first.loc?.[first.loc.length - 1] ?? "");
    const msg = (first.msg ?? "").replace(/^Value error, /, "");
    if (/email/i.test(field) || /email address/i.test(msg)) return "E-mail inválido. Confira o endereço digitado.";
    if (/password/i.test(field)) return /72 bytes|espaço/.test(msg) ? msg : "A senha precisa ter pelo menos 8 caracteres.";
    return `Dados inválidos${field ? ` (${field})` : ""}: ${msg}`;
  }
  return status >= 500 ? "Erro no servidor. Tente novamente." : `Erro ${status}`;
}

async function request(path: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers);
  headers.set("X-Requested-With", "PrazoCerto"); // exigido pelo servidor (proteção CSRF)
  if (init.body && !(init.body instanceof FormData)) headers.set("Content-Type", "application/json");
  let res: Response;
  try {
    res = await fetch(path, { ...init, headers, credentials: "same-origin" });
  } catch {
    throw new ApiError(0, "Sem conexão com o servidor. Ele está rodando?");
  }
  if (res.status === 401 && !path.startsWith("/api/auth/")) onUnauthorized();
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new ApiError(res.status, messageFrom(body, res.status));
  }
  return res;
}

export const api = {
  async get<T>(path: string): Promise<T> {
    return (await request(path)).json();
  },
  async send<T>(method: "POST" | "PUT" | "DELETE", path: string, body?: unknown): Promise<T> {
    const res = await request(path, {
      method,
      body: body === undefined ? undefined : body instanceof FormData ? body : JSON.stringify(body),
    });
    return res.status === 204 ? (undefined as T) : res.json();
  },
  /** Baixa um arquivo protegido e dispara o "salvar como" do navegador. */
  async download(path: string, fallbackName: string): Promise<void> {
    const res = await request(path);
    const cd = res.headers.get("Content-Disposition") ?? "";
    const match = /filename\*=UTF-8''([^;]+)|filename="?([^";]+)"?/i.exec(cd);
    const name = match ? decodeURIComponent(match[1] ?? match[2]) : fallbackName;
    const url = URL.createObjectURL(await res.blob());
    const a = Object.assign(document.createElement("a"), { href: url, download: name });
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  },
};

export function query(params: Record<string, string | number | boolean | null | undefined>): string {
  const qs = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== null && v !== "" && v !== false) qs.set(k, String(v));
  const s = qs.toString();
  return s ? `?${s}` : "";
}
