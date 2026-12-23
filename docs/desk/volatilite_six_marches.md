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

---

## Résultats — mesurés le 2026-12-23

**Verdict : échec. B1, B2, B4 et B5 échouent ; seul B3 passe. Piste abandonnée,
comme décidé d'avance.** Répartir la vente de volatilité sur six marchés fait
moins bien que le S&P 500 seul, aux 21 jours de départ sur 21.

*Contrôles du moteur : Sharpe de la phase 1-bis retrouvé (0,865 pour 0,86), taille
retrouvée (0,11 %), gain nul à volatilités égales. Un second calcul, écrit
séparément sans code commun pour les périodes, donne les mêmes Sharpe à la
quatrième décimale. Données jusqu'au 21 décembre 2026.*

### Les six ensemble, mai 2007 → décembre 2026

| Frais déduits, départ médian | Six marchés | S&P 500 seul |
|---|---|---|
| Sharpe | **0,14** | 0,45 |
| Sharpe de l'indice S&P 500, mêmes périodes | 0,58 | 0,59 |
| Gain au-dessus du taux sans risque, à −15 % de pire baisse | +0,6 %/an | +2,3 %/an |
| Alpha | [−3,0 ; +1,1] %/an | [−1,8 ; +3,0] %/an |
| Bêta | 0,15 | 0,18 |
| Depuis 2015 | −0,2 %/an | +2,3 %/an |
| Pire période | −11,3 % (mars 2020) | −9,3 % (mars 2020) |

| Critère | Résultat | Départs qui passent |
|---|---|---|
| B1 — Sharpe ≥ indice | ❌ 0,14 < 0,58 | 0 / 21 |
| B2 — alpha au-dessus de zéro | ❌ | 0 / 21 |
| B3 — bêta < 0,3 | ✅ 0,15 | 21 / 21 |
| B4 — gain depuis 2015 | ❌ −0,2 %/an | 9 / 21 |
| B5 — mieux que le S&P 500 seul | ❌ écart −0,28 [−0,60 ; −0,03] | 0 / 21 |

### Marché par marché, toute l'histoire de chacun

| | Gain moyen par période, en % de la mise [99 %] | Depuis 2015 | Frais comptés | Frais qui annulent le gain | A |
|---|---|---|---|---|---|
| S&P 500 | +10,6 [+5,4 ; +15,2] | +7,6 | 1,0 | 2,9 | référence |
| Petites US | +5,8 [−1,3 ; +11,0] | +6,0 | 1,0 | 2,3 | ❌ |
| Nasdaq 100 | +4,3 [−2,1 ; +9,9] | +0,4 | 1,0 | 1,9 | ❌ |
| Pétrole | +3,5 [−2,7 ; +8,6] | +1,8 | 2,5 | 3,6 | ❌ |
| Or | −0,4 [−9,2 ; +6,8] | −2,2 | 1,5 | 1,5 | ❌ |
| Émergents | −12,2 [−24,3 ; −2,9] | −16,0 | 4,0 | 2,3 | ❌ |

Aucun nouveau marché ne passe.

### Pourquoi

1. **Les frais mangent la diversification.** Sharpe des six contre S&P 500 seul :
   1,04 contre 0,89 sans frais ; 0,52 contre 0,45 à 1 point partout ; 0,14 contre
   0,45 aux frais réels ; −0,82 contre 0,01 à frais doublés. (Sans frais et à
   1 point partout : hors protocole.) L'avantage existe pour celui qui **encaisse**
   l'écart achat-vente, pas pour celui qui le paie.
2. **Six marchés ne font que 1,4 pari indépendant.** Corrélation des gains avec le
   S&P 500 : Nasdaq 0,95, petites US 0,88, émergents 0,81, pétrole 0,58, or 0,36.
   Dans les 10 % pires périodes du S&P 500, tous perdent en moyenne.
3. **Le pire krach touche tout.** La répartition amortit 5 épisodes sur 7 (2008 :
   −8,0 % contre −11,9 %), mais aggrave mars 2020 (−10,9 % contre −8,9 %) : les six
   perdent ensemble.

Le résultat ne tient pas à un marché : en retirer n'importe lequel laisse les
autres sous le S&P 500 seul (0,34 au mieux, sans les émergents, contre 0,45).
Sur la période commune aux six : 0,07 contre 0,53. Sans plafond : 0,02 contre 0,29.

### Une erreur dans le protocole

La section 6 dit que notre vendeur ne fait pas de couverture en delta. C'est faux :
il est prévu qu'il se couvre en futures MES deux fois par jour
(`phase2_observation.md`, section 2). Cela ne touche aucun chiffre.

### Hors protocole — ce que la mesure révèle sur le vendeur S&P 500

*Ajouté après la mesure. Script : `scripts/relecture_vendeur_sp500.py`. Taille de
la phase 1-bis, 0,11 % du capital par point.*

| Prix vendu | 1990 → mai 2007 | mai 2007 → fin |
|---|---|---|
| VIX − 1 point (phase 1-bis) | +3,7 %/an, alpha [+2,6 ; +4,0] | +1,7 %/an, alpha **[−2,0 ; +2,1]** |
| Options au cours du marché (VXO corrigé − 0,2 pt, fin en 2021) | +2,4 %/an, alpha [+1,3 ; +2,8] | **−1,6 %/an**, alpha [−5,9 ; −1,4] |
| Options au cours du marché (0,80 × VIX, relevé XSP) | +0,5 %/an, alpha [−0,9 ; +1,0] | **−2,2 %/an**, alpha [−5,9 ; −1,4] |

1. **Le succès de la phase 1-bis vient d'avant 2007.** Depuis, le Sharpe (0,41)
   est sous celui de l'indice (0,59) aux 21 départs, et l'alpha est nul. Même
   constat depuis 2010, donc sans la crise de 2008 (0,63 contre 0,88).
2. **Le prix supposé n'est pas celui qu'on vend.** Sur nos 40 photos XSP, les
   options au cours du marché s'échangent 4,2 points sous le VIX en moyenne. Le
   gain du S&P 500 s'annule à 2,9 points de frais sur toute l'histoire.
3. **Conséquence pour la phase 2.** Son critère F4 compare le vendeur au VIX avec
   1,5 point de tolérance : il échouerait par construction.

**Ce que cela ne prouve pas :** l'iron butterfly exact (échelle hebdomadaire,
ailes, sortie à 7 jours, couverture MES) n'a toujours pas été rejoué sur une
longue période. Le VXO porte sur le S&P 100, et sa correction en jours
calendaires est une convention. Mais la preuve sur laquelle reposait l'armement
ne tient plus.
