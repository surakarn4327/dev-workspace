import type { GameState, Session, Trade } from './types.ts';

/** How far trading has fallen from its best: ≤10% normal, then strained, ≥35% crisis, ≥50% bankrupt. */
export type Stage = 'normal' | 'strained' | 'crisis' | 'bankrupt';

export function stageOf(drawdown: number): Stage {
  // Rounding keeps an exact 10% fall from landing on the wrong side.
  const d = Math.round(drawdown * 1e6) / 1e6;
  return d <= 0.1 ? 'normal' : d < 0.35 ? 'strained' : d < 0.5 ? 'crisis' : 'bankrupt';
}

function prosperityOf(drawdown: number, peak: number): number {
  const top = Math.min(95, 60 + 40 * Math.log(peak));
  const curve = [[0, top], [0.1, top - 5], [0.2, 40], [0.35, 18], [0.5, 5]] as const;
  for (let i = 1; i < curve.length; i++) {
    const [x0, y0] = curve[i - 1]!;
    const [x1, y1] = curve[i]!;
    if (drawdown <= x1) return y0 + ((y1 - y0) * (drawdown - x0)) / (x1 - x0);
  }
  return 5;
}

export interface Ledger {
  /** Real account balance = the city's vault. */
  balance: number;
  /** Growth from trading only (1 = start). Deposits and withdrawals do not move it. */
  index: number;
  /** Fall from the best index so far, 0..1. */
  drawdown: number;
  /** 0..100, how well the city economy is doing. A fresh start is 60. */
  prosperity: number;
  stage: Stage;
  /** Longest run of losing trades and deepest fall, for the statistics page. */
  worstStreak: number;
  losingStreak: number;
  maxDrawdown: number;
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
  let maxDrawdown = 0;
  let losingStreak = 0;
  let worstStreak = 0;
  for (const r of rows) {
    if (r.trade && balance > 0) {
      index *= Math.max(0, 1 + r.amount / balance);
      peak = Math.max(peak, index);
      maxDrawdown = Math.max(maxDrawdown, 1 - index / peak);
    }
    if (r.trade && r.amount !== 0) losingStreak = r.amount < 0 ? losingStreak + 1 : 0;
    worstStreak = Math.max(worstStreak, losingStreak);
    balance += r.amount;
  }
  const drawdown = 1 - index / peak;
  return {
    balance, index, drawdown, maxDrawdown, losingStreak, worstStreak,
    stage: stageOf(drawdown), prosperity: prosperityOf(drawdown, peak),
  };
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
