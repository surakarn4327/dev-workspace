import type { BuildingKind, PolicyId } from './types.ts';

export interface BuildingInfo {
  name: string;
  size: 1 | 2;
  jobs: number;
  homes: number;
  /** Set when the president can place it. */
  cost?: number;
  /** Happiness it adds to the whole city (first one full, more give less). */
  joy: number;
  text: string;
}

export const BUILDINGS: Record<BuildingKind, BuildingInfo> = {
  house: { name: 'บ้าน', size: 1, jobs: 0, homes: 4, joy: 0, text: 'ชาวเมืองสร้างเอง' },
  shop: { name: 'ร้านค้า', size: 1, jobs: 2, homes: 2, joy: 0, text: 'ชาวเมืองเปิดเอง' },
  noodle: { name: 'ร้านก๋วยเตี๋ยว', size: 1, jobs: 2, homes: 2, joy: 0, text: 'ชาวเมืองเปิดเอง' },
  mart: { name: 'ร้านสะดวกซื้อ', size: 1, jobs: 3, homes: 0, joy: 0, text: 'ชาวเมืองเปิดเอง' },
  govhouse: { name: 'ทำเนียบ', size: 2, jobs: 4, homes: 0, joy: 0, text: 'ที่ทำงานของท่านนายก' },
  vault: { name: 'คลังเงิน', size: 2, jobs: 2, homes: 0, joy: 0, text: 'เงินในคลังเท่ากับพอร์ตจริงของคุณ' },
  ruin: { name: 'ตึกร้างนายกเก่า', size: 2, jobs: 0, homes: 0, joy: 0, text: 'โครงการร้อยล้านที่เหลือแต่เสา เงินหายไปพร้อมนายกคนก่อน' },
  park: { name: 'สวนสาธารณะ', size: 1, jobs: 1, homes: 0, cost: 120, joy: 3, text: 'ที่พักใจของคนทั้งเมือง' },
  police: { name: 'สถานีตำรวจ', size: 1, jobs: 4, homes: 0, cost: 300, joy: 4, text: 'งาน 4 ตำแหน่ง คนอุ่นใจขึ้น' },
  market: { name: 'ตลาดสด', size: 2, jobs: 6, homes: 0, cost: 450, joy: 5, text: 'งาน 6 ตำแหน่ง มีของกินทั้งวัน' },
  school: { name: 'โรงเรียน', size: 2, jobs: 5, homes: 0, cost: 500, joy: 6, text: 'งาน 5 ตำแหน่ง ใช้คู่กับนโยบายเรียนฟรีได้' },
  temple: { name: 'วัด', size: 2, jobs: 2, homes: 0, cost: 600, joy: 7, text: 'ที่ทำบุญและพบปะ คนใจเย็นลง' },
  hospital: { name: 'โรงพยาบาล', size: 2, jobs: 6, homes: 0, cost: 900, joy: 9, text: 'งาน 6 ตำแหน่ง คนสบายใจขึ้นมากที่สุด' },
};

export const ROAD_COST = 10;

export interface PolicyInfo {
  name: string;
  text: string;
  tax: number;
  joy: number;
  excludes?: PolicyId;
  needs?: BuildingKind;
}

export const MAX_POLICIES = 2;

export const POLICIES: Record<PolicyId, PolicyInfo> = {
  lowtax: { name: 'ลดภาษี', text: 'ภาษีลด 30% ความสุข +8', tax: 0.7, joy: 8, excludes: 'hightax' },
  hightax: { name: 'ขึ้นภาษี', text: 'ภาษีเพิ่ม 30% ความสุข -8', tax: 1.3, joy: -8, excludes: 'lowtax' },
  freebus: { name: 'รถเมล์ฟรี', text: 'ภาษีลด 15% ความสุข +5', tax: 0.85, joy: 5 },
  nightmarket: { name: 'ตลาดนัดกลางคืน', text: 'ภาษีเพิ่ม 10% คนออกมาเดินเล่นหลังค่ำ', tax: 1.1, joy: 1, needs: 'market' },
  freeschool: { name: 'เรียนฟรี', text: 'ภาษีลด 10% ความสุข +6', tax: 0.9, joy: 6, needs: 'school' },
  cleancity: { name: 'เมืองสะอาด', text: 'ภาษีลด 5% ความสุข +2 ถนนไม่มีขยะ', tax: 0.95, joy: 2 },
};
