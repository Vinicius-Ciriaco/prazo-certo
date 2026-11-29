import { useMemo, useState, type FormEvent } from "react";
import { api } from "../api";
import { ErrorNote, Modal } from "../components/ui";
import { formatDate } from "../format";
import type { Doc, DocType, Employee } from "../types";

type Mode = { kind: "create"; employeeId?: number } | { kind: "edit"; doc: Doc } | { kind: "renew"; doc: Doc };

interface Props {
  mode: Mode;
  types: DocType[];
  employees: Employee[];
  onClose: () => void;
  onSaved: (msg: string) => void;
}

function addMonths(iso: string, months: number): string {
  const [y, m, d] = iso.split("-").map(Number);
  const target = new Date(y, m - 1 + months, 1);
  const last = new Date(target.getFullYear(), target.getMonth() + 1, 0).getDate();
  target.setDate(Math.min(d, last));
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${target.getFullYear()}-${pad(target.getMonth() + 1)}-${pad(target.getDate())}`;
}

export default function DocumentForm({ mode, types, employees, onClose, onSaved }: Props) {
  const doc = mode.kind === "create" ? null : mode.doc;
  const [typeId, setTypeId] = useState<number | "">(doc?.type.id ?? "");
  const [employeeId, setEmployeeId] = useState<number | "">(mode.kind === "create" ? mode.employeeId ?? "" : doc?.employee?.id ?? "");
  const [issue, setIssue] = useState(mode.kind === "edit" ? doc?.issue_date ?? "" : "");
  const [expiry, setExpiry] = useState(mode.kind === "edit" ? doc?.expiry_date ?? "" : "");
  const [notes, setNotes] = useState(mode.kind === "edit" ? doc?.notes ?? "" : "");
  const [file, setFile] = useState<File | null>(null);
  const [removeFile, setRemoveFile] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const type = useMemo(() => types.find((t) => t.id === (doc?.type.id ?? typeId)), [types, typeId, doc]);
  const suggested = type?.validity_months && issue ? addMonths(issue, type.validity_months) : null;
  const activeEmployees = employees.filter((e) => e.active);

  const title = mode.kind === "create" ? "Novo documento" : mode.kind === "edit" ? "Editar documento" : "Registrar renovação";

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    const fd = new FormData();
    if (issue) fd.set("issue_date", issue);
    if (expiry) fd.set("expiry_date", expiry);
    if (notes) fd.set("notes", notes);
    if (file) fd.set("file", file);
    try {
      if (mode.kind === "create") {
        fd.set("type_id", String(typeId));
        if (type?.category === "colaborador" && employeeId) fd.set("employee_id", String(employeeId));
        await api.send("POST", "/api/documents", fd);
        onSaved("Documento cadastrado.");
      } else if (mode.kind === "edit") {
        if (removeFile) fd.set("remove_file", "true");
        await api.send("PUT", `/api/documents/${mode.doc.id}`, fd);
        onSaved("Documento atualizado.");
      } else {
        await api.send("POST", `/api/documents/${mode.doc.id}/renew`, fd);
        onSaved("Renovação registrada. O documento anterior foi para o histórico.");
      }
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal title={title} onClose={onClose}>
      <form onSubmit={submit} className="form">
        {doc && (
          <div className="form-context">
            <strong>{doc.type.name}</strong> · {doc.employee ? doc.employee.name : "Empresa"}
            {mode.kind === "renew" && <div className="muted small">Validade atual: {formatDate(doc.expiry_date)}</div>}
          </div>
        )}

        {mode.kind === "create" && (
          <>
            <label>Tipo de documento
              <select required value={typeId} onChange={(e) => setTypeId(e.target.value ? Number(e.target.value) : "")}>
                <option value="">Selecione…</option>
                <optgroup label="Do colaborador">
                  {types.filter((t) => t.category === "colaborador").map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
                </optgroup>
                <optgroup label="Da empresa">
                  {types.filter((t) => t.category === "empresa").map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
                </optgroup>
              </select>
            </label>
            {type?.category === "colaborador" && (
              <label>Colaborador
                <select required value={employeeId} onChange={(e) => setEmployeeId(e.target.value ? Number(e.target.value) : "")}>
                  <option value="">Selecione…</option>
                  {activeEmployees.map((e) => <option key={e.id} value={e.id}>{e.name}{e.sector ? ` · ${e.sector}` : ""}</option>)}
                </select>
                {activeEmployees.length === 0 && <span className="hint warn">Cadastre um colaborador primeiro.</span>}
              </label>
            )}
          </>
        )}

        <div className="row">
          <label>Emissão / realização
            <input type="date" value={issue} onChange={(e) => setIssue(e.target.value)} />
          </label>
          <label>Validade
            <input type="date" value={expiry} onChange={(e) => setExpiry(e.target.value)} required={!type?.validity_months} />
          </label>
        </div>
        {type?.validity_months ? (
          <p className="hint">
            {type.name} vale {type.validity_months} meses.{" "}
            {suggested && !expiry ? <>Se deixar a validade em branco, usaremos <b>{formatDate(suggested)}</b>.</> : "Deixe a validade em branco para calcular pela emissão."}
          </p>
        ) : type ? <p className="hint">Este tipo não tem validade padrão: informe a data impressa no documento.</p> : null}

        <label>Arquivo (PDF, PNG ou JPG, até 10 MB)
          <input type="file" accept=".pdf,.png,.jpg,.jpeg" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
        </label>
        {mode.kind === "edit" && doc?.has_file && !file && (
          <label className="check">
            <input type="checkbox" checked={removeFile} onChange={(e) => setRemoveFile(e.target.checked)} />
            Remover o arquivo atual ({doc.file_name})
          </label>
        )}

        <label>Observações
          <textarea rows={2} value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="Ex.: clínica, instrutor, número do protocolo…" />
        </label>

        <ErrorNote message={error} />
        <div className="form-actions">
          <button type="button" className="btn btn-ghost" onClick={onClose}>Cancelar</button>
          <button className="btn btn-primary" disabled={busy}>{busy ? "Salvando…" : "Salvar"}</button>
        </div>
      </form>
    </Modal>
  );
}

export type { Mode as DocumentFormMode };
