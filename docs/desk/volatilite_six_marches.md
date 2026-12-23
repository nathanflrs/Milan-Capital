# Vendre la volatilité sur six marchés au lieu d'un

*Protocole écrit le 2026-12-23, **avant** toute mesure de gain, et commité avant
que le script existe. Les résultats s'ajoutent en bas, sous une ligne datée ;
rien au-dessus de cette ligne ne bouge après coup. Cadre : `docs/charte.md` ;
fait suite à `docs/desk/phase1bis_vente_variance.md`.*

---

## 1. Pourquoi ce test

Le vendeur n'assure que le S&P 500. Les grands teneurs de marché d'options
assurent beaucoup de marchés à la fois : une perte sur l'un est payée par les
primes des autres. La question :

> **Répartir la même mise sur six marchés rapporte-t-il mieux, par unité de
> risque et frais payés, que de tout mettre sur le S&P 500 — ou est-ce que tout
> chute ensemble dans les krachs ?**

## 2. Les six marchés

| Marché | Volatilité annoncée (FRED) | Cours (Yahoo) | Début |
|---|---|---|---|
| S&P 500 | VIX | `^SP500TR` | 1990 |
| Nasdaq 100 | VXN | `^NDX` | février 2001 |
| Petites entreprises américaines | RVX | `^RUT` | janvier 2004 |
| Pétrole | OVX | `USO` | mai 2007 |
| Or | GVZ | `GLD` | juin 2008 |
| Pays émergents | VXEEM | `EEM` | mars 2011 |

Ce sont tous les marchés non redondants dont l'indice CBOE est gratuit et encore
publié. L'euro (EVZ) et la Chine (VXFXI) sont écartés : séries arrêtées en 2025
et 2022. Le Brésil (VXEWZ) est écarté : déjà contenu dans les pays émergents.

## 3. Mécanique

Celle de la phase 1-bis : swap de variance à **21 séances**, périodes qui ne se
chevauchent pas, **21 jours de départ** possibles, verdict sur le **départ
médian** (11e Sharpe sur 21), volatilité constatée comptée au plus à **2,5 fois**
la volatilité annoncée.

**Un seul changement, nécessaire.** Un point de volatilité ne pèse pas pareil sur
le pétrole (annoncé vers 40) et sur le S&P 500 (vers 17). Le gain est donc
rapporté à la volatilité vendue, pour que chaque marché risque la même chose :

    gain = (K² − RV²) / (2 K²)      avec K = volatilité annoncée − frais

La mise totale est constante, partagée à parts égales entre les marchés
disponibles le jour d'entrée. « S&P 500 seul » met toute la mise sur le S&P 500,
aux mêmes dates et avec la même formule.

### Frais

1 point pour le S&P 500 (décidé avec Nathan en phase 1-bis), plus l'écart
achat-vente supplémentaire de chaque marché, arrondi au demi-point. Écarts
relevés chez Yahoo le 2026-12-23 vers 20 h 24 UTC, options à moins de 2 % du cours et
à 21-45 jours :

| | SPY | QQQ | IWM | GLD | USO | EEM |
|---|---|---|---|---|---|---|
| Écart médian, en points de volatilité | 0,10 | 0,12 | 0,20 | 0,66 | 1,45 | 3,08 |
| **Frais retenus, en points** | **1,0** | **1,0** | **1,0** | **1,5** | **2,5** | **4,0** |

### Période et taille

- **Mesure principale : 10 mai 2007 → décembre 2026.** Elle commence au premier
  jour où un marché autre que les actions est disponible, et contient 2008.
- **Taille :** la plus grande mise pour laquelle les 21 départs gardent leur pire
  baisse au-dessus de −15 %. Calculée séparément pour les six marchés et pour le
  S&P 500 seul.

## 4. Critères

**A. Marché par marché** (toute l'histoire de chacun). Un nouveau marché passe si
son gain moyen net a un intervalle à **99 %** entièrement au-dessus de zéro
(bootstrap circulaire par blocs de 6 périodes ; 99 % et non 95 % parce qu'on
essaie cinq marchés) **et** si son gain moyen depuis 2015 est positif.

**B. Les six ensemble.** Les quatre critères de la phase 1-bis, plus celui qui
répond à la question :

| | Critère |
|---|---|
| **B1** | Sharpe ≥ celui du S&P 500 (l'indice) sur les mêmes périodes |
| **B2** | Alpha contre le S&P 500, intervalle à 95 % (Newey-West, 3 retards) au-dessus de zéro |
| **B3** | Bêta au S&P 500 < 0,3 à la taille de la charte |
| **B4** | Gain moyen depuis 2015 > 0 |
| **B5** | Sharpe des six − Sharpe du S&P 500 seul : intervalle à 95 % (bootstrap apparié, mêmes blocs) au-dessus de zéro |

**Décision, fixée d'avance :**

- **B1 à B5 passent** : on propose une phase de simulation sur les marchés qui
  passent A, à discuter au point d'étape d'avril 2027.
- **B1 à B4 passent, pas B5** : la prime existe, mais l'intérêt de la répartir
  n'est pas prouvé. On ne construit rien ; le vendeur reste sur le S&P 500.
- **B1, B2, B3 ou B4 échoue** : piste abandonnée.

Garder après coup « seulement les marchés qui ont gagné » n'est pas un résultat :
ce serait choisir les gagnants en connaissant la fin.

**Rapportés à côté, sans changer le verdict :** krachs nommés, corrélation des
gains entre marchés (toujours, et dans les pires périodes du S&P 500), période
commune aux six (depuis mars 2011), frais doublés, sans plafond, en retirant un
marché à la fois, et les **frais qui annulent le gain** de chaque marché.

## 5. Contrôles du moteur

1. Avec la formule et les dates de la phase 1-bis, le script doit retrouver son
   Sharpe de 0,86 et sa taille de 0,11 %.
2. Avec une volatilité vendue égale à la volatilité constatée, le gain doit être
   nul.

## 6. Limites connues, écrites avant

- **C'est une approximation flatteuse.** Un indice de type VIX contient les
  options lointaines, plus chères. Un iron butterfly vend surtout la volatilité
  au cours du marché, plus basse : le 2026-12-23, 12,7 pour SPY contre un VIX à
  17,4 la veille. D'où l'intérêt des « frais qui annulent le gain ».
- Le test suppose une **couverture en delta** que notre vendeur ne fait pas.
- Les pires baisses sont mesurées aux échéances, donc **sous-estimées**.
- Les écarts achat-vente sont ceux d'un jour calme ; dans un krach ils s'élargissent.
- Vu avant d'écrire : les séries de volatilité et de cours (dates, extrêmes,
  sauts), pas les gains.

Script : `scripts/test_volatilite_six_marches.py`.
