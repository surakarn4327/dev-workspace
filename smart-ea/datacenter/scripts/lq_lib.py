r"""Liquidity-break study (user 2026-10-13): price trades beyond a liquidity level of the TF itself -> afterwards it either REVERSES
(a sweep / stop run) or CONTINUES (a real break). Question: which bar/volume/tick footprints at the break separate the two, so that they
can stand in for order flow (which XAUUSD on MT5 does not have).

Observation TF = M1 / M5 (session-aware bars of adx_ctx.resample via hold_lib.tf_events = the po library bars). Integer points, ATR
a = s20p / 20 points (20 TR before the bar, known at its open).
Data period (user: current year only) = events with decision time >= 2026-01-01; levels warm up on the bars before.

Liquidity levels (resistance kind +1 / support kind -1), each with a first usable bar and a last bar:
  frac   fractal swing of the TF, n bars each side (main n = 3, neighbours 2 / 5): high[i] > max of the n bars before and >= max of the
         n bars after -> known at the close of bar i+n, usable from i+n+1, lives LIFE_MIN minutes (1 trading day) or until broken
  pd     previous trading day high / low (hold_lib.sessions_levels), usable during the whole session
  asia   Asia-range high / low of the session, usable after the Asia range ended (03:00 New York) until the session end
Break event = bar b whose high > an alive resistance (strictly) [low < support]. All levels broken by the same bar form ONE event;
primary level Lv = the outermost broken level (highest broken resistance). Bars that break both sides are dropped. A level dies when broken.
  eq flag  = at least two broken fractal levels of the event lie within EQ_TOL ATR of each other (equal highs / lows)
Decision = after bar b closed (the po library entry: open of the first M1 bar after the bar end). Outcome from the po table:
  k ATR (k = 1 / 2) with the break first = CONTINUE, against the break first = REVERSE, neither before the cutoff = none.
"""
import sys, os, heapq, calendar, datetime
sys.path.insert(0, r"C:\trade datacenter\scripts")
import numpy as np
import broker as BK, hold_lib as H, po_lib as PO

FROM = calendar.timegm(datetime.datetime(2026, 1, 1).timetuple())
HALF = calendar.timegm(datetime.datetime(2026, 6, 1).timetuple())
OUTD = r"C:\trade datacenter\lq"
LIFE_MIN = 1440
EQ_TOL = 0.15
TEST_TOL = 0.25
KS = (1.0, 2.0)

def fractals(hi, lo, n):
    """pivot highs / lows: index i, confirmed at i+n (usable from i+n+1)"""
    N = len(hi); from numpy.lib.stride_tricks import sliding_window_view as swv
    ph = np.zeros(N, bool); pl = np.zeros(N, bool)
    if N > 2 * n + 1:
        wh = swv(hi, n).max(1); wl = swv(lo, n).min(1)          # wh[k] = max hi[k : k+n]
        i = np.arange(n, N - n)
        ph[i] = (hi[i] > wh[i - n]) & (hi[i] >= wh[i + 1])
        pl[i] = (lo[i] < wl[i - n]) & (lo[i] <= wl[i + 1])
    return np.flatnonzero(ph), np.flatnonzero(pl)

def levels(B, SL, M, tf, n):
    """list of level instances: arrays price(int pts), kind(+1 res / -1 sup), typ (0 frac / 1 pd / 2 asia), start bar, last bar"""
    P = BK.POINT; hi, lo = B["hi"], B["li"]; N = len(hi); life = LIFE_MIN // tf
    ph, pl = fractals(hi, lo, n)
    pr, kd, ty, st, en = [], [], [], [], []
    for idx, k, arr in ((ph, 1, hi), (pl, -1, lo)):
        s = idx + n + 1; ok = s < N
        pr.append(arr[idx[ok]]); kd.append(np.full(ok.sum(), k)); ty.append(np.zeros(ok.sum(), int)); st.append(s[ok])
        en.append(np.minimum(s[ok] + life - 1, N - 1))
    sb = np.searchsorted(SL["ss"], np.searchsorted(M["t"], B["t_open"]), "right") - 1      # session of each bar
    bs = np.r_[0, np.flatnonzero(np.diff(B["sid"])) + 1]; be = np.r_[bs[1:], N] - 1
    et = ((B["t_open"] - np.where(BK.us_dst(B["t_open"]), 4, 5) * 3600) // 3600) % 24; after = (et >= 3) & (et < 17)
    for a, z in zip(bs, be):
        s = sb[a]
        for v, k, t in ((SL["pdh"][s], 1, 1), (SL["pdl"][s], -1, 1)):
            if np.isfinite(v): pr.append([int(np.rint(v / P))]); kd.append([k]); ty.append([t]); st.append([a]); en.append([z])
        w = np.flatnonzero(after[a:z + 1])
        if len(w):
            a2 = a + w[0]
            for v, k in ((SL["ah"][s], 1), (SL["al"][s], -1)):
                if np.isfinite(v): pr.append([int(np.rint(v / P))]); kd.append([k]); ty.append([2]); st.append([a2]); en.append([z])
    cat = lambda L: np.concatenate([np.asarray(x, dtype=np.int64) for x in L])
    return dict(price=cat(pr), kind=cat(kd), typ=cat(ty), start=cat(st), last=cat(en))

def breaks(B, L):
    """walk the bars; returns one row per (bar, side) break event with the broken level ids"""
    hi, lo = B["hi"].tolist(), B["li"].tolist(); N = len(hi)
    order = np.argsort(L["start"], kind="stable"); st = L["start"][order]; ptr = 0
    pr, kd, la = L["price"].tolist(), L["kind"].tolist(), L["last"].tolist()
    hres, hsup = [], []                                    # heaps: (price, id) for res, (-price, id) for sup
    out = []
    for b in range(N):
        while ptr < len(order) and st[ptr] <= b:
            i = int(order[ptr]); ptr += 1
            if kd[i] > 0: heapq.heappush(hres, (pr[i], i))
            else: heapq.heappush(hsup, (-pr[i], i))
        up = []
        while hres and hres[0][0] < hi[b]:
            p, i = heapq.heappop(hres)
            if la[i] >= b: up.append(i)
        dn = []
        while hsup and -hsup[0][0] > lo[b]:
            p, i = heapq.heappop(hsup)
            if la[i] >= b: dn.append(i)
        if up and dn: continue
        if up: out.append((b, 1, up))
        if dn: out.append((b, -1, dn))
    return out

def tick_delta(B, months=None):
    """per TF bar: tick-rule upticks and downticks of the bid (real ticks, 2026 only); nan where no ticks"""
    import ticks_lib as TL
    up = np.zeros(len(B["c"])); dn = np.zeros(len(B["c"])); has = np.zeros(len(B["c"]), bool)
    for f in sorted(os.listdir(TL.TDIR)):
        a = np.fromfile(os.path.join(TL.TDIR, f), TL.DT)
        d = np.sign(np.diff(a["bid"].astype(np.int64))); sec = a["msc"][1:] // 1000
        bi = np.searchsorted(B["t_open"], sec, "right") - 1
        ok = (bi >= 0) & (sec < B["end"][np.clip(bi, 0, None)])
        # a change counts for the bar that holds the later tick; the first tick of a session (gap) is skipped by the session test
        ok &= np.diff(a["msc"]) < 3_600_000
        np.add.at(up, bi[ok & (d > 0)], 1); np.add.at(dn, bi[ok & (d < 0)], 1); has[bi[ok]] = True
        del a
    return np.where(has, up, np.nan), np.where(has, dn, np.nan)

def build(tf, mkt, n=3, with_ticks=False):
    M = PO.load_market(mkt)
    E = H.tf_events(M, tf); B = E["B"]; SL = H.sessions_levels(M)
    L = levels(B, SL, M, tf, n); ev = breaks(B, L)
    z = np.load(os.path.join(PO.OUTD, f"po_m{tf}_{mkt}.npz"))
    rb = z["b"]; up_t = z["up_t"]; dn_t = z["dn_t"]; patr = z["atr"]; pdec = z["dec_t"]
    pos = np.full(len(B["c"]), -1); pos[rb] = np.arange(len(rb))
    assert np.allclose(patr, B["atr_prev"][rb]) and np.array_equal(pdec, E["dec_t"][rb]), "po table does not match the bars"
    hi, lo, o, c, tv, S = B["hi"], B["li"], B["oi"], B["ci"], B["tv"].astype(float), B["s20p"]
    ctv = np.r_[0, np.cumsum(tv)]
    kidx = [int(np.flatnonzero(np.isclose(PO.LV, k))[0]) for k in KS]
    if with_ticks: tup, tdn = tick_delta(B)
    R = {k: [] for k in ("b", "side", "dec_t", "day", "atr_pts", "typ_frac", "typ_pd", "typ_asia", "eq", "nlev", "age", "pen", "cb",
                         "cb_in", "wick", "rng", "body", "vol", "absorb", "appr5", "eff10", "tests", "tvol", "delta", "delta5",
                         "out1", "out2")}
    for b, s, ids in ev:
        if b < 25 or S[b] <= 0: continue
        r = pos[b]
        if r < 0 or E["dec_t"][b] < FROM: continue
        a = S[b] / 20.0
        lp = L["price"][ids]; Lv = lp.max() if s > 0 else lp.min()
        prim = ids[int(np.argmax(lp))] if s > 0 else ids[int(np.argmin(lp))]
        ty = L["typ"][ids]; fp = np.sort(lp[ty == 0])
        eq = len(fp) >= 2 and np.min(np.diff(fp)) <= EQ_TOL * a
        rg = hi[b] - lo[b]
        if s > 0: pen = (hi[b] - Lv) / a; cb = (Lv - c[b]) / a; wk = (hi[b] - max(o[b], c[b])) / rg if rg else 0; bd = (c[b] - o[b]) / a
        else:     pen = (Lv - lo[b]) / a; cb = (c[b] - Lv) / a; wk = (min(o[b], c[b]) - lo[b]) / rg if rg else 0; bd = (o[b] - c[b]) / a
        v20 = (ctv[b] - ctv[b - 20]) / 20.0; vol = tv[b] / v20 if v20 > 0 else np.nan
        rngA = rg / a
        appr = s * (c[b - 1] - c[b - 6]) / a
        path = np.abs(np.diff(c[b - 11:b])).sum(); eff = abs(c[b - 1] - c[b - 11]) / path if path else 0
        s0 = L["start"][prim]; seg = np.arange(s0, b)
        near = seg[(hi[seg] >= Lv - TEST_TOL * a)] if s > 0 else seg[(lo[seg] <= Lv + TEST_TOL * a)]
        tvol = tv[near].mean() / v20 if len(near) and v20 > 0 else np.nan
        if with_ticks:
            u, d_ = tup[b], tdn[b]; dl = s * (u - d_) / (u + d_) if np.isfinite(u) and u + d_ > 0 else np.nan
            u5, d5 = np.nansum(tup[b - 5:b]), np.nansum(tdn[b - 5:b]); dl5 = s * (u5 - d5) / (u5 + d5) if u5 + d5 > 0 else np.nan
        else: dl = dl5 = np.nan
        outs = []
        for ki in kidx:
            ut, dt_ = int(up_t[r, ki]), int(dn_t[r, ki])
            w, l_ = (ut, dt_) if s > 0 else (dt_, ut)               # w = with the break, l_ = against
            if w < 0 and l_ < 0: outs.append(0)
            elif l_ < 0 or (w >= 0 and w < l_): outs.append(1)      # continue
            else: outs.append(-1)                                   # reverse
        for k, v in (("b", b), ("side", s), ("dec_t", E["dec_t"][b]), ("day", B["day"][b]), ("atr_pts", a), ("typ_frac", int((ty == 0).any())),
                     ("typ_pd", int((ty == 1).any())), ("typ_asia", int((ty == 2).any())), ("eq", int(eq)), ("nlev", len(ids)),
                     ("age", b - s0), ("pen", pen), ("cb", cb), ("cb_in", int(cb > 0)), ("wick", wk), ("rng", rngA), ("body", bd),
                     ("vol", vol), ("absorb", np.log(vol) - np.log(max(rngA, 0.05)) if vol and np.isfinite(vol) and vol > 0 else np.nan),
                     ("appr5", appr), ("eff10", eff), ("tests", len(near)), ("tvol", tvol), ("delta", dl), ("delta5", dl5),
                     ("out1", outs[0]), ("out2", outs[1])):
            R[k].append(v)
    return {k: np.asarray(v) for k, v in R.items()}

if __name__ == "__main__":
    tf = int(sys.argv[1]); mkts = sys.argv[2:]; n = 3
    if any(m.startswith("n=") for m in mkts):
        n = int([m for m in mkts if m.startswith("n=")][0][2:]); mkts = [m for m in mkts if not m.startswith("n=")]
    os.makedirs(OUTD, exist_ok=True)
    import time
    for mkt in mkts:
        t0 = time.time(); R = build(tf, mkt, n, with_ticks=(mkt == "real"))
        np.savez(os.path.join(OUTD, f"lq_m{tf}_n{n}_{mkt}.npz"), **R)
        print(f"m{tf} n{n} {mkt}: {len(R['b'])} events {time.time() - t0:.0f}s", flush=True)
