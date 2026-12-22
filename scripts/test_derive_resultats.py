#!/usr/bin/env python
"""
La dérive après résultats : la règle du Prop Trader, rejouée sur 16 ans.

    MILAN_DONNEES=<copie de logs> python -m scripts.test_derive_resultats <dates SEC> [logs/market récent]

Protocole, règle et critères : docs/desk/derive_apres_resultats.md, commité avant
la première exécution. <dates SEC> vient de scripts/collecter_dates_resultats.py.
"""
from __future__ import annotations

import json
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
warnings.filterwarnings("ignore")

from scripts.test_prop_diversifie import DONNEES, appartenance, charger   # noqa: E402
from src.analysis.agent_edge import block_bootstrap_indices               # noqa: E402

REACTION_MIN, VOLUME_MIN, PAR_JOUR = 0.03, 1.5, 6       # src/prop/trader.py
STOP_MAX, OBJECTIF_R, DUREE = 0.15, 2.0, 20
COUT, BLOC, TIRAGES, GRAINE, TEMOINS = 0.0005, 20, 4000, 20261222, 5
HORIZONS = (1, 5, 10, 20)


def seances_de_reaction(depots, index: pd.DatetimeIndex) -> list[int]:
    """Position de la séance de réaction de chaque dépôt ; deux dépôts à moins de 5 séances n'en font qu'un."""
    sortie: list[int] = []
    for h in sorted(depots):
        t = pd.Timestamp(h).tz_convert("America/New_York")
        jour = t.tz_localize(None).normalize()
        i = int(index.searchsorted(jour))
        if i < len(index) and index[i] == jour and t.hour >= 16:
            i += 1
        if i < len(index) and (index[i] - jour).days <= 5 and (not sortie or i - sortie[-1] >= 5):
            sortie.append(i)
    return sortie


def jouer(o, h, b, c, i: int, sens: int, stop: float, cout: float = COUT):
    """Entrée à l'ouverture de la séance i. Renvoie (R net, rendement net, dernière séance, gains quotidiens, motif)."""
    entree = o[i]
    risque = sens * (entree - stop)
    if not risque > 0 or risque / entree > STOP_MAX:
        return None
    objectif, fin = entree + OBJECTIF_R * sens * risque, min(i + DUREE - 1, len(c) - 1)
    gains, veille, sortie, motif = [], entree, None, "durée"
    for k in range(i, fin + 1):
        if sens * (o[k] - stop) <= 0:
            sortie, motif = o[k], "stop"
        elif sens * (o[k] - objectif) >= 0:
            sortie, motif = o[k], "objectif"
        elif (b[k] <= stop) if sens > 0 else (h[k] >= stop):
            sortie, motif = stop, "stop"
        elif (h[k] >= objectif) if sens > 0 else (b[k] <= objectif):
            sortie, motif = objectif, "objectif"
        elif k == fin:
            sortie = c[k]
        prix = c[k] if sortie is None else sortie
        gains.append(sens * (prix - veille) / entree)
        veille = prix
        if sortie is not None:
            break
    gains[0] -= cout
    gains[-1] -= cout * sortie / entree
    net = sum(gains)
    return net * entree / risque, net, k, gains, motif


def periode(args):
    nom, dossier, depuis, debut, fin, sec, membres = args
    data, _ = charger(dossier, depuis, "2100-01-01" if membres is None else fin)
    cik = json.loads((Path(sec) / "cik.json").read_text())
    ouv = pd.DataFrame({t: d["Open"] for t, d in data.items()}).sort_index()
    clo = pd.DataFrame({t: d["Close"] for t, d in data.items()}).sort_index()
    cal = clo.index[clo.notna().sum(axis=1) > 0.25 * clo.shape[1]]
    ouv, clo = ouv.loc[cal], clo.loc[cal]
    memb = appartenance(cal, clo.columns) if membres is None else \
        pd.DataFrame({t: t in membres for t in clo.columns}, index=cal)
    # Le marché : moyenne des membres, d'une ouverture (premier jour) puis de clôture en clôture.
    prop = lambda x: x.where(memb).where(x.abs() < 0.5).mean(axis=1).fillna(0.0).to_numpy()
    m_jour, m_seance = prop(clo.pct_change(fill_method=None)), prop(clo / ouv - 1)
    pos = pd.Series(range(len(cal)), index=cal)
    rng = np.random.default_rng(GRAINE)
    candidats, publications, prix, evts = [], 0, {}, {}
    for t, d in data.items():
        depots = []
        for x in cik.get(t, []):
            f = Path(sec) / "sec" / f"{x}.json"
            if f.exists():
                depots += [e[0] for e in json.loads(f.read_text())]
        d = d[d.index.isin(cal)]
        o, h, b, c, v = (d[k].to_numpy(float) for k in ("Open", "High", "Low", "Close", "Volume"))
        prix[t], evts[t] = (d.index, o, h, b, c), seances_de_reaction(depots, d.index)
        for i in evts[t]:
            j = d.index[i]
            if i < 21 or i + 1 >= len(c) or not (pd.Timestamp(debut) <= j <= pd.Timestamp(fin)) or not memb.at[j, t]:
                continue
            publications += 1
            moyenne = v[i - 20:i].mean()
            r, vr = c[i] / c[i - 1] - 1, v[i] / moyenne if moyenne > 0 else 0.0
            if 0.03 <= abs(r) < 0.8 and vr >= VOLUME_MIN:
                candidats.append((j, t, i, r, vr, abs(r) * vr))
    ev = pd.DataFrame(candidats, columns="reaction t i r vr score".split())
    ev["rang"] = ev.groupby("reaction")["score"].rank(ascending=False, method="first")
    tous, ev = len(ev), ev[ev["rang"] <= PAR_JOUR]
    lignes = []
    for x in ev.sort_values(["reaction", "rang"]).itertuples():
        idx, o, h, b, c = prix[x.t]
        i, sens = x.i + 1, 1 if x.r > 0 else -1
        g = pos[idx[i]]
        L = {"jour": idx[i], "g": g, "t": x.t, "sens": sens, "reaction": x.r, "vr": x.vr}
        for n in HORIZONS:
            if i + n - 1 < len(c) and g + n - 1 < len(cal):
                marche = (1 + m_seance[g]) * np.prod(1 + m_jour[g + 1:g + n]) - 1
                L[f"d{n}"] = sens * (c[i + n - 1] / o[i] - 1 - marche)
        stop = b[x.i] if sens > 0 else h[x.i]
        z = jouer(o, h, b, c, i, sens, stop)
        if z:
            dist = sens * (o[i] - stop) / o[i]
            L.update(R=z[0], net=z[1], duree=z[2] - i + 1, gains=z[3], motif=z[4], dist=dist)
            L["R10"], L["net10"] = jouer(o, h, b, c, i, sens, stop, 0.0010)[:2]
            n = len(c)
            libres = np.ones(n, bool)
            libres[:22] = False
            libres[max(n - DUREE, 0):] = False
            for e in evts[x.t]:
                libres[max(0, e - 20):e + 11] = False
            zone = np.flatnonzero(libres & (idx >= debut) & (idx <= fin) & memb[x.t].reindex(idx).to_numpy(bool))
            if len(zone) >= TEMOINS:
                T = [jouer(o, h, b, c, k, sens, o[k] * (1 - sens * dist)) for k in rng.choice(zone, TEMOINS, replace=False)]
                L["R_t"], L["net_t"] = np.mean([q[0] for q in T if q]), np.mean([q[1] for q in T if q])
        lignes.append(L)
    return nom, pd.DataFrame(lignes), {"titres": len(data), "avec dépôts": sum(bool(e) for e in evts.values()),
                                       "publications de membres": publications, "candidats": tous, "retenus": len(ev)}, \
        cal[(cal >= debut) & (cal <= fin)]


def ic(tables, colonne: str, rng, reference: str | None = None, filtre=None):
    """Moyenne par trade ; bootstrap circulaire des séances d'entrée, par blocs."""
    S, N = [], []
    for df, cal in tables:
        d = df if filtre is None else df[filtre(df)]
        v = d[colonne] - (d[reference] if reference else 0.0)
        g = v.dropna().groupby(d["jour"])
        S.append(g.sum().reindex(cal).fillna(0.0).to_numpy())
        N.append(g.count().reindex(cal).fillna(0).to_numpy())
    S, N = np.concatenate(S), np.concatenate(N)
    i = block_bootstrap_indices(len(S), BLOC, TIRAGES, rng)
    boot = S[i].sum(axis=1) / np.maximum(N[i].sum(axis=1), 1)
    return S.sum() / N.sum(), np.percentile(boot, 2.5), np.percentile(boot, 97.5), int(N.sum())


def portefeuille(df: pd.DataFrame, cal, places: int, taille: float, risque: float):
    """Les trades dans l'ordre des jours, dans la limite des places ; gains quotidiens en % de la VL."""
    pnl, expo, pris, tenus = np.zeros(len(cal) + DUREE), np.zeros(len(cal) + DUREE), 0, {}
    rang = {j: k for k, j in enumerate(cal)}
    for x in df.dropna(subset=["R"]).itertuples():
        k = rang.get(x.jour)
        if k is None:
            continue
        tenus = {t: f for t, f in tenus.items() if f >= k}
        if len(tenus) >= places or x.t in tenus:
            continue
        w = min(taille, risque / x.dist)
        pnl[k:k + len(x.gains)] += w * np.array(x.gains)
        expo[k:k + len(x.gains)] += w
        tenus[x.t] = k + len(x.gains) - 1
        pris += 1
    return pnl[:len(cal)], expo[:len(cal)].mean(), pris


def main() -> None:
    sec = sys.argv[1]
    lots = [("2010-2019", str(DONNEES / "universe_oos_2010_2019"), "2010-01-01", "2010-02-15", "2019-12-31", sec, None),
            ("2020-2026", str(DONNEES / "universe_snapshot"), "2020-01-01", "2020-02-15", "2026-08-13", sec, None)]
    if len(sys.argv) > 2:
        m = Path(sys.argv[2])
        membres = {x["ticker"] for x in json.loads((m / "members.json").read_text())["members"]}
        lots.append(("août-déc. 2026", str(m / "prices"), "2025-01-01", "2026-08-14", "2026-12-21", sec, membres))
    with ProcessPoolExecutor(3) as p:
        res = list(p.map(periode, lots))
    rng = np.random.default_rng(GRAINE)
    T = {nom: (df, cal) for nom, df, _, cal in res}
    longues = [T["2010-2019"], T["2020-2026"]]
    r = lambda t: "{:+.3f} [{:+.3f} ; {:+.3f}] n={}".format(*t)
    q = lambda t: "{:+.2%} [{:+.2%} ; {:+.2%}] n={}".format(*t)
    for nom, tables in [(n, [T[n]]) for n in T] + [("LES DEUX LONGUES PÉRIODES", longues)]:
        info = next((i for n, _, i, _ in res if n == nom), "")
        d = pd.concat([x for x, _ in tables])
        j = d.dropna(subset=["R"])
        print(f"\n=== {nom} {info}")
        print(f"trades {len(j)}, achats {(j.sens > 0).mean():.0%}, gagnants {(j.net > 0).mean():.0%}, sorties "
              f"{j.motif.value_counts(normalize=True).round(2).to_dict()}, durée médiane {j.duree.median():.0f}, stop médian à {j.dist.median():.1%}")
        print("  R net             ", r(ic(tables, "R", rng)), "| R médian", round(j.R.median(), 2))
        print("  rendement net     ", q(ic(tables, "net", rng)))
        print("  témoin R / %      ", r(ic(tables, "R_t", rng)), "|", q(ic(tables, "net_t", rng)))
        print("  écart au témoin   ", r(ic(tables, "R", rng, "R_t")), "|", q(ic(tables, "net", rng, "net_t")))
        print("  à 10 pb           ", r(ic(tables, "R10", rng)), "|", q(ic(tables, "net10", rng)))
        for s, n in ((1, "achats"), (-1, "ventes")):
            print(f"  {n:18s}", r(ic(tables, "R", rng, filtre=lambda x: x.sens == s)), "|", q(ic(tables, "net", rng, filtre=lambda x: x.sens == s)))
        for n in HORIZONS:
            print(f"  dérive nue {n:2d} séances", q(ic(tables, f"d{n}", rng)))
        for places, taille, risque in ((8, 0.08, 0.01), (16, 0.04, 0.005)):
            morceaux = [portefeuille(x, cal, places, taille, risque) for x, cal in tables]
            a = np.concatenate([m[0] for m in morceaux])
            boot = a[block_bootstrap_indices(len(a), BLOC, TIRAGES, rng)].mean(axis=1) * 252
            cu = np.cumsum(a)
            print(f"  {places:2d} lignes de {taille:.0%} : {a.mean() * 252:+.2%}/an [{np.percentile(boot, 2.5):+.2%} ; {np.percentile(boot, 97.5):+.2%}], "
                  f"Sharpe {a.mean() / a.std() * 252 ** .5:+.2f}, pire baisse {(cu - np.maximum.accumulate(cu)).min():.1%}, "
                  f"exposé {np.mean([m[1] for m in morceaux]):.0%}, {sum(m[2] for m in morceaux) / (len(a) / 252):.0f} trades/an")
    print("\npar année, R net :", {int(a): (round(g.R.mean(), 2), int(g.R.count())) for a, g in
                                    pd.concat([x for x, _ in longues]).groupby(lambda k: 0) for a, g in g.groupby(g.jour.dt.year)})
    ok = all(all(x[c].mean() > 0 for x, _ in longues) and ic(longues, c, rng)[1] > 0 for c in ("R", "net"))
    print(f"\n>>> VERDICT (critères du protocole) : {'RÉUSSI' if ok else 'ÉCHOUÉ'}")
    pd.concat([d.assign(periode=n) for n, (d, _) in T.items()]).drop(columns="gains").to_csv(Path(sec) / "trades.csv", index=False)


if __name__ == "__main__":
    main()
