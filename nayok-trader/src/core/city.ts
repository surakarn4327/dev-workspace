import type { Building, BuildingKind, Citizen, GameState, TileKind, Trait } from './types.ts';
import { BUILDINGS, ROAD_COST } from './catalog.ts';
import { HOUR, pick, pushNews, rand } from './util.ts';

export const MAP = 24;

export const tileAt = (s: GameState, x: number, y: number): TileKind | null =>
  x < 0 || y < 0 || x >= MAP || y >= MAP ? null : (s.tiles[y]![x] as TileKind);

export function setTile(s: GameState, x: number, y: number, k: TileKind): void {
  const row = s.tiles[y]!;
  s.tiles[y] = row.slice(0, x) + k + row.slice(x + 1);
}

export function buildingAt(s: GameState, x: number, y: number): Building | null {
  return s.buildings.find((b) => {
    const n = BUILDINGS[b.kind].size;
    return x >= b.x && y >= b.y && x < b.x + n && y < b.y + n;
  }) ?? null;
}

/** Road tiles that touch a footprint. */
export function roadsBeside(s: GameState, x: number, y: number, size: number): [number, number][] {
  const out: [number, number][] = [];
  for (let i = 0; i < size; i++) {
    for (const [a, b] of [[x + i, y + size], [x + size, y + i], [x + i, y - 1], [x - 1, y + i]] as [number, number][]) {
      if (tileAt(s, a, b) === 'r') out.push([a, b]);
    }
  }
  return out;
}

/** Why a building cannot stand here, or null when it can. */
export function lotProblem(s: GameState, x: number, y: number, size: number): string | null {
  for (let i = 0; i < size; i++) {
    for (let j = 0; j < size; j++) {
      const t = tileAt(s, x + i, y + j);
      if (t === null) return 'อยู่นอกเมือง';
      if (t === 'w') return 'ตรงนี้เป็นคลอง';
      if (t === 'r') return 'ตรงนี้เป็นถนน';
      if (buildingAt(s, x + i, y + j)) return 'มีตึกอยู่แล้ว';
    }
  }
  return roadsBeside(s, x, y, size).length ? null : 'ต้องอยู่ติดถนน';
}

export function addBuilding(s: GameState, kind: BuildingKind, x: number, y: number, owner: number | null = null, name?: string): Building {
  const b: Building = { id: s.nextId++, kind, x, y, owner, name: name ?? BUILDINGS[kind].name, look: Math.floor(rand(s) * 1000) };
  s.buildings.push(b);
  return b;
}

/** The president builds something. Returns a message when refused. */
export function placeByPresident(s: GameState, kind: BuildingKind | 'road', x: number, y: number, now: number): string | null {
  if (kind === 'road') {
    if (tileAt(s, x, y) !== 'g' || buildingAt(s, x, y)) return 'สร้างถนนตรงนี้ไม่ได้';
    if (!roadsBeside(s, x, y, 1).length) return 'ต้องต่อจากถนนเดิม';
    if (s.budget < ROAD_COST) return 'งบไม่พอ';
    s.budget -= ROAD_COST;
    setTile(s, x, y, 'r');
    return null;
  }
  const info = BUILDINGS[kind];
  if (info.cost === undefined) return 'ชาวเมืองเป็นคนสร้างเอง';
  const problem = lotProblem(s, x, y, info.size);
  if (problem) return problem;
  if (s.budget < info.cost) return 'งบไม่พอ';
  s.budget -= info.cost;
  addBuilding(s, kind, x, y);
  pushNews(s, now, `ท่านนายกเปิด${info.name}แห่งใหม่`);
  fillJobs(s, now);
  return null;
}

export function demolish(s: GameState, id: number, now: number): boolean {
  const b = s.buildings.find((q) => q.id === id);
  const cost = b && BUILDINGS[b.kind].cost;
  if (!b || cost === undefined) return false;
  s.buildings = s.buildings.filter((q) => q.id !== id);
  s.budget += Math.floor(cost / 2);
  for (const c of s.citizens) if (c.job === id) c.job = null;
  pushNews(s, now, `${b.name}ถูกรื้อ คนงานต้องหางานใหม่`);
  return true;
}

export function randomLot(s: GameState): [number, number] | null {
  const lots: [number, number][] = [];
  for (let y = 0; y < MAP; y++) for (let x = 0; x < MAP; x++) if (!lotProblem(s, x, y, 1)) lots.push([x, y]);
  if (!lots.length) return null;
  // Best of three: people prefer to live near the centre.
  let best = pick(s, lots);
  for (let i = 0; i < 2; i++) {
    const other = pick(s, lots);
    if (Math.hypot(other[0] - 11, other[1] - 11) < Math.hypot(best[0] - 11, best[1] - 11)) best = other;
  }
  return best;
}

const TITLES = ['ป้า', 'ลุง', 'น้า', 'พี่', 'น้อง', 'เจ๊', 'เฮีย', 'ครู', 'อา'] as const;
const NAMES = [
  'สมศรี', 'หนวด', 'แดง', 'ติ๋ม', 'เล็ก', 'ใหญ่', 'นก', 'ต้อย', 'ป้อม', 'แมว', 'กุ้ง', 'ปู', 'หมู', 'เอ๋', 'โอ๋', 'บอย',
  'ฝน', 'ฟ้า', 'ดาว', 'แก้ว', 'ทอง', 'เงิน', 'พร', 'ชัย', 'วิทย์', 'ศักดิ์', 'นิด', 'หน่อย', 'ตุ้ม', 'จุก', 'แจ๋ว', 'ส้ม',
  'มะลิ', 'บัว', 'อ้วน', 'จ้อย', 'เปิ้ล', 'กบ', 'เป็ด', 'ไก่', 'ช้าง', 'เสือ', 'แอน', 'บี', 'เก่ง', 'กล้า', 'สมหมาย', 'บุญมา',
] as const;
const TRAIT_PAIRS: readonly (readonly Trait[])[] = [['hardworking', 'lazy'], ['thrifty', 'spender'], ['calm', 'grumpy'], ['bold', 'social']];

export const TRAIT_NAME: Record<Trait, string> = {
  hardworking: 'ขยัน', lazy: 'ขี้เกียจ', thrifty: 'ประหยัด', spender: 'ใช้เงินเก่ง',
  bold: 'กล้าเสี่ยง', calm: 'ใจเย็น', grumpy: 'ขี้บ่น', social: 'ชอบสังสรรค์',
};

export function addCitizen(s: GameState, home: number | null): Citizen {
  const used = new Set(s.citizens.map((c) => c.name));
  let name = '';
  for (let i = 0; i < 40; i++) {
    name = pick(s, TITLES) + pick(s, NAMES);
    if (!used.has(name)) break;
  }
  const first = pick(s, TRAIT_PAIRS);
  const second = pick(s, TRAIT_PAIRS.filter((p) => p !== first));
  const c: Citizen = {
    id: s.nextId++, name, home, job: null,
    money: 200 + Math.floor(rand(s) * 700),
    happiness: 50 + Math.floor(rand(s) * 12),
    traits: [pick(s, first), pick(s, second)],
    look: Math.floor(rand(s) * 1000),
  };
  s.citizens.push(c);
  return c;
}

export function freeHome(s: GameState): Building | null {
  const n = new Map<number, number>();
  for (const c of s.citizens) if (c.home !== null) n.set(c.home, (n.get(c.home) ?? 0) + 1);
  return s.buildings.find((b) => (n.get(b.id) ?? 0) < BUILDINGS[b.kind].homes) ?? null;
}

export const winSlots = (s: GameState): number => 2 + Math.floor(s.citizens.length / 15);

/** Jobless citizens look for open positions. Lazy ones may put it off. */
export function fillJobs(s: GameState, now: number, news = true): void {
  const filled = new Map<number | 'win', number>();
  for (const c of s.citizens) if (c.job !== null) filled.set(c.job, (filled.get(c.job) ?? 0) + 1);
  for (const c of s.citizens) {
    if (c.job !== null) continue;
    if (c.traits.includes('lazy') && rand(s) < 0.6) continue;
    const open = s.buildings.filter((b) => (filled.get(b.id) ?? 0) < BUILDINGS[b.kind].jobs);
    if (open.length) {
      const b = pick(s, open);
      c.job = b.id;
      filled.set(b.id, (filled.get(b.id) ?? 0) + 1);
      if (news && rand(s) < 0.4) pushNews(s, now, `${c.name}ได้งานใหม่ที่${b.name}`);
    } else if ((filled.get('win') ?? 0) < winSlots(s)) {
      c.job = 'win';
      filled.set('win', (filled.get('win') ?? 0) + 1);
      if (news) pushNews(s, now, `${c.name}ใส่เสื้อวิน ออกมาขับมอเตอร์ไซค์รับจ้าง`);
    }
  }
}

export function newGame(opts: { countryName: string; startBalance: number; currency: string; now: number; seed?: number }): GameState {
  const s: GameState = {
    version: 1, countryName: opts.countryName, currency: opts.currency, createdAt: opts.now, startBalance: opts.startBalance,
    trades: [], flows: [],
    tags: ['BB', 'OB', 'DZ', 'SZ'].map((name) => ({ id: name.toLowerCase(), name, hidden: false })),
    pairs: ['XAUUSD'], checkins: {}, missStreak: 0, paperSeen: '',
    trust: 50, budget: 1200, pendingTax: 80, policies: [],
    tiles: Array.from({ length: MAP }, () => 'g'.repeat(22) + 'ww'),
    buildings: [], citizens: [], news: [], nextId: 1,
    seed: opts.seed ?? (opts.now | 0), lastHour: Math.floor(opts.now / HOUR) * HOUR,
  };
  for (let x = 3; x <= 20; x++) setTile(s, x, 11, 'r');
  for (let y = 3; y <= 20; y++) setTile(s, 11, y, 'r');
  for (let i = 5; i <= 17; i++) {
    setTile(s, i, 6, 'r'); setTile(s, i, 17, 'r'); setTile(s, 5, i + (i < 6 ? 1 : 0), 'r'); setTile(s, 17, i + (i < 6 ? 1 : 0), 'r');
  }
  addBuilding(s, 'govhouse', 9, 12);
  addBuilding(s, 'vault', 12, 12);
  addBuilding(s, 'ruin', 15, 12);
  for (const [x, y] of [[8, 10], [6, 10], [16, 10], [10, 8], [12, 8], [6, 7], [8, 7], [12, 16], [10, 16], [14, 16], [6, 12]] as const) addBuilding(s, 'house', x, y);
  const noodle = addBuilding(s, 'noodle', 12, 10);
  const shop = addBuilding(s, 'shop', 10, 10, null, 'ร้านชำ');
  addBuilding(s, 'mart', 14, 10);
  for (let i = 0; i < 20; i++) addCitizen(s, freeHome(s)?.id ?? null);
  const gov = s.buildings.find((q) => q.kind === 'govhouse')!;
  const [a, b, c, d, e] = s.citizens;
  if (a && b && c && d && e) {
    a.role = 'noodle'; b.role = 'gossip'; c.role = 'secretary'; d.role = 'boss'; e.role = 'reporter';
    c.name = 'เลขาปราณี'; c.job = gov.id; c.traits = ['calm', 'hardworking'];
    d.name = 'เสี่ยโต้ง'; d.money = 4000; d.traits = ['bold', 'spender'];
    e.name = 'แจ๋ว นสพ.'; e.traits = ['bold', 'hardworking'];
    a.name = 'ป้าสมศรี'; a.job = noodle.id; noodle.owner = a.id; noodle.name = 'ก๋วยเตี๋ยวป้าสมศรี';
    b.name = 'ลุงหนวด'; b.job = shop.id; shop.owner = b.id; shop.name = 'ร้านชำลุงหนวด';
  }
  fillJobs(s, opts.now, false);
  pushNews(s, opts.now, `${s.countryName}มีนายกคนใหม่ คนเก่าหอบเงินหนีไปแล้ว`);
  return s;
}
