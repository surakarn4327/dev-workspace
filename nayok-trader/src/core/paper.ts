import type { GameState } from './types.ts';
import { ledger } from './ledger.ts';
import { averageHappiness, noodlePrice } from './sim.ts';
import { dayKey } from './util.ts';

export interface Paper {
  headline: string;
  lead: string;
  items: string[];
  story: string;
}

/** The previous leader's trail. One piece turns up every few days of reporting in. */
export const STORY: readonly { days: number; text: string }[] = [
  { days: 0, text: 'นายกคนเก่าขึ้นเครื่องไปกลางดึก บอกแม่บ้านว่า "ไปซื้อน้ำปลาแป๊บเดียว" จนป่านนี้ยังไม่กลับ' },
  { days: 2, text: 'เลขาปราณีเปิดลิ้นชักนายกเก่า เจอใบเสร็จตึกร้อยล้าน แต่ตึกที่เห็นมีแค่เสา' },
  { days: 4, text: 'ช่างที่ตึกร้างบอกว่าเสาทุกต้นกลวง ข้างในยัดหนังสือพิมพ์เก่าแทนเหล็ก' },
  { days: 7, text: 'ลุงหนวดสาบานว่าคืนก่อนหนี เห็นรถเสี่ยโต้งจอดหน้าทำเนียบ "แต่ลุงไม่ได้พูดนะ"' },
  { days: 10, text: 'เสี่ยโต้งแถลงว่าไม่รู้จักนายกเก่า ทั้งที่รูปถ่ายคู่กันแขวนอยู่ข้างหลังตอนแถลง' },
  { days: 14, text: 'แจ๋ว นสพ. ได้โปสการ์ดจากต่างแดน ไม่มีชื่อคนส่ง เขียนว่า "น้ำปลาที่นี่แพงมาก"' },
  { days: 20, text: 'ในโปสการ์ดมีเลขบัญชีธนาคารจางๆ เลขาปราณีเก็บใส่ซองแล้วล็อกตู้ไว้' },
  { days: 30, text: 'บัญชีนั้นเปิดในชื่อป้าสมศรี ป้าบอกว่าเคยเซ็นอะไรให้สักอย่างแลกกับกะละมังหนึ่งใบ' },
];

function hash(text: string): number {
  let h = 7;
  for (const ch of text) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  return h;
}

/** Morning edition for `today`, about what happened the day before. Same day, same paper. */
export function morningPaper(s: GameState, today: Date): Paper {
  const y = new Date(today);
  y.setDate(y.getDate() - 1);
  const yesterday = dayKey(y);
  const book = ledger(s);
  const price = noodlePrice(book.prosperity);
  const pnl = s.trades.filter((t) => t.at.startsWith(yesterday)).map((t) => t.pnl);
  const sum = pnl.reduce((a, b) => a + b, 0);
  const vary = <T,>(list: readonly T[]): T => list[hash(dayKey(today)) % list.length]!;

  let headline: string;
  let lead: string;
  if (dayKey(new Date(s.createdAt)) === dayKey(today)) {
    headline = 'นายกเก่าเผ่น นายกใหม่รับเละ';
    lead = `${s.countryName}ได้นายกคนใหม่แบบงงๆ ชาวบ้านถามคำเดียว "คนนี้จะอยู่ถึงสงกรานต์ไหม"`;
  } else if (book.stage === 'crisis' || book.stage === 'bankrupt') {
    headline = vary(['คลังโหรงเหรง ม็อบมาแล้ว', 'ประเทศจะไปทางไหน ป้าสมศรีก็อยากรู้']);
    lead = 'ชาวบ้านถือป้ายไปหน้าทำเนียบ บางคนมาประท้วง บางคนมาขายลูกชิ้น';
  } else if (book.losingStreak >= 5) {
    headline = `นายกพลาด ${book.losingStreak} หนรวด`;
    lead = 'ป้าสมศรีบอก "เคยเห็นหนักกว่านี้ สมัยผัวเก่าป้าเล่นหวย"';
  } else if (book.stage === 'strained') {
    headline = vary(['ของแพงทั้งแผ่นดิน', 'รัดเข็มขัดกันจนหมดรู']);
    lead = `ก๋วยเตี๋ยวขึ้นเป็นชามละ ${price} บาท ลูกชิ้นหายไปหนึ่งลูกอย่างมีพิรุธ`;
  } else if (pnl.length && sum > 0) {
    headline = vary(['เงินเข้าคลัง นายกยิ้มจนแก้มปริ', 'คลังยิ้มได้ ชาวบ้านขอยืมหน่อย']);
    lead = 'ลุงหนวดชมว่าเก่ง แล้วถามต่อทันทีว่าเมื่อไหร่จะซ่อมถนนหน้าบ้าน';
  } else if (pnl.length && sum < 0) {
    headline = vary(['เงินหายจากคลัง นายกบอกเดี๋ยวมันก็มา', 'คลังแฟบนิดหน่อย นายกยังดูดีเหมือนเดิม']);
    lead = 'นักวิชาการชี้เป็นเรื่องปกติ ส่วนลุงหนวดชี้ไปที่นายก';
  } else if (s.checkins[yesterday] === 'none') {
    headline = vary(['นายกนั่งเฉยๆ ทั้งวัน ประเทศยังอยู่', 'เมื่อวานไม่มีอะไรเกิดขึ้น ประชาชนแตกตื่น']);
    lead = 'ฝ่ายค้านหาเรื่องด่าไม่เจอ ขอเลื่อนแถลงข่าวไปก่อน';
  } else if (s.missStreak >= 1) {
    headline = 'นายกหายตัว! ใครเห็นช่วยแจ้ง';
    lead = 'เลขาปราณีแจ้งว่านายก "ติดธุระ" ซึ่งเป็นประโยคเดียวกับที่ใช้ตอนนายกเก่าหนี';
  } else {
    headline = vary(['บ้านเมืองเงียบสงบ น่าสงสัย', 'หมาหน้าทำเนียบออกลูก 6 ตัว']);
    lead = averageHappiness(s) > 55 ? 'ชาวบ้านบอกอยู่กันได้ ไม่มีอะไรจะบ่น แต่ก็บ่นอยู่ดี' : 'ชาวบ้านเริ่มมองหน้ากันแบบมีเรื่องจะพูด';
  }

  const days = Object.keys(s.checkins).length;
  const items = s.news.filter((n) => dayKey(new Date(n.at)) === yesterday).slice(0, 4).map((n) => n.text);
  return { headline, lead, items, story: STORY.filter((p) => p.days <= days).at(-1)!.text };
}
