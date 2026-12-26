import art from './art.json' with { type: 'json' };
import { BOX, type FigurePainter } from './figure.ts';
import { SCENE_H, SCENE_W, type View } from './iso.ts';
import { riderBones } from './rider.ts';
import type { Figure, SheetName, Sprite, Street } from './street.ts';

export type PropName = keyof typeof art.props;
export type ImageName = SheetName | 'scene' | 'dry' | `prop_${PropName}`;
export const PROPS = Object.keys(art.props) as PropName[];
export type Images = Record<ImageName | 'smoke' | 'steam', CanvasImageSource> & { stage: CanvasRenderingContext2D };
/** Live 3D drawing: the painter and the WebGL canvas it leaves its picture on. */
export interface Live { painter: FigurePainter; canvas: CanvasImageSource & { height: number } }

/** Soft round puff, drawn once and scaled for every smoke particle. */
export function paintPuff(ctx: CanvasRenderingContext2D, size: number, rgb: string): void {
  const g = ctx.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
  for (let i = 0; i <= 8; i++) g.addColorStop(i / 8, `rgba(${rgb},${i === 8 ? 0 : Math.exp(-((i / 4) ** 2)).toFixed(3)})`);
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, size, size);
}

function sprite(ctx: CanvasRenderingContext2D, images: Images, s: Sprite): void {
  const m = art.sheets[s.sheet];
  const sx = (s.frame % m.cols) * (m.w + 2) + 1, sy = Math.floor(s.frame / m.cols) * (m.h + 2) + 1;
  const tall = 1 + (s.breath ?? 0), foot = s.foot ?? 0;
  ctx.drawImage(images[s.sheet], sx, sy, m.w, m.h, s.at.x + m.ox, s.at.y + foot + (m.oy - foot) * tall, m.w, m.h * tall);
}

/** Size of the off-screen canvas where the still cart and the cooking seller are put together, pixel on pixel. */
export const STAGE = { w: art.sheets.stall.w, h: art.sheets.stall.h };

function stall(ctx: CanvasRenderingContext2D, images: Images, s: Sprite): void {
  const base = art.sheets.stall, m = art.sheets.cook, x = m.ox - base.ox, y = m.oy - base.oy, g = images.stage;
  g.clearRect(0, 0, base.w, base.h);
  g.drawImage(images.stall, 1, 1, base.w, base.h, 0, 0, base.w, base.h);
  g.clearRect(x, y, m.w, m.h);
  g.drawImage(images.cook, (s.frame % m.cols) * (m.w + 2) + 1, Math.floor(s.frame / m.cols) * (m.h + 2) + 1, m.w, m.h, x, y, m.w, m.h);
  ctx.drawImage(g.canvas, s.at.x + base.ox, s.at.y + base.oy);
}

function figure(ctx: CanvasRenderingContext2D, live: Live, f: Figure, density: number): void {
  const { w, h } = live.painter.paint(riderBones(f.pose), density);
  // WebGL counts rows from the bottom.
  ctx.drawImage(live.canvas, 0, live.canvas.height - h, w, h, f.at.x + BOX.x, f.at.y + BOX.y, BOX.w, BOX.h);
}

function puffs(ctx: CanvasRenderingContext2D, images: Images, street: Street, steam: boolean): void {
  for (const p of street.puffs) {
    if (p.steam !== steam) continue;
    const r = 2 * (p.r0 + (p.r1 - p.r0) * p.age);
    ctx.globalAlpha = p.alpha * (1 - p.age) ** 1.3 * (steam ? Math.min(1, p.age * 8) : 1);
    ctx.drawImage(images[steam ? 'steam' : 'smoke'], p.x + p.drift * p.age - r, p.y - p.rise * p.age - r, 2 * r, 2 * r);
  }
  ctx.globalAlpha = 1;
}

/** How solid a drought prop is: each one is put out at its own moment instead of ghosting in with the dust. */
export function propAlpha(name: PropName, drought: number): number {
  return Math.min(1, Math.max(0, (drought - art.props[name].at) / 0.04));
}

function ground(ctx: CanvasRenderingContext2D, images: Images, drought: number): void {
  if (drought < 1) ctx.drawImage(images.scene, 0, 0, SCENE_W, SCENE_H);
  if (drought <= 0) return;
  ctx.globalAlpha = drought;
  ctx.drawImage(images.dry, 0, 0, SCENE_W, SCENE_H);
  for (const name of PROPS) {
    const p = art.props[name];
    ctx.globalAlpha = propAlpha(name, drought);
    if (ctx.globalAlpha > 0) ctx.drawImage(images[`prop_${name}`], p.x, p.y, p.w, p.h);
  }
  ctx.globalAlpha = 1;
}

/** Slanted streaks over the whole view. Each has a fixed lane, so nothing needs to be stored. */
function rain(ctx: CanvasRenderingContext2D, street: Street, w: number, h: number, dpr: number): void {
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.fillStyle = `rgba(38,52,66,${(0.24 * street.rain).toFixed(3)})`;
  ctx.fillRect(0, 0, w, h);
  ctx.beginPath();
  const count = Math.round(Math.min(420, (w * h) / 2600) * street.rain);
  for (let i = 0; i < count; i++) {
    const near = 0.6 + 0.4 * ((i * 0.618) % 1), long = 34 * near;
    const y = ((i * 0.7548 + street.time * 1.9 * near) % 1) * (h + 80) - 60;
    const x = ((i * 0.5698 + Math.floor(i * 0.7548 + street.time * 1.9 * near) * 0.37) % 1) * (w + 60) - (y / h) * 40;
    ctx.moveTo(x, y);
    ctx.lineTo(x - long * 0.14, y + long);
  }
  ctx.strokeStyle = 'rgba(214,226,232,.5)';
  ctx.lineWidth = 1.2;
  ctx.stroke();
}

/** w and h are CSS pixels. */
export function draw(ctx: CanvasRenderingContext2D, images: Images, live: Live | null, street: Street, v: View, w: number, h: number, dpr: number): void {
  const k = v.zoom * dpr;
  ctx.setTransform(k, 0, 0, k, (w / 2) * dpr - v.x * k, (h / 2) * dpr - v.y * k);
  ctx.imageSmoothingQuality = 'high';
  ground(ctx, images, street.drought);
  const [cart, ...others] = street.sprites();
  if (cart) stall(ctx, images, cart);
  puffs(ctx, images, street, true);
  for (const s of others) sprite(ctx, images, s);
  const rider = street.figure();
  if (rider && live) figure(ctx, live, rider, Math.min(2, Math.max(0.75, Math.ceil(k * 4) / 4)));
  puffs(ctx, images, street, false);
  for (const s of street.vehicleSprites()) sprite(ctx, images, s);
  if (street.rain > 0) rain(ctx, street, w, h, dpr);
}
