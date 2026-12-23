import type { Building, Citizen, GameState } from '../core/types.ts';
import { BUILDINGS } from '../core/catalog.ts';
import { MAP, buildingAt, lotProblem, roadsBeside, tileAt } from '../core/city.ts';
import type { Agent, Crowd } from '../core/agents.ts';
import { ledger } from '../core/ledger.ts';
import { clamp } from '../core/util.ts';
import type { Ctx } from './ink.ts';
import { Ink, U, iso } from './ink.ts';
import { COLOR as C, FONT_BODY, INK, SHIRTS } from './palette.ts';
import type { MakeCanvas, Phase, Sprite, Tier } from './sprites.ts';
import { SpriteBook, nightFill } from './sprites.ts';

export interface Avatar {
  x: number;
  y: number;
  path: [number, number][];
}

export interface Vehicle {
  kind: 'bus' | 'tuktuk';
  x: number;
  y: number;
  path: [number, number][];
  alongX: boolean;
}

export interface Ghost {
  x: number;
  y: number;
  size: 1 | 2;
  road: boolean;
}

export interface Scene {
  state: GameState;
  crowd: Crowd;
  mayor: Avatar;
  vehicles: Vehicle[];
  ghost: Ghost | null;
  selected: number | null;
  time: number;
  hour: number;
}

export type Hit = { kind: 'citizen'; id: number } | { kind: 'building'; id: number } | { kind: 'tile'; x: number; y: number };

interface Placed {
  depth: number;
  draw: () => void;
}

export const phaseOf = (hour: number): Phase => (hour >= 19 || hour < 5.5 ? 2 : hour >= 17.5 || hour < 6.5 ? 1 : 0);
export const tierOf = (prosperity: number): Tier => (prosperity < 38 ? -1 : prosperity >= 72 ? 1 : 0);

const GROUND_DETAIL = 1.5;
/** Fixed pseudo-random number for a tile, so trees stay where they are. */
function scatter(x: number, y: number): number {
  let h = Math.imul(x + 1, 374761393) + Math.imul(y + 1, 668265263);
  h = Math.imul(h ^ (h >>> 13), 1274126177);
  return (h ^ (h >>> 16)) >>> 0;
}

export class CityView {
  camX = 0;
  camY = (MAP * U) / 2;
  zoom = 0.9;
  private readonly make: MakeCanvas;
  private readonly book: SpriteBook;
  private ground: HTMLCanvasElement | null = null;
  private groundKey = '';
  private shown: { b: Building; s: Sprite; px: number; py: number }[] = [];

  constructor(make: MakeCanvas) {
    this.make = make;
    this.book = new SpriteBook(make);
  }

  /** Redraw everything, e.g. after the sign font has loaded. */
  refresh(): void {
    this.book.clear();
    this.groundKey = '';
  }

  toWorld(sx: number, sy: number, w: number, h: number): [number, number] {
    return [(sx - w / 2) / this.zoom + this.camX, (sy - h / 2) / this.zoom + this.camY];
  }

  tileUnder(sx: number, sy: number, w: number, h: number): [number, number] {
    const [px, py] = this.toWorld(sx, sy, w, h);
    return [Math.floor(py / U + px / (2 * U)), Math.floor(py / U - px / (2 * U))];
  }

  clampCamera(): void {
    this.zoom = clamp(this.zoom, 0.35, 2.4);
    this.camX = clamp(this.camX, -MAP * U * 0.8, MAP * U * 0.8);
    this.camY = clamp(this.camY, 0, MAP * U);
  }

  private bakeGround(s: GameState, phase: Phase, littered: boolean): void {
    const key = `${phase}${littered}${s.tiles.join('')}`;
    if (this.ground && key === this.groundKey) return;
    this.groundKey = key;
    const w = 2 * MAP * U + 40;
    const h = MAP * U + 90;
    this.ground ??= this.make(Math.ceil(w * GROUND_DETAIL), Math.ceil(h * GROUND_DETAIL));
    const c = this.ground.getContext('2d')!;
    c.setTransform(1, 0, 0, 1, 0, 0);
    c.globalCompositeOperation = 'source-over';
    c.clearRect(0, 0, this.ground.width, this.ground.height);
    c.setTransform(GROUND_DETAIL, 0, 0, GROUND_DETAIL, (MAP * U + 20) * GROUND_DETAIL, 20 * GROUND_DETAIL);
    const k = new Ink(c, 42);
    k.box(0, 0, MAP, MAP, -0.9, 0.9, C.ground, 3);
    for (let y = 0; y < MAP; y++) {
      for (let x = 0; x < MAP; x++) {
        const t = tileAt(s, x, y);
        if (t === 'w') {
          k.top(x, y, 1, 1, 0, C.water, 0);
          for (let i = 0; i < 2; i++) {
            const [a, b] = [x + 0.2 + k.r() * 0.4, y + 0.15 + i * 0.4 + k.r() * 0.2];
            k.line(iso(a, b), iso(a, b + 0.3), 1.2, C.ripple);
          }
        } else if (t === 'r') k.top(x, y, 1, 1, 0, C.road, 0);
        else {
          for (let i = 0; i < 3; i++) {
            const [px, py] = iso(x + 0.1 + k.r() * 0.8, y + 0.1 + k.r() * 0.8);
            k.line([px, py], [px - 2, py - 5], 0.9, C.soil);
            k.line([px, py], [px + 2, py - 5], 0.9, C.soil);
          }
        }
      }
    }
    for (let y = 0; y < MAP; y++) {
      for (let x = 0; x < MAP; x++) {
        const t = tileAt(s, x, y);
        if (t === 'w' && tileAt(s, x - 1, y) !== 'w') {
          k.top(x - 0.1, y, 0.14, 1, 0, C.walk, 0);
          k.line(iso(x + 0.04, y), iso(x + 0.04, y + 1), 2.2);
        }
        if (t !== 'r') continue;
        const n = [tileAt(s, x, y - 1) === 'r', tileAt(s, x + 1, y) === 'r', tileAt(s, x, y + 1) === 'r', tileAt(s, x - 1, y) === 'r'] as const;
        const p = 0.13;
        if (!n[0]) { k.top(x, y, 1, p, 0, C.walk, 0); k.line(iso(x, y + p), iso(x + 1, y + p), 1.2); k.line(iso(x, y), iso(x + 1, y), 1.6); }
        if (!n[2]) { k.top(x, y + 1 - p, 1, p, 0, C.walk, 0); k.line(iso(x, y + 1 - p), iso(x + 1, y + 1 - p), 1.2); k.line(iso(x, y + 1), iso(x + 1, y + 1), 1.6); }
        if (!n[3]) { k.top(x, y, p, 1, 0, C.walk, 0); k.line(iso(x + p, y), iso(x + p, y + 1), 1.2); k.line(iso(x, y), iso(x, y + 1), 1.6); }
        if (!n[1]) { k.top(x + 1 - p, y, p, 1, 0, C.walk, 0); k.line(iso(x + 1 - p, y), iso(x + 1 - p, y + 1), 1.2); k.line(iso(x + 1, y), iso(x + 1, y + 1), 1.6); }
        if (n[1] && n[3] && !n[0] && !n[2]) k.line(iso(x + 0.25, y + 0.5), iso(x + 0.7, y + 0.5), 2, C.mark);
        if (n[0] && n[2] && !n[1] && !n[3]) k.line(iso(x + 0.5, y + 0.25), iso(x + 0.5, y + 0.7), 2, C.mark);
        if (littered && scatter(x, y) % 3 === 0) {
          for (let i = 0; i < 3; i++) k.top(x + 0.15 + k.r() * 0.6, y + 0.15 + k.r() * 0.6, 0.08, 0.06, 0, i ? C.paper : C.red, 0.9);
        }
      }
    }
    if (phase > 0) {
      c.globalCompositeOperation = 'source-atop';
      c.fillStyle = nightFill(phase);
      c.fillRect(-w, -40, w * 2, h * 2);
    }
  }

  draw(c: Ctx, w: number, h: number, dpr: number, sc: Scene): void {
    const { state: s } = sc;
    const book = ledger(s);
    const phase = phaseOf(sc.hour);
    const tier = tierOf(book.prosperity);
    this.bakeGround(s, phase, tier < 0 && !s.policies.includes('cleancity'));

    c.setTransform(1, 0, 0, 1, 0, 0);
    c.fillStyle = C.table;
    c.fillRect(0, 0, w * dpr, h * dpr);
    if (phase) {
      c.fillStyle = nightFill(phase);
      c.fillRect(0, 0, w * dpr, h * dpr);
    }
    const z = this.zoom * dpr;
    c.setTransform(z, 0, 0, z, (w / 2) * dpr - this.camX * z, (h / 2) * dpr - this.camY * z);
    c.drawImage(this.ground!, -MAP * U - 20, -20, this.ground!.width / GROUND_DETAIL, this.ground!.height / GROUND_DETAIL);

    const items: Placed[] = [];
    const put = (sp: Sprite, x: number, y: number, depth: number): void => {
      const [px, py] = iso(x, y);
      items.push({ depth, draw: () => c.drawImage(sp.img, px + sp.ox, py + sp.oy, sp.w, sp.h) });
    };

    const vault = s.buildings.find((b) => b.kind === 'vault');
    const taken = new Set<number>();
    const fill = clamp(book.index / 2, 0, 1);
    this.shown = [];
    for (const b of s.buildings) {
      const n = BUILDINGS[b.kind].size;
      for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) taken.add((b.y + j) * 100 + b.x + i);
      const sp = this.book.building(b, tier, fill, phase);
      const [px, py] = iso(b.x, b.y);
      this.shown.push({ b, s: sp, px, py });
      put(sp, b.x, b.y, b.x + b.y + n);
    }
    const poles: [number, number][][] = [[], []];
    for (let y = 0; y < MAP; y++) {
      for (let x = 0; x < MAP; x++) {
        if (tileAt(s, x, y) === 'g' && !taken.has(y * 100 + x)) {
          const r = scatter(x, y) % 100;
          const street = roadsBeside(s, x, y, 1).length > 0;
          // Nothing tall right in front of the vault: its pile must stay visible.
          const hidesVault = vault !== undefined && x >= vault.x && y >= vault.y && x <= vault.x + 3 && y <= vault.y + 3;
          if (!hidesVault && (street ? r < 7 : r < 34)) put(this.book.tree(r % 4, phase), x, y, x + y + 1);
          else if (street && r > 93) put(this.book.booth(phase), x, y, x + y + 1);
        }
        if (tileAt(s, x, y) !== 'r') continue;
        if (y === 11 && x % 3 === 0) poles[0]!.push([x, y]);
        if (x === 11 && y % 3 === 0) poles[1]!.push([x, y]);
      }
    }
    for (const row of poles) {
      for (const [x, y] of row) {
        items.push({ depth: x + y + 0.1, draw: () => {
          const [a, b] = iso(x + 0.06, y + 0.06);
          c.fillStyle = C.pole; c.strokeStyle = INK; c.lineWidth = 1.2;
          c.beginPath(); c.rect(a - 2.2, b - 1.95 * U, 4.4, 1.95 * U); c.fill(); c.stroke();
          c.lineWidth = 2.6; c.beginPath(); c.moveTo(a - 10, b - 1.84 * U); c.lineTo(a + 10, b - 1.76 * U); c.stroke();
        } });
      }
    }
    for (const v of sc.vehicles) put(this.book.vehicle(v.kind, v.alongX, phase), v.x, v.y, v.x + v.y + 1);

    const talking: { x: number; y: number; text: string }[] = [];
    const mayorAt: [number, number] = [sc.mayor.x + 0.5, sc.mayor.y + 0.5];
    items.push({ depth: mayorAt[0] + mayorAt[1], draw: () => person(c, ...iso(...mayorAt), sc.time, sc.mayor.path.length > 0, { shirt: C.white, pants: C.dark, mayor: true }) });
    for (const citizen of s.citizens) {
      const a = sc.crowd.agents.get(citizen.id);
      if (!a || a.inside !== null) continue;
      const [tx, ty] = streetSpot(a);
      const [px, py] = iso(tx, ty);
      items.push({ depth: tx + ty, draw: () => person(c, px, py, sc.time + citizen.id, a.path.length > 0, lookOf(citizen, a, sc.selected === citizen.id)) });
      if (a.sayLeft > 0) talking.push({ x: px, y: py - 34, text: a.say });
    }
    items.sort((p, q) => p.depth - q.depth);
    for (const it of items) it.draw();

    c.strokeStyle = INK;
    c.lineWidth = 1;
    for (const row of poles) {
      for (let i = 1; i < row.length; i++) {
        const [x0, y0] = iso(row[i - 1]![0] + 0.06, row[i - 1]![1] + 0.06, 1.78);
        const [x1, y1] = iso(row[i]![0] + 0.06, row[i]![1] + 0.06, 1.78);
        for (let j = -1; j <= 1; j++) {
          c.beginPath(); c.moveTo(x0 + j * 8, y0 + j * 3);
          c.quadraticCurveTo((x0 + x1) / 2 + j * 8, (y0 + y1) / 2 + 15 + j * 6, x1 + j * 8, y1 + j * 3); c.stroke();
        }
      }
    }
    if (sc.ghost) this.drawGhost(c, s, sc.ghost);
    for (const t of talking) bubble(c, t.x, t.y, t.text, this.zoom);
  }

  private drawGhost(c: Ctx, s: GameState, g: Ghost): void {
    const ok = g.road
      ? tileAt(s, g.x, g.y) === 'g' && !buildingAt(s, g.x, g.y) && roadsBeside(s, g.x, g.y, 1).length > 0
      : lotProblem(s, g.x, g.y, g.size) === null;
    c.beginPath();
    for (const [i, p] of [iso(g.x, g.y), iso(g.x + g.size, g.y), iso(g.x + g.size, g.y + g.size), iso(g.x, g.y + g.size)].entries()) {
      if (i) c.lineTo(...p); else c.moveTo(...p);
    }
    c.closePath();
    c.globalAlpha = 0.6;
    c.fillStyle = ok ? C.gold : C.red;
    c.fill();
    c.globalAlpha = 1;
    c.strokeStyle = INK;
    c.lineWidth = 3;
    c.stroke();
  }

  hit(sx: number, sy: number, w: number, h: number, sc: Scene): Hit {
    const [px, py] = this.toWorld(sx, sy, w, h);
    let best: { id: number; d: number } | null = null;
    for (const a of sc.crowd.agents.values()) {
      if (a.inside !== null) continue;
      const [ax, ay] = iso(...streetSpot(a));
      const d = Math.hypot(ax - px, ay - 13 - py);
      if (d < 18 && (!best || d < best.d)) best = { id: a.id, d };
    }
    if (best) return { kind: 'citizen', id: best.id };
    const front = [...this.shown].sort((a, b) => b.b.x + b.b.y + BUILDINGS[b.b.kind].size - (a.b.x + a.b.y + BUILDINGS[a.b.kind].size));
    for (const q of front) {
      const [ix, iy] = [px - q.px - q.s.ox, py - q.py - q.s.oy];
      if (ix < 0 || iy < 0 || ix >= q.s.w || iy >= q.s.h) continue;
      const k = q.s.img.width / q.s.w;
      if (q.s.img.getContext('2d')!.getImageData(Math.floor(ix * k), Math.floor(iy * k), 1, 1).data[3]! > 40) return { kind: 'building', id: q.b.id };
    }
    const [x, y] = this.tileUnder(sx, sy, w, h);
    return { kind: 'tile', x, y };
  }
}

/** People keep to their own strip of the street instead of walking in one line. */
function streetSpot(a: Agent): [number, number] {
  return [a.x + 0.22 + ((a.id * 37) % 56) / 100, a.y + 0.22 + ((a.id * 53) % 56) / 100];
}

interface Look {
  shirt: string;
  pants: string;
  mayor?: boolean;
  bike?: boolean;
  sign?: boolean;
  selected?: boolean;
}

function lookOf(c: Citizen, a: Agent, selected: boolean): Look {
  return {
    shirt: c.job === 'win' ? C.orange : SHIRTS[c.look % SHIRTS.length]!,
    pants: c.look % 2 ? C.cloth : C.dark,
    bike: c.job === 'win' && a.act === 'ride',
    sign: a.act === 'protest',
    selected,
  };
}

function person(c: Ctx, x: number, y: number, time: number, moving: boolean, look: Look): void {
  const step = moving ? Math.sin(time * 9) * 3 : 0;
  c.lineJoin = 'round';
  c.lineWidth = 1.5;
  c.strokeStyle = INK;
  const shape = (fill: string, path: () => void): void => { c.beginPath(); path(); c.fillStyle = fill; c.fill(); c.stroke(); };
  c.fillStyle = 'rgba(0,0,0,.28)';
  c.beginPath(); c.ellipse(x, y, look.bike ? 14 : 8, 3.6, 0, 0, Math.PI * 2); c.fill();
  if (look.selected || look.mayor) {
    c.save(); c.strokeStyle = look.mayor ? C.gold : C.red; c.lineWidth = 2;
    c.beginPath(); c.ellipse(x, y, 13, 6, 0, 0, Math.PI * 2); c.stroke(); c.restore();
  }
  let up = 0;
  if (look.bike) {
    for (const d of [-9, 9]) shape(C.dark, () => c.arc(x + d, y - 4, 4.4, 0, Math.PI * 2));
    shape(C.red, () => { c.moveTo(x - 10, y - 7); c.lineTo(x + 8, y - 7); c.lineTo(x + 10, y - 14); c.lineTo(x + 5, y - 11); c.lineTo(x - 11, y - 11); c.closePath(); });
    up = 6;
  } else {
    shape(look.pants, () => c.rect(x - 4.4 + step * 0.4, y - 9, 3.7, 9));
    shape(look.pants, () => c.rect(x + 0.7 - step * 0.4, y - 9, 3.7, 9));
  }
  shape(look.shirt, () => { c.moveTo(x - 4.6, y - 20 - up); c.lineTo(x + 4.6, y - 20 - up); c.lineTo(x + 5.8, y - 8 - up); c.lineTo(x - 5.8, y - 8 - up); c.closePath(); });
  if (look.mayor) {
    c.fillStyle = C.red;
    c.fillRect(x - 1, y - 20, 2, 8);
  }
  shape(C.skin, () => c.arc(x, y - 25 - up, 5.7, 0, Math.PI * 2));
  shape(look.bike ? C.orange : C.dark, () => { c.arc(x, y - 26 - up, 5.8, Math.PI, 0); c.closePath(); });
  c.fillStyle = C.paper;
  for (const d of [-2.1, 2.1]) { c.beginPath(); c.arc(x + d, y - 23.8 - up, 1.5, 0, Math.PI * 2); c.fill(); }
  if (look.sign) {
    c.beginPath(); c.moveTo(x + 7, y - 12); c.lineTo(x + 7, y - 34); c.stroke();
    shape(C.paper, () => c.rect(x - 2, y - 46, 19, 13));
    c.beginPath(); c.moveTo(x + 1, y - 42); c.lineTo(x + 14, y - 42); c.moveTo(x + 1, y - 38); c.lineTo(x + 11, y - 38); c.stroke();
  }
}

function bubble(c: Ctx, x: number, y: number, text: string, zoom: number): void {
  const size = clamp(13 / zoom, 9, 26);
  c.font = `600 ${size}px ${FONT_BODY}`;
  const w = c.measureText(text).width + size * 1.2;
  const h = size * 1.9;
  const top = y - h - size * 0.6;
  c.beginPath();
  c.moveTo(x - w / 2, top + 2); c.lineTo(x + w / 2 - 2, top - 1); c.lineTo(x + w / 2, top + h); c.lineTo(x + size * 0.4, top + h - 1);
  c.lineTo(x, y); c.lineTo(x - size * 0.4, top + h); c.lineTo(x - w / 2 + 2, top + h - 2);
  c.closePath();
  c.fillStyle = C.paper; c.fill();
  c.strokeStyle = INK; c.lineWidth = size / 8; c.stroke();
  c.fillStyle = INK; c.textAlign = 'center'; c.textBaseline = 'middle';
  c.fillText(text, x, top + h / 2);
}
