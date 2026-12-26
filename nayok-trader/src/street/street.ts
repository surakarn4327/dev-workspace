import art from './art.json' with { type: 'json' };
import { PPU, project, type Point } from './iso.ts';
import type { RiderPose } from './rider.ts';
import type { PersonId } from './talk.ts';

export type SheetName = keyof typeof art.sheets;
export interface Sprite {
  sheet: SheetName;
  frame: number;
  at: Point;
  /** Breathing: how much taller than the picture, stretched up from `foot` pixels below `at`. */
  breath?: number;
  foot?: number;
}
/** Everyone drawn as a live 3D figure instead of a picture. `at` is where the feet are. */
export interface Figure { pose: RiderPose; at: Point }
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
/** Seconds per cooking loop, and the phase where Pa Somsri holds the basket up and looks at the street. */
const COOK = 3;
const LOOK_UP = 0.835;
/** Walk phase where the feet pass each other: the only moment the rider can stop or set off without a jump. */
const FEET_PASS = 0.3;
const TURN_SECONDS = 0.4;

const smooth = (x: number): number => x * x * (3 - 2 * x);
const toward = (x: number, goal: number, step: number): number => x + Math.max(-step, Math.min(step, goal - x));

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
  /** `stand`: 0 walking, 1 standing, between = turning. `facing` is the walk he turns from or into. */
  win = { x: 0.4, state: 'back' as WinState, facing: 'back' as 'out' | 'back', timer: 0, stride: 0, stand: 0, look: 0 };
  private cook = 0;
  private cookHeld = 0;
  private nuat = { look: art.nuat.rest, speed: 0, sip: 0, blink: false, nextBlink: 2, nextSip: 7, sipping: 0 };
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
    const w = this.win, talking = this.isTalkingTo('win');
    // Standing around he glances up and down the street; in a conversation he looks at you.
    const glance = w.state === 'wait' && w.stand === 1 && !talking ? 0.55 * Math.sin(this.time * 0.5) * Math.max(0, Math.sin(this.time * 0.23)) : 0;
    w.look += (glance - w.look) * (1 - Math.exp(-dt * 5));
    if (w.state === 'gone') {
      w.timer -= dt;
      if (w.timer <= 0) { w.state = w.facing = 'back'; }
      return;
    }
    if (w.state === 'wait' && !talking && (w.timer -= dt) <= 0) w.state = w.facing = 'out';
    const rest = talking || w.state === 'wait';
    if (w.stand > 0) {
      w.stand = toward(w.stand, rest ? 1 : 0, dt / TURN_SECONDS);
      return;
    }
    const next = w.stride + dt, passing = w.stride < FEET_PASS && next >= FEET_PASS;
    w.x += WALK * dt * (w.facing === 'out' ? -1 : 1);
    w.stride = next % 1;
    if (w.state === 'out' && w.x <= AWAY) { w.state = 'gone'; w.timer = 4 + this.random() * 6; return; }
    if (!passing) return;
    // One stride covers about a metre, so he stops within half a metre of the rank.
    if (w.state === 'back' && w.x >= RANK - 0.55) { w.state = 'wait'; w.timer = 14 + this.random() * 12; }
    if (talking || w.state === 'wait') { w.stride = FEET_PASS; w.stand = 0.001; }
  }

  private updateNuat(dt: number): void {
    const n = this.nuat, w = this.win, { rest, talk } = art.nuat;
    const dx = w.x - NUAT.x, walking = w.stand === 0 && w.state !== 'gone', talking = this.isTalkingTo('nuat');
    let goal = rest;
    if (talking) goal = talk;
    else if (walking && Math.abs(dx) < 5) {
      const a = (140 * Math.PI) / 180, dy = WIN_Y - NUAT.y;
      const lx = dx * Math.cos(a) + dy * Math.sin(a), ly = -dx * Math.sin(a) + dy * Math.cos(a);
      goal = Math.max(-0.6, Math.min(0.8, Math.atan2(-lx, ly)));
    }
    n.nextSip -= dt;
    const resting = Math.abs(n.look - rest) < 0.02 && Math.abs(n.speed) < 0.1;
    if (n.nextSip <= 0 && !walking && !talking && resting) { n.sipping = 1.8; n.nextSip = 9 + this.random() * 9; }
    n.sipping = talking ? 0 : Math.max(0, n.sipping - dt);
    n.sip = toward(n.sip, n.sipping > 0 ? 1 : 0, dt / 0.55);
    if (n.sip > 0) {
      // The sip frames carry the head with them, starting and ending at the resting look.
      n.look = rest; n.speed = 0;
    } else {
      n.speed += (36 * (goal - n.look) - 12 * n.speed) * dt;
      n.look += n.speed * dt;
    }
    n.nextBlink -= dt;
    n.blink = n.nextBlink < 0.13;
    if (n.nextBlink <= 0) n.nextBlink = 1.8 + this.random() * 3;
  }

  private updateCook(dt: number): void {
    const next = this.cook + dt / COOK;
    if (this.isTalkingTo('somsri') && (this.cookHeld > 0 || (this.cook < LOOK_UP && next >= LOOK_UP))) {
      // Finish the current move, then keep the basket up, bobbing a little.
      this.cookHeld += dt;
      this.cook = LOOK_UP + 0.0125 * (1 - Math.cos(this.cookHeld * 2.2));
    } else {
      this.cookHeld = 0;
      this.cook = next % 1;
    }
    this.steamIn -= dt;
    if (this.steamIn <= 0) {
      this.steamIn = 0.083;
      const lifted = this.cook > 0.47 && this.cook < 0.87, p = project(POT.x, POT.y, POT.z), j = this.random() * 2 - 1;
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

  private nuatFrame(): number {
    const n = this.nuat, { look0, step, looks, sips, rest, talk } = art.nuat, blinks = looks + sips;
    if (n.sip > 0) return n.blink && n.sip === 1 ? blinks + 2 : looks + Math.round(n.sip * (sips - 1));
    // He only blinks while his head is still, where a closed-eyes picture exists.
    if (n.blink && Math.abs(n.look - rest) < 0.013) return blinks;
    if (n.blink && Math.abs(n.look - talk) < 0.013) return blinks + 1;
    return Math.max(0, Math.min(looks - 1, Math.round((n.look - look0) / step)));
  }

  private cookFrame(): number {
    const after = art.cookPhases.findIndex((p) => p > this.cook);
    return (after < 0 ? art.cookPhases.length : after) - 1;
  }

  /** Back-to-front, all behind the rider. */
  sprites(): Sprite[] {
    const chest = 0.006 * Math.sin((this.time * 2 * Math.PI) / 3.4);
    const out: Sprite[] = [
      { sheet: 'cook', frame: this.cookFrame(), at: project(STALL.x, STALL.y, 1.3) },
      { sheet: 'nuat', frame: this.nuatFrame(), at: project(NUAT.x, NUAT.y, 0.7), breath: chest, foot: 0.7 * 0.866 * PPU },
    ];
    return out;
  }

  /** The rider, or null while he is away on a trip. */
  figure(): Figure | null {
    const w = this.win;
    if (w.state === 'gone') return null;
    const e = smooth(w.stand), from = w.facing === 'back' ? 270 : 90;
    return {
      pose: { stride: w.stride, stand: e, heading: ((from + (150 - from) * e) * Math.PI) / 180, look: w.look, breath: e * Math.sin((this.time * 2 * Math.PI) / 3.4) },
      at: project(w.x, WIN_Y, roadStep(w.x)),
    };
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
