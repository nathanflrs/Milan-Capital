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

---

## 7. Résultats — 2026-12-23

**Verdict : les trois critères échouent. Selon la règle de la section 4, ce vendeur
s'arrête, simulation comprise.** L'arrêt sur le serveur attend l'accord de Nathan.

407 semaines, du 8 février 2019 au 18 décembre 2026, 393 iron butterflies ouverts.

| | Demandé | Mesuré | |
|---|---|---|---|
| **C1** | gain net hebdomadaire, intervalle au-dessus de zéro | **−17 $** par semaine et par lot [−70 ; +35] | échoue |
| **C2** | Sharpe ≥ S&P 500 | **−0,22** contre 0,72 | échoue |
| **C3** | alpha du BFLY depuis mai 2007 > 0 | **−3,6 % par an** [−8,6 ; +1,3] | échoue |

En % du fonds : −0,6 % par an en plus du taux sans risque [−2,4 ; +1,0], alpha −1,0 %
[−2,7 ; +0,6], pire baisse −7,2 %, 56 % de semaines gagnantes.

**D'où vient la perte.** Par semaine et par lot : options +15 $, couverture +18 $,
frais −50 $. L'avantage brut existe peut-être (+33 $), il est plus petit que les frais.

| Année | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|---|
| % du fonds | −0,2 | −2,1 | +0,2 | −3,1 | +3,3 | −2,3 | +0,1 | −0,6 |

**Variantes, sans effet sur le verdict :**

| | Gain par an | IC 95 % | Sharpe |
|---|---|---|---|
| Sans aucun frais | +0,9 % | [−0,8 ; +2,5] | 0,34 |
| Frais doublés | −2,1 % | [−4,0 ; −0,5] | −0,78 |
| Sans couverture | −1,7 % | [−5,5 ; +1,5] | −0,30 |
| Tenu jusqu'à l'échéance | −0,1 % | [−2,0 ; +1,7] | −0,02 |
| Volatilité de sortie + 1 point | −1,4 % | [−3,1 ; +0,2] | −0,51 |
| Volatilité de sortie − 1 point | +0,1 % | [−1,7 ; +1,8] | 0,05 |

Aucune n'atteint le Sharpe du S&P 500, pas même celle qui ne paie aucun frais.

**BFLY du CBOE**, excès sur le taux sans risque :

| | Excès par an | Alpha par an | Sharpe | S&P 500 |
|---|---|---|---|---|
| 1990 → avril 2007 | +6,0 % | +5,6 % [+0,8 ; +10,4] | 0,60 | 0,56 |
| mai 2007 → 2026 | −3,0 % | −3,6 % [−8,6 ; +1,3] | −0,26 | 0,63 |
| 2010 → 2026 | −4,5 % | −4,9 % [−10,6 ; +0,7] | −0,39 | 0,88 |

### Contrôles

1. **Prix.** Nos photos ne vont jusqu'aux ailes que pour 3 vendredis : écart de crédit
   +2,4 %, −3,7 % et +0,1 %. C'est peu : la volatilité au cours a donc été comparée
   sur les 8 vendredis communs, écart médian −0,3 point, soit 1,8 %. Contrôle passé.
2. **Prix fabriqués.** 300 trajectoires : +1,8 $ par semaine, erreur type 1,6 $. Contrôle passé.
3. **Lecture directe, sans modèle.** 403 straddles lus dans la base et gardés jusqu'à
   l'échéance : prime moyenne 3,71 % du cours, mouvement moyen 3,65 %. L'écart, avant
   ailes et frais, ne se distingue pas de zéro : +0,14 % [−0,20 ; +0,46], perte plafonnée.

### Écarts au protocole, décidés avant de voir un gain

- 26 vendredis manquaient, 15 fériés et 11 absents de la base : remplacés par le
  dernier jour coté de la même semaine quand il existe (22 semaines récupérées).
- La colonne « avant 2007 » commence en 1990, début de la série du S&P 500 dividendes compris.

### Ce qui limite la conclusion

- **Une perte n'est pas prouvée** : l'intervalle contient zéro. Ce qui est établi,
  c'est l'absence de gain démontré, et un résultat nettement sous celui du S&P 500.
- Dans 45 ouvertures sur 393, une aile sort des prix cotés (34 en 2019 et 2020). Elles
  perdent plus que les autres. Vérification **ajoutée après coup** : sans elles, le
  gain net reste négatif (−4 $ par semaine) et le Sharpe à −0,01.
- La semaine du 6 novembre 2026 coûte 4 752 $ à elle seule : le S&P 500 a perdu 4,4 %
  le 5 novembre. Sans elle, le total reste négatif (−2 100 $).

### Le raisonnement qui s'est révélé faux

La phase 1-bis validait la vente de variance au prix « VIX − 1 », sur 1990-2026 d'un
bloc. Deux erreurs s'y cachaient : les options au cours, celles que vend un iron
butterfly, valent environ 17 % de moins que le VIX, et l'essentiel de l'avantage datait
d'avant 2007. Il fallait rejouer la structure exacte **avant** d'écrire le code du desk.

---

## 8. Décision — 2026-12-23

**Nathan décide l'arrêt du vendeur, simulation comprise.** Il est écrit dans le code
(`VENDEUR_ARRETE_LE`, `src/options/execution.py`) : aucun verrou de `.env` ne le lève.

Les séances de 10 h 30 et 15 h 30 continuent, pour un seul usage : relever la valeur du
fonds dans `logs/desk/seances.csv`, que lisent le Prop Trader (plus haut du fonds), le
Middle Office et la salle des marchés. Plus de photo de chaîne à la séance, plus de
relecture payante, plus d'ordre simulé. Le collecteur d'options de 15 h 45 continue.

Le vendeur n'a jamais ouvert de position réelle : il n'y avait rien à fermer.
