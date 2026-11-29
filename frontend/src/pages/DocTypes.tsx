import { useState, type FormEvent } from "react";
import { api } from "../api";
import { useAuth } from "../auth";
import { ErrorNote, Loading, Modal, PageHeader, useToast } from "../components/ui";
import { useFetch } from "../hooks";
import type { Category, DocType } from "../types";

type Draft = { id?: number; name: string; category: Category; validity_months: string; description: string };

export default function DocTypes() {
  const toast = useToast();
  const { isAdmin } = useAuth();
  const list = useFetch<DocType[]>("/api/document-types");
  const [draft, setDraft] = useState<Draft | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function save(e: FormEvent) {
    e.preventDefault();
    if (!draft) return;
    setError(null);
    const body = {
      name: draft.name, category: draft.category, description: draft.description || null,
      validity_months: draft.validity_months ? Number(draft.validity_months) : null,
    };
    try {
      if (draft.id) await api.send("PUT", `/api/document-types/${draft.id}`, body);
      else await api.send("POST", "/api/document-types", body);
      toast("Tipo de documento salvo.");
      setDraft(null);
      list.reload();
    } catch (err) {
      setError((err as Error).message);
    }
  }

  async function remove(id: number) {
    if (!confirm("Excluir este tipo de documento?")) return;
    try {
      await api.send("DELETE", `/api/document-types/${id}`);
      toast("Tipo excluído.");
      setDraft(null);
      list.reload();
    } catch (err) {
      setError((err as Error).message);
    }
  }

  const groups: { cat: Category; title: string }[] = [
    { cat: "colaborador", title: "Documentos do colaborador" },
    { cat: "empresa", title: "Documentos da empresa" },
  ];

  return (
    <>
      <PageHeader
        title="Tipos de documento"
        subtitle="As validades padrão são pontos de partida comuns. Ajuste conforme o PCMSO, o município e o estado da sua empresa."
        actions={isAdmin && <button className="btn btn-primary" onClick={() => { setError(null); setDraft({ name: "", category: "colaborador", validity_months: "", description: "" }); }}>+ Novo tipo</button>}
      />
      {list.loading && !list.data ? <Loading /> : (
        <div className="grid-2">
          {groups.map((g) => (
            <section key={g.cat} className="card">
              <h2>{g.title}</h2>
              <ul className="type-list">
                {list.data?.filter((t) => t.category === g.cat).map((t) => (
                  <li key={t.id}>
                    <button className="type-item" disabled={!isAdmin} title={isAdmin ? "Editar" : "Somente administradores editam os tipos"} onClick={() => { setError(null); setDraft({ id: t.id, name: t.name, category: t.category, validity_months: t.validity_months ? String(t.validity_months) : "", description: t.description ?? "" }); }}>
                      <div>
                        <strong>{t.name}</strong>
                        {t.description && <div className="muted small">{t.description}</div>}
                      </div>
                      <div className="type-meta">
                        <span className="pill">{t.validity_months ? `${t.validity_months} meses` : "validade manual"}</span>
                        <span className="muted small">{t.in_use} em uso</span>
                      </div>
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          ))}
        </div>
      )}

      {draft && (
        <Modal title={draft.id ? "Editar tipo" : "Novo tipo de documento"} onClose={() => setDraft(null)}>
          <form className="form" onSubmit={save}>
            <label>Nome<input required minLength={2} value={draft.name} onChange={(e) => setDraft({ ...draft, name: e.target.value })} autoFocus /></label>
            <div className="row">
              <label>Pertence a
                <select value={draft.category} onChange={(e) => setDraft({ ...draft, category: e.target.value as Category })}>
                  <option value="colaborador">Colaborador</option>
                  <option value="empresa">Empresa</option>
                </select>
              </label>
              <label>Validade padrão (meses)
                <input type="number" min={1} max={240} placeholder="em branco = manual" value={draft.validity_months} onChange={(e) => setDraft({ ...draft, validity_months: e.target.value })} />
              </label>
            </div>
            <label>Descrição / observação<textarea rows={2} value={draft.description} onChange={(e) => setDraft({ ...draft, description: e.target.value })} /></label>
            <ErrorNote message={error} />
            <div className="form-actions">
              {draft.id && <button type="button" className="btn btn-ghost danger push-left" onClick={() => remove(draft.id!)}>Excluir</button>}
              <button type="button" className="btn btn-ghost" onClick={() => setDraft(null)}>Cancelar</button>
              <button className="btn btn-primary">Salvar</button>
            </div>
          </form>
        </Modal>
      )}
    </>
  );
}
