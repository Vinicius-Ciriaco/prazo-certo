import { useState, type FormEvent } from "react";
import { api } from "../api";
import { useAuth } from "../auth";
import { ErrorNote, Loading, Modal, PageHeader, useToast } from "../components/ui";
import { useFetch } from "../hooks";
import type { Org, User } from "../types";

const DAY_OPTIONS = [90, 60, 45, 30, 15, 7, 3, 1, 0];

export default function Settings() {
  const { user, org, setOrg, changePassword, logoutEverywhere } = useAuth();
  const [pwd, setPwd] = useState({ current: "", next: "", confirm: "" });
  const [pwdError, setPwdError] = useState<string | null>(null);

  async function savePassword(e: FormEvent) {
    e.preventDefault();
    setPwdError(null);
    if (pwd.next !== pwd.confirm) return setPwdError("As duas senhas novas não são iguais.");
    try {
      await changePassword(pwd.current, pwd.next);
      setPwd({ current: "", next: "", confirm: "" });
      toast("Senha alterada. Outras sessões foram encerradas.");
    } catch (err) {
      setPwdError((err as Error).message);
    }
  }

  async function endAllSessions() {
    if (!confirm("Encerrar a sessão em todos os computadores e celulares, inclusive neste?")) return;
    try {
      await logoutEverywhere();
    } catch (err) {
      setPwdError((err as Error).message);
    }
  }
  const toast = useToast();
  const isAdmin = user?.role === "admin";
  const [name, setName] = useState(org?.name ?? "");
  const [cnpj, setCnpj] = useState(org?.cnpj ?? "");
  const [emails, setEmails] = useState((org?.alert_emails ?? []).join(", "));
  const [days, setDays] = useState<number[]>(org?.alert_days ?? [30, 15, 7, 0]);
  const [error, setError] = useState<string | null>(null);
  const users = useFetch<User[]>("/api/users");
  const [newUser, setNewUser] = useState<{ name: string; email: string; password: string; role: "admin" | "membro" } | null>(null);
  const [userError, setUserError] = useState<string | null>(null);

  async function saveOrg(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      const updated = await api.send<Org>("PUT", "/api/org", {
        name, cnpj: cnpj || null, alert_days: days,
        alert_emails: emails.split(/[,;\s]+/).map((s) => s.trim()).filter(Boolean),
      });
      setOrg(updated);
      toast("Configurações salvas.");
    } catch (err) {
      setError((err as Error).message);
    }
  }

  async function createUser(e: FormEvent) {
    e.preventDefault();
    if (!newUser) return;
    setUserError(null);
    try {
      await api.send("POST", "/api/users", newUser);
      toast("Usuário criado. Passe a senha para a pessoa por um canal seguro.");
      setNewUser(null);
      users.reload();
    } catch (err) {
      setUserError((err as Error).message);
    }
  }

  async function removeUser(u: User) {
    if (!confirm(`Remover o acesso de ${u.name}?`)) return;
    try {
      await api.send("DELETE", `/api/users/${u.id}`);
      toast("Acesso removido.");
      users.reload();
    } catch (err) {
      toast((err as Error).message, "error");
    }
  }

  const toggleDay = (d: number) => setDays((cur) => (cur.includes(d) ? cur.filter((x) => x !== d) : [...cur, d]).sort((a, b) => b - a));

  return (
    <>
      <PageHeader title="Configurações" />
      <div className="grid-2">
        <form className="card form" onSubmit={saveOrg}>
          <h2>Empresa e alertas</h2>
          <fieldset disabled={!isAdmin}>
            <div className="row">
              <label>Nome da empresa<input required minLength={2} value={name} onChange={(e) => setName(e.target.value)} /></label>
              <label>CNPJ (opcional)<input value={cnpj} onChange={(e) => setCnpj(e.target.value)} placeholder="00.000.000/0000-00" maxLength={18} /></label>
            </div>
            <label>Quem recebe os alertas
              <input value={emails} onChange={(e) => setEmails(e.target.value)} placeholder="rh@empresa.com, sst@empresa.com" />
              <span className="hint">Separe vários e-mails por vírgula.</span>
            </label>
            <div className="label">Avisar quantos dias antes do vencimento</div>
            <div className="chips">
              {DAY_OPTIONS.map((d) => (
                <button type="button" key={d} className={`chip ${days.includes(d) ? "on" : ""}`} onClick={() => toggleDay(d)} aria-pressed={days.includes(d)}>
                  {d === 0 ? "No dia" : `${d} dias`}
                </button>
              ))}
            </div>
            <p className="hint">O maior marco também define o que aparece como "vencendo" no painel ({Math.max(...days, 0)} dias).</p>
          </fieldset>
          <ErrorNote message={error} />
          {isAdmin ? <div className="form-actions"><button className="btn btn-primary" disabled={days.length === 0}>Salvar</button></div>
            : <p className="muted small">Somente administradores podem alterar estas configurações.</p>}
        </form>

        <section className="card">
          <div className="card-head">
            <h2>Usuários com acesso</h2>
            {isAdmin && <button className="btn btn-sm btn-soft" onClick={() => { setUserError(null); setNewUser({ name: "", email: "", password: "", role: "membro" }); }}>+ Adicionar</button>}
          </div>
          {users.loading && !users.data ? <Loading /> : (
            <ul className="user-list">
              {users.data?.map((u) => (
                <li key={u.id}>
                  <div><strong>{u.name}</strong>{u.id === user?.id && <span className="muted small"> (você)</span>}<div className="muted small">{u.email}</div></div>
                  <div className="type-meta">
                    <span className="pill">{u.role === "admin" ? "Administrador" : "Membro"}</span>
                    {isAdmin && u.id !== user?.id && <button className="btn btn-sm btn-ghost danger" onClick={() => removeUser(u)}>Remover</button>}
                  </div>
                </li>
              ))}
            </ul>
          )}
          <p className="muted small">Membros cadastram e renovam documentos. Administradores também excluem registros, mudam regras e configurações e disparam alertas.</p>
        </section>

        <form className="card form" onSubmit={savePassword}>
          <h2>Minha senha e sessões</h2>
          <label>Senha atual<input type="password" required value={pwd.current} onChange={(e) => setPwd({ ...pwd, current: e.target.value })} autoComplete="current-password" /></label>
          <div className="row">
            <label>Nova senha<input type="password" required minLength={8} maxLength={72} value={pwd.next} onChange={(e) => setPwd({ ...pwd, next: e.target.value })} autoComplete="new-password" /></label>
            <label>Repita a nova senha<input type="password" required value={pwd.confirm} onChange={(e) => setPwd({ ...pwd, confirm: e.target.value })} autoComplete="new-password" /></label>
          </div>
          <p className="hint">Ao trocar a senha, todas as outras sessões abertas (outros computadores ou celulares) são encerradas.</p>
          <ErrorNote message={pwdError} />
          <div className="form-actions">
            <button type="button" className="btn btn-ghost push-left" onClick={endAllSessions}>Sair de todos os dispositivos</button>
            <button className="btn btn-primary">Trocar senha</button>
          </div>
        </form>
      </div>

      {newUser && (
        <Modal title="Adicionar usuário" onClose={() => setNewUser(null)}>
          <form className="form" onSubmit={createUser}>
            <label>Nome<input required minLength={2} value={newUser.name} onChange={(e) => setNewUser({ ...newUser, name: e.target.value })} autoFocus /></label>
            <label>E-mail<input required type="email" value={newUser.email} onChange={(e) => setNewUser({ ...newUser, email: e.target.value })} /></label>
            <div className="row">
              <label>Senha inicial<input required type="password" minLength={8} value={newUser.password} onChange={(e) => setNewUser({ ...newUser, password: e.target.value })} autoComplete="new-password" /></label>
              <label>Perfil
                <select value={newUser.role} onChange={(e) => setNewUser({ ...newUser, role: e.target.value as "admin" | "membro" })}>
                  <option value="membro">Membro</option>
                  <option value="admin">Administrador</option>
                </select>
              </label>
            </div>
            <ErrorNote message={userError} />
            <div className="form-actions">
              <button type="button" className="btn btn-ghost" onClick={() => setNewUser(null)}>Cancelar</button>
              <button className="btn btn-primary">Criar acesso</button>
            </div>
          </form>
        </Modal>
      )}
    </>
  );
}
