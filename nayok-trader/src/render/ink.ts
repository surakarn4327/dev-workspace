import { FONT_SIGN, INK, tone } from './palette.ts';

/** Half the screen width of one tile, also the height of one unit. */
export const U = 48;

export type Ctx = CanvasRenderingContext2D;
type Pt = readonly [number, number];

/** Tile space to screen space, before the camera. */
export const iso = (x: number, y: number, z = 0): [number, number] => [(x - y) * U, ((x + y) * U) / 2 - z * U];

/**
 * Hand-inked drawing in isometric space: wobbly double outlines and hatched
 * shade on the right face. Seeded, so the same thing always looks the same.
 */
export class Ink {
  readonly c: Ctx;
  private seed: number;
  /** Faces to light up at night, in screen space. */
  readonly lamps: Pt[][] = [];

  constructor(c: Ctx, seed: number) {
    this.c = c;
    this.seed = (seed * 7919 + 13) % 2147483647 || 1;
    c.lineJoin = 'round';
    c.lineCap = 'round';
  }

  r(): number {
    this.seed = (this.seed * 16807) % 2147483647;
    return this.seed / 2147483647;
  }

  private wob(k: number): number {
    return (this.r() - 0.5) * k;
  }

  poly(pts: readonly Pt[], fill: string, width = 2): void {
    const { c } = this;
    const trace = (j: number): void => {
      c.beginPath();
      pts.forEach(([x, y], i) => (i ? c.lineTo(x + this.wob(j), y + this.wob(j)) : c.moveTo(x + this.wob(j), y + this.wob(j))));
      c.closePath();
    };
    trace(width ? 2 : 0);
    c.fillStyle = fill;
    c.fill();
    if (!width) return;
    c.strokeStyle = INK;
    c.lineWidth = width;
    c.stroke();
    if (width >= 1.8) {
      trace(3);
      c.lineWidth = 0.7;
      c.stroke();
    }
  }

  line(a: Pt, b: Pt, width = 1.2, color: string = INK): void {
    const { c } = this;
    c.beginPath();
    c.moveTo(a[0], a[1]);
    c.quadraticCurveTo((a[0] + b[0]) / 2 + this.wob(3), (a[1] + b[1]) / 2 + this.wob(3), b[0], b[1]);
    c.strokeStyle = color;
    c.lineWidth = width;
    c.stroke();
  }

  /** Face looking down-left (towards +y), at depth y. */
  left(x: number, y: number, w: number, z0: number, z1: number, fill: string, width = 1.6): void {
    this.poly([iso(x, y, z0), iso(x + w, y, z0), iso(x + w, y, z1), iso(x, y, z1)], fill, width);
  }

  /** Face looking down-right (towards +x), at x. */
  right(x: number, y: number, d: number, z0: number, z1: number, fill: string, width = 1.6): void {
    this.poly([iso(x, y + d, z0), iso(x, y, z0), iso(x, y, z1), iso(x, y + d, z1)], fill, width);
  }

  top(x: number, y: number, w: number, d: number, z: number, fill: string, width = 1.6): void {
    this.poly([iso(x, y, z), iso(x + w, y, z), iso(x + w, y + d, z), iso(x, y + d, z)], fill, width);
  }

  box(x: number, y: number, w: number, d: number, z: number, h: number, fill: string, width = 2): void {
    this.top(x, y, w, d, z + h, tone(fill, 1.06), width);
    this.left(x, y + d, w, z, z + h, tone(fill, 0.94), width);
    this.right(x + w, y, d, z, z + h, tone(fill, 0.72), width);
    if (d > 0.3 && h > 0.3) {
      for (let a = 0.06; a < d - 0.04; a += 0.09) {
        this.line(iso(x + w, y + a, z + 0.03), iso(x + w, Math.min(y + d, y + a + 0.07), z + h * (0.25 + this.r() * 0.45)), 0.8, 'rgba(20,16,14,.5)');
      }
    }
  }

  /** Window on the left face; lit at night when `lit`. */
  window(x: number, y: number, w: number, z0: number, z1: number, fill: string, lit: boolean): void {
    this.left(x, y, w, z0, z1, fill, 1.4);
    this.line(iso(x, y, (z0 + z1) / 2), iso(x + w, y, (z0 + z1) / 2), 0.9);
    if (lit) this.lamps.push([iso(x, y, z0), iso(x + w, y, z0), iso(x + w, y, z1), iso(x, y, z1)]);
  }

  windowRight(x: number, y: number, d: number, z0: number, z1: number, fill: string, lit: boolean): void {
    this.right(x, y, d, z0, z1, fill, 1.4);
    if (lit) this.lamps.push([iso(x, y + d, z0), iso(x, y, z0), iso(x, y, z1), iso(x, y + d, z1)]);
  }

  /** Gabled roof whose ridge runs along y, gable towards the viewer. */
  gable(x: number, y: number, w: number, d: number, z: number, h: number, fill: string, gableFill: string): void {
    const m = x + w / 2;
    this.poly([iso(x, y, z), iso(x, y + d, z), iso(m, y + d, z + h), iso(m, y, z + h)], tone(fill, 1.05));
    this.poly([iso(x + w, y, z), iso(x + w, y + d, z), iso(m, y + d, z + h), iso(m, y, z + h)], tone(fill, 0.82));
    for (let i = 1; i < 5; i++) {
      const k = i / 5;
      this.line(iso(x + w - (w / 2) * k, y, z + h * k), iso(x + w - (w / 2) * k, y + d, z + h * k), 0.8, 'rgba(20,16,14,.55)');
    }
    this.poly([iso(x, y + d, z), iso(x + w, y + d, z), iso(m, y + d, z + h)], gableFill);
  }

  blob(x: number, y: number, z: number, radius: number, fill: string): void {
    const [px, py] = iso(x, y, z);
    const pts: Pt[] = [];
    for (let i = 0; i < 11; i++) {
      const a = (i / 11) * Math.PI * 2;
      const q = radius * (0.88 + this.r() * 0.24);
      pts.push([px + Math.cos(a) * q, py + Math.sin(a) * q * 0.9]);
    }
    this.poly(pts, fill);
    for (let i = 0; i < 5; i++) {
      this.line([px + radius * (0.05 + i * 0.14), py + radius * (0.72 - i * 0.12)], [px + radius * (0.3 + i * 0.11), py + radius * (0.25 - i * 0.13)], 0.9);
    }
  }

  tree(x: number, y: number, size = 1): void {
    this.box(x - 0.04, y - 0.04, 0.08, 0.08, 0, 0.5 * size, '#4a3626', 1.4);
    this.blob(x - 0.1, y + 0.05, 0.68 * size, 13 * size, '#66733f');
    this.blob(x + 0.12, y, 0.72 * size, 14 * size, '#525e34');
    this.blob(x, y, 0.95 * size, 17 * size, '#5e6b3a');
  }

  umbrella(x: number, y: number, z: number, radius: number, a: string, b: string): void {
    this.line(iso(x, y, 0), iso(x, y, z + 0.1), 2.4);
    const tip = iso(x, y, z + 0.28);
    const rim = Array.from({ length: 9 }, (_, i) => iso(x + Math.cos((i * Math.PI) / 4) * radius, y + Math.sin((i * Math.PI) / 4) * radius, z));
    for (const i of [4, 3, 5, 6, 2, 7, 1, 0]) this.poly([tip, rim[i]!, rim[i + 1]!], tone(i % 2 ? a : b, i > 5 || i < 1 ? 0.8 : 1), 1.3);
  }

  /** Lettering painted along the left face, shrunk to fit. */
  sign(x: number, y: number, w: number, z: number, text: string, color: string, size = 11): void {
    const { c } = this;
    const [px, py] = iso(x + w / 2, y, z);
    c.save();
    c.transform(1, 0.5, 0, 1, px, py);
    c.font = `${size}px ${FONT_SIGN}`;
    c.textAlign = 'center';
    c.textBaseline = 'middle';
    c.fillStyle = color;
    c.fillText(text, 0, 0, w * U - 4);
    c.restore();
  }
}
