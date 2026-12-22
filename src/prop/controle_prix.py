# src/prop/controle_prix.py
"""
Les prix d'exécution ont-ils vraiment existé ?

Le compte paper d'IBKR a rempli plusieurs objectifs à des prix que le marché
n'a jamais cotés (relevé le 2026-12-22 : CBOE à 372 pour un plus haut de
371,21 ; FERG à 285 pour un plus haut de 267,17 ; LEN racheté à 59 pour un
plus bas de 61,26). Un résultat bâti sur ces prix n'en est pas un.

Chaque trade fermé est donc comparé aux plus bas et plus haut de la séance.
Si le prix n'a pas existé, le trade est aussi compté à la clôture du jour de
sortie : un prix auquel on pouvait réellement traiter. Le registre, lui, garde
le prix du courtier : il doit continuer à concorder avec le compte.

    logs/prop/controle_prix.csv    une ligne par trade fermé et contrôlé

Les cours comparés sont BRUTS, relus chez Yahoo pour l'occasion. Ceux de la
collecte quotidienne sont ajustés : chaque dividende détaché réécrit le passé, et
FIS, sorti à un prix bien réel, passait pour impossible (vérifié le 2026-12-22).

Un trade est contrôlé à partir du lendemain, quand sa séance est complète.
"""
from __future__ import annotations

import csv
from dataclasses import asdict, dataclass, fields
from datetime import date, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd

from src.prop.livre import Livre, Trade

JOURNAL = Path("logs/prop/controle_prix.csv")
# 0,1 % : arrondis des barres.
TOLERANCE = 0.001


@dataclass(frozen=True)
class Controle:
    id: str
    ticker: str
    quantite: int
    ferme_le: str
    entree: float
    entree_possible: bool
    sortie: float
    bas: float
    haut: float
    sortie_possible: bool
    sortie_retenue: float
    resultat_courtier: float
    resultat_corrige: float

    @property
    def cle(self) -> Tuple[str, str, int]:
        return self.id, self.ferme_le, self.quantite


def _dans(prix: float, bas: float, haut: float) -> bool:
    return bas * (1 - TOLERANCE) <= prix <= haut * (1 + TOLERANCE)


def controler(t: Trade, barres: Optional[pd.DataFrame]) -> Optional[Controle]:
    """Le contrôle d'un trade fermé, ou None tant que la barre du jour de sortie manque."""
    if barres is None or barres.empty:
        return None
    b = barres[["High", "Low", "Close"]].dropna()
    b.index = pd.DatetimeIndex(b.index).tz_localize(None).normalize()
    ouvert, ferme = pd.Timestamp(t.ouvert_le), pd.Timestamp(t.ferme_le)
    if ferme not in b.index:
        return None
    # Un stop ou un objectif est constaté au passage suivant : l'exécution peut
    # dater de la séance d'avant. Une sortie décidée en séance est du jour même.
    n = 1 if t.motif == "sortie" else 2
    seance = b.loc[ouvert:ferme].tail(n)
    bas, haut = float(seance["Low"].min()), float(seance["High"].max())
    possible = _dans(t.sortie, bas, haut)
    retenue = t.sortie if possible else round(float(b.loc[ferme, "Close"]), 4)
    entree_ok = ouvert not in b.index or _dans(t.entree, float(b.loc[ouvert, "Low"]),
                                               float(b.loc[ouvert, "High"]))
    corrige = t.sens * t.quantite * (retenue - t.entree) - t.commissions
    return Controle(t.id, t.ticker, t.quantite, t.ferme_le, t.entree, entree_ok, t.sortie,
                    round(bas, 2), round(haut, 2), possible, retenue,
                    round(t.resultat_usd, 2), round(corrige, 2))


def lire(chemin: Path = JOURNAL) -> List[dict]:
    if not chemin.exists():
        return []
    with chemin.open() as f:
        return list(csv.DictReader(f))


def a_controler(livre: Livre, jour: date, chemin: Path = JOURNAL) -> List[Trade]:
    """Les trades fermés avant `jour` et pas encore contrôlés."""
    faits = {(l["id"], l["ferme_le"], int(l["quantite"])) for l in lire(chemin)}
    return [t for t in livre.trades
            if t.ferme_le < jour.isoformat() and (t.id, t.ferme_le, t.quantite) not in faits]


def barres_brutes(trades: List[Trade], jour: date) -> Dict[str, pd.DataFrame]:
    """Barres quotidiennes non ajustées des dividendes, jusqu'à la veille de `jour`."""
    import yfinance as yf
    depuis: Dict[str, str] = {}
    for t in trades:
        depuis[t.ticker] = min(t.ouvert_le, depuis.get(t.ticker, t.ouvert_le))
    return {ticker: yf.Ticker(ticker).history(start=date.fromisoformat(d) - timedelta(days=1), end=jour,
                                              auto_adjust=False)
            for ticker, d in depuis.items()}


def passer(trades: List[Trade], barres: Dict[str, pd.DataFrame],
           chemin: Path = JOURNAL) -> List[Controle]:
    """Contrôle ces trades et note le résultat. Un trade sans barre attend le prochain passage."""
    nouveaux = [c for c in (controler(t, barres.get(t.ticker)) for t in trades) if c is not None]
    if nouveaux:
        chemin.parent.mkdir(parents=True, exist_ok=True)
        entete = not chemin.exists()
        with chemin.open("a", newline="") as f:
            w = csv.DictWriter(f, fieldnames=[x.name for x in fields(Controle)])
            if entete:
                w.writeheader()
            w.writerows(asdict(c) for c in nouveaux)
    return nouveaux


def bilan(chemin: Path = JOURNAL) -> Tuple[float, float, int, int]:
    """(résultat du courtier, résultat corrigé, trades contrôlés, prix impossibles)."""
    l = lire(chemin)
    return (round(sum(float(x["resultat_courtier"]) for x in l), 2),
            round(sum(float(x["resultat_corrige"]) for x in l), 2),
            len(l), sum(x["sortie_possible"] == "False" for x in l))
