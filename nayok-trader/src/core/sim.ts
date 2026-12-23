import type { Citizen, GameState, PolicyId, Trade } from './types.ts';
import { BUILDINGS, MAX_POLICIES, POLICIES } from './catalog.ts';
import { addBuilding, addCitizen, fillJobs, freeHome, randomLot } from './city.ts';
import { ledger } from './ledger.ts';
import { HOUR, clamp, dayKey, pick, pushNews, rand } from './util.ts';

/** Longest absence that is simulated hour by hour. */
const MAX_CATCH_UP = 24 * 60;
const TAX_CAP_HOURS = 72;

export const noodlePrice = (prosperity: number): number => Math.round(30 - 0.15 * prosperity);

export const averageHappiness = (s: GameState): number =>
  s.citizens.length ? s.citizens.reduce((a, c) => a + c.happiness, 0) / s.citizens.length : 0;

const policyTotal = (s: GameState): { tax: number; joy: number } =>
  s.policies.reduce((a, p) => ({ tax: a.tax * POLICIES[p].tax, joy: a.joy + POLICIES[p].joy }), { tax: 1, joy: 0 });

/** Tax the city yields in one hour. */
export function taxPerHour(s: GameState): number {
  const workers = s.citizens.filter((c) => c.job !== null).length;
  const economy = 0.6 + ledger(s).prosperity / 125;
  return (workers * 25 * economy * (0.5 + s.trust / 100) * (0.4 + averageHappiness(s) / 125) * policyTotal(s).tax) / 24;
}

export function cityJoy(s: GameState): number {
  const seen = new Map<string, number>();
  let joy = policyTotal(s).joy;
  for (const b of s.buildings) {
    const n = seen.get(b.kind) ?? 0;
    joy += BUILDINGS[b.kind].joy / 2 ** n;
    seen.set(b.kind, n + 1);
  }
  return joy;
}

function targetHappiness(c: Citizen, prosperity: number, joy: number, trust: number): number {
  let t = 45 + (prosperity - 50) * 0.55 + joy + (trust - 50) * 0.15;
  t += c.job !== null ? 5 : c.traits.includes('lazy') ? -2 : -12;
  if (c.home === null) t -= 12;
  if (c.money < 0) t -= 10;
  if (c.traits.includes('grumpy')) t -= 6;
  if (c.traits.includes('calm')) t += 4;
  return clamp(t, 0, 100);
}

const SHOP_KINDS = [
  ['noodle', 'ก๋วยเตี๋ยว'], ['shop', 'ข้าวแกง'], ['shop', 'กาแฟโบราณ'], ['shop', 'ร้านตัดผม'],
  ['shop', 'ซ่อมมอไซค์'], ['shop', 'ส้มตำ'], ['shop', 'ร้านชำ'], ['mart', 'มาร์ท'],
] as const;
const SHOP_COST = 700;

function hourTick(s: GameState, at: number): void {
  const { prosperity } = ledger(s);
  const joy = cityJoy(s);
  const econ = 0.6 + prosperity / 125;

  const rate = taxPerHour(s);
  s.pendingTax = Math.max(s.pendingTax, Math.min(s.pendingTax + rate, rate * TAX_CAP_HOURS));

  for (const c of s.citizens) {
    const wage = c.job === null ? 0 : c.job === 'win' ? 110 : 125;
    const effort = c.traits.includes('hardworking') ? 1.2 : c.traits.includes('lazy') ? 0.85 : 1;
    const cost = (1.6 - prosperity / 125) * 75 * (c.traits.includes('thrifty') ? 0.8 : c.traits.includes('spender') ? 1.25 : 1);
    const owns = s.buildings.some((b) => b.owner === c.id);
    c.money = Math.max(-300, c.money + (wage * econ * effort + (owns ? 60 * econ : 0) - cost) / 24);
    c.happiness += (targetHappiness(c, prosperity, joy, s.trust) - c.happiness) * 0.04;
  }

  // Homeless citizens move in when there is room.
  for (const c of s.citizens) if (c.home === null) c.home = freeHome(s)?.id ?? null;
  if (rand(s) < 0.15) fillJobs(s, at);

  citizensBuild(s, at, prosperity);
  migration(s, at);
}

/** People with savings open shops and build houses without being asked. */
function citizensBuild(s: GameState, at: number, prosperity: number): void {
  const shops = s.buildings.filter((b) => b.owner !== null).length;
  if (prosperity > 35 && shops < s.citizens.length / 6) {
    for (const c of s.citizens) {
      if (c.money < SHOP_COST + 200 || s.buildings.some((b) => b.owner === c.id)) continue;
      if (rand(s) > (c.traits.includes('bold') ? 0.06 : 0.01)) continue;
      const lot = randomLot(s);
      if (!lot) return;
      const [kind, label] = pick(s, SHOP_KINDS);
      const b = addBuilding(s, kind, lot[0], lot[1], c.id, `${label}${c.name}`);
      c.money -= SHOP_COST;
      c.job = b.id;
      pushNews(s, at, `${c.name}ทุบกระปุกเปิดร้าน "${b.name}"`);
      break;
    }
  }
  if (!freeHome(s) && rand(s) < 0.12) {
    const lot = randomLot(s);
    const c = [...s.citizens].sort((a, b) => b.money - a.money)[0];
    if (lot && c && c.money > 350) {
      c.money -= 300;
      addBuilding(s, 'house', lot[0], lot[1]);
      pushNews(s, at, `${c.name}สร้างบ้านให้เช่าหลังใหม่`);
    }
  }
}

function migration(s: GameState, at: number): void {
  const mood = averageHappiness(s);
  if (mood > 52 && s.citizens.length < 140 && rand(s) < (mood - 45) / 220) {
    const home = freeHome(s);
    if (home) pushNews(s, at, `${addCitizen(s, home.id).name}ย้ายเข้ามาอยู่ใน${s.countryName}`);
  }
  if (s.citizens.length > 8 && rand(s) < 0.1) {
    const leaver = s.citizens.find((c) => c.happiness < 22 && !c.role);
    if (leaver) {
      s.citizens = s.citizens.filter((c) => c !== leaver);
      for (const b of s.buildings) if (b.owner === leaver.id) b.owner = null;
      pushNews(s, at, `${leaver.name}เก็บของย้ายออกจากเมือง บอกว่าอยู่ไม่ไหวแล้ว`);
    }
  }
}

/** A calendar day ended. Silent weekdays cost trust from the second one on. */
function closeDay(s: GameState, day: Date): void {
  const weekend = day.getDay() === 0 || day.getDay() === 6;
  if (weekend || s.checkins[dayKey(day)]) return;
  s.missStreak += 1;
  if (s.missStreak >= 2) s.trust = Math.max(0, s.trust - 3);
}

/** Simulate every full hour since the last visit. Returns hours simulated. */
export function catchUp(s: GameState, now: number): number {
  const target = Math.floor(now / HOUR) * HOUR;
  let hours = Math.round((target - s.lastHour) / HOUR);
  if (hours <= 0) return 0;
  if (hours > MAX_CATCH_UP) {
    s.lastHour = target - MAX_CATCH_UP * HOUR;
    hours = MAX_CATCH_UP;
  }
  for (let i = 0; i < hours; i++) {
    const before = new Date(s.lastHour);
    s.lastHour += HOUR;
    if (dayKey(new Date(s.lastHour)) !== dayKey(before)) closeDay(s, before);
    hourTick(s, s.lastHour);
  }
  return hours;
}

/** The daily report. Only the first one each day raises trust, whatever its kind. */
export function checkIn(s: GameState, kind: 'trade' | 'none', now: Date): boolean {
  const key = dayKey(now);
  const first = !s.checkins[key];
  if (first || kind === 'trade') s.checkins[key] = kind;
  if (first) {
    s.trust = Math.min(100, s.trust + 4);
    s.missStreak = 0;
    if (kind === 'none') pushNews(s, now.getTime(), 'ท่านนายกแถลงว่าวันนี้ไม่มีการเทรด คลังเงินปกติดี');
  }
  return first;
}

export function addTrade(s: GameState, t: Trade, now: Date): void {
  const before = ledger(s).prosperity;
  s.trades.push(t);
  if (!s.pairs.includes(t.pair)) s.pairs.push(t.pair);
  checkIn(s, 'trade', now);
  const after = ledger(s).prosperity;
  // The mood reacts at once; the rest follows hour by hour.
  for (const c of s.citizens) c.happiness = clamp(c.happiness + (after - before) * 0.5, 0, 100);
  const price = noodlePrice(after);
  pushNews(s, now.getTime(),
    t.pnl > 0 ? `คลังเงินเพิ่มขึ้น ตลาดคึกคัก ก๋วยเตี๋ยวชามละ ${price} บาท`
      : t.pnl < 0 ? `คลังเงินลดลง แม่ค้าเริ่มบ่น ก๋วยเตี๋ยวชามละ ${price} บาท`
        : 'คลังเงินเท่าเดิม ชาวเมืองใช้ชีวิตตามปกติ');
}

export function collectTax(s: GameState): number {
  const n = Math.floor(s.pendingTax);
  s.pendingTax -= n;
  s.budget += n;
  return n;
}

/** Turn a policy on or off. Returns a message when refused. */
export function togglePolicy(s: GameState, id: PolicyId, now: number): string | null {
  const p = POLICIES[id];
  if (s.policies.includes(id)) {
    s.policies = s.policies.filter((q) => q !== id);
    pushNews(s, now, `ท่านนายกยกเลิกนโยบาย "${p.name}"`);
    return null;
  }
  if (p.needs && !s.buildings.some((b) => b.kind === p.needs)) return `ต้องมี${BUILDINGS[p.needs].name}ก่อน`;
  const rest = s.policies.filter((q) => q !== p.excludes);
  if (rest.length >= MAX_POLICIES) return `ใช้ได้พร้อมกัน ${MAX_POLICIES} นโยบาย ยกเลิกอันเดิมก่อน`;
  s.policies = [...rest, id];
  pushNews(s, now, `ท่านนายกประกาศนโยบาย "${p.name}"`);
  return null;
}
