import type { GameState } from './types.ts';

export const HOUR = 3_600_000;

export const clamp = (v: number, lo: number, hi: number): number => Math.min(hi, Math.max(lo, v));

/** Seeded random in [0, 1); advances the seed kept in the save. */
export function rand(s: Pick<GameState, 'seed'>): number {
  s.seed = (s.seed + 0x6d2b79f5) | 0;
  let t = s.seed;
  t = Math.imul(t ^ (t >>> 15), t | 1);
  t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
}

export function pick<T>(s: Pick<GameState, 'seed'>, list: readonly T[]): T {
  return list[Math.floor(rand(s) * list.length)]!;
}

const two = (n: number): string => String(n).padStart(2, '0');

/** Local calendar day, never UTC. */
export function dayKey(d: Date): string {
  return `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())}`;
}

/** Local minute in the format datetime-local inputs use. */
export function minuteKey(d: Date): string {
  return `${dayKey(d)}T${two(d.getHours())}:${two(d.getMinutes())}`;
}

export function pushNews(s: GameState, at: number, text: string): void {
  s.news.unshift({ at, text });
  if (s.news.length > 60) s.news.length = 60;
}
