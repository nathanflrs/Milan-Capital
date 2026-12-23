# src/broker/connexion.py
"""
Se connecter à la passerelle IBKR, et réessayer quand elle est figée.

Le 2026-12-23 à 15 h 30 (New York), la passerelle ne répondait plus. Le chien de
garde l'a relancée 8 minutes plus tard, mais les séances avaient abandonné au
premier échec : relevé du fonds et achats de l'acheteur manqués.

Deux protections, communes à toutes les séances :

- **on réessaie** toutes les 30 secondes pendant 15 minutes, avec une connexion
  neuve à chaque fois. Rien n'a encore été décidé ni envoyé à ce stade : on ne
  rejoue jamais un ordre, seulement la poignée de main ;
- **on exige les positions**. ib_insync se dit connecté même quand la liste des
  positions n'est pas arrivée à temps, et rend alors un compte vide sans le
  signaler. On la redemande : sans réponse, la connexion compte comme ratée.

Passé le délai, l'erreur remonte comme avant : la séance échoue et l'alerte part.
"""
from __future__ import annotations

import os
import sys
import time
from typing import Callable, Optional

FENETRE_S = 900            # au-delà, une séance décalée ne vaut plus la séance prévue
PAUSE_S = 30
ATTENTE_REPONSE_S = 15     # celle du chien de garde (deploy/ibgateway_api_ok.py)
ATTENTE_CONNEXION_S = 60
ATTENTE_REQUETES_S = 120   # une fois connecté, pour le reste de la séance


def _essayer(client_id: int, readonly: bool):
    from ib_insync import IB
    ib = IB()
    try:
        ib.RequestTimeout = ATTENTE_CONNEXION_S
        ib.connect(os.getenv("IBKR_HOST", "127.0.0.1"), int(os.getenv("IBKR_PORT", "4002")),
                   clientId=client_id, timeout=ATTENTE_REPONSE_S, readonly=readonly)
        ib.RequestTimeout = ATTENTE_REPONSE_S
        ib.reqPositions()
        ib.RequestTimeout = ATTENTE_REQUETES_S
        return ib
    except BaseException:
        ib.disconnect()
        raise


def connecter(client_id: int, *, readonly: bool = False,
              dire: Optional[Callable[[str], None]] = None,
              fenetre_s: float = FENETRE_S, pause_s: float = PAUSE_S,
              dormir: Callable[[float], None] = time.sleep,
              horloge: Callable[[], float] = time.monotonic):
    """Une connexion IBKR prête, positions reçues. `dire` publie une reprise réussie."""
    debut, essais = horloge(), 0
    while True:
        essais += 1
        try:
            ib = _essayer(client_id, readonly)
        except OSError as e:       # délai dépassé, refus ou coupure ; une erreur de code remonte
            ecoule = horloge() - debut
            if ecoule + pause_s > fenetre_s:
                print(f"IBKR injoignable après {essais} essais en {ecoule / 60:.0f} min : abandon.",
                      file=sys.stderr)
                raise
            print(f"IBKR ne répond pas ({type(e).__name__}), essai {essais} : nouvel essai "
                  f"dans {pause_s:.0f} s.", file=sys.stderr)
            dormir(pause_s)
            continue
        if essais > 1 and dire:
            dire(f"IBKR ne répondait pas : connecté au {essais}e essai, "
                 f"{(horloge() - debut) / 60:.0f} min après l'heure prévue.")
        return ib
