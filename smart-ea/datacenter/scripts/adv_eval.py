r"""Evaluate adv_build rows: real market vs random-direction markets sf1-3 (and fake-zone variants), day-clustered SE, halves.
usage: adv_eval.py  -> adv\adv_eval.txt + adv\adv_eval.csv
Test = (tf, family, group, label, direction rev/brk, measure).  z = (mean_real - mean_null) / sqrt(se_r^2 + se_n^2) (null = rows of
sf1-3 with the same family/group/label).  hit1 = P(+1 ATR before -1 ATR in the trade direction) (null ~ 0.5); R cells = R after cost.
Gate for a "finding": |z| >= 4 on hit1, n >= 300 and >= 60 days, both halves same sign |t| >= 1.5, same sign on >= 2 of 3 TFs.
Calibration: sf1 treated as 'real' against sf2+sf3 (same code) -> how many |z| >= 4 the search produces by chance."""
import sys, os
sys.path.insert(0, r"C:\trade datacenter\scripts")
import numpy as np, adv_lib as AL, adv_build as AB, zn_bh as BH

OUT = AB.OUT
FAM = {0: AB.GROUPS[0], 1: AB.GROUPS[1], 2: AB.GROUPS[2]}
MEAS = ["hit1", "SL1_TP1R", "SL1_TP2R", "SL1_TPnone", "SL2_TPnone", "SLwick_TP2R"]
CAND = ["any", "rej_pin", "against_pin", "wick_half", "engulf_rev", "engulf_brk", "inside", "small", "vspike", "big_rev", "big_brk",
        "bull", "bear", "enter", "newext", "failext"]
ALIGN = ["al_rsi70", "al_rsi80", "al_stoch80", "al_macd2", "al_div10"]
ZLAB = ["rej_pin", "against_pin", "sweep_ret", "close_through", "hold_through", "close_out", "engulf_rev", "engulf_brk", "big_rev", "big_brk"]
COMBO_BASE = ["any", "rej_pin", "engulf_rev", "big_rev", "wick_half", "inside", "vspike"]
COMBO_Z = ["sweep_ret", "close_through"]
txt = []


def say(s=""):
    print(s, flush=True); txt.append(s)


def load(tf, mk):
    z = np.load(os.path.join(OUT, f"adv_m{tf}_{mk}.npz")); return {k: z[k] for k in z.files}


def cat(Ds):
    return {k: np.concatenate([D[k] for D in Ds]) for k in Ds[0]}


def stat(y, cid, ncl):
    """mean, se (cluster = day), n, ndays of y (nan removed)"""
    v = np.isfinite(y)
    if v.sum() < 30: return None
    w = v.astype(float); yy = np.where(v, y, 0.0)
    n_c = np.bincount(cid, weights=w, minlength=ncl); s_c = np.bincount(cid, weights=yy, minlength=ncl)
    N = n_c.sum(); m = s_c.sum() / N
    se = np.sqrt(((s_c - m * n_c) ** 2).sum()) / N
    return m, se, int(N), int((n_c > 0).sum())


def zdiff(a, b):
    if a is None or b is None: return np.nan
    return (a[0] - b[0]) / np.sqrt(a[1] ** 2 + b[1] ** 2 + 1e-18)


def prep(D, mask, day_off=0):
    """cluster ids by day for the rows in mask"""
    d = D["day"][mask].astype(np.int64) + day_off
    u, cid = np.unique(d, return_inverse=True)
    return cid, len(u)


def lab_mask(S, nm):
    """rebuild the mask of a label name for any row set"""
    zb = lambda l: (S["zbits"] & BH.BIT[l]) > 0
    cb = lambda l: (S["bits"] & AL.BIT[l]) > 0
    if nm.startswith(("c:", "a:")): return cb(nm[2:])
    if nm.startswith("z:"): return zb(nm[2:])
    if "+" in nm:
        a, rest = nm.split("+", 1)
        return cb(a) & (zb(rest[2:]) if rest.startswith("z:") else cb(rest[2:]))
    return None


def tests(Dr, Dn, tf, fam, gi, vclass=0, who="real"):
    """Dr = real-side rows (dict), Dn = null rows (dict). returns list of result dicts for one (family, group)"""
    res = []
    grp = gi + 10 * vclass if fam == 2 else gi
    mr = (Dr["fam"] == fam) & (Dr["grp"] == grp); mn = (Dn["fam"] == fam) & (Dn["grp"] == grp)
    if mr.sum() < 300 or mn.sum() < 300: return res
    sub_r = {k: v[mr] for k, v in Dr.items()}; sub_n = {k: v[mn] for k, v in Dn.items()}
    cid_r, nc_r = prep(sub_r, np.ones(mr.sum(), bool)); cid_n, nc_n = prep(sub_n, np.ones(mn.sum(), bool))
    med = np.median(sub_r["day"])
    h1r = sub_r["day"] <= med; h1n = (sub_n["day"] % 100000) <= med      # null days carry a +100000*k offset (cluster separation only)
    sub_f = None
    if fam == 2 and vclass == 0:                                         # same-market fake zones (+-2 ATR): drift-neutral baseline
        mf = (Dr["fam"] == 2) & ((Dr["grp"] == gi + 10) | (Dr["grp"] == gi + 20))
        if mf.sum() >= 300:
            sub_f = {k: v[mf] for k, v in Dr.items()}; cid_f, nc_f = prep(sub_f, np.ones(mf.sum(), bool))
    labs = [(f"c:{l}", sub_r["bits"] & AL.BIT[l] > 0, sub_n["bits"] & AL.BIT[l] > 0) for l in CAND]
    labs += [(f"a:{l}", sub_r["bits"] & AL.BIT[l] > 0, sub_n["bits"] & AL.BIT[l] > 0) for l in ALIGN]
    if fam == 2:
        zb = lambda S, l: (S["zbits"] & BH.BIT[l]) > 0
        labs += [(f"z:{l}", zb(sub_r, l), zb(sub_n, l)) for l in ZLAB]
        for a in ALIGN:
            ar = sub_r["bits"] & AL.BIT[a] > 0; an = sub_n["bits"] & AL.BIT[a] > 0
            for l in COMBO_BASE:
                if l == "any": continue
                labs.append((f"{a}+c:{l}", ar & (sub_r["bits"] & AL.BIT[l] > 0), an & (sub_n["bits"] & AL.BIT[l] > 0)))
            for l in COMBO_Z:
                labs.append((f"{a}+z:{l}", ar & zb(sub_r, l), an & zb(sub_n, l)))
    anyr = {}
    for nm, mkr, mkn in labs:
        if mkr.sum() < 200 or mkn.sum() < 200: continue
        for dr in ("rev", "brk"):
            for ms in MEAS:
                yr = sub_r[f"{dr}_{ms}"].astype(float); yn = sub_n[f"{dr}_{ms}"].astype(float)
                sr = stat(yr[mkr], cid_r[mkr], nc_r); sn = stat(yn[mkn], cid_n[mkn], nc_n)
                if sr is None or sn is None: continue
                z = zdiff(sr, sn)
                zf = np.nan
                if sub_f is not None:
                    mkf = lab_mask(sub_f, nm)
                    if mkf is not None and mkf.sum() >= 200:
                        sf_ = stat(sub_f[f"{dr}_{ms}"].astype(float)[mkf], cid_f[mkf], nc_f); zf = zdiff(sr, sf_)
                # halves (same day split)
                a1 = stat(yr[mkr & h1r], cid_r[mkr & h1r], nc_r); b1 = stat(yn[mkn & h1n], cid_n[mkn & h1n], nc_n)
                a2 = stat(yr[mkr & ~h1r], cid_r[mkr & ~h1r], nc_r); b2 = stat(yn[mkn & ~h1n], cid_n[mkn & ~h1n], nc_n)
                res.append(dict(tf=tf, fam=fam, grp=gi, vc=vclass, label=nm, dir=dr, meas=ms, n=sr[2], days=sr[3], m_real=sr[0], m_null=sn[0],
                                z=z, zf=zf, t1=zdiff(a1, b1), t2=zdiff(a2, b2), who=who))
    return res


def main():
    allres = []; calib = []
    for tf in (1, 3, 5):
        R = load(tf, "real"); S = [load(tf, f"sf{i}") for i in (1, 2, 3)]
        # real vs pooled sf1-3 (day offsets so clusters stay separate per market)
        Ns = cat([dict(D, day=D["day"].astype(np.int64) + 100000 * (i + 1)) for i, D in enumerate(S)])
        for fam, groups in FAM.items():
            for gi in range(len(groups)):
                allres += tests(R, Ns, tf, fam, gi)
                if fam == 2:
                    for vc in (1, 2): allres += tests(R, Ns, tf, fam, gi, vc, who=f"fake{vc}")
        # calibration: sf1 as pseudo-real vs sf2+sf3
        N23 = cat([dict(D, day=D["day"].astype(np.int64) + 100000 * (i + 1)) for i, D in enumerate(S[1:])])
        for fam, groups in FAM.items():
            for gi in range(len(groups)):
                calib += tests(S[0], N23, tf, fam, gi, who="calib")
        say(f"tf M{tf}: tests so far {len(allres)} calib {len(calib)}")
    import csv
    keys = list(allres[0].keys())
    with open(os.path.join(OUT, "adv_eval.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, keys); w.writeheader(); w.writerows(allres)
    # ---- report
    names = lambda r: f"{AB.GROUPS[r['fam']][r['grp']]}{'' if r['vc']==0 else ' [fake'+str(r['vc'])+']'}"
    def line(r):
        return (f"M{r['tf']} {['IND','DIV','HTZ'][r['fam']]}:{names(r):10s} {r['label']:24s} {r['dir']} {r['meas']:11s} n={r['n']:6d} d={r['days']:3d} "
                f"real {r['m_real']:+.3f} null {r['m_null']:+.3f} z {r['z']:+5.1f} zfake {r['zf']:+5.1f}  h1 {r['t1']:+4.1f} h2 {r['t2']:+4.1f}")
    real = [r for r in allres if r["who"] == "real"]
    say(""); say("=== baseline: every bar in the state/event ('c:any'), reversal / continuation, hit1 (null ~ 0.5)")
    for r in real:
        if r["label"] == "c:any" and r["meas"] == "hit1" and r["dir"] in ("rev", "brk"):
            say("  " + line(r))
    say(""); say("=== R after cost of the same baseline, SL1 TP none (rev)")
    for r in real:
        if r["label"] == "c:any" and r["meas"] == "SL1_TPnone" and r["dir"] == "rev":
            say("  " + line(r))
    def count(rs, thr=4.0):
        rs = [r for r in rs if r["meas"] == "hit1" and np.isfinite(r["z"])]
        return len(rs), sum(1 for r in rs if abs(r["z"]) >= thr), sum(1 for r in rs if abs(r["z"]) >= 3)
    say(""); say("=== calibration (hit1 tests): [tests, |z|>=4, |z|>=3]  real {} | sf1-vs-sf2/3 {} | fake zones {}".format(
        count(real), count(calib), count([r for r in allres if r["who"].startswith("fake")])))
    gate = [r for r in real if r["meas"] == "hit1" and abs(r["z"]) >= 4 and r["n"] >= 300 and r["days"] >= 60
            and np.sign(r["t1"]) == np.sign(r["t2"]) == np.sign(r["z"]) and min(abs(r["t1"]), abs(r["t2"])) >= 1.5
            and (r["fam"] != 2 or (np.isfinite(r["zf"]) and abs(r["zf"]) >= 3 and np.sign(r["zf"]) == np.sign(r["z"])))]
    say(""); say(f"=== hit1 findings passing the gate (|z|>=4, halves agree): {len(gate)}")
    # across TFs
    key = lambda r: (r["fam"], r["grp"], r["vc"], r["label"], r["dir"])
    from collections import defaultdict
    byk = defaultdict(list)
    for r in gate: byk[key(r)].append(r)
    multi = {k: v for k, v in byk.items() if len({x["tf"] for x in v}) >= 2 and len({np.sign(x["z"]) for x in v}) == 1}
    say(f"    on >= 2 TFs with the same sign: {len(multi)}")
    for k, v in sorted(multi.items(), key=lambda kv: -max(abs(x["z"]) for x in kv[1]))[:40]:
        for r in sorted(v, key=lambda x: x["tf"]): say("  " + line(r))
        say("")
    say("=== top 25 by |z| (hit1), any TF, n >= 300")
    top = sorted([r for r in real if r["meas"] == "hit1" and r["n"] >= 300 and np.isfinite(r["z"])], key=lambda r: -abs(r["z"]))[:25]
    for r in top: say("  " + line(r))
    say(""); say("=== best R cells after cost (real mean R > 0 and beats null, |z|>=3.5, n>=300, halves agree)")
    rr = [r for r in real if r["meas"] != "hit1" and r["m_real"] > 0 and r["z"] >= 3.5 and r["n"] >= 300 and r["days"] >= 60
          and min(r["t1"], r["t2"]) >= 1.5]
    for r in sorted(rr, key=lambda r: -r["z"])[:30]: say("  " + line(r))
    say(f"  ({len(rr)} cells)")
    with open(os.path.join(OUT, "adv_eval.txt"), "w", encoding="utf-8") as f: f.write("\n".join(txt))


if __name__ == "__main__":
    main()
