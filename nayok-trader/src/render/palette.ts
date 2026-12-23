/** The only place colours and fonts are defined. Keep style.md in step with it. */
export const INK = '#1a1512';

export const COLOR = {
  paper: '#d8ccb0', table: '#b9a888', ground: '#8c865e', soil: '#6f6a44', road: '#75695a', mark: '#a89a80', walk: '#a3967c',
  water: '#5f7672', ripple: '#84958a', white: '#d8ccb0', gold: '#c2963e', red: '#8a3428', roof: '#96502f', rust: '#7d5136',
  green: '#5a6b48', trunk: '#4a3626', leaf: '#5e6b3a', tank: '#8b8e88', dark: '#2c2522', wood: '#6b4a30', glass: '#4f5f66',
  blue: '#46586b', pole: '#8d8470', skin: '#d9c0a0', orange: '#b5652a', cloth: '#4a4a55', lamp: '#f0c66a', night: '#141a30',
} as const;

export const WALLS = ['#b89a68', '#7f8f88', '#a8806a', '#9a9a78', '#b0a690', '#8a7f94'] as const;
export const AWNINGS = ['#94392c', '#46586b', '#5a6b48', '#a87a30'] as const;
export const SHIRTS = ['#c2963e', '#b5652a', '#46586b', '#8a3428', '#5a6b48', '#a3967c', '#7a5a70'] as const;

export const FONT_BODY = "'Mali', 'Leelawadee UI', sans-serif";
export const FONT_SIGN = "'Chonburi', 'Leelawadee UI', serif";

/** Lighten above 1, darken below 1. */
export function tone(hex: string, k: number): string {
  const n = parseInt(hex.slice(1), 16);
  const f = (v: number): number => Math.round(k <= 1 ? v * k : v + (255 - v) * (k - 1));
  return `rgb(${f(n >> 16)},${f((n >> 8) & 255)},${f(n & 255)})`;
}

/** Hand the same values to the stylesheet. */
export function applyCssVariables(root: HTMLElement): void {
  for (const [k, v] of Object.entries(COLOR)) root.style.setProperty(`--${k}`, v);
  root.style.setProperty('--ink', INK);
  root.style.setProperty('--font-body', FONT_BODY);
  root.style.setProperty('--font-sign', FONT_SIGN);
}
