# L'iron butterfly exact, rejoué sur de vrais prix d'options

*Protocole écrit le 2026-12-23, **avant** tout calcul de gain, et commité avant
que le script existe. Les résultats s'ajoutent en bas, sous une ligne datée ;
rien au-dessus ne bouge après coup. Suite de la relecture du même jour
(`volatilite_six_marches.md`, dernière partie).*

---

## 1. La question

> **Notre vendeur, tel qu'il est écrit dans `phase2_observation.md`, gagne-t-il de
> l'argent aux vrais prix des options, frais payés ?**

La phase 1-bis vendait au prix du VIX. Ici, chaque position est ouverte et fermée
aux prix d'achat et de vente réellement affichés.

## 2. Données

| Quoi | Source | Période |
|---|---|---|
| **A.** Chaînes SPY, un jour par semaine, prix d'achat et de vente | DoltHub `post-no-preference/options` (public) | février 2019 → décembre 2026 |
| **B.** Indice BFLY : iron butterfly mensuel sur le S&P 500, calculé par le CBOE | CBOE | juin 1986 → décembre 2026 |
| Cours SPY et S&P 500 dividendes réinvestis, VIX, taux 3 mois | Yahoo, FRED | mêmes dates |
| Contrôle : nos propres photos XSP | serveur | 22 octobre → 22 décembre 2026 |

SPY et XSP ont la même taille (S&P 500 ÷ 10) : les dollars par lot sont comparables.

## 3. Mécanique du rejeu A

Règles du vendeur, amendements compris. Ce qui diffère est imposé par les données.

| Élément | Règle du vendeur | Dans le rejeu |
|---|---|---|
| Ouverture | Une par semaine, 1 lot, premier jour de bourse, 10 h 30 | Une par semaine, 1 lot, le **vendredi à la clôture** (seul jour présent toute la période) |
| Échéance | Vendredi le plus proche de 30 jours, 25 à 35 | Identique (28 jours en pratique) |
| Centre | Prix d'exercice le plus proche du cours | Au cours lui-même |
| Ailes | ± 2,5 mouvements attendus | Identique |
| Sortie | À 7 jours ou moins | Le vendredi, à 7 jours |
| Couverture | MES entiers, dès que le livre dépasse 1 MES, deux fois par jour | Mêmes seuils, **une fois par jour**, à la clôture |

**Prix d'une option.** La base ne donne que 11 à 27 prix d'exercice par échéance.
La volatilité implicite est donc lue au milieu de chaque fourchette réelle, puis
interpolée entre deux prix d'exercice voisins (puts sous le cours, calls au-dessus),
en unités de mouvement attendu. Entre deux échéances, interpolation de la variance
totale. À 7 jours, la base n'a pas l'échéance : on prend le sourire de l'échéance la
plus proche (9 à 15 jours).

**Livre.** Valorisé chaque vendredi. Le résultat d'une semaine = variation de valeur
des options + couverture − frais.

**Frais.** Sur nos photos XSP, l'écart entre le milieu et le prix affiché vaut 1,1 %
du crédit en moyenne : payé à l'ouverture **et** à la fermeture. Plus 11 $ de
commissions par lot aller-retour, et 2 $ par MES traité.

**Taille.** Le Sharpe n'en dépend pas. Pour parler en % du fonds : celle de la
phase 1-bis, vega moyen du livre = 0,11 % du capital par point.

## 4. Critères

| | Critère | Sur |
|---|---|---|
| **C1** | Gain net moyen par semaine, intervalle à 95 % (bootstrap circulaire, blocs de 8 semaines) entièrement au-dessus de zéro | A |
| **C2** | Sharpe ≥ celui du S&P 500, mêmes semaines | A |
| **C3** | Alpha mensuel du BFLY contre le S&P 500 depuis mai 2007, au-dessus de zéro (valeur centrale) | B |

**Décision, fixée d'avance :**

- **Les trois passent** → l'armement peut être proposé à Nathan.
- **Gain net moyen ≤ 0, ou C2 échoue** → **on arrête ce vendeur**, simulation comprise.
- **Entre les deux** → pas prouvé : pas d'armement, il reste en simulation.

**Rapportés à côté, sans changer le verdict :** sans frais ; frais doublés ; sans
couverture ; tenu jusqu'à l'échéance (ne dépend d'aucune volatilité de sortie) ;
volatilité de sortie ± 1 point ; année par année ; BFLY avant et après 2007.

## 5. Contrôles

1. Sur les vendredis d'octobre à décembre 2026, le crédit du rejeu doit être à moins
   de 5 % de celui de nos photos XSP (médiane des écarts).
2. Avec des prix fabriqués à volatilité constante et un cours qui suit exactement
   cette volatilité, le gain moyen couvert, sans frais, doit être proche de zéro.

## 6. Limites connues, écrites avant

- **Moins de huit ans.** Assez pour contenir 2020, 2022 et avril 2025, pas pour
  prouver un petit avantage : c'est la raison du critère C3, sur données longues.
- Le BFLY n'est pas notre structure : mensuel, ailes à 5 %, gardé jusqu'à
  l'échéance, sans couverture.
- Quand la volatilité explose, les ailes sortent des prix cotés : la volatilité du
  dernier prix coté est prolongée. Le nombre de cas est rapporté.
- **Vu avant d'écrire :** la structure des deux bases, et les niveaux de départ et
  d'arrivée du BFLY (100 en juin 1986, 432 en décembre 2026). Aucun gain du rejeu A.

Script : `scripts/test_iron_butterfly_exact.py`.
