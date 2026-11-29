import { useRef, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api, query } from "../api";
import { useAuth } from "../auth";
import { Empty, ErrorNote, Loading, Modal, PageHeader, useToast } from "../components/ui";
import { useFetch } from "../hooks";
import type { Employee } from "../types";

type Draft = { id?: number; name: string; job_title: string; sector: string; email: string; active: boolean };
const blank: Draft = { name: "", job_title: "", sector: "", email: "", active: true };

export default function Employees() {
  const toast = useToast();
  const { isAdmin } = useAuth();
  const [q, setQ] = useState("");
  const [showInactive, setShowInactive] = useState(false);
  const list = useFetch<Employee[]>(`/api/employees${query({ q, include_inactive: showInactive })}`);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [error, setError] = useState<string | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  async function save(e: FormEvent) {
    e.preventDefault();
    if (!draft) return;
    setError(null);
    const body = { name: draft.name, job_title: draft.job_title || null, sector: draft.sector || null, email: draft.email || null, active: draft.active };
    try {
      if (draft.id) await api.send("PUT", `/api/employees/${draft.id}`, body);
      else await api.send("POST", "/api/employees", body);
      toast(draft.id ? "Colaborador atualizado." : "Colaborador cadastrado.");
      setDraft(null);
      list.reload();
    } catch (err) {
      setError((err as Error).message);
    }
  }

  async function remove(emp: Employee) {
    if (!confirm(`Excluir ${emp.name}? Isso não pode ser desfeito.`)) return;
    try {
      await api.send("DELETE", `/api/employees/${emp.id}`);
      toast("Colaborador excluído.");
      setDraft(null);
      list.reload();
    } catch (err) {
      setError((err as Error).message);
    }
  }

  async function importCsv(file: File) {
    const fd = new FormData();
    fd.set("file", file);
    try {
      const r = await api.send<{ created: number; skipped: number; errors: string[] }>("POST", "/api/employees/import", fd);
      toast(`Importação: ${r.created} cadastrado(s), ${r.skipped} ignorado(s)${r.errors.length ? `, ${r.errors.length} com erro` : ""}.`, r.errors.length ? "error" : "ok");
      if (r.errors.length) alert("Linhas com erro:\n\n" + r.errors.join("\n"));
      list.reload();
    } catch (err) {
      toast((err as Error).message, "error");
    } finally {
      if (fileRef.current) fileRef.current.value = "";
    }
  }

  const set = (k: keyof Draft) => (e: React.ChangeEvent<HTMLInputElement>) =>
    setDraft((d) => d && { ...d, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value });

  return (
    <>
      <PageHeader
        title="Colaboradores"
        subtitle="Quem precisa de ASO, treinamentos, CNH e outros documentos pessoais."
        actions={<>
          <input ref={fileRef} type="file" accept=".csv,text/csv" hidden onChange={(e) => e.target.files?.[0] && importCsv(e.target.files[0])} />
          <button className="btn btn-ghost" onClick={() => fileRef.current?.click()} title="CSV com as colunas: nome; cargo; setor; email">Importar CSV</button>
          <button className="btn btn-primary" onClick={() => { setError(null); setDraft(blank); }}>+ Novo colaborador</button>
        </>}
      />
      <div className="filters card">
        <input type="search" placeholder="Buscar por nome, cargo ou setor" value={q} onChange={(e) => setQ(e.target.value)} />
        <label className="check small">
          <input type="checkbox" checked={showInactive} onChange={(e) => setShowInactive(e.target.checked)} /> Mostrar desligados
        </label>
      </div>

      <ErrorNote message={list.error} />
      {list.loading && !list.data ? <Loading /> : list.data?.length === 0 ? (
        <div className="card">
          <Empty title={q ? "Ninguém encontrado" : "Nenhum colaborador ainda"}>
            {!q && <>Cadastre um por um ou importe uma planilha CSV com as colunas <code>nome; cargo; setor; email</code>.</>}
          </Empty>
        </div>
      ) : (
        <div className="card table-wrap">
          <table className="table">
            <thead><tr><th>Nome</th><th>Cargo</th><th>Setor</th><th>Documentos</th><th aria-label="Ações" /></tr></thead>
            <tbody>
              {list.data?.map((emp) => (
                <tr key={emp.id} className={emp.active ? "" : "archived"}>
                  <td><strong>{emp.name}</strong>{!emp.active && <span className="badge badge-archived">Desligado</span>}</td>
                  <td>{emp.job_title ?? <span className="muted">—</span>}</td>
                  <td>{emp.sector ?? <span className="muted">—</span>}</td>
                  <td>
                    <Link to={`/documentos?employee_id=${emp.id}`} className="doc-summary">
                      {emp.total_docs === 0 ? <span className="muted">nenhum</span> : <>
                        <span>{emp.total_docs}</span>
                        {emp.expired_docs > 0 && <span className="badge badge-vencido">{emp.expired_docs} vencido{emp.expired_docs > 1 ? "s" : ""}</span>}
                        {emp.expiring_docs > 0 && <span className="badge badge-vencendo">{emp.expiring_docs} vencendo</span>}
                      </>}
                    </Link>
                  </td>
                  <td className="row-actions">
                    <button className="btn btn-sm btn-ghost" onClick={() => { setError(null); setDraft({ id: emp.id, name: emp.name, job_title: emp.job_title ?? "", sector: emp.sector ?? "", email: emp.email ?? "", active: emp.active }); }}>Editar</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {draft && (
        <Modal title={draft.id ? "Editar colaborador" : "Novo colaborador"} onClose={() => setDraft(null)}>
          <form className="form" onSubmit={save}>
            <label>Nome completo<input required minLength={2} value={draft.name} onChange={set("name")} autoFocus /></label>
            <div className="row">
              <label>Cargo / função<input value={draft.job_title} onChange={set("job_title")} /></label>
              <label>Setor<input value={draft.sector} onChange={set("sector")} /></label>
            </div>
            <label>E-mail (opcional)<input type="email" value={draft.email} onChange={set("email")} /></label>
            {draft.id && (
              <label className="check"><input type="checkbox" checked={draft.active} onChange={set("active")} /> Ativo na empresa (desmarque ao desligar)</label>
            )}
            <ErrorNote message={error} />
            <div className="form-actions">
              {draft.id && isAdmin && <button type="button" className="btn btn-ghost danger push-left" onClick={() => remove(list.data!.find((x) => x.id === draft.id)!)}>Excluir</button>}
              <button type="button" className="btn btn-ghost" onClick={() => setDraft(null)}>Cancelar</button>
              <button className="btn btn-primary">Salvar</button>
            </div>
          </form>
        </Modal>
      )}
    </>
  );
}
