#!/usr/bin/env python
"""
Suivi de tendance sur 25 marchés (indices, taux, matières, devises).

    python -m scripts.test_tendance_multi_marches <dossier des cours>

Protocole, règle et critères : docs/desk/tendance_multi_marches.md, commité avant
la première exécution. Le dossier contient un fichier JSON par symbole, au
format de l'API de cours de Yahoo (dont ^IRX, le taux sans risque).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.analysis.agent_edge import block_bootstrap_indices     # noqa: E402

FAMILLES = {
    "indices": "SPY QQQ IWM EFA EEM EWJ", "taux": "TLT IEF SHY",
    "matières": "GLD SLV PPLT USO UNG DBB DBA CORN SOYB WEAT", "devises": "FXE FXY FXB FXA FXC FXF",
}
MARCHES = [m for f in FAMILLES.values() for m in f.split()]
FENETRES, VOL, COV, CIBLE, PAS = (21, 63, 252), 60, 126, 0.10, 5
DEBUT = "2008-01-02"
CRISES = {"2008 (sept.-mars 2009)": ("2008-09-01", "2009-03-09"), "Covid (févr.-mars 2020)": ("2020-02-19", "2020-03-23"),
          "2022": ("2022-01-03", "2022-10-12"), "automne 2026": ("2026-10-22", "2026-12-15")}


def cours(dossier: Path, s: str) -> pd.Series:
    r = json.loads((dossier / f"{s}.json").read_text())["chart"]["result"][0]
    j = pd.to_datetime(r["timestamp"], unit="s").normalize()
    cle = r["indicators"].get("adjclose")
    v = cle[0]["adjclose"] if cle else r["indicators"]["quote"][0]["close"]
    x = pd.Series(v, index=j, dtype=float).dropna()
    return x[~x.index.duplicated(keep="last")]


def poids(rend: pd.DataFrame, plafond: float) -> pd.DataFrame:
    """Les poids décidés à chaque clôture, connus à cette clôture seulement."""
    cumul = np.log1p(rend.fillna(0)).cumsum().where(rend.notna())
    signal = sum(np.sign(cumul - cumul.shift(n)) for n in FENETRES) / len(FENETRES)
    vol = rend.rolling(VOL, min_periods=VOL).std() * np.sqrt(252)
    brut = (signal / vol).replace([np.inf, -np.inf], np.nan).fillna(0.0)
    sortie = np.zeros(brut.shape)
    b, r = brut.to_numpy(), rend.fillna(0).to_numpy()
    for i in range(COV, len(b)):
        w = b[i]
        if not w.any():
            continue
        c = np.cov(r[i - COV + 1:i + 1].T) * 252
        w = w * CIBLE / np.sqrt(w @ c @ w)
        sortie[i] = w * min(1.0, plafond / np.abs(w).sum())
    return pd.DataFrame(sortie, index=rend.index, columns=rend.columns)


def rejouer(w: pd.DataFrame, rend: pd.DataFrame, cout: float) -> tuple:
    """(rendement net quotidien, contribution brute par marché) ; décision en i, exécution à la clôture i+1."""
    p, r = w.to_numpy(), rend.fillna(0).to_numpy()
    net, contrib, rotation = np.zeros(len(p)), np.zeros(p.shape), 0.0
    for k in range(PAS):
        ancien = np.zeros(p.shape[1])
        for i in range(k, len(p) - 2, PAS):
            echange = np.abs(p[i] - ancien).sum()
            net[i + 2] -= echange * cout
            rotation += echange
            s = slice(i + 2, min(i + 2 + PAS, len(p)))
            contrib[s] += r[s] * p[i]
            ancien = p[i]
    contrib /= PAS
    return pd.Series(net / PAS + contrib.sum(axis=1), index=w.index), \
        pd.DataFrame(contrib, index=w.index, columns=w.columns), rotation / PAS / (len(p) / 252)


def resume(x: pd.Series, spy: pd.Series, rng) -> dict:
    a = x.to_numpy()
    boot = a[block_bootstrap_indices(len(a), 20, 4000, rng)].mean(axis=1) * 252
    c = np.cumprod(1 + a)
    return {"an": a.mean() * 252, "bas": np.percentile(boot, 2.5), "haut": np.percentile(boot, 97.5),
            "sharpe": a.mean() / a.std() * np.sqrt(252), "vol": a.std() * np.sqrt(252),
            "pire": (c / np.maximum.accumulate(c) - 1).min(), "corr": np.corrcoef(a, spy.loc[x.index])[0, 1]}


def main() -> None:
    d = Path(sys.argv[1])
    prix = pd.DataFrame({m: cours(d, m) for m in MARCHES})
    prix = prix[prix["SPY"].notna()]
    taux = (cours(d, "^IRX") / 100 / 252).reindex(prix.index).ffill().shift(1)
    rend = prix.pct_change(fill_method=None).sub(taux, axis=0)
    print("marchés actifs :", {a: int(prix.loc[a:].iloc[5].notna().sum()) for a in ("2008", "2012", "2020", "2026")},
          "| sauts > 25 % :", int((rend.abs() > .25).sum().sum()), "| séances", len(rend.loc[DEBUT:]))
    rng, spy = np.random.default_rng(20261222), rend["SPY"].fillna(0)
    ligne = lambda n, x: print("  {:26s} {an:+7.2%}/an [{bas:+7.2%} ; {haut:+7.2%}]  Sharpe {sharpe:+.2f}  vol {vol:.1%}  "
                               "pire baisse {pire:.1%}  corr. S&P {corr:+.2f}".format(n, **resume(x, spy, rng)))
    w = poids(rend, 1.0)
    net, contrib, rot = rejouer(w, rend, 0.0005)
    net = net.loc[DEBUT:]
    print(f"exposition moyenne {w.loc[DEBUT:].abs().sum(axis=1).mean():.0%}, rotation {rot:.1f} fois la VL par an, "
          f"lignes tenues {(w.loc[DEBUT:] != 0).sum(axis=1).mean():.0f}")
    ligne("RÈGLE DU PROTOCOLE", net)
    m1, m2 = net.loc[:"2016-12-31"], net.loc["2017-01-01":]
    ligne("  2008-2016", m1)
    ligne("  2017-2026", m2)
    ligne("à 10 pb de frais", rejouer(w, rend, 0.0010)[0].loc[DEBUT:])
    ligne("levier permis 200 %", rejouer(poids(rend, 2.0), rend, 0.0005)[0].loc[DEBUT:])
    ligne("S&P 500 (net du taux)", spy.loc[DEBUT:])
    print("contribution brute par famille :", {f: f"{contrib.loc[DEBUT:, ms.split()].sum(axis=1).mean() * 252:+.2%}/an"
                                                for f, ms in FAMILLES.items()})
    for n, (a, b) in CRISES.items():
        print(f"  {n:26s} tendance {(1 + net.loc[a:b]).prod() - 1:+.1%}   S&P 500 {(1 + spy.loc[a:b]).prod() - 1:+.1%}")
    r = resume(net, spy, rng)
    deux = m1.mean() > 0 and m2.mean() > 0
    v = "RÉUSSI" if deux and r["bas"] > 0 else \
        "ENCOURAGEANT" if deux and r["sharpe"] >= 0.3 and r["corr"] <= 0.2 else "ÉCHOUÉ"
    print(f">>> VERDICT (critères du protocole) : {v}")


if __name__ == "__main__":
    main()
