import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api, query } from "../api";
import { useAuth } from "../auth";
import { DaysLeft, Empty, ErrorNote, Loading, PageHeader, StatusBadge, useToast } from "../components/ui";
import { formatDate } from "../format";
import { useFetch } from "../hooks";
import type { Doc, DocType, Employee, Status } from "../types";
import DocumentForm, { type DocumentFormMode } from "./DocumentForm";

const STATUS_FILTERS: { value: Status | ""; label: string }[] = [
  { value: "", label: "Todos" },
  { value: "vencido", label: "Vencidos" },
  { value: "vencendo", label: "Vencendo" },
  { value: "em_dia", label: "Em dia" },
];

export default function Documents() {
  const [params, setParams] = useSearchParams();
  const toast = useToast();
  const { isAdmin } = useAuth();
  const filters = {
    status: params.get("status") ?? "",
    category: params.get("category") ?? "",
    type_id: params.get("type_id") ?? "",
    employee_id: params.get("employee_id") ?? "",
    q: params.get("q") ?? "",
    include_archived: params.get("include_archived") === "true",
  };
  const qs = query(filters);
  const docs = useFetch<Doc[]>(`/api/documents${qs}`);
  const types = useFetch<DocType[]>("/api/document-types");
  const employees = useFetch<Employee[]>("/api/employees?include_inactive=true");
  const [form, setForm] = useState<DocumentFormMode | null>(null);
  const [search, setSearch] = useState(filters.q);

  const setFilter = (key: string, value: string) => {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value); else next.delete(key);
    setParams(next, { replace: true });
  };

  async function remove(d: Doc) {
    if (!confirm(`Excluir "${d.type.name}"${d.employee ? ` de ${d.employee.name}` : ""}? O arquivo anexado também será apagado. Isso não pode ser desfeito.`)) return;
    try {
      await api.send("DELETE", `/api/documents/${d.id}`);
      toast("Documento excluído.");
      docs.reload();
    } catch (e) {
      toast((e as Error).message, "error");
    }
  }

  async function exportExcel() {
    try {
      await api.download(`/api/reports/documents.xlsx${query({ ...filters, include_archived: false })}`, "documentos.xlsx");
    } catch (e) {
      toast((e as Error).message, "error");
    }
  }

  const employeeName = employees.data?.find((e) => String(e.id) === filters.employee_id)?.name;

  return (
    <>
      <PageHeader
        title="Documentos"
        subtitle={employeeName ? <>Filtrando por <b>{employeeName}</b> · <button className="link" onClick={() => setFilter("employee_id", "")}>limpar</button></> : "Tudo o que tem prazo de validade, num lugar só."}
        actions={<>
          <button className="btn btn-ghost" onClick={exportExcel}>Exportar Excel</button>
          <button className="btn btn-primary" onClick={() => setForm({ kind: "create", employeeId: filters.employee_id ? Number(filters.employee_id) : undefined })}>+ Novo documento</button>
        </>}
      />

      <div className="filters card">
        <div className="chips" role="group" aria-label="Situação">
          {STATUS_FILTERS.map((s) => (
            <button key={s.value} className={`chip ${filters.status === s.value ? "on" : ""} ${s.value ? `chip-${s.value}` : ""}`} onClick={() => setFilter("status", s.value)}>
              {s.label}
            </button>
          ))}
        </div>
        <select value={filters.category} onChange={(e) => setFilter("category", e.target.value)} aria-label="Categoria">
          <option value="">Todas as categorias</option>
          <option value="colaborador">Do colaborador</option>
          <option value="empresa">Da empresa</option>
        </select>
        <select value={filters.type_id} onChange={(e) => setFilter("type_id", e.target.value)} aria-label="Tipo">
          <option value="">Todos os tipos</option>
          {types.data?.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
        </select>
        <form onSubmit={(e) => { e.preventDefault(); setFilter("q", search.trim()); }} className="search">
          <input type="search" placeholder="Buscar por nome, tipo ou observação" value={search} onChange={(e) => setSearch(e.target.value)} onBlur={() => setFilter("q", search.trim())} />
        </form>
        <label className="check small">
          <input type="checkbox" checked={filters.include_archived} onChange={(e) => setFilter("include_archived", e.target.checked ? "true" : "")} />
          Mostrar renovados (histórico)
        </label>
      </div>

      <ErrorNote message={docs.error} />
      {docs.loading && !docs.data ? <Loading /> : docs.data && docs.data.length === 0 ? (
        <div className="card"><Empty title="Nenhum documento encontrado">Ajuste os filtros ou cadastre um novo documento.</Empty></div>
      ) : (
        <div className="card table-wrap">
          <table className="table">
            <thead>
              <tr><th>Situação</th><th>Documento</th><th>Colaborador</th><th>Emissão</th><th>Validade</th><th>Prazo</th><th aria-label="Ações" /></tr>
            </thead>
            <tbody>
              {docs.data?.map((d) => (
                <tr key={d.id} className={d.archived ? "archived" : ""}>
                  <td>{d.archived ? <span className="badge badge-archived">Renovado</span> : <StatusBadge status={d.status} />}</td>
                  <td>
                    <strong>{d.type.name}</strong>
                    {d.notes && <div className="muted small clamp">{d.notes}</div>}
                  </td>
                  <td>{d.employee ? <button className="link" onClick={() => setFilter("employee_id", String(d.employee!.id))}>{d.employee.name}</button> : <span className="muted">Empresa</span>}</td>
                  <td>{formatDate(d.issue_date)}</td>
                  <td>{formatDate(d.expiry_date)}</td>
                  <td>{d.archived ? <span className="muted">—</span> : <DaysLeft days={d.days_left} status={d.status} />}</td>
                  <td className="row-actions">
                    {d.has_file && <button className="btn btn-sm btn-ghost" title={d.file_name ?? ""} onClick={() => api.download(`/api/documents/${d.id}/file`, d.file_name ?? "documento").catch((e) => toast(e.message, "error"))}>Arquivo</button>}
                    {!d.archived && <button className="btn btn-sm btn-soft" onClick={() => setForm({ kind: "renew", doc: d })}>Renovar</button>}
                    <button className="btn btn-sm btn-ghost" onClick={() => setForm({ kind: "edit", doc: d })}>Editar</button>
                    {isAdmin && <button className="btn btn-sm btn-ghost danger" onClick={() => remove(d)} aria-label="Excluir">Excluir</button>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {form && types.data && employees.data && (
        <DocumentForm
          mode={form}
          types={types.data}
          employees={employees.data}
          onClose={() => setForm(null)}
          onSaved={(msg) => { setForm(null); toast(msg); docs.reload(); }}
        />
      )}
    </>
  );
}
