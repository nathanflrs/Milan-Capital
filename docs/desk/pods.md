# Les deux nouveaux pods : prop trader et acheteur de volatilité

*Écrit le 2026-10-23, à la décision du CIO (charte, amendement 1). Règles
fixées avant le code ; ce qui change ensuite change ici d'abord, daté.*

Les deux pods sont **armés en paper trading dès leur mise en service** : le
CIO a choisi d'apprendre en tradant plutôt que d'attendre trois mois. Leur
jugement se fait vers l'avenir, trade par trade, à partir du premier jour.

---

## 1. Le prop trader

Un agent Claude qui lit le marché américain chaque jour et décide de trades
sur les actions du S&P 500, à l'achat comme à la vente à découvert.

### Quand il travaille (heure de New York)

| Heure | Tâche |
|---|---|
| 9 h 45 | **Ouverture** : il lit le marché, propose ses trades, revoit ses positions. |
| 12 h 30 | **Suivi** : il revoit ses positions (sortir, déplacer un stop) et peut ouvrir si des places sont libres. |
| 16 h 10 | **Clôture** (code seul, sans Claude) : enregistre les stops et objectifs exécutés dans l'après-midi et le résultat du jour du pod. |

Les stops et les objectifs sont posés **chez IBKR** à l'entrée : ils protègent
la position en continu, entre deux passages, même si le serveur tombe.

### Ce qu'il voit (outils en lecture seule, chiffres calculés par le code)

- **L'écran du marché** : pour les 500 titres, rendements à 1, 5 et 20 jours,
  momentum à 3 mois, ADX, écart aux moyennes mobiles 50 et 200 jours, RSI,
  volatilité ; les titres qui sortent du lot ; la performance des secteurs.
- **La fiche d'un titre** : ses indicateurs, ses cours récents, ses prochains
  résultats et dividendes, les titres de presse qui le citent.
- **L'actualité** : les titres des sources du fonds, le briefing et les
  analyses du Research Analyst.
- **Son livre** : positions, résultat du jour, ses derniers trades et ce
  qu'ils ont donné, son carnet de leçons.

### Ce que le code vérifie avant tout ordre (budget du CIO)

| Règle | Seuil |
|---|---|
| Titres autorisés | Membres du S&P 500 du jour ; jamais un ETF (interdit au compte) |
| Positions ouvertes | 8 au plus |
| Taille d'une position | 8 % de la valeur liquidative au plus (**4 %** depuis l'amendement 2, plus bas) |
| Risque d'un trade | (entrée − stop) × quantité ≤ **1 %** de la valeur liquidative (**0,5 %** depuis l'amendement 2) |
| Stop | Obligatoire, du bon côté du prix, à moins de 15 % de l'entrée |
| Prix d'entrée | Ordre limite à moins de 1 % du dernier cours |
| Journée | Si le pod perd 2 % de la valeur liquidative dans la séance : plus d'ouverture jusqu'au lendemain (les sorties restent permises) |
| Limites du fonds | À −8 % : tailles divisées par deux ; à −15 % : aucune ouverture |

La **quantité** est calculée par le code : la plus petite de celle que permet
le risque de 1 % et de celle que permet la taille demandée par l'agent.

**Relecture.** Le Risk Manager relit le lot de trades proposés à chaque
passage et peut en freiner une partie. Sans avis valide : aucune ouverture
(les sorties restent permises). Un trade du lot qu'il ne mentionne pas est
freiné. Une alerte du Research Analyst ne freine **pas** le pod d'office,
comme elle le fait pour le vendeur : un jour de choc peut être une occasion
pour un trader directionnel. Le Risk Manager la voit et en juge.

**Modèle** (remplacé par l'amendement 1, plus bas). Le Prop Trader et sa relecture tournaient sur **Opus 5.5** : c'est
le seul membre qui décide des trades. Coût mesuré à la première répétition
(2026-10-23) : 1,56 $ pour le Prop Trader (6 tours, 6 recherches web) et
0,35 $ pour la relecture, soit près de 2 $ par passage avec ouvertures —
jusqu'à 80 $ par mois à deux passages par jour. Revu après la première
semaine.

**Ajustements.** Sortir est toujours permis. Déplacer le stop l'est tant que
le risque restant ne dépasse pas 1 % de la valeur liquidative ; l'objectif,
tant qu'il reste du bon côté du cours.

### Comment il sera jugé

Trade par trade, écrit par le code : résultat en dollars et en multiples du
risque pris (« R »), taux de réussite, résultat du pod jour par jour comparé
au S&P 500, frais. L'Audit le passe en revue chaque vendredi avec le reste de
l'équipe. Le CIO ajuste quand il le juge utile ; chaque ajustement est daté
ici.

**Limite connue, écrite avant :** dans la v1, le momentum, l'ADX et les
moyennes mobiles **seuls** n'avaient montré aucun avantage
(`docs/verdicts_agents.md`). Le pari du pod est que le raisonnement sur
l'actualité apporte ce que les indicateurs n'apportaient pas. C'est ce que la
mesure dira.

---

## 2. L'acheteur de volatilité

Il achète un straddle (un call et un put au même prix d'exercice) juste avant
les résultats d'une grande société, **seulement quand les options
sous-estiment le mouvement que cette société fait d'habitude ce jour-là**.

| Élément | Règle |
|---|---|
| Univers | Les 50 plus grandes sociétés du S&P 500 (volume échangé en dollars) |
| Déclencheur | Résultats publiés après la clôture du jour ou avant l'ouverture du lendemain |
| Mouvement prévu | Prix du straddle à la monnaie (milieu de fourchette, première échéance qui expire **après** le jour de réaction) ÷ cours |
| Mouvement habituel | Moyenne du mouvement absolu de l'action sur ses 8 derniers résultats (clôture avant → clôture après) |
| Achat | Si le mouvement prévu < **85 %** du mouvement habituel (au moins 4 résultats passés pour juger) |
| Taille | Prime ≤ **0,5 %** de la valeur liquidative par straddle ; **2 %** au total en cours |
| Entrée | Séance de 15 h 30 (New York), ordre combiné, paliers du milieu au prix affiché |
| Sortie | Séance de 10 h 30 du lendemain, quoi qu'il arrive |
| Perte maximale | La prime payée, connue à l'achat |
| Décision | Code seul, sans Claude ni relecture : la règle est entièrement écrite ici |

**Limite connue, écrite avant :** acheter de la volatilité perd en moyenne (la
phase 1-bis l'a montré du côté vendeur). La règle ne parie que sur les cas où
le marché paie le mouvement moins cher que d'habitude. Ce filtre n'a pas été
testé sur le passé ; il est mesuré vers l'avenir, résultat par résultat.

---

## 3. Le compte partagé

Les trois pods vivent dans le même compte paper. Chacun tient son registre
(`logs/desk/livre.json`, `logs/prop/livre.json`, `logs/acheteur/livre.json`) ;
le Middle Office les rapproche ensemble des positions du courtier. Le
résultat de chaque pod se calcule sur ses propres positions (charte,
amendement 1).

Verrous : `PROP_ENABLED` et `ACHETEUR_ENABLED` dans `/opt/milan/.env`, en plus
d'`EXECUTION_ENABLED`. Refermer l'un d'eux remet le pod en simulation.

---

## Amendement 1 — 2026-10-23, soir : le budget du CIO

*Décidé par Nathan après la première journée réelle : 8,18 $ dépensés en un
jour, dont 3,72 $ pour les deux passages du Prop Trader sur Opus. À ce rythme,
l'équipe aurait coûté environ 95 $ par mois. Le budget du CIO est de 15 à
20 £ par mois, **tout compris**.*

**Le principe : le code fait tout ce qu'il sait faire, gratuitement ; Claude
ne lit que ce qui demande un jugement, en un seul appel court.**

Ce qui remplace la section 1 là où elle diffère :

| | Avant | Maintenant |
|---|---|---|
| Qui cherche les idées | Claude, avec 11 outils, en 5 à 7 tours | **Le code** : les titres qui ont réagi fortement à leurs résultats les 2 derniers jours (cours ±3 % ou plus, volume 1,5 fois la normale ou plus), les plus marquants en tête, 6 au plus |
| Ce que Claude lit | Ce qu'il va chercher | **Un dossier préparé par le code** : le marché en bref, le briefing du Research Analyst, les positions ouvertes, et pour chaque candidat ses indicateurs, ses 10 dernières barres, son agenda et son cours actuel |
| Appels à Claude | 2 passages, plusieurs tours chacun | **1 appel, à 9 h 45**, avec 2 recherches web au plus |
| Modèle | Opus 5.5 | **Opus 5.5** pour le Prop Trader, seul membre qui décide des trades (choix du CIO, même soir) |
| Suivi de 12 h 30 | Claude | **Code seul** : rapprochement, résultat du jour, pause à −2 %. Les stops et objectifs sont chez IBKR |
| Relecture du lot | Risk Manager sur Opus, avec outils | **Risk Manager sur Sonnet, dossier fourni, un appel** |

L'idée de trading ne change pas : c'est celle que le Prop Trader a choisie
seul le premier jour (LMT), la **dérive après résultats** — une action qui
réagit fortement à ses résultats a tendance à poursuivre dans le même sens
quelques séances. Claude juge chaque candidat (le catalyseur est-il solide ?
le mouvement déjà épuisé ?) au lieu de tout chercher lui-même. Le budget de
risque (8 positions, 8 %, 1 %, −2 %) et la relecture sont inchangés.

**Le plafond, codé dans le socle de l'équipe** (`src/equipe/socle.py`) :
aucun appel à Claude, pour aucun membre, si la dépense du mois atteint
**20 $** (≈ 15,5 £), ou si celle du jour atteint **2 $**. Un appel refusé vaut
un échec : pas d'avis du Risk Manager = pas d'ouverture, pas de plan du Prop
Trader = pas de trade. Rien ne peut dépasser le budget, même par erreur.

Coûts mesurés le 2026-10-23, sur un passage complet en simulation : Prop
Trader sur Sonnet 0,075 $, relecture sur Sonnet 0,049 $. Le même passage, aux
tarifs d'Opus 5.5 (4 $ / 20 $ par million de jetons, contre 5 $ / 25 $ pour
Opus 5, 4.8, 4.7 et 4.6), vaut ≈ 0,15 $ : c'est la méthode à plusieurs tours,
pas le modèle, qui coûtait cher. Le CIO garde donc Opus 5.5 pour le Prop
Trader, Sonnet pour sa relecture.

**Le budget est un maximum, pas une cible : 20 $ par mois, jamais plus.** Une
notification part sur le téléphone du CIO dès que le mois atteint 15 $.

**Budget prévu par mois** (21 jours de bourse, à vérifier sur la semaine) :

| Membre | Modèle | Prévu |
|---|---|---|
| Research Analyst, briefing | Sonnet | ≈ 4,5 $ |
| Research Analyst, veille (tri) et analyses | Haiku, Sonnet | ≈ 3 $ |
| Middle Office, rapport | Sonnet | ≈ 2 $ |
| Audit | Sonnet | ≈ 2,5 $ |
| Risk Manager, vendeur (≈ 1 fois par semaine) | Opus | ≈ 1,5 $ |
| Prop Trader (Opus) + sa relecture (Sonnet) | Opus, Sonnet | ≈ 4 à 5 $ |
| **Total** | | **≈ 16 à 17 $ (≈ 13 £)**, plafond strict 20 $ |

**Mesure de l'avantage de Claude.** Le code note aussi ce que la règle
seule aurait fait : acheter (ou vendre) chaque candidat au même budget. Au
point d'étape, on saura si le jugement de Claude ajoute quelque chose à la
règle gratuite. S'il n'ajoute rien, le pod passe en code seul.

---

## Amendement 2 — 2026-12-22 : le Prop Trader à demi-taille, jusqu'à 70 choix

*Décidé par Nathan le 2026-12-22, après le test de la règle de départ sur 16 ans
(`docs/desk/derive_apres_resultats.md`).*

**Pourquoi.** Suivre seule la réaction aux résultats ne rapporte rien :
+0,04 % par trade, frais déduits [−0,11 ; +0,18], et −0,16 % depuis 2020. Ce qui
reste à juger est le tri de Claude : +0,03 R sur les 21 titres choisis, −0,46 R sur
les 36 refusés, écart pas encore prouvé [−0,10 ; +1,11].

| | Avant | Maintenant |
|---|---|---|
| Taille d'une position | 8 % de la valeur liquidative | **4 %** |
| Risque d'un trade, et d'un stop déplacé | 1 % | **0,5 %** |
| Positions, pause à −2 %, stop à moins de 15 %, limites du fonds | | Inchangés |

Le résultat se mesure en R, donc la demi-taille apprend autant. Les positions déjà
ouvertes gardent leur quantité.

**Le critère, écrit avant.** Au 70ᵉ titre choisi par Claude dans
`logs/prop/regle_seule.csv` (21 au 2026-12-22), avec la mesure du bilan du
22 décembre (mêmes prix d'entrée, stops et objectifs pour les choisis et les
refusés, frais déduits, intervalle à 95 % regroupé par titre) :

- **Le tri fait ses preuves** si les choisis gagnent en moyenne, si l'écart avec
  les refusés a un intervalle strictement au-dessus de zéro, et si cet écart est
  positif sur les seuls choix postérieurs au 22 décembre. Le CIO peut alors
  rétablir la taille.
- **Sinon, le pod s'arrête.**

Pas de conclusion avant, dans un sens ou dans l'autre. Limite connue : Claude lit ce
document à chaque passage ; ses choix à partir du 23 décembre sont faits en
connaissant ce résultat.
