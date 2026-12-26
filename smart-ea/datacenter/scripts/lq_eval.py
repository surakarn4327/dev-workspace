r"""Evaluate lq_lib break events: which footprints at the break separate REVERSE (sweep) from CONTINUE (real break)?
Real market vs random-direction markets sf1-3 (same volatility / volume / time, no direction memory). 2026 only.
Gates fixed before looking (per feature, main definition = fractal n3, k = 1 ATR):
  G1 |AUC_real - AUC_null| >= 0.03 and day-bootstrap z >= 3 against the null mean
  G2 both halves (Jan-May / Jun-Sep) same side of the null, G3 both sides (break up / break down) same side of the null
  G4 same side of the null for fractal n2 and n5 and for k = 2
AUC > 0.5 = a higher value means REVERSE more often. Output lq\lq_eval.txt + lq_eval.csv.
"""
import sys, os
sys.path.insert(0, r"C:\trade datacenter\scripts")
import numpy as np
import lq_lib as LQ

FEAT = ["cb", "cb_in", "pen", "wick", "rng", "body", "vol", "absorb", "appr5", "eff10", "tests", "tvol", "age", "nlev", "eq",
        "typ_pd", "typ_asia", "delta", "delta5"]
MK = ["real", "sf1", "sf2", "sf3"]

def auc(x, y):
    """P(x of a reverse > x of a continue), ties 1/2; y = 1 reverse"""
    ok = np.isfinite(x); x, y = x[ok], y[ok]
    n1, n0 = y.sum(), (1 - y).sum()
    if n1 < 20 or n0 < 20: return np.nan
    from scipy.stats import rankdata
    r = rankdata(x); return (r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)

def load(tf, n, mkt):
    p = os.path.join(LQ.OUTD, f"lq_m{tf}_n{n}_{mkt}.npz")
    return dict(np.load(p)) if os.path.exists(p) else None

def dec(Z, k):
    o = Z[f"out{k}"]; m = o != 0
    return {kk: v[m] for kk, v in Z.items()}, (o[m] == -1).astype(int)

def boot_auc(x, y, day, nb=200, seed=0):
    rng = np.random.default_rng(seed); ud = np.unique(day); g = {d: np.flatnonzero(day == d) for d in ud}; out = []
    for _ in range(nb):
        pick = rng.choice(ud, len(ud)); ix = np.concatenate([g[d] for d in pick]); out.append(auc(x[ix], y[ix]))
    return np.nanstd(out)

def fade_R(Z, y, k):
    """enter AGAINST the break at the decision, SL = TP = k ATR, cost $0.31: +1 / -1 - cost in R"""
    cost = 0.31 / (k * Z["atr_pts"] * 0.001)
    return np.where(y == 1, 1.0, -1.0) - cost

def main():
    lines = []; rows = []
    P = lambda s="": (lines.append(s), print(s))
    for tf in (1, 5):
        D = {(n, m): load(tf, n, m) for n in (2, 3, 5) for m in MK}
        Z = D[(3, "real")]
        if Z is None: continue
        P(f"\n===== M{tf}  (fractal n3 main) =====")
        for n in (2, 3, 5):
            for k in (1, 2):
                rr = []
                for m in MK:
                    if D[(n, m)] is None: rr.append(np.nan); continue
                    _, y = dec(D[(n, m)], k); rr.append(y.mean())
                ne = len(D[(n, "real")]["b"]); nd = len(np.unique(D[(n, "real")]["day"]))
                P(f"n{n} k{k}: events {ne} ({ne / nd:.1f}/day)  P(reverse) real {rr[0]:.3f} | null {np.nanmean(rr[1:]):.3f} ({', '.join(f'{v:.3f}' for v in rr[1:])})")
        # groups: base reverse rate + fade R
        P("\n-- groups (n3, k1): P(reverse) real vs null mean, fade R real / null --")
        for gname, f in (("all", lambda z: np.ones(len(z["b"]), bool)), ("frac only", lambda z: (z["typ_pd"] == 0) & (z["typ_asia"] == 0)),
                         ("eq H/L", lambda z: z["eq"] == 1), ("prev day H/L", lambda z: z["typ_pd"] == 1), ("asia H/L", lambda z: z["typ_asia"] == 1),
                         ("closed back in", lambda z: z["cb_in"] == 1), ("closed beyond", lambda z: z["cb_in"] == 0),
                         ("cb_in & vol>=1.5", lambda z: (z["cb_in"] == 1) & (z["vol"] >= 1.5)),
                         ("cb_in & absorb top30%", None)):
            res = []
            for m in MK:
                z, y = dec(D[(3, m)], 1)
                if f is None:
                    thr = np.nanpercentile(dec(Z, 1)[0]["absorb"], 70); g = (z["cb_in"] == 1) & (z["absorb"] >= thr)
                else: g = f(z)
                res.append((g.sum(), y[g].mean() if g.sum() else np.nan, fade_R(z, y, 1.0)[g].mean() if g.sum() else np.nan))
            P(f"  {gname:24s} n {res[0][0]:6d}  rev {res[0][1]:.3f} vs {np.nanmean([r[1] for r in res[1:]]):.3f}   fadeR {res[0][2]:+.3f} vs {np.nanmean([r[2] for r in res[1:]]):+.3f}")
        # features
        P("\n-- features: AUC (higher value -> reverse) real vs null; z = (real - null) / day-bootstrap SE --")
        P(f"  {'feature':9s} {'real':>6s} {'null':>6s} {'diff':>6s} {'z':>6s} | {'H1':>6s} {'H2':>6s} | {'up':>6s} {'dn':>6s} | {'n2':>6s} {'n5':>6s} {'k2':>6s} | gates")
        zr, yr = dec(Z, 1)
        for f in FEAT:
            a_real = auc(zr[f].astype(float), yr)
            nulls = [auc(dec(D[(3, m)], 1)[0][f].astype(float), dec(D[(3, m)], 1)[1]) for m in MK[1:] if D[(3, m)] is not None]
            a_null = np.nanmean(nulls) if f not in ("delta", "delta5") else 0.5
            if not np.isfinite(a_real): continue
            se = boot_auc(zr[f].astype(float), yr, zr["day"]); diff = a_real - a_null; zz = diff / se if se > 0 else np.nan
            h = zr["dec_t"] < LQ.HALF
            h1 = auc(zr[f][h].astype(float), yr[h]) - a_null; h2 = auc(zr[f][~h].astype(float), yr[~h]) - a_null
            su = zr["side"] > 0
            s1 = auc(zr[f][su].astype(float), yr[su]) - a_null; s2 = auc(zr[f][~su].astype(float), yr[~su]) - a_null
            nb = []
            for (n, k) in ((2, 1), (5, 1), (3, 2)):
                zz_, yy_ = dec(D[(n, "real")], k)
                nl = [auc(dec(D[(n, m)], k)[0][f].astype(float), dec(D[(n, m)], k)[1]) for m in MK[1:] if D[(n, m)] is not None]
                nb.append(auc(zz_[f].astype(float), yy_) - (np.nanmean(nl) if f not in ("delta", "delta5") else 0.5))
            sg = np.sign(diff)
            g1 = abs(diff) >= 0.03 and abs(zz) >= 3
            g2 = np.sign(h1) == sg and np.sign(h2) == sg; g3 = np.sign(s1) == sg and np.sign(s2) == sg
            g4 = all(np.sign(v) == sg for v in nb)
            gs = "".join(c if ok else "." for c, ok in zip("1234", (g1, g2, g3, g4)))
            P(f"  {f:9s} {a_real:6.3f} {a_null:6.3f} {diff:+6.3f} {zz:+6.1f} | {h1:+6.3f} {h2:+6.3f} | {s1:+6.3f} {s2:+6.3f} | {nb[0]:+6.3f} {nb[1]:+6.3f} {nb[2]:+6.3f} | {gs}")
            rows.append(dict(tf=tf, feature=f, auc_real=a_real, auc_null=a_null, diff=diff, z=zz, h1=h1, h2=h2, up=s1, dn=s2,
                             n2=nb[0], n5=nb[1], k2=nb[2], g1=g1, g2=g2, g3=g3, g4=g4, all=g1 and g2 and g3 and g4))
        # quintiles of the strongest features
        P("\n-- P(reverse) by quintile (cut points from real), real / null --")
        for f in ("cb", "pen", "wick", "body", "vol", "absorb", "appr5", "delta"):
            x = zr[f].astype(float); ok = np.isfinite(x)
            if ok.sum() < 100: continue
            q = np.nanpercentile(x, [20, 40, 60, 80]); s = f"  {f:7s}"
            for i in range(5):
                lo_ = -np.inf if i == 0 else q[i - 1]; hi_ = np.inf if i == 4 else q[i]
                g = ok & (x >= lo_) & (x < hi_) if i < 4 else ok & (x >= lo_)
                nv = []
                for m in MK[1:]:
                    zn, yn = dec(D[(3, m)], 1); xn = zn[f].astype(float)
                    gn = (xn >= lo_) & (xn < hi_) if i < 4 else (xn >= lo_)
                    if gn.sum(): nv.append(yn[gn].mean())
                s += f"  Q{i + 1} {yr[g].mean():.3f}/{(np.mean(nv) if nv else np.nan):.3f}"
            P(s)
    with open(os.path.join(LQ.OUTD, "lq_eval.txt"), "w", encoding="utf-8") as fh: fh.write("\n".join(lines))
    import csv
    if rows:
        with open(os.path.join(LQ.OUTD, "lq_eval.csv"), "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

if __name__ == "__main__":
    main()
