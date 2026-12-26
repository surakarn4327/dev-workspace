/** Just enough 3D maths. Matrices are 4x4, column by column, as WebGL wants them. */
export type V3 = readonly [number, number, number];
export type M4 = Float32Array;

export const add = (a: V3, b: V3): V3 => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
export const sub = (a: V3, b: V3): V3 => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
export const mul = (a: V3, k: number): V3 => [a[0] * k, a[1] * k, a[2] * k];
export const dot = (a: V3, b: V3): number => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
export const cross = (a: V3, b: V3): V3 => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
export const len = (a: V3): number => Math.hypot(a[0], a[1], a[2]);
export const unit = (a: V3): V3 => mul(a, 1 / (len(a) || 1));
export const lerp = (a: V3, b: V3, t: number): V3 => add(a, mul(sub(b, a), t));

export function times(a: M4, b: M4): M4 {
  const o = new Float32Array(16);
  for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) {
    let s = 0;
    for (let k = 0; k < 4; k++) s += a[k * 4 + r]! * b[c * 4 + k]!;
    o[c * 4 + r] = s;
  }
  return o;
}
export const axes = (x: V3, y: V3, z: V3, at: V3 = [0, 0, 0]): M4 => new Float32Array([...x, 0, ...y, 0, ...z, 0, ...at, 1]);
export const move = (at: V3): M4 => axes([1, 0, 0], [0, 1, 0], [0, 0, 1], at);
export const scale = (k: number): M4 => axes([k, 0, 0], [0, k, 0], [0, 0, k]);
export const spinZ = (a: number): M4 => axes([Math.cos(a), Math.sin(a), 0], [-Math.sin(a), Math.cos(a), 0], [0, 0, 1]);
export const spinX = (a: number): M4 => axes([1, 0, 0], [0, Math.cos(a), Math.sin(a)], [0, -Math.sin(a), Math.cos(a)]);
export const point = (m: M4, p: V3): V3 => [0, 1, 2].map((r) => m[r]! * p[0] + m[4 + r]! * p[1] + m[8 + r]! * p[2] + m[12 + r]!) as unknown as V3;
export const turn = (m: M4, p: V3): V3 => sub(point(m, p), [m[12]!, m[13]!, m[14]!]);

/** The shortest rotation taking direction a to direction b. */
export function arc(a: V3, b: V3): M4 {
  const v = cross(a, b), c = dot(a, b), k = 1 / (1 + Math.max(c, -0.9999)), [x, y, z] = v;
  return axes([c + k * x * x, k * x * y + z, k * x * z - y], [k * x * y - z, c + k * y * y, k * y * z + x], [k * x * z + y, k * y * z - x, c + k * z * z]);
}
