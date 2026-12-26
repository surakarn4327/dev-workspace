import art from './art.json' with { type: 'json' };
import { PPU, project, type Point } from './iso.ts';
import type { PersonId } from './talk.ts';

export type SheetName = keyof typeof art.sheets;
export interface Sprite { sheet: SheetName; frame: number; at: Point }
export type VehicleKind = 'tuk_blue' | 'tuk_green';
export type Target = { kind: 'person'; id: PersonId } | { kind: 'vehicle'; id: number } | { kind: 'dog' };

/** Metres per second, matched to the feet and wheels in the sprites. */
const WALK = ((2 * 0.29) / 0.6) * 1.12;
const DRIVE = 0.25 * 1.25664 * 0.6 * 24;

const STALL = { x: 10, y: -2.95 };
const SELLER = { x: 9, y: -2.53 };
const NUAT = { x: 1.9, y: -2.5 };
const DOG = { x: -0.9, y: -2.7 };
const POT = { x: 9.61, y: -2.957, z: 1.36 };
const RANK = 3.2; // where the rider waits
const AWAY = -13;
const WIN_Y = -3.55;
const LANES = {
  tuk_green: { y: -5.7, dir: 1, from: -17, to: 26 },
  tuk_blue: { y: -8.2, dir: -1, from: 23, to: -18 },
} as const;
/** Cooking frames where Pa Somsri looks up at the street. */
const LOOK_UP = 19;

export interface Vehicle { id: number; kind: VehicleKind; x: number; puffIn: number }
export interface Puff { x: number; y: number; age: number; life: number; r0: number; r1: number; rise: number; drift: number; alpha: number; steam: boolean }

type WinState = 'wait' | 'out' | 'gone' | 'back';
interface Box { x: number; y: number; w: number; h: number }

const roadStep = (x: number): number => {
  // The side street is 0.2 m lower than the pavement.
  const down = Math.min(1, Math.max(0, (-4.15 - x) / 0.3)), up = Math.min(1, Math.max(0, (-9.55 - x) / 0.3));
  return -0.2 * (down - up);
};

export class Street {
  time = 0;
  /** What is on screen, 0 green to 1 bone dry. It follows `droughtGoal` at the pace of weather. */
  drought = 0;
  droughtGoal = 0;
  /** Rain falls while the street is turning green again. */
  rain = 0;
  talking: Target | null = null;
  vehicles: Vehicle[] = [];
  puffs: Puff[] = [];
  win = { x: 0.4, state: 'back' as WinState, timer: 0, stride: 0 };
  private cook = 0;
  private nuat = { look: -0.3, tilt: -0.06, sip: 0, blink: 0, nextBlink: 2, nextSip: 7, sipping: 0 };
  private spawn: Record<VehicleKind, number> = { tuk_green: 1.5, tuk_blue: 4 };
  private steamIn = 0;
  private nextId = 1;
  private readonly random: () => number;

  constructor(random: () => number = Math.random) {
    this.random = random;
  }

  isTalkingTo(id: PersonId): boolean {
    return this.talking?.kind === 'person' && this.talking.id === id;
  }

  update(dt: number): void {
    this.time += dt;
    const gap = this.droughtGoal - this.drought;
    this.drought += Math.max(-0.22 * dt, Math.min(0.6 * dt, gap));
    this.rain = Math.min(1, Math.max(0, this.rain + (gap < -0.02 ? 1.6 : -0.7) * dt));
    this.updateWin(dt);
    this.updateNuat(dt);
    this.updateCook(dt);
    this.updateVehicles(dt);
    for (const p of this.puffs) p.age += dt / p.life;
    this.puffs = this.puffs.filter((p) => p.age < 1);
  }

  private updateWin(dt: number): void {
    const w = this.win;
    if (this.isTalkingTo('win')) return;
    if (w.state === 'wait' || w.state === 'gone') {
      w.timer -= dt;
      if (w.timer <= 0) w.state = w.state === 'wait' ? 'out' : 'back';
      return;
    }
    const step = WALK * dt * (w.state === 'out' ? -1 : 1);
    w.x += step;
    w.stride = (w.stride + dt * 24) % 24;
    if (w.state === 'out' && w.x <= AWAY) { w.state = 'gone'; w.timer = 4 + this.random() * 6; }
    if (w.state === 'back' && w.x >= RANK) { w.x = RANK; w.state = 'wait'; w.timer = 14 + this.random() * 12; }
  }

  private updateNuat(dt: number): void {
    const n = this.nuat, w = this.win;
    const dx = w.x - NUAT.x, walking = w.state === 'out' || w.state === 'back';
    let look = -0.3;
    if (this.isTalkingTo('nuat')) look = -0.08;
    else if (walking && Math.abs(dx) < 5) {
      const a = (140 * Math.PI) / 180, dy = WIN_Y - NUAT.y;
      const lx = dx * Math.cos(a) + dy * Math.sin(a), ly = -dx * Math.sin(a) + dy * Math.cos(a);
      look = Math.max(-1, Math.min(0.8, Math.atan2(-lx, ly)));
    } else if (n.sipping > 0) look = 0;
    n.look += Math.max(-1.6 * dt, Math.min(1.6 * dt, look - n.look));
    n.nextSip -= dt;
    if (n.nextSip <= 0 && !walking && !this.isTalkingTo('nuat')) { n.sipping = 1.8; n.nextSip = 9 + this.random() * 9; }
    n.sipping = this.isTalkingTo('nuat') ? 0 : Math.max(0, n.sipping - dt);
    n.sip += Math.max(-2 * dt, Math.min(2 * dt, (n.sipping > 0 ? 1 : 0) - n.sip));
    n.nextBlink -= dt;
    n.blink = n.nextBlink < 0.13 ? 1 : 0;
    if (n.nextBlink <= 0) n.nextBlink = 1.8 + this.random() * 3;
  }

  private updateCook(dt: number): void {
    const next = this.cook + dt * 12;
    if (this.isTalkingTo('somsri')) {
      // Finish the current move, then hold the basket up and look at the visitor.
      const gap = (LOOK_UP - this.cook + 30) % 30;
      this.cook = gap <= dt * 12 ? LOOK_UP : next % 30;
    } else this.cook = next % 30;
    this.steamIn -= dt;
    if (this.steamIn <= 0) {
      this.steamIn = 0.083;
      const lifted = this.cook > 14 && this.cook < 26, p = project(POT.x, POT.y, POT.z), j = this.random() * 2 - 1;
      this.puffs.push({ x: p.x + j * 6, y: p.y, age: 0, life: 1.8, r0: 9, r1: 39, rise: 123, drift: -24 + j * 14, alpha: lifted ? 0.6 : 0.38, steam: true });
    }
  }

  private updateVehicles(dt: number): void {
    for (const kind of ['tuk_green', 'tuk_blue'] as const) {
      this.spawn[kind] -= dt;
      if (this.spawn[kind] <= 0) {
        this.vehicles.push({ id: this.nextId++, kind, x: LANES[kind].from, puffIn: 0 });
        this.spawn[kind] = 7 + this.random() * 11;
      }
    }
    for (const v of this.vehicles) {
      const lane = LANES[v.kind];
      v.x += DRIVE * lane.dir * dt;
      v.puffIn -= dt;
      if (v.puffIn <= 0) {
        v.puffIn = 0.083;
        const p = project(v.x - 1.4 * lane.dir, lane.y + 0.35, 0.1), j = this.random() * 2 - 1;
        this.puffs.push({ x: p.x, y: p.y, age: 0, life: 1.4, r0: 7.5, r1: 43, rise: 117, drift: j * 21, alpha: 0.3, steam: false });
      }
    }
    this.vehicles = this.vehicles.filter((v) => (LANES[v.kind].dir > 0 ? v.x < LANES[v.kind].to : v.x > LANES[v.kind].to));
  }

  /** Closest rendered pose for Lung Nuat. */
  private nuatFrame(): number {
    const n = this.nuat;
    let best = 0, score = Infinity;
    art.nuatPoses.forEach((p, i) => {
      const [look = 0, , sip = 0, blink = 0] = p;
      const s = Math.abs(look - n.look) + 3 * Math.abs(sip - n.sip) + (blink === n.blink ? 0 : 0.12);
      if (s < score) { score = s; best = i; }
    });
    return best;
  }

  /** Back-to-front. Lanes never cross, so the order is fixed. */
  sprites(): Sprite[] {
    const w = this.win, out: Sprite[] = [
      { sheet: 'stall', frame: Math.floor(this.cook) % 30, at: project(STALL.x, STALL.y, 1.3) },
      { sheet: 'nuat', frame: this.nuatFrame(), at: project(NUAT.x, NUAT.y, 0.7) },
    ];
    if (w.state !== 'gone') {
      const still = w.state === 'wait' || this.isTalkingTo('win');
      out.push({ sheet: still ? 'win_stand' : w.state === 'out' ? 'win' : 'win_back', frame: still ? 0 : Math.floor(w.stride) % 24, at: project(w.x, WIN_Y, 0.95 + roadStep(w.x)) });
    }
    return out;
  }

  vehicleSprites(): Sprite[] {
    return [...this.vehicles]
      .sort((a, b) => LANES[b.kind].y - LANES[a.kind].y)
      .map((v) => ({ sheet: v.kind, frame: Math.floor(this.time * 24) % 10, at: project(v.x, LANES[v.kind].y, 0.6) }));
  }

  /** Point just above someone's head, in scene pixels. */
  headOf(t: Target): Point | null {
    if (t.kind === 'dog') return project(DOG.x, DOG.y, 0.55);
    if (t.kind === 'vehicle') {
      const v = this.vehicles.find((q) => q.id === t.id);
      return v ? project(v.x, LANES[v.kind].y, 2) : null;
    }
    if (t.id === 'somsri') return project(SELLER.x, SELLER.y, 2.05);
    if (t.id === 'nuat') return project(NUAT.x, NUAT.y, 1.75);
    return this.win.state === 'gone' ? null : project(this.win.x, WIN_Y, 2.1 + roadStep(this.win.x));
  }

  private boxOf(t: Target): Box | null {
    const box = (x: number, y: number, z: number, wide: number, tall: number): Box => {
      const p = project(x, y, z);
      return { x: p.x - (wide * PPU) / 2, y: p.y - tall * PPU * 0.93, w: wide * PPU, h: tall * PPU };
    };
    if (t.kind === 'dog') return box(DOG.x, DOG.y, -0.25, 1.5, 0.9);
    if (t.kind === 'vehicle') {
      const v = this.vehicles.find((q) => q.id === t.id);
      return v ? box(v.x, LANES[v.kind].y, -0.7, 2.8, 2.9) : null;
    }
    if (t.id === 'somsri') return box(9.45, -2.95, 0, 2.6, 2);
    if (t.id === 'nuat') return box(NUAT.x, NUAT.y, 0, 1.1, 1.8);
    return this.win.state === 'gone' ? null : box(this.win.x, WIN_Y, roadStep(this.win.x), 1.1, 2.1);
  }

  /** What is under a scene point: vehicles cover people, then whoever's middle is nearest. */
  hit(p: Point): Target | null {
    const near = (t: Target): number => {
      const b = this.boxOf(t);
      if (!b || p.x < b.x || p.x > b.x + b.w || p.y < b.y || p.y > b.y + b.h) return Infinity;
      return Math.abs(p.x - b.x - b.w / 2);
    };
    const pick = (all: Target[]): Target | null => {
      const best = all.map((t) => ({ t, d: near(t) })).sort((a, b) => a.d - b.d)[0];
      return best && best.d < Infinity ? best.t : null;
    };
    const cars = (kind: VehicleKind): Target[] => this.vehicles.filter((v) => v.kind === kind).map((v) => ({ kind: 'vehicle', id: v.id }));
    return pick(cars('tuk_blue')) ?? pick(cars('tuk_green'))
      ?? pick([{ kind: 'person', id: 'win' }, { kind: 'person', id: 'nuat' }, { kind: 'person', id: 'somsri' }, { kind: 'dog' }]);
  }
}
