import type { BuildingKind, GameState, PolicyId, Session } from '../core/types.ts';
import { BUILDINGS } from '../core/catalog.ts';
import { demolish, newGame, placeByPresident, roadsBeside, tileAt } from '../core/city.ts';
import { Crowd, findPath } from '../core/agents.ts';
import { guessSession, ledger } from '../core/ledger.ts';
import { SAVE_KEY, deleteImage, exportBackup, getImage, importBackup, loadState, putImage, rawSave, saveState, shrinkImage } from '../core/save.ts';
import { addTrade, averageHappiness, catchUp, checkIn, collectTax, togglePolicy } from '../core/sim.ts';
import { clamp, dayKey, minuteKey } from '../core/util.ts';
import type { Scene, Vehicle } from '../render/view.ts';
import { CityView } from '../render/view.ts';
import type { Draft } from './panels.ts';
import {
  buildPanel, buildingPanel, citizenPanel, esc, newDraft, num, paperSheet, peoplePanel, policyPanel, settingsPanel,
  signed, startSheet, statsPanel, tradeForm,
} from './panels.ts';

type Panel = { name: 'trade' | 'build' | 'policy' | 'people' | 'stats' | 'settings' } | { name: 'citizen' | 'building'; id: number };

const TITLE: Record<string, string> = {
  trade: 'จดไม้เทรด', build: 'สร้างเมือง', policy: 'นโยบาย', people: 'ชาวเมือง', stats: 'สถิติการเทรด', settings: 'ตั้งค่า',
};
const el = <T extends HTMLElement>(id: string): T => document.getElementById(id) as T;
const field = (id: string): string => (document.getElementById(id) as HTMLInputElement | null)?.value ?? '';

export class App {
  private state: GameState | null = null;
  private crowd: Crowd | null = null;
  private scene: Scene | null = null;
  private readonly canvas = el<HTMLCanvasElement>('city');
  private readonly ui = el('ui');
  private readonly view = new CityView((w, h) => Object.assign(document.createElement('canvas'), { width: w, height: h }));
  private panel: Panel | null = null;
  private draft: Draft | null = null;
  private choosing: BuildingKind | 'road' | null = null;
  /** Another tab took over; this one must never write again. */
  private frozen = false;
  private saveFailed = false;
  private toastTimer = 0;
  private last = 0;
  private readonly pointers = new Map<number, [number, number]>();
  private moved = 0;

  start(): void {
    this.bind();
    const saved = loadState();
    if (saved === 'broken') this.showBroken();
    else if (saved) this.play(saved);
    else this.veil(startSheet());
    void document.fonts.ready.then(() => this.view.refresh());
    requestAnimationFrame((t) => this.frame(t));
    setInterval(() => this.tick(), 1000);
    setInterval(() => this.save(), 10_000);
  }

  private play(s: GameState): void {
    const now = Date.now();
    const away = catchUp(s, now);
    this.state = s;
    this.crowd = new Crowd(s);
    this.crowd.sync();
    const door = this.govDoor(s);
    const vehicles: Vehicle[] = [
      { kind: 'bus', x: 3, y: 11, path: [], alongX: true },
      { kind: 'tuktuk', x: 11, y: 3, path: [], alongX: false },
      { kind: 'tuktuk', x: 17, y: 17, path: [], alongX: true },
    ];
    this.scene = { state: s, crowd: this.crowd, mayor: { x: door[0], y: door[1], path: [] }, vehicles, ghost: null, selected: null, time: 0, hour: 12 };
    this.view.zoom = innerWidth < 700 ? 0.75 : 1.15;
    this.ui.innerHTML = `
      <div class="top" id="top"></div><div id="sidebox"></div>
      <div class="bottom"><div class="ticker paper" id="ticker"></div>
        <nav class="bar paper">
          <button class="main" data-do="open" data-v="trade">จดไม้เทรด</button>
          <button data-do="notrade" id="notrade">วันนี้ไม่ได้เทรด</button>
          <button data-do="open" data-v="build">สร้าง</button>
          <button data-do="open" data-v="policy">นโยบาย</button>
          <button data-do="open" data-v="people">ชาวเมือง</button>
          <button data-do="open" data-v="stats">สถิติ</button>
          <button data-do="paper">หนังสือพิมพ์</button>
          <button data-do="open" data-v="settings">ตั้งค่า</button>
        </nav></div>
      <div id="modal"></div><div id="toast" class="toast paper" role="status" hidden></div>`;
    this.hud();
    this.save();
    if (s.paperSeen !== dayKey(new Date())) this.openPaper();
    if (away >= 24) this.toast(`คุณไม่อยู่ ${Math.floor(away / 24)} วัน เมืองเดินต่อไปแล้ว`);
  }

  private govDoor(s: GameState): [number, number] {
    const g = s.buildings.find((b) => b.kind === 'govhouse')!;
    return roadsBeside(s, g.x, g.y, 2)[0] ?? [11, 11];
  }

  // ---- loop ----

  private frame(t: number): void {
    const dt = Math.min(0.1, (t - this.last) / 1000);
    this.last = t;
    const dpr = Math.min(2, devicePixelRatio || 1);
    const [w, h] = [innerWidth, innerHeight];
    if (this.canvas.width !== Math.round(w * dpr) || this.canvas.height !== Math.round(h * dpr)) {
      this.canvas.width = Math.round(w * dpr);
      this.canvas.height = Math.round(h * dpr);
    }
    const sc = this.scene;
    if (sc && this.crowd) {
      const now = new Date();
      sc.time += dt;
      sc.hour = now.getHours() + now.getMinutes() / 60;
      this.crowd.update(dt, now);
      this.walk(sc.mayor, dt * 1.8);
      for (const v of sc.vehicles) this.drive(sc.state, v, dt * (v.kind === 'bus' ? 1.3 : 1.8));
      this.view.draw(this.canvas.getContext('2d')!, w, h, dpr, sc);
    }
    requestAnimationFrame((n) => this.frame(n));
  }

  private walk(a: { x: number; y: number; path: [number, number][] }, left: number): void {
    while (left > 0 && a.path.length) {
      const [tx, ty] = a.path[0]!;
      const d = Math.hypot(tx - a.x, ty - a.y);
      const k = d <= left ? 1 : left / d;
      a.x += (tx - a.x) * k;
      a.y += (ty - a.y) * k;
      left -= d;
      if (k === 1) a.path.shift();
    }
  }

  private drive(s: GameState, v: Vehicle, step: number): void {
    if (!v.path.length) {
      const goal: [number, number] = [Math.floor(Math.random() * 24), Math.floor(Math.random() * 24)];
      if (tileAt(s, ...goal) === 'r') v.path = findPath(s, [Math.round(v.x), Math.round(v.y)], [goal]) ?? [];
    }
    const next = v.path[0];
    if (next && (next[0] !== v.x || next[1] !== v.y)) v.alongX = Math.abs(next[0] - v.x) > Math.abs(next[1] - v.y);
    this.walk(v, step);
  }

  private tick(): void {
    const s = this.state;
    if (!s || this.frozen) return;
    if (catchUp(s, Date.now()) > 0) this.crowd!.sync();
    if (s.paperSeen !== dayKey(new Date()) && !el('modal').innerHTML && !this.panel) this.openPaper();
    this.hud();
    if (this.panel?.name === 'citizen') this.renderPanel(true);
  }

  private save(): void {
    if (!this.state || this.frozen) return;
    const ok = saveState(this.state);
    if (!ok && !this.saveFailed) this.toast('บันทึกลงเครื่องไม่ได้ ที่เก็บของเบราว์เซอร์อาจเต็ม ดาวน์โหลดไฟล์สำรองไว้ก่อน');
    this.saveFailed = !ok;
  }

  // ---- drawing the interface ----

  private hud(): void {
    const s = this.state!;
    const b = ledger(s);
    const meter = (label: string, value: string, extra = ''): string => `<div class="meter paper ${extra}"><b>${value}</b><span>${label}</span></div>`;
    const mood = { normal: 'บ้านเมืองปกติ', strained: 'ของแพง คนบ่น', crisis: 'วิกฤต คนประท้วง', bankrupt: 'คลังแทบไม่เหลือ' }[b.stage];
    const today = s.checkins[dayKey(new Date())];
    const html = meter(`คลังเงิน (${esc(s.currency)})`, num(b.balance), 'vault')
      + meter(b.drawdown > 0.0005 ? `ต่ำกว่าจุดสูงสุด ${num(b.drawdown * 100, 1)}%` : 'อยู่ที่จุดสูงสุด', mood, b.stage === 'crisis' || b.stage === 'bankrupt' ? 'bad' : '')
      + meter('งบสร้างเมือง', num(s.budget, 0)) + meter('ประชากร', String(s.citizens.length))
      + meter('ความสุข', String(Math.round(averageHappiness(s)))) + meter('ความเชื่อใจ', String(Math.round(s.trust)))
      + `<button class="push" data-do="tax" ${s.pendingTax < 1 ? 'disabled' : ''}>เก็บภาษี ${num(Math.floor(s.pendingTax), 0)}</button>`;
    const top = el('top');
    // Only touch the page when something changed, so a press is never lost.
    if (top.dataset.html !== html) { top.innerHTML = html; top.dataset.html = html; }
    el('ticker').textContent = s.news[0]?.text ?? '';
    const btn = el<HTMLButtonElement>('notrade');
    btn.disabled = !!today;
    btn.textContent = today ? 'รายงานตัวแล้ว' : 'วันนี้ไม่ได้เทรด';
  }

  private renderPanel(keepScroll = false): void {
    const s = this.state!;
    const box = el('sidebox');
    const p = this.panel;
    if (this.scene) this.scene.selected = p?.name === 'citizen' ? p.id : null;
    if (!p) { box.innerHTML = ''; return; }
    let title = TITLE[p.name] ?? '';
    let body = '';
    if (p.name === 'trade') body = tradeForm(s, this.draft!);
    else if (p.name === 'build') body = buildPanel(s, this.choosing);
    else if (p.name === 'policy') body = policyPanel(s);
    else if (p.name === 'people') body = peoplePanel(s);
    else if (p.name === 'stats') body = statsPanel(s);
    else if (p.name === 'settings') body = settingsPanel(s);
    else if (p.name === 'citizen') { title = s.citizens.find((c) => c.id === p.id)?.name ?? ''; body = citizenPanel(s, this.crowd!, p.id); }
    else if (p.name === 'building') { title = s.buildings.find((b) => b.id === p.id)?.name ?? ''; body = buildingPanel(s, p.id); }
    const old = box.querySelector('section');
    if (keepScroll && old) {
      if (old.dataset.html !== body) { old.innerHTML = body; old.dataset.html = body; }
      return;
    }
    box.innerHTML = `<aside class="side paper ${p.name === 'stats' ? 'wide' : ''}"><header><h2>${esc(title)}</h2><button data-do="close">ปิด</button></header><section>${body}</section></aside>`;
  }

  private open(p: Panel | null): void {
    this.panel = p;
    this.choosing = null;
    if (this.scene) this.scene.ghost = null;
    this.canvas.classList.remove('placing');
    if (p?.name === 'trade') this.draft ??= newDraft(this.state!.trades.at(-1)?.pair ?? this.state!.pairs[0] ?? '', guessSession(new Date()), new Date());
    this.renderPanel();
  }

  private veil(html: string): void {
    const inner = `<div class="veil">${html}</div>`;
    const modal = document.getElementById('modal');
    if (modal) modal.innerHTML = inner;
    else this.ui.innerHTML = `<div>${inner}</div>`;
  }

  private openPaper(): void {
    this.state!.paperSeen = dayKey(new Date());
    this.veil(paperSheet(this.state!, new Date()));
  }

  private showBroken(): void {
    this.veil(`<div class="paper sheet"><h2>เปิดข้อมูลเดิมไม่ได้</h2><p>ข้อมูลที่บันทึกไว้เสียหาย เกมยังไม่ได้ลบอะไร ดาวน์โหลดเก็บไว้ก่อน แล้วค่อยเปิดไฟล์สำรองหรือเริ่มใหม่</p>
      <div class="row"><button data-do="raw">ดาวน์โหลดข้อมูลเดิม</button><button data-do="import">เปิดไฟล์สำรอง</button><button data-do="fresh">เริ่มใหม่</button></div></div>`);
  }

  private toast(text: string): void {
    const t = document.getElementById('toast');
    if (!t) return;
    t.textContent = text;
    t.hidden = false;
    clearTimeout(this.toastTimer);
    this.toastTimer = window.setTimeout(() => { t.hidden = true; }, 3800);
  }

  // ---- input ----

  private bind(): void {
    this.ui.addEventListener('click', (e) => {
      const b = (e.target as HTMLElement).closest<HTMLElement>('[data-do]');
      if (b && !b.hasAttribute('disabled')) void this.act(b.dataset.do!, b.dataset.v ?? '').catch((err: unknown) => {
        console.error(err);
        this.toast('ทำรายการไม่สำเร็จ ลองอีกครั้ง');
      });
    });
    this.ui.addEventListener('submit', (e) => {
      e.preventDefault();
      const balance = Number(field('balance'));
      if (!(balance > 0)) return;
      this.play(newGame({ countryName: field('country').trim() || 'สารขัณฑ์', startBalance: balance, currency: field('currency'), now: Date.now() }));
    });
    this.ui.addEventListener('input', () => this.readDraft());
    this.ui.addEventListener('change', (e) => {
      const t = e.target as HTMLInputElement;
      const tag = this.state?.tags.find((q) => q.id === t.dataset.tag);
      if (tag && t.value.trim()) { tag.name = t.value.trim(); this.save(); }
    });
    this.ui.addEventListener('keydown', (e) => {
      const t = e.target as HTMLElement;
      if (e.key === 'Enter' && t.id === 'newtag') void this.act('addtag', '');
      if ((e.key === 'Enter' || e.key === ' ') && t.classList.contains('drop')) { e.preventDefault(); void this.act('pickimage', ''); }
    });
    addEventListener('keydown', (e) => {
      if (e.key !== 'Escape' || !this.state) return;
      if (el('modal').innerHTML && !this.frozen) el('modal').innerHTML = '';
      else this.open(null);
    });
    addEventListener('paste', (e) => {
      const f = [...(e.clipboardData?.files ?? [])].find((q) => q.type.startsWith('image/'));
      if (f && this.panel?.name === 'trade') { e.preventDefault(); void this.takeImage(f); }
    });
    addEventListener('dragover', (e) => e.preventDefault());
    addEventListener('drop', (e) => {
      e.preventDefault();
      const f = [...(e.dataTransfer?.files ?? [])].find((q) => q.type.startsWith('image/'));
      if (f && this.panel?.name === 'trade') void this.takeImage(f);
    });
    addEventListener('pagehide', () => this.save());
    document.addEventListener('visibilitychange', () => { if (document.hidden) this.save(); });
    addEventListener('storage', (e) => {
      if (e.key !== SAVE_KEY || !this.state) return;
      this.frozen = true;
      this.veil('<div class="paper sheet"><h2>เกมเปิดอยู่อีกแท็บหนึ่ง</h2><p>แท็บนี้หยุดบันทึกแล้ว เพื่อไม่ให้ข้อมูลทับกัน</p><button class="main" data-do="reload">เล่นต่อในแท็บนี้</button></div>');
    });
    this.bindMap();
  }

  private bindMap(): void {
    const c = this.canvas;
    c.addEventListener('pointerdown', (e) => {
      c.setPointerCapture(e.pointerId);
      if (!this.pointers.size) this.moved = 0;
      this.pointers.set(e.pointerId, [e.clientX, e.clientY]);
    });
    c.addEventListener('pointermove', (e) => {
      this.aim(e.clientX, e.clientY);
      const p = this.pointers.get(e.pointerId);
      if (!p) return;
      const other = [...this.pointers].find(([id]) => id !== e.pointerId)?.[1];
      if (other) {
        const before = Math.hypot(p[0] - other[0], p[1] - other[1]);
        const after = Math.hypot(e.clientX - other[0], e.clientY - other[1]);
        if (before > 0) this.zoomAt(after / before, (e.clientX + other[0]) / 2, (e.clientY + other[1]) / 2);
        this.moved = 99;
      } else {
        this.view.camX -= (e.clientX - p[0]) / this.view.zoom;
        this.view.camY -= (e.clientY - p[1]) / this.view.zoom;
        this.view.clampCamera();
        this.moved += Math.abs(e.clientX - p[0]) + Math.abs(e.clientY - p[1]);
      }
      this.pointers.set(e.pointerId, [e.clientX, e.clientY]);
    });
    c.addEventListener('pointerup', (e) => {
      this.pointers.delete(e.pointerId);
      if (this.moved < 7 && !this.pointers.size) this.tap(e.clientX, e.clientY);
    });
    c.addEventListener('pointercancel', (e) => this.pointers.delete(e.pointerId));
    c.addEventListener('wheel', (e) => { e.preventDefault(); this.zoomAt(Math.exp(-e.deltaY * 0.0012), e.clientX, e.clientY); }, { passive: false });
  }

  private zoomAt(k: number, sx: number, sy: number): void {
    const v = this.view;
    const [wx, wy] = v.toWorld(sx, sy, innerWidth, innerHeight);
    v.zoom = clamp(v.zoom * k, 0.35, 2.4);
    const [nx, ny] = v.toWorld(sx, sy, innerWidth, innerHeight);
    v.camX += wx - nx;
    v.camY += wy - ny;
    v.clampCamera();
  }

  private aim(sx: number, sy: number): void {
    if (!this.scene || !this.choosing) return;
    const [x, y] = this.view.tileUnder(sx, sy, innerWidth, innerHeight);
    this.scene.ghost = { x, y, size: this.choosing === 'road' ? 1 : BUILDINGS[this.choosing].size, road: this.choosing === 'road' };
  }

  private tap(sx: number, sy: number): void {
    const sc = this.scene;
    if (!sc) return;
    if (this.choosing) {
      const [x, y] = this.view.tileUnder(sx, sy, innerWidth, innerHeight);
      const problem = placeByPresident(sc.state, this.choosing, x, y, Date.now());
      this.toast(problem ?? (this.choosing === 'road' ? 'ตัดถนนแล้ว' : `สร้าง${BUILDINGS[this.choosing].name}แล้ว`));
      if (!problem) { this.crowd!.sync(); this.hud(); this.save(); this.renderPanel(true); }
      return;
    }
    const hit = this.view.hit(sx, sy, innerWidth, innerHeight, sc);
    if (hit.kind === 'citizen') {
      void this.act('talk', String(hit.id));
      this.open({ name: 'citizen', id: hit.id });
    } else if (hit.kind === 'building') this.open({ name: 'building', id: hit.id });
    else if (tileAt(sc.state, hit.x, hit.y) === 'r') this.sendMayor([hit.x, hit.y]);
  }

  private sendMayor(goal: [number, number]): void {
    const m = this.scene!.mayor;
    m.path = findPath(this.state!, [Math.round(m.x), Math.round(m.y)], [goal]) ?? [];
  }

  private readDraft(): void {
    const d = this.draft;
    if (!d || this.panel?.name !== 'trade') return;
    if (document.getElementById('amount')) d.amount = field('amount');
    d.pair = field('pair');
    d.session = field('session') as Session;
    d.at = field('at');
  }

  private async takeImage(f: Blob): Promise<void> {
    try {
      const url = await shrinkImage(f);
      if (!this.draft) return;
      this.draft.image = url;
      this.renderPanel(true);
    } catch {
      this.toast('เปิดรูปนี้ไม่ได้ ลองไฟล์ PNG หรือ JPG');
    }
  }

  private pickFile(accept: string, then: (f: File) => Promise<void>): void {
    const i = document.createElement('input');
    i.type = 'file';
    i.accept = accept;
    i.onchange = () => { if (i.files?.[0]) void then(i.files[0]); };
    i.click();
  }

  private download(text: string, name: string): void {
    const url = URL.createObjectURL(new Blob([text], { type: 'application/json' }));
    Object.assign(document.createElement('a'), { href: url, download: name }).click();
    setTimeout(() => URL.revokeObjectURL(url), 10_000);
  }

  private async saveTrade(): Promise<void> {
    this.readDraft();
    const s = this.state!;
    const d = this.draft!;
    const amount = d.win === 0 ? 0 : Number(d.amount);
    if (d.win === null) return this.toast('เลือกก่อนว่ากำไร ขาดทุน หรือเสมอทุน');
    if (d.win !== 0 && !(amount > 0)) return this.toast('ใส่จำนวนเงินก่อน');
    if (!d.pair.trim()) return this.toast('ใส่คู่เงินก่อน');
    if (!d.at) return this.toast('ใส่วันเวลาก่อน');
    this.draft = null; // a second press must not save twice
    const id = crypto.randomUUID();
    let hasImage = false;
    if (d.image) hasImage = await putImage(id, d.image).then(() => true, () => false);
    const pnl = d.win * amount || 0;
    addTrade(s, { id, at: d.at, pnl, entry: d.entry, pair: d.pair.trim().toUpperCase(), session: d.session, hasImage }, new Date());
    this.save();
    this.open(null);
    this.hud();
    this.toast(d.image && !hasImage ? 'บันทึกไม้แล้ว แต่เก็บรูปไม่ได้' : `บันทึกแล้ว ${signed(pnl)} ${s.currency} เข้าคลัง`);
    // Whoever is outside reacts first.
    const near = s.citizens.filter((c) => this.crowd!.agents.get(c.id)?.inside === null).slice(0, 4);
    const lines = pnl > 0 ? ['เงินเข้าคลังแล้วเว้ย', 'เลี้ยงก๋วยเตี๋ยวหน่อย', 'นายกเราทำได้', 'ซ่อมถนนได้ยัง'] : pnl < 0 ? ['อีกแล้วเหรอ', 'ใจเย็น เดี๋ยวก็มา', 'ป้าว่าแล้ว', 'พรุ่งนี้เอาใหม่'] : ['เท่าทุนก็บุญแล้ว'];
    near.forEach((c, i) => this.crowd!.speak(c, this.crowd!.agents.get(c.id)!, lines[i % lines.length]));
  }

  private async act(what: string, v: string): Promise<void> {
    if (what === 'reload') return location.reload();
    if (what === 'raw') return this.download(rawSave(), 'nayok-trader-เดิม.json');
    if (what === 'fresh') {
      if (confirm('เริ่มใหม่และทิ้งข้อมูลเดิมที่เปิดไม่ได้?')) this.veil(startSheet());
      return;
    }
    if (what === 'import') {
      return this.pickFile('.json,application/json', async (f) => {
        if (this.state && !confirm('ข้อมูลในเครื่องตอนนี้จะถูกแทนที่ด้วยไฟล์สำรอง ทำต่อไหม?')) return;
        const s = await importBackup(await f.text()).catch(() => null);
        if (!s) return alert('ไฟล์นี้ไม่ใช่ไฟล์สำรองของเกม');
        this.panel = null;
        this.play(s);
      });
    }
    const s = this.state;
    if (!s) return;
    const d = this.draft;
    switch (what) {
      case 'open': this.open(this.panel?.name === v ? null : { name: v } as Panel); break;
      case 'close': this.open(null); break;
      case 'paper': this.openPaper(); break;
      case 'closepaper': el('modal').innerHTML = ''; this.save(); break;
      case 'tax': this.toast(`เก็บภาษีได้ ${num(collectTax(s), 0)}`); this.hud(); this.save(); this.refreshBudget(); break;
      case 'notrade':
        if (checkIn(s, 'none', new Date())) this.toast('รายงานตัวแล้ว ความเชื่อใจ +4');
        this.hud(); this.save(); break;
      case 'win': if (d) { this.readDraft(); d.win = Number(v) as Draft['win']; this.renderPanel(true); document.getElementById('amount')?.focus(); } break;
      case 'entry': if (d) { this.readDraft(); d.entry = d.entry === v ? null : v; this.renderPanel(true); } break;
      case 'addtag': {
        const name = field('newtag').trim();
        if (!name) return this.toast('พิมพ์ชื่อปุ่มก่อน');
        this.readDraft();
        let tag = s.tags.find((t) => t.name.toLowerCase() === name.toLowerCase());
        if (!tag) s.tags.push((tag = { id: crypto.randomUUID(), name, hidden: false }));
        tag.hidden = false;
        if (d) d.entry = tag.id;
        this.save(); this.renderPanel(true); break;
      }
      case 'hidetag': { const t = s.tags.find((q) => q.id === v); if (t) t.hidden = !t.hidden; this.save(); this.renderPanel(true); break; }
      case 'pickimage': this.readDraft(); this.pickFile('image/*', (f) => this.takeImage(f)); break;
      case 'dropimage': if (d) { this.readDraft(); d.image = null; this.renderPanel(true); } break;
      case 'savetrade': if (d) await this.saveTrade(); break;
      case 'image': {
        const box = document.querySelector<HTMLElement>(`[data-image="${CSS.escape(v)}"]`);
        if (!box) break;
        if (box.firstChild) { box.replaceChildren(); break; }
        const url = await getImage(v);
        if (url) box.replaceChildren(Object.assign(document.createElement('img'), { src: url, className: 'shot', alt: 'รูปกราฟของไม้นี้' }));
        else this.toast('ไม่พบรูปในเครื่องนี้');
        break;
      }
      case 'deltrade':
        if (!confirm('ลบไม้นี้? คลังเงินและสถิติจะคำนวณใหม่')) break;
        s.trades = s.trades.filter((t) => t.id !== v);
        this.save(); this.hud(); this.renderPanel(true);
        await deleteImage(v); break;
      case 'flow': {
        const n = Number(field('flow'));
        if (!(n > 0)) return this.toast('ใส่จำนวนเงินก่อน');
        if (v === '-1' && n >= ledger(s).balance) return this.toast('ถอนได้ไม่ถึงยอดที่มีในคลัง');
        s.flows.push({ id: crypto.randomUUID(), at: minuteKey(new Date()), amount: n * Number(v) });
        this.save(); this.hud(); this.renderPanel(true); break;
      }
      case 'delflow': s.flows = s.flows.filter((f) => f.id !== v); this.save(); this.hud(); this.renderPanel(true); break;
      case 'choose': {
        this.choosing = this.choosing === v ? null : v as BuildingKind | 'road';
        this.scene!.ghost = null;
        this.canvas.classList.toggle('placing', !!this.choosing);
        this.renderPanel(true); break;
      }
      case 'policy': {
        const problem = togglePolicy(s, v as PolicyId, Date.now());
        if (problem) this.toast(problem);
        this.save(); this.hud(); this.renderPanel(true); break;
      }
      case 'citizen': this.open({ name: 'citizen', id: Number(v) }); break;
      case 'talk': {
        const c = s.citizens.find((q) => q.id === Number(v));
        const a = c && this.crowd!.agents.get(c.id);
        if (!c || !a) break;
        this.crowd!.speak(c, a);
        if (a.inside !== null) this.toast(`${c.name}: "${a.say}"`);
        break;
      }
      case 'goto': {
        const a = this.crowd!.agents.get(Number(v));
        if (a) { this.view.camX = (a.x - a.y) * 48; this.view.camY = (a.x + a.y) * 24; this.view.zoom = Math.max(this.view.zoom, 1.5); this.view.clampCamera(); }
        break;
      }
      case 'demolish':
        if (confirm('รื้อตึกนี้? คนที่ทำงานอยู่จะตกงาน') && demolish(s, Number(v), Date.now())) { this.crowd!.sync(); this.open(null); this.hud(); this.save(); }
        break;
      case 'export':
        this.download(await exportBackup(s), `nayok-trader-${dayKey(new Date())}.json`); break;
    }
  }

  private refreshBudget(): void {
    if (this.panel?.name === 'build') this.renderPanel(true);
  }
}
