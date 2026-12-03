"""Ce qui tient l'équipe sous le budget du CIO (relevé du 2026-11-02)."""
import json
from datetime import date

from src.equipe import audit as au
from src.options import desk


def _ouvrir(echeance="20261127"):
    from types import SimpleNamespace as N
    return N(butterfly=N(echeance=echeance))


def _sans_memos_reels(monkeypatch, dossier):
    """Les alertes se lisent dans `dossier`, jamais dans les vrais logs/equipe."""
    from src.equipe import risk_manager as rm
    monkeypatch.setattr(rm.frein_d_office, "__defaults__", (dossier,))


def test_un_barreau_simule_deja_approuve_n_est_pas_relu(tmp_path, monkeypatch):
    chemin = tmp_path / "accords.json"
    _sans_memos_reels(monkeypatch, tmp_path)
    monkeypatch.setattr(desk, "RELECTURES_SIMULEES", chemin)
    monkeypatch.setattr(desk._accord_simule, "__defaults__", (chemin,))
    monkeypatch.setattr(desk._noter_accord_simule, "__defaults__", (chemin,))
    desk._noter_accord_simule("20261127", date(2026, 10, 27))
    ok, motif = desk._relecture(None, _ouvrir(), None, None, 0, 0, date(2026, 10, 28), "simulation")
    assert ok and "2026-10-27" in motif


def test_une_alerte_freine_meme_un_barreau_simule_deja_approuve(tmp_path, monkeypatch):
    # Relevé par l'Audit le 2026-11-06 : l'accord gardé de la veille passait avant
    # l'alerte, et le vendeur a ouvert en simulation malgré elle. En réel, jamais.
    from datetime import datetime, timezone
    from types import SimpleNamespace as N
    from src.equipe import socle as sc
    chemin = tmp_path / "accords.json"
    _sans_memos_reels(monkeypatch, tmp_path)
    monkeypatch.setattr(desk._accord_simule, "__defaults__", (chemin,))
    desk._noter_accord_simule("20261204", date(2026, 11, 5), chemin)
    alerte = sc.Resultat(memo=N(model_dump=lambda: {"alerte": True,
                                                    "recap_court": "Déroute de l'IA, Nasdaq −5,5 %"}),
                         cout=0.0, tours=1)
    # 8 h 31 à New York le 6 novembre.
    sc.sauver_memo("Research Analyst", "briefing", alerte, tmp_path / "memos",
                   datetime(2026, 11, 6, 13, 31, tzinfo=timezone.utc))
    ok, motif = desk._relecture(None, _ouvrir("20261204"), None, None, 0, 0,
                                date(2026, 11, 6), "simulation")
    assert not ok and "Frein d'office" in motif and "Nasdaq" in motif
    # Le jour suivant, sans alerte, l'accord de l'échéance reprend, sans rappeler Claude.
    ok, motif = desk._relecture(None, _ouvrir("20261204"), None, None, 0, 0,
                                date(2026, 11, 9), "simulation")
    assert ok and "2026-11-05" in motif


def test_une_autre_echeance_simulee_est_relue(tmp_path, monkeypatch):
    chemin = tmp_path / "accords.json"
    monkeypatch.setattr(desk._accord_simule, "__defaults__", (chemin,))
    desk._noter_accord_simule("20261127", date(2026, 10, 27), chemin)
    assert desk._accord_simule("20261204") is None


def test_en_reel_chaque_ouverture_reste_relue(tmp_path, monkeypatch):
    chemin = tmp_path / "accords.json"
    chemin.write_text(json.dumps({"20261127": "2026-10-27"}))
    monkeypatch.setattr(desk._accord_simule, "__defaults__", (chemin,))
    # Sans courtier ni contexte, la relecture réelle échoue : elle a bien été tentée, donc frein.
    ok, motif = desk._relecture(None, _ouvrir(), None, None, 0, 0, date(2026, 10, 28), "reel")
    assert not ok and "Relecture impossible" in motif


def test_une_raison_deja_traitee_ne_relance_pas_l_audit(tmp_path):
    ch = tmp_path / "vus.json"
    r1 = "Desk — Middle Office : Écart LMT : registre +140"
    r2 = "Desk — Middle Office : Écart LMT : registre +150"
    assert au.raisons_nouvelles([r1], date(2026, 10, 27), ch) == [r1]
    au._noter_raisons([r1], date(2026, 10, 27), ch)
    assert au.raisons_nouvelles([r2], date(2026, 10, 28), ch) == []
    assert au.raisons_nouvelles(["Autre chose"], date(2026, 10, 28), ch) == ["Autre chose"]


def test_une_raison_ancienne_peut_revenir(tmp_path):
    ch = tmp_path / "vus.json"
    au._noter_raisons(["Écart"], date(2026, 10, 1), ch)
    assert au.raisons_nouvelles(["Écart"], date(2026, 10, 20), ch) == ["Écart"]


def test_une_panne_repetee_ne_compte_qu_une_fois():
    panne = "Research Analyst (tri) en échec : BadRequestError : credit balance is too low"
    r = au.regrouper(["Alerte du Research Analyst : gravité 5", panne, panne, panne])
    assert r == ["Alerte du Research Analyst : gravité 5", f"{panne} (×3 dans la journée)"]


def test_l_audit_a_plus_de_place_que_les_autres_membres():
    import inspect
    from src.equipe import socle as sc
    # 20 000 coupait la revue du vendredi : l'Audit passe désormais par le flux.
    assert au.MAX_TOKENS > sc.MAX_SANS_FLUX
    assert inspect.signature(sc.consulter).parameters["max_tokens"].default == 16000
    assert inspect.getsource(au.postmortem).count("max_tokens=MAX_TOKENS") == 1
    assert inspect.getsource(au.revue).count("max_tokens=MAX_TOKENS") == 1


def test_une_reponse_coupee_dit_ce_qu_elle_contenait():
    from types import SimpleNamespace as N
    from src.equipe import socle as sc
    a = sc._anatomie([N(type="thinking", thinking="x" * 50), N(type="text", text='{"a": "b"')])
    assert "réflexion 50 car." in a and "texte 9 car." in a and '"b"' in a
