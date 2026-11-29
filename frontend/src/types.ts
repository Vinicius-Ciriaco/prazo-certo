export type Status = "vencido" | "vencendo" | "em_dia";
export type Category = "colaborador" | "empresa";
export type Role = "admin" | "membro";

export interface User { id: number; name: string; email: string; role: Role }
export interface Org { id: number; name: string; cnpj: string | null; alert_emails: string[]; alert_days: number[] }
export interface Session { user: User; org: Org }

export interface Employee {
  id: number; name: string; job_title: string | null; sector: string | null; email: string | null; active: boolean;
  total_docs: number; expired_docs: number; expiring_docs: number;
}

export interface DocType {
  id: number; name: string; category: Category; validity_months: number | null; description: string | null; in_use: number;
}

export interface Doc {
  id: number;
  type: { id: number; name: string; category: Category };
  employee: { id: number; name: string } | null;
  issue_date: string | null; expiry_date: string; days_left: number; status: Status;
  notes: string | null; has_file: boolean; file_name: string | null; archived: boolean; created_at: string;
}

export interface Dashboard {
  today: string; warning_days: number;
  totals: { total: number; vencido: number; vencendo: number; em_dia: number };
  upcoming: Doc[];
  by_type: { type_id: number; name: string; vencido: number; vencendo: number; em_dia: number }[];
  employees_total: number; employees_irregular: number;
}

export interface AlertLog {
  id: number; document_id: number; document_label: string; threshold_days: number; days_left: number;
  recipients: string; status: string; detail: string | null; sent_at: string;
}

export interface AlertRun { organizations: number; documents_alerted: number; emails: number; mode: "smtp" | "simulado"; errors: string[] }
