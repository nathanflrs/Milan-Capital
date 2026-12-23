#!/usr/bin/env python
"""
Relecture du vendeur S&P 500 : par période, et au prix réellement vendu.

    python -m scripts.relecture_vendeur_sp500

HORS PROTOCOLE — écrit après la mesure de docs/desk/volatilite_six_marches.md.
Formule de la phase 1-bis (mise de 0,11 % du capital par point de volatilité),
avec trois prix de vente :
  - VIX − 1 point, comme en phase 1-bis ;
  - VXO corrigé − 0,2 point : l'ancien indice du CBOE sur les options au cours du
    marché (S&P 100, 1986-2021), ramené en jours calendaires (÷ √(30/22)) ;
  - 0,80 × VIX : rapport médian relevé sur nos 40 photos de chaînes XSP
    (22 octobre → 22 décembre 2026).
"""
import numpy as np

import scripts.test_volatilite_six_marches as t
from scripts.desk_phase1_indices_cboe import _ols_newey_west

SP = "S&P 500"
N = 0.0011
RAPPORT_XSP = 0.80


def main() -> None:
    vols, rend, sp, rf = t.charger()
    vix = vols[SP]
    vxo = (t.fred("VXOCLS") / np.sqrt(30 / 22)).reindex(vols.index)
    prix = {"VIX − 1": vix - 1, "VXO corrigé − 0,2": vxo - 0.2, "0,80 × VIX": RAPPORT_XSP * vix}
    print(f"VXO corrigé / VIX, médiane : {(vxo / vix).median():.3f}")
    zero = {n: 0.0 for n in vols}
    for nom, k in prix.items():
        ok = k.notna() & vix.notna()
        for a, z in (("1990-01-02", "2007-05-09"), ("2007-05-10", None), ("2010-01-04", None)):
            G, M = {}, {}
            for d in range(t.DUREE):
                p = t.periodes(*(x.loc[ok].loc[:z] for x in (vols, rend, sp, rf)), d, a, zero)
                kk = k.loc[p["entree"]].to_numpy()
                rv = np.minimum(p["rv_" + SP], t.PLAFOND * p["v_" + SP])
                G[d], M[d] = (kk * kk - rv * rv) / (2 * kk), p["marche"]
            d = t.mediane(G)
            b, se = _ols_newey_west((N * G[d]).to_numpy(), M[d].to_numpy())
            al, e = 100 * t.PAR_AN * b[0], 196 * t.PAR_AN * se[0]
            fin = str(G[d].index[-1].date())
            print(f"{nom:18s} {a[:4]} → {fin[:4]}  Sharpe {t.sharpe(G[d]):5.2f} (indice {t.sharpe(M[d]):.2f})  "
                  f"gain {100 * N * t.PAR_AN * G[d].mean():+.1f} %/an  alpha [{al - e:+.1f} ; {al + e:+.1f}]  "
                  f"départs gagnants {sum(g.mean() > 0 for g in G.values())}/21")


if __name__ == "__main__":
    main()
