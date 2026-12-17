// --------------------(IMPORTS & FONT)-----------------------------
"use client";

import React, { useState, useEffect, useRef, useMemo } from "react";
import { Mali } from "next/font/google";
import {
  Camera,
  Image as ImageIcon,
  Plus,
  Loader2,
  Check,
  X,
  Pencil,
  Trash2,
  ChevronDown,
  ChevronUp,
} from "lucide-react";

const mali = Mali({
  subsets: ["thai", "latin"],
  weight: ["400", "500", "600", "700"],
});
// ------------------------------------------------------------------

// --------------------(TYPES & CONSTANTS)----------------------------
interface ReceiptItem {
  name: string;
  qty: number;
  unit: string;
  unitPrice: number;
  discount: number;
  totalPrice: number;
}

interface Transaction {
  id: string;
  date: string;
  type: "INCOME" | "EXPENSE";
  category: string;
  merchant: string;
  amount: number;
  note: string;
  itemList: ReceiptItem[];
}

const CATEGORIES = [
  "วัตถุดิบอาหาร/ของสด",
  "บรรจุภัณฑ์",
  "ค่าที่/ค่าเช่าแผง",
  "ค่าแรง/ค่าน้ำมัน",
  "ยอดขาย/รายรับ",
  "อื่นๆ/เงินทอน",
];

const QUICK_PRESETS = [
  {
    label: "ยอดขายวันนี้",
    type: "INCOME" as const,
    category: "ยอดขาย/รายรับ",
    merchant: "ยอดขายหน้าร้าน",
  },
  {
    label: "ค่าที่/ค่าเช่า",
    type: "EXPENSE" as const,
    category: "ค่าที่/ค่าเช่าแผง",
    merchant: "ค่าที่ตลาด",
  },
  {
    label: "ค่าแรง/น้ำมัน",
    type: "EXPENSE" as const,
    category: "ค่าแรง/ค่าน้ำมัน",
    merchant: "ค่าแรง / ค่าน้ำมัน",
  },
  {
    label: "บรรจุภัณฑ์",
    type: "EXPENSE" as const,
    category: "บรรจุภัณฑ์",
    merchant: "ค่าถุง / กล่อง",
  },
];
// ------------------------------------------------------------------

// --------------------(DATE & MONEY HELPERS)-------------------------
function normalizeDate(dateStr?: string, fallbackDate = ""): string {
  if (dateStr && dateStr.trim().length >= 10) {
    const clean = dateStr.trim().slice(0, 10);
    const parts = clean.split("-");
    if (parts.length === 3) {
      let y = parseInt(parts[0], 10);
      if (!Number.isNaN(y) && y > 2400) {
        y -= 543;
      }
      return `${String(y).padStart(4, "0")}-${parts[1].padStart(2, "0")}-${parts[2].padStart(2, "0")}`;
    }
    return clean;
  }
  return fallbackDate;
}

function getLocalTodayDate(): string {
  const now = new Date();
  let y = now.getFullYear();
  if (y > 2400) y -= 543;
  return `${y}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
}

function formatDisplayDate(dateStr?: string) {
  const clean = normalizeDate(dateStr);
  if (!clean) return "-";
  const [y, m, d] = clean.split("-");
  const months = [
    "ม.ค.",
    "ก.พ.",
    "มี.ค.",
    "เม.ย.",
    "พ.ค.",
    "มิ.ย.",
    "ก.ค.",
    "ส.ค.",
    "ก.ย.",
    "ต.ค.",
    "พ.ย.",
    "ธ.ค.",
  ];
  const monthName = months[parseInt(m, 10) - 1] || m;
  const buddhistShortYear = String(parseInt(y, 10) + 543).slice(-2);
  return `${parseInt(d, 10)} ${monthName} ${buddhistShortYear}`;
}

function formatDisplayMonth(monthStr: string) {
  if (!monthStr) return "ทั้งหมด";
  const [y, m] = monthStr.split("-");
  const months = [
    "มกราคม",
    "กุมภาพันธ์",
    "มีนาคม",
    "เมษายน",
    "พฤษภาคม",
    "มิถุนายน",
    "กรกฎาคม",
    "สิงหาคม",
    "กันยายน",
    "ตุลาคม",
    "พฤศจิกายน",
    "ธันวาคม",
  ];
  const monthName = months[parseInt(m, 10) - 1] || m;
  let yearNum = parseInt(y, 10);
  if (!Number.isNaN(yearNum) && yearNum < 2400) {
    yearNum += 543;
  }
  return `${monthName} ${Number.isNaN(yearNum) ? y : yearNum}`;
}

function formatMoney(amount: number, sign?: "+" | "-") {
  const formatted = Math.abs(amount).toLocaleString("th-TH", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
  if (sign === "+") return `+฿ ${formatted}`;
  if (sign === "-") return `-฿ ${formatted}`;
  return `฿ ${formatted}`;
}
// ------------------------------------------------------------------

// --------------------(STICKERS & ICONS)-----------------------------
function CloudSticker({ className = "w-14 h-9" }: { className?: string }) {
  return (
    <svg viewBox="0 0 70 42" className={className} fill="none">
      <path
        d="M18 35 H52 C60 35 65 29 65 22 C65 16 60 11 54 11 C52 5 46 2 39 2 C31 2 25 7 24 14 C16 14 10 19 10 25 C10 31 14 35 18 35 Z"
        fill="#FFFFFF"
        stroke="#C5A3A8"
        strokeWidth="2.5"
      />
    </svg>
  );
}

function HeartSticker({ className = "w-7 h-7" }: { className?: string }) {
  return (
    <svg viewBox="0 0 36 32" className={className} fill="none">
      <path
        d="M18 28 C18 28 4 19 4 10 C4 5.5 7.5 2.5 11.5 2.5 C14.5 2.5 17 4.2 18 6.5 C19 4.2 21.5 2.5 24.5 2.5 C28.5 2.5 32 5.5 32 10 C32 19 18 28 18 28 Z"
        fill="#F497AC"
        stroke="#4A2E2B"
        strokeWidth="2.8"
        strokeLinejoin="round"
      />
    </svg>
  );
}

function StarSticker({ color = "#FFF2A6", className = "w-5 h-5" }: { color?: string; className?: string }) {
  return (
    <svg viewBox="0 0 30 30" className={className} fill="none">
      <path
        d="M15 2 L18.5 11 L28 11.5 L20.5 17.5 L23 27 L15 21.5 L7 27 L9.5 17.5 L2 11.5 L11.5 11 Z"
        fill={color}
        stroke="#4A2E2B"
        strokeWidth="2.3"
        strokeLinejoin="round"
      />
    </svg>
  );
}

function HandDrawnCategoryIcon({ category, type }: { category: string; type: "INCOME" | "EXPENSE" }) {
  if (type === "INCOME" || category === "ยอดขาย/รายรับ") {
    return (
      <div className="w-12 h-12 rounded-full bg-[#C8EDE6] border-2 border-[#4A2E2B]/20 flex items-center justify-center shrink-0">
        <svg viewBox="0 0 40 40" className="w-7 h-7" fill="none">
          <ellipse cx="20" cy="22" rx="11" ry="8.5" fill="#F9B8C8" stroke="#4A2E2B" strokeWidth="2.2" />
          <circle cx="31" cy="21" r="2.8" fill="#F9B8C8" stroke="#4A2E2B" strokeWidth="2" />
          <path d="M13 15 L11 10 L17 13" fill="#F9B8C8" stroke="#4A2E2B" strokeWidth="2" strokeLinejoin="round" />
          <circle cx="25" cy="19" r="1.4" fill="#4A2E2B" />
          <path d="M14 29 V33 M25 29 V33" stroke="#4A2E2B" strokeWidth="2.2" strokeLinecap="round" />
          <circle cx="20" cy="11" r="3" fill="#FFE07D" stroke="#4A2E2B" strokeWidth="1.8" />
        </svg>
      </div>
    );
  }
  if (category === "บรรจุภัณฑ์") {
    return (
      <div className="w-12 h-12 rounded-full bg-[#FAD6E1] border-2 border-[#4A2E2B]/20 flex items-center justify-center shrink-0">
        <svg viewBox="0 0 40 40" className="w-7 h-7" fill="none">
          <path d="M12 14 H28 L26 32 H14 Z" fill="#FFFFFF" stroke="#4A2E2B" strokeWidth="2.2" strokeLinejoin="round" />
          <path d="M13 20 H27 L26.5 26 H13.5 Z" fill="#E6B89C" stroke="#4A2E2B" strokeWidth="2" />
          <path d="M10 11 H30 V14 H10 Z" fill="#F497AC" stroke="#4A2E2B" strokeWidth="2.2" strokeLinejoin="round" />
          <circle cx="20" cy="23" r="1.5" fill="#4A2E2B" />
        </svg>
      </div>
    );
  }
  return (
    <div className="w-12 h-12 rounded-full bg-[#FDE49E] border-2 border-[#4A2E2B]/20 flex items-center justify-center shrink-0">
      <svg viewBox="0 0 40 40" className="w-7 h-7" fill="none">
        <path d="M9 18 H31 L28 31 H12 Z" fill="#F6C86E" stroke="#4A2E2B" strokeWidth="2.2" strokeLinejoin="round" />
        <path d="M14 18 L18 10 M26 18 L22 10" stroke="#4A2E2B" strokeWidth="2.2" strokeLinecap="round" />
        <path d="M16 22 V27 M20 22 V27 M24 22 V27" stroke="#4A2E2B" strokeWidth="2" strokeLinecap="round" />
      </svg>
    </div>
  );
}
// ------------------------------------------------------------------

export default function ExpenseTrackerApp() {
  // --------------------(STATE & DATA FETCHING)------------------------
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [isLoadingData, setIsLoadingData] = useState(true);

  const [viewMode, setViewMode] = useState<"DAILY" | "MONTHLY">("DAILY");
  const [selectedDay, setSelectedDay] = useState<string>("");
  const [selectedMonth, setSelectedMonth] = useState<string>("");

  const [detailTx, setDetailTx] = useState<Transaction | null>(null);
  const [fabOpen, setFabOpen] = useState(false);

  const [isScanning, setIsScanning] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);
  const [showExtraFields, setShowExtraFields] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [error, setError] = useState("");

  const [date, setDate] = useState("");
  const [type, setType] = useState<"INCOME" | "EXPENSE">("EXPENSE");
  const [category, setCategory] = useState("วัตถุดิบอาหาร/ของสด");
  const [merchant, setMerchant] = useState("");
  const [amount, setAmount] = useState("");
  const [note, setNote] = useState("");
  const [itemList, setItemList] = useState<ReceiptItem[]>([]);

  const cameraInputRef = useRef<HTMLInputElement>(null);
  const galleryInputRef = useRef<HTMLInputElement>(null);
  const amountInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const today = getLocalTodayDate();
    setSelectedDay((prev) => prev || today);
    setSelectedMonth((prev) => prev || today.slice(0, 7));
  }, []);

  const fetchTransactions = async () => {
    setIsLoadingData(true);
    try {
      const res = await fetch("/api");
      const json = await res.json();
      if (res.ok) {
        const normalized = (json.data || []).map((tx: any) => ({
          ...tx,
          date: normalizeDate(tx.date),
          note: tx.note || "",
          itemList: Array.isArray(tx.itemList) ? tx.itemList : [],
        }));
        setTransactions(normalized);
      } else {
        setError(json.error || "โหลดข้อมูลไม่สำเร็จ");
      }
    } catch {
      setError("ไม่สามารถเชื่อมต่อเซิร์ฟเวอร์ได้");
    } finally {
      setIsLoadingData(false);
    }
  };

  useEffect(() => {
    fetchTransactions();
  }, []);
  // ------------------------------------------------------------------

  // --------------------(FILTERING & SUMMARY)--------------------------
  const availableMonths = useMemo(() => {
    const months = new Set<string>();
    if (selectedMonth) months.add(selectedMonth);
    transactions.forEach((t) => {
      const clean = normalizeDate(t.date);
      if (clean.length >= 7) months.add(clean.slice(0, 7));
    });
    return Array.from(months).sort((a, b) => b.localeCompare(a));
  }, [transactions, selectedMonth]);

  const { filteredTx, totalIncome, totalExpense, balance } = useMemo(() => {
    const targetDay = normalizeDate(selectedDay);
    const filtered = transactions.filter((t) => {
      const cleanDate = normalizeDate(t.date);
      if (viewMode === "DAILY") {
        return targetDay ? cleanDate === targetDay : true;
      }
      return selectedMonth ? cleanDate.startsWith(selectedMonth) : true;
    });

    let income = 0;
    let expense = 0;

    filtered.forEach((t) => {
      if (t.type === "INCOME") {
        income += t.amount;
      } else {
        expense += t.amount;
      }
    });

    return {
      filteredTx: filtered,
      totalIncome: income,
      totalExpense: expense,
      balance: income - expense,
    };
  }, [transactions, viewMode, selectedDay, selectedMonth]);
  // ------------------------------------------------------------------

  // --------------------(PROFIT CALENDAR)------------------------------
  const calendarCells = useMemo(() => {
    if (!selectedMonth) return [];
    const [y, m] = selectedMonth.split("-").map((n) => parseInt(n, 10));
    if (Number.isNaN(y) || Number.isNaN(m)) return [];

    const netByDay: Record<string, number> = {};
    transactions.forEach((t) => {
      const clean = normalizeDate(t.date);
      if (!clean.startsWith(selectedMonth)) return;
      netByDay[clean] = (netByDay[clean] || 0) + (t.type === "INCOME" ? t.amount : -t.amount);
    });

    const leading = new Date(y, m - 1, 1).getDay();
    const daysInMonth = new Date(y, m, 0).getDate();
    const cells: ({ date: string; day: number; net: number | null } | null)[] = [];
    for (let i = 0; i < leading; i++) cells.push(null);
    for (let d = 1; d <= daysInMonth; d++) {
      const key = `${selectedMonth}-${String(d).padStart(2, "0")}`;
      cells.push({ date: key, day: d, net: key in netByDay ? netByDay[key] : null });
    }
    return cells;
  }, [transactions, selectedMonth]);

  const formatCompactNet = (net: number) => {
    const abs = Math.abs(net);
    const sign = net > 0 ? "+" : net < 0 ? "-" : "";
    if (abs >= 1000) return `${sign}${Number((abs / 1000).toFixed(1))}k`;
    return `${sign}${Math.round(abs)}`;
  };

  const openDayFromCalendar = (dateStr: string) => {
    setSelectedDay(dateStr);
    setViewMode("DAILY");
  };
  // ------------------------------------------------------------------

  // --------------------(IMAGE SCAN & FORM HANDLERS)-------------------
  const submitLockRef = useRef(false);
  const deleteLockRef = useRef(false);

  const resetFormState = () => {
    setShowForm(false);
    setShowExtraFields(false);
    setEditingId(null);
    setDate("");
    setType("EXPENSE");
    setCategory("วัตถุดิบอาหาร/ของสด");
    setMerchant("");
    setAmount("");
    setNote("");
    setItemList([]);
    setError("");
  };

  const applyQuickPreset = (preset: (typeof QUICK_PRESETS)[number]) => {
    setType(preset.type);
    setCategory(preset.category);
    setMerchant(preset.merchant);
    setTimeout(() => {
      amountInputRef.current?.focus();
    }, 30);
  };

  const resizeImage = (file: File): Promise<{ base64: string; mimeType: string }> => {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = (e) => {
        const img = new Image();
        img.onload = () => {
          const canvas = document.createElement("canvas");
          const MAX_WIDTH = 1500;
          let width = img.width;
          let height = img.height;
          if (width > MAX_WIDTH) {
            height = Math.round((height * MAX_WIDTH) / width);
            width = MAX_WIDTH;
          }
          canvas.width = width;
          canvas.height = height;
          canvas.getContext("2d")?.drawImage(img, 0, 0, width, height);
          const base64 = canvas.toDataURL("image/jpeg", 0.85).split(",")[1];
          resolve({ base64, mimeType: "image/jpeg" });
        };
        img.onerror = reject;
        img.src = e.target?.result as string;
      };
      reader.onerror = reject;
      reader.readAsDataURL(file);
    });
  };

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setFabOpen(false);
    setError("");
    setIsScanning(true);
    setShowForm(false);
    setEditingId(null);

    try {
      const { base64, mimeType } = await resizeImage(file);
      const res = await fetch("/api", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action: "scan", image: base64, mimeType }),
      });

      const json = await res.json();
      if (!res.ok) throw new Error(json.error || "สแกนไม่สำเร็จ");

      const data = json.data;
      const scannedItems = Array.isArray(data.itemList) ? data.itemList : [];
      const scannedNote = data.note || "";

      setDate(normalizeDate(data.date, getLocalTodayDate()));
      setType(data.type || "EXPENSE");
      setCategory(CATEGORIES.includes(data.category) ? data.category : "วัตถุดิบอาหาร/ของสด");
      setMerchant(data.merchant || "");
      setAmount(data.amount ? String(data.amount) : "");
      setNote(scannedNote);
      setItemList(scannedItems);
      setShowExtraFields(scannedItems.length > 0 || scannedNote.trim() !== "");
      setShowForm(true);
    } catch (err: any) {
      setError(err.message || "เกิดข้อผิดพลาดในการอ่านรูปภาพ");
    } finally {
      setIsScanning(false);
      e.target.value = "";
    }
  };

  const openManualForm = () => {
    const today = getLocalTodayDate();
    setFabOpen(false);
    setEditingId(null);
    setDate(viewMode === "DAILY" ? normalizeDate(selectedDay, today) : today);
    setType("EXPENSE");
    setCategory("วัตถุดิบอาหาร/ของสด");
    setMerchant("");
    setAmount("");
    setNote("");
    setItemList([]);
    setShowExtraFields(false);
    setError("");
    setShowForm(true);
  };

  const openEditForm = (tx: Transaction) => {
    const clonedItems = Array.isArray(tx.itemList) ? tx.itemList.map((it) => ({ ...it })) : [];
    const existingNote = tx.note || "";

    setFabOpen(false);
    setDetailTx(null);
    setEditingId(tx.id);
    setDate(normalizeDate(tx.date, getLocalTodayDate()));
    setType(tx.type);
    setCategory(tx.category);
    setMerchant(tx.merchant);
    setAmount(String(tx.amount));
    setNote(existingNote);
    setItemList(clonedItems);
    setShowExtraFields(clonedItems.length > 0 || existingNote.trim() !== "");
    setError("");
    setShowForm(true);
  };

  const syncAmountFromItems = (list: ReceiptItem[]) => {
    const sumTotal = list.reduce((acc, it) => acc + (Number(it.totalPrice) || 0), 0);
    setAmount(sumTotal > 0 ? String(Number(sumTotal.toFixed(2))) : "");
  };

  const addItemRow = () => {
    setShowExtraFields(true);
    setItemList((prev) => {
      const next = [
        ...prev,
        { name: "", qty: 1, unit: "ชิ้น", unitPrice: 0, discount: 0, totalPrice: 0 },
      ];
      syncAmountFromItems(next);
      return next;
    });
  };

  const updateItemRow = (index: number, field: keyof ReceiptItem, value: string | number) => {
    setItemList((prev) => {
      const next = [...prev];
      const current = { ...next[index], [field]: value };
      if (field === "qty" || field === "unitPrice" || field === "discount") {
        const q = Number(current.qty) || 0;
        const p = Number(current.unitPrice) || 0;
        const d = Number(current.discount) || 0;
        current.totalPrice = Math.max(0, Number((q * p - d).toFixed(2)));
      }
      next[index] = current;
      return next;
    });
  };

  const removeItemRow = (index: number) => {
    setItemList((prev) => {
      const next = prev.filter((_, i) => i !== index);
      syncAmountFromItems(next);
      return next;
    });
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (isSaving || submitLockRef.current) return;

    if (!amount || Number(amount) <= 0) {
      setError("กรุณาระบุจำนวนเงินให้ถูกต้อง (ต้องมากกว่า 0 บาท)");
      return;
    }

    submitLockRef.current = true;
    setIsSaving(true);
    setError("");

    try {
      const savedDate = normalizeDate(date, getLocalTodayDate());
      const res = await fetch("/api", {
        method: editingId ? "PUT" : "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          action: editingId ? undefined : "create",
          id: editingId,
          date: savedDate,
          type,
          category,
          merchant,
          amount: parseFloat(amount),
          note,
          itemList,
        }),
      });

      const json = await res.json();
      if (!res.ok) throw new Error(json.error || "บันทึกไม่สำเร็จ");

      setSelectedDay(savedDate);
      setSelectedMonth(savedDate.slice(0, 7));
      resetFormState();
      await fetchTransactions();
    } catch (err: any) {
      setError(err.message);
    } finally {
      setIsSaving(false);
      submitLockRef.current = false;
    }
  };

  const handleDelete = async (id: string) => {
    if (deleteLockRef.current || deletingId) return;
    if (!confirm("ต้องการลบรายการนี้ใช่หรือไม่?")) return;

    deleteLockRef.current = true;
    setDeletingId(id);

    try {
      const res = await fetch(`/api?id=${id}`, { method: "DELETE" });
      const json = await res.json();
      if (!res.ok) throw new Error(json.error || "ลบไม่สำเร็จ");
      setDetailTx(null);
      await fetchTransactions();
    } catch (err: any) {
      setError(err.message);
    } finally {
      setDeletingId(null);
      deleteLockRef.current = false;
    }
  };
  // ------------------------------------------------------------------

  return (
    <div className={`${mali.className} min-h-screen bg-[#F5D4DF] flex justify-center`}>
      <div className="w-full max-w-[430px] min-h-screen bg-[#FFF8F2] text-[#4A2E2B] relative shadow-2xl flex flex-col overflow-x-hidden">
        {/* --------------------(HEADER & SUMMARY CARDS)------------------- */}
        <div className="bg-gradient-to-b from-[#F7C6D5] via-[#FCE0E8] to-[#FFF1F5] pt-5 pb-9 px-5 relative">
          <CloudSticker className="w-16 h-10 absolute top-3 left-3 opacity-80 pointer-events-none" />
          <CloudSticker className="w-14 h-9 absolute bottom-6 right-2 opacity-90 pointer-events-none" />

          <div className="flex items-start justify-end pl-24 mb-2 relative z-10">
            <div className="text-right leading-tight">
              <h1
                className="text-[23px] font-bold text-[#E68A9E] tracking-tight"
                style={{
                  textShadow:
                    "-2px -2px 0 #fff, 2px -2px 0 #fff, -2px 2px 0 #fff, 2px 2px 0 #fff, 0 3px 6px rgba(74,46,43,0.12)",
                }}
              >
                Happy Wallet
              </h1>
              <p
                className="text-[21px] font-bold text-[#E68A9E] tracking-tight -mt-0.5"
                style={{
                  textShadow:
                    "-2px -2px 0 #fff, 2px -2px 0 #fff, -2px 2px 0 #fff, 2px 2px 0 #fff, 0 3px 6px rgba(74,46,43,0.12)",
                }}
              >
                Sweet Budget
              </p>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-1.5 bg-white/80 p-1 rounded-2xl border border-white shadow-2xs mb-4 relative z-10">
            <button
              type="button"
              onClick={() => setViewMode("DAILY")}
              className={`py-2 rounded-xl text-xs font-bold transition ${
                viewMode === "DAILY"
                  ? "bg-[#EE889E] text-white shadow-xs"
                  : "text-[#6E4A45] hover:bg-white/60"
              }`}
            >
              รายวัน
            </button>
            <button
              type="button"
              onClick={() => setViewMode("MONTHLY")}
              className={`py-2 rounded-xl text-xs font-bold transition ${
                viewMode === "MONTHLY"
                  ? "bg-[#EE889E] text-white shadow-xs"
                  : "text-[#6E4A45] hover:bg-white/60"
              }`}
            >
              รายเดือน
            </button>
          </div>

          <div className="relative mt-3">
            <img
              src="/kitty/kitty-header.png"
              alt="Hello Kitty"
              className="w-24 h-24 object-contain absolute -top-11 -left-1 z-20 pointer-events-none select-none"
            />

            <div className="bg-[#FFFDF9] rounded-[28px] pt-4 pb-4 px-4 shadow-[0_6px_18px_rgba(216,112,147,0.15)] border-2 border-white text-center relative z-10">
              <div className="flex items-center justify-center gap-1.5">
                <p className="text-sm font-bold text-[#4A2E2B]">Net Balance</p>
                <HeartSticker className="w-4 h-4 shrink-0" />
              </div>
              <p className="text-xs font-semibold text-[#5C3D39]">
                ยอดคงเหลือสุทธิ ({viewMode === "DAILY" ? "รายวัน" : "รายเดือน"})
              </p>
              <p
                className={`text-[30px] font-bold tracking-tight mt-1 ${
                  balance >= 0 ? "text-[#4A2E2B]" : "text-[#D94E67]"
                }`}
              >
                {formatMoney(balance, balance < 0 ? "-" : undefined)}
              </p>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3 relative mt-4">
            <img
              src="/kitty/kitty-peek.png"
              alt="Kitty Peek"
              className="w-12 h-12 object-contain absolute -top-7 right-2 z-20 pointer-events-none select-none"
            />

            <div className="bg-[#FFFDF9] rounded-[24px] py-3.5 px-3 shadow-[0_6px_16px_rgba(216,112,147,0.12)] border-2 border-white text-center relative z-10">
              <div className="flex items-center justify-center gap-1 text-sm font-bold text-[#4A2E2B]">
                <span>Income</span>
                <span className="text-[#78C291] font-bold">↗</span>
              </div>
              <p className="text-[11px] font-semibold text-[#5C3D39]">รายรับ</p>
              <p className="text-[15px] font-bold text-[#4A2E2B] mt-1">
                {formatMoney(totalIncome, "+")}
              </p>
            </div>

            <div className="bg-[#FFFDF9] rounded-[24px] py-3.5 px-3 shadow-[0_6px_16px_rgba(216,112,147,0.12)] border-2 border-white text-center relative z-10">
              <div className="flex items-center justify-center gap-1 text-sm font-bold text-[#4A2E2B]">
                <span>Expense</span>
                <span className="text-[#E67A8E] font-bold">↘</span>
              </div>
              <p className="text-[11px] font-semibold text-[#5C3D39]">รายจ่าย</p>
              <p className="text-[15px] font-bold text-[#4A2E2B] mt-1">
                {formatMoney(totalExpense, "-")}
              </p>
            </div>
          </div>

          <svg
            className="absolute -bottom-[1px] left-0 w-full h-5 text-[#FFF8F2]"
            viewBox="0 0 360 20"
            preserveAspectRatio="none"
          >
            <path
              d="M0,20 L0,10 Q15,0 30,10 T60,10 T90,10 T120,10 T150,10 T180,10 T210,10 T240,10 T270,10 T300,10 T330,10 T360,10 L360,20 Z"
              fill="currentColor"
            />
          </svg>
        </div>
        {/* ------------------------------------------------------------------ */}

        {/* --------------------(TRANSACTION LIST & CHART)------------------- */}
        <main className="px-5 pt-2 pb-36 space-y-3 relative flex-1">
          {Array.from({
            length: Math.max(3, Math.ceil(filteredTx.length * 0.85)),
          }).map((_, idx) => {
            const rand1 = Math.abs(Math.sin((idx + 1) * 12.9898) * 43758.5453) % 1;
            const rand2 = Math.abs(Math.sin((idx + 1) * 78.233) * 24634.6345) % 1;
            const rand3 = Math.abs(Math.sin((idx + 1) * 39.425) * 19283.1739) % 1;

            const topPx = 95 + idx * 105 + Math.round((rand1 - 0.5) * 38);
            const isLeft = rand2 < 0.55;
            const rotateDeg = Math.round((rand3 - 0.5) * 36);
            const kind = idx % 4;
            const starColors = ["#FFF2A6", "#E5D4F7", "#BCE8F5"];
            const starColor = starColors[idx % starColors.length];

            return (
              <div
                key={`side-rand-${idx}`}
                style={{
                  top: `${topPx}px`,
                  transform: `rotate(${rotateDeg}deg)`,
                }}
                className={`absolute ${
                  isLeft ? "left-0.5" : "right-0.5"
                } pointer-events-none select-none z-0 opacity-80`}
              >
                {kind === 0 && <StarSticker color={starColor} className="w-3.5 h-3.5" />}
                {kind === 1 && <HeartSticker className="w-3.5 h-3.5" />}
                {kind === 2 && <StarSticker color={starColor} className="w-3 h-3" />}
                {kind === 3 && <CloudSticker className="w-8 h-5 opacity-75" />}
              </div>
            );
          })}

          {error && !showForm && (
            <div className="p-3.5 rounded-2xl bg-[#FFF0F5] border-2 border-[#F5B0C4] text-[#4A2E2B] text-xs space-y-2.5 relative z-10">
              <div className="whitespace-pre-line leading-relaxed font-semibold">{error}</div>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => galleryInputRef.current?.click()}
                  className="px-3 py-1.5 rounded-xl bg-[#E86F8A] text-white font-bold"
                >
                  เลือกรูปใหม่
                </button>
                <button
                  type="button"
                  onClick={openManualForm}
                  className="px-3 py-1.5 rounded-xl bg-white border border-[#F5B0C4] text-[#E86F8A] font-bold"
                >
                  กรอกเอง
                </button>
                <button
                  type="button"
                  onClick={() => setError("")}
                  className="px-2 py-1.5 text-[#9E7B77] ml-auto font-bold"
                >
                  ปิด
                </button>
              </div>
            </div>
          )}

          {viewMode === "MONTHLY" && !isLoadingData && calendarCells.length > 0 && (
            <div className="relative z-10 space-y-2.5 pt-1">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-1.5 shrink-0">
                  <h2 className="text-xl font-bold text-[#4A2E2B]">ปฏิทินกำไร</h2>
                  <HeartSticker className="w-4 h-4 pointer-events-none" />
                </div>
                <span className="text-xs font-bold text-[#D97A90]">
                  {formatDisplayMonth(selectedMonth)}
                </span>
              </div>

              <div className="bg-[#FFFDF9] rounded-[24px] p-3 shadow-[0_6px_16px_rgba(216,112,147,0.12)] border-2 border-white">
                <div className="grid grid-cols-7 gap-1 mb-1.5">
                  {["อา", "จ", "อ", "พ", "พฤ", "ศ", "ส"].map((d, i) => (
                    <div
                      key={d}
                      className={`text-center text-[11px] font-bold ${
                        i === 0 ? "text-[#D94E67]" : "text-[#9E7B77]"
                      }`}
                    >
                      {d}
                    </div>
                  ))}
                </div>

                <div className="grid grid-cols-7 gap-1">
                  {calendarCells.map((cell, idx) => {
                    if (!cell) return <div key={`blank-${idx}`} />;
                    const isToday = cell.date === getLocalTodayDate();
                    const hasData = cell.net !== null;
                    const isProfit = hasData && (cell.net as number) >= 0;

                    return (
                      <button
                        key={cell.date}
                        type="button"
                        onClick={() => openDayFromCalendar(cell.date)}
                        aria-label={`ดูรายการวันที่ ${formatDisplayDate(cell.date)}`}
                        className={`h-12 rounded-xl flex flex-col items-center justify-between py-1 px-0.5 border transition active:scale-95 ${
                          !hasData
                            ? "bg-white border-[#F6D5DF]/70"
                            : isProfit
                            ? "bg-[#E8F7F0] border-[#BFE6D3]"
                            : "bg-[#FCEEF2] border-[#F5B0C4]"
                        } ${isToday ? "ring-2 ring-[#EE889E] ring-offset-1 ring-offset-[#FFFDF9]" : ""}`}
                      >
                        <span className="text-[11px] font-bold text-[#4A2E2B] leading-none">
                          {cell.day}
                        </span>
                        {hasData && (
                          <span
                            className={`text-[10px] font-bold leading-none tabular-nums ${
                              isProfit ? "text-[#3B8C66]" : "text-[#D94E67]"
                            }`}
                          >
                            {formatCompactNet(cell.net as number)}
                          </span>
                        )}
                      </button>
                    );
                  })}
                </div>
              </div>
            </div>
          )}

          <div className="flex items-center justify-between gap-2 pt-1 relative z-10">
            <div className="flex items-center gap-1.5 shrink-0">
              <h2 className="text-xl font-bold text-[#4A2E2B]">รายการล่าสุด</h2>
              <StarSticker color="#FFF2A6" className="w-4 h-4 pointer-events-none" />
            </div>

            {viewMode === "DAILY" ? (
              <input
                type="date"
                value={selectedDay}
                onChange={(e) => setSelectedDay(normalizeDate(e.target.value))}
                className="px-2.5 py-1 rounded-xl bg-white border border-[#F5B0C4] text-xs font-bold text-[#4A2E2B] focus:outline-none focus:border-[#E86F8A]"
              />
            ) : (
              <select
                value={selectedMonth}
                onChange={(e) => setSelectedMonth(e.target.value)}
                className="px-2.5 py-1 rounded-xl bg-white border border-[#F5B0C4] text-xs font-bold text-[#D97A90] focus:outline-none cursor-pointer"
              >
                {availableMonths.map((m) => (
                  <option key={m} value={m}>
                    {formatDisplayMonth(m)}
                  </option>
                ))}
              </select>
            )}
          </div>

          {isLoadingData ? (
            <div className="py-10 flex justify-center text-[#E8849B] relative z-10">
              <Loader2 className="w-7 h-7 animate-spin" />
            </div>
          ) : filteredTx.length === 0 ? (
            <div className="bg-white/80 rounded-3xl py-10 text-center text-sm text-[#9E7B77] border border-[#F6D5DF] relative z-10">
              {viewMode === "DAILY"
                ? `ยังไม่มีรายการในวันที่ ${formatDisplayDate(selectedDay)}`
                : `ยังไม่มีรายการในเดือน ${formatDisplayMonth(selectedMonth)}`}
            </div>
          ) : (
            <div className="divide-y divide-[#F2DCE2] relative z-10">
              {filteredTx.map((tx) => (
                <div key={tx.id} className="py-1">
                  <button
                    type="button"
                    onClick={() => setDetailTx(tx)}
                    className="w-full text-left py-2.5 px-1 flex items-center justify-between gap-2 active:bg-[#FCEEF2]/60 rounded-2xl transition"
                  >
                    <HandDrawnCategoryIcon category={tx.category} type={tx.type} />

                    <div className="min-w-0 flex-1 pr-1">
                      <p className="text-[14.5px] font-bold text-[#4A2E2B] leading-snug break-words">
                        {tx.merchant || "-"}
                      </p>
                      <div className="flex flex-wrap items-center gap-x-1.5 gap-y-0.5 text-[11px] text-[#9E7B77] font-medium mt-0.5">
                        <span className="whitespace-nowrap">{formatDisplayDate(tx.date)}</span>
                        {tx.type === "EXPENSE" && (
                          <>
                            <span>•</span>
                            <span className="whitespace-nowrap">{tx.category}</span>
                          </>
                        )}
                      </div>
                    </div>

                    <div className="flex items-center gap-1 shrink-0">
                      <span
                        className={`text-[14px] font-bold tabular-nums whitespace-nowrap ${
                          tx.type === "INCOME" ? "text-[#3B8C66]" : "text-[#4A2E2B]"
                        }`}
                      >
                        {formatMoney(tx.amount, tx.type === "INCOME" ? "+" : "-")}
                      </span>
                      <ChevronDown className="w-4 h-4 -rotate-90 text-[#D97A90] shrink-0" />
                    </div>
                  </button>
                </div>
              ))}
            </div>
          )}
        </main>
        {/* ------------------------------------------------------------------ */}
        {/* --------------------(FLOATING ADD BUTTON & MODALS)--------------- */}
        <div className="fixed bottom-6 right-5 sm:right-[calc(50%-195px)] z-40 flex flex-col items-end gap-2.5">
          {fabOpen && (
            <div className="flex flex-col items-end gap-2.5 mb-1">
              <button
                type="button"
                onClick={() => cameraInputRef.current?.click()}
                disabled={isScanning}
                className="flex items-center gap-2 active:scale-95 transition"
              >
                <span className="px-3.5 py-1.5 rounded-full bg-white text-[#4A2E2B] text-xs font-bold shadow-md border border-[#F6D5DF]">
                  ถ่ายรูปบิล
                </span>
                <div className="w-11 h-11 rounded-full bg-[#E86F8A] text-white flex items-center justify-center shadow-lg border-2 border-white">
                  <Camera className="w-5 h-5" />
                </div>
              </button>

              <button
                type="button"
                onClick={() => galleryInputRef.current?.click()}
                disabled={isScanning}
                className="flex items-center gap-2 active:scale-95 transition"
              >
                <span className="px-3.5 py-1.5 rounded-full bg-white text-[#4A2E2B] text-xs font-bold shadow-md border border-[#F6D5DF]">
                  เลือกรูปสลิป
                </span>
                <div className="w-11 h-11 rounded-full bg-[#F291A6] text-white flex items-center justify-center shadow-lg border-2 border-white">
                  <ImageIcon className="w-5 h-5" />
                </div>
              </button>

              <button
                type="button"
                onClick={openManualForm}
                disabled={isScanning}
                className="flex items-center gap-2 active:scale-95 transition"
              >
                <span className="px-3.5 py-1.5 rounded-full bg-white text-[#4A2E2B] text-xs font-bold shadow-md border border-[#F6D5DF]">
                  กรอกเอง
                </span>
                <div className="w-11 h-11 rounded-full bg-[#D87A90] text-white flex items-center justify-center shadow-lg border-2 border-white">
                  <Pencil className="w-5 h-5" />
                </div>
              </button>
            </div>
          )}

          <div className="relative">
            <img
              src="/kitty/kitty-bow.png"
              alt="Red Bow"
              className="w-10 h-10 object-contain absolute -top-3.5 right-0 z-10 pointer-events-none select-none"
            />
            <button
              type="button"
              onClick={() => setFabOpen(!fabOpen)}
              disabled={isScanning}
              aria-label="เพิ่มรายการ"
              className={`w-14 h-14 rounded-full bg-[#EE889E] hover:bg-[#E5738C] text-white flex items-center justify-center shadow-[0_6px_16px_rgba(232,111,138,0.45)] transition-all duration-200 active:scale-90 border-2 border-white ${
                fabOpen ? "rotate-45 bg-[#D4627B]" : ""
              }`}
            >
              <Plus className="w-8 h-8 stroke-[3]" />
            </button>
          </div>
        </div>

        <input
          ref={cameraInputRef}
          type="file"
          accept="image/*"
          capture="environment"
          onChange={handleFileChange}
          className="hidden"
        />
        <input
          ref={galleryInputRef}
          type="file"
          accept="image/*"
          onChange={handleFileChange}
          className="hidden"
        />

        {fabOpen && (
          <div
            onClick={() => setFabOpen(false)}
            className="fixed inset-0 z-30 bg-[#4A2E2B]/20 backdrop-blur-[1px]"
          />
        )}

        {isScanning && (
          <div className="fixed inset-0 z-50 bg-[#FFF8F2]/85 backdrop-blur-xs flex items-center justify-center p-4">
            <div className="bg-white rounded-3xl p-6 max-w-xs w-full text-center space-y-3 shadow-xl border-2 border-[#F5B0C4]">
              <img
                src="/kitty/kitty-peek.png"
                alt="Scanning"
                className="w-16 h-16 object-contain mx-auto animate-bounce"
              />
              <Loader2 className="w-7 h-7 animate-spin text-[#E86F8A] mx-auto" />
              <p className="text-sm font-bold text-[#4A2E2B]">กำลังอ่านข้อมูลจากบิล...</p>
              <p className="text-xs text-[#9E7B77]">รอสักครู่นะคะ</p>
            </div>
          </div>
        )}

        {detailTx && (() => {
          const list = Array.isArray(detailTx.itemList) ? detailTx.itemList : [];
          const subTotal = list.reduce((acc, it) => acc + (Number(it.totalPrice) || 0), 0);
          const totalDiscount = list.reduce((acc, it) => acc + (Number(it.discount) || 0), 0);
          const isDeletingThis = deletingId === detailTx.id;

          return (
            <div className="fixed inset-0 z-50 bg-[#4A2E2B]/40 backdrop-blur-xs flex items-end sm:items-center justify-center">
              <div className="bg-[#FFFDF9] w-full max-w-[430px] h-[92vh] sm:h-auto sm:max-h-[90vh] rounded-t-3xl sm:rounded-3xl flex flex-col shadow-2xl border-t-2 sm:border-2 border-[#F5B0C4] overflow-hidden">
                <div className="px-4 py-3.5 bg-gradient-to-r from-[#FCE0E8] to-[#FFF1F5] border-b border-[#F6D5DF] flex items-center justify-between shrink-0">
                  <div className="flex items-center gap-2.5 min-w-0">
                    <HandDrawnCategoryIcon category={detailTx.category} type={detailTx.type} />
                    <div className="min-w-0">
                      <h3 className="text-base font-bold text-[#4A2E2B] truncate">
                        {detailTx.merchant || "-"}
                      </h3>
                      <p className="text-xs text-[#9E7B77] font-semibold truncate">
                        {detailTx.category} • {formatDisplayDate(detailTx.date)}
                      </p>
                    </div>
                  </div>
                  <button
                    type="button"
                    disabled={isDeletingThis}
                    onClick={() => setDetailTx(null)}
                    className="p-2 rounded-full bg-white text-[#E86F8A] shadow-2xs shrink-0 disabled:opacity-40"
                  >
                    <X className="w-4 h-4" />
                  </button>
                </div>

                <div className="p-4 overflow-y-auto flex-1 space-y-3.5">
                  <div className="p-3.5 rounded-2xl bg-white border border-[#F6D5DF] flex items-center justify-between gap-2">
                    <div>
                      <p className="text-xs font-bold text-[#9E7B77]">ยอดสุทธิทั้งบิล</p>
                      <p className="text-[11px] text-[#B5928E]">
                        {detailTx.type === "INCOME" ? "รายรับ" : "รายจ่าย"}
                      </p>
                    </div>
                    <p
                      className={`text-xl font-bold whitespace-nowrap ${
                        detailTx.type === "INCOME" ? "text-[#3B8C66]" : "text-[#D94E67]"
                      }`}
                    >
                      {formatMoney(detailTx.amount, detailTx.type === "INCOME" ? "+" : "-")}
                    </p>
                  </div>

                  {list.length > 0 && (
                    <div className="rounded-2xl border border-[#F6D5DF] bg-white overflow-hidden">
                      <div className="px-3.5 py-2.5 bg-[#FCEEF2] border-b border-[#F6D5DF] flex items-center justify-between">
                        <span className="text-xs font-bold text-[#4A2E2B]">
                          รายการสินค้า ({list.length} รายการ)
                        </span>
                        <span className="text-[11px] font-bold text-[#D96B84]">หน่วย: บาท</span>
                      </div>

                      <table className="w-full table-fixed text-left border-collapse">
                        <thead>
                          <tr className="border-b border-[#F6D5DF] text-[11px] text-[#9E7B77] bg-[#FFF8F5]">
                            <th className="py-2 px-3 font-bold w-[72%]">รายการ / จำนวน × ราคา</th>
                            <th className="py-2 px-3 font-bold text-right w-[28%]">รวม (฿)</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-[#F6D5DF]/70 text-xs">
                          {list.map((it, i) => {
                            const hasUnitPrice = Number(it.unitPrice) > 0;
                            const hasTotal = Number(it.totalPrice) > 0;
                            const hasDiscount = Number(it.discount) > 0;

                            return (
                              <tr key={i} className="align-top">
                                <td className="py-2.5 px-3 break-words">
                                  <div className="font-bold text-[#4A2E2B] leading-snug">
                                    {it.name}
                                  </div>
                                  <div className="text-[11px] text-[#9E7B77] mt-0.5 flex flex-wrap items-center gap-x-1.5">
                                    <span>
                                      {it.qty} {it.unit}
                                      {hasUnitPrice
                                        ? ` × ${Number(it.unitPrice).toLocaleString("th-TH", {
                                            minimumFractionDigits: 2,
                                            maximumFractionDigits: 2,
                                          })}`
                                        : ""}
                                    </span>
                                    {hasDiscount && (
                                      <span className="text-[#3B8C66] font-bold">
                                        • ลด -{Number(it.discount).toLocaleString("th-TH")}
                                      </span>
                                    )}
                                  </div>
                                </td>
                                <td className="py-2.5 px-3 text-right font-bold text-[#4A2E2B] whitespace-nowrap tabular-nums">
                                  {hasTotal
                                    ? Number(it.totalPrice).toLocaleString("th-TH", {
                                        minimumFractionDigits: 2,
                                        maximumFractionDigits: 2,
                                      })
                                    : "-"}
                                </td>
                              </tr>
                            );
                          })}
                        </tbody>
                        <tfoot>
                          {totalDiscount > 0 && (
                            <tr className="border-t border-[#F6D5DF] bg-[#FFF8F5] text-[11px]">
                              <td className="py-1.5 px-3 text-right font-bold text-[#3B8C66]">
                                ส่วนลดรวม
                              </td>
                              <td className="py-1.5 px-3 text-right font-bold text-[#3B8C66] whitespace-nowrap tabular-nums">
                                -{totalDiscount.toLocaleString("th-TH", { minimumFractionDigits: 2 })}
                              </td>
                            </tr>
                          )}
                          <tr className="border-t border-[#F6D5DF] bg-[#FCEEF2]/60 text-xs">
                            <td className="py-2.5 px-3 text-right font-bold text-[#4A2E2B]">
                              รวมราคาสินค้าทั้งหมด
                            </td>
                            <td className="py-2.5 px-3 text-right font-bold text-[#D94E67] whitespace-nowrap tabular-nums">
                              {subTotal.toLocaleString("th-TH", { minimumFractionDigits: 2 })}
                            </td>
                          </tr>
                        </tfoot>
                      </table>
                    </div>
                  )}

                  {detailTx.note && (
                    <div className="p-3 rounded-2xl bg-white border border-[#F6D5DF] text-xs text-[#4A2E2B] break-words">
                      <span className="font-bold text-[#9E7B77]">หมายเหตุ: </span>
                      {detailTx.note}
                    </div>
                  )}
                </div>

                <div className="p-4 bg-white border-t border-[#F6D5DF] flex gap-2.5 shrink-0">
                  <button
                    type="button"
                    disabled={isDeletingThis}
                    onClick={() => openEditForm(detailTx)}
                    className="flex-1 py-3 rounded-2xl text-xs font-bold text-[#4A2E2B] bg-[#FCEEF2] border border-[#F5B0C4] flex items-center justify-center gap-1.5 disabled:opacity-50"
                  >
                    <Pencil className="w-4 h-4" /> แก้ไขรายการ / ใส่ราคา
                  </button>
                  <button
                    type="button"
                    disabled={isDeletingThis}
                    onClick={() => handleDelete(detailTx.id)}
                    className="px-4 py-3 rounded-2xl text-xs font-bold text-[#D94E67] bg-red-50 flex items-center justify-center gap-1 disabled:opacity-50"
                  >
                    {isDeletingThis ? (
                      <Loader2 className="w-4 h-4 animate-spin" />
                    ) : (
                      <Trash2 className="w-4 h-4" />
                    )}
                    <span>{isDeletingThis ? "กำลังลบ..." : "ลบ"}</span>
                  </button>
                </div>
              </div>
            </div>
          );
        })()}

        {showForm && (
          <div className="fixed inset-0 z-50 bg-[#4A2E2B]/40 backdrop-blur-xs flex items-end sm:items-center justify-center">
            <div className="bg-[#FFFDF9] w-full max-w-[430px] rounded-t-3xl sm:rounded-3xl max-h-[90vh] overflow-y-auto p-5 pb-8 shadow-2xl border-t-2 sm:border-2 border-[#F5B0C4]">
              <div className="flex items-center justify-between pb-3 mb-3.5 border-b border-[#F6D5DF]">
                <div className="flex items-center gap-2">
                  <img
                    src="/kitty/kitty-bow.png"
                    alt="Bow"
                    className="w-8 h-8 object-contain"
                  />
                  <h3 className="text-base font-bold text-[#4A2E2B]">
                    {editingId ? "แก้ไขรายการ" : "บันทึกรายการใหม่"}
                  </h3>
                </div>
                <button
                  type="button"
                  disabled={isSaving}
                  onClick={resetFormState}
                  className="p-2 rounded-full bg-[#FCEEF2] text-[#E86F8A] disabled:opacity-40"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>

              {error && (
                <div className="mb-3.5 p-3 rounded-xl bg-red-50 border border-red-200 text-red-700 text-xs whitespace-pre-line">
                  {error}
                </div>
              )}

              <form onSubmit={handleSave} className="space-y-3.5">
                {!editingId && (
                  <div>
                    <p className="text-xs font-bold text-[#4A2E2B] mb-2">แตะเพื่อเลือกด่วน</p>
                    <div className="grid grid-cols-4 gap-1.5">
                      {QUICK_PRESETS.map((preset) => {
                        const isSelected =
                          type === preset.type &&
                          category === preset.category &&
                          merchant === preset.merchant;

                        return (
                          <button
                            key={preset.label}
                            type="button"
                            disabled={isSaving}
                            onClick={() => applyQuickPreset(preset)}
                            className={`py-2 px-1 rounded-full text-[11px] font-bold border transition truncate ${
                              isSelected
                                ? "bg-[#FCEEF2] border-[#E86F8A] text-[#D94E67]"
                                : "bg-white border-[#F5B0C4] text-[#4A2E2B] active:bg-[#FCEEF2]"
                            }`}
                          >
                            {preset.label}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                )}

                <div className="grid grid-cols-2 gap-2">
                  <button
                    type="button"
                    disabled={isSaving}
                    onClick={() => setType("EXPENSE")}
                    className={`py-2.5 rounded-2xl text-sm font-bold border-2 transition disabled:opacity-50 ${
                      type === "EXPENSE"
                        ? "bg-[#FCEEF2] border-[#E86F8A] text-[#D94E67]"
                        : "bg-white border-[#F6D5DF] text-[#9E7B77]"
                    }`}
                  >
                    รายจ่าย
                  </button>
                  <button
                    type="button"
                    disabled={isSaving}
                    onClick={() => setType("INCOME")}
                    className={`py-2.5 rounded-2xl text-sm font-bold border-2 transition disabled:opacity-50 ${
                      type === "INCOME"
                        ? "bg-[#E8F7F0] border-[#52B788] text-[#2D6A4F]"
                        : "bg-white border-[#F6D5DF] text-[#9E7B77]"
                    }`}
                  >
                    รายรับ
                  </button>
                </div>

                <div className="grid grid-cols-2 gap-2.5">
                  <div>
                    <label className="block text-xs font-bold text-[#9E7B77] mb-1">วันที่</label>
                    <input
                      type="date"
                      value={date}
                      disabled={isSaving}
                      onChange={(e) => setDate(normalizeDate(e.target.value))}
                      required
                      className="w-full px-3 py-2.5 rounded-2xl border border-[#F5B0C4] text-sm bg-white text-[#4A2E2B] focus:outline-none focus:border-[#E86F8A] disabled:opacity-60"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-bold text-[#9E7B77] mb-1">หมวดหมู่</label>
                    <select
                      value={category}
                      disabled={isSaving}
                      onChange={(e) => setCategory(e.target.value)}
                      className="w-full px-3 py-2.5 rounded-2xl border border-[#F5B0C4] text-sm bg-white text-[#4A2E2B] focus:outline-none focus:border-[#E86F8A] disabled:opacity-60"
                    >
                      {CATEGORIES.map((cat) => (
                        <option key={cat} value={cat}>
                          {cat}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-2.5">
                  <div>
                    <label className="block text-xs font-bold text-[#9E7B77] mb-1">
                      ร้านค้า / รายละเอียด
                    </label>
                    <input
                      type="text"
                      value={merchant}
                      disabled={isSaving}
                      onChange={(e) => setMerchant(e.target.value)}
                      placeholder={type === "INCOME" ? "เช่น ยอดขายหน้าร้าน" : "เช่น CP Axtra"}
                      className="w-full px-3 py-2.5 rounded-2xl border border-[#F5B0C4] text-sm bg-white text-[#4A2E2B] focus:outline-none focus:border-[#E86F8A] disabled:opacity-60"
                    />
                  </div>
                  <div>
                    <div className="flex items-center justify-between gap-1 mb-1">
                      <label className="block text-xs font-bold text-[#9E7B77]">
                        จำนวนเงิน (บาท)
                      </label>
                      {itemList.length > 0 && (
                        <button
                          type="button"
                          disabled={isSaving}
                          onClick={() => syncAmountFromItems(itemList)}
                          className="text-[10px] font-bold text-[#D96B84] underline"
                        >
                          ดึงยอดรวม
                        </button>
                      )}
                    </div>
                    <input
                      ref={amountInputRef}
                      type="number"
                      inputMode="decimal"
                      step="0.01"
                      value={amount}
                      disabled={isSaving}
                      onChange={(e) => setAmount(e.target.value)}
                      placeholder="0.00"
                      required
                      className="w-full px-3 py-2.5 rounded-2xl border border-[#F5B0C4] text-base font-bold bg-white text-[#4A2E2B] focus:outline-none focus:border-[#E86F8A] disabled:opacity-60"
                    />
                  </div>
                </div>

                <button
                  type="button"
                  disabled={isSaving}
                  onClick={() => setShowExtraFields(!showExtraFields)}
                  className="w-full py-2.5 px-3 rounded-2xl bg-[#FCEEF2] border border-[#F5B0C4] text-xs font-bold text-[#D94E67] flex items-center justify-center gap-1.5 active:scale-[0.99] transition"
                >
                  {showExtraFields ? (
                    <>
                      <ChevronUp className="w-4 h-4" /> ซ่อนรายการย่อย / หมายเหตุ
                    </>
                  ) : (
                    <>
                      <Plus className="w-4 h-4" /> เพิ่มรายการย่อย / หมายเหตุ
                      {(itemList.length > 0 || note.trim() !== "") && (
                        <span className="ml-1 px-1.5 py-0.5 rounded-full bg-white text-[10px] text-[#D94E67]">
                          {itemList.length > 0 ? `${itemList.length} รายการ` : "มีหมายเหตุ"}
                        </span>
                      )}
                    </>
                  )}
                </button>

                {showExtraFields && (
                  <div className="space-y-3 p-3 rounded-2xl bg-white/90 border border-[#F6D5DF]">
                    <div className="space-y-2">
                      <div className="flex items-center justify-between">
                        <label className="text-xs font-bold text-[#9E7B77]">
                          รายการสินค้า ({itemList.length})
                        </label>
                        <button
                          type="button"
                          disabled={isSaving}
                          onClick={addItemRow}
                          className="px-2.5 py-1 rounded-xl bg-[#FCEEF2] border border-[#F5B0C4] text-[11px] font-bold text-[#D94E67] flex items-center gap-1"
                        >
                          <Plus className="w-3.5 h-3.5" /> เพิ่มแถว
                        </button>
                      </div>

                      {itemList.length > 0 && (
                        <div className="space-y-2.5 max-h-52 overflow-y-auto pr-1">
                          {itemList.map((it, idx) => (
                            <div
                              key={idx}
                              className="p-2.5 rounded-2xl bg-[#FFFDF9] border border-[#F6D5DF] space-y-2"
                            >
                              <div className="flex items-center gap-1.5">
                                <input
                                  type="text"
                                  value={it.name}
                                  disabled={isSaving}
                                  onChange={(e) => updateItemRow(idx, "name", e.target.value)}
                                  placeholder={`ชื่อสินค้าที่ ${idx + 1}`}
                                  className="flex-1 px-2.5 py-1.5 rounded-xl border border-[#F5B0C4] text-xs font-bold text-[#4A2E2B] focus:outline-none"
                                />
                                <button
                                  type="button"
                                  disabled={isSaving}
                                  onClick={() => removeItemRow(idx)}
                                  className="p-1.5 text-[#D94E67] hover:bg-red-50 rounded-lg"
                                >
                                  <Trash2 className="w-3.5 h-3.5" />
                                </button>
                              </div>

                              <div className="grid grid-cols-4 gap-1.5 text-[11px]">
                                <div>
                                  <span className="text-[10px] text-[#9E7B77] block">จำนวน</span>
                                  <input
                                    type="number"
                                    step="any"
                                    value={it.qty}
                                    disabled={isSaving}
                                    onChange={(e) =>
                                      updateItemRow(idx, "qty", parseFloat(e.target.value) || 0)
                                    }
                                    className="w-full px-2 py-1 rounded-lg border border-[#F5B0C4] text-xs text-[#4A2E2B]"
                                  />
                                </div>
                                <div>
                                  <span className="text-[10px] text-[#9E7B77] block">หน่วย</span>
                                  <input
                                    type="text"
                                    value={it.unit}
                                    disabled={isSaving}
                                    onChange={(e) => updateItemRow(idx, "unit", e.target.value)}
                                    placeholder="กก./ถุง"
                                    className="w-full px-2 py-1 rounded-lg border border-[#F5B0C4] text-xs text-[#4A2E2B]"
                                  />
                                </div>
                                <div>
                                  <span className="text-[10px] text-[#9E7B77] block">ราคา/หน่วย</span>
                                  <input
                                    type="number"
                                    step="0.01"
                                    value={it.unitPrice}
                                    disabled={isSaving}
                                    onChange={(e) =>
                                      updateItemRow(idx, "unitPrice", parseFloat(e.target.value) || 0)
                                    }
                                    className="w-full px-2 py-1 rounded-lg border border-[#F5B0C4] text-xs text-[#4A2E2B]"
                                  />
                                </div>
                                <div>
                                  <span className="text-[10px] text-[#9E7B77] block">รวม (฿)</span>
                                  <input
                                    type="number"
                                    step="0.01"
                                    value={it.totalPrice}
                                    disabled={isSaving}
                                    onChange={(e) =>
                                      updateItemRow(idx, "totalPrice", parseFloat(e.target.value) || 0)
                                    }
                                    className="w-full px-2 py-1 rounded-lg border border-[#F5B0C4] text-xs font-bold text-[#D94E67] bg-[#FFF8F5]"
                                  />
                                </div>
                              </div>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>

                    <div>
                      <label className="block text-xs font-bold text-[#9E7B77] mb-1">
                        หมายเหตุเพิ่มเติม
                      </label>
                      <input
                        type="text"
                        value={note}
                        disabled={isSaving}
                        onChange={(e) => setNote(e.target.value)}
                        placeholder="เช่น ซื้อเพิ่มรอบเย็น / บันทึกช่วยจำ"
                        className="w-full px-3 py-2 rounded-xl border border-[#F5B0C4] text-xs bg-white text-[#4A2E2B] focus:outline-none focus:border-[#E86F8A]"
                      />
                    </div>
                  </div>
                )}

                <button
                  type="submit"
                  disabled={isSaving}
                  aria-busy={isSaving}
                  className="w-full py-3.5 rounded-2xl bg-[#EE889E] text-white font-bold text-base hover:bg-[#E5738C] active:scale-[0.99] transition flex items-center justify-center gap-2 disabled:opacity-60 disabled:cursor-not-allowed shadow-md border-2 border-white"
                >
                  {isSaving ? (
                    <>
                      <Loader2 className="w-5 h-5 animate-spin" /> กำลังบันทึก (ห้ามกดซ้ำ)...
                    </>
                  ) : (
                    <>
                      <Check className="w-5 h-5" /> บันทึกข้อมูล
                    </>
                  )}
                </button>
              </form>
            </div>
          </div>
        )}
        {/* ------------------------------------------------------------------ */}
      </div>
    </div>
  );
}