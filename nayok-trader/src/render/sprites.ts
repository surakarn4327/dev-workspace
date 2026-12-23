import type { Building } from '../core/types.ts';
import { BUILDINGS } from '../core/catalog.ts';
import { Ink, U, iso } from './ink.ts';
import { AWNINGS, COLOR as C, WALLS, tone } from './palette.ts';

/** -1 run down, 0 normal, 1 thriving. Colours stay muted; only the things on show change. */
export type Tier = -1 | 0 | 1;
export type Phase = 0 | 1 | 2; // day, dusk, night

export interface Sprite {
  img: HTMLCanvasElement;
  /** Offset from the tile corner's screen position to the image corner. */
  ox: number;
  oy: number;
  w: number;
  h: number;
}

export type MakeCanvas = (w: number, h: number) => HTMLCanvasElement;

const DETAIL = 2;
const TALL = 4.4;
const NIGHT_SHADE = [0, 0.28, 0.58] as const;

export function nightFill(phase: Phase): string {
  const n = parseInt(C.night.slice(1), 16);
  return `rgba(${n >> 16},${(n >> 8) & 255},${n & 255},${NIGHT_SHADE[phase]})`;
}

/** Draw something of `size` tiles once and keep the picture. */
export function bake(make: MakeCanvas, size: number, seed: number, phase: Phase, draw: (k: Ink) => void): Sprite {
  const pad = 26;
  const w = 2 * size * U + pad * 2;
  const h = size * U + TALL * U + pad;
  const img = make(Math.ceil(w * DETAIL), Math.ceil(h * DETAIL));
  const c = img.getContext('2d')!;
  const ox = -size * U - pad;
  const oy = -TALL * U;
  c.setTransform(DETAIL, 0, 0, DETAIL, -ox * DETAIL, -oy * DETAIL);
  const k = new Ink(c, seed);
  draw(k);
  if (phase > 0) {
    c.globalCompositeOperation = 'source-atop';
    c.fillStyle = nightFill(phase);
    c.fillRect(ox, oy, w, h);
    c.fillStyle = C.lamp;
    c.globalAlpha = phase === 1 ? 0.6 : 0.88;
    for (const face of k.lamps) {
      c.beginPath();
      face.forEach(([x, y], i) => (i ? c.lineTo(x, y) : c.moveTo(x, y)));
      c.fill();
    }
  }
  return { img, ox, oy, w, h };
}

const boards = (k: Ink, x: number, y: number, w: number, z0: number, z1: number): void => {
  k.line(iso(x, y, z0), iso(x + w, y, z1), 4, C.wood);
  k.line(iso(x, y, z1), iso(x + w, y, z0), 4, C.wood);
};

const antenna = (k: Ink, x: number, y: number, z: number): void => {
  k.line(iso(x, y, z), iso(x, y, z + 0.6), 1.6);
  for (let i = 0; i < 4; i++) k.line(iso(x - 0.14 + i * 0.02, y, z + 0.38 + i * 0.07), iso(x + 0.14 - i * 0.02, y, z + 0.38 + i * 0.07), 1.1);
};

const flag = (k: Ink, x: number, y: number, z: number, h: number): void => {
  k.line(iso(x, y, z), iso(x, y, z + h), 1.8);
  const stripes = [C.red, C.white, C.blue, C.blue, C.white, C.red];
  stripes.forEach((s, i) => {
    const [a, b] = iso(x, y, z + h - i * 0.045);
    k.poly([[a, b], [a + 18, b + 3], [a + 18, b + 5.6], [a, b + 2.4]], s, 0);
  });
};

function shophouse(k: Ink, b: Building, tier: Tier): void {
  const mart = b.kind === 'mart';
  const wall = mart ? C.white : WALLS[b.look % WALLS.length]!;
  const h = mart ? 1.35 : 1.7 + (b.look % 3) * 0.35;
  const [x, y, w, d] = [0.06, 0.06, 0.88, 0.7];
  const front = y + d;
  k.box(x, y, w, d, 0, h, wall);
  k.top(x + 0.07, y + 0.07, w - 0.14, d - 0.14, h, tone(wall, 0.9), 1);
  k.box(x + 0.14, y + 0.15, 0.24, 0.24, h, 0.24, C.tank, 1.6);
  if (tier >= 0) antenna(k, x + 0.68, y + 0.25, h);
  const shut = tier < 0 && b.look % 2 === 0;
  k.left(x + 0.08, front, w - 0.16, 0, 0.5, shut ? C.tank : C.dark, 1.6);
  if (shut) for (let i = 1; i < 5; i++) k.line(iso(x + 0.08, front, i * 0.1), iso(x + w - 0.08, front, i * 0.1), 0.9);
  else {
    k.left(x + 0.14, front, 0.26, 0.05, 0.3, C.wood, 1.2);
    k.left(x + 0.5, front, 0.22, 0.05, 0.4, C.blue, 1.2);
    k.lamps.push([iso(x + 0.1, front, 0.34), iso(x + w - 0.1, front, 0.34), iso(x + w - 0.1, front, 0.48), iso(x + 0.1, front, 0.48)]);
  }
  for (let z = 1.1; z + 0.34 < h; z += 0.48) {
    for (let i = 0; i < 2; i++) {
      const wx = x + 0.12 + i * 0.36;
      k.window(wx, front, 0.27, z, z + 0.32, C.glass, !shut && (b.look + i) % 3 !== 0);
      if (shut && i === 0) boards(k, wx, front, 0.27, z, z + 0.32);
    }
    k.windowRight(x + w, y + 0.24, 0.24, z, z + 0.32, tone(C.glass, 0.8), !shut && b.look % 4 === 0);
  }
  k.left(x + 0.02, front + 0.02, w - 0.04, 0.78, 1.02, mart ? C.green : tier > 0 ? C.gold : C.red, 1.6);
  k.sign(x, front + 0.02, w, 0.9, b.name, tier > 0 && !mart ? C.dark : C.white);
  const aw = AWNINGS[b.look % AWNINGS.length]!;
  if (!shut) {
    for (let i = 0; i < 6; i++) {
      const a = x + 0.01 + (i * 0.86) / 6;
      k.poly([iso(a, front, 0.74), iso(a + 0.143, front, 0.74), iso(a + 0.143, front + 0.2, 0.55), iso(a, front + 0.2, 0.55)], i % 2 ? C.white : aw, 1.2);
    }
  }
  if (b.kind === 'noodle') {
    k.box(0.12, 0.8, 0.34, 0.16, 0.08, 0.24, C.red, 1.5);
    k.box(0.17, 0.83, 0.1, 0.1, 0.32, 0.1, C.tank, 1.2);
    const [sx, sy] = iso(0.22, 0.88, 0.55);
    k.line([sx, sy], [sx + 5, sy - 14], 1.6, 'rgba(230,222,200,.75)');
    k.line([sx - 5, sy], [sx - 1, sy - 11], 1.6, 'rgba(230,222,200,.75)');
  }
  if (tier > 0) for (const px of [0.6, 0.8]) k.blob(px, 0.9, 0.1, 5, C.leaf);
  if (tier < 0) {
    k.line(iso(x + w, y + 0.2, h * 0.9), iso(x + w, y + 0.42, h * 0.55), 1.6);
    k.line(iso(x + w, y + 0.42, h * 0.55), iso(x + w, y + 0.32, h * 0.35), 1.4);
    k.blob(0.8, 0.92, 0.05, 6, C.dark);
  }
}

function house(k: Ink, b: Building, tier: Tier): void {
  const wall = b.look % 2 ? C.wood : WALLS[b.look % WALLS.length]!;
  k.box(0.16, 0.14, 0.62, 0.6, 0, 0.72, wall);
  k.left(0.4, 0.74, 0.18, 0, 0.44, C.dark, 1.4);
  k.window(0.2, 0.74, 0.15, 0.26, 0.52, C.glass, tier >= 0 || b.look % 3 === 0);
  k.window(0.61, 0.74, 0.13, 0.26, 0.52, C.glass, tier >= 0);
  if (tier < 0) boards(k, 0.61, 0.74, 0.13, 0.26, 0.52);
  k.windowRight(0.78, 0.3, 0.2, 0.26, 0.52, tone(C.glass, 0.8), b.look % 2 === 0);
  k.gable(0.08, 0.06, 0.78, 0.78, 0.7, 0.46, b.look % 3 ? C.rust : C.roof, tone(wall, 0.9));
  if (tier < 0) k.top(0.6, 0.4, 0.14, 0.2, 0.96, C.tank, 1.2);
  antenna(k, 0.44, 0.3, 1.1);
  k.blob(0.88, 0.6, 0.12, 7, C.wood); // water jar
  if (tier > 0) k.blob(0.16, 0.9, 0.1, 6, C.leaf);
}

function govhouse(k: Ink, tier: Tier): void {
  k.box(0.08, 0.08, 1.84, 1.6, 0, 0.14, C.white);
  k.box(0.18, 0.18, 1.64, 1.3, 0.14, 1.05, C.white);
  for (let i = 0; i < 6; i++) k.window(0.28 + i * 0.26, 1.48, 0.15, 0.78, 1.04, C.glass, true);
  k.box(0.68, 1.48, 0.62, 0.2, 0.14, 0.1, C.walk, 1.4);
  for (let i = 0; i < 4; i++) k.box(0.7 + i * 0.17, 1.58, 0.07, 0.07, 0.24, 0.62, C.white, 1.3);
  k.poly([iso(0.64, 1.68, 0.86), iso(1.34, 1.68, 0.86), iso(0.99, 1.68, 1.2)], C.white);
  k.left(0.9, 1.49, 0.2, 0.14, 0.62, C.wood, 1.4);
  for (let i = 0; i < 4; i++) k.windowRight(1.82, 0.3 + i * 0.28, 0.16, 0.5, 0.95, tone(C.glass, 0.8), true);
  k.gable(0.68, 0.3, 0.66, 1.1, 1.19, 0.5, C.roof, C.gold);
  flag(k, 1.01, 0.5, 1.6, 0.9);
  if (tier < 0) k.line(iso(0.3, 1.48, 1.15), iso(0.42, 1.48, 0.7), 1.6);
}

/** Open-topped treasury, so the pile inside can be seen rising and falling. */
function vault(k: Ink, fill: number): void {
  k.box(0.1, 0.1, 1.8, 1.8, 0, 0.12, C.walk);
  const [x, y, w, z, h] = [0.2, 0.2, 1.6, 0.12, 0.95];
  k.top(x, y, w, w, z, C.dark);
  k.poly([iso(x, y, z), iso(x + w, y, z), iso(x + w, y, z + h), iso(x, y, z + h)], tone(C.tank, 0.7));
  k.poly([iso(x, y, z), iso(x, y + w, z), iso(x, y + w, z + h), iso(x, y, z + h)], tone(C.tank, 0.85));
  for (let i = 0; i < 5; i++) {
    for (let j = 0; j < 5; j++) {
      const level = Math.max(0, fill * 1.25 - (i + j) * 0.035 + (k.r() - 0.5) * 0.12);
      if (level > 0.05) k.box(x + 0.08 + i * 0.29, y + 0.08 + j * 0.29, 0.25, 0.2, z, level, (i + j) % 3 ? C.green : C.gold, 1.1);
    }
  }
  // Low front walls keep the pile in view.
  k.left(x, y + w, w, z, z + 0.42, C.tank);
  k.right(x + w, y, w, z, z + 0.42, tone(C.tank, 0.72));
  k.left(x + 0.45, y + w + 0.01, 0.7, 0.14, 0.5, C.red, 1.8);
  k.sign(x + 0.45, y + w + 0.01, 0.7, 0.33, 'คลังเงิน', C.white, 13);
  for (const [a, b] of [[x, y + w], [x + w, y + w], [x + w, y]] as const) k.box(a - 0.07, b - 0.07, 0.14, 0.14, z, 0.8, C.tank, 1.5);
}

function ruin(k: Ink): void {
  k.box(0.1, 0.1, 1.75, 1.75, 0, 0.1, C.walk);
  for (let f = 0; f < 3; f++) {
    const z = 0.1 + f * 0.75;
    const n = f === 2 ? 2 : 3;
    for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) k.box(0.2 + i * 0.66, 0.2 + j * 0.66, 0.12, 0.12, z, 0.68, C.tank, 1.4);
    if (f < 2) k.box(0.14, 0.14, f ? 1.2 : 1.6, f ? 1.2 : 1.6, z + 0.68, 0.07, C.walk, 1.6);
  }
  for (let i = 0; i < 5; i++) k.line(iso(0.3 + i * 0.2, 0.3, 2.3), iso(0.32 + i * 0.2, 0.3, 2.6 + k.r() * 0.2), 1.3, C.rust);
  k.left(0.35, 1.86, 1.0, 0.25, 0.62, C.gold, 1.8);
  k.sign(0.35, 1.86, 1.0, 0.44, 'โครงการ 100 ล้าน', C.dark, 12);
  k.blob(1.7, 1.6, 0.12, 9, C.leaf);
  k.blob(0.25, 1.75, 0.12, 7, C.leaf);
}

function temple(k: Ink): void {
  k.box(0.1, 0.06, 1.75, 1.85, 0, 0.12, C.white);
  k.box(0.35, 0.22, 1.2, 1.35, 0.12, 0.8, C.white);
  for (let i = 0; i < 4; i++) k.windowRight(1.55, 0.34 + i * 0.3, 0.14, 0.28, 0.72, C.gold, true);
  k.left(0.8, 1.57, 0.3, 0.12, 0.72, C.red, 1.6);
  for (const x of [0.42, 1.34]) k.left(x, 1.57, 0.14, 0.12, 0.92, C.gold, 1.3);
  const roof = (e: number, y0: number, y1: number, z: number, h: number, fill: string): void => {
    k.gable(0.35 - e, y0, 1.2 + 2 * e, y1 - y0, z, h, fill, C.gold);
    k.poly([iso(0.5 - e * 0.5, y1, z + 0.05), iso(1.4 + e * 0.5, y1, z + 0.05), iso(0.95, y1, z + h * 0.76)], C.red, 1.2);
    const [a, b] = iso(0.95, y1, z + h);
    k.poly([[a - 3, b], [a - 7, b - 12], [a, b - 25], [a - 1, b - 10], [a + 4, b]], C.gold, 1.3);
  };
  roof(0.16, 0.12, 1.72, 0.9, 0.6, C.roof);
  roof(-0.04, 0.3, 1.5, 1.24, 0.62, C.green);
}

function market(k: Ink, tier: Tier): void {
  k.box(0.06, 0.06, 1.88, 1.88, 0, 0.06, C.walk);
  const tops = [C.red, C.blue, C.green, C.gold, C.orange, C.roof];
  for (let s = 0; s < 6; s++) {
    for (let i = 0; i < 3; i++) {
      const j = s - i;
      if (j < 0 || j > 2 || (tier < 0 && (i * 2 + j) % 3 === 1)) continue;
      const [x, y] = [0.18 + i * 0.6, 0.18 + j * 0.6];
      k.box(x, y, 0.42, 0.28, 0.06, 0.2, C.wood, 1.3);
      for (let q = 0; q < 3; q++) k.blob(x + 0.08 + q * 0.13, y + 0.14, 0.3, 4.5, [C.orange, C.leaf, C.red][(q + i + j) % 3]!);
      k.umbrella(x + 0.21, y + 0.1, 0.72, 0.3, tops[(i * 3 + j) % 6]!, C.white);
    }
  }
}

function school(k: Ink): void {
  k.top(0.05, 0.05, 1.9, 1.9, 0.01, C.mark, 1.4);
  k.box(0.12, 0.1, 1.75, 0.62, 0, 1.3, C.white);
  for (let f = 0; f < 2; f++) for (let i = 0; i < 6; i++) k.window(0.2 + i * 0.28, 0.72, 0.18, 0.2 + f * 0.62, 0.52 + f * 0.62, C.glass, false);
  k.left(0.12, 0.74, 1.75, 0.62, 0.7, C.wood, 1.2);
  k.gable(0.06, 0.04, 1.86, 0.74, 1.3, 0.42, C.rust, C.white);
  k.sign(0.55, 0.8, 0.9, 1.42, 'โรงเรียน', C.dark, 15);
  flag(k, 1.0, 1.35, 0, 1.5);
  k.tree(0.35, 1.6, 0.9);
  k.tree(1.7, 1.6, 0.9);
}

function hospital(k: Ink): void {
  k.box(0.08, 0.08, 1.84, 1.8, 0, 0.08, C.walk);
  k.box(0.2, 0.15, 1.6, 1.1, 0.08, 1.75, C.white);
  for (let f = 0; f < 3; f++) {
    for (let i = 0; i < 5; i++) k.window(0.3 + i * 0.3, 1.25, 0.2, 0.45 + f * 0.46, 0.74 + f * 0.46, C.glass, (f + i) % 2 === 0);
    for (let i = 0; i < 3; i++) k.windowRight(1.8, 0.28 + i * 0.32, 0.18, 0.45 + f * 0.46, 0.74 + f * 0.46, tone(C.glass, 0.8), i !== 1);
  }
  k.box(0.65, 1.25, 0.7, 0.4, 0.3, 0.08, C.green, 1.6);
  k.left(0.8, 1.26, 0.4, 0.08, 0.32, C.dark, 1.3);
  k.box(0.7, 0.5, 0.6, 0.4, 1.83, 0.5, C.white, 1.8);
  k.left(0.95, 0.91, 0.1, 1.9, 2.26, C.green, 1);
  k.left(0.84, 0.91, 0.32, 2.03, 2.13, C.green, 1);
}

function police(k: Ink): void {
  k.box(0.08, 0.08, 0.84, 0.72, 0, 1.0, '#8f6a5c');
  k.left(0.38, 0.8, 0.22, 0, 0.44, C.dark, 1.4);
  k.window(0.14, 0.8, 0.18, 0.2, 0.44, C.glass, true);
  k.window(0.66, 0.8, 0.18, 0.2, 0.44, C.glass, true);
  k.left(0.1, 0.82, 0.8, 0.6, 0.86, C.white, 1.5);
  k.sign(0.1, 0.82, 0.8, 0.73, 'ตำรวจ', C.red, 13);
  flag(k, 0.7, 0.3, 1, 0.8);
}

function park(k: Ink): void {
  k.top(0.05, 0.05, 0.9, 0.9, 0.02, C.leaf, 1.5);
  k.top(0.5, 0.5, 0.34, 0.3, 0.03, C.water, 1.3);
  k.tree(0.28, 0.25, 0.9);
  k.tree(0.72, 0.22, 0.75);
  k.box(0.14, 0.66, 0.26, 0.08, 0.1, 0.03, C.wood, 1.3);
  k.tree(0.2, 0.88, 0.55);
}

export function drawBuilding(k: Ink, b: Building, tier: Tier, fill: number): void {
  switch (b.kind) {
    case 'house': return house(k, b, tier);
    case 'shop': case 'noodle': case 'mart': return shophouse(k, b, tier);
    case 'govhouse': return govhouse(k, tier);
    case 'vault': return vault(k, fill);
    case 'ruin': return ruin(k);
    case 'temple': return temple(k);
    case 'market': return market(k, tier);
    case 'school': return school(k);
    case 'hospital': return hospital(k);
    case 'police': return police(k);
    case 'park': return park(k);
  }
}

/** Keeps one picture per look; forgets everything once it grows too large. */
export class SpriteBook {
  private readonly shelf = new Map<string, Sprite>();
  private readonly make: MakeCanvas;

  constructor(make: MakeCanvas) {
    this.make = make;
  }

  clear(): void {
    this.shelf.clear();
  }

  private take(key: string, bakeIt: () => Sprite): Sprite {
    let s = this.shelf.get(key);
    if (!s) {
      if (this.shelf.size > 260) this.shelf.clear();
      s = bakeIt();
      this.shelf.set(key, s);
    }
    return s;
  }

  building(b: Building, tier: Tier, fill: number, phase: Phase): Sprite {
    const f = b.kind === 'vault' ? Math.round(fill * 12) / 12 : 0;
    return this.take(`b${b.id}:${tier}:${f}:${phase}`, () =>
      bake(this.make, BUILDINGS[b.kind].size, b.look + 1, phase, (k) => drawBuilding(k, b, tier, f)));
  }

  tree(look: number, phase: Phase): Sprite {
    return this.take(`t${look}:${phase}`, () => bake(this.make, 1, look + 1, phase, (k) => {
      k.tree(0.45, 0.5, 0.85 + look * 0.08);
      if (look % 2) k.tree(0.78, 0.72, 0.6);
    }));
  }

  booth(phase: Phase): Sprite {
    return this.take(`booth:${phase}`, () => bake(this.make, 1, 5, phase, (k) => {
      k.box(0.36, 0.36, 0.26, 0.26, 0, 0.72, C.blue, 1.6);
      k.window(0.4, 0.62, 0.18, 0.14, 0.52, C.paper, true);
      k.windowRight(0.62, 0.4, 0.18, 0.14, 0.52, C.white, true);
      k.sign(0.34, 0.63, 0.3, 0.62, 'โทร', C.white, 8);
    }));
  }

  /** Vehicles face along +x or +y; opposite headings share a picture. */
  vehicle(kind: 'bus' | 'tuktuk', alongX: boolean, phase: Phase): Sprite {
    return this.take(`v${kind}${alongX}:${phase}`, () => bake(this.make, 1, 3, phase, (k) => {
      const long = kind === 'bus' ? 0.8 : 0.36;
      const wide = kind === 'bus' ? 0.26 : 0.2;
      const [w, d] = alongX ? [long, wide] : [wide, long];
      const [x, y] = [0.5 - w / 2, 0.5 - d / 2];
      if (kind === 'bus') {
        k.box(x, y, w, d, 0.06, 0.2, C.red, 1.5);
        k.box(x, y, w, d, 0.26, 0.2, C.white, 1.5);
        for (let i = 0; i < 5; i++) {
          if (alongX) k.window(x + 0.05 + i * 0.15, y + d, 0.1, 0.29, 0.41, C.glass, true);
          else k.windowRight(x + w, y + 0.05 + i * 0.15, 0.1, 0.29, 0.41, C.glass, true);
        }
      } else {
        k.box(x, y, w, d, 0.05, 0.14, C.blue, 1.4);
        for (const [a, b] of [[x, y], [x + w, y], [x, y + d], [x + w, y + d]] as const) k.line(iso(a, b, 0.18), iso(a, b, 0.4), 1.5);
        k.box(x - 0.02, y - 0.02, w + 0.04, d + 0.04, 0.4, 0.05, C.gold, 1.4);
      }
    }));
  }
}
