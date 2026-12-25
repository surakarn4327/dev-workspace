import art from './art.json' with { type: 'json' };
import { SCENE_H, SCENE_W, type View } from './iso.ts';
import type { SheetName, Sprite, Street } from './street.ts';

export type Images = Record<SheetName | 'scene' | 'smoke' | 'steam', CanvasImageSource>;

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
  ctx.drawImage(images[s.sheet], sx, sy, m.w, m.h, s.at.x + m.ox, s.at.y + m.oy, m.w, m.h);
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

/** w and h are CSS pixels. */
export function draw(ctx: CanvasRenderingContext2D, images: Images, street: Street, v: View, w: number, h: number, dpr: number): void {
  const k = v.zoom * dpr;
  ctx.setTransform(k, 0, 0, k, (w / 2) * dpr - v.x * k, (h / 2) * dpr - v.y * k);
  ctx.imageSmoothingQuality = 'high';
  ctx.drawImage(images.scene, 0, 0, SCENE_W, SCENE_H);
  const [stall, ...others] = street.sprites();
  if (stall) sprite(ctx, images, stall);
  puffs(ctx, images, street, true);
  for (const s of others) sprite(ctx, images, s);
  puffs(ctx, images, street, false);
  for (const s of street.vehicleSprites()) sprite(ctx, images, s);
}
