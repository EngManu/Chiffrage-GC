# Agent économiste TCE — fiche de spécification technique

**Version** : 0.4 (prototype exécutable) — **Date** : 13/12/2026
**Objet** : spécifier, réaliser et recetter un agent IA qui produit un chiffrage
tous corps d'état à partir d'un DCE, sans jamais fixer le prix de vente final.
**Suite de** : fil « Estimation ou le chiffrage GC TCE » (pipeline en 5 étapes,
cas des 30 logements en Île-de-France + bâtiment process chauffage urbain / ECS).

---

## 1. Résumé exécutif

Le chiffrage TCE est le terrain le plus mûr pour un agent : la chaîne de travail est
déjà codifiée (CCTP → ouvrages élémentaires → métré → prix unitaires → DPGF →
contrôles). L'agent ne remplace pas l'économiste, il **industrialise les trois
tâches qui consomment le plus de temps et qui produisent le plus d'erreurs** :

1. l'extraction exhaustive des ouvrages du CCTP (pour ne rien oublier) ;
2. le métré répétitif et sa traçabilité ;
3. le contrôle de cohérence (ratios, interfaces entre lots, oublis).

Trois décisions structurent la conception :

| Décision | Conséquence |
| :-- | :-- |
| **Le LLM ne lit que le texte**, il ne calcule ni ne prix rien | le métré, le chiffrage et les contrôles restent déterministes et auditables |
| **Abstention explicite** plutôt qu'estimation plausible | une ligne non chiffrable sort « à valider » avec sa fourchette, jamais avec un prix inventé |
| **Prix de vente jamais décidé par l'agent** | frais généraux et marge sont des paramètres d'entreprise, soumis à validation humaine |

État livré : prototype fonctionnel qui traite le dossier d'exemple complet
(2 bâtiments, 14 lots, 57 ouvrages) en **moins d'une seconde**, produit 8 livrables et
remonte **19 points** dont les 6 signalements caractéristiques du cas d'origine.

**Résultat de l'exécution de référence** (phase DCE, prix au 13/12/2026) :

| Indicateur | Valeur |
| :-- | --: |
| Ouvrages extraits du CCTP | 57 |
| Quantités métrées | 57 / 57 |
| Lignes chiffrées | 55 / 57 |
| Total HT des lignes chiffrées | 3 352 215 € |
| Ratio | 1 368 €/m² de plancher (fourchette de référence 1 000 – 2 600) |
| Incertitude de phase DCE | ± 5 % (3 184 604 € – 3 519 826 €) |
| Part des lots techniques | 25,6 % (plage attendue 25 – 40 %) |
| Points remontés | 0 bloquant, 8 majeurs, 1 mineur, 10 informations |

**Ajout v0.2 — le classeur devient le livrable principal.** Le résultat est écrit dans un
classeur à sept feuilles où la DPGF n'est plus une photo mais un **modèle** : chaque
quantité est la somme des lignes de la feuille `Metre` (`SUMIFS`), chaque prix unitaire
vient de la feuille `Ressources` (`INDEX/MATCH`), et toute cellule qui résulte d'une
opération contient une formule (quantité × P.U., sous-totaux, totaux, FG/marge, TVA,
ratios). L'économiste peut donc corriger une dimension ou un prix et voir la DPGF se
recalculer, sans jamais toucher au total à la main.

Le classeur est vérifié par recalcul indépendant (`formulas`) et confronté, sur un
**dossier réel**, au corrigé du dossier pédagogique Éduscol de la crèche d'Arcis-sur-Aube
(lot 02, façades) : **8 quantités sur 8 conformes au centime**, 2 lignes signalées comme
non quantifiées par le dossier plutôt que comblées.

---

## 2. Cadrage métier

### 2.1 La chaîne de travail de référence

Le fil d'origine la décrit en cinq étapes ; la spécification les reprend sans les
modifier, et ajoute l'étape d'ingestion et le bouclage de validation humaine.

| Étape du fil | Traduction dans l'agent | Module |
| :-- | :-- | :-- |
| 1. Ingestion et décomposition | CCTP → ouvrages élémentaires (lot, référence, désignation, unité, règle de mesurage) | `decompose.py` |
| 2. Métré | relevés de plans → quantités, déduction des ouvertures, taux de perte | `metre.py` |
| 3. Chiffrage | déboursé sec documenté → prix unitaire, coefficients FG/marge | `pricing.py` |
| 4. Contrôle de cohérence | ratios par lot, interfaces entre lots, oublis, doublons, dimensionnement | `controls.py` |
| 5. Livrable | DPGF chiffrée + note d'hypothèses + lignes à faible confiance | `deliverables.py` |
| 6. Validation humaine | prix de vente, lignes à valider, arbitrages d'interface | hors agent (workflow) |

### 2.2 Objectif donné à l'agent

> « À partir du DCE (plans, CCTP, DPGF vierge), produis une DPGF chiffrée tous corps
> d'état, avec une note d'hypothèses et la liste des points à valider. Tu ne fixes
> jamais le prix de vente final. »

### 2.3 Périmètre

**Dans le périmètre**

- lecture de CCTP par lot, sur un ou plusieurs bâtiments ;
- métré à partir d'un quantitatif de plans (relevés) et de règles de mesurage déclarées ;
- chiffrage au déboursé sec documenté, puis proposition de prix de vente paramétrée ;
- contrôles de cohérence et signalement des trous de chiffrage ;
- production de la DPGF (Excel + CSV), note d'hypothèses, points à valider, journal auditable.

**Hors périmètre (v0.1)**

- lecture directe de plans PDF/IFC : l'agent consomme un quantitatif de plans
  (`plans_releves.csv`), produit en amont par un outil de métré/IA ou par saisie ;
- fixation du prix de vente, stratégie commerciale, remise ;
- analyse des offres des entreprises et jugement de recevabilité ;
- vérification réglementaire (RE2020, accessibilité, incendie, thermique) ;
- consultation fournisseurs et négociation.

### 2.4 Utilisateurs et décisions protégées

| Rôle | Ce qu'il fait | Ce qu'il ne délègue pas |
| :-- | :-- | :-- |
| Économiste de la construction | contrôle les lignes à valider, arbitre les interfaces | le prix de vente, les hypothèses structurantes |
| Chef de projet / MOE | lit la synthèse et les alertes | la validation du total |
| Direction / commerce | applique sa politique de marge | — |

---

## 3. Architecture

### 3.1 Vue d'ensemble

```
   DCE                      ┌──────────────────────────────────────────────┐
   ├ CCTP (md/txt)  ───────▶│ 0. INGESTION                                 │
   ├ DPGF vierge    ───────▶│    normalisation, contrôle de présence        │
   └ relevés plans  ───────▶└───────────────┬──────────────────────────────┘
                                            ▼
                            ┌──────────────────────────────────────────────┐
   bibliothèque de prix ───▶│ 1. DÉCOMPOSITION DU CCTP                     │
   (déboursé sec sourcé)    │    LLM (lecture) ou parseur déterministe      │
                            │    rapprochement ouvrage ↔ ligne de prix      │
                            └───────────────┬──────────────────────────────┘
                                            ▼
                            ┌──────────────────────────────────────────────┐
                            │ 2. MÉTRÉ — moteur de métreurs                │
                            │    quantité + trace vers l'élément de plan    │
                            └───────────────┬──────────────────────────────┘
                                            ▼
                            ┌──────────────────────────────────────────────┐
                            │ 3. CHIFFRAGE                                 │
                            │    DS × (1+FG) × (1+marge) — jamais final     │
                            └───────────────┬──────────────────────────────┘
                                            ▼
                            ┌──────────────────────────────────────────────┐
                            │ 4. CONTRÔLES C01 → C17                       │
                            │    ratios, interfaces, oublis, doublons       │
                            └───────────────┬──────────────────────────────┘
                                            ▼
                            ┌──────────────────────────────────────────────┐
                            │ 5. LIVRABLES                                 │
                            │    DPGF xlsx/csv, note, points à valider,     │
                            │    traçabilité, journal, rapport HTML         │
                            └──────────────────────────────────────────────┘
                                            ▼
                                   validation humaine
```

Schéma vectoriel : `docs/schema_pipeline.svg`.

### 3.2 Choix techniques

| Sujet | Choix v0.1 | Justification |
| :-- | :-- | :-- |
| Langage | Python ≥ 3.10, bibliothèque standard + `openpyxl` | lisible par un économiste, déployable partout, aucune dépendance lourde |
| LLM | optionnel, HTTP `/chat/completions` (OpenAI, Mistral, vLLM, Ollama) | pas d'enfermement fournisseur, fonctionne en souveraineté/on-premise |
| Repli sans LLM | parseur déterministe + rapprochement lexical | l'agent doit tourner en CI, en démonstration et en cas d'API indisponible |
| Sorties | XLSX (metier), CSV (import), Markdown (lecture), JSON (audit) | un livrable par usage, pas de format propriétaire |
| Déterminisme | métré, prix et contrôles sans aléa, `temperature=0` pour le LLM | recette reproductible, écart explicable |

### 3.3 Ce que fait le LLM, et ce qu'il ne fait pas

| Tâche | LLM ? | Pourquoi |
| :-- | :-- | :-- |
| Lire un CCTP rédigé librement, repérer les ouvrages élémentaires, déduire l'unité | **oui** | c'est un problème de compréhension du langage |
| Comprendre une demande en français courant (« peinture des murs et plafonds, ouvertures déduites, par pièce ») | **oui** | idem |
| Calculer une surface, déduire des ouvertures, appliquer un taux de perte | non | arithmétique traçable, refaisable à la main |
| Choisir un prix unitaire | non | le prix vient d'une ligne de bibliothèque ou d'un devis, point |
| Fixer les frais généraux et la marge | non | décision d'entreprise |
| Décider qu'une interface entre lots est bien couverte | non | l'agent signale, l'économiste tranche |

Le prompt de lecture est isolé dans `llm.py`, impose une sortie JSON et interdit
explicitement d'inventer quantités et prix. Si le LLM échoue (3 tentatives), le
pipeline bascule sur le parseur déterministe et le journal le mentionne : **une panne
d'API ne bloque pas la production du livrable**.

---

## 4. Contrats de données

### 4.1 Ouvrage élémentaire (`Ouvrage`)

| Champ | Type | Rôle |
| :-- | :-- | :-- |
| `id`, `batiment`, `lot`, `ref_cctp` | texte | identité stable, réutilisée dans tous les livrables |
| `designation`, `unite`, `mode_mesurage`, `source_cctp` | texte | ce qui est prescrit, et où cela a été lu |
| `code_lib`, `libelle_lib`, `score_rapprochement` | texte / réel | ligne de bibliothèque retenue et confiance du rapprochement |
| `metreur`, `taux_perte_pct` | texte / réel | règle de métré appliquée |
| `quantite`, `origine_quantite`, `trace_metre` | réel / texte | quantité, son origine (`metre_plan`, `projet`, `forfait`, `hypothese`) et sa trace |
| `debourse_sec`, `prix_vente_propose`, `montant` | réels | chiffrage, `None` si non chiffrable |
| `source_prix`, `fourchette` | texte | provenance du prix ou fourchette connue |
| `statut` | énum | `chiffre`, `chiffre_a_verifier`, `a_valider`, `non_metree` |
| `confiance` | 0–1 | combinaison du rapprochement, de l'origine de la quantité et des alertes |
| `alertes` | liste | anomalies attachées à la ligne |

### 4.2 Bibliothèque de prix (`bibliotheque_prix.csv`)

Colonnes : `code_ouvrage` ; `designation` ; `aliases` ; `lot` ; `unite` ;
`fournitures_eur` ; `main_oeuvre_eur` ; `materiel_eur` ; `code_metreur` ;
`taux_perte_pct` ; `source` ; `date_maj`.

Règles :

- **un prix sans `source` et sans `date_maj` est refusé** (contrôle à l'ingestion) ;
- si fournitures ou main d'œuvre est vide, l'ouvrage n'a **pas** de prix : la ligne
  sort « à valider » avec la fourchette reportée dans `source` ;
- la bibliothèque est versionnée : la date de mise à jour conditionne l'actualisation.

### 4.3 Relevés de plans (`plans_releves.csv`)

Une ligne = un élément graphique. Colonnes : `batiment`, `element_id`, `niveau`,
`categorie`, `designation`, `surface_m2`, `lineaire_ml`, `hauteur_m`, `nb_unites`,
`nb_ouvertures`, `surface_ouvertures_m2`.

L'`element_id` est la clé de la **traçabilité inverse** : toute quantité produite
renvoie aux identifiants qui l'ont produite.

### 4.4 Alerte (`Alerte`)

`code` (stable, `C01`…`C17`), `gravite` (`bloquant`, `majeur`, `mineur`,
`information`), `message`, `cible` (ouvrage, lot, projet), `detail` (action attendue).

### 4.5 Projet (`projet.json`)

Bâtiments (surface de plancher, surface habitable, nombre de logements), coefficients
(FG, marge, TVA), hypothèses (déduction des ouvertures, pertes, litres ECS par
logement, plage des lots techniques, seuil de confiance), barème d'incertitude par
phase (APS 15 %, APD 10 %, DCE 5 %).

---

## 5. Étape 2 — moteur de métré

### 5.1 Principe

Chaque ouvrage porte un **code métreur** issu de la bibliothèque. Un métreur est une
fonction déterministe `(relevés, contexte) → (quantité, origine, trace, avertissements)`.
Le taux de perte est appliqué après coup et tracé.

### 5.2 Catalogue livré (v0.1)

| Famille | Codes métreur |
| :-- | :-- |
| Terrassement / VRD | `DECAPAGE_M2`, `FOUILLE_ML`, `RESEAU_VRD_ML`, `VOIRIE_M2`, `BORDURE_ML`, `ESPACE_VERT_M2`, `BRANCHEMENT_ENS` |
| Structure | `BETON_ML`, `VOILE_M2`, `PLANCHER_M2`, `POTEAU_U`, `ESCALIER_U`, `CHARPENTE_M2`, `COUVERTURE_M2`, `ZINGUERIE_ML`, `CHARPENTE_METAL_T` |
| Enveloppe | `ITE_M2`, `BARDAGE_M2`, `APPUI_ML`, `MENUISERIE_EXT_U`, `PF_COULISSANT_U`, `OCCULTATION_U` |
| Second œuvre | `CLOISON_M2`, `DOUBLAGE_M2`, `PLAFOND_M2`, `GAINE_ML`, `PORTE_INT_U`, `PORTE_PALIERE_U`, `PLACARD_U`, `CHAPE_M2`, `SOL_SOUPLE_M2`, `CARRELAGE_M2`, `PEINTURE_M2` |
| Plomberie | `RESEAU_ML`, `EVAC_ML`, `APPAREIL_SANITAIRE_U`, `COLONNE_ML`, `ROBINETTERIE_U` |
| CVC / process | `SOUS_STATION_ENS`, `RADIATEUR_U`, `VMC_ENS`, `BOUCLAGE_ML`, `RESEAU_CHAUFF_ML`, `GTB_ENS`, `SOUS_STATION_CU_ENS`, `DROITS_RACCORDEMENT_ENS`, `BALLON_ECS_U`, `RECH_ECS_ENS` |
| Électricité | `TGBT_U`, `TABLEAU_DIV_U`, `POINT_ELEC_U`, `COLONNE_ELEC_ML`, `ELEC_COMMUNS_ENS`, `VDI_ENS` |
| Ascenseurs | `ASCENSEUR_U`, `GAINE_MACHINERIE_ENS` |

### 5.3 Règles de mesurage modélisées

- **Déduction des ouvertures** selon le seuil propre à l'ouvrage : 0,5 m² (ITE),
  1 m² (cloisons, peintures), 2 m² (voiles en coffrage élévation) ;
- **linéaire × hauteur** pour les surfaces verticales, avec déduction des baies ;
- **taux de perte et chutes** par famille : 0 % (ouvrages au forfait), 3 % (zinguerie,
  colonnes), 5 % (plâtrerie, matériaux secs), 10 % (ITE, bardage, sols souples, carrelage) ;
- **forfaits** (`ens`) : quantité = 1 par bâtiment, signalée comme non mesurable et
  vérifiable sur plan par l'économiste ;
- **quantités « origine projet »** : déduites du programme (nombre de logements), et
  signalées comme telles — elles ne proviennent pas des plans ;
- **hypothèses de dimensionnement** : le stockage ECS est calculé à
  `nombre de logements × 50 l` lorsque le CCTP ne prescrit pas de volume, et signalé.

Exemple de trace produite (ligne 6.1, cloisons) :

```
A-CLO-RDC : 144,00 ml x H 2,50 m = 360,00 m2
A-CLO-R+1 : 600,00 ml x H 2,50 m = 1 500,00 m2
A-CLO-R+2 : 600,00 ml x H 2,50 m = 1 500,00 m2
déduction des ouvertures : -816,00 m2
surface nette : 2 544,00 m2
taux de perte et chutes 5 % : +127,20 -> 2 671,20 m2
```

### 5.4 Extension

Ajouter un métreur = ajouter une fonction, l'enregistrer dans `METREURS` et dans
`METREUR_CATEGORIES`, renseigner son code dans la bibliothèque. Aucune autre partie du
pipeline à modifier — c'est le point d'extension principal du produit.

---

---

## 5 bis. Étape 1 bis — cadre de lots : nomenclature de référence 0 à 17 (v0.4)

Un DCE n'arrive pas toujours découpé en lots : un CCTP unique, des articles numérotés sans
titre de lot, une DPGF sans colonne « lot ». L'agent ne peut alors ni ventiler le chiffrage,
ni présenter un cadre de lecture à l'économiste. Il applique donc la **nomenclature de
référence** suivante — mais seulement si le dossier n'apporte aucun découpage.

| Code | Lot | Code | Lot |
| :-- | :-- | :-- | :-- |
| 0 | Préparation et installation de chantier | 9 | Plâtrerie |
| 1 | Gros œuvre (y compris préparation et installation de chantier) | 10 | Menuiseries intérieures – mobiliers |
| 2 | Fondations spéciales | 11 | Revêtements de sols |
| 3 | Démolition | 12 | Peinture |
| 4 | Charpente métallique | 13 | Plomberie / chauffage / ventilation (hors process) |
| 5 | Couverture – étanchéité | 14 | Ascenseur |
| 6 | Façades | 15 | Électricité (hors process) |
| 7 | Serrurerie | 16 | Incendie (hors process) |
| 8 | Menuiseries extérieures | 17 | VRD & espaces verts |
| | | 99 | À rattacher (article non classable) |

**Règles de décision**

1. Le dossier est réputé découpé si — et seulement si — l'un de ces trois indices existe :
   titres `# LOT n` lus dans le CCTP (code **et** libellé portés par les ouvrages), colonne
   « lot » renseignée dans la DPGF, ou découpage déclaré dans `projet.json`
   (`hypotheses.lots`, `decoupage_lots`, `nomenclature_lots`). Dans ce cas la nomenclature
   **n'est jamais appliquée** : le découpage du dossier fait foi.
2. Sinon l'attribution se fait par mots-clés, **la désignation faisant foi** sur la
   description (une description peut citer « les façades conservées » sans que l'ouvrage
   soit un travail de façade). Deux priorités corrigent les pièges classiques : une cloison
   ou un faux-plafond sur ossature métallique reste de la plâtrerie (lot 9), un joint
   d'étanchéité sur menuiserie est un travail de façade (lot 6).
3. Un article que rien ne rattache **n'est pas inventé** : il reste au lot 99 « à rattacher »
   et l'analyse le signale article par article.
4. Les bandes de parts par lot du référentiel de ratios sont établies sur un découpage en
   14 lots : sur un dossier ventilé 0 à 17, elles ne sont pas comparées. Le contrôle **C20**
   le dit explicitement plutôt que de produire des alertes fausses.

**Traces produites** : `Resultat.nomenclature` (`applique`, `motif`, `avant`, `apres`,
`non_classes`), un bloc « Cadre de lots » en fin de feuille **Analyse** du classeur (montants
par `SUMIF` sur la DPGF, donc recalculables), une carte dédiée dans le rapport HTML et dans
la page de visualisation, et l'étape « Cadre de lots » du journal d'exécution.

**Recette** : `data/demo_sans_lots` (CCTP unique de 22 articles, aucun titre de lot, DPGF sans
colonne lot) → 14 lots attribués, 1 article à rattacher, 745 267,67 € HT, 20/22 lignes
chiffrées ; `data/exemple_reel_creche` et `data/exemple_dce` conservent leur découpage et
leurs totaux (non-régression vérifiée par `tests/test_nomenclature.py`).

## 6. Le classeur de chiffrage — Métré, Ressources et DPGF reliés par formules

### 6.1 Pourquoi trois feuilles

Un chiffrage n'est utilisable par un économiste que s'il peut **remonter** de la ligne de
prix au plan, et **modifier** une valeur sans casser le reste. Le classeur livré est donc
construit en trois feuilles chaînées, plus trois feuilles de lecture :

| Feuille | Rôle | Ce qu'on y fait |
| :-- | :-- | :-- |
| `Metre` | descriptif de chaque élément, dimensions, déduction, perte, **commentaire des cas particuliers**, formule de calcul | vérifier ou corriger une quantité à la source |
| `Ressources` | bibliothèque de prix : fournitures + main d'œuvre + matériel, source et date, **colonne de saisie** pour valider un prix unitaire | valider ou modifier un P.U. |
| `DPGF` | quantité et P.U. appelés par formule, montants, statut, confiance | lire et contester le chiffrage ligne à ligne |
| `Synthese` | montants par lot (SUMIF), parts, ratio €/m², incertitude, TVA | décider |
| `Notice` | paramètres nommés (FG, marge, TVA, surface, incertitude, seuil) + mode d'emploi | changer une hypothèse d'entreprise |
| `Controles` / `Hypotheses` | contrôles C01–C17 et limites du chiffrage | arbitrer |

La chaîne est **unidirectionnelle** : `Metre` → `DPGF` ← `Ressources`, puis `DPGF` →
`Synthese` → `Notice`. Aucune feuille aval ne réécrit une feuille amont, donc aucune
boucle de calcul.

### 6.2 Feuille `Metre`

Une ligne par élément de plan consommé, et non une ligne par ouvrage : c'est ce qui rend
le contrôle possible. Colonnes :

`Lot` · `Réf. DPGF` · `Élément source` · `Descriptif de l'élément` · `Nb` · `Longueur` ·
`Largeur` · `Hauteur` · `Surface relevée` · `Déduction` · **`Quantité brute` (formule)** ·
`Coef. perte` · **`Quantité retenue` (formule)** · `Unité` · `Origine` · `Commentaire`.

La formule de la quantité brute dépend de la nature de l'élément, et cela se voit dans la
cellule :

| Nature | Formule écrite dans la cellule |
| :-- | :-- |
| surface relevée | `=ROUND(E×I−J,2)` |
| linéaire × hauteur | `=ROUND(E×F×H−J,2)` |
| longueur × largeur | `=ROUND(E×F×G−J,2)` |
| linéaire | `=ROUND(E×F,2)` |
| comptage | `=E` |
| forfait | `=1` |

`Quantité retenue = ROUND(Quantité brute × (1 + coef. perte), 2)`. L'arrondi au centime
est fait **ligne par ligne**, avant sommation : c'est ce qui permet au classeur et au
moteur de tomber sur le même total (voir 6.7).

### 6.3 Feuille `Ressources`

`Code` · `Désignation` · `Unité` · `Fournitures` · `Main d'œuvre` · `Matériel` ·
**`Déboursé sec calculé` (=D+E+F)** · **`Prix unitaire saisi (facultatif)`** ·
**`Déboursé sec retenu` (=IF(H<>"";H;G))** · `Source` · `Date` · `Utilisé par` ·
`Commentaire`.

La colonne H est la seule zone de saisie : saisir un prix y remplace le déboursé sec
calculé, et la DPGF entière se réévalue. C'est le point de validation humaine des prix
unitaires.

### 6.4 Feuille `DPGF`

| Colonne | Origine | Formule |
| :-- | :-- | :-- |
| Quantité | `Metre` | `=SUMIFS(Metre!M; Metre!A; lot; Metre!B; réf)` |
| P.U. déboursé sec | `Ressources` | `=IFERROR(INDEX(Ressources!I; MATCH(code; Ressources!A; 0)); "")` |
| P.U. vente proposé | — | `=ROUND(DS×(1+FG/100)×(1+MARGE/100); 2)` |
| Montant HT | — | `=IF(OU(Qté<=0; PU=""); ""; ROUND(Qté×PU; 2))` |
| Statut | — | `=IF(PU="";"a valider"; IF(Qté<=0;"non metre"; IF(Confiance>=SEUIL;"chiffre";"chiffre - a verifier")))` |
| Sous-total de lot | — | `=SUM(J début:J fin)` |
| Total HT | — | `=Σ sous-totaux` |

Deux conséquences, qui sont des exigences du client :

1. une ligne **sans prix** ne peut pas entrer dans le total (le montant reste vide) ;
2. une ligne **sans quantité** ne peut pas être chiffrée, et le statut le dit.

Les critères `SUMIFS` portent sur un code de lot écrit `LOT 02` et non `02` : une chaîne
purement numérique serait interprétée comme un nombre par certains moteurs de calcul, ce
qui casserait silencieusement les liaisons.

### 6.5 Règle « toute cellule d'opération porte une formule »

Sont des formules, jamais des valeurs figées :

- quantité brute et quantité retenue (par ligne de métré) ;
- déboursé sec calculé et déboursé sec retenu (par ressource) ;
- quantité, P.U. vente, montant, statut (par ligne de DPGF) ;
- sous-totaux de lot et total HT ;
- part de chaque lot dans le total, ratio €/m² ;
- total minoré/majoré (incertitude de phase), TVA, TTC, nombre de lignes à valider,
  part des lots techniques.

Les seules valeurs figées sont les **données d'entrée** (dimensions relevées, composantes
de prix, taux de perte, coefficients) et les colonnes de **restitution** calculées par le
moteur (confiance du rapprochement, texte des contrôles) : ce sont des résultats
d'analyse, pas des opérations arithmétiques.

### 6.6 Deux classeurs pour deux usages

- `DPGF_chiffree.xlsx` — version **formules**, avec recalcul forcé à l'ouverture
  (`fullCalcOnLoad`) : c'est le document de travail.
- `DPGF_chiffree_valeurs.xlsx` — même mise en page, valeurs figées : lecture, archivage,
  envoi à un tiers qui n'a pas à recalculer.

### 6.7 Vérification : le classeur est-il juste ?

Les formules ne sont pas crues sur parole. `verify.py` recalcule le classeur avec un
moteur indépendant (`formulas`), relit les cellules de quantité, de montant, de total et
de ratio, et les compare au calcul Python :

- écart au-delà de 0,02 € → anomalie du classeur, à corriger avant diffusion ;
- tout écart nul → la chaîne `quantité → prix → montant → sous-total → total → ratio`
  reproduit exactement le moteur.

Le résultat est écrit dans `verification_classeur.md` (une ligne par cellule comparée).
Sur les deux dossiers livrés : **116 cellules comparées, 0 écart** sur le dossier
30 logements ; **22 cellules comparées, 0 écart** sur la crèche.

Limite assumée : `formulas` vérifie le calcul, pas la mise en forme ni les macros. Une
ouverture dans Excel ou LibreOffice reste la recette finale.

### 6.8 Dossier d'exemple réel

`data/exemple_reel_creche/` — crèche d'Arcis-sur-Aube (A1184), lot 02 « gros œuvre –
façades », dossier pédagogique Éduscol (source et licence en annexe 15.2). Le dossier
contient le CCTP du lot, les plans de DCE, la DPGF vierge, la DPGF corrigée, le rapport de
métré QuoterPlan et une reconstruction des relevés de plans (`plans_releves.csv`).

Le corrigé du dossier ne sert pas de réponse à recopier : les quantités sont recalculées
depuis les relevés et les règles de mesurage, puis comparées au corrigé
(`comparaison_avec_le_corrige.md`). Résultat : **8 lignes sur 8 conformes au centime**,
et les 2 lignes du lot que le dossier ne quantifie pas sortent en « à valider ».

---

## 7. Étape 3 — chiffrage

### 7.1 Chaîne de prix

```
déboursé sec  = fournitures + main d'œuvre + matériel          (documenté, daté)
prix de vente = déboursé sec × (1 + frais généraux) × (1 + marge)
```

Le prototype applique 12 % de FG et 6 % de marge (paramètres du projet, modifiables).
**Ce sont des hypothèses d'entreprise, affichées comme telles** dans la note et dans le
rapport : l'agent ne les choisit pas.

### 7.2 Incertitude de phase

| Phase | Incertitude appliquée |
| :-- | --: |
| APS | ± 15 % |
| APD | ± 10 % |
| DCE | ± 5 % |

Un chiffrage sans mention de phase est un chiffrage faux : la phase est obligatoire
dans `projet.json`, l'incertitude est affichée dans les quatre livrables.

### 7.3 Statuts et confiance

| Statut | Signification | Effet sur le total |
| :-- | :-- | :-- |
| `chiffre` | prix sourcé, quantité métrée, aucune alerte | inclus |
| `chiffre_a_verifier` | chiffré mais avec une réserve (rapprochement incertain, unité divergente) | inclus, signalé |
| `a_valider` | prix non documenté (fourchette seule) ou ouvrage non rapproché | **exclu** du total, listé à part |
| `non_metree` | quantité non calculable avec les pièces fournies | exclu, listé à part |

Le total est donc toujours un **total de lignes chiffrées**, jamais présenté comme un
total de projet : le nombre de lignes exclues est affiché à côté du montant.

---

## 8. Étape 4 — catalogue des contrôles

| Code | Contrôle | Gravité | Exemple détecté sur le dossier de test |
| :-- | :-- | :-- | :-- |
| C01 | article du CCTP absent de la DPGF vierge | majeur | « Placards et rangements » (lot 07 art. 7.3) |
| C02 | ligne de DPGF sans article de CCTP | majeur | « Nettoyage de fin de chantier » (lot 08) |
| C03 | part d'un lot hors bande de référence | majeur | — (aucun écart après calage) |
| C04 | part des lots techniques hors plage 25–40 % | majeur | — (25,6 %) |
| C06 | ECS prescrit sans volume de stockage | majeur | lot 13 art. 13.3, hypothèse 50 l/logement |
| C07 | interface inter-lots à vérifier | information | 8 interfaces signalées (ITE/menuiseries, GO/plomberie, CVC/élec, ascenseurs…) |
| C08 | aucun prix source pour un ouvrage | bloquant | — |
| C09 | prix non figé (fourchette seule) | majeur | sous-station CU 210 kW, droits de raccordement |
| C10 | quantité non métréable | bloquant | — |
| C11 | unité de mesurage non explicite au CCTP | mineur | — |
| C12 | clause d'exclusion ou limite de prestation | information | « hors marché » repéré lot 01 et lot 03 |
| C13 | élément relevé au plan non repris par le CCTP | majeur | réseaux inter-bâtiments (48 ml), sol béton bâtiment B |
| C14 | rapprochement bibliothèque incertain | mineur | — |
| C15 | même ouvrage dans deux lots (double compte) | mineur | bardage présent lots 04 et 14 |
| C16 | ratio global €/m² hors fourchette | majeur | — (1 368 €/m² pour 1 000–2 600) |
| C17 | écart d'épaisseur d'isolation entre pièces du DCE | majeur | 160 mm au CCTP lot 04 contre 120 mm au lot 05 (**écart 40 mm**) |

Les quatre signalements les plus significatifs du cas d'origine sont reproduits :
**ECS sans volume de stockage**, **écart d'ITE de 40 mm entre deux CCTP**,
**droits de raccordement non figés** (27 750 – 94 500 € selon barème) et
**sous-station non documentée à 210 kW**. Chacun sort en « à valider », sans être
comblé par une estimation.

Chaque alerte indique une **cible** et une **action attendue** ; les alertes bloquantes
et majeures exigent une décision humaine, les autres sont informatives.

---

## 9. Autorisations, sécurité, auditabilité

### 9.1 Matrice des droits

| Objet | Lecture | Écriture | Interdit |
| :-- | :--: | :--: | :-- |
| CCTP, plans, DPGF vierge | oui | non | — |
| Bibliothèque de prix | oui | **non** (v0.1) | modifier un prix source |
| Référentiels de ratios | oui | non | — |
| DPGF chiffrée, note, alertes | — | oui | écraser le dossier source |
| Prix de vente final | — | non | décider FG, marge, remise |
| Messagerie / fournisseurs | — | non | solliciter un devis automatiquement |

### 9.2 Journal et traçabilité

- `journal_execution.json` : étapes, durées, mode de lecture, nombre d'ouvrages,
  rapprochements avec scores, alertes, garde-fous appliqués ;
- `tracabilite_metre.csv` : pour chaque ligne, quantité, origine, éléments de plan
  sources, règle de métré, code bibliothèque, source de prix ;
- toute ligne du livrable est rejouable : prix + quantité + règle + sources.

### 9.3 Données personnelles

Les pièces d'un DCE contiennent des données d'entreprise (prix, marges) et parfois des
noms de personnes. Recommandations : exécution on-premise ou LLM sous accord de
traitement, pas de journalisation des prompts complets au-delà de la durée du dossier,
purge des journaux selon la politique de l'entreprise.

---

## 10. Recette et critères d'acceptation

### 10.1 Critères mesurables (v0.1)

| # | Critère | Seuil | Mesure |
| :-- | :-- | :-- | :-- |
| 1 | Exhaustivité de la décomposition | 100 % des articles du CCTP extraits | comparaison automatique CCTP ↔ liste d'ouvrages |
| 2 | Aucun prix sans source | 100 % des lignes chiffrées ont un `code_lib` et une `source` | contrôle C08 = 0 |
| 3 | Aucune quantité inventée | 100 % des quantités ont une origine tracée | `origine_quantite` renseignée, sinon `non_metree` |
| 4 | Traçabilité inverse | 100 % des quantités issues des plans renvoient à un `element_id` | `tracabilite_metre.csv` |
| 5 | Somme de contrôle | Σ montants de lignes = total affiché | test automatique |
| 6 | Abstention | toute ligne non chiffrable sort en `a_valider` avec fourchette ou motif | liste des lignes non chiffrées |
| 7 | Incertitude affichée | présente dans les 4 livrables | inspection |
| 8 | Délai | < 60 s par dossier de 50–100 lignes | mesure `duree_s` |

### 10.1 bis Critères ajoutés en v0.2 (classeur et dossier réel)

| # | Critère | Seuil | Mesure |
| :-- | :-- | :-- | :-- |
| 9 | Feuille Métré présente, avec descriptif et commentaire | 1 ligne de métré par élément de plan | `Metre` lignes = Σ `detail_metre` |
| 10 | Feuille Ressources présente et modifiable | colonne de saisie + source par ligne | `Ressources` colonnes H et J |
| 11 | DPGF reliée au métré et aux ressources | 100 % des lignes en `SUMIFS` + `INDEX/MATCH` | test `test_dpgf_entierement_formule` |
| 12 | Formule dans toute cellule d'opération | 0 valeur figée dans les colonnes de calcul | inspection + test |
| 13 | Classeur vérifié par recalcul indépendant | 0 écart > 0,02 € | `verification_classeur.md` |
| 14 | Quantités conformes au corrigé du dossier réel | 8/8 au centime | `comparaison_avec_le_corrige.md` |
| 15 | Dossier d'exemple livré avec ses sources | pièces sources + tous les livrables dans le même dossier | inventaire Drive |

### 10.2 Tests automatisés livrés

- `test_decomposition_extrait_tous_les_articles` — 57 ouvrages, refs attendues ;
- `test_rapprochement_bibliotheque` — 100 % rapprochés, scores ≥ seuil ;
- `test_aucun_prix_sans_source` — garde-fou n°2 ;
- `test_aucune_quantite_inventee` — garde-fou n°3 ;
- `test_total_egal_somme_des_lignes` — garde-fou n°5 ;
- `test_signalements_attendus` — présence de C01, C06, C09, C17 sur le dossier d'exemple ;
- `test_note_et_dpgf_generees` — les livrables existent et sont non vides ;
- `test_quantites_conformes_au_corrige` — 8 quantités de la crèche au centime près ;
- `test_lignes_non_quantifiees_signalees` — les 2 lignes du lot restent « à valider » ;
- `test_structure_du_classeur` — 7 feuilles, 6 cellules nommées ;
- `test_dpgf_entierement_formule` — quantités, prix, montants et statuts en formules ;
- `test_metre_trace_les_cas_particuliers` — tableaux et voussures commentés ;
- `test_ressources_permettent_de_saisir_un_prix` — colonne de saisie et DS retenu ;
- `test_recalcul_du_classeur_sans_ecart` — recalcul indépendant sans écart ;
- `test_livrables_complets` — les 9 livrables + le rapport de vérification.

### 10.3 Protocole de recette sur dossiers réels

1. sélectionner 3 dossiers : un logement collectif, un ERP simple, un bâtiment technique ;
2. faire chiffrer chaque dossier par un économiste (référence) et par l'agent ;
3. comparer ligne à ligne : ouvrages manquants, quantités à ± 3 %, prix retenus ;
4. mesurer trois indicateurs : **taux d'exhaustivité**, **taux d'abstention**,
   **écart de total** — et non un seul écart global ;
5. seuil d'acceptation proposé : exhaustivité ≥ 98 %, abstention < 10 % des lignes,
   écart de total ≤ 5 % après traitement des lignes à valider.

---

## 11. Déploiement

### 11.1 Modes d'exécution

| Mode | Usage | Commande / intégration |
| :-- | :-- | :-- |
| CLI | poste économiste, recette, CI | `python -m agent_chiffrage --racine . --out out` |
| Batch | traitement d'une campagne de dossiers | boucle sur les dossiers + journal par dossier |
| API | intégration outil de DPGF / ERP | wrapper FastAPI autour de `pipeline.executer` (à faire en v0.2) |
| Drive / Sheets | dépôt des pièces et récupération des livrables | dossier « Agent IA », export XLSX natif |

### 11.2 Prérequis de production

- convertisseur PDF → texte (markitdown) pour les CCTP, et lecteur IFC/PDF vectoriel
  pour les plans ;
- bibliothèque de prix historisée avec sources et dates ;
- référentiels de ratios par typologie et par région (à constituer : c'est le vrai
  actif de l'entreprise) ;
- stockage des journaux pour l'audit.

### 11.3 Observabilité et coût

Indicateurs à suivre : nombre d'ouvrages par dossier, taux d'abstention, nombre
d'alertes majeures, coût LLM par dossier (tokens tracés par `llm.py`), temps de
traitement, taux de lignes modifiées après validation humaine — **cet indicateur est
le vrai juge de l'agent**.

---

## 12. Limites connues et risques

| Limite | Impact | Atténuation |
| :-- | :-- | :-- |
| Plans non lus directement | métré dépendant d'un quantitatif amont | brancher un métré IFC/PDF en v0.2, conserver la trace par élément |
| Lots techniques sensibles aux variables réglementaires et géographiques | 25–40 % du coût mal appréhendé par simple ratio €/m² | prix sourcés par devis, contrôle C16, abstention sur les ouvrages process |
| Rapprochement CCTP ↔ bibliothèque imparfait sur libellés libres | mauvais prix retenu | score affiché, contrôle C14, revue des lignes `chiffre_a_verifier` |
| Analyse des offres | l'agent ne distingue pas une incompréhension du dossier d'une sous-estimation | hors périmètre v0.1, restera un jugement d'économiste |
| CCTP mal structurés | extraction incomplète sans LLM | LLM activé en production, contrôle C01 (couverture) systématique |
| Sur-confiance de l'utilisateur | usage du total sans traiter les lignes à valider | total toujours accompagné du nombre de lignes exclues, note d'hypothèses obligatoire |

---

## 13. Feuille de route

| Version | Contenu | Sortie attendue |
| :-- | :-- | :-- |
| **v0.1 — livrée** | prototype bout en bout sur quantitatif de plans, mode sans LLM, 8 livrables, 17 contrôles | démonstration, recette interne |
| v0.2 | ingestion PDF via markitdown, lecture LLM en production, import DPGF Excel client, wrapper API | premier usage sur dossier réel |
| v0.3 | métré IFC / plans vectoriels, bibliothèque de prix historisée avec actualisation, ratios par typologie/région | fiabilité du métré |
| **v0.4 — livrée** | nomenclature de lots par défaut 0 à 17, lecture des CCTP numérotés sans titre de lot, contrôle C20, page de visualisation 4 dossiers | dossiers reçus sans découpage exploitables |
| v1.0 | intégration ERP/outil de DPGF, gestion des variantes et options, analyse comparative d'offres | usage courant en agence |

---

## 14. Points à trancher avec l'entreprise

1. **Politique de prix** : quels FG et quelle marge par typologie ? L'agent doit-il
   proposer plusieurs scénarios (plancher / cible / haut) ?
2. **Seuil d'abstention** : à partir de quel niveau d'incertitude une ligne doit-elle
   être bloquée plutôt que chiffrée ?
3. **Référentiel de ratios** : quelles bandes par lot, par typologie et par région
   l'entreprise reconnaît-elle comme siennes ?
4. **Ligne de validation** : qui valide quoi, dans quel outil (Drive, ERP, mail) ?
5. **Périmètre du LLM** : instance souveraine/on-premise ou API externe ?
6. **Conservation des journaux** : durée, base légale, accès.

---

## 15. Annexes

### 15.1 Arborescence livrée

Voir `README.md` (structure complète, commandes, points d'extension).

### 15.2 Dossier de test

`data/exemple_dce/` — 2 CCTP (bâtiment A : 12 lots, 48 articles ; bâtiment B : lots 13
et 14), DPGF vierge (57 lignes, dont 2 anomalies volontaires), quantitatif de plans
(65 éléments), `projet.json`. Le dossier reproduit volontairement les pièges du cas
d'origine : ECS sans volume, écart d'ITE de 40 mm, prix de process non documentés,
réseau inter-bâtiments absent du CCTP, placard manquant à la DPGF.

**Dossier réel** : `data/exemple_reel_creche/` — crèche d'Arcis-sur-Aube (A1184), lot 02.
Source : dossier pédagogique « Quantitatif façades » publié par la STI d'Éduscol
(`sti.eduscol.education.fr`, ressource n° 15847), MOA Communauté de communes d'Arcis,
Mailly, Ramerupt, MOE TDA architectes, BET GECIBAT, contrôle Qualiconsult. Usage
pédagogique ; l'archive d'origine n'est pas redistribuée telle quelle, seules les pièces
nécessaires au chiffrage sont reprises avec leur mention de source. Les fichiers
`plans_releves.csv`, `DPGF_vierge.csv` et `bibliotheque_prix.csv` du dossier sont des
**reconstructions** explicites (voir `00_LISEZ-MOI.md`) :
les surfaces et linéaires viennent du rapport de métré QuoterPlan fourni, les prix sont des
ordres de grandeur d'entreprise à valider.

### 15.3 Glossaire

- **DCE** : dossier de consultation des entreprises (plans, CCTP, DPGF, RC).
- **CCTP** : cahier des clauses techniques particulières, décrit les ouvrages et leurs
  règles de mesurage.
- **DPGF** : décomposition du prix global et forfaitaire, le cadre de chiffrage.
- **Déboursé sec** : coût direct (fournitures + main d'œuvre + matériel) hors frais
  généraux et marge.
- **Lots techniques** : plomberie, CVC/ECS, électricité, process (25–40 % du coût en
  logement collectif).
- **Abstention** : comportement de l'agent qui refuse de chiffrer faute de source, et
  le dit explicitement.


---

## 9. Service HTTP local et rapport d'analyse documentaire (v0.3)

### 9.1 Deux entrées, une seule exécution

L'agent s'exécute de deux façons, avec **le même moteur** (`execution.executer_dossier`) :

| Entrée | Commande | Usage |
| :-- | :-- | :-- |
| ligne de commande | `python -m agent_chiffrage --dossier <dossier>` | production, scriptée, reproductible |
| service HTTP local | `python -m agent_chiffrage.server --port 8000` | dépôt d'un DCE et lecture du résultat |

Aucune exécution ne peut produire un classeur sans produire en même temps son rapport
d'analyse : la fonction d'exécution écrit toujours `rapport_analyse.md`,
`rapport_variantes.md` et les feuilles `Analyse` / `Variantes` du classeur.

### 9.2 Rapport d'analyse documentaire — exigence

À chaque exécution, l'agent produit un rapport qui recense les **incohérences entre les
documents** et, pour chacune, les quatre éléments qui la rendent actionnable :

1. **la pièce** où elle se situe (CCTP, plans, DPGF fournie, prix, chiffrage, croisé) ;
2. **le code** de constat (C01 → C17 pour les alertes moteur, C21 → C28 pour l'analyse
   documentaire) ;
3. **la gravité** : bloquant (empêche un prix défendable), majeur (fausse le montant),
   mineur (à vérifier), information (traçabilité) ;
4. **l'action attendue**, formulée comme une décision à prendre, jamais comme un
   remplissage automatique.

Codes propres à l'analyse documentaire :

| Code | Objet |
| :-- | :-- |
| C21 | pièce reçue mais illisible ou non exploitable (PDF scanné, format inconnu) |
| C22 | aucun quantitatif exploitable : mode préparation, quantités à saisir |
| C23 | surface de plancher absente : ratio €/m² indisponible |
| C24 | ligne absente de la DPGF fournie, **insérée par l'agent** |
| C25 | quantité divergente entre DPGF fournie et métré |
| C26 | unité de mesurage divergente |
| C27 | ligne de la DPGF fournie non couverte par le CCTP |
| C28 | la DPGF fournie contient déjà des prix : comparaison, pas substitution |

### 9.3 Surlignage des lignes insérées — exigence

Toute ligne absente de la DPGF du dossier mais nécessaire au chiffrage est :

- **insérée** dans la feuille DPGF, colonne 14 « Origine de la ligne » = « insérée par
  l'agent — absente de la DPGF fournie » ;
- **surlignée en vert** (`D8F0DC`) dans le classeur, y compris en valeurs figées ;
- **signalée** dans le rapport d'analyse (C24), dans la page de résultat (badge « AJOUT
  agent ») et dans le diff DPGF fournie → produite.

Les quantités recalculées depuis les plans sont surlignées en jaune, les lignes hors CCTP
en rouge : le code couleur est unique et stable dans tous les classeurs.

### 9.4 Variantes

Une variante est une **transformation déclarée** de l'offre de base, décrite dans
`variantes.csv` (actions `substituer`, `ajouter`, `supprimer`). Elle est présentée avec le
même niveau d'exigence que l'offre de base :

- chaque écart est **rattaché à une ligne** (référence CCTP, quantité, P.U. base, P.U.
  variante, montant base, montant variante, écart) ;
- les **lignes ajoutées** par la variante sont surlignées en vert dans la feuille
  `Variantes` et signalées « AJOUT variante » dans `rapport_variantes.md` et sur la page
  de résultat ;
- le total de la variante est recalculé **ligne à ligne**, jamais par un pourcentage ;
- une variante n'est pas une offre : le prix de vente reste soumis à validation humaine.

### 9.5 Ce que le service ne fait pas

- il ne conserve pas les travaux après redémarrage (pas de base de données) : les fichiers
  restent dans `out/jobs/<id>/`, l'historique est propre au processus ;
- il n'appelle aucun service externe : pas de télémétrie, pas d'envoi des pièces ;
- il n'authentifie pas : c'est un service local, à ne pas exposer sur Internet ;
- il ne lit pas les plans vectoriels : les quantités viennent du quantitatif fourni ou de
  la saisie dans la feuille Métré.

## 16. Interface et prise en main (v0.5)

Objectif : un lecteur qui reçoit un DCE sans être du métier doit pouvoir se servir du
prototype sans mode d'emploi externe.

### 16.1 Trois surfaces, une navigation

| Surface | Route | Rôle |
| :-- | :-- | :-- |
| Accueil | `/` | dépôt guidé, 4 démonstrations, historique, « pour qui », glossaire court, FAQ |
| Guide | `/guide` | parcours des 9 étapes, lecture d'un résultat, règles de l'agent, nomenclature, glossaire complet, limites, FAQ |
| Contrôles | `/controles` | catalogue C01–C28 : intitulé, ce que le contrôle détecte, gravité |
| Résultat | `/jobs/<id>` | état du dossier, synthèse, analyse, pièces, DPGF comparée, DPGF chiffrée, variantes, livrables |

Règles d'interface, vérifiées par `tests/test_ui.py` :

1. **Aucune page sans issue** : chaque page contient un fil d'Ariane, un lien vers
   l'accueil, un lien vers le guide, et l'ancre `#haut`. Les pages d'attente, d'erreur et
   les rapports exportés respectent la même règle.
2. **Aucune ressource externe** : pas de CDN, pas de police distante, pas d'`@import`.
   Le rendu est identique hors réseau et dans un aperçu sandboxé.
3. **Aucun lien dépendant du JavaScript** : la navigation, le dépôt de secours et le
   lancement des démonstrations sont des `<a>` et des `<form>` standards.

### 16.2 Dire les chiffres en clair

Chaque indicateur (`ui.kpi`) porte une note technique **et** une phrase « en clair »
destinée à un non-spécialiste. Exemples imposés :

- total : « le montant à comparer aux offres reçues ; il ne comprend pas les lignes à
  valider » ;
- fourchette : « la plage dans laquelle l'offre doit tenir à ce stade » ;
- lignes à valider : « si leur nombre est élevé, le total est mécaniquement bas : c'est un
  signal, pas une économie ».

Au-dessus de la synthèse, un **bandeau d'état** classe le dossier : `prêt`,
`à vérifier`, `à corriger` — avec la suite à donner (lire l'analyse, télécharger le
classeur, comprendre les indicateurs). Le cas « aucun ouvrage lu » est traité
explicitement plutôt que d'afficher un total de 0 € sans commentaire.

### 16.3 Vocabulaire et contrôles

`ui.GLOSSAIRE` : 17 entrées (terme, sigle, définition). `ui.CATALOGUE_CONTROLES` : 26
entrées (code, intitulé, ce que le contrôle détecte, gravité réelle du moteur, gravité
conditionnelle indiquée « ou … selon le cas »). Les deux sont rendus par `/guide` et
`/controles`, et référencés depuis chaque rapport.

### 16.4 Correctif de la revue

La feuille `Controles` du classeur construisait la plage de son récapitulatif à partir de
la ligne du récapitulatif lui-même (`$A$5:$A${ligne-5}`). En dessous de sept alertes, la
plage devenait inversée (`A5:A3`) : le moteur `formulas` échouait sur le classeur entier
et la preuve de recalcul était perdue. La plage est désormais bornée par le nombre réel
d'alertes ; sans alerte, la cellule contient `0`. Deux tests verrouillent ce point
(`tests/test_classeur.py`), et le recalcul du dossier crèche repasse en 0 écart.

## 17. Offres reçues et échéancier prévisionnel (v0.6)

### 17.1 Analyse comparative des offres

Entrée : `data/<dossier>/offres/*.csv|xlsx|xls`, un fichier par entreprise (ou fichiers
`offre_*`/`devis_*` à la racine du dossier). Les entêtes sont tolérants (`ref`,
`reference`, `pu`, `prix`, `qte`, `unite`/`unit`, `libelle`/`description`). Le nom du
fichier fournit le nom de l'entreprise (`offre_batipose.csv` → « Batipose ») ; les
fichiers `LISEZ-MOI`/`README`/`modele` sont ignorés.

Traitement : comparaison à la DPGF de l'agent, ligne à ligne, sur les seules lignes
réellement chiffrées par l'agent (une ligne sans quantité n'a pas de montant).

| Nature d'écart | Détection | Conséquence |
| :-- | :-- | :-- |
| `absente` | ligne de la DPGF absente de l'offre | jamais traitée comme un prix nul ; contrôle C29 |
| `en_trop` | ligne proposée hors DPGF | signalée, non comparée |
| `prix_aberrant` | écart de P.U. > 40 % (seuil paramétrable) | contrôle C30 |
| `unite_divergente` | unité ou quantité différente | comparaison refusée sur la ligne ; contrôle C31 |
| `concordante` | dans le seuil | participe au total |

Verdicts : `comparable`, `à examiner`, `haute` (≥ +25 %), `anormalement basse` (≤ -15 %),
`non comparable` (majorité de lignes non comparables). **Le classement ne retient que les
offres de périmètre identique** (aucune ligne manquante ou en trop, unités concordantes) :
une offre incomplète n'est jamais présentée comme « la moins chère ».

Livrables : `analyse_offres.md`, `comparaison_offres.csv`, feuille `Offres` (écarts en
formules par rapport à `Synthese!C4`).

### 17.2 Échéancier prévisionnel

Entrée optionnelle : `planning.csv` (`lot;mois_debut;duree_mois`). Sans planning, hypothèse
explicite : lots enchaînés dans l'ordre de leur code, durée proportionnelle au poids du lot
bornée à 1–6 mois, répartition uniforme. Les lots absents d'un planning fourni sont placés
après les lots planifiés, avec l'origine « hypothèse » conservée lot par lot.

Sortie : `echeancier.md` (courbe mensuelle, mois de pointe, seuil des 80 %, détail par lot),
`echeancier_previsionnel.csv`, feuille `Echeancier` (cumul et pourcentages en formules), et
une courbe SVG dans la page de résultat.

Limites écrites dans chaque document : pas de liens de dépendance, pas de chemin critique,
pas d'actualisation des prix, pas de retenues de garantie ni de délais de paiement.

### 17.3 Position vis-à-vis des outils open source comparables

Voir `docs/BENCHMARK_outils_similaires.md`. Résumé : l'analyse d'offres et l'échéancier
(présents dans OpenConstructionERP) ont été ajoutés ; le métré IFC/PDF (IfcOpenShell,
pdf2takeoff) reste volontairement absent, faute de pouvoir embarquer ces dépendances dans
un service sans réseau ; l'export GAEB et le multidevise sont hors périmètre France.

## 18. Relevé sur plans et note de caractéristiques (v0.7)

### 18.1 Objet

Le chiffrage suppose un quantitatif. Quand le dossier contient des plans, ce quantitatif se
construit en **relevant** : surfaces de pièces, linéaires de cloisons, ouvertures, équipements.
Le module `plans.py` permet de faire ce relevé **sur le plan lui-même**, puis d'en tirer une
note qui reprend tout ce qui a été signalé, local par local, et qui liste les besoins non
couverts.

### 18.2 Sources

| Élément | Emplacement | Remarque |
| :-- | :-- | :-- |
| Plans | `data/<dossier>/plans/*.pdf,*.png,*.jpg` | une page = un niveau ; le PDF n'est jamais modifié |
| Annotations | `data/<dossier>/annotations/<plan>_p<n>.json` | un fichier par page annotée |
| Note et exports | `out/<dossier>/note_plans.md`, `caracteristiques_locaux.csv`, `plans_releves_annotes.csv` | réécrits à chaque enregistrement |

### 18.3 Lecture du plan

- Rendu de la page en PNG (PyMuPDF, 150 dpi par défaut).
- Extraction du texte positionné : elle sert à **nommer** les pièces et à détecter l'échelle
  (`1/50`, `1:100`, `éch. 1/200`).
- Proposition de contours : les tracés fermés rectangulaires du PDF, de taille plausible,
  contenant un texte, sont proposés à l'utilisateur. **Aucune pièce n'est créée sans
  validation.**
- Échelle : lue dans le plan, ou calibrée par l'utilisateur sur une cote connue. Sans échelle,
  aucune surface n'est calculée (C32).

### 18.4 Modèle d'annotation

Un local porte : nom, type (11 types : bureau, accueil, salle de jeux, dortoir, sanitaire,
cuisine, circulation, escalier, local technique, stockage, extérieur), contour (points en
pixels), hauteur, revêtements de sol / murs / plafond, plinthes, ouvertures (type, largeur,
hauteur), équipements (6 familles) et commentaire libre. Un linéaire porte : nom, nature,
points, hauteur.

### 18.5 Calculs — et leurs hypothèses

| Grandeur | Formule | Hypothèse |
| :-- | :-- | :-- |
| Surface au sol | formule du lacet sur le contour, divisée par l'échelle² | surface du contour dessiné, pas une surface de norme |
| Périmètre | somme des côtés | — |
| Linéaire de murs | périmètre − largeur des ouvertures | les ouvertures sont déclarées, pas mesurées |
| Surface de murs | périmètre × hauteur − surface des ouvertures | hauteur déclarée par l'utilisateur |
| Plafond | surface au sol | sauf local déclaré « sans plafond » |
| Plinthes | périmètre − largeur des portes | désactivées en sanitaire, cuisine et local technique |
| Faïence | linéaire de murs × 1,80 m | le reste du mur est compté en peinture |
| Volume | surface × hauteur | — |

### 18.6 Besoins process

Pour chaque local, les besoins sont déduits du **type** et des quantités :

- revêtement de sol, murs (peinture ou faïence), plafond, plinthes : quantités calculées ;
- éclairage : 1 point par 10 à 14 m² selon le type ;
- prises : dotation de base par type + 1 par tranche de 15 m² au-delà de 15 m² ;
- sanitaires, points d'eau, ventilation, chauffage : exigés selon le type.

Chaque besoin porte la **règle** appliquée et un statut : **couvert** (l'équipement a été
relevé) ou **à lever** (le plan ne le montre pas). Les règles sont internes au prototype :
elles servent à repérer les oublis, pas à remplacer les pièces écrites du DCE.

### 18.7 Contrôles

| Code | Contrôle | Gravité |
| :-- | :-- | :-- |
| C32 | page annotée sans échelle | bloquant |
| C33 | local sans hauteur sous plafond | majeur |
| C34 | local sans revêtement déclaré | majeur |
| C35 | local sans équipement relevé | information |

### 18.8 Interface (page `/plans`)

Aucune ressource externe, aucun `fetch`, aucun `alert`/`prompt` : le plan arrive par une
balise `<img>`, les données sont embarquées dans la page, l'enregistrement est une
**soumission de formulaire** classique (POST `/api/plans`), qui réécrit la note et redirige
vers la page de relevé. Les calculs affichés en direct suivent les mêmes formules que le
serveur ; la note qui fait foi est celle recalculée côté serveur.

### 18.9 Limites

- Pas de reconnaissance automatique du **sens** d'une pièce (le type est proposé à partir du
  texte, puis validé).
- Pas de mesure sur plan scanné sans calibration manuelle.
- Pas d'épaisseurs de cloisons, de retombées, de réservations, ni de surfaces de norme de
  mesurage.
- Pas de lecture IFC/DWG : la chaîne est PDF/image uniquement.

---

## 19. Métré modifiable, soumis à validation, mis au regard de la DPGF (v0.8)

### 19.1 Objet

Un relevé sur plan n'a de valeur contractuelle que s'il est **relu, corrigé et signé**. La
v0.8 pose trois règles, et le module `metres_validation.py` les fait respecter :

1. **le métré est modifiable** — chaque grandeur (surface au sol, surface de murs, surface de
   plafond, linéaire de plinthes) peut être corrigée, grandeur par grandeur, avec un **motif
   obligatoire** ;
2. **le métré est soumis à validation** — chaque grandeur est visée séparément, avec un nom
   et une date ; une modification postérieure au visa fait repasser la grandeur en
   « à revalider » ;
3. **le métré ne remplace jamais la DPGF** — il est **mis au regard** des quantités du
   dossier, lot par lot, et un écart n'est jamais corrigé d'office.

### 19.2 Les quatre grandeurs et leurs états

| Grandeur | Unité | Lot de la nomenclature |
| :-- | :-- | :-- |
| `surface_sol` — surface au sol | m² | 11 |
| `surface_murs` — surface de murs | m² | 12 |
| `surface_plafond` — surface de plafond | m² | 09 |
| `lineaire_plinthes` — plinthes | ml | 11 |

Quatre états, et aucun état intermédiaire flatteur :

| État | Signification |
| :-- | :-- |
| **à valider** | valeur calculée sur plan, jamais relue |
| **corrigée, à valider** | la valeur retenue diffère du calcul, le motif est attendu |
| **validée** | visa apposé (nom + date) sur cette valeur précise |
| **à revalider** | la valeur a changé depuis le visa : le visa est caduc |

L'état d'un local est le **plus défavorable** de ses grandeurs : un local n'est jamais
« validé » parce que trois grandeurs sur quatre le sont. La tolérance d'arrondi est de
**0,01** (une correction de 1 cm² n'est pas une modification, c'est un arrondi de saisie).

### 19.3 Ce que la correction ne touche pas

La valeur **calculée** reste affichée à côté de la valeur **retenue**, avec l'écart : la trace
du relevé sur plan n'est jamais écrasée. `metres_valides.csv` conserve donc les deux colonnes,
le motif, le statut, le nom et la date du visa. Le rejeu complet (`Reprendre le calcul`)
efface correction et visa pour revenir au calculé, et le dit à l'écran.

Une correction **n'écrit jamais** dans `plans_releves.csv` ni dans la DPGF : le métré relevé
reste un document de relevé, pas un quantitatif contractuel.

### 19.4 Le regard sur la DPGF

La comparaison se fait sur les **totaux par lot et par unité** — apparier une ligne de DPGF et
un local serait une supposition. Quatre lectures possibles :

| Lecture | Signification |
| :-- | :-- |
| concordant | écart ≤ 15 % du quantitatif DPGF |
| écart à examiner | écart > 15 % : à instruire, jamais corrigé d'office |
| lot hors périmètre DPGF | le plan relève un lot que la DPGF ne couvre pas : périmètre plus large |
| aucun relevé sur ce lot | la DPGF demande un lot que le plan ne montre pas |

Le seuil de 15 % est un **seuil de lecture**, pas une règle de tolérance contractuelle : il
sert à trier ce qui se discute. `comparaison_metres_dpgf.csv` et le §5 de `note_plans.md`
portent la comparaison complète ; les quantités de la DPGF ne sont **jamais** réécrites.

### 19.5 Contrôles ajoutés

| Code | Contrôle | Gravité |
| :-- | :-- | :-- |
| C36 | métré corrigé sans motif | majeur |
| C37 | grandeur modifiée après validation | majeur |
| C38 | métré encore à valider | information |
| C39 | écart > 15 % entre relevé et DPGF | majeur |

C36 et C37 sont les deux façons de rendre une correction indéfendable : sans explication, ou
avec un visa périmé. C38 est une information, pas une faute : au démarrage, **toutes** les
grandeurs sont à valider (36 sur le plan de démonstration).

### 19.6 Interface

- Page `/plans` : sous chaque local sélectionné, un bloc **« Mesures — modifiables et à
  valider »** donne les quatre grandeurs avec *calculé*, la valeur retenue éditable, l'unité,
  le motif (qui apparaît dès que la valeur s'écarte du calcul) et l'état. Trois gestes :
  *Valider cette pièce*, *Reprendre le calcul*, *Tout valider*. Un compteur en haut de page
  dit combien de grandeurs restent à valider.
- Page `/plans/validation` : récapitulatif complet — grandeurs validées / total, reste à
  valider, tableau grandeur par grandeur (calculé, retenu, écart, motif, statut, visa), puis
  la comparaison **au regard** de la DPGF.
- Téléchargements : `metres_valides.csv`, `journal_metres.json`,
  `comparaison_metres_dpgf.csv`.

Les règles de statut sont écrites **deux fois** — en Python (`metres_validation.py`) et en
JavaScript dans la page — pour que l'écran réponde sans aller-retour. La note et les exports
qui font foi sont recalculés côté serveur ; un test compare les deux jeux de valeurs.

### 19.7 Limites

- Pas de circuit de validation multi-signataires : un nom, une date, pas d'identité vérifiée.
- Pas de versionnement des visas successifs : le journal garde la trace des événements, pas
  les pièces signées antérieures.
- Pas de comparaison ligne à ligne avec la DPGF, ni de rapprochement automatique des
  désignations : la comparaison est agrégée par lot et par unité.
- Le seuil de 15 % n'est pas paramétrable depuis l'interface.

## 20. La plateforme : un seul fichier HTML pour répondre à un DCE (v0.9)

Le rapport interactif (v0.4) montrait **un** chiffrage. Une réponse à un DCE demande de
suivre un ordre : ce qu'on a reçu, ce qu'on en lit, ce qu'on relève, ce qu'on chiffre, ce
qu'on variante, ce qu'on compare aux offres, et ce qu'on remet. La plateforme range la même
matière dans cet ordre.

### 20.1 Un fichier, aucune ressource externe

`out/plateforme/plateforme_dce.html` (~426 Ko) contient le CSS, le JavaScript et les données
— y compris l'image du plan en `data:` URI. Il s'ouvre par double-clic, sans serveur, sans
réseau, et fonctionne dans un aperçu isolé (`sandbox`). Un test refuse toute occurrence de
`http://`, `https://`, `<script src`, `@import` ou CDN dans le fichier produit.

Régénération : `PYTHONPATH=src python3 tools/exporter_plateforme.py --out out/plateforme`
(`--dossier <cle>` pour un seul dossier, `--llm` pour la lecture sémantique).

### 20.2 Les huit étapes

| # | Étape | Ce qu'on y trouve |
| :-- | :-- | :-- |
| 1 | Réception | état du dossier, totaux, ce qu'il faut faire ensuite, pièces lues et non lues |
| 2 | Pièces | ce que chaque pièce contient, ce qui manque, ce qui bloque la réponse |
| 3 | Analyse | constats par gravité, lignes insérées, comparaison DPGF fournie / produite |
| 4 | Métré | plan annoté, locaux, **validation grandeur par grandeur**, regard sur la DPGF |
| 5 | Chiffrage | DPGF chiffrée, totaux par lot, prix et leur source, hypothèses |
| 6 | Variantes | ce que change une variante, ligne à ligne, avec l'écart chiffré |
| 7 | Offres et planning | offres reçues comparées, échéancier prévisionnel |
| 8 | Documents | livrables produits et leur rôle, glossaire, guide, contrôles, limites |

Un sélecteur de dossier en haut de page fait passer d'un DCE à l'autre sans recharger. Les
touches `1` à `8` changent d'étape ; l'adresse conserve l'étape et le sous-onglet
(`#/metre/validation`), donc un lien peut désigner un écran précis.

### 20.3 Le geste de visa appartient à l'utilisateur, dans la page

L'étape 4 « Validation » n'est pas une capture d'écran : chaque grandeur a une valeur
**modifiable**, un champ **motif**, et un bouton **viser**.

- Rien n'est pré-visé : le fichier livre les 36 grandeurs « à valider » ; les compteurs
  partent de 0 / 36.
- Une valeur qui s'écarte du calcul sans motif **ne peut pas être visée** (C36) : la page
  écrit pourquoi et refuse le visa.
- Changer une valeur **périme le visa** (C37) : la grandeur repasse « corrigée, à valider ».
- Revenir à la valeur calculée retire la correction.
- Les gestes sont conservés dans le navigateur (`localStorage`) et **exportables** :
  `Télécharger mes corrections (CSV)` produit `mes_corrections_metre_<dossier>.csv`
  (plan, page, local, grandeur, calculé, retenu, écart, motif, statut, date du visa).
- Le plan et le tableau des locaux prennent la couleur de l'**état effectif** : une pièce
  n'est verte que lorsque ses quatre grandeurs sont visées.

Ce que la page ne fait pas : elle ne recalcule pas la DPGF. Corriger un métré ici ne change
aucun montant — c'est le principe du **regard** (§19). Les valeurs de référence restent celles
du fichier, produites par le pipeline.

### 20.4 Contenu embarqué, contenu réel

La page embarque le résultat complet de `executer_dossier` pour chaque dossier exporté :
pièces, constats, DPGF, lignes insérées, totaux, variantes, offres, échéancier, livrables avec
leur rôle, annotations de plans, grandeurs, comparaison au regard, catalogue des 37 contrôles
et glossaire. Aucune valeur n'est inventée pour remplir un écran : une liste vide s'affiche
« aucune ligne », un prix absent s'affiche « à valider ».

### 20.5 Limites

- Page statique : pas d'exécution du pipeline depuis la page, pas de dépôt de pièce.
- Les visas et corrections vivent dans le navigateur ; le CSV est le seul canal de retour
  vers le dossier. Vider le stockage du navigateur les efface.
- Les images de plan sont converties en JPEG pour tenir dans un fichier unique : la
  géométrie reste exacte, la finesse d'impression d'origine est perdue.
- Un lien `#/etape/sous-onglet` désigne un écran, pas une donnée : si le dossier est
  régénéré avec d'autres pièces, l'écran peut être vide.

## 21. La plateforme comme poste de travail : déposer, chiffrer, viser (v0.10)

La page unique (§20) lisait des dossiers préparés. Un économiste, lui, arrive avec **son**
DCE. La v0.10 fait de la page le poste de travail : elle pilote le service local, qui reste
seul à calculer.

### 21.1 Deux modes, un seul fichier

| Mode | Origine de la page | Ce qu'elle peut faire |
| :-- | :-- | :-- |
| atelier | `http://127.0.0.1:8000/plateforme` (même origine) | dépôt, chiffrage, visa écrit sur le poste, livrables liés |
| lecture seule | `file:///…/plateforme_dce.html` | lecture, visa local, export CSV |

Le fichier autonome tente `GET /api/dossiers` sur `http://127.0.0.1:8000` (ou l'adresse
enregistrée). Succès → atelier ; échec → lecture seule, sans message d'erreur bloquant. En
mode atelier comme en lecture seule, aucune ressource distante n'est chargée : la seule
adresse de la page est celle de la machine de l'utilisateur.

### 21.2 Nouvelles routes

| Route | Rôle |
| :-- | :-- |
| `GET /plateforme` | sert le fichier unique (404 avec la commande d'export s'il manque) |
| `GET /api/dossiers` | dossiers de `data/` (démos comprises) et dépôts terminés |
| `GET /api/plateforme?dossier=<cle>` | charge des huit étapes, mémorisée tant que le dossier ne change pas |
| `GET /livrable?dossier=<cle>&nom=<f>` | un livrable, servi par nom, sans sortir du dossier |
| `POST /api/plans/grandeur` | corrige, vise, retire le visa d'**une** grandeur et réécrit les livrables de métré |

Les clés de dossier sont `data/<nom>` ou `job:<id>` (dépôt). La charge renvoie la clé
demandée, jamais le nom local : la page peut donc viser sans ambiguïté.

### 21.3 Le dépôt, fidèle ou assumé

`ingest_dce.preparer_dossier` distingue deux cas :

- **déjà au format de l'agent** (`CCTP_*.md`, `DPGF_vierge.csv`, `projet.json`) : copie à
  l'identique, plans dans `plans/`, annotations dans `annotations/`. Un test vérifie que le
  dossier déposé donne le **même** total (745 267,67 €) et le même nombre de lignes que le
  dossier rangé dans `data/` — sans cela, déposer un dossier changerait son chiffrage.
- **brut** : préparation (CCTP normalisé, DPGF relue, projet créé), et un avertissement le
  dit. Les plans sont conservés mais ne sont pas mét rés automatiquement : le relevé se
  dessine dans l'atelier.

### 21.4 Le visa écrit sur le poste

Le geste reste celui de l'utilisateur, et il laisse une trace :

- la page applique d'abord le geste en local (réponse immédiate), puis envoie
  `POST /api/plans/grandeur` (`viser`, `corriger`, `retirer`) ;
- le service écrit dans `annotations/*.json` via `metres_validation`, puis réécrit
  `metres_valides.csv`, `journal_metres.json`, `comparaison_metres_dpgf.csv` et la note ;
- la page recharge ensuite la charge du dossier : les deux états coïncident.

Si le geste n'atteint pas le poste, la page le dit et le geste reste valable localement
(export CSV) : aucune perte silencieuse.

### 21.5 Limites

- Le service n'a pas d'authentification : il écoute sur la machine, pas sur le réseau
  (usage local assumé).
- Le dessin du relevé reste dans l'atelier `/plans` : la page unique n'embarque pas d'éditeur
  de polygones, pour ne pas dupliquer une logique déjà testée.
- Le dépôt d'un CCTP sans couche texte (scan) ne peut pas être lu : la page l'affiche dans
  les pièces « non lues », l'agent ne devine pas.
- La charge d'un dossier est recalculée à chaque changement de pièce (mise en cache par date
  du fichier le plus récent) : un gros dossier prend quelques secondes à s'ouvrir.
