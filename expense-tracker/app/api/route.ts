// --------------------(IMPORTS & GEMINI SCHEMA)------------------------
import { NextResponse } from "next/server";
import { GoogleGenAI, Type, Schema } from "@google/genai";
import { createClient, SupabaseClient } from "@supabase/supabase-js";

const receiptItemSchema: Schema = {
  type: Type.OBJECT,
  properties: {
    name: {
      type: Type.STRING,
      description:
        "ชื่อสินค้าแบบย่อกระชับ (คงชื่อหลัก ยี่ห้อ ขนาด/น้ำหนักต่อหน่วย และคำว่า แช่เย็น/แช่แข็ง ไว้ แต่ตัดคำฟุ่มเฟือยท้ายบิลออก)",
    },
    qty: { type: Type.NUMBER, description: "จำนวนหรือน้ำหนัก (ตัวเลข เช่น 1, 2, 0.466)" },
    unit: { type: Type.STRING, description: "หน่วยวัดตามบิล เช่น กก., กรัม, แพ็ค, ถุง, ขวด, กล่อง, ชิ้น" },
    unitPrice: { type: Type.NUMBER, description: "ราคาต่อหน่วย (บาท)" },
    discount: { type: Type.NUMBER, description: "ส่วนลดของรายการนี้ (บาท) หากไม่มีให้ใส่ 0" },
    totalPrice: { type: Type.NUMBER, description: "ราคารวมสุทธิของรายการนี้ (บาท)" },
  },
  required: ["name", "qty", "unit", "unitPrice", "discount", "totalPrice"],
};

const receiptSchema: Schema = {
  type: Type.OBJECT,
  properties: {
    date: { type: Type.STRING, description: "วันที่ในบิล รูปแบบ YYYY-MM-DD (ค.ศ.) เท่านั้น" },
    type: { type: Type.STRING, enum: ["INCOME", "EXPENSE"] },
    category: {
      type: Type.STRING,
      enum: [
        "วัตถุดิบอาหาร/ของสด",
        "บรรจุภัณฑ์",
        "ค่าที่/ค่าเช่าแผง",
        "ค่าแรง/ค่าน้ำมัน",
        "ยอดขาย/รายรับ",
        "อื่นๆ/เงินทอน",
      ],
    },
    merchant: {
      type: Type.STRING,
      description: "ชื่อแบรนด์ร้านค้าหรือห้างที่เรียกจริงพร้อมชื่อสาขา (ตัดคำว่า บมจ./บจก./PCL/จำกัด และรหัสสาขาในวงเล็บออก)",
    },
    amount: {
      type: Type.NUMBER,
      description: "ยอดเงินสุทธิทั้งบิลตาม TOTAL / ยอดรวม / สุทธิ เท่านั้น (ห้ามนำยอดชำระด้วย QR บางส่วนมาบวกเพิ่ม)",
    },
    note: { type: Type.STRING, description: "บันทึกช่วยจำสั้นๆ (กรณีเป็นสลิปโอนเงินไม่มีรายการสินค้า)" },
    itemList: {
      type: Type.ARRAY,
      items: receiptItemSchema,
      description: "รายการสินค้าแต่ละชิ้นพร้อมราคาต่อหน่วยและราคารวม",
    },
  },
  required: ["date", "type", "category", "merchant", "amount", "note", "itemList"],
};
// ------------------------------------------------------------------

// --------------------(CLIENT, DATE & ERROR HELPERS)-----------------
let cachedSupabase: SupabaseClient | null = null;

function getSupabase(): SupabaseClient {
  if (cachedSupabase) return cachedSupabase;
  const url = process.env.SUPABASE_URL;
  const key = process.env.SUPABASE_SERVICE_ROLE_KEY;
  if (!url || !key) {
    throw new Error("ยังไม่ได้ตั้งค่า SUPABASE_URL หรือ SUPABASE_SERVICE_ROLE_KEY");
  }
  cachedSupabase = createClient(url, key, { auth: { persistSession: false } });
  return cachedSupabase;
}

function getGemini(): GoogleGenAI {
  const apiKey = process.env.GEMINI_API_KEY;
  if (!apiKey) {
    throw new Error("ยังไม่ได้ตั้งค่า GEMINI_API_KEY");
  }
  return new GoogleGenAI({ apiKey });
}

function normalizeDate(dateStr?: string): string {
  if (dateStr && dateStr.trim().length >= 10) {
    const clean = dateStr.trim().slice(0, 10);
    const parts = clean.split("-");
    if (parts.length === 3) {
      let y = parseInt(parts[0], 10);
      if (!Number.isNaN(y) && y > 2400) y -= 543;
      return `${String(y).padStart(4, "0")}-${parts[1].padStart(2, "0")}-${parts[2].padStart(2, "0")}`;
    }
    return clean;
  }
  const now = new Date();
  let y = now.getFullYear();
  if (y > 2400) y -= 543;
  return `${y}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
}

function formatThaiError(error: any): string {
  const msg = String(error?.message || error || "");
  const status = error?.status;

  if (status === 503 || msg.includes("503") || msg.includes("UNAVAILABLE") || msg.includes("high demand")) {
    return "ระบบ AI กำลังมีผู้ใช้งานหนาแน่นชั่วคราว (Error 503)\n💡 กรุณารอ 10–30 วินาที แล้วกดสแกนใหม่ หรือกด 'กรอกเอง'";
  }
  if (status === 429 || msg.includes("429") || msg.includes("RESOURCE_EXHAUSTED") || msg.includes("quota")) {
    return "ใช้งานสแกนบิลเกินโควตาในขณะนี้ (Error 429)\n💡 กรุณารอ 1 นาทีแล้วลองใหม่ หรือกด 'กรอกเอง'";
  }
  if (status === 404 || msg.includes("NOT_FOUND")) {
    return `ไม่พบโมเดล AI ที่ระบุในระบบ (${msg})\n💡 ตรวจสอบรายชื่อโมเดลในไฟล์ src/app/api/route.ts`;
  }
  return `เกิดข้อผิดพลาด: ${msg}`;
}
// ------------------------------------------------------------------

// --------------------(SCAN POST-PROCESSOR & DICTIONARY)-------------
function cleanShortItemName(rawName: string): string {
  return rawName
    .replace(/\(\d{8,}\)\w*/g, " ")
    .replace(/[Xx]\s*1(?=\s|$|แพ็ค|ชิ้น|ถุง|กล่อง|ขวด)/g, " ")
    .replace(/(กก\.ละ|แพ็คละ|ชิ้นละ|กล่องละ|ถุงละ|ขวดละ|ลดM|\(ใหม่\))/g, " ")
    .replace(/(\d+)\s*กรัม/g, "$1ก.")
    .replace(/(\d+)\s*ลิตร/g, "$1ล.")
    .replace(/\s+/g, " ")
    .trim();
}

function cleanMerchantName(rawMerchant: string): string {
  return rawMerchant
    .replace(/\(\d+\)/g, " ")
    .replace(/^(บริษัท|บจก\.|บมจ\.)\s*/g, "")
    .replace(/\s*(จำกัด\s*\(มหาชน\)|จำกัด|PCL|CO\.,?\s*LTD\.?)$/gi, "")
    .replace(/\s+/g, " ")
    .trim();
}

async function getDatabaseHints(): Promise<string> {
  try {
    const supabase = getSupabase();
    const [itemsRes, merchantsRes] = await Promise.all([
      supabase
        .from("transaction_items")
        .select("name")
        .order("id", { ascending: false })
        .limit(120),
      supabase
        .from("transactions")
        .select("merchant")
        .order("created_at", { ascending: false })
        .limit(80),
    ]);

    const hints: string[] = [];

    if (merchantsRes.data && merchantsRes.data.length > 0) {
      const uniqueMerchants = Array.from(
        new Set(
          merchantsRes.data
            .map((r: any) => String(r?.merchant || "").trim())
            .filter((m: string) => m.length > 0 && m !== "-")
        )
      ).slice(0, 30);
      if (uniqueMerchants.length > 0) {
        hints.push(
          `- ชื่อร้านค้ามาตรฐานที่เคยบันทึกไว้แล้ว (หากเป็นร้านและสาขาเดิมให้ใช้ชื่อนี้เพื่อให้ตรงกัน): ${uniqueMerchants.join(", ")}`
        );
      }
    }

    if (itemsRes.data && itemsRes.data.length > 0) {
      const uniqueNames = Array.from(
        new Set(
          itemsRes.data
            .map((r: any) => String(r?.name || "").trim())
            .filter((n: string) => n.length > 0 && n.length <= 45)
        )
      ).slice(0, 40);
      if (uniqueNames.length > 0) {
        hints.push(
          `- ชื่อสินค้ามาตรฐานที่ร้านเคยบันทึกไว้แล้ว (หากตรงกับสินค้าเดิมให้ใช้ชื่อนี้เพื่อให้ตรงกัน): ${uniqueNames.join(", ")}`
        );
      }
    }

    return hints.length > 0 ? `\n${hints.join("\n")}` : "";
  } catch {
    return "";
  }
}

function sanitizeScannedData(parsed: any) {
  const cleanAmount = Number(parsed?.amount) || 0;
  const rawList = Array.isArray(parsed?.itemList) ? parsed.itemList : [];

  const itemList = rawList
    .filter((it: any) => it && typeof it.name === "string" && it.name.trim() !== "")
    .map((it: any) => {
      const name = cleanShortItemName(String(it.name));
      const qty = Number(it.qty) > 0 ? Number(it.qty) : 1;
      const unit = String(it.unit || "ชิ้น").trim() || "ชิ้น";
      const discount = Number(it.discount) >= 0 ? Number(it.discount) : 0;

      let unitPrice = Number(it.unitPrice) >= 0 ? Number(it.unitPrice) : 0;
      let totalPrice = Number(it.totalPrice) >= 0 ? Number(it.totalPrice) : 0;

      if (totalPrice > 0 && unitPrice === 0 && qty > 0) {
        unitPrice = Number(((totalPrice + discount) / qty).toFixed(2));
      } else if (unitPrice > 0 && totalPrice === 0) {
        totalPrice = Math.max(0, Number((qty * unitPrice - discount).toFixed(2)));
      }

      return {
        name,
        qty,
        unit,
        unitPrice,
        discount,
        totalPrice,
      };
    });

  const sumItems = itemList.reduce((acc: number, it: any) => acc + (Number(it.totalPrice) || 0), 0);
  let note = String(parsed?.note || "").trim();

  if (itemList.length > 0 && cleanAmount > 0 && Math.abs(sumItems - cleanAmount) >= 1) {
    const diffNote = `ยอดรวมรายการย่อย ${sumItems.toFixed(2)} บ. / ยอดสุทธิบิล ${cleanAmount.toFixed(2)} บ.`;
    note = note ? `${note} (${diffNote})` : diffNote;
  }

  const cleanedMerchant = cleanMerchantName(String(parsed?.merchant || "-"));

  return {
    date: normalizeDate(parsed?.date),
    type: parsed?.type === "INCOME" ? "INCOME" : "EXPENSE",
    category: parsed?.category || "วัตถุดิบอาหาร/ของสด",
    merchant: cleanedMerchant || "-",
    amount: cleanAmount,
    note,
    itemList,
  };
}
// ------------------------------------------------------------------

// --------------------(GET TRANSACTIONS)-----------------------------
export async function GET() {
  try {
    const supabase = getSupabase();
    const { data, error } = await supabase
      .from("transactions")
      .select(`
        id, date, type, category, merchant, amount, note, created_at,
        transaction_items ( name, qty, unit, unit_price, discount, total_price, sort_order )
      `)
      .order("date", { ascending: false })
      .order("created_at", { ascending: false });

    if (error) throw error;

    const formatted = (data || []).map((row: any) => {
      const sortedItems = (row.transaction_items || [])
        .sort((a: any, b: any) => (a.sort_order ?? 0) - (b.sort_order ?? 0))
        .map((it: any) => ({
          name: it.name,
          qty: Number(it.qty) || 1,
          unit: it.unit || "ชิ้น",
          unitPrice: Number(it.unit_price) || 0,
          discount: Number(it.discount) || 0,
          totalPrice: Number(it.total_price) || 0,
        }));

      return {
        id: row.id,
        date: normalizeDate(row.date),
        type: row.type,
        category: row.category,
        merchant: row.merchant,
        amount: Number(row.amount) || 0,
        note: row.note || "",
        itemList: sortedItems,
      };
    });

    return NextResponse.json({ data: formatted });
  } catch (error: any) {
    return NextResponse.json({ error: formatThaiError(error) }, { status: 500 });
  }
}
// ------------------------------------------------------------------

// --------------------(POST SCAN & CREATE)---------------------------
export async function POST(req: Request) {
  try {
    const body = await req.json();

    if (body.action === "scan") {
      const ai = getGemini();
      const dbHints = await getDatabaseHints();
      const models = [
        "gemini-3.5-flash-lite",
        "gemini-3.8-flash",
        "gemini-3.1-flash-lite",
        "gemini-3.6-flash",
      ];

      const domainContext = `
กติกาการจัดหมวดหมู่ (เลือกให้ตรงที่สุด 1 หมวด):
1. "วัตถุดิบอาหาร/ของสด": ของสด ซอส เครื่องปรุง ข้าว สาหร่าย ปลา แซลมอน กุ้ง ปูอัด ไข่กุ้ง ไข่ม้วน น้ำมันพืช เครื่องดื่ม จากซุปเปอร์มาร์เก็ต/ห้องเย็น
2. "บรรจุภัณฑ์": ถุง กล่อง ฝา แก้ว หลอด ช้อน ส้อม ตะเกียบ กระดาษห่อ
3. "ค่าที่/ค่าเช่าแผง": ค่าที่ขายของ ค่าเช่าล็อก ค่าฝากร่ม ค่าพื้นที่ตลาด
4. "ค่าแรง/ค่าน้ำมัน": ค่าแรงพนักงาน ค่าน้ำมันรถ ค่าเดินทาง ค่าส่งของ
5. "ยอดขาย/รายรับ": เงินเข้า (INCOME) ยอดขายหน้าร้าน รายรับจากการขาย
6. "อื่นๆ/เงินทอน": รายการจิปาถะอื่นๆ

กติกาการตั้งชื่อร้านค้า/ห้าง (merchant) — ใช้ได้กับทุกร้านและทุกสาขา:
- แปลงชื่อนิติบุคคลทางภาษีบนหัวบิลให้เป็น "ชื่อแบรนด์ร้านค้าที่คนทั่วไปเรียกจริง + ชื่อสาขา (ถ้ามี)" โดยตัดคำว่า บริษัท, บมจ., บจก., PCL, จำกัด, CO.,LTD. และรหัสตัวเลขสาขาในวงเล็บออก:
  1. กลุ่ม ซีพี แอ็กซ์ตร้า (CP AXTRA / CP Axtra PCL / บมจ. ซีพี แอ็กซ์ตร้า):
     - หากหัวบิลเขียน "CP AXTRA" ตามด้วยรหัสสาขา 4 หลักในวงเล็บ (เช่น (5533)) หรือมีคำว่า "My Lotus's" / "คลับการ์ด" / "ได้รับคอยน์" -> ใช้ "โลตัส + ชื่อสาขา" (เช่น "โลตัส หนองจอก", "โลตัส มีนบุรี")
     - หากหัวบิลเขียน "CP Axtra PCL" หรือมีคำว่า "มูลค่าสินค้ารวม VAT" / "TID:" / "Makro PRO" / "รหัสสมาชิก" -> ใช้ "แม็คโคร + ชื่อสาขา" (เช่น "แม็คโคร หนองจอก", "แม็คโคร รังสิต")
  2. กลุ่มร้านค้าปลีกและซุปเปอร์มาร์เก็ตอื่นๆ:
     - บจก. เอก-ชัย ดีสทริบิวชั่น ซิสเทม -> "โลตัส + ชื่อสาขา (ถ้ามี)"
     - บจก. ซีพี ออลล์ / CP ALL -> "7-Eleven + ชื่อสาขา (ถ้ามี)"
     - บจก. เซ็นทรัล ฟู้ด รีเทล -> "Tops + ชื่อสาขา (ถ้ามี)"
     - บจก. บิ๊กซี ซูเปอร์เซ็นเตอร์ -> "Big C + ชื่อสาขา (ถ้ามี)"
  3. ร้านค้าทั่วไป / ห้องเย็น / ซัพพลายเออร์:
     - ใช้ชื่อร้านหรือชื่อห้องเย็นหลักให้สั้นกระชับ (เช่น "ห้องเย็น ป.ปณัฐดา" โดยตัดคำว่า บริษัท/จำกัด ออก)
${dbHints}
`;

      let lastError: any;
      for (const modelName of models) {
        try {
          const response = await ai.models.generateContent({
            model: modelName,
            contents: [
              { inlineData: { data: body.image, mimeType: body.mimeType } },
              `อ่านบิล/สลิปนี้เป็น JSON แปลงปี พ.ศ. เป็น ค.ศ. เสมอ วันที่เอาเฉพาะ YYYY-MM-DD
${domainContext}
กติกาการอ่านและย่อชื่อสินค้า (ใช้ได้กับทั้งสินค้าเก่าและสินค้าใหม่):
1. เลือก category และ merchant ให้ตรงกับกติกาด้านบน และดึงยอด amount เฉพาะยอดสุทธิทั้งบิล (TOTAL / ยอดรวม / สุทธิ) ห้ามนำยอด "ชำระด้วย QR" บางส่วนมาบวกเพิ่ม
2. ย่อชื่อสินค้าใน name ให้สั้นกระชับ (ไม่เกิน 25–35 ตัวอักษร) โดย:
   - เก็บ "ชื่อสินค้าหลัก + ยี่ห้อ + ขนาด/น้ำหนักต่อหน่วย (เช่น 500ก., 1กก., 2กก., 1ล.) + คำสำคัญ (เช่น แช่เย็น/แช่แข็ง/แล่)" ไว้ครบถ้วน
   - ตัดคำฟุ่มเฟือยท้ายบรรทัดออก เช่น กก.ละ, แพ็คละ, ชิ้นละ, X1, x1, 2M, รหัสสินค้า/บาร์โค้ด, และรายละเอียดเกรดไซส์ยิบย่อย (เช่น 61-65 ตัว/กก., 5-6กก./ตัว)
   - ห้ามเปลี่ยนยี่ห้อหรือประเภทเอง (เช่น บิลเขียน โมมิจิ ห้ามเปลี่ยนเป็น นามิมิจิ, บิลเขียน แช่เย็น ห้ามเปลี่ยนเป็น แช่แข็ง)
3. ดึง itemList ทุกชิ้นในบิล ระบุ name, qty, unit, unitPrice (ราคาต่อหน่วย), discount (ส่วนลด ถ้าไม่มีใส่ 0), totalPrice (ราคารวมสุทธิของรายการนั้น)
4. หากบิลบอกเฉพาะราคารวมกับจำนวน ให้คำนวณ unitPrice = totalPrice / qty
5. หากเป็นสลิปโอนเงินไม่มีรายการสินค้า ให้ใส่ข้อความใน note และส่ง itemList เป็น []`,
            ],
            config: {
              responseMimeType: "application/json",
              responseSchema: receiptSchema,
              temperature: 0,
            },
          });
          const rawParsed = JSON.parse(response.text || "{}");
          return NextResponse.json({ data: sanitizeScannedData(rawParsed) });
        } catch (err: any) {
          lastError = err;
          const isBusy =
            err?.status === 503 ||
            err?.status === 429 ||
            err?.status === 404 ||
            String(err?.message).includes("503") ||
            String(err?.message).includes("429") ||
            String(err?.message).includes("404");
          if (!isBusy) throw err;
        }
      }
      throw lastError;
    }

    if (body.action === "create") {
      const supabase = getSupabase();
      const { data: inserted, error: txErr } = await supabase
        .from("transactions")
        .insert({
          date: normalizeDate(body.date),
          type: body.type,
          category: body.category,
          merchant: body.merchant || "-",
          amount: Number(body.amount),
          note: body.note || "",
        })
        .select("id")
        .single();

      if (txErr) throw txErr;

      const cleanItems = (body.itemList || []).filter((it: any) => it.name && it.name.trim() !== "");
      if (cleanItems.length > 0) {
        const rows = cleanItems.map((it: any, idx: number) => ({
          transaction_id: inserted.id,
          name: it.name.trim(),
          qty: Number(it.qty) || 1,
          unit: it.unit || "ชิ้น",
          unit_price: Number(it.unitPrice) || 0,
          discount: Number(it.discount) || 0,
          total_price: Number(it.totalPrice) || 0,
          sort_order: idx + 1,
        }));
        const { error: itemErr } = await supabase.from("transaction_items").insert(rows);
        if (itemErr) throw itemErr;
      }

      return NextResponse.json({ message: "บันทึกสำเร็จ" });
    }

    return NextResponse.json({ error: "Invalid action" }, { status: 400 });
  } catch (error: any) {
    return NextResponse.json({ error: formatThaiError(error) }, { status: 500 });
  }
}
// ------------------------------------------------------------------

// --------------------(PUT & DELETE TRANSACTIONS)--------------------
export async function PUT(req: Request) {
  try {
    const supabase = getSupabase();
    const body = await req.json();

    const { error: txErr } = await supabase
      .from("transactions")
      .update({
        date: normalizeDate(body.date),
        type: body.type,
        category: body.category,
        merchant: body.merchant || "-",
        amount: Number(body.amount),
        note: body.note || "",
      })
      .eq("id", body.id);

    if (txErr) throw txErr;

    await supabase.from("transaction_items").delete().eq("transaction_id", body.id);

    const cleanItems = (body.itemList || []).filter((it: any) => it.name && it.name.trim() !== "");
    if (cleanItems.length > 0) {
      const rows = cleanItems.map((it: any, idx: number) => ({
        transaction_id: body.id,
        name: it.name.trim(),
        qty: Number(it.qty) || 1,
        unit: it.unit || "ชิ้น",
        unit_price: Number(it.unitPrice) || 0,
        discount: Number(it.discount) || 0,
        total_price: Number(it.totalPrice) || 0,
        sort_order: idx + 1,
      }));
      const { error: itemErr } = await supabase.from("transaction_items").insert(rows);
      if (itemErr) throw itemErr;
    }

    return NextResponse.json({ message: "แก้ไขสำเร็จ" });
  } catch (error: any) {
    return NextResponse.json({ error: formatThaiError(error) }, { status: 500 });
  }
}

export async function DELETE(req: Request) {
  try {
    const supabase = getSupabase();
    const { searchParams } = new URL(req.url);
    const id = searchParams.get("id");
    if (!id) throw new Error("ไม่พบรหัสรายการ");

    const { error } = await supabase.from("transactions").delete().eq("id", id);
    if (error) throw error;

    return NextResponse.json({ message: "ลบสำเร็จ" });
  } catch (error: any) {
    return NextResponse.json({ error: formatThaiError(error) }, { status: 500 });
  }
}
// ------------------------------------------------------------------