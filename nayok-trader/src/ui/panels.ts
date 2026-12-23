import type { BuildingKind, EntryTag, GameState, PolicyId, Session } from '../core/types.ts';
import { BUILDINGS, MAX_POLICIES, POLICIES, ROAD_COST } from '../core/catalog.ts';
import { TRAIT_NAME } from '../core/city.ts';
import type { Crowd } from '../core/agents.ts';
import { ACT_NAME } from '../core/agents.ts';
import type { StatRow } from '../core/ledger.ts';
import { ENOUGH_TRADES, SESSION_NAME, groupStats, ledger } from '../core/ledger.ts';
import { morningPaper } from '../core/paper.ts';
import { minuteKey } from '../core/util.ts';

export const esc = (v: unknown): string =>
  String(v).replace(/[&<>"']/g, (ch) => `&#${ch.charCodeAt(0)};`);

export const num = (n: number, digits = 2): string =>
  n.toLocaleString('en-US', { maximumFractionDigits: digits });

export const signed = (n: number): string => (n > 0 ? '+' : '') + num(n);
const cls = (n: number): string => (n > 0 ? 'up' : n < 0 ? 'down' : '');

/** What the player has filled in so far, kept while the panel redraws. */
export interface Draft {
  win: 1 | -1 | 0 | null;
  amount: string;
  entry: string | null;
  pair: string;
  session: Session;
  at: string;
  image: string | null;
}

export function tradeForm(s: GameState, d: Draft): string {
  return `
    <label>ผลไม้นี้</label>
    <div class="row">
      ${([[1, 'กำไร'], [-1, 'ขาดทุน'], [0, 'เสมอทุน']] as const).map(([v, t]) => `<button data-do="win" data-v="${v}" class="${d.win === v ? 'on' : ''}">${t}</button>`).join('')}
    </div>
    ${d.win === 0 ? '' : `<label>จำนวน (${esc(s.currency)})<input id="amount" type="number" min="0" step="any" inputmode="decimal" value="${esc(d.amount)}" /></label>`}
    <label>เข้าตรงไหน</label>
    <div class="row">
      ${s.tags.filter((t) => !t.hidden).map((t) => `<button data-do="entry" data-v="${esc(t.id)}" class="${d.entry === t.id ? 'on' : ''}">${esc(t.name)}</button>`).join('')}
    </div>
    <div class="row"><input id="newtag" maxlength="20" placeholder="เพิ่มปุ่มใหม่ เช่น FVG" aria-label="ชื่อปุ่มใหม่" /><button data-do="addtag">+ เพิ่ม</button></div>
    <div class="two">
      <label>คู่เงิน<input id="pair" list="pairs" maxlength="20" value="${esc(d.pair)}" /></label>
      <label>ช่วงเวลา<select id="session">${Object.entries(SESSION_NAME).map(([k, v]) => `<option value="${k}" ${k === d.session ? 'selected' : ''}>${v}</option>`).join('')}</select></label>
    </div>
    <datalist id="pairs">${s.pairs.map((p) => `<option value="${esc(p)}"></option>`).join('')}</datalist>
    <label>วันเวลา<input id="at" type="datetime-local" value="${esc(d.at)}" /></label>
    <label>รูปกราฟ (ไม่ใส่ก็ได้)</label>
    <div class="drop" data-do="pickimage" tabindex="0" role="button">${d.image ? `<img src="${esc(d.image)}" alt="รูปกราฟที่เลือก" />` : 'กด Ctrl+V วางรูป ลากมาวาง หรือกดเพื่อเลือกไฟล์'}</div>
    ${d.image ? '<button class="plain" data-do="dropimage">เอารูปออก</button>' : ''}
    <div class="row" style="margin-top:16px"><button class="main" data-do="savetrade">บันทึก</button></div>`;
}

export function buildPanel(s: GameState, chosen: BuildingKind | 'road' | null): string {
  const card = (id: string, name: string, cost: number, text: string): string =>
    `<button class="card ${chosen === id ? 'on' : ''}" data-do="choose" data-v="${id}"><b><span>${name}</span><span>${num(cost)}</span></b><small>${text}</small></button>`;
  const kinds = (Object.keys(BUILDINGS) as BuildingKind[]).filter((k) => BUILDINGS[k].cost !== undefined);
  return `<p>เลือกแล้วแตะบนแผนที่ ตึกต้องอยู่ติดถนน</p>
    ${card('road', 'ถนน', ROAD_COST, 'ต่อจากถนนเดิม เปิดที่ให้ชาวเมืองมาสร้างบ้าน')}
    ${kinds.map((k) => card(k, BUILDINGS[k].name, BUILDINGS[k].cost!, BUILDINGS[k].text)).join('')}
    <p class="dim">งบที่มี ${num(s.budget, 0)}</p>`;
}

export function policyPanel(s: GameState): string {
  return `<p>ใช้พร้อมกันได้ ${MAX_POLICIES} นโยบาย ตอนนี้ใช้อยู่ ${s.policies.length}</p>` + (Object.keys(POLICIES) as PolicyId[]).map((id) => {
    const p = POLICIES[id];
    const on = s.policies.includes(id);
    return `<button class="card ${on ? 'on' : ''}" aria-pressed="${on}" data-do="policy" data-v="${id}"><b><span>${p.name}</span><span>${on ? 'ใช้อยู่' : ''}</span></b><small>${p.text}${p.needs ? ` (ต้องมี${BUILDINGS[p.needs].name})` : ''}</small></button>`;
  }).join('');
}

const jobName = (s: GameState, job: number | 'win' | null): string =>
  job === null ? 'ว่างงาน' : job === 'win' ? 'วินมอเตอร์ไซค์' : s.buildings.find((b) => b.id === job)?.name ?? 'ว่างงาน';

export function peoplePanel(s: GameState): string {
  const list = [...s.citizens].sort((a, b) => Number(!!b.role) - Number(!!a.role) || a.happiness - b.happiness);
  return `<p>${s.citizens.length} คน ตัวละครหลักอยู่บนสุด ที่เหลือเรียงจากคนที่ทุกข์ที่สุด</p>` + list.map((c) =>
    `<button class="card" data-do="citizen" data-v="${c.id}"><b><span>${esc(c.name)}</span><span>สุข ${Math.round(c.happiness)}</span></b><small>${esc(jobName(s, c.job))} มีเงิน ${num(c.money, 0)} บาท</small></button>`).join('');
}

export function citizenPanel(s: GameState, crowd: Crowd, id: number): string {
  const c = s.citizens.find((q) => q.id === id);
  if (!c) return '<p>คนนี้ย้ายออกจากเมืองไปแล้ว</p>';
  const a = crowd.agents.get(id);
  const place = a?.inside != null ? s.buildings.find((b) => b.id === a.inside)?.name : null;
  const bar = (label: string, v: number): string => `<label>${label} ${Math.round(v)}</label><div class="track"><i style="width:${Math.round(v)}%"></i></div>`;
  return `
    <p>${c.traits.map((t) => TRAIT_NAME[t]).join(' ')}</p>
    <p>ตอนนี้: ${a ? (a.path.length ? `กำลังไป (${ACT_NAME[a.act]})` : ACT_NAME[a.act]) : ''}${place ? ` ที่${esc(place)}` : ''}</p>
    <p>งาน: ${esc(jobName(s, c.job))}<br />บ้าน: ${c.home === null ? 'ไม่มี นอนวัดไปก่อน' : esc(s.buildings.find((b) => b.id === c.home)?.name ?? 'บ้าน')}<br />เงินในกระเป๋า: ${num(c.money, 0)} บาท</p>
    ${bar('ความสุข', c.happiness)}
    ${a ? bar('ความอิ่ม', 100 - a.hunger) + bar('แรงกาย', a.energy) : ''}
    <div class="row" style="margin-top:16px"><button data-do="talk" data-v="${id}">ทักทาย</button><button data-do="goto" data-v="${id}">ดูตัวบนแผนที่</button></div>`;
}

export function buildingPanel(s: GameState, id: number): string {
  const b = s.buildings.find((q) => q.id === id);
  if (!b) return '<p>ตึกนี้ไม่อยู่แล้ว</p>';
  const info = BUILDINGS[b.kind];
  const staff = s.citizens.filter((c) => c.job === id);
  const home = s.citizens.filter((c) => c.home === id);
  const people = (list: typeof staff): string => list.map((c) => `<button class="plain" data-do="citizen" data-v="${c.id}">${esc(c.name)}</button>`).join('');
  const book = ledger(s);
  return `<p>${info.text}</p>
    ${b.kind === 'vault' ? `<p>ในคลังมี <b>${num(book.balance)} ${esc(s.currency)}</b></p>` : ''}
    ${info.jobs ? `<h3>คนทำงาน ${staff.length}/${info.jobs}</h3><div class="row">${people(staff) || '<span class="dim">ยังไม่มีใคร</span>'}</div>` : ''}
    ${info.homes ? `<h3>คนอาศัย ${home.length}/${info.homes}</h3><div class="row">${people(home) || '<span class="dim">ยังว่าง</span>'}</div>` : ''}
    ${info.cost !== undefined ? `<p><button data-do="demolish" data-v="${id}">รื้อ ได้งบคืน ${num(Math.floor(info.cost / 2))}</button></p>` : ''}`;
}

function statTable(title: string, rows: StatRow[], name: (key: string) => string): string {
  return `<h3>${title}</h3><div class="scroll"><table><thead><tr><th></th><th>ไม้</th><th>ชนะ</th><th>เฉลี่ย/ไม้</th><th>รวม</th></tr></thead><tbody>
    ${rows.map((r) => `<tr><td>${esc(name(r.key))}${r.count < ENOUGH_TRADES ? ' <small>*</small>' : ''}</td><td>${r.count}</td><td>${r.winRate === null ? '-' : `${Math.round(r.winRate * 100)}%`}</td><td class="${cls(r.average)}">${signed(r.average)}</td><td class="${cls(r.total)}">${signed(r.total)}</td></tr>`).join('')}
  </tbody></table></div>`;
}

const tagName = (tags: readonly EntryTag[], id: string | null): string => tags.find((t) => t.id === id)?.name ?? 'ไม่ได้ระบุ';

export function statsPanel(s: GameState): string {
  if (!s.trades.length) return '<p>ยังไม่มีไม้ที่จด พอจดไม้แรก สถิติจะขึ้นตรงนี้</p>';
  const book = ledger(s);
  const all = groupStats(s.trades, () => 'all')[0]!;
  const recent = [...s.trades].sort((a, b) => (a.at < b.at ? 1 : -1));
  return `
    <div class="scroll"><table><tbody>
      <tr><td>กำไร/ขาดทุนรวม</td><td class="${cls(all.total)}">${signed(all.total)} ${esc(s.currency)}</td></tr>
      <tr><td>จำนวนไม้</td><td>${all.count}</td></tr>
      <tr><td>อัตราชนะ</td><td>${all.winRate === null ? '-' : `${Math.round(all.winRate * 100)}%`}</td></tr>
      <tr><td>แพ้ติดกันสูงสุด</td><td>${book.worstStreak} ไม้</td></tr>
      <tr><td>พอร์ตเคยลดจากจุดสูงสุด</td><td>${num(book.maxDrawdown * 100, 1)}%</td></tr>
      <tr><td>ตอนนี้ลดจากจุดสูงสุด</td><td>${num(book.drawdown * 100, 1)}%</td></tr>
    </tbody></table></div>
    ${statTable('ตามจุดเข้า', groupStats(s.trades, (t) => t.entry ?? ''), (k) => tagName(s.tags, k))}
    ${statTable('ตามคู่เงิน', groupStats(s.trades, (t) => t.pair), (k) => k)}
    ${statTable('ตามช่วงเวลา', groupStats(s.trades, (t) => t.session), (k) => SESSION_NAME[k as Session] ?? k)}
    <p class="dim">* น้อยกว่า ${ENOUGH_TRADES} ไม้ ยังสรุปไม่ได้</p>
    <h3>ไม้ที่จดไว้</h3>
    ${recent.map((t) => `<div class="paper" style="margin-top:8px;padding:8px 12px;box-shadow:none">
      <div class="row" style="margin:0;justify-content:space-between"><b class="${cls(t.pnl)}">${signed(t.pnl)}</b><span>${esc(tagName(s.tags, t.entry))}</span><span>${esc(t.pair)}</span><span>${SESSION_NAME[t.session]}</span></div>
      <div class="row" style="margin:0"><small>${esc(t.at.replace('T', ' '))}</small>${t.hasImage ? `<button class="plain" data-do="image" data-v="${esc(t.id)}">ดูรูป</button>` : ''}<button class="plain" data-do="deltrade" data-v="${esc(t.id)}">ลบ</button></div>
      <div data-image="${esc(t.id)}"></div></div>`).join('')}`;
}

export function settingsPanel(s: GameState): string {
  return `
    <h3>ฝาก / ถอนเงินพอร์ต</h3>
    <p class="dim">คลังเงินเปลี่ยนตาม แต่ไม่นับเป็นกำไรขาดทุน</p>
    <div class="row"><input id="flow" type="number" min="0" step="any" inputmode="decimal" placeholder="จำนวน (${esc(s.currency)})" aria-label="จำนวนเงิน" /><button data-do="flow" data-v="1">ฝาก</button><button data-do="flow" data-v="-1">ถอน</button></div>
    ${[...s.flows].reverse().map((f) => `<div class="row"><small>${esc(f.at.replace('T', ' '))}</small><span>${f.amount > 0 ? 'ฝาก' : 'ถอน'} ${num(Math.abs(f.amount))}</span><button class="plain" data-do="delflow" data-v="${esc(f.id)}">ลบ</button></div>`).join('')}
    <h3>ปุ่มจุดเข้า</h3>
    ${s.tags.map((t) => `<div class="row"><input data-tag="${esc(t.id)}" maxlength="20" value="${esc(t.name)}" aria-label="ชื่อปุ่ม" /><button data-do="hidetag" data-v="${esc(t.id)}">${t.hidden ? 'แสดง' : 'ซ่อน'}</button></div>`).join('')}
    <h3>สำรองข้อมูล</h3>
    <p class="dim">ข้อมูลอยู่ในเบราว์เซอร์เครื่องนี้ที่เดียว ล้างเบราว์เซอร์แล้วหาย ควรดาวน์โหลดเก็บไว้เป็นระยะ</p>
    <div class="row"><button data-do="export">ดาวน์โหลดไฟล์สำรอง</button><button data-do="import">เปิดไฟล์สำรอง</button></div>`;
}

export function paperSheet(s: GameState, today: Date): string {
  const p = morningPaper(s, today);
  return `<div class="paper sheet news" role="dialog" aria-label="หนังสือพิมพ์">
    <h1 class="name">${esc(s.countryName)}รายวัน</h1>
    <div class="date"><span>${today.toLocaleDateString('th-TH', { weekday: 'long', day: 'numeric', month: 'long' })}</span><span>ฉบับละ 5 บาท</span></div>
    <h2>${esc(p.headline)}</h2><p>${esc(p.lead)}</p>
    <div class="cols"><div><h3 style="margin:0">ข่าวเมือง</h3>${p.items.length ? `<ul>${p.items.map((t) => `<li>${esc(t)}</li>`).join('')}</ul>` : '<p>เมื่อวานไม่มีข่าว นักข่าวไปกินก๋วยเตี๋ยว</p>'}</div>
    <div><h3 style="margin:0">ตามรอยนายกเก่า</h3><p>${esc(p.story)}</p></div></div>
    <p style="margin-top:18px"><button class="main" data-do="closepaper">พับหนังสือพิมพ์</button></p></div>`;
}

export const startSheet = (): string => `<form class="paper sheet" id="start">
  <h1 style="font-size:40px">นายกเทรดเดอร์</h1>
  <p>นายกคนเก่าหอบเงินหนีไปเมื่อคืน เช้านี้คุณเลยได้เป็นนายก พอร์ตเทรดของคุณคือเงินในคลังของประเทศ</p>
  <label>ชื่อประเทศ<input id="country" required maxlength="24" value="สารขัณฑ์" /></label>
  <div class="two"><label>ยอดพอร์ตตอนนี้<input id="balance" type="number" required min="0.01" step="any" inputmode="decimal" /></label>
  <label>หน่วยเงิน<select id="currency"><option>USC</option><option>USD</option><option>THB</option></select></label></div>
  <div class="row" style="margin-top:18px"><button class="main">รับตำแหน่ง</button><button type="button" data-do="import">เปิดไฟล์สำรอง</button></div></form>`;

export const newDraft = (pair: string, session: Session, now: Date): Draft =>
  ({ win: null, amount: '', entry: null, pair, session, at: minuteKey(now), image: null });
