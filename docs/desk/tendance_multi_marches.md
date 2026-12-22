# Tendance multi-marchés — diversifier par marché, pas par action

*Protocole écrit le 2026-12-22, commité **avant** la mesure. Idée n°2 du registre
(`docs/desk/idees.md`). Script : `scripts/test_tendance_multi_marches.py`.*

## 1. L'hypothèse

Cinquante actions américaines montent et baissent ensemble. Un indice, une
obligation, l'or, le blé et le yen, beaucoup moins : c'est là que la
diversification fait son travail. Et une tendance installée sur un marché tend à
durer (Moskowitz, Ooi et Pedersen, 2012 ; Hurst, Ooi et Pedersen, 2017, sur plus
d'un siècle).

## 2. La règle, fixée avant la mesure

| Élément | Règle |
|---|---|
| Marchés (25) | **Indices** SPY QQQ IWM EFA EEM EWJ · **Taux** TLT IEF SHY · **Matières** GLD SLV PPLT USO UNG DBB DBA CORN SOYB WEAT · **Devises** FXE FXY FXB FXA FXC FXF. Ces ETF ne servent qu'à **mesurer** (cours gratuits, coût de portage compris) ; le compte ne peut pas les traiter, l'exécution se ferait en futures |
| Signal | Moyenne des signes du rendement à **1, 3 et 12 mois** (21, 63, 252 séances), net du taux sans risque : de −1 à +1. Fenêtres de Hurst, Ooi et Pedersen, aucun réglage |
| Taille | Signal ÷ volatilité 60 jours, puis tout le portefeuille ramené à **10 %** de volatilité prévue (covariances sur 126 séances) |
| Levier | **Aucun** : somme des expositions ≤ 100 % de la valeur liquidative (charte). Variante à 200 % publiée pour information |
| Calendrier | Signal à la clôture, exécution à la **clôture suivante**, renouvelé toutes les 5 séances ; moyenne des 5 jours de départ |
| Frais | **5 points de base** par côté ; sensibilité à 10 |
| Rendement | Net du taux sans risque (bons du Trésor à 3 mois) : c'est ce que rapporte un futur |

## 3. Critères, écrits avant

Dix-huit ans ne suffisent pas à prouver un Sharpe de 0,4 : l'erreur de mesure est
d'environ 0,24. D'où trois issues, et non deux.

- **RÉUSSI** : intervalle à 95 % de la période entière strictement au-dessus de
  zéro, et rendement positif sur chaque moitié (2008-2016, 2017-2026).
- **ENCOURAGEANT** : positif sur chaque moitié, Sharpe ≥ 0,3, corrélation au
  S&P 500 ≤ 0,2. Donne droit à une **simulation sans ordre**, pas à du capital.
- **ÉCHOUÉ** sinon.

Publié aussi : rendement pendant les fortes baisses du S&P 500 (2008, 2020, 2022,
automne 2026) et résultat par famille de marchés.

## 4. Limites connues

- Les ETF prélèvent 0,1 à 1 % de frais par an : cela pénalise les achats et
  flatte les ventes.
- Certains n'existent que depuis 2010 ou 2011 : le portefeuille compte moins de
  marchés au début.
- La liste des 25 marchés est faite en 2026, avec des ETF qui ont survécu.
