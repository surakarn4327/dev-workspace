import type { GameState } from './types.ts';

/**
 * The vault is the weather, the player's conduct is politics.
 * Losing the way you always lose only brings drought. People protest when a loss is far
 * bigger than your own normal, and gossip when you go quiet for longer than you usually do.
 * Every yardstick comes from the logged trades, so there is nothing to set up.
 */
export interface Climate {
  /** 0 = green, 1 = bone dry. */
  drought: number;
  /** How much of the drought the latest trade washed away, 0..1. */
  rain: number;
  /** The latest trade set a new best: time for a festival. */
  festival: boolean;
  /** How deep this portfolio usually sinks before it recovers, 0..1. */
  usualFall: number;
  /** A recent loss that broke the player's own habit, and how many times the normal size it was. */
  protest: { tradeId: string; times: number } | null;
  /** Working days since the last report, once that is longer than usual. */
  rumour: number | null;
  /** The money is gone. */
  broke: boolean;
}

type Book = Pick<GameState, 'startBalance' | 'trades' | 'flows' | 'checkins'>;

// Before there is any history the city assumes an average trader; real recoveries soon outweigh this.
const PRIOR_FALL = 0.25;
const PRIOR_WEIGHT = 2;
const LOSSES_TO_JUDGE = 10;
const RECENT_LOSSES = 30;
const PROTEST_TRADES = 3;
const GAPS_TO_JUDGE = 5;
const QUIET_AT_FIRST = 3;

const median = (list: readonly number[]): number => {
  const s = [...list].sort((a, b) => a - b), m = s.length >> 1;
  return s.length % 2 ? s[m]! : (s[m - 1]! + s[m]!) / 2;
};

/** Largest value that still counts as this person's normal: wide habits get a wide limit. */
function habitLimit(list: readonly number[]): number {
  const mid = median(list);
  return mid + Math.max(mid, 4.4 * median(list.map((x) => Math.abs(x - mid))));
}

/** Monday to Friday days after `from`, up to and including `to` (`YYYY-MM-DD`). Markets close at weekends. */
export function workingDays(from: string, to: string): number {
  const end = Date.parse(`${to}T00:00Z`);
  let n = 0;
  for (let d = Date.parse(`${from}T00:00Z`) + 864e5; d <= end; d += 864e5) if (new Date(d).getUTCDay() % 6) n++;
  return n;
}

export function climate(s: Book, today: string): Climate {
  const rows = [
    ...s.trades.map((t) => ({ at: t.at, amount: t.pnl, id: t.id })),
    ...s.flows.map((f) => ({ at: f.at, amount: f.amount, id: null })),
  ].sort((a, b) => (a.at < b.at ? -1 : a.at > b.at ? 1 : 0));

  let balance = s.startBalance, index = 1, peak = 1, deepest = 0, falls = 0, fallSum = 0;
  let drought = 0, rain = 0, festival = false, protest: Climate['protest'] = null, protestAge = 0;
  const losses: number[] = [];
  const usual = (): number => (PRIOR_FALL * PRIOR_WEIGHT + fallSum) / (PRIOR_WEIGHT + falls);

  for (const r of rows) {
    if (r.id !== null && balance > 0) {
      const share = r.amount / balance, before = drought;
      index *= Math.max(0, 1 + share);
      festival = index > peak;
      if (festival) {
        if (deepest > 0) { falls++; fallSum += deepest; deepest = 0; }
        peak = index;
      }
      const fall = 1 - index / peak;
      deepest = Math.max(deepest, fall);
      drought = Math.max(fall, fall / (fall + usual()));
      rain = share > 0 ? Math.max(0, before - drought) : 0;

      if (protest && ++protestAge >= PROTEST_TRADES) protest = null;
      if (share < 0) {
        const recent = losses.slice(-RECENT_LOSSES);
        if (recent.length >= LOSSES_TO_JUDGE && -share > habitLimit(recent)) {
          protest = { tradeId: r.id, times: -share / median(recent) };
          protestAge = 0;
        }
        losses.push(-share);
      }
    }
    balance += r.amount;
  }

  const days = Object.keys(s.checkins).filter((d) => d <= today).sort();
  const gaps = days.slice(1).map((d, i) => workingDays(days[i]!, d)).filter((g) => g > 0);
  const quiet = days.length ? workingDays(days.at(-1)!, today) : 0;
  const patience = gaps.length >= GAPS_TO_JUDGE ? habitLimit(gaps) : QUIET_AT_FIRST;

  return { drought, rain, festival, usualFall: usual(), protest, rumour: quiet > patience ? quiet : null, broke: balance <= 0 };
}
