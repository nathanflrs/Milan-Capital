"""La reprise de connexion : panne du 2026-12-23, 15 h 30 (New York)."""
import re
import sys
from pathlib import Path
from types import SimpleNamespace as N

import pytest

from src.broker import connexion as cx


class Passerelle:
    """Une fausse passerelle : `pannes` dit ce que rencontre chaque essai (None = tout va bien)."""

    def __init__(self, monkeypatch, pannes, a="connect"):
        self.clients, self.temps, self.dits = [], 0.0, []
        test = self

        class IB:
            def __init__(self):
                self.ferme, self.rang = False, len(test.clients)
                test.clients.append(self)

            def _panne(self, etape):
                panne = pannes[self.rang] if self.rang < len(pannes) else pannes[-1]
                if panne and etape == a:
                    raise panne

            def connect(self, hote, port, **options):
                self.options = options
                self._panne("connect")

            def reqPositions(self):
                self._panne("positions")
                return []

            def disconnect(self):
                self.ferme = True

        monkeypatch.setitem(sys.modules, "ib_insync", N(IB=IB))

    def connecter(self, **k):
        def dormir(s):
            self.temps += s
        return cx.connecter(22, dormir=dormir, horloge=lambda: self.temps, dire=self.dits.append, **k)


def test_sans_panne_un_seul_essai_et_aucun_message(monkeypatch):
    p = Passerelle(monkeypatch, [None])
    ib = p.connecter(readonly=True)
    assert len(p.clients) == 1 and p.temps == 0 and p.dits == [] and not ib.ferme
    assert ib.options == {"clientId": 22, "timeout": cx.ATTENTE_REPONSE_S, "readonly": True}
    assert ib.RequestTimeout == cx.ATTENTE_REQUETES_S


def test_la_panne_du_23_decembre_est_rattrapee(monkeypatch):
    # Figée 10 minutes : 20 essais ratés, puis la passerelle revient.
    p = Passerelle(monkeypatch, [TimeoutError()] * 20 + [None])
    ib = p.connecter()
    assert ib is p.clients[-1] and not ib.ferme
    assert all(c.ferme for c in p.clients[:-1])         # aucune connexion laissée ouverte
    assert p.temps == 600
    assert p.dits == ["IBKR ne répondait pas : connecté au 21e essai, 10 min après l'heure prévue."]


@pytest.mark.parametrize("panne", [TimeoutError(), ConnectionRefusedError(), ConnectionError("coupée")])
def test_passe_le_delai_l_erreur_remonte(monkeypatch, panne):
    p = Passerelle(monkeypatch, [panne])
    with pytest.raises(type(panne)):
        p.connecter()
    assert p.temps == cx.FENETRE_S and p.dits == []
    assert all(c.ferme for c in p.clients)


def test_connecte_sans_ses_positions_compte_comme_un_echec(monkeypatch):
    # ib_insync rend sinon un compte vide : tout le registre paraîtrait en écart.
    p = Passerelle(monkeypatch, [TimeoutError(), None], a="positions")
    assert p.connecter() is p.clients[1] and p.clients[0].ferme


def test_une_erreur_de_code_n_est_pas_reessayee(monkeypatch):
    p = Passerelle(monkeypatch, [ValueError("bogue")])
    with pytest.raises(ValueError):
        p.connecter()
    assert len(p.clients) == 1 and p.clients[0].ferme


def test_toutes_les_seances_passent_par_la_reprise():
    # ibkr.py sert au seul run de la v1, qui sait continuer sans IBKR.
    directs = {str(f) for f in Path("src").rglob("*.py") if re.search(r"\bib\.connect\(", f.read_text())}
    assert directs == {"src/broker/connexion.py", "src/broker/ibkr.py"}
    for f in ("options/desk", "options/collect", "acheteur/seance", "prop/seance"):
        assert "connecter(CLIENT_ID" in Path(f"src/{f}.py").read_text()
