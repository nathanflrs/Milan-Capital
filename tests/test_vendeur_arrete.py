"""Le vendeur arrêté (2026-12-23) : la séance relève la valeur du fonds, rien d'autre."""
import csv
import sys
from datetime import date
from types import SimpleNamespace as N

import pytest

from src.options import collect, desk
from src.options import decisions as dc
from src.options import execution as ex
from src.options import registre as rg

JOUR = date(2026, 12, 24)


class FauxIB:
    def connect(self, *a, **k): pass
    def disconnect(self): pass
    def reqMarketDataType(self, *a): pass
    def positions(self): return []
    def reqPositions(self): return []
    def accountSummary(self): return [N(tag="NetLiquidation", value="1057000.5")]
    def whatIfOrder(self, *a): raise AssertionError("aucun ordre, même simulé")
    def placeOrder(self, *a): raise AssertionError("aucun ordre")


@pytest.fixture
def salle(tmp_path, monkeypatch):
    """Une séance sans IBKR ; toute décision, photo ou relecture fait échouer le test."""
    def interdit(*a, **k):
        raise AssertionError("le vendeur arrêté ne doit plus rien décider")
    monkeypatch.setitem(sys.modules, "ib_insync", N(IB=FauxIB))
    monkeypatch.setattr(collect, "collecter_symbole", interdit)
    monkeypatch.setattr(dc, "planifier", interdit)
    monkeypatch.setattr(dc, "couverture", interdit)
    monkeypatch.setattr(desk, "_relecture", interdit)
    monkeypatch.setattr(ex, "executer_combo", interdit)
    monkeypatch.setattr(ex, "executer_mes", interdit)
    monkeypatch.setenv("DESK_ENABLED", "true")
    monkeypatch.setenv("EXECUTION_ENABLED", "true")
    dits = []
    monkeypatch.setattr(desk, "_publier", lambda role, texte, moment, mode, g="info": dits.append((g, texte)))
    monkeypatch.setattr(desk._noter_seance, "__defaults__", (tmp_path / "seances.csv",))
    return N(dossier=tmp_path, dits=dits)


def test_la_seance_ne_fait_que_relever_la_valeur(salle):
    assert desk.seance("10:30", JOUR, salle.dossier / "livre.json") == 0
    lignes = list(csv.DictReader((salle.dossier / "seances.csv").open()))
    assert [(l["jour"], l["mode"], l["valeur_liquidative"]) for l in lignes] == [
        ("2026-12-24", "arrete", "1057000.5")]
    assert not (salle.dossier / "livre.json").exists()
    assert "arrêté depuis le 2026-12-23" in salle.dits[-1][1]


def test_un_registre_non_vide_alerte(salle, monkeypatch):
    livre = rg.Livre()
    livre.mes["202703"] = -1
    monkeypatch.setattr(rg, "charger", lambda *a: livre)
    monkeypatch.setattr(rg, "rapprocher", lambda *a: N(ok=True, hors_desk=[]))
    assert desk.seance("10:30", JOUR, salle.dossier / "livre.json") == 1
    assert salle.dits[-1][0] == "critical"
    assert (salle.dossier / "seances.csv").exists()
