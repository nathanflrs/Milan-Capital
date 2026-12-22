#!/usr/bin/env python
"""
Le Prop diversifié : 50 petites positions choisies par tous les indicateurs.

    python -m scripts.test_prop_diversifie [dossier logs/market récent]

Protocole, règle et critères : docs/desk/prop_diversifie.md, commité avant la
première exécution de ce script. Rien n'est réglé ici qui n'y soit écrit.
"""
from __future__ import annotations

import json
import os
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
warnings.filterwarnings("ignore")

from src.analysis.agent_edge import block_bootstrap_indices     # noqa: E402
from src.data.quality import filter_universe                    # noqa: E402
from src.prop import indicateurs as ind                         # noqa: E402

FAMILLES = {
    "tendance": {"r63_pct": 1, "ecart_mm50_pct": 1, "ecart_mm200_pct": 1,
                 "ecart_plus_haut_52s_pct": 1, "adx_signe": 1},
    "retour": {"r1_pct": -1, "r5_pct": -1, "r20_pct": -1, "ecart_mm20_pct": -1, "rsi": -1},
    "risque_volume": {"vol20_pct": -1, "volume_relatif": 1},
}
SENS = {k: s for f in FAMILLES.values() for k, s in f.items()}
N, PAS, HISTORIQUE = 25, 5, 260
EMPRUNT, BLOC, TIRAGES, GRAINE = 0.005, 20, 4000, 20261222
# Une copie hors du Bureau évite d'attendre iCloud fichier par fichier.
DONNEES = Path(os.getenv("MILAN_DONNEES", "logs"))
CACHE = DONNEES / "universe_cache"


def series(df: pd.DataFrame) -> pd.DataFrame:
    """Les indicateurs de src/prop/indicateurs.ligne, pour toutes les séances d'un titre."""
    c, h, b, v = df["Close"], df["High"], df["Low"], df["Volume"]
    ecart = lambda n: (c / c.rolling(n).mean() - 1) * 100
    d = pd.DataFrame({
        **{f"r{n}_pct": (c / c.shift(n) - 1) * 100 for n in (1, 5, 20, 63)},
        "adx": ind.adx(h, b, c), "rsi": ind.rsi(c),
        "ecart_mm20_pct": ecart(20), "ecart_mm50_pct": ecart(50), "ecart_mm200_pct": ecart(200),
        "vol20_pct": np.log(c / c.shift()).rolling(20).std() * np.sqrt(252) * 100,
        "ecart_plus_haut_52s_pct": (c / h.rolling(252).max() - 1) * 100,
        "volume_relatif": v / v.shift().rolling(20).mean().replace(0, np.nan)})
    d["adx_signe"] = d["adx"] * np.sign(d["ecart_mm50_pct"])
    d.loc[d.index[:HISTORIQUE - 1]] = np.nan
    return d


def appartenance(dates: pd.DatetimeIndex, colonnes) -> pd.DataFrame:
    """Qui était dans l'indice ce jour-là : la dernière liste connue à la date (déjà en cache)."""
    listes = sorted((pd.Timestamp(p.stem[6:]), json.loads(p.read_text())["tickers"])
                    for p in CACHE.glob("sp500_????-??-??.json"))
    # Une liste vide en cache (révision Wikipédia abîmée, 2025-11-24) n'est pas un
    # indice sans membres : la précédente reste valable.
    listes = [(j, t) for j, t in listes if len(t) > 400]
    m = pd.DataFrame(False, index=dates, columns=colonnes)
    for i, (j, tickers) in enumerate(listes):
        fin = listes[i + 1][0] if i + 1 < len(listes) else dates.max() + pd.Timedelta(days=1)
        t = (dates >= j) & (dates < fin)
        if t.any():
            m.loc[t, m.columns.isin(tickers)] = True
    return m


def charger(dossier: str, debut: str, fin: str):
    data = {}
    for p in Path(dossier).glob("*.parquet"):
        df = pd.read_parquet(p)
        df.index = pd.to_datetime(df.index).tz_localize(None).normalize()
        df = df[~df.index.duplicated()].sort_index().loc[debut:fin]
        df = df.apply(pd.to_numeric, errors="coerce").dropna(subset=["Open", "High", "Low", "Close"])
        if len(df) > HISTORIQUE:
            data[p.stem] = df
    return filter_universe(data)


def portefeuille(score: pd.DataFrame, rend: pd.DataFrame, cout: float, court: bool = True) -> pd.Series:
    """Rendement net quotidien, moyenne des PAS jours de départ possibles."""
    rg = score.rank(axis=1, ascending=False, method="first")
    n = score.notna().sum(axis=1)
    w = ((rg <= N).astype(float) / (2 * N) - rg.gt(n - N, axis=0).astype(float) / (2 * N)) if court \
        else (rg <= N).astype(float) / N
    w = w.where(n >= 4 * N, 0.0)
    w, r = w.to_numpy(), rend.to_numpy()
    total = np.zeros(len(w))
    for k in range(PAS):
        ancien = np.zeros(w.shape[1])
        for i in range(k, len(w) - 1, PAS):
            neuf = w[i]                              # score à la clôture i, position à l'ouverture i+1
            total[i + 1] -= np.abs(neuf - ancien).sum() * cout
            s = slice(i + 1, min(i + 1 + PAS, len(w)))
            total[s] += (r[s] * neuf).sum(axis=1) - neuf[neuf < 0].sum() * -EMPRUNT / 252
            ancien = neuf
    return pd.Series(total / PAS, index=score.index)


def resume(x: pd.Series, marche: pd.Series, rng) -> dict:
    a = x.to_numpy()
    boot = a[block_bootstrap_indices(len(a), min(BLOC, len(a) // 3), TIRAGES, rng)].mean(axis=1) * 252
    cumul = np.cumprod(1 + a)
    return {"an": a.mean() * 252, "bas": np.percentile(boot, 2.5), "haut": np.percentile(boot, 97.5),
            "sharpe": a.mean() / a.std() * np.sqrt(252) if a.std() else 0.0,
            "vol": a.std() * np.sqrt(252), "pire": (cumul / np.maximum.accumulate(cumul) - 1).min(),
            "beta": np.cov(a, marche)[0, 1] / marche.var()}


def periode(args):
    nom, dossier, depuis_donnees, debut, fin, membres = args
    data, rejets = charger(dossier, depuis_donnees, fin)
    ouverture = pd.DataFrame({t: d["Open"] for t, d in data.items()}).sort_index()
    ouverture = ouverture[ouverture.notna().sum(axis=1) > 0.5 * ouverture.shape[1] * 0.5]
    tous = {t: series(d) for t, d in data.items()}
    memb = appartenance(ouverture.index, ouverture.columns) if membres is None else \
        pd.DataFrame({c: c in membres for c in ouverture.columns}, index=ouverture.index)
    rangs = {}
    for k, s in SENS.items():
        x = pd.DataFrame({t: d[k] for t, d in tous.items()}).reindex(ouverture.index)[ouverture.columns]
        rangs[k] = (s * x.where(memb)).rank(axis=1, pct=True)
    # Rendement d'une ouverture à la suivante, rangé au jour où la position est tenue.
    rend = (ouverture.shift(-1) / ouverture - 1)
    sauts = int((rend.abs() > 0.5).sum().sum())
    rend = rend.where(rend.abs() <= 0.5).fillna(0.0)
    fam = {f: sum(rangs[k] for k in ks) / len(ks) for f, ks in FAMILLES.items()}
    composite = sum(fam.values()) / len(fam)
    zone = (ouverture.index >= debut) & (ouverture.index <= fin)
    marche = rend.where(memb).mean(axis=1)[zone].fillna(0.0)
    sortie = {}
    for nom_s, sc in {"TOUS": composite, **fam, **rangs}.items():
        sortie[nom_s] = portefeuille(sc[zone], rend[zone], 0.0005)
    sortie["TOUS sans frais"] = portefeuille(composite[zone], rend[zone], 0.0) + 0.5 * EMPRUNT / 252
    sortie["TOUS a 10 pb"] = portefeuille(composite[zone], rend[zone], 0.0010)
    sortie["achats seuls - marche"] = portefeuille(composite[zone], rend[zone], 0.0005, court=False) - marche
    rg = composite[zone].rank(axis=1, ascending=False)
    tete = (rg <= N).to_numpy()
    garde = round(float((tete[:-PAS] & tete[PAS:]).sum() / max(tete[:-PAS].sum(), 1)), 2)
    info = {"titres": len(data), "rejets": len(rejets), "sauts": sauts, "seances": int(zone.sum()),
            "membres_medians": int(composite[zone].notna().sum(axis=1).median()), "gardes_a_5j": garde}
    return nom, sortie, marche, info


def verifier_indicateurs(dossier: str) -> None:
    """Le calcul en masse doit donner exactement ce que voit le Prop Trader."""
    ecarts = 0.0
    for t in ("AAPL", "XOM", "JPM", "NVDA"):
        d = charger_un(dossier, t)
        for fin in (len(d), len(d) - 77):
            a, b = ind.ligne(d.iloc[:fin]), series(d.iloc[:fin]).iloc[-1]
            for k in SENS:
                if k != "adx_signe":
                    ecarts = max(ecarts, abs(a[k] - b[k]))
    print(f"indicateurs : écart maximal avec src/prop/indicateurs = {ecarts:.3f} (arrondis)")
    assert ecarts < 0.06


def charger_un(dossier: str, t: str) -> pd.DataFrame:
    d = pd.read_parquet(Path(dossier) / f"{t}.parquet")
    d.index = pd.to_datetime(d.index).tz_localize(None).normalize()
    return d.dropna(subset=["Close"])


def main() -> None:
    lots = [("2010-2019", str(DONNEES / "universe_oos_2010_2019"), "2010-01-01", "2011-01-18", "2019-12-31", None),
            ("2020-2026", str(DONNEES / "universe_snapshot"), "2020-01-01", "2021-01-15", "2026-08-13", None)]
    if len(sys.argv) > 1:
        m = Path(sys.argv[1])
        membres = {x["ticker"] for x in json.loads((m / "members.json").read_text())["members"]}
        lots.append(("août-déc. 2026", str(m / "prices"), "2024-01-01", "2026-08-14", "2026-12-21", membres))
    verifier_indicateurs(lots[1][1])
    with ProcessPoolExecutor(3) as p:
        res = list(p.map(periode, lots))
    rng = np.random.default_rng(GRAINE)
    for nom, s, marche, info in res:
        print(f"\n=== {nom} {info}\nmarché {marche.mean() * 252:+.1%} par an")
        for k, x in s.items():
            r = resume(x, marche, rng)
            print(f"  {k:26s} {r['an']:+7.2%}/an [{r['bas']:+7.2%} ; {r['haut']:+7.2%}]  Sharpe {r['sharpe']:+.2f}  "
                  f"vol {r['vol']:.1%}  pire baisse {r['pire']:.1%}  bêta {r['beta']:+.2f}")
    a, b = res[0][1], res[1][1]
    print("\n=== LES DEUX LONGUES PÉRIODES RÉUNIES")
    for k in a:
        x, m = pd.concat([a[k], b[k]]), pd.concat([res[0][2], res[1][2]])
        r = resume(x, m, rng)
        print(f"  {k:26s} {r['an']:+7.2%}/an [{r['bas']:+7.2%} ; {r['haut']:+7.2%}]  Sharpe {r['sharpe']:+.2f}  "
              f"pire baisse {r['pire']:.1%}")
        if k == "TOUS":
            ok = a[k].mean() > 0 and b[k].mean() > 0 and r["bas"] > 0
            print(f"  >>> VERDICT (critères du protocole) : {'RÉUSSI' if ok else 'ÉCHOUÉ'}")


if __name__ == "__main__":
    main()
