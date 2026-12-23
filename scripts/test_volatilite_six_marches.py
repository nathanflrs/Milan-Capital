#!/usr/bin/env python
"""
Vendre la volatilité sur six marchés au lieu d'un.

    python -m scripts.test_volatilite_six_marches

Protocole : docs/desk/volatilite_six_marches.md, commité (3902035) AVANT ce
script. Rien n'est réglé ici qui n'y soit écrit.

    K    = volatilité annoncée − frais du marché
    RV   = √(252/21 × Σ r²) sur les 21 séances suivantes, au plus 2,5 × annoncée
    gain = (K² − RV²) / (2 K²), en part de la mise

Données : FRED (volatilités annoncées, taux) et Yahoo (cours), téléchargées dans
logs/desk_cache/six_marches/ — ou dans le dossier donné par MILAN_DONNEES.
"""
from __future__ import annotations

import json
import os
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

from scripts.desk_phase1_indices_cboe import _ols_newey_west, baisse_max

ROOT = Path(__file__).resolve().parent.parent
DOSSIER = Path(os.environ.get("MILAN_DONNEES", ROOT / "logs/desk_cache/six_marches"))

DUREE = 21
PAR_AN = 252 / DUREE
PLAFOND = 2.5
DEBUT = "2007-05-10"            # premier jour de l'OVX
COMMUN = "2011-03-16"           # premier jour où les six existent
RECENT = pd.Timestamp("2015-01-01")
PERTE_MAX = -0.15
BLOC, TIRAGES, GRAINE = 6, 10_000, 20261223

#          nom               volatilité   cours      frais (points)
MARCHES = {
    "S&P 500":          ("VIXCLS", "^SP500TR", 1.0),
    "Nasdaq 100":       ("VXNCLS", "^NDX", 1.0),
    "Petites US":       ("RVXCLS", "^RUT", 1.0),
    "Pétrole":          ("OVXCLS", "USO", 2.5),
    "Or":               ("GVZCLS", "GLD", 1.5),
    "Émergents":        ("VXEEMCLS", "EEM", 4.0),
}
KRACHS = {
    "2008": ("2008-09-01", "2008-11-30"),
    "août 2011": ("2011-08-01", "2011-08-31"),
    "août 2015": ("2015-08-01", "2015-08-31"),
    "février 2018": ("2018-02-01", "2018-02-28"),
    "mars 2020": ("2020-03-01", "2020-03-31"),
    "Ukraine 2022": ("2022-02-15", "2022-03-15"),
    "avril 2025": ("2025-04-01", "2025-04-30"),
}


# ── données ──────────────────────────────────────────────────────────────────
def _lire(nom: str, url: str) -> Path:
    p = DOSSIER / nom
    if not p.exists():
        DOSSIER.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        p.write_bytes(urllib.request.urlopen(req, timeout=30).read())
    return p


def fred(code: str) -> pd.Series:
    p = _lire(f"{code}.csv", f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={code}")
    d = pd.read_csv(p, index_col=0, parse_dates=True).iloc[:, 0]
    return pd.to_numeric(d, errors="coerce").dropna()


def yahoo(code: str) -> pd.Series:
    p = _lire(f"{code}.json", "https://query1.finance.yahoo.com/v8/finance/chart/"
              f"{code}?period1=631152000&period2=1798156800&interval=1d&events=div")
    r = json.loads(p.read_text())["chart"]["result"][0]
    aj = r["indicators"].get("adjclose")
    v = aj[0]["adjclose"] if aj else r["indicators"]["quote"][0]["close"]
    s = pd.Series(v, index=pd.to_datetime(r["timestamp"], unit="s").normalize(), dtype=float)
    return s[~s.index.duplicated(keep="last")].dropna()


def charger() -> tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.Series]:
    """Volatilités annoncées, rendements, S&P 500 et taux, sur un même calendrier."""
    sp, vix = yahoo("^SP500TR"), fred("VIXCLS")
    cal = sp.index.intersection(vix.index)
    vols, rend = {}, {}
    for nom, (v, c, _) in MARCHES.items():
        vols[nom] = fred(v).reindex(cal).ffill(limit=3)
        rend[nom] = np.log(yahoo(c).reindex(cal).ffill(limit=3)).diff()
    rf = fred("DTB3").reindex(cal, method="ffill")
    return pd.DataFrame(vols), pd.DataFrame(rend), sp.reindex(cal), rf


# ── périodes ─────────────────────────────────────────────────────────────────
def gain(annoncee, rv, frais, plafond=PLAFOND):
    k = annoncee - frais
    rv = np.minimum(rv, plafond * annoncee) if plafond else rv
    return (k * k - rv * rv) / (2 * k * k)


def periodes(vols, rend, sp, rf, depart: int, debut: str, frais: dict,
             plafond=PLAFOND) -> pd.DataFrame:
    """Une ligne par période ; une colonne de gain par marché (NaN si absent)."""
    i0 = vols.index.searchsorted(pd.Timestamp(debut)) + depart
    e = np.arange(i0, len(vols) - DUREE, DUREE)
    out = pd.DataFrame({"entree": vols.index[e]}, index=vols.index[e + DUREE])
    for nom in vols:
        c2 = np.cumsum(np.nan_to_num(rend[nom].to_numpy()) ** 2)
        rv = np.sqrt(PAR_AN * (c2[e + DUREE] - c2[e])) * 100
        v = vols[nom].to_numpy()[e]
        out[nom] = gain(v, rv, frais[nom], plafond)
        out["v_" + nom], out["rv_" + nom] = v, rv
    crf = np.cumsum(rf.to_numpy())
    out["rf"] = (crf[e + DUREE] - crf[e]) / DUREE / 100 / PAR_AN
    out["marche"] = sp.to_numpy()[e + DUREE] / sp.to_numpy()[e] - 1 - out["rf"]
    return out


def sharpe(x) -> float:
    return float(np.mean(x) / np.std(x, ddof=1) * np.sqrt(PAR_AN))


def tirages(n: int, rng) -> np.ndarray:
    """Indices d'un bootstrap circulaire par blocs."""
    k = int(np.ceil(n / BLOC))
    d = rng.integers(0, n, (TIRAGES, k, 1))
    return ((d + np.arange(BLOC)) % n).reshape(TIRAGES, -1)[:, :n]


def ic(x, niveau: float) -> list[float]:
    x = np.asarray(x)
    m = x[tirages(len(x), np.random.default_rng(GRAINE))].mean(axis=1)
    return [float(q) for q in np.quantile(m, [(1 - niveau) / 2, (1 + niveau) / 2])]


def mediane(d: dict) -> int:
    ordre = sorted(d, key=lambda k: sharpe(d[k]))
    return ordre[len(ordre) // 2]


def niveau(g, rf, mise):
    return (1 + rf + mise * g).clip(lower=0).cumprod()


def taille(gs: dict, rfs: dict) -> float:
    """Plus grande mise qui garde −15 % pour les 21 départs."""
    ok = 0.0
    for m in np.arange(0.001, 0.2, 0.001):
        if any(baisse_max(niveau(gs[d], rfs[d], m))[0] < PERTE_MAX for d in gs):
            break
        ok = float(m)
    return round(ok, 3)


# ── mesures ──────────────────────────────────────────────────────────────────
def ensemble(P: dict, noms=None) -> dict:
    noms = list(noms or MARCHES)
    return {d: p[noms].mean(axis=1) for d, p in P.items()}


def bilan(P: dict, G: dict) -> dict:
    rfs = {d: p["rf"] for d, p in P.items()}
    m = taille(G, rfs)
    d = mediane(G)
    g, p = G[d], P[d]
    b, se = _ols_newey_west((m * g).to_numpy(), p["marche"].to_numpy())
    dd = baisse_max(niveau(g, p["rf"], m))
    return {"mise": m, "depart": d, "n": len(g), "sharpe": sharpe(g),
            "sharpe_min_max": [min(map(sharpe, G.values())), max(map(sharpe, G.values()))],
            "sharpe_indice": sharpe(p["marche"]),
            "gain_an": float(m * g.mean() * PAR_AN),
            "vol_an": float(m * g.std() * np.sqrt(PAR_AN)),
            "alpha": float(b[0] * PAR_AN),
            "alpha_ic": [float((b[0] + s * 1.96 * se[0]) * PAR_AN) for s in (-1, 1)],
            "beta": float(b[1]), "corr": float(np.corrcoef(g, p["marche"])[0, 1]),
            "depuis_2015": float(m * g[p["entree"] >= RECENT].mean() * PAR_AN),
            "gagnantes": float((g > 0).mean()), "baisse": dd[0], "creux": dd[2],
            "pire": float(m * g.min()), "pire_date": str(g.idxmin().date())}


def criteres(b: dict) -> dict:
    return {"B1": b["sharpe"] >= b["sharpe_indice"], "B2": b["alpha_ic"][0] > 0,
            "B3": b["beta"] < 0.3, "B4": b["depuis_2015"] > 0}


def controles(vols, rend, sp, rf) -> dict:
    """Refait la phase 1-bis avec ce moteur : Sharpe 0,86 et taille 0,11 %."""
    f = {n: x[2] for n, x in MARCHES.items()}
    S = "S&P 500"
    c = slice(None, "2026-10-14")
    G, R = {}, {}
    for d in range(DUREE):
        # le script d'origine écarte la première séance (pas de rendement)
        p = periodes(vols.loc[c].iloc[1:], rend.loc[c].iloc[1:], sp.loc[c].iloc[1:],
                     rf.loc[c].iloc[1:], d, "1990-01-01", f)
        G[d] = p[S] * (p["v_" + S] - f[S])          # retour en points, mise constante
        R[d] = p["rf"]
    n = 0.0
    for x in np.arange(0.01, 0.5, 0.01):
        if any(baisse_max(niveau(G[d], R[d], x / 100))[0] < PERTE_MAX for d in G):
            break
        n = float(x)
    return {"sharpe_median": sharpe(G[mediane(G)]), "taille": round(n, 2),
            "gain_si_vol_egale": float(gain(np.array([20.0]), np.array([19.0]), 1.0)[0])}


def main() -> dict:
    vols, rend, sp, rf = charger()
    frais = {n: x[2] for n, x in MARCHES.items()}
    faire = lambda debut=DEBUT, fr=frais, pl=PLAFOND: {
        d: periodes(vols, rend, sp, rf, d, debut, fr, pl) for d in range(DUREE)}
    res = {"seances": [str(vols.index[0].date()), str(vols.index[-1].date())],
           "controles": controles(vols, rend, sp, rf)}

    # A. marché par marché, sur toute son histoire
    res["marches"] = {}
    for nom in MARCHES:
        P = faire(str(vols[nom].first_valid_index().date()))
        G = {d: p[nom] for d, p in P.items()}
        d = mediane(G)
        g, p = G[d], P[d]
        rec = float(g[p["entree"] >= RECENT].mean())
        i99 = ic(g, 0.99)
        nul = next((x / 10 for x in range(0, 200) if np.mean(
            [gain(q["v_" + nom], q["rv_" + nom], x / 10).mean() for q in P.values()]) <= 0), None)
        res["marches"][nom] = {
            "debut": str(p["entree"].iloc[0].date()), "n": len(g), "sharpe": sharpe(g),
            "gain": float(g.mean()), "ic99": i99, "ic95": ic(g, 0.95), "depuis_2015": rec,
            "gagnantes": float((g > 0).mean()), "pire": float(g.min()),
            "pire_date": str(g.idxmin().date()), "frais": frais[nom], "frais_nuls": nul,
            "ecart_brut": float((p["v_" + nom] - p["rv_" + nom]).mean()),
            "passe": bool(i99[0] > 0 and rec > 0)}

    # B. les six ensemble, contre le S&P 500 seul
    P = faire()
    six, seul = ensemble(P), {d: p["S&P 500"] for d, p in P.items()}
    b6, b1 = bilan(P, six), bilan(P, seul)
    d = b6["depart"]
    x, y = six[d].to_numpy(), seul[d].to_numpy()
    idx = tirages(len(x), np.random.default_rng(GRAINE))
    f = lambda z: z.mean(1) / z.std(1, ddof=1) * np.sqrt(PAR_AN)
    dif = f(x[idx]) - f(y[idx])
    res["six"], res["seul"] = b6, b1
    res["B5"] = {"ecart": sharpe(x) - sharpe(y), "ic95": [float(q) for q in np.quantile(dif, [.025, .975])],
                 "part_positive": float((dif > 0).mean()),
                 "departs_sharpe_mieux": int(sum(sharpe(six[k]) > sharpe(seul[k]) for k in six)),
                 "departs_gain_mieux": int(sum(b6["mise"] * six[k].mean() > b1["mise"] * seul[k].mean() for k in six))}
    res["criteres"] = {**criteres(b6), "B5": res["B5"]["ic95"][0] > 0}
    R = {}
    for k in P:
        bk = _ols_newey_west((b6["mise"] * six[k]).to_numpy(), P[k]["marche"].to_numpy())
        R[k] = [sharpe(six[k]) >= sharpe(P[k]["marche"]), bk[0][0] - 1.96 * bk[1][0] > 0,
                bk[0][1] < 0.3, six[k][P[k]["entree"] >= RECENT].mean() > 0]
    res["departs_qui_passent"] = dict(zip(("B1", "B2", "B3", "B4"), np.sum(list(R.values()), axis=0).tolist()))

    # à côté : krachs, liens entre marchés
    res["krachs"] = {}
    for nom, (a, z) in KRACHS.items():
        l = []
        for k, p in P.items():
            t = (p["entree"] <= z) & (p.index >= pd.Timestamp(a))
            l.append([float((1 + b6["mise"] * six[k][t]).prod() - 1),
                      float((1 + b1["mise"] * seul[k][t]).prod() - 1)] +
                     [float(p.loc[t, n].mean()) for n in MARCHES])
        res["krachs"][nom] = dict(zip(["six", "seul", *MARCHES], np.nanmedian(l, axis=0).tolist()))
    Q = faire(COMMUN)
    tout = pd.concat([q[list(MARCHES)] for q in Q.values()])
    C = np.mean([q[list(MARCHES)].corr().to_numpy() for q in Q.values()], axis=0)
    s = tout["S&P 500"]
    bas = tout[s <= s.quantile(0.10)]
    res["correlations"] = pd.DataFrame(C, MARCHES, MARCHES).round(2).to_dict()
    res["paris_independants"] = float(36 / C.sum())
    res["pires_10pct_du_sp"] = {n: {"part_perdante": float((bas[n] < 0).mean()), "gain_moyen": float(bas[n].mean())}
                                for n in MARCHES}

    # à côté : variantes
    def court(Pv, noms=None):
        a, b = bilan(Pv, ensemble(Pv, noms)), bilan(Pv, {d: p["S&P 500"] for d, p in Pv.items()})
        return {k: [a[k], b[k]] for k in ("sharpe", "gain_an", "mise", "baisse")} | {
            "sharpe_indice": a["sharpe_indice"], "alpha_ic": a["alpha_ic"]}
    double = {n: 2 * v for n, v in frais.items()}
    res["variantes"] = {"période commune (2011-2026)": court(Q),
                        "frais doublés": court(faire(fr=double)),
                        "sans plafond": court(faire(pl=None)),
                        **{f"sans {n}": court(P, [m for m in MARCHES if m != n]) for n in MARCHES}}
    res["annees"] = {str(a): [float(b6["mise"] * u), float(b1["mise"] * w)] for a, u, w in zip(
        sorted(set(six[d].index.year)), six[d].groupby(six[d].index.year).sum(), seul[d].groupby(seul[d].index.year).sum())}
    return res


if __name__ == "__main__":
    print(json.dumps(main(), indent=1, ensure_ascii=False))
