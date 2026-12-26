r"""Advanced behaviour tests (user 2026-10-14): what candle / pattern shows up when
  A  an indicator reaches its extreme (RSI14 >= 70/80, Stoch(14,3) >= 80, MACD histogram >= 2 sigma) before a turn or a continuation
  B  price/indicator divergence (regular / hidden, RSI14) at fractal pivots
  C  price touches a HIGHER-TF zone (H1 / H4 fractal swing level, H1 / H4 FVG) and what the X-TF (M1/M3/M5) bars do there
  D  combinations: zone touch AND indicator extreme AND candle label
Everything is measured with the same machinery as the zone study (zn_ev events + zn_bh labels + po outcome library, same cost, same
random-direction markets sf1-3, same $0.31 cost) so results are directly comparable.  Library only: nothing runs on import.

Orientation: every row has d = the REVERSAL direction (+1 = expected up).  rev = trade in direction d, brk = trade in -d.
Labels (bits) are decided from bar b and bars before it only.
"""
import sys
sys.path.insert(0, r"C:\trade datacenter\scripts")
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view as SW
import broker as BK, adx_ctx as X, zn_ev as EV, zn_bh as BH

# candle labels (subset of zn_bh without zone references) + indicator alignment labels
LABELS = ["any", "rej_pin", "against_pin", "wick_half", "engulf_rev", "engulf_brk", "inside", "small", "vspike", "big_rev", "big_brk",
          "bull", "bear", "enter", "newext", "failext",
          "al_rsi70", "al_rsi80", "al_stoch80", "al_macd2", "al_div10"]
BIT = {k: 1 << i for i, k in enumerate(LABELS)}
Q = EV.Q


def ema(x, n):
    a = 2.0 / (n + 1); out = np.empty(len(x)); v = x[0]
    for i, xi in enumerate(x.tolist()):
        v = v + a * (xi - v); out[i] = v
    return out


def rsi_wilder(c, n=14):
    d = np.diff(c, prepend=c[0]); g = np.maximum(d, 0.0); l = np.maximum(-d, 0.0)
    out = np.full(len(c), np.nan)
    if len(c) <= n: return out
    ag = g[1:n + 1].mean(); al = l[1:n + 1].mean()
    out[n] = 100.0 if al == 0 else 100.0 - 100.0 / (1.0 + ag / al)
    gl, ll = g.tolist(), l.tolist()
    for i in range(n + 1, len(c)):
        ag = (ag * (n - 1) + gl[i]) / n; al = (al * (n - 1) + ll[i]) / n
        out[i] = 100.0 if al == 0 else 100.0 - 100.0 / (1.0 + ag / al)
    return out


def stoch_k(h, l, c, n=14, smooth=3):
    w = len(c); HH = np.full(w, np.nan); LL = np.full(w, np.nan)
    if w >= n:
        HH[n - 1:] = SW(h, n).max(1); LL[n - 1:] = SW(l, n).min(1)
    with np.errstate(invalid="ignore", divide="ignore"):
        k = 100.0 * (c - LL) / (HH - LL)
    out = np.full(w, np.nan)
    if w >= n + smooth:
        out[smooth - 1:] = SW(np.nan_to_num(k, nan=50.0), smooth).mean(1)
    out[: n + smooth - 2] = np.nan
    return out


def macd_z(c, win=500):
    m = ema(c, 12) - ema(c, 26); s = ema(m, 9); h = m - s
    cs = np.r_[0, np.cumsum(h)]; c2 = np.r_[0, np.cumsum(h * h)]; n = len(h)
    i = np.arange(n); lo = np.maximum(0, i - win + 1); k = (i - lo + 1).astype(float)
    mu = (cs[i + 1] - cs[lo]) / k; var = (c2[i + 1] - c2[lo]) / k - mu * mu
    sd = np.sqrt(np.maximum(var, 1e-18)); z = h / sd; z[:win // 5] = np.nan
    return z


def pivots(h, l, n=3):
    """fractal pivots: returns (idx_high, idx_low); pivot j is confirmed (known) at the close of bar j+n"""
    w = len(h); jh = []; jl = []
    if w < 2 * n + 1: return np.zeros(0, int), np.zeros(0, int)
    Lh = SW(h, n); Ll = SW(l, n)           # window starting at i covers i..i+n-1
    j = np.arange(n, w - n)
    lmax = Lh[j - n].max(1); rmax = Lh[j + 1].max(1)
    lmin = Ll[j - n].min(1); rmin = Ll[j + 1].min(1)
    ph = (h[j] > lmax) & (h[j] >= rmax); pl = (l[j] < lmin) & (l[j] <= rmin)
    return j[ph], j[pl]


def indicators(B):
    """arrays aligned with the TF bars of B (known at each bar's close)"""
    c = B["ci"].astype(float); h = B["hi"].astype(float); l = B["li"].astype(float)
    I = dict(rsi=rsi_wilder(c), stoch=stoch_k(h, l, c), macdz=macd_z(c))
    nb = len(c)
    # divergence events (regular): confirmed at b = j + 3
    A = np.where(B["s20p"] > 0, B["s20p"] / 20.0, np.nan)           # ATR in points at bar j (20 bars before)
    divdir = np.zeros(nb, np.int8)                                   # regular divergence confirmed at this bar: +1 bullish, -1 bearish
    ev = []                                                          # (b, d, kind, ext)   kind 0 regular, 1 hidden, 2 none
    jh, jl = pivots(h, l, 3)
    rsi = I["rsi"]
    for jj, hi_side in ((jh, True), (jl, False)):
        for q in range(1, len(jj)):
            j, p = jj[q], jj[q - 1]
            if j - p > 60 or j - p < 5: continue
            b = j + 3
            if b >= nb: continue
            a = A[j]; r1, r0 = rsi[j], rsi[p]
            if not (np.isfinite(a) and np.isfinite(r1) and np.isfinite(r0)): continue
            price = h if hi_side else l
            dp = (price[j] - price[p]) / a
            if hi_side:   # bearish regular: higher high, lower RSI high ; hidden: lower high, higher RSI high
                reg = dp >= 0.2 and r1 <= r0 - 2; hid = dp <= -0.2 and r1 >= r0 + 2; d = -1; ext = r0 >= 60
            else:
                reg = dp <= -0.2 and r1 >= r0 + 2; hid = dp >= 0.2 and r1 <= r0 - 2; d = +1; ext = r0 <= 40
            kind = 0 if reg else (1 if hid else 2)
            ev.append((b, d, kind, ext))
            if reg: divdir[b] = d
    I["divdir"] = divdir; I["div_ev"] = np.array(ev, dtype=np.int64) if ev else np.zeros((0, 4), np.int64)
    # last bar index of a regular divergence of each sign (for "within the last 10 bars")
    idx = np.arange(nb)
    I["last_bull"] = np.maximum.accumulate(np.where(divdir > 0, idx, -10 ** 9))
    I["last_bear"] = np.maximum.accumulate(np.where(divdir < 0, idx, -10 ** 9))
    # 20-bar extremes before the bar (for newext)
    h_ = B["hi"]; l_ = B["li"]
    pm = np.full(nb, np.iinfo(np.int64).min); pn = np.full(nb, np.iinfo(np.int64).max)
    if nb > 21:
        pm[20:] = SW(h_, 20).max(1)[:nb - 20]; pn[20:] = SW(l_, 20).min(1)[:nb - 20]
    I["pmax20"] = pm; I["pmin20"] = pn
    return I


def align_bits(I, b, d):
    """indicator alignment labels: the indicator is in the extreme that PRECEDES a reversal in direction d (d>0 -> oversold)"""
    up = d > 0
    r = I["rsi"][b]; k = I["stoch"][b]; z = I["macdz"][b]
    bits = np.zeros(len(b), np.int64)
    def put(nm, m): nonlocal bits; bits |= np.where(m, BIT[nm], 0)
    with np.errstate(invalid="ignore"):
        put("al_rsi70", np.where(up, r <= 30, r >= 70)); put("al_rsi80", np.where(up, r <= 20, r >= 80))
        put("al_stoch80", np.where(up, k <= 20, k >= 80)); put("al_macd2", np.where(up, z <= -2.0, z >= 2.0))
    lb = np.where(up, I["last_bull"][b], I["last_bear"][b])
    put("al_div10", (b - lb) <= 9)
    return bits


def cand_bits(B, I, b, d):
    """oriented candle labels at bars b for reversal direction d (+1/-1); same thresholds as zn_bh.label_rows (no zone references)"""
    up = d > 0; s20 = B["s20p"]; A = 100 * s20[b].astype(np.int64)
    o, h, l, c = B["oq"][b], B["hq"][b], B["lq"][b], B["cq"][b]; pb = np.maximum(b - 1, 0)
    po_, ph, pl, pc = B["oq"][pb], B["hq"][pb], B["lq"][pb], B["cq"][pb]
    O = np.where(up, o, -o); Hh = np.where(up, h, -l); Ll = np.where(up, l, -h); C = np.where(up, c, -c)
    PO_ = np.where(up, po_, -po_); PH = np.where(up, ph, -pl); PL = np.where(up, pl, -ph); PC = np.where(up, pc, -pc)
    r = Hh - Ll; body = C - O; ab = np.abs(body); lw = np.minimum(O, C) - Ll; uw = Hh - np.maximum(O, C)
    tv = B["tv"].astype(float); ctv = np.r_[0, np.cumsum(tv)]; m20 = np.where(b >= 20, (ctv[b] - ctv[np.maximum(b - 20, 0)]) / 20, np.nan)
    bits = np.zeros(len(b), np.int64)
    def put(nm, m): nonlocal bits; bits |= np.where(m, BIT[nm], 0)
    put("any", np.ones(len(b), bool))
    put("rej_pin", (r >= A) & (10 * ab <= 3 * r) & (100 * lw >= 60 * r))
    put("against_pin", (r >= A) & (10 * ab <= 3 * r) & (100 * uw >= 60 * r))
    put("wick_half", (r > 0) & (2 * lw >= r))
    put("engulf_rev", (body > 0) & (PC < PO_) & (C >= PO_) & (O <= PC) & (2 * body >= A))
    put("engulf_brk", (body < 0) & (PC > PO_) & (C <= PO_) & (O >= PC) & (-2 * body >= A))
    put("inside", (Hh < PH) & (Ll > PL)); put("small", 2 * r < A)
    put("vspike", tv[b] >= 3 * m20)
    put("big_rev", (r >= 2 * A) & (2 * body >= r)); put("big_brk", (r >= 2 * A) & (-2 * body >= r))
    put("bull", body > 0); put("bear", body < 0)
    # indicator-extreme state labels (extreme side = -d: price pushed into new lows when d>0)
    hi_i, lo_i = B["hi"][b], B["li"][b]
    newext = np.where(up, lo_i <= I["pmin20"][b], hi_i >= I["pmax20"][b])
    put("newext", newext & (b >= 20)); put("failext", newext & (b >= 20) & (body > 0))
    c36 = BH.codes36(B); k1 = np.where(up, c36[b], BH.mir36(c36[b])); k0 = np.where(up, c36[pb], BH.mir36(c36[pb]))
    k2 = np.where((B["sid"][pb] == B["sid"][b]) & (k0 >= 0) & (k1 >= 0), k0 * 36 + k1, -1)
    return bits, k1.astype(np.int16), k2.astype(np.int16)


# ---------------------------------------------------------------------------------------------------------------------------
HTZ_TYPES = ["sw_h1", "fvg_h1", "sw_h4", "fvg_h4"]
HTZ_AGE = {60: 20, 240: 60}                       # trading days a zone stays alive


def htf_instances(M, tf_htf):
    """swing-level and FVG zones of an HTF (60 / 240 min): dict type -> (lo_q, hi_q, st_m1, de_m1, role) as zn_ev.instances"""
    H = X.resample(M, tf_htf); t = M["t"]; n1 = len(t)
    h, l, c, end = H["hi"].astype(np.int64), H["li"].astype(np.int64), H["ci"].astype(np.int64), H["end"].astype(np.int64)
    nb = len(h); age = HTZ_AGE[tf_htf] * 86400; n = 3
    tag = "h1" if tf_htf == 60 else "h4"
    atr = np.where(H["s20p"] > 0, H["s20p"] / 20.0, np.nan)
    out = {}
    def finish(lo, hi, st_t, de_t, role):
        st = np.searchsorted(t, np.asarray(st_t), "left"); de = np.searchsorted(t, np.asarray(de_t), "left") - 1
        ok = (st < n1) & (de >= st)
        return (np.asarray(lo, np.int64)[ok], np.asarray(hi, np.int64)[ok], st[ok].astype(np.int64), de[ok].astype(np.int64),
                np.asarray(role, np.int64)[ok])
    # swing levels
    jh, jl = pivots(h.astype(float), l.astype(float), n)
    lo = []; st_t = []; de_t = []; role = []
    for jj, is_high in ((jh, True), (jl, False)):
        for j in jj:
            cb = j + n
            if cb >= nb: continue
            lv = h[j] if is_high else l[j]
            s_t = end[cb]; lim = s_t + age
            beyond = np.flatnonzero((c[cb + 1:] > lv) if is_high else (c[cb + 1:] < lv))
            e_t = lim
            if len(beyond): e_t = min(lim, end[cb + 1 + beyond[0]])
            lo.append(lv * Q); st_t.append(s_t); de_t.append(e_t); role.append(-1 if is_high else 1)
    out[f"sw_{tag}"] = finish(lo, lo, st_t, de_t, role)
    # FVG zones (3 bars j, j+1, j+2; gap >= 0.1 ATR of the HTF)
    lo = []; hi = []; st_t = []; de_t = []; role = []
    if nb > 3:
        j = np.arange(0, nb - 2)
        bull = l[j + 2] > h[j]; bear = h[j + 2] < l[j]
        gap = np.where(bull, l[j + 2] - h[j], np.where(bear, l[j] - h[j + 2], 0))
        big = gap >= 0.1 * np.nan_to_num(atr[j + 2], nan=1e18)
        for q in np.flatnonzero((bull | bear) & big):
            cb = q + 2
            if bull[q]: z_lo, z_hi, r_ = h[q], l[q + 2], 1
            else: z_lo, z_hi, r_ = h[q + 2], l[q], -1
            s_t = end[cb]; lim = s_t + age
            beyond = np.flatnonzero((c[cb + 1:] < z_lo) if r_ > 0 else (c[cb + 1:] > z_hi))
            e_t = lim
            if len(beyond): e_t = min(lim, end[cb + 1 + beyond[0]])
            lo.append(z_lo * Q); hi.append(z_hi * Q); st_t.append(s_t); de_t.append(e_t); role.append(r_)
    out[f"fvg_{tag}"] = finish(lo, hi, st_t, de_t, role)
    return out
