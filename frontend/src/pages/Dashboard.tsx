import { Link } from "react-router-dom";
import { DaysLeft, Empty, ErrorNote, Loading, PageHeader, StatusBadge } from "../components/ui";
import { formatDate, plural } from "../format";
import { useFetch } from "../hooks";
import type { Dashboard as DashboardData } from "../types";

export default function Dashboard() {
  const { data, error, loading } = useFetch<DashboardData>("/api/dashboard");
  if (loading && !data) return <Loading />;
  if (error || !data) return <ErrorNote message={error ?? "Falha ao carregar."} />;
  const { totals } = data;

  if (totals.total === 0) {
    return (
      <>
        <PageHeader title="Painel" />
        <div className="card onboarding">
          <h2>Vamos começar</h2>
          <ol>
            <li><Link to="/colaboradores">Cadastre ou importe os colaboradores</Link> (CSV com nome, cargo e setor).</li>
            <li><Link to="/tipos">Revise os tipos de documento</Link>: já deixamos ASO, NRs, CNH, alvará, AVCB e outros prontos.</li>
            <li><Link to="/documentos">Cadastre os documentos</Link> com a data de validade e o arquivo.</li>
            <li><Link to="/configuracoes">Confira quem recebe os alertas</Link> por e-mail.</li>
          </ol>
        </div>
      </>
    );
  }

  const pct = (n: number) => (totals.total ? Math.round((n / totals.total) * 100) : 0);

  return (
    <>
      <PageHeader title="Painel" subtitle={`Situação em ${formatDate(data.today)}`} />
      <div className="kpis">
        <Link to="/documentos?status=vencido" className="kpi kpi-vencido">
          <span className="kpi-label">Vencidos</span>
          <b>{totals.vencido}</b>
          <span className="kpi-foot">{totals.vencido ? "exigem ação imediata" : "nenhum, ótimo!"}</span>
        </Link>
        <Link to="/documentos?status=vencendo" className="kpi kpi-vencendo">
          <span className="kpi-label">Vencendo em até {data.warning_days} dias</span>
          <b>{totals.vencendo}</b>
          <span className="kpi-foot">programe a renovação</span>
        </Link>
        <Link to="/documentos?status=em_dia" className="kpi kpi-em_dia">
          <span className="kpi-label">Em dia</span>
          <b>{totals.em_dia}</b>
          <span className="kpi-foot">{pct(totals.em_dia)}% do total de {totals.total}</span>
        </Link>
        <Link to="/colaboradores" className="kpi">
          <span className="kpi-label">Colaboradores irregulares</span>
          <b>{data.employees_irregular}<small> / {data.employees_total}</small></b>
          <span className="kpi-foot">com algum documento vencido</span>
        </Link>
      </div>

      <div className="health" aria-label="Distribuição por situação">
        <div className="health-bar">
          <span className="seg seg-vencido" style={{ width: `${pct(totals.vencido)}%` }} />
          <span className="seg seg-vencendo" style={{ width: `${pct(totals.vencendo)}%` }} />
          <span className="seg seg-em_dia" style={{ width: `${pct(totals.em_dia)}%` }} />
        </div>
      </div>

      <div className="grid-2">
        <section className="card">
          <h2>Atenção agora</h2>
          {data.upcoming.length === 0 ? (
            <Empty title="Tudo em dia">Nenhum documento vence nos próximos {data.warning_days} dias.</Empty>
          ) : (
            <ul className="attention">
              {data.upcoming.map((d) => (
                <li key={d.id}>
                  <div>
                    <strong>{d.type.name}</strong>
                    <div className="muted small">{d.employee ? d.employee.name : "Documento da empresa"} · validade {formatDate(d.expiry_date)}</div>
                  </div>
                  <div className="attention-right">
                    <StatusBadge status={d.status} />
                    <DaysLeft days={d.days_left} status={d.status} />
                  </div>
                </li>
              ))}
            </ul>
          )}
          <Link to="/documentos" className="link-more">Ver todos os documentos →</Link>
        </section>

        <section className="card">
          <h2>Por tipo de documento</h2>
          <table className="table compact">
            <thead><tr><th>Tipo</th><th className="num">Vencidos</th><th className="num">Vencendo</th><th className="num">Em dia</th></tr></thead>
            <tbody>
              {data.by_type.map((t) => (
                <tr key={t.type_id}>
                  <td><Link to={`/documentos?type_id=${t.type_id}`}>{t.name}</Link></td>
                  <td className={`num ${t.vencido ? "txt-vencido" : "muted"}`}>{t.vencido}</td>
                  <td className={`num ${t.vencendo ? "txt-vencendo" : "muted"}`}>{t.vencendo}</td>
                  <td className="num">{t.em_dia}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="muted small">{plural(totals.total, "documento ativo", "documentos ativos")} no total.</p>
        </section>
      </div>
    </>
  );
}
