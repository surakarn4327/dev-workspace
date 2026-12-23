import { describe, expect, it } from 'vitest';
import type { Trade } from './types.ts';
import { Crowd, findPath } from './agents.ts';
import { BUILDINGS } from './catalog.ts';
import { buildingAt, newGame, placeByPresident, roadsBeside, tileAt } from './city.ts';
import { groupStats, ledger, stageOf } from './ledger.ts';
import { morningPaper } from './paper.ts';
import { parseState } from './save.ts';
import { addTrade, catchUp, checkIn, collectTax, togglePolicy } from './sim.ts';
import { HOUR } from './util.ts';

const start = new Date(2026, 11, 21, 9).getTime(); // a Monday
const game = () => newGame({ countryName: 'ทดสอบ', startBalance: 1000, currency: 'USC', now: start, seed: 7 });
let n = 0;
const trade = (pnl: number, more: Partial<Trade> = {}): Trade =>
  ({ id: `t${++n}`, at: `2026-12-21T10:${String(n % 60).padStart(2, '0')}`, pnl, entry: 'bb', pair: 'XAUUSD', session: 'asia', hasImage: false, ...more });

describe('ledger', () => {
  it('keeps the city normal through many small losses and strains it later', () => {
    const s = game();
    for (let i = 0; i < 7; i++) s.trades.push(trade(-10, { at: `2026-12-21T10:0${i}` }));
    expect(ledger(s)).toMatchObject({ balance: 930, stage: 'normal', losingStreak: 7, worstStreak: 7 });
    expect([0.1, 0.2, 0.35, 0.5].map(stageOf)).toEqual(['normal', 'strained', 'crisis', 'bankrupt']);
  });

  it('does not count deposits and withdrawals as results', () => {
    const s = game();
    s.flows.push({ id: 'f', at: '2026-12-21T09:30', amount: -600 });
    expect(ledger(s)).toMatchObject({ balance: 400, drawdown: 0, index: 1 });
  });

  it('orders by trade time, not by entry order', () => {
    const s = game();
    s.trades.push(trade(-500, { at: '2026-12-21T12:00' }), trade(1000, { at: '2026-12-21T08:00' }));
    expect(ledger(s).drawdown).toBeCloseTo(0.25);
  });

  it('groups statistics and leaves break-even out of the win rate', () => {
    const rows = groupStats([trade(30), trade(-10), trade(0), trade(-5, { entry: 'ob' })], (t) => t.entry ?? '');
    expect(rows[0]).toMatchObject({ key: 'bb', count: 3, winRate: 0.5, total: 20 });
    expect(rows[1]).toMatchObject({ key: 'ob', total: -5 });
  });
});

describe('daily report', () => {
  it('gives the same trust for no trade, one trade or many', () => {
    const a = game();
    const b = game();
    checkIn(a, 'none', new Date(start));
    for (let i = 0; i < 5; i++) addTrade(b, trade(-1), new Date(start));
    expect(a.trust).toBe(54);
    expect(b.trust).toBe(54);
  });

  it('costs trust when silent on weekdays but not over the weekend', () => {
    const s = game();
    catchUp(s, start + 5 * 24 * HOUR); // Mon..Fri silent
    const friday = s.trust;
    expect(friday).toBe(50 - 4 * 3);
    catchUp(s, start + 6.9 * 24 * HOUR);
    expect(s.trust).toBe(friday);
  });
});

describe('city', () => {
  it('starts with a connected town and no overlapping buildings', () => {
    const s = game();
    const seen = new Set<string>();
    for (const b of s.buildings) {
      const size = BUILDINGS[b.kind].size;
      const door = roadsBeside(s, b.x, b.y, size)[0];
      expect(door && findPath(s, [11, 11], [door]), b.name).toBeTruthy();
      for (let i = 0; i < size; i++) for (let j = 0; j < size; j++) {
        const k = `${b.x + i},${b.y + j}`;
        expect(seen.has(k)).toBe(false);
        expect(tileAt(s, b.x + i, b.y + j)).toBe('g');
        seen.add(k);
      }
    }
    expect(s.citizens.filter((c) => c.role)).toHaveLength(5);
  });

  it('refuses bad lots and short budgets', () => {
    const s = game();
    expect(placeByPresident(s, 'park', 11, 11, start)).toMatch('ถนน');
    expect(placeByPresident(s, 'park', 0, 0, start)).toMatch('ติดถนน');
    s.budget = 10;
    expect(placeByPresident(s, 'park', 10, 14, start)).toMatch('งบ');
    s.budget = 500;
    expect(placeByPresident(s, 'park', 10, 14, start)).toBeNull();
    expect(buildingAt(s, 10, 14)?.kind).toBe('park');
    expect(s.budget).toBe(380);
  });

  it('swaps opposite policies and keeps to the limit', () => {
    const s = game();
    togglePolicy(s, 'lowtax', start);
    togglePolicy(s, 'hightax', start);
    expect(s.policies).toEqual(['hightax']);
    togglePolicy(s, 'freebus', start);
    expect(togglePolicy(s, 'cleancity', start)).toBeTruthy();
    expect(togglePolicy(game(), 'freeschool', start)).toMatch('โรงเรียน');
  });

  it('grows while doing well and shrinks in a crisis, with sane numbers', () => {
    const good = game();
    const bad = game();
    addTrade(good, trade(300), new Date(start));
    addTrade(bad, trade(-420), new Date(start));
    for (const s of [good, bad]) {
      for (let day = 1; day <= 30; day++) {
        catchUp(s, start + day * 24 * HOUR);
        checkIn(s, 'none', new Date(start + day * 24 * HOUR));
      }
      expect(collectTax(s)).toBeGreaterThan(0);
      expect(s.citizens.every((c) => Number.isFinite(c.money) && c.happiness >= 0 && c.happiness <= 100)).toBe(true);
    }
    expect(good.citizens.length).toBeGreaterThan(20);
    expect(bad.citizens.length).toBeLessThan(good.citizens.length);
    expect(good.buildings.length).toBeGreaterThan(game().buildings.length);
  });

  it('lets citizens live a whole day without getting stuck', () => {
    const s = game();
    let seed = 3;
    const crowd = new Crowd(s, () => (seed = (seed * 16807) % 2147483647) / 2147483647);
    crowd.sync();
    const acts = new Set<string>();
    for (let h = 0; h < 24; h++) {
      for (let i = 0; i < 600; i++) crowd.update(0.2, new Date(2026, 11, 21, h));
      for (const a of crowd.agents.values()) {
        acts.add(a.act);
        expect(tileAt(s, Math.round(a.x), Math.round(a.y))).toBe('r');
      }
    }
    for (const act of ['sleep', 'work', 'eat', 'ride']) expect(acts).toContain(act);
  });
});

it('prints one steady paper a day and survives a save round trip', () => {
  const s = game();
  const paper = morningPaper(s, new Date(start));
  expect(paper).toEqual(morningPaper(s, new Date(start)));
  expect(paper.headline).toBeTruthy();
  expect(parseState(JSON.parse(JSON.stringify(s)))).toEqual(s);
  expect(parseState({ version: 1 })).toBeNull();
});
