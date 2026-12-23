import type { GameState } from './types.ts';

export const SAVE_KEY = 'nayok-trader:save';
const DB = 'nayok-trader';
const STORE = 'images';

export function parseState(raw: unknown): GameState | null {
  if (typeof raw !== 'object' || raw === null) return null;
  const s = raw as Partial<GameState>;
  const lists = [s.trades, s.flows, s.tags, s.pairs, s.policies, s.tiles, s.buildings, s.citizens, s.news];
  const numbers = [s.startBalance, s.trust, s.budget, s.pendingTax, s.nextId, s.seed, s.lastHour, s.createdAt, s.missStreak];
  if (s.version !== 1 || !lists.every(Array.isArray) || !numbers.every((n) => Number.isFinite(n))) return null;
  if (typeof s.countryName !== 'string' || typeof s.currency !== 'string' || typeof s.paperSeen !== 'string' || typeof s.checkins !== 'object' || !s.checkins) return null;
  return s as GameState;
}

/** 'broken' means something is saved but unreadable; it must not be overwritten silently. */
export function loadState(): GameState | null | 'broken' {
  const raw = localStorage.getItem(SAVE_KEY);
  if (raw === null) return null;
  try {
    return parseState(JSON.parse(raw)) ?? 'broken';
  } catch {
    return 'broken';
  }
}

export const rawSave = (): string => localStorage.getItem(SAVE_KEY) ?? '';

export function saveState(s: GameState): boolean {
  try {
    localStorage.setItem(SAVE_KEY, JSON.stringify(s));
    return true;
  } catch {
    return false;
  }
}

function open(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const r = indexedDB.open(DB, 1);
    r.onupgradeneeded = () => r.result.createObjectStore(STORE);
    r.onsuccess = () => resolve(r.result);
    r.onerror = () => reject(r.error);
  });
}

async function run<T>(mode: IDBTransactionMode, work: (st: IDBObjectStore) => IDBRequest<T>): Promise<T> {
  const db = await open();
  try {
    return await new Promise<T>((resolve, reject) => {
      const tx = db.transaction(STORE, mode);
      const req = work(tx.objectStore(STORE));
      tx.oncomplete = () => resolve(req.result);
      tx.onerror = () => reject(tx.error);
      tx.onabort = () => reject(tx.error);
    });
  } finally {
    db.close();
  }
}

/** Chart pictures are JPEG data URLs keyed by trade id. */
export const putImage = (id: string, url: string) => run('readwrite', (st) => st.put(url, id));
export const getImage = (id: string) => run<string | undefined>('readonly', (st) => st.get(id));
export const deleteImage = (id: string) => run('readwrite', (st) => st.delete(id));

export async function exportBackup(s: GameState): Promise<string> {
  const images: Record<string, string> = {};
  for (const t of s.trades) {
    if (!t.hasImage) continue;
    const url = await getImage(t.id);
    if (url) images[t.id] = url;
  }
  return JSON.stringify({ app: 'nayok-trader', state: s, images });
}

export async function importBackup(text: string): Promise<GameState | null> {
  let raw: { app?: unknown; state?: unknown; images?: unknown };
  try {
    raw = JSON.parse(text);
  } catch {
    return null;
  }
  const s = raw?.app === 'nayok-trader' ? parseState(raw.state) : null;
  if (!s) return null;
  for (const [id, url] of Object.entries((raw.images ?? {}) as Record<string, unknown>)) {
    if (typeof url === 'string' && url.startsWith('data:image/')) await putImage(id, url);
  }
  return s;
}

/** Shrink a pasted or chosen picture so hundreds of trades still fit. */
export async function shrinkImage(file: Blob): Promise<string> {
  const bmp = await createImageBitmap(file);
  const k = Math.min(1, 1600 / Math.max(bmp.width, bmp.height));
  const c = document.createElement('canvas');
  c.width = Math.round(bmp.width * k);
  c.height = Math.round(bmp.height * k);
  c.getContext('2d')!.drawImage(bmp, 0, 0, c.width, c.height);
  bmp.close();
  return c.toDataURL('image/jpeg', 0.85);
}
