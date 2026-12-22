"""
Collecteur de chaînes d'options (étape 2) : ce qui est verrouillé ici.

- on garde les vendredis de 7 à 60 jours, rien d'autre ;
- les prix d'exercice proches sont tous gardés, les lointains un sur cinq ;
- un prix absent (NaN, -1) devient None, jamais un faux zéro ;
- une ligne garde le contrat exact, même sans grecques ;
- le fichier du jour n'est visible qu'une fois complet.
"""
import math
from datetime import date
from types import SimpleNamespace

import pandas as pd
import pytest

from src.options import collect

AUJ = date(2026, 10, 22)   # un jeudi


def test_echeances_vendredis_entre_7_et_60_jours():
    echeances = [
        "20261023",   # vendredi, 1 jour : trop proche
        "20261030",   # vendredi, 8 jours
        "20261102",   # lundi : quotidienne écartée
        "20261120",   # vendredi, 29 jours
        "20261218",   # vendredi, 57 jours
        "20261225",   # vendredi, 64 jours : trop loin
    ]
    assert collect.choisir_echeances(echeances, AUJ) == ["20261030", "20261120", "20261218"]


def test_strikes_fins_pres_du_cours_et_espaces_plus_loin():
    spot = 100.0
    strikes = [85.0, 87.0, 90.0, 96.0, 97.0, 99.5, 100.0, 103.0, 104.0, 110.0, 113.0, 120.0]
    # ±3 % : 97 → 103 tous gardés ; au-delà, seulement les multiples de 5
    # jusqu'à ±12 % (90 et 110), rien au-delà (85, 120).
    assert collect.choisir_strikes(strikes, spot) == [90.0, 97.0, 99.5, 100.0, 103.0, 110.0]


def test_prix_absents_deviennent_none():
    assert collect._nombre(float("nan")) is None
    assert collect._nombre(-1) is None
    assert collect._nombre(None) is None
    assert collect._nombre(0.0) == 0.0
    assert collect._nombre("1.5") == 1.5


def _contrat(droit="P", strike=760.0):
    return SimpleNamespace(lastTradeDateOrContractMonth="20261120", strike=strike,
                           right=droit, conId=123)


def test_ligne_complete_avec_grecques():
    g = SimpleNamespace(impliedVol=0.15, delta=-0.48, gamma=0.013, vega=0.85,
                        theta=-0.19, optPrice=12.3, undPrice=762.5)
    t = SimpleNamespace(bid=11.96, ask=12.03, bidSize=10, askSize=12, last=12.04,
                        close=7.63, volume=1500, modelGreeks=g)
    r = collect.ligne("SPY", 763.6, _contrat(), t, "2026-10-22T19:45:00+00:00", AUJ)
    assert r["dte"] == 29 and r["type"] == "P" and r["conid"] == 123
    assert (r["bid"], r["ask"]) == (11.96, 12.03)
    assert r["delta"] == -0.48 and r["theta"] == -0.19       # négatifs conservés
    assert r["vol_implicite"] == 0.15


def test_ligne_sans_prix_ni_grecques_garde_le_contrat():
    nan = float("nan")
    t = SimpleNamespace(bid=-1, ask=nan, bidSize=nan, askSize=nan, last=nan,
                        close=nan, volume=nan, modelGreeks=None)
    r = collect.ligne("XSP", 766.0, _contrat("C", 800.0), t, "h", AUJ)
    assert r["strike"] == 800.0 and r["type"] == "C"
    assert all(r[k] is None for k in ("bid", "ask", "vol_implicite", "delta", "theta"))


def test_ecriture_atomique(tmp_path):
    chemin = tmp_path / "2026-10-22" / "SPY.parquet"
    collect._ecrire(pd.DataFrame({"strike": [760.0], "bid": [1.0]}), chemin)
    assert chemin.exists() and not chemin.with_suffix(".tmp").exists()
    assert pd.read_parquet(chemin)["strike"].tolist() == [760.0]


def test_journal_suit_le_dossier_choisi(tmp_path):
    j = tmp_path / "journal.csv"
    rangee = {c: "x" for c in collect.COLONNES_JOURNAL}
    collect._ecrire_journal(rangee, j)
    collect._ecrire_journal(rangee, j)
    lignes = j.read_text().strip().splitlines()
    assert lignes[0].split(",") == collect.COLONNES_JOURNAL and len(lignes) == 3


def test_ligne_et_photo_vide_ont_les_memes_colonnes():
    t = SimpleNamespace(bid=None, ask=None, bidSize=None, askSize=None, last=None,
                        close=None, volume=None, modelGreeks=None)
    r = collect.ligne("XSP", 736.2, _contrat(), t, "2026-12-03T15:30:00+00:00", AUJ)
    assert list(r) == collect.COLONNES_PHOTO


class _IBSansVendredi:
    """Un courtier factice dont la chaîne n'a aucune échéance dans la fenêtre."""

    def qualifyContracts(self, *contrats):
        return list(contrats)

    def reqMktData(self, *a):
        return SimpleNamespace(last=736.24, close=740.0, marketPrice=lambda: 736.24)

    def cancelMktData(self, *a):
        pass

    def sleep(self, *a):
        pass

    def reqSecDefOptParams(self, *a):
        return [SimpleNamespace(tradingClass="XSP", exchange="SMART",
                                expirations=["20261224", "20261231", "20270108"],
                                strikes=[730.0, 735.0, 740.0])]


def test_semaine_de_noel_photo_vide_mais_lisible(tmp_path):
    """Panne du 24/11 au 03/12/2026 : le vendredi dans 25-35 jours tombait à Noël
    ou au Jour de l'an, la photo revenait sans colonnes et le desk s'arrêtait."""
    from src.options import structure as st
    lundi = date(2026, 11, 30)
    choisir = lambda e: collect.choisir_echeances(e, lundi, 25, 35)
    df = collect.collecter_symbole(_IBSansVendredi(), "XSP", lundi, tmp_path / "j.csv",
                                   choisir=choisir)
    assert df.empty and list(df.columns) == collect.COLONNES_PHOTO
    assert df.attrs["spot"] == 736.24
    with pytest.raises(st.PasDeButterfly, match="vendredi"):
        st.construire(df, df.attrs["spot"], lundi)


class _IBLent(_IBSansVendredi):
    """Le call 740 n'a de prix qu'à la deuxième demande ; le put 740, jamais."""

    def __init__(self):
        self.demandes = []

    def qualifyContracts(self, *contrats):
        for c in contrats:
            c.conId = c.conId or int(getattr(c, "strike", 0) or 1) * 10 + (getattr(c, "right", "") == "C")
        return list(contrats)

    def reqSecDefOptParams(self, *a):
        return [SimpleNamespace(tradingClass="XSP", exchange="SMART", expirations=["20270108"],
                                strikes=[735.0, 740.0])]

    def reqMktData(self, c, *a):
        if c.secType != "OPT":
            return super().reqMktData()
        cle = (c.right, c.strike)
        self.demandes.append(cle)
        muet = c.strike == 740.0 and (c.right == "P" or self.demandes.count(cle) == 1)
        prix = -1 if muet else 2.0
        return SimpleNamespace(bid=prix, ask=prix, bidSize=1, askSize=1, last=None, close=None,
                               volume=None, modelGreeks=None)


def test_les_contrats_sans_prix_sont_redemandes_une_fois(tmp_path):
    ib, lundi = _IBLent(), date(2026, 12, 7)
    lire = lambda n: collect.collecter_symbole(ib, "XSP", lundi, tmp_path / "j.csv", relectures=n)
    df = lire(1).set_index(["type", "strike"])
    assert len(df) == 4 and df.at[("C", 740.0), "ask"] == 2.0
    assert pd.isna(df.at[("P", 740.0), "ask"])
    assert len(ib.demandes) == 6                     # 4 contrats, puis les 2 muets
    ib.demandes.clear()
    lire(0)
    assert len(ib.demandes) == 4                     # le collecteur quotidien ne change pas
