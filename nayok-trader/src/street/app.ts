import art from './art.json' with { type: 'json' };
import riderMesh from './win.bin?inline';
import { draw, paintPuff, PROPS, STAGE, type ImageName, type Images, type Live } from './draw.ts';
import { BOX, FigurePainter } from './figure.ts';
import { clampView, project, toScene, toScreen, zoomAt, type Point, type View } from './iso.ts';
import { Street, type SheetName, type Target } from './street.ts';
import { Deck, DOG_LINES, DRIVER_SHOUTS, DRY_DOG_LINES, PEOPLE, type PersonId, type Talk } from './talk.ts';

const $ = <T extends HTMLElement>(q: string): T => document.querySelector<T>(q)!;
const el = <K extends keyof HTMLElementTagNameMap>(tag: K, text = '', cls = ''): HTMLElementTagNameMap[K] => {
  const e = document.createElement(tag);
  e.textContent = text;
  if (cls) e.className = cls;
  return e;
};

async function loadImages(progress: (part: number) => void): Promise<Images> {
  const names: ImageName[] = ['scene', 'dry', ...PROPS.map((p) => `prop_${p}` as const), ...(Object.keys(art.sheets) as SheetName[])];
  let done = 0;
  const load = async (name: string): Promise<HTMLImageElement> => {
    const img = new Image();
    img.src = `${import.meta.env.BASE_URL}art/${name}.webp`;
    await img.decode();
    progress(++done / names.length);
    return img;
  };
  const entries = await Promise.all(names.map(async (n) => [n, await load(n)] as const));
  const puff = (rgb: string): HTMLCanvasElement => {
    const c = document.createElement('canvas');
    c.width = c.height = 128;
    paintPuff(c.getContext('2d')!, 128, rgb);
    return c;
  };
  const stage = document.createElement('canvas');
  stage.width = STAGE.w;
  stage.height = STAGE.h;
  return { ...Object.fromEntries(entries), stage: stage.getContext('2d')!, smoke: puff('158,156,148'), steam: puff('237,235,227') } as Images;
}

async function loadRider(): Promise<Live> {
  const skin = new Image();
  skin.src = `${import.meta.env.BASE_URL}art/win_skin.webp`;
  await skin.decode();
  const data = Uint8Array.from(atob(riderMesh.slice(riderMesh.indexOf(',') + 1)), (c) => c.charCodeAt(0)).buffer;
  const canvas = document.createElement('canvas');
  canvas.width = BOX.w * 2;
  canvas.height = BOX.h * 2;
  const gl = canvas.getContext('webgl', { alpha: true, antialias: false, depth: false });
  if (!gl) throw new Error('no WebGL');
  return { canvas, painter: new FigurePainter(gl, { data, skin }) };
}

export async function start(): Promise<void> {
  const canvas = $<HTMLCanvasElement>('#street'), loading = $('#loading'), bubble = $('#bubble'), hint = $('#hint');
  const ctx = canvas.getContext('2d')!;
  let images: Images, live: Live | null;
  try {
    [images, live] = await Promise.all([loadImages((p) => { loading.querySelector('progress')!.value = p; }), loadRider().catch((e: unknown) => { console.error(e); return null; })]);
  } catch {
    const again = el('button', 'ลองใหม่');
    again.onclick = () => location.reload();
    loading.replaceChildren(el('p', 'ร้านเปิดไม่ขึ้น โหลดภาพไม่ครบ'), again);
    return;
  }
  loading.remove();

  const street = new Street();
  const talks = Object.fromEntries(Object.entries(PEOPLE).map(([id, p]) => [id, new Deck(p.talks)])) as Record<PersonId, Deck<Talk>>;
  const dryTalks = Object.fromEntries(Object.entries(PEOPLE).map(([id, p]) => [id, new Deck(p.dry)])) as Record<PersonId, Deck<Talk>>;
  const shouts = new Deck(DRIVER_SHOUTS), naps = new Deck(DOG_LINES), dryNaps = new Deck(DRY_DOG_LINES);
  const isDry = (): boolean => street.drought >= 0.5;
  let w = 0, h = 0, dpr = 1;
  const home = project(4.6, -3.2, 0.9);
  let view: View = { ...home, zoom: 0.1 };
  let glide: Point | null = null;
  let bubbleFor: Target | null = null, closeAt = 0;

  const resize = (): void => {
    const first = w === 0;
    w = innerWidth; h = innerHeight; dpr = Math.min(devicePixelRatio || 1, 2);
    canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr);
    view = clampView(first ? { ...home, zoom: Math.max(0.42, Math.min(0.66, w / 1900)) } : view, w, h);
  };
  addEventListener('resize', resize);
  resize();

  // ---------- talking ----------
  const close = (): void => { bubble.hidden = true; bubbleFor = null; street.talking = null; closeAt = 0; };
  const open = (t: Target, nodes: Node[], short: boolean, seconds: number): void => {
    bubble.replaceChildren(...nodes);
    bubble.classList.toggle('short', short);
    bubble.hidden = false;
    bubbleFor = t;
    closeAt = seconds ? street.time + seconds : 0;
    placeBubble();
  };
  const talkTo = (id: PersonId): void => {
    const t: Target = { kind: 'person', id };
    if (!street.headOf(t)) {
      // Away from the street: say so instead of ignoring the tap.
      close();
      hint.textContent = `${PEOPLE[id].name}ไปส่งผู้โดยสาร เดี๋ยวก็กลับ`;
      hint.hidden = false;
      setTimeout(() => { hint.hidden = true; }, 3000);
      return;
    }
    hint.hidden = true;
    street.talking = t;
    const person = PEOPLE[id], talk = (isDry() ? dryTalks : talks)[id].next();
    const title = el('h2', person.name), job = el('small', person.job);
    const box = el('div');
    for (const r of talk.replies) {
      const b = el('button', r.say);
      b.onclick = () => {
        const bye = el('div'), more = el('button', 'คุยต่อ'), end = el('button', 'ไปก่อนนะ');
        more.onclick = () => talkTo(id);
        end.onclick = () => { close(); canvas.focus(); };
        bye.append(more, end);
        open(t, [title, el('p', `นายก: ${r.say}`, 'you'), el('p', r.back), bye], false, 0);
        more.focus({ preventScroll: true });
      };
      box.append(b);
    }
    open(t, [title, job, el('p', talk.say), box], false, 0);
    const head = street.headOf(t)!;
    glide = { x: head.x, y: head.y - (h * 0.12) / view.zoom };
  };
  const tap = (p: Point): void => {
    const t = street.hit(toScene(p, view, w, h));
    if (!t) return close();
    if (t.kind === 'person') return talkTo(t.id);
    close();
    hint.hidden = true;
    open(t, [el('p', (t.kind === 'dog' ? (isDry() ? dryNaps : naps) : shouts).next())], true, t.kind === 'dog' ? 3 : 4);
  };
  function placeBubble(): void {
    const head = bubbleFor && street.headOf(bubbleFor);
    if (!head) return close();
    const p = toScreen(head, view, w, h), bw = bubble.offsetWidth, bh = bubble.offsetHeight;
    const x = Math.min(Math.max(p.x - bw / 2, 12), w - bw - 12), y = Math.min(Math.max(p.y - bh - 14, 12), h - bh - 12);
    bubble.style.transform = `translate(${Math.round(x)}px, ${Math.round(y)}px)`;
    bubble.style.setProperty('--tail', `${Math.min(Math.max(p.x - x, 22), bw - 22)}px`);
  }
  for (const id of Object.keys(PEOPLE) as PersonId[]) {
    const b = el('button', PEOPLE[id].name);
    b.onclick = () => talkTo(id);
    $('nav').append(b);
  }

  // ---------- weather, a trial control until the vault drives it ----------
  const slider = $<HTMLInputElement>('#drought'), season = $('#season');
  const readSeason = (): void => {
    const d = slider.valueAsNumber / 100;
    const text = d < 0.1 ? 'ซอยเขียว' : d < 0.45 ? 'เริ่มแล้ง' : d < 0.75 ? 'น้ำหมด' : 'แล้งหนัก';
    street.droughtGoal = d;
    season.textContent = text;
    slider.setAttribute('aria-valuetext', text);
  };
  slider.addEventListener('input', readSeason);
  readSeason();

  // ---------- pointer, wheel, keys ----------
  const fingers = new Map<number, Point>();
  let moved = 0;
  canvas.addEventListener('pointerdown', (e) => {
    canvas.setPointerCapture(e.pointerId);
    fingers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (fingers.size === 1) moved = 0; else moved = 99;
    glide = null;
  });
  canvas.addEventListener('pointermove', (e) => {
    const now = { x: e.clientX, y: e.clientY }, old = fingers.get(e.pointerId);
    if (!old) { canvas.classList.toggle('over', !!street.hit(toScene(now, view, w, h))); return; }
    const other = [...fingers].find(([id]) => id !== e.pointerId)?.[1];
    if (other) {
      const before = Math.hypot(old.x - other.x, old.y - other.y), after = Math.hypot(now.x - other.x, now.y - other.y);
      view = zoomAt(view, after / Math.max(before, 1), { x: (now.x + other.x) / 2, y: (now.y + other.y) / 2 }, w, h);
      view = clampView({ ...view, x: view.x - (now.x - old.x) / 2 / view.zoom, y: view.y - (now.y - old.y) / 2 / view.zoom }, w, h);
    } else {
      moved += Math.hypot(now.x - old.x, now.y - old.y);
      if (moved > 6) {
        canvas.classList.add('drag');
        view = clampView({ ...view, x: view.x - (now.x - old.x) / view.zoom, y: view.y - (now.y - old.y) / view.zoom }, w, h);
      }
    }
    fingers.set(e.pointerId, now);
  });
  const lift = (e: PointerEvent): void => {
    if (!fingers.delete(e.pointerId)) return;
    if (!fingers.size) canvas.classList.remove('drag');
    if (e.type === 'pointerup' && moved <= 6) tap({ x: e.clientX, y: e.clientY });
  };
  canvas.addEventListener('pointerup', lift);
  canvas.addEventListener('pointercancel', lift);
  canvas.addEventListener('wheel', (e) => {
    e.preventDefault();
    glide = null;
    view = zoomAt(view, Math.exp(-Math.max(-60, Math.min(60, e.deltaY)) * 0.004), { x: e.clientX, y: e.clientY }, w, h);
  }, { passive: false });
  addEventListener('keydown', (e) => {
    if (e.key === 'Escape') return close();
    if (document.activeElement !== canvas && document.activeElement !== document.body) return;
    const step = 90 / view.zoom, dir: Record<string, [number, number]> = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] };
    const d = dir[e.key];
    if (d) glide = { x: (glide ?? view).x + d[0], y: (glide ?? view).y + d[1] };
    else if (e.key === '+' || e.key === '=') view = zoomAt(view, 1.15, { x: w / 2, y: h / 2 }, w, h);
    else if (e.key === '-') view = zoomAt(view, 1 / 1.15, { x: w / 2, y: h / 2 }, w, h);
    else return;
    e.preventDefault();
  });

  // ---------- loop ----------
  let last = performance.now();
  const frame = (now: number): void => {
    const dt = Math.min(0.1, (now - last) / 1000);
    last = now;
    street.update(dt);
    if (glide) {
      const goal = clampView({ ...glide, zoom: view.zoom }, w, h), k = 1 - Math.exp(-dt * 7);
      view = clampView({ ...view, x: view.x + (goal.x - view.x) * k, y: view.y + (goal.y - view.y) * k }, w, h);
      if (Math.hypot(goal.x - view.x, goal.y - view.y) < 0.5) glide = null;
    }
    draw(ctx, images, live, street, view, w, h, dpr);
    if (bubbleFor) {
      if (closeAt && street.time > closeAt) close();
      else placeBubble();
    }
    requestAnimationFrame(frame);
  };
  requestAnimationFrame(frame);
}
