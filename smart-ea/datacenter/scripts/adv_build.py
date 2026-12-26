r"""Build the advanced-behaviour row library: adv\adv_m<tf>_<market>.npz   usage: adv_build.py [market ...] [--tf 1,3,5]
rows (one per bar b that is in a state / event), families:
  fam 0 IND  groups rsi70 rsi80 stoch80 macd2        (every bar while the indicator is in the extreme that precedes a reversal in d)
  fam 1 DIV  groups reg hid none reg_ext             (fractal-pivot confirmation bars, RSI14 divergence)
  fam 2 HTZ  groups = zn_ev-style stretch bars at zn touches of H1/H4 zones; grp = type + 10 * variant (0 real, 1 fake+2ATR, 2 fake-2ATR)
fields: fam grp b d bits zbits k1 k2 day pos atr + rev_<m> / brk_<m> outcomes (zn_bh.after)"""
import sys, os, time
sys.path.insert(0, r"C:\trade datacenter\scripts")
import numpy as np, po_lib as PO, zn_ev as EV, zn_bh as BH, adv_lib as AL

OUT = r"C:\trade datacenter\adv"
MEAS = ["hit1", "hit2", "mfe24", "mae24"] + [c[0] for c in BH.CELLS]
GROUPS = {0: ["rsi70", "rsi80", "stoch80", "macd2"], 1: ["reg", "hid", "none", "reg_ext"],
          2: AL.HTZ_TYPES}
os.makedirs(OUT, exist_ok=True)


def rows_ind(B, I):
    out = []
    st = {"rsi70": (I["rsi"] >= 70, I["rsi"] <= 30), "rsi80": (I["rsi"] >= 80, I["rsi"] <= 20),
          "stoch80": (I["stoch"] >= 80, I["stoch"] <= 20), "macd2": (I["macdz"] >= 2.0, I["macdz"] <= -2.0)}
    for gi, nm in enumerate(GROUPS[0]):
        ob, os_ = st[nm]
        for m, d in ((np.nan_to_num(ob, nan=False), -1), (np.nan_to_num(os_, nan=False), +1)):
            m = m.astype(bool); b = np.flatnonzero(m); b = b[b >= 30]
            if not len(b): continue
            enter = ~m[b - 1]
            out.append((0, gi, b, np.full(len(b), d), enter))
    return out


def rows_div(B, I):
    ev = I["div_ev"]; out = []
    if not len(ev): return out
    b, d, kind, ext = ev[:, 0], ev[:, 1], ev[:, 2], ev[:, 3].astype(bool)
    for gi, m in enumerate((kind == 0, kind == 1, kind == 2, (kind == 0) & ext)):
        if m.any(): out.append((1, gi, b[m], d[m], np.zeros(m.sum(), bool)))
    return out


def rows_htz(M, B, tf):
    S = AL.htf_instances(M, 60); S.update(AL.htf_instances(M, 240))
    EV.TYPES = list(AL.HTZ_TYPES)
    out = []
    VIS = {0: 0, 3: 1, 4: 2}                                           # EV.VARIANTS index -> variant class
    for vi, vc in VIS.items():
        var, D = EV.VARIANTS[vi]
        R = EV.collect(M, B, S, {}, tf, var, D)
        E = {f"v{vi}_{k}": v for k, v in R.items()}
        if not len(R["j"]): continue
        ev, b, pos = BH.stretch_rows(E, vi)
        zb, _, _, d = BH.label_rows(B, E, vi, {}, ev, b, pos)
        grp = E[f"v{vi}_type"][ev] + 10 * vc
        out.append((2, grp, b, d, np.zeros(len(b), bool), zb, pos))
    return out


def build(mkt, tf, M):
    f = os.path.join(OUT, f"adv_m{tf}_{mkt}.npz")
    if os.path.exists(f): return
    t0 = time.time(); B = EV.obs_bars(M, tf); I = AL.indicators(B)
    fz = np.load(os.path.join(PO.OUTD, f"po_m{tf}_{mkt}.npz")); Rpo = {k: fz[k] for k in BH.PO_KEYS}; del fz
    rowof = np.full(len(B["c"]), -1, np.int64); rowof[Rpo["b"]] = np.arange(len(Rpo["b"]))
    parts = rows_ind(B, I) + rows_div(B, I) + rows_htz(M, B, tf)
    cols = {k: [] for k in ("fam", "grp", "b", "d", "bits", "zbits", "k1", "k2", "day", "pos", "atr")}
    outc = {}
    for p in parts:
        fam, grp, b, d, enter = p[:5]
        zb = p[5] if len(p) > 5 else np.zeros(len(b), np.int64); pos = p[6] if len(p) > 6 else np.full(len(b), -1)
        grp = np.broadcast_to(np.asarray(grp), b.shape).astype(np.int64)
        pr = rowof[b]; keep = pr >= 0
        b, d, enter, zb, pos, grp, pr = b[keep], d[keep], enter[keep], zb[keep], pos[keep], grp[keep], pr[keep]
        if not len(b): continue
        bits, k1, k2 = AL.cand_bits(B, I, b, d); bits |= AL.align_bits(I, b, d) | np.where(enter, AL.BIT["enter"], 0)
        for k, v in (("fam", np.full(len(b), fam)), ("grp", grp), ("b", b), ("d", d), ("bits", bits), ("zbits", zb), ("k1", k1), ("k2", k2),
                     ("day", Rpo["day"][pr]), ("pos", pos), ("atr", Rpo["atr"][pr])):
            cols[k].append(np.asarray(v))
        for nm, sg in (("rev", 1), ("brk", -1)):
            a = BH.after(Rpo, pr, sg * d, tf)
            for m in MEAS: outc.setdefault(f"{nm}_{m}", []).append(a[m].astype(np.float32))
    res = {k: np.concatenate(v) for k, v in cols.items()}
    for k, v in outc.items(): res[k] = np.concatenate(v)
    np.savez(f + ".tmp.npz", **res); os.replace(f + ".tmp.npz", f)
    print(f"  {mkt} m{tf}: {len(res['b'])} rows {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    a = sys.argv[1:]; tfs = (1, 3, 5)
    if "--tf" in a: i = a.index("--tf"); tfs = tuple(int(x) for x in a[i + 1].split(",")); a = a[:i] + a[i + 2:]
    for mkt in (a or ["real", "sf1", "sf2", "sf3"]):
        todo = [tf for tf in tfs if not os.path.exists(os.path.join(OUT, f"adv_m{tf}_{mkt}.npz"))]
        if not todo: continue
        t0 = time.time(); M = PO.load_market(mkt); print(mkt, "market", f"{time.time() - t0:.0f}s", flush=True)
        for tf in todo: build(mkt, tf, M)
