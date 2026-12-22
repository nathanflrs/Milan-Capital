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

---

## 5. Résultats — 2026-12-22 : **ÉCHOUÉ**

| Net du taux sans risque | Par an | Sharpe | Pire baisse | Corrélation S&P 500 |
|---|---|---|---|---|
| **La règle, 2008-2026** | **+0,6 %** [−1,3 ; +2,5] | **0,12** | −16 % | −0,36 |
| 2008-2016 | +1,2 % [−1,7 ; +4,4] | 0,22 | −9 % | −0,44 |
| 2017-2026 | 0,0 % [−2,3 ; +2,5] | 0,00 | −16 % | −0,25 |
| Sans frais | +1,7 % [−0,2 ; +3,7] | 0,36 | | |
| Levier permis 200 % | +1,2 % [−2,0 ; +4,5] | 0,15 | −26 % | −0,30 |
| S&P 500, même période | +10,8 % | 0,55 | −53 % | |

Le Sharpe de 0,12 est loin du seuil « encourageant » (0,3).

- **Les frais mangent les deux tiers du gain** : 1,1 point sur 1,7. Renouveler
  toutes les semaines fait tourner le portefeuille 21,6 fois par an.
- **Sans levier, le capital dort** : 35 % de l'exposition va aux obligations à
  deux ans (SHY), les moins volatiles. Le portefeuille n'atteint que 4,8 % de
  volatilité au lieu des 10 % visés.
- **Dans les krachs, elle a gagné quatre fois sur quatre** : 2008 +16,9 %, Covid
  +5,6 %, 2022 +9,4 %, automne 2026 +1,7 %. À lire avec prudence : ces dates sont
  choisies d'après les creux du S&P 500, ce qui flatte toute stratégie opposée.

**Le raisonnement qui s'est révélé faux** : la proposition du 22 décembre plaçait
ce moteur en premier, sur la foi d'études menées avec du levier et bien plus de
marchés. Sans levier et avec 25 marchés, l'avantage disparaît dans les frais.

**Contrôles du moteur** : signes au hasard ≈ 0 avant frais, signes du futur
+48 % par an, poids inchangés quand on efface les données postérieures.

**Ce qui reste ouvert** : les frais réels des futures sont plus bas que 5 pb et un
renouvellement mensuel tournerait moins. C'est une idée née **après** avoir vu le
résultat : elle ne peut se vérifier que sur l'avenir, pas sur ces données.
