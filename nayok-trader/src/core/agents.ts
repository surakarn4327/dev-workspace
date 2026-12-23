import type { BuildingKind, Citizen, GameState } from './types.ts';
import { BUILDINGS } from './catalog.ts';
import { roadsBeside, tileAt } from './city.ts';
import { ledger } from './ledger.ts';
import { noodlePrice } from './sim.ts';
import { clamp } from './util.ts';

export type Act = 'sleep' | 'work' | 'eat' | 'fun' | 'home' | 'stroll' | 'protest' | 'ride' | 'chat';

export const ACT_NAME: Record<Act, string> = {
  sleep: 'นอนหลับ', work: 'ทำงาน', eat: 'กินข้าว', fun: 'พักผ่อน', home: 'กลับบ้าน',
  stroll: 'เดินเล่น', protest: 'ไปประท้วงหน้าทำเนียบ', ride: 'วิ่งวินรับส่งคน', chat: 'ยืนคุย',
};

export interface Agent {
  id: number;
  x: number;
  y: number;
  path: [number, number][];
  act: Act;
  target: number | null;
  /** Building the citizen is inside, hidden from the street. */
  inside: number | null;
  /** Seconds left of the current activity once arrived. */
  wait: number;
  hunger: number;
  energy: number;
  fun: number;
  say: string;
  sayLeft: number;
}

/** Shortest way along the roads. Includes the start tile; null when unreachable. */
export function findPath(s: GameState, from: [number, number], goals: readonly [number, number][]): [number, number][] | null {
  const key = (x: number, y: number): number => y * 100 + x;
  const want = new Set(goals.map(([x, y]) => key(x, y)));
  const prev = new Map<number, number>([[key(...from), -1]]);
  const queue: [number, number][] = [from];
  for (let i = 0; i < queue.length; i++) {
    const [x, y] = queue[i]!;
    if (want.has(key(x, y))) {
      const out: [number, number][] = [];
      for (let k = key(x, y); k !== -1; k = prev.get(k)!) out.unshift([k % 100, Math.floor(k / 100)]);
      return out;
    }
    for (const [a, b] of [[x + 1, y], [x - 1, y], [x, y + 1], [x, y - 1]] as [number, number][]) {
      if (tileAt(s, a, b) !== 'r' || prev.has(key(a, b))) continue;
      prev.set(key(a, b), key(x, y));
      queue.push([a, b]);
    }
  }
  return null;
}

const FOOD: readonly BuildingKind[] = ['noodle', 'market', 'mart', 'shop'];
const FUN: readonly BuildingKind[] = ['park', 'temple', 'market'];
const SPEED = 0.8;

/** What each person does right now. Lives only while the game is open. */
export class Crowd {
  readonly agents = new Map<number, Agent>();
  private readonly s: GameState;
  private readonly rnd: () => number;

  constructor(s: GameState, rnd: () => number = Math.random) {
    this.s = s;
    this.rnd = rnd;
  }

  private any<T>(list: readonly T[]): T | undefined {
    return list[Math.floor(this.rnd() * list.length)];
  }

  sync(): void {
    const alive = new Set(this.s.citizens.map((c) => c.id));
    for (const id of this.agents.keys()) if (!alive.has(id)) this.agents.delete(id);
    const standing = new Set(this.s.buildings.map((b) => b.id));
    for (const a of this.agents.values()) if (a.inside !== null && !standing.has(a.inside)) a.inside = null;
    for (const c of this.s.citizens) {
      if (this.agents.has(c.id)) continue;
      const door = this.doorOf(c.home) ?? this.anyRoad();
      this.agents.set(c.id, {
        id: c.id, x: door[0], y: door[1], path: [], act: 'home', target: c.home, inside: c.home,
        wait: this.rnd() * 6, hunger: this.rnd() * 70, energy: 40 + this.rnd() * 60, fun: this.rnd() * 80, say: '', sayLeft: 0,
      });
    }
  }

  private anyRoad(): [number, number] {
    for (let i = 0; i < 400; i++) {
      const x = Math.floor(this.rnd() * 24);
      const y = Math.floor(this.rnd() * 24);
      if (tileAt(this.s, x, y) === 'r') return [x, y];
    }
    return [11, 11];
  }

  private doorOf(id: number | null): [number, number] | null {
    const b = this.s.buildings.find((q) => q.id === id);
    return b ? roadsBeside(this.s, b.x, b.y, BUILDINGS[b.kind].size)[0] ?? null : null;
  }

  update(dt: number, now: Date): void {
    const hour = now.getHours() + now.getMinutes() / 60;
    for (const c of this.s.citizens) {
      const a = this.agents.get(c.id);
      if (!a) continue;
      a.hunger = clamp(a.hunger + dt * 0.35, 0, 100);
      a.fun = clamp(a.fun - dt * 0.25, 0, 100);
      a.energy = clamp(a.energy + (a.act === 'sleep' ? dt * 1.5 : -dt * 0.12), 0, 100);
      a.sayLeft = Math.max(0, a.sayLeft - dt);
      if (a.path.length) this.walk(a, dt * (c.job === 'win' && a.act === 'ride' ? 2.6 : 1));
      else if ((a.wait -= dt) <= 0) this.decide(c, a, hour);
      if (a.inside === null && a.sayLeft === 0 && this.rnd() < dt * 0.012) this.speak(c, a);
    }
  }

  private walk(a: Agent, dt: number): void {
    let left = SPEED * dt;
    while (left > 0 && a.path.length) {
      const [tx, ty] = a.path[0]!;
      const d = Math.hypot(tx - a.x, ty - a.y);
      if (d <= left) {
        a.x = tx; a.y = ty; a.path.shift(); left -= d;
      } else {
        a.x += ((tx - a.x) / d) * left; a.y += ((ty - a.y) / d) * left; left = 0;
      }
    }
    if (!a.path.length) this.arrive(a);
  }

  private arrive(a: Agent): void {
    const c = this.s.citizens.find((q) => q.id === a.id);
    const b = this.s.buildings.find((q) => q.id === a.target);
    const open = a.act === 'protest' || a.act === 'stroll' || a.act === 'ride' || b?.kind === 'park';
    a.inside = b && !open ? b.id : null;
    a.wait = { sleep: 90, work: 60, eat: 14, fun: 25, home: 25, stroll: 2, protest: 45, ride: 3, chat: 6 }[a.act] * (0.7 + this.rnd() * 0.6);
    if (a.act === 'fun') a.fun = 100;
    if (a.act === 'eat' && c) {
      a.hunger = 0;
      const price = noodlePrice(ledger(this.s).prosperity);
      const owner = this.s.citizens.find((q) => q.id === b?.owner);
      if (owner !== c && c.money >= price) {
        c.money -= price;
        if (owner) owner.money += price;
      }
    }
  }

  /** Score every option by needs, habits and the hour, then take the best. */
  private decide(c: Citizen, a: Agent, hour: number): void {
    const has = (t: Citizen['traits'][number]): boolean => c.traits.includes(t);
    const night = hour >= 22 || hour < 5;
    const evening = hour >= 17 && hour < 22;
    const crisis = ['crisis', 'bankrupt'].includes(ledger(this.s).stage);
    const market = this.s.policies.includes('nightmarket') && evening;
    const noise = (): number => this.rnd() * 22;
    const working = hour >= 7 && hour < 18;
    const scores: [Act, number][] = [
      ['sleep', (night ? 85 : 0) + (100 - a.energy) * 0.5 + noise()],
      ['eat', a.hunger + (c.money < 20 ? -60 : 0) + noise()],
      ['fun', (100 - a.fun) * 0.6 + (has('social') ? 15 : 0) + (evening ? 12 : 0) + (market ? 25 : 0) - (night ? 40 : 0) + noise()],
      ['stroll', 32 + (evening ? 15 : 0) - (night ? 30 : 0) + noise()],
      ['home', 25 + (night ? 20 : 0) + noise()],
      ['protest', !night && (c.happiness < 32 || (crisis && c.happiness < 50)) ? 62 + (has('grumpy') ? 25 : has('calm') ? -30 : 0) + noise() : -1],
    ];
    if (c.job === 'win') scores.push(['ride', night ? 20 : 68 + noise()]);
    else if (c.job !== null) scores.push(['work', (working ? 66 : evening ? 28 : 0) + (has('hardworking') ? 14 : has('lazy') ? -16 : 0) + noise()]);
    scores.sort((p, q) => q[1] - p[1]);
    for (const [act] of scores) if (this.go(c, a, act)) return;
    a.wait = 5;
  }

  private go(c: Citizen, a: Agent, act: Act): boolean {
    const near = (kinds: readonly BuildingKind[]): number | null =>
      this.any(this.s.buildings.filter((b) => kinds.includes(b.kind)))?.id ?? null;
    let target: number | null = null;
    if (act === 'sleep' || act === 'home') target = c.home;
    else if (act === 'work') target = typeof c.job === 'number' ? c.job : null;
    else if (act === 'eat') target = near(FOOD);
    else if (act === 'fun') target = near(FUN);
    else if (act === 'protest') target = near(['govhouse']);
    if (target === null && act !== 'stroll' && act !== 'ride') return false;

    const from: [number, number] = (a.inside !== null ? this.doorOf(a.inside) : null) ?? [Math.round(a.x), Math.round(a.y)];
    const b = this.s.buildings.find((q) => q.id === target);
    const goals = b ? roadsBeside(this.s, b.x, b.y, BUILDINGS[b.kind].size) : [this.anyRoad()];
    const goal = this.any(goals);
    const path = goal && findPath(this.s, from, [goal]);
    if (!path) return false;
    if (a.inside === target && target !== null && act !== 'protest') {
      a.act = act; a.target = target; a.path = []; this.arrive(a);
      return true;
    }
    if (a.inside !== null) { a.x = from[0]; a.y = from[1]; }
    a.act = act; a.target = target; a.inside = null; a.path = path;
    return true;
  }

  speak(c: Citizen, a: Agent, line?: string): void {
    a.say = line ?? this.lineFor(c, a);
    a.sayLeft = 4.5;
  }

  private lineFor(c: Citizen, a: Agent): string {
    const book = ledger(this.s);
    const price = noodlePrice(book.prosperity);
    const lines: string[] = [];
    if (a.act === 'protest') return this.any(['นายกออกมา!', 'เงินไปไหนหมด', 'มาม็อบ แต่ขอนั่งก่อน', 'ใครมีน้ำบ้าง'])!;
    if (c.role === 'noodle') lines.push(`ชามละ ${price} ไม่แพงหรอก`, 'พิเศษลูกชิ้นเพิ่ม 5 บาท', 'นายกเก่าติดค่าก๋วยเตี๋ยวป้า 3 ชาม');
    if (c.role === 'gossip') lines.push('เรื่องนี้ลุงไม่ได้พูดนะ', 'เขาว่ากันว่า...', 'รู้แล้วเหยียบไว้เลย');
    if (c.role === 'secretary') lines.push('ท่านมีนัดเก้าโมง สิบโมง และทั้งชีวิต', 'เอกสารรอเซ็นสูงกว่าตัวดิฉันแล้ว');
    if (c.role === 'boss') lines.push('ที่ดินแถวนี้ เสี่ยขอนะ', 'รู้จักนายกเก่าไหม? ไม่... ไม่รู้จัก');
    if (c.role === 'reporter') lines.push('ท่านนายก ขอสัมภาษณ์หน่อย', 'พรุ่งนี้หน้าหนึ่งแน่');
    if (book.stage !== 'normal') lines.push(`ก๋วยเตี๋ยว ${price} บาทแล้ว จะบ้าตาย`, 'เพจเจอร์ก็ต้องขายแล้ว', 'รัดเข็มขัดจนเอวกิ่ว');
    else lines.push('วันนี้อากาศดีผิดปกติ', 'เย็นนี้มีหนังกลางแปลงไหม', 'ไปเช่าวิดีโอกัน');
    if (c.job === null) lines.push('ตกงานมาสามวัน พักผ่อนพอแล้ว');
    if (c.money < 50) lines.push('ขอยืมร้อยนึง สิ้นเดือนคืน');
    if (c.happiness > 65) lines.push('นายกคนนี้ใช้ได้', 'ชีวิตดีจนไม่กล้าพูดดัง');
    if (c.happiness < 40) lines.push('เลือกมากับมือ เจ็บใจตัวเอง', 'ย้ายไปอยู่บ้านแม่ดีกว่า');
    if (c.job === 'win') lines.push('ไปไหนพี่ สิบบาทเอง', 'ซอยนี้ผมหลับตาขี่ได้');
    return this.any(lines)!;
  }
}
