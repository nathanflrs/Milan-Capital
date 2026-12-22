# La dérive après résultats — la règle du Prop, sur 16 ans

*Protocole écrit le 2026-12-22, commité **avant** la mesure, avec l'accord de
Nathan. Script : `scripts/test_derive_resultats.py`.*

## 1. La question

Le Prop Trader part d'une idée : une action qui réagit fortement à ses résultats,
sur un gros volume, continue dans le même sens quelques séances (Bernard et
Thomas, 1989). Le code présélectionne ces titres, Claude choisit parmi eux.

Cette règle a été choisie le premier jour, **jamais testée sur un grand nombre de
cas**. Depuis novembre, seule, elle rend −0,28 R sur 57 cas [−0,55 ; +0,02]. Est-ce
de la malchance, ou l'idée qui ne paie pas ?

## 2. Les données

| Élément | Source |
|---|---|
| Dates des résultats | Dépôts **8-K, rubrique 2.02** (« résultats d'exploitation ») à la SEC, horodatés à la seconde |
| Univers | Membres du S&P 500 **à la date** ; identifiants SEC lus dans les listes de l'époque |
| Cours | `logs/universe_oos_2010_2019`, `logs/universe_snapshot` ; filtre `src/data/quality.py` |

## 3. La règle, celle de `src/prop/trader.py`

| Élément | Règle |
|---|---|
| Séance de réaction | Dépôt après 16 h (New York) : la séance suivante. Sinon : le jour même |
| Candidat | Variation de **3 % ou plus**, volume d'au moins **1,5 fois** la moyenne des 20 séances précédentes |
| Choix du jour | Les **6** plus marquants (variation × volume relatif) |
| Entrée | À **l'ouverture du lendemain**, dans le sens de la réaction |
| Stop | Le plus bas du jour de réaction pour un achat, le plus haut pour une vente. Pas de trade si le stop est déjà franchi ou à plus de 15 % |
| Objectif | **2 fois le risque** |
| Sortie | Stop, objectif, ou clôture de la **20ᵉ séance**. Stop et objectif touchés le même jour : on compte le stop. Ouverture au-delà du stop : sortie à l'ouverture |
| Frais | **5 points de base par côté** ; sensibilité à 10 |

Une seule position par publication ; deux dépôts à moins de 5 séances comptent
pour un.

## 4. La mesure

**R net moyen par trade** : le gain divisé par le risque pris, frais déduits.
Intervalle à 95 % par bootstrap circulaire sur les séances, blocs de 20.

**Taux de base** : la même règle, mêmes actions, mêmes sens, mêmes distances de
stop, à des dates tirées au hasard loin de tout résultat. C'est ce que rapporte le
mécanisme seul, sans la publication.

Périodes : **2010-2019** et **2020 → 13/08/2026**.

## 5. Critères, écrits avant

- **RÉUSSI** : R net positif sur chacune des deux périodes, et intervalle des deux
  réunies strictement au-dessus de zéro. On écrit alors le protocole pour
  l'étendre à des entreprises plus petites.
- **ÉCHOUÉ** sinon. La règle seule n'est pas une source de gain : on n'élargit
  pas, et la place du Prop se rediscute.

## 6. Publié pour information, sans valeur de preuve

- Achats et ventes séparés ; année par année.
- La dérive nue, **sans stop ni objectif**, écart au marché, à 1, 5, 10 et 20
  séances : elle dit si c'est l'idée ou la façon de la trader qui échoue.
- Le portefeuille : 8 lignes de 8 % (règles actuelles, 1 % de risque), et 16 lignes
  de 4 % (0,5 % de risque), la diversification demandée par Nathan.
- 14 août → 21 décembre 2026 : période en partie déjà vue, donc hors verdict. Elle
  sert à vérifier que le test retrouve les candidats notés par le vrai Prop.

## 7. Limites connues

- Un 8-K peut être déposé après le communiqué. La vraie réaction est alors
  manquée : cela retire des cas, sans en inventer.
- Certains dépôts 2.02 sont des ventes mensuelles ou des avertissements.
- Entrer à l'ouverture est une approximation : le système passe ses ordres à
  9 h 45, avec une limite. Son taux d'annulation (11 sur 19) n'est pas reproduit.
- Il manque des sociétés rachetées ou disparues dans les cours.
- Le jugement de Claude n'est pas testé ici : on ne peut pas rejouer son choix sur
  des années qu'il a déjà lues.

---

**Amendement du 2026-12-22, avant toute mesure.** Quand l'ouverture tombe juste à
côté du stop, le risque est minuscule et le R explose : quelques trades peuvent
décider de la moyenne. On mesure donc aussi le **rendement net en % du montant
investi**, qui n'a pas ce défaut. **RÉUSSI** exige désormais que les **deux**
mesures remplissent la condition de la section 5. Le critère devient plus dur, pas
plus facile. Pour le taux de base, « loin de tout résultat » veut dire : aucune
séance de réaction dans les 10 séances qui précèdent et les 20 qui suivent.

---

## 8. Résultats — 2026-12-22 : **ÉCHOUÉ**

28 018 publications de membres de l'indice, **7 875 trades** en 16 ans.

| Par trade, frais déduits | 2010-2019 | 2020 → août 2026 | Les deux réunies |
|---|---|---|---|
| **Rendement net** | +0,19 % [+0,01 ; +0,38] | **−0,16 %** [−0,40 ; +0,08] | **+0,04 %** [−0,11 ; +0,18] |
| Taux de base (dates au hasard) | −0,17 % | −0,14 % | −0,16 % |
| Écart au taux de base | **+0,36 %** [+0,16 ; +0,57] | −0,03 % [−0,28 ; +0,23] | +0,19 % [+0,03 ; +0,36] |
| À 10 pb de frais | +0,09 % | −0,26 % | −0,06 % [−0,22 ; +0,09] |
| R net, stop à 0,5 % ou plus (voir plus bas) | +0,06 R [+0,02 ; +0,10] | −0,04 R [−0,08 ; +0,01] | +0,02 R [−0,01 ; +0,05] |

- **L'effet a existé, il a disparu.** Dans les années 2010, la règle battait
  nettement le hasard. Depuis 2020, plus rien : elle fait comme des dates tirées au
  sort.
- **Ce n'est pas la faute des stops.** Sans stop ni objectif, avant frais, la dérive
  à 10 séances est de +0,17 % puis +0,11 % : à peine plus que les 0,10 % de frais,
  et indiscernable de zéro depuis 2020.
- **Les achats ne gagnent que par le marché.** +0,51 % par achat puis +0,42 %, mais des
  achats au hasard sur les mêmes actions rapportaient déjà +0,34 % puis +0,19 % ;
  l'écart n'est significatif sur aucune des deux périodes. **Les ventes à découvert perdent** :
  −0,67 % [−1,11 ; −0,22] depuis 2020.

| Portefeuille, par an | Les deux réunies | 2020 → août 2026 | Pire baisse |
|---|---|---|---|
| 8 lignes de 8 % (règles actuelles) | −0,9 % [−4,1 ; +2,2] | −2,6 % | −35 % |
| 16 lignes de 4 % (plus diversifié) | 0,0 % [−2,2 ; +2,1] | −3,0 % | −27 % |

Diversifier davantage réduit la pire baisse. Cela ne crée pas de gain.

**Le raisonnement qui s'est révélé faux** : fonder le Prop sur un effet publié en
1989 sans vérifier qu'il existait encore. Il aurait fallu faire ce test le
22 octobre, avant le premier ordre.

**Contrôles.** Le test retrouve 39 des 44 titres notés par le vrai Prop en novembre
et décembre 2026, tous dans le même sens, et leur donne −0,37 R ; le bilan, avec les
prix de 9 h 45, donnait −0,28 R sur ses 57 cas. Les 8 cas calculés à la main sont exacts.

**La mesure en R de la section 4 est illisible sur 2020-2026** (−6,8 R en moyenne).
Deux trades de 2024 (CAH et WDC) ouvrent exactement sur leur stop et comptent pour
−14 500 R et −8 400 R. L'amendement l'avait prévu. Le tableau écarte les 3 % de trades
dont le stop est à moins de 0,5 % : ce filtre a été choisi **après** avoir vu le
problème, mais le verdict ne dépend pas de lui, puisque le rendement en % échoue seul.

## 9. Ce que cela change pour le Prop

1. **On n'élargit pas** à des entreprises plus petites : la condition n'est pas
   remplie.
2. **La règle ne justifie plus le pod.** S'il gagne, ce sera par le tri de Claude :
   +0,03 R sur les 21 titres choisis, −0,46 R sur les 36 refusés, écart +0,49 R
   [−0,10 ; +1,11]. Encourageant, pas prouvé.
3. **Pour trancher** : prouver un gain de 0,3 R demande environ 70 choix de Claude.
   Il y en a 21.
