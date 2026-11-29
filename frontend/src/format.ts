import type { Status } from "./types";

export const STATUS_LABEL: Record<Status, string> = { vencido: "Vencido", vencendo: "Vencendo", em_dia: "Em dia" };

export function formatDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  const [y, m, d] = iso.slice(0, 10).split("-");
  return `${d}/${m}/${y}`;
}

export function formatDateTime(iso: string): string {
  return new Date(iso).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });
}

export function describeDays(days: number): string {
  if (days < 0) return days === -1 ? "venceu ontem" : `venceu há ${-days} dias`;
  if (days === 0) return "vence hoje";
  if (days === 1) return "vence amanhã";
  return `faltam ${days} dias`;
}

export function plural(n: number, one: string, many: string): string {
  return `${n} ${n === 1 ? one : many}`;
}
