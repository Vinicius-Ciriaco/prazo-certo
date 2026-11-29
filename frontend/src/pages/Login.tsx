import { useEffect, useState, type FormEvent } from "react";
import { api } from "../api";
import { useAuth } from "../auth";
import { ErrorNote } from "../components/ui";

export default function Login() {
  const { login, register } = useAuth();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [signupOpen, setSignupOpen] = useState(false);

  useEffect(() => {
    api.get<{ open: boolean }>("/api/auth/signup")
      .then((s) => setSignupOpen(s.open))
      .catch(() => setSignupOpen(false));
  }, []);
  const [form, setForm] = useState({ org_name: "", name: "", email: "", password: "" });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) => setForm({ ...form, [k]: e.target.value });

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      if (mode === "login") await login(form.email, form.password);
      else await register(form);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="auth-page">
      <section className="auth-pitch">
        <div className="brand brand-lg"><span className="brand-mark">✓</span><span>PrazoCerto</span></div>
        <h1>Nenhum documento vencido passa despercebido.</h1>
        <p>ASO, treinamentos de NR, CNH, alvará, AVCB, certificado digital: cadastre uma vez e receba o aviso antes do prazo.</p>
        <ul className="pitch-list">
          <li>Painel com o que está vencido, vencendo e em dia</li>
          <li>Alertas por e-mail 30, 15 e 7 dias antes</li>
          <li>Arquivo do documento guardado junto, com histórico de renovações</li>
          <li>Relatório em Excel para auditoria e fiscalização</li>
        </ul>
      </section>

      <form className="auth-card" onSubmit={submit}>
        {signupOpen ? (
          <div className="tabs" role="tablist">
            <button type="button" role="tab" aria-selected={mode === "login"} className={mode === "login" ? "on" : ""} onClick={() => setMode("login")}>Entrar</button>
            <button type="button" role="tab" aria-selected={mode === "register"} className={mode === "register" ? "on" : ""} onClick={() => setMode("register")}>Criar conta</button>
          </div>
        ) : (
          <h2 className="auth-title">Entrar</h2>
        )}

        {mode === "register" && (
          <>
            <label>Nome da empresa<input required minLength={2} value={form.org_name} onChange={set("org_name")} autoComplete="organization" /></label>
            <label>Seu nome<input required minLength={2} value={form.name} onChange={set("name")} autoComplete="name" /></label>
          </>
        )}
        <label>E-mail<input required type="email" value={form.email} onChange={set("email")} autoComplete="email" /></label>
        <label>Senha
          <input required type="password" minLength={mode === "register" ? 8 : 1} value={form.password} onChange={set("password")}
            autoComplete={mode === "login" ? "current-password" : "new-password"} />
        </label>
        {mode === "register" && <p className="muted small">Mínimo de 8 caracteres. Você será o administrador da empresa.</p>}
        <ErrorNote message={error} />
        <button className="btn btn-primary btn-block" disabled={busy}>
          {busy ? "Aguarde…" : mode === "login" ? "Entrar" : "Criar conta e começar"}
        </button>
        {!signupOpen && <p className="muted small center">Não tem acesso? Peça ao administrador da sua empresa.</p>}
      </form>
    </div>
  );
}
