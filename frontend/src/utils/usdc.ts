/** Formatação do USDC e das moedas locais. Não usa Intl "currency" porque "USDC" não é um código ISO válido. */
import type { User } from "../api/types";

export function fmtNum(v: string | number, digits = 2): string {
  const n = Number(v);
  if (!Number.isFinite(n)) return String(v);
  return new Intl.NumberFormat("pt-PT", { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(n);
}
export const fmtUsdc = (v: string | number): string => `${fmtNum(v)} USDC`;
export const fmtLocal = (v: string | number, code: string): string => `${fmtNum(v)} ${code}`;

const SYMBOLS: Record<string, string> = { AOA: "Kz", MZN: "MT", BRL: "R$", EUR: "€", CVE: "$", USD: "US$", ZAR: "R" };
export const currencySymbol = (code: string): string => SYMBOLS[code] ?? code;

/** Moeda em que o utilizador vê os valores: a escolhida no perfil ou a do país de residência. */
export const displayCurrencyOf = (u: User | null): string => u?.display_currency || u?.local_currency || "";

export function newKey(): string { return crypto.randomUUID(); }

const STATUS: Record<string, string> = {
  OPEN: "À procura de parceiro", ASSIGNED: "Aceite", PAID: "Pago, a aguardar confirmação", COMPLETED: "Concluída",
  CANCELLED: "Cancelada", EXPIRED: "Expirada", DISPUTED: "Em disputa", APPLIED: "Candidatura em análise",
  ACTIVE: "Ativo", REJECTED: "Rejeitado", SUSPENDED: "Suspenso",
};
export const statusText = (s: string): string => STATUS[s] ?? s;
export const TERMINAL = ["COMPLETED", "CANCELLED", "EXPIRED"];

/** Converte linhas "Chave: valor" num objeto (dados de pagamento). */
export function parseDetails(text: string): Record<string, string> {
  const out: Record<string, string> = {};
  text.split("\n").map((l) => l.trim()).filter(Boolean).forEach((line, i) => {
    const idx = line.indexOf(":");
    if (idx > 0) out[line.slice(0, idx).trim()] = line.slice(idx + 1).trim();
    else out[`linha ${i + 1}`] = line;
  });
  return out;
}
