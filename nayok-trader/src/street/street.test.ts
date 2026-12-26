import { describe, expect, it } from 'vitest';
import { clampView, project, SCENE_H, SCENE_W, toScene, toScreen, zoomAt } from './iso.ts';
import { Street } from './street.ts';
import { PROPS, propAlpha } from './draw.ts';
import { Deck, PEOPLE } from './talk.ts';
import art from './art.json';

const run = (s: Street, seconds: number, each?: () => void): void => {
  for (let i = 0; i < seconds * 30; i++) { s.update(1 / 30); each?.(); }
};

describe('camera', () => {
  it('looks at the centre of the picture', () => {
    const p = project(5.4, -4.6, 4.387);
    expect([p.x, p.y]).toEqual([SCENE_W / 2, SCENE_H / 2]);
  });
  it('never shows outside the picture', () => {
    for (const [w, h] of [[390, 844], [1920, 1080], [3000, 500]] as const) {
      for (const v of [{ x: -999, y: 9999, zoom: 0.01 }, { x: 9999, y: -5, zoom: 5 }]) {
        const c = clampView(v, w, h), a = toScene({ x: 0, y: 0 }, c, w, h), b = toScene({ x: w, y: h }, c, w, h);
        expect(Math.min(a.x, a.y)).toBeGreaterThanOrEqual(-1e-6);
        expect(b.x).toBeLessThanOrEqual(SCENE_W + 1e-6);
        expect(b.y).toBeLessThanOrEqual(SCENE_H + 1e-6);
      }
    }
  });
  it('keeps the point under the finger while zooming', () => {
    const v = { x: 1800, y: 1100, zoom: 0.6 }, at = { x: 500, y: 300 }, p = toScene(at, v, 1000, 700);
    const q = toScreen(p, zoomAt(v, 1.3, at, 1000, 700), 1000, 700);
    expect(q.x).toBeCloseTo(at.x);
    expect(q.y).toBeCloseTo(at.y);
  });
});

describe('street', () => {
  it('only asks for frames that exist and keeps running for ten minutes', () => {
    const s = new Street();
    let trips = 0, was = '';
    run(s, 600, () => {
      for (const q of [...s.sprites(), ...s.vehicleSprites()]) {
        expect(q.frame).toBeGreaterThanOrEqual(0);
        expect(q.frame).toBeLessThan(art.sheets[q.sheet].n);
      }
      if (s.win.state !== was) { was = s.win.state; if (was === 'gone') trips++; }
      expect(s.puffs.length).toBeLessThan(200);
      expect(s.vehicles.length).toBeLessThan(6);
    });
    expect(trips).toBeGreaterThan(5);
  });
  it('can tap each person where they are drawn', () => {
    const s = new Street();
    run(s, 0.5);
    for (const id of ['somsri', 'nuat', 'win'] as const) {
      const head = s.headOf({ kind: 'person', id })!;
      expect(s.hit({ x: head.x, y: head.y + 60 })).toEqual({ kind: 'person', id });
    }
    expect(s.hit({ x: 5, y: 5 })).toBeNull();
  });
  it('makes people stop and face the visitor', () => {
    const s = new Street();
    run(s, 0.5);
    s.talking = { kind: 'person', id: 'win' };
    run(s, 2);
    const x = s.win.x;
    expect(s.win.stand).toBe(1);
    run(s, 2);
    expect(s.win.x).toBe(x);
    s.talking = { kind: 'person', id: 'somsri' };
    run(s, 4, () => undefined);
    const held = new Set<number>();
    run(s, 3, () => held.add(s.sprites()[0]!.frame));
    s.talking = null;
    const free = new Set<number>();
    run(s, 3, () => free.add(s.sprites()[0]!.frame));
    expect(held.size).toBeLessThan(8);
    expect(free.size).toBeGreaterThan(50); // this test runs at 30 pictures a second
  });
  it('never skips a pose at 60 pictures a second, whoever is talked to', () => {
    const s = new Street(), who = ['win', 'nuat', 'somsri', null] as const;
    const gap = (a: number, b: number, n: number): number => Math.min(Math.abs(a - b), n - Math.abs(a - b));
    const { looks, sips } = art.nuat;
    let before = s.sprites();
    for (let i = 0; i < 60 * 240; i++) {
      if (i % 170 === 0) { const id = who[(i / 170) % 4]!; s.talking = id ? { kind: 'person', id } : null; }
      s.update(1 / 60);
      const now = s.sprites();
      expect(gap(now[0]!.frame, before[0]!.frame, art.cookPhases.length)).toBeLessThanOrEqual(3);
      const a = now[1]!.frame, b = before[1]!.frame;
      if (a < looks && b < looks) expect(Math.abs(a - b)).toBeLessThanOrEqual(3);
      if (a >= looks && b >= looks && a < looks + sips && b < looks + sips) expect(Math.abs(a - b)).toBeLessThanOrEqual(1);
      const p = now[2], q = before[2];
      // Frames 23 and 47 of the turn are the same standing picture, reached from either side.
      if (p && q && p.sheet === q.sheet) expect(p.sheet === 'win_turn' ? Math.abs((p.frame % 24) - (q.frame % 24)) : gap(p.frame, q.frame, 60)).toBeLessThanOrEqual(2);
      // Walking and turning only ever meet at the shared pose.
      if (p && q && p.sheet !== q.sheet && [p.sheet, q.sheet].includes('win_turn')) {
        const walk = p.sheet === 'win_turn' ? q : p, turn = p.sheet === 'win_turn' ? p : q;
        expect(Math.abs(walk.frame - 18)).toBeLessThanOrEqual(2);
        expect(turn.frame % 24).toBeLessThanOrEqual(2);
      }
      before = now;
    }
  });
});

describe('weather', () => {
  it('dries slowly, stops where the vault says, and rains only on the way back', () => {
    const s = new Street();
    s.droughtGoal = 0.8;
    run(s, 0.5);
    expect(s.drought).toBeLessThan(0.8);
    run(s, 3, () => expect(s.rain).toBe(0));
    expect(s.drought).toBeCloseTo(0.8);
    s.droughtGoal = 0;
    run(s, 1);
    expect(s.rain).toBeGreaterThan(0.9);
    run(s, 8);
    expect(s.drought).toBeCloseTo(0);
    expect(s.rain).toBe(0);
  });
  it('puts the props out one at a time', () => {
    const out = (d: number): number => PROPS.filter((p) => propAlpha(p, d) === 1).length;
    expect([0, 0.4, 0.55, 0.7, 0.8, 1].map(out)).toEqual([0, 1, 2, 3, 4, 5]);
  });
});

describe('talk', () => {
  it('uses every conversation before repeating', () => {
    for (const p of Object.values(PEOPLE)) {
      const d = new Deck(p.talks), first = p.talks.map(() => d.next());
      expect(new Set(first).size).toBe(p.talks.length);
      expect(d.next()).not.toBe(first.at(-1));
    }
  });
});
