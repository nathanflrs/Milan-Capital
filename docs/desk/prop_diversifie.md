# Prop diversifié — beaucoup de petites positions, tous les indicateurs

*Protocole écrit le 2026-12-22, à la demande de Nathan : « qu'il diversifie un
maximum le capital et qu'il passe beaucoup d'ordres sur base de tous les
indicateurs ». Commité **avant** la mesure ; les résultats s'ajoutent dessous,
datés. Script : `scripts/test_prop_diversifie.py`.*

## 1. L'hypothèse

Chaque indicateur de l'écran du Prop Trader est trop faible seul (`docs/verdicts_agents.md`).
Combinés en un seul score, leurs erreurs se compensent en partie, et répartir le
capital sur 50 lignes efface le hasard propre à chaque titre. S'il existe un
avantage, c'est ici qu'il doit se voir.

**Ce que la diversification ne peut pas faire.** Elle réduit le bruit, elle ne
crée pas de gain : 50 positions sans avantage perdent les frais, régulièrement.

## 2. La règle, fixée avant la mesure

Le sens de chaque indicateur vient de la littérature, pas de nos données.

| Famille | Indicateurs (sens) | Raison |
|---|---|---|
| **Tendance** | rendement 63 j (+), écart MM50 (+), écart MM200 (+), distance au plus haut 52 s (+), ADX signé par l'écart à la MM50 (+) | Momentum (Jegadeesh-Titman 1993), plus haut annuel (George-Hwang 2004) |
| **Retour** | rendements 1 j, 5 j, 20 j (−), écart MM20 (−), RSI (−) | Retournement court (Jegadeesh 1990, Lehmann 1990) |
| **Risque et volume** | volatilité 20 j (−), volume relatif (+) | Volatilité basse (Ang et al. 2006), prime de volume (Gervais et al. 2001) |

| Élément | Règle |
|---|---|
| Univers | Membres du S&P 500 **à la date**, au moins 260 séances d'historique |
| Score | Rang de chaque indicateur dans la séance (0 à 1), moyenne par famille, puis moyenne des **trois familles à poids égal** |
| Portefeuille | **25 achats** (meilleurs scores), **25 ventes à découvert** (pires), 2 % chacun : 50 % acheté, 50 % vendu |
| Calendrier | Score à la clôture, exécution à **l'ouverture suivante**, renouvelé toutes les 5 séances ; résultat moyen des 5 jours de départ possibles |
| Frais | **5 points de base par côté**, plus 0,5 % par an d'emprunt sur les ventes ; sensibilité à 10 points de base |

## 3. La mesure

Rendement quotidien net du portefeuille, en % de la valeur liquidative ;
rendement annualisé, Sharpe, pire baisse, bêta au marché (moyenne des membres).
Intervalle à 95 % par bootstrap circulaire, blocs de 20 séances.

Périodes : **2010-2019**, **2020 → 13/08/2026**, et **14/08 → 21/12/2026**, que
personne n'a regardée pour concevoir quoi que ce soit (quatre mois : indicative).

## 4. Critères, écrits avant

- **RÉUSSI** : rendement net positif sur chacune des deux longues périodes **et**
  intervalle à 95 % des deux réunies strictement au-dessus de zéro. Le Prop
  passe alors à 50 positions.
- **ÉCHOUÉ** sinon. Aucun capital sur cette règle.

Chaque famille et chaque indicateur seuls sont publiés à titre d'information.
Un bon chiffre parmi quinze ne vaut pas preuve : il devient au mieux une
hypothèse à suivre vers l'avenir.

## 5. Limites connues

- Les deux longues périodes ont déjà servi à tester le momentum et le retour à
  la moyenne. Elles ne sont plus vierges.
- Il manque des sociétés sorties de l'indice, surtout rachetées. Une vente à
  découvert sur une société rachetée perd : leur absence flatte la jambe vendeuse.
- Exécuter à l'ouverture suppose d'obtenir le cours d'ouverture ; le système
  passe ses ordres à 9 h 45.
