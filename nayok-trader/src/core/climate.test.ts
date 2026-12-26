import { describe, expect, it } from 'vitest';
import { climate, workingDays } from './climate.ts';
import type { Trade } from './types.ts';

type Book = Parameters<typeof climate>[0];
const TODAY = '2026-12-25';
const book = (over: Partial<Book> = {}): Book => ({ startBalance: 1000, trades: [], flows: [], checkins: {}, ...over });

/** Trades from a list of gains or losses as a share of the balance at that moment. */
function log(shares: readonly number[]): Trade[] {
  let balance = 1000;
  return shares.map((x, i) => {
    const pnl = balance * x;
    balance += pnl;
    return { id: `t${i}`, at: `2026-01-01T${String(i).padStart(6, '0')}`, pnl, entry: null, pair: 'XAUUSD', session: 'asia', hasImage: false };
  });
}
function rng(seed: number): () => number {
  let q = seed;
  return () => (q = (q * 16807) % 2147483647) / 2147483647;
}
const system = (n: number, winRate: number, reward: number, risk: number, seed: number): number[] => {
  const r = rng(seed);
  return Array.from({ length: n }, () => (r() < winRate ? risk * reward : -risk));
};
const at = (shares: readonly number[]) => climate(book({ trades: log(shares) }), TODAY);

describe('drought learns the portfolio', () => {
  it('starts green', () => {
    expect(at([])).toMatchObject({ drought: 0, rain: 0, protest: null, rumour: null, broke: false });
  });
  it('treats the same fall as milder for a system that often falls and recovers', () => {
    const deep = system(4000, 0.01, 150, 0.005, 11), shallow = system(400, 0.6, 1.5, 0.005, 5);
    expect(at(deep).usualFall).toBeGreaterThan(2 * at(shallow).usualFall);
    const fall = Array<number>(20).fill(-0.005);
    // Bring both to a new best first, so only the habit differs.
    expect(at([...deep, 20, ...fall]).drought).toBeLessThan(at([...shallow, 20, ...fall]).drought);
  });
  it('gets drier with every loss and never says a half-empty vault is fine', () => {
    let last = 0;
    for (let n = 10; n <= 200; n += 10) {
      const { drought } = at(Array<number>(n).fill(-0.005));
      expect(drought).toBeGreaterThan(last);
      last = drought;
    }
    expect(last).toBeGreaterThan(0.63);
  });
  it('rains when a big win lands and celebrates a new best', () => {
    const c = at([...Array<number>(80).fill(-0.005), 0.75]);
    expect(c).toMatchObject({ drought: 0, festival: true });
    expect(c.rain).toBeGreaterThan(0.4);
  });
  it('ignores deposits and withdrawals', () => {
    const flows = [{ id: 'f', at: '2026-06-01T00:00', amount: -700 }] as Book['flows'];
    expect(climate(book({ flows }), TODAY).drought).toBe(0);
  });
  it('is broke only when the money is gone', () => {
    expect(at([-0.6]).broke).toBe(false);
    expect(at([-1]).broke).toBe(true);
  });
});

describe('protest', () => {
  it('never blames a 1% win-rate system for its long losing runs', () => {
    for (let seed = 1; seed <= 20; seed++) {
      const all = system(600, 0.01, 150, 0.005, seed);
      for (let n = 50; n <= 600; n += 50) expect(at(all.slice(0, n)).protest).toBeNull();
    }
  });
  it('accepts uneven stops as a habit', () => {
    const r = rng(3), uneven = Array.from({ length: 60 }, () => -(0.004 + r() * 0.008));
    for (let n = 11; n <= 60; n++) expect(at(uneven.slice(0, n)).protest).toBeNull();
  });
  it('erupts at one oversized loss, then calms down', () => {
    const calm = Array<number>(15).fill(-0.005);
    const c = at([...calm, -0.05]);
    expect(c.protest?.tradeId).toBe('t15');
    expect(c.protest?.times).toBeCloseTo(10);
    expect(at([...calm, -0.05, -0.005, -0.005]).protest).not.toBeNull();
    expect(at([...calm, -0.05, -0.005, -0.005, -0.005]).protest).toBeNull();
  });
  it('does not judge before it knows the player', () => {
    expect(at([-0.005, -0.005, -0.05]).protest).toBeNull();
  });
});

describe('rumour', () => {
  const reported = (...days: string[]) => Object.fromEntries(days.map((d) => [d, 'none' as const]));
  it('does not count weekends', () => {
    expect(workingDays('2026-12-18', '2026-12-21')).toBe(1);
    const daily = reported('2026-12-14', '2026-12-15', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-24', '2026-12-25');
    expect(climate(book({ checkins: daily }), '2026-12-28').rumour).toBeNull();
    expect(climate(book({ checkins: daily }), '2026-12-30').rumour).toBe(3);
  });
  it('is patient with someone who reports weekly', () => {
    const weekly = reported('2026-11-13', '2026-11-20', '2026-11-27', '2026-12-04', '2026-12-11', '2026-12-18');
    expect(climate(book({ checkins: weekly }), '2026-12-28').rumour).toBeNull();
  });
});
