r"""Independent checks of lq_lib (run: lq_check.py <tf>):
 A fractals vs a plain loop; B break events vs brute force (alive = started, not past its last bar, never exceeded before b)
 C truncation: events built from bars cut at T equal the events before T of the full build (no look-ahead)
 D outcome labels vs a direct walk of the M1 4-point path from the po entry"""
import sys
sys.path.insert(0, r"C:\trade datacenter\scripts")
import numpy as np
import lq_lib as LQ, hold_lib as H, po_lib as PO, broker as BK

tf = int(sys.argv[1]); rng = np.random.default_rng(7)
M = PO.load_market("real"); E = H.tf_events(M, tf); B = E["B"]; SL = H.sessions_levels(M)
hi, lo = B["hi"], B["li"]; N = len(hi)
# A
for n in (2, 3, 5):
    ph, pl = LQ.fractals(hi, lo, n); bad = 0
    for i in rng.integers(n, N - n, 3000):
        h_ = hi[i] > hi[i - n:i].max() and hi[i] >= hi[i + 1:i + n + 1].max()
        l_ = lo[i] < lo[i - n:i].min() and lo[i] <= lo[i + 1:i + n + 1].min()
        bad += (h_ != (i in set(ph[(ph >= i) & (ph <= i)]))) + (l_ != (i in set(pl[(pl >= i) & (pl <= i)])))
    print(f"A fractal n{n}: mismatches {bad} / 6000")
# B
L = LQ.levels(B, SL, M, tf, 3); ev = LQ.breaks(B, L); evd = {(b, s): sorted(ids) for b, s, ids in ev}
pr, kd, st, la = L["price"], L["kind"], L["start"], L["last"]
# first bar that exceeds each level (brute force via per-level scan, sample of bars)
cnt = bad = 0
for b in rng.integers(1000, N, 1500):
    for s in (1, -1):
        m = (kd == s) & (st <= b) & (la >= b)
        cand = np.flatnonzero(m & ((pr < hi[b]) if s > 0 else (pr > lo[b])))
        alive = [i for i in cand if not (((hi[st[i]:b] > pr[i]) if s > 0 else (lo[st[i]:b] < pr[i])).any())]
        other = (b, -s) in evd or bool(np.flatnonzero((kd == -s) & (st <= b) & (la >= b) & ((pr < hi[b]) if -s > 0 else (pr > lo[b]))).size and
                 any(not (((hi[st[i]:b] > pr[i]) if -s > 0 else (lo[st[i]:b] < pr[i])).any()) for i in
                     np.flatnonzero((kd == -s) & (st <= b) & (la >= b) & ((pr < hi[b]) if -s > 0 else (pr > lo[b])))))
        exp = sorted(alive) if alive and not other else []
        got = evd.get((b, s), [])
        cnt += 1; bad += exp != got
print(f"B break events: mismatches {bad} / {cnt}")
# C truncation
for frac in (0.6, 0.85):
    T = int(M["t"][int(len(M["t"]) * frac)])
    Mc = {k: (v[M["t"] < T] if isinstance(v, np.ndarray) and len(v) == len(M["t"]) else v) for k, v in M.items()}
    Ec = H.tf_events(Mc, tf); Bc = Ec["B"]; Lc = LQ.levels(Bc, H.sessions_levels(Mc), Mc, tf, 3); evc = LQ.breaks(Bc, Lc)
    nb = len(Bc["c"]) - 1                                       # the last bar may be incomplete in the cut data
    full = [(b, s, sorted(L["price"][ids].tolist())) for b, s, ids in ev if b < nb - 1]
    cut = [(b, s, sorted(Lc["price"][ids].tolist())) for b, s, ids in evc if b < nb - 1]
    print(f"C truncation at {frac}: full {len(full)} cut {len(cut)} equal {full == cut}")
# D outcome labels
Z = np.load(rf"C:\trade datacenter\lq\lq_m{tf}_n3_real.npz")
t = M["t"]; o, h, l, c = M["o"], M["h"], M["l"], M["c"]; bad = 0; ns = 0
for q in rng.choice(len(Z["b"]), 400, replace=False):
    dt = int(Z["dec_t"][q]); s = int(Z["side"][q]); a = Z["atr_pts"][q] * BK.POINT
    j = np.searchsorted(t, dt); e = o[j]
    cut = (dt // 86400) * 86400 + 16 * 3600
    if cut <= dt: cut += 86400
    sid = M["sid"][j]; out = 0
    while j < len(t) and t[j] < cut and M["sid"][j] == sid:
        pts = (o[j], l[j], h[j], c[j]) if c[j] >= o[j] else (o[j], h[j], l[j], c[j])
        for p in pts:
            x = (p - e) / a * s
            if x >= 1 - 1e-9: out = 1; break
            if x <= -1 + 1e-9: out = -1; break
        if out: break
        j += 1
    ns += 1; bad += out != Z["out1"][q]
print(f"D outcome k1: mismatches {bad} / {ns}  (ties at exactly 1 ATR may differ by float rounding)")
