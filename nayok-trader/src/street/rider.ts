import { add, arc, axes, cross, dot, len, lerp, move, mul, point, scale, spinX, spinZ, sub, times, turn, unit, type M4, type V3 } from './mat.ts';

/** Same body as art/people.py and the same bone order as art/rig.py. */
const BIND = [-1, 1].map((s) => ({
  shoulder: [s * 0.168, -0.005, 1.37] as V3,
  elbow: [s * 0.168 + s * 0.279 * 0.45, -0.005, 1.37 - 0.279 * 0.893] as V3,
  wrist: [s * 0.168 + s * 0.529 * 0.45, -0.005, 1.37 - 0.529 * 0.893] as V3,
  hip: [s * 0.085, 0, 0.84] as V3,
  knee: [s * 0.085, 0, 0.455] as V3,
  ankle: [s * 0.085, 0, 0.07] as V3,
}));
const NECK: V3 = [0, 0.015, 1.5];

export interface RiderPose {
  /** 0..1 through a walking stride. */
  stride: number;
  /** 0 walking, 1 standing with the phone out. */
  stand: number;
  /** Heading in radians, 0 = facing +y, as in art/people.py. */
  heading: number;
  /** Extra turn of the head, radians. */
  look: number;
  /** -1..1, chest going down and up. */
  breath: number;
}

const STEP = 0.29, STANCE = 0.6, TAU = Math.PI * 2;

/** Foot path for a phase, 0 = heel strike: forward offset, ankle height, toe pitch. */
function foot(phase: number): V3 {
  const p = ((phase % 1) + 1) % 1;
  if (p < STANCE) {
    const t = p / STANCE, k = Math.max(0, (t - 0.62) / 0.38);
    return [STEP - 2 * STEP * t, 0.08 + 0.075 * k * k, 0.3 * Math.max(0, 1 - t / 0.16) - 0.75 * k * k];
  }
  const t = (p - STANCE) / (1 - STANCE), e = t * t * (3 - 2 * t);
  return [-STEP + 2 * STEP * e, 0.155 * (1 - t) ** 2 + 0.08 * (1 - (1 - t) ** 2) + 0.07 * Math.sin(Math.PI * t), -0.75 * (1 - e) + 0.3 * e];
}

/** Two-bone knee in the walking plane, bending forward. */
function knee(hip: V3, ankle: V3): V3 {
  const d = sub(ankle, hip), l = Math.min(len(d), 0.768), u = unit(d), f = unit(sub([0, 1, 0], mul(u, u[1])));
  return add(hip, add(mul(u, l / 2), mul(f, Math.sqrt(Math.max(0, 0.385 ** 2 - (l * l) / 4)))));
}

/** Matrix carrying a bone from its bind joint to its posed joint. */
const carry = (r: M4, from: V3, to: V3): M4 => times(times(move(to), r), move(mul(from, -1)));

export function riderBones(p: RiderPose): M4[] {
  const a = TAU * p.stride, g = 1 - p.stand, k = p.stand, sin = Math.sin(a + 0.3);
  const world = times(spinZ(p.heading), scale(1.12));
  const hips = times(world, move([0.014 * sin * g, 0, (-0.034 - 0.016 * Math.cos(2 * a - 0.5)) * g]));
  const lift = 0.004 * p.breath;
  const chest = times(hips, times(move([0, 0, lift]), times(spinZ(0.13 * Math.cos(a) * g), spinX(-0.035 * g))));
  const drop = 0.034 + 0.016 * Math.cos(2 * a - 0.5);
  const arms: M4[] = [], legs: M4[] = [];
  let phone: V3 = [0, 0, 0];

  BIND.forEach((b, i) => {
    const s = i ? 1 : -1;
    // ---------- leg ----------
    const [y, z, pitch] = foot(p.stride + (i ? 0.5 : 0));
    const stood: V3 = i ? [0.16, 0.13, 0.08] : [-0.11, 0, 0.08];
    const ankle = add(lerp([s * 0.075, y - 0.01, z + drop], stood, k), [0, 0, i ? 0.05 * Math.sin(Math.PI * k) : 0]);
    const toe = unit(lerp([s * 0.16, Math.cos(pitch), Math.sin(pitch)], i ? [0.45, 1, 0] : [-0.3, 1, 0], k));
    const bent = knee(b.hip, ankle), down: V3 = [0, 0, -1];
    const thigh = arc(down, unit(sub(bent, b.hip))), shin = times(arc(turn(thigh, down), unit(sub(ankle, bent))), thigh);
    const across = unit(cross(toe, [0, 0, 1]));
    legs.push(times(hips, carry(thigh, b.hip, b.hip)), times(hips, carry(shin, b.knee, bent)), times(hips, carry(axes(across, toe, cross(across, toe)), b.ankle, ankle)));
    // ---------- arm ----------
    const q = TAU * (p.stride + (i ? 0 : 0.5)), w = 0.5 * Math.cos(q - 0.2) - 0.04, e = w + 0.32 + 0.16 * Math.cos(q);
    const el0 = add(b.shoulder, [s * 0.07, 0.27 * Math.sin(w), -0.27 * Math.cos(w)]), wr0 = add(el0, [s * -0.015, 0.25 * Math.sin(e), -0.25 * Math.cos(e)]);
    const el = lerp(el0, i ? [0.36, -0.06, 1.16] : [-0.25, 0.06, 1.12], k), restWrist: V3 = i ? [0.2, 0.06, 0.97] : [-0.12, 0.3, 1.2], wr = lerp(wr0, restWrist, k);
    const along = unit(sub(b.elbow, b.shoulder)), upper = arc(along, unit(sub(el, b.shoulder)));
    const fore = unit(sub(wr, el)), lower = times(arc(turn(upper, along), fore), upper);
    // Twist the hand about the forearm until the palm faces the right way.
    const flat = (v: V3): V3 => unit(sub(v, mul(fore, dot(v, fore))));
    const palm = flat(turn(lower, unit(cross(cross(along, [0, 0, 1]), along)))), want = flat(lerp([-s, 0, 0], [0, 0, 1], k));
    const angle = Math.atan2(dot(cross(palm, want), fore), dot(palm, want)), side = cross(fore, palm), up = add(mul(palm, Math.cos(angle)), mul(side, Math.sin(angle)));
    const wrist = times(times(axes(fore, up, cross(fore, up)), transposed(axes(fore, palm, side))), lower);
    arms.push(times(chest, carry(upper, b.shoulder, b.shoulder)), times(chest, carry(lower, b.elbow, el)), times(chest, carry(wrist, b.wrist, wr)));
    if (!i) phone = sub(wr, restWrist);
  });

  // The phone grows out of the hand instead of popping into it.
  const at: V3 = [-0.09, 0.3875, 1.2], size = Math.min(1, Math.max(0, (k - 0.25) / 0.3));
  const prop = times(chest, times(move(add(at, phone)), times(scale(Math.max(size, 1e-4)), move(mul(at, -1)))));
  return [chest, hips, times(chest, times(move(NECK), times(spinZ(p.look), move(mul(NECK, -1))))), ...arms, ...legs, prop];
}

function transposed(m: M4): M4 {
  return axes([m[0]!, m[4]!, m[8]!], [m[1]!, m[5]!, m[9]!], [m[2]!, m[6]!, m[10]!]);
}

/** Lowest point of either sole, in metres above the pavement. Used by the tests. */
export function soles(bones: readonly M4[]): V3[] {
  return [11, 14].map((i, n) => point(bones[i]!, add(BIND[n]!.ankle, [0, 0.05, -0.077])));
}
