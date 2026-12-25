/** Same camera as art/kit.py: orthographic, 30 degrees down, looking from (-x, -y). One unit is a metre. */
export const PPU = 150;
export const SCENE_W = 3600;
export const SCENE_H = 2250;
const TARGET = { x: 5.4, y: -4.6, z: 4.387 };

export interface Point { x: number; y: number }

/** World metres to scene pixels. */
export function project(x: number, y: number, z: number): Point {
  const a = x - TARGET.x, b = y - TARGET.y, c = z - TARGET.z;
  return {
    x: SCENE_W / 2 + (a - b) * Math.SQRT1_2 * PPU,
    y: SCENE_H / 2 - ((a + b) * Math.SQRT1_2 * 0.5 + c * 0.866025) * PPU,
  };
}

/** What the player sees: centre in scene pixels, zoom in CSS pixels per scene pixel. */
export interface View { x: number; y: number; zoom: number }

export const MAX_ZOOM = 1;

export function minZoom(w: number, h: number): number {
  return Math.max(w / SCENE_W, h / SCENE_H);
}

/** Keep the view inside the picture. */
export function clampView(v: View, w: number, h: number): View {
  const low = minZoom(w, h);
  const zoom = Math.min(Math.max(v.zoom, low), Math.max(MAX_ZOOM, low));
  const hw = w / zoom / 2, hh = h / zoom / 2;
  return {
    zoom,
    x: Math.min(Math.max(v.x, hw), SCENE_W - hw),
    y: Math.min(Math.max(v.y, hh), SCENE_H - hh),
  };
}

export function toScreen(p: Point, v: View, w: number, h: number): Point {
  return { x: (p.x - v.x) * v.zoom + w / 2, y: (p.y - v.y) * v.zoom + h / 2 };
}

export function toScene(p: Point, v: View, w: number, h: number): Point {
  return { x: (p.x - w / 2) / v.zoom + v.x, y: (p.y - h / 2) / v.zoom + v.y };
}

/** Zoom while the scene point under `at` stays under it. */
export function zoomAt(v: View, factor: number, at: Point, w: number, h: number): View {
  const p = toScene(at, v, w, h);
  const { zoom } = clampView({ ...v, zoom: v.zoom * factor }, w, h);
  return clampView({ zoom, x: p.x - (at.x - w / 2) / zoom, y: p.y - (at.y - h / 2) / zoom }, w, h);
}
