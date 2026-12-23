import type { GameState, Session, Trade } from './types.ts';
import { clamp } from './util.ts';

export interface Ledger {
  /** Real account balance = the city's vault. */
  balance: number;
  /** Growth from trading only (1 = start). Deposits and withdrawals do not move it. */
  index: number;
  /** Fall from the best index so far, 0..1. */
  drawdown: number;
  /** 0..100, how well the city economy is doing. 50 is neutral. */
  prosperity: number;
}

type Book = Pick<GameState, 'startBalance' | 'trades' | 'flows'>;

export function ledger(s: Book): Ledger {
  const rows = [
    ...s.trades.map((t) => ({ at: t.at, amount: t.pnl, trade: true })),
    ...s.flows.map((f) => ({ at: f.at, amount: f.amount, trade: false })),
  ].sort((a, b) => (a.at < b.at ? -1 : a.at > b.at ? 1 : 0));

  let balance = s.startBalance;
  let index = 1;
  let peak = 1;
  for (const r of rows) {
    if (r.trade && balance > 0) {
      index *= Math.max(0, 1 + r.amount / balance);
      peak = Math.max(peak, index);
    }
    balance += r.amount;
  }
  const drawdown = 1 - index / peak;
  const growth = index > 0 ? 80 * Math.log(index) : -100;
  return { balance, index, drawdown, prosperity: clamp(50 + growth - 100 * drawdown, 5, 100) };
}

export interface StatRow {
  key: string;
  count: number;
  wins: number;
  losses: number;
  /** Wins as a share of decided trades (break-even excluded), or null when none. */
  winRate: number | null;
  total: number;
  average: number;
}

/** Below this many trades a row is only a hint. */
export const ENOUGH_TRADES = 20;

export function groupStats(trades: readonly Trade[], keyOf: (t: Trade) => string): StatRow[] {
  const groups = new Map<string, Trade[]>();
  for (const t of trades) {
    const k = keyOf(t);
    const g = groups.get(k);
    if (g) g.push(t);
    else groups.set(k, [t]);
  }
  return [...groups]
    .map(([key, list]) => {
      const wins = list.filter((t) => t.pnl > 0).length;
      const losses = list.filter((t) => t.pnl < 0).length;
      const total = list.reduce((a, t) => a + t.pnl, 0);
      return {
        key, count: list.length, wins, losses, total,
        winRate: wins + losses ? wins / (wins + losses) : null,
        average: total / list.length,
      };
    })
    .sort((a, b) => b.total - a.total);
}

export const SESSION_NAME: Record<Session, string> = {
  asia: 'เอเชีย', london: 'London', newyork: 'New York', other: 'อื่นๆ',
};

/** Rough session for a moment in time, used only as the form's default. */
export function guessSession(d: Date): Session {
  const h = d.getUTCHours();
  if (h < 7) return 'asia';
  if (h < 12) return 'london';
  if (h < 21) return 'newyork';
  return 'other';
}
