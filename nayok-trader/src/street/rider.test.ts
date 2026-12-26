import { describe, expect, it } from 'vitest';
import { len, point, sub, type V3 } from './mat.ts';
import { riderBones, soles, type RiderPose } from './rider.ts';

const pose = (over: Partial<RiderPose> = {}): RiderPose => ({ stride: 0, stand: 0, heading: 0, look: 0, breath: 0, ...over });
/** One point on every body part, to see how far anything travels between two pictures. */
const marks: V3[] = [[0, 0.1, 1.2], [0, 0, 0.8], [0, 0.1, 1.7], [-0.2, 0, 1.3], [-0.35, 0, 1], [-0.42, 0, 0.88], [0.2, 0, 1.3], [0.35, 0, 1], [0.42, 0, 0.88], [-0.085, 0, 0.6], [-0.085, 0, 0.2], [-0.085, 0.1, 0.02], [0.085, 0, 0.6], [0.085, 0, 0.2], [0.085, 0.1, 0.02]];
const jump = (a: RiderPose, b: RiderPose): number => {
  const p = riderBones(a), q = riderBones(b);
  return Math.max(...marks.map((m, i) => len(sub(point(p[i]!, m), point(q[i]!, m)))));
};

describe('rider', () => {
  it('keeps every joint a real number in every pose', () => {
    for (let i = 0; i <= 40; i++) for (let k = 0; k <= 10; k++) {
      const bones = riderBones(pose({ stride: i / 40, stand: k / 10, heading: i, look: 0.5, breath: 1 }));
      expect(bones).toHaveLength(16);
      expect(bones.every((b) => b.every(Number.isFinite))).toBe(true);
    }
  });
  it('moves without jumps through a stride and a turn', () => {
    for (let i = 0; i < 60; i++) expect(jump(pose({ stride: i / 60 }), pose({ stride: (i + 1) / 60 }))).toBeLessThan(0.075);
    for (let i = 0; i < 60; i++) expect(jump(pose({ stride: 0.3, stand: i / 60 }), pose({ stride: 0.3, stand: (i + 1) / 60 }))).toBeLessThan(0.05);
  });
  it('keeps at least one foot on the ground and none under it', () => {
    for (let i = 0; i < 60; i++) {
      const z = soles(riderBones(pose({ stride: i / 60 }))).map((p) => p[2]);
      expect(Math.min(...z)).toBeGreaterThan(-0.03);
      expect(Math.min(...z)).toBeLessThan(0.05);
    }
  });
});
