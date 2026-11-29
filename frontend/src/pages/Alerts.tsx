import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../auth";
import { DaysLeft, Empty, ErrorNote, Loading, PageHeader, StatusBadge, useToast } from "../components/ui";
import { formatDate, formatDateTime } from "../format";
import { useFetch } from "../hooks";
import type { AlertLog, AlertRun, Doc } from "../types";

const LOG_STATUS: Record<string, string> = { enviado: "Enviado", simulado: "Simulado", erro: "Erro" };

export default function Alerts() {
  const { user, org } = useAuth();
  const toast = useToast();
  const preview = useFetch<Doc[]>("/api/alerts/preview");
  const log = useFetch<AlertLog[]>("/api/alerts/log");
  const health = useFetch<{ email_mode: "smtp" | "simulado"; alert_hour: number }>("/api/health");
  const [running, setRunning] = useState(false);

  async function runNow() {
    setRunning(true);
    try {
      const r = await api.send<AlertRun>("POST", "/api/alerts/run");
      if (r.errors.length) toast(r.errors.join(" "), "error");
      else if (r.emails === 0) toast("Nada novo para avisar agora.");
      else toast(r.mode === "simulado" ? "E-mail gerado em modo simulação (pasta data/outbox)." : "E-mail de alerta enviado.");
      preview.reload();
      log.reload();
    } catch (e) {
      toast((e as Error).message, "error");
    } finally {
      setRunning(false);
    }
  }

  return (
    <>
      <PageHeader
        title="Alertas"
        subtitle={<>Todo dia às {health.data?.alert_hour ?? 7}h o sistema envia um resumo por e-mail para {org?.alert_emails.length ? <b>{org.alert_emails.join(", ")}</b> : <Link to="/configuracoes">ninguém (configure aqui)</Link>}, nos marcos de {org?.alert_days.map((d) => (d === 0 ? "vencimento" : `${d} dias`)).join(", ")}.</>}
        actions={user?.role === "admin" && <button className="btn btn-primary" onClick={runNow} disabled={running}>{running ? "Verificando…" : "Verificar e enviar agora"}</button>}
      />

      {health.data?.email_mode === "simulado" && (
        <div className="callout">
          <strong>Modo simulação.</strong> Nenhum servidor de e-mail está configurado, então os alertas são gravados como arquivos <code>.eml</code> em <code>data/outbox</code> (dá para abrir no Outlook). Para enviar de verdade, configure as variáveis <code>PRAZO_SMTP_*</code> descritas no README.
        </div>
      )}

      <div className="grid-2">
        <section className="card">
          <h2>Próximo e-mail</h2>
          <p className="muted small">Documentos que entrariam no aviso se a rotina rodasse agora. Cada documento é avisado uma vez por marco.</p>
          <ErrorNote message={preview.error} />
          {preview.loading && !preview.data ? <Loading /> : preview.data?.length === 0 ? (
            <Empty title="Nada pendente">Todos os avisos devidos já foram enviados.</Empty>
          ) : (
            <ul className="attention">
              {preview.data?.map((d) => (
                <li key={d.id}>
                  <div>
                    <strong>{d.type.name}</strong>
                    <div className="muted small">{d.employee?.name ?? "Empresa"} · validade {formatDate(d.expiry_date)}</div>
                  </div>
                  <div className="attention-right"><StatusBadge status={d.status} /><DaysLeft days={d.days_left} status={d.status} /></div>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="card">
          <h2>Histórico de avisos</h2>
          <ErrorNote message={log.error} />
          {log.loading && !log.data ? <Loading /> : log.data?.length === 0 ? (
            <Empty title="Nenhum aviso enviado ainda" />
          ) : (
            <table className="table compact">
              <thead><tr><th>Quando</th><th>Documento</th><th>Marco</th><th>Status</th></tr></thead>
              <tbody>
                {log.data?.map((l) => (
                  <tr key={l.id}>
                    <td className="nowrap">{formatDateTime(l.sent_at)}</td>
                    <td>{l.document_label}<div className="muted small">{l.recipients}</div></td>
                    <td className="nowrap">{l.threshold_days === 0 ? "vencimento" : `${l.threshold_days} dias`}</td>
                    <td><span className={`pill pill-${l.status}`}>{LOG_STATUS[l.status] ?? l.status}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>
      </div>
    </>
  );
}
