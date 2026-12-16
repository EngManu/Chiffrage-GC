# Agent économiste TCE — de la lecture d'un DCE au chiffrage, sans prix inventé

Un agent qui transforme un dossier de consultation (plans, CCTP, DPGF vierge) en
**DPGF chiffrée**, avec note d'hypothèses, analyse documentaire, métré relevé et validé,
comparaison des offres reçues et échéancier prévisionnel. Livré avec une **plateforme en un
seul fichier HTML** qui range tout le travail dans l'ordre d'une réponse à un DCE.

> **Principe directeur :** l'agent ne fixe jamais le prix de vente final et n'invente jamais
> un prix ni une quantité. Ce qu'il ne sait pas chiffrer sort en « à valider », jamais en
> estimation plausible. Le métré relevé est mis **au regard** de la DPGF : il ne la réécrit
> jamais.

**Ce que le dépôt contient**

| | |
| :-- | :-- |
| `src/agent_chiffrage/` | library + service HTTP local + générateurs de pages |
| `tools/` | exports (page unique, visualisation, paquet de livraison) |
| `data/` | quatre dossiers d'exemple exécutables hors ligne |
| `tests/` | 184 tests, dont le contrat d'autonomie de la page unique |
| `docs/` | spécification technique (§1 à §21) et captures d'écran |
| `out/plateforme/` | `plateforme_dce.html` — le fichier unique, régénéré |

**Trois idées qui tiennent tout le reste**

1. **Aucun prix sans source.** Une ligne de DPGF sans prix sourcé n'est pas estimée : elle
   sort « à valider » avec le point à lever.
2. **Aucune quantité sans relevé.** Le métré vient des plans annotés ou du quantitatif fourni ;
   ce qui manque est écrit, pas deviné.
3. **Le geste de validation appartient à l'utilisateur.** Le métré est livré à 0 % visé :
   corriger exige un motif (C36), changer une valeur périme le visa (C37), un écart au-delà
   de 15 % avec la DPGF se discute (C39).

**Les huit étapes de la plateforme**

`1 Réception` · `2 Pièces` · `3 Analyse` · `4 Métré` · `5 Chiffrage` · `6 Variantes` ·
`7 Offres et planning` · `8 Documents`

![Réception du DCE](docs/captures/v0.10/01_reception.png)

<p align="center">
  <img src="docs/captures/v0.10/15_atelier_plan.png" width="49%" alt="Métré : plan annoté">
  <img src="docs/captures/v0.10/12_atelier_motif_obligatoire.png" width="49%" alt="Métré : motif obligatoire">
</p>

**Démarrer en trois commandes**

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
PYTHONPATH=src python3 -m agent_chiffrage.cli --dossier exemple_reel_creche
```

Puis, pour la plateforme :

```bash
PYTHONPATH=src python3 tools/exporter_plateforme.py --out out/plateforme
# double-clic sur out/plateforme/plateforme_dce.html  (aucune ressource externe)

PYTHONPATH=src python3 -m agent_chiffrage.server --port 8000
# http://127.0.0.1:8000/plateforme   → atelier : déposer un DCE, le chiffrer, viser le métré
```

Détail du démarrage : [`DEMARRAGE.md`](DEMARRAGE.md). Spécification :
[`docs/SPECIFICATION_agent_economiste_TCE.md`](docs/SPECIFICATION_agent_economiste_TCE.md).

**État du projet**

- version `0.10.0`, `pytest` : 184 tests + 17 sous-tests, tous verts, sans réseau ;
- quatre dossiers rejouables hors ligne : crèche d'Arcis-sur-Aube (27 826,65 €),
  groupe scolaire (745 267,67 €), 30 logements (3 352 217,07 €), dossier incomplet ;
- aucune dépendance à un service en ligne : le LLM est optionnel, la lecture heuristique
  suffit à rejouer tous les exemples.

**Limites assumées** : pas de conformité réglementaire, pas de frais de chantier inventés,
lecture du CCTP heuristique hors ligne, pas de métré automatique depuis un PDF vectoriel
(le relevé se dessine ou se fournit), pas d'authentification sur le service local.

**Licence** : à préciser par l'auteur du dépôt (MIT ou Apache-2.0 conviennent à ce type
d'outil ; le fichier `LICENSE` n'est pas encore présent).

---

## Journal des versions

## Nouveautés v0.5 — l'interface explique le chiffrage

Cette version ne change **aucun chiffre** : elle rend le travail lisible par quelqu'un qui
n'est ni économiste ni conducteur de travaux.

- **Trois pages** : accueil (`/`), guide (`/guide`), catalogue des contrôles (`/controles`).
  Navigation identique partout, fil d'Ariane et **bouton retour sur chaque page et chaque
  section** — y compris pages d'attente, d'erreur et rapports HTML exportés.
- **Un bandeau d'état du dossier** en tête de chaque résultat : « prêt », « à vérifier »
  ou « à corriger », avec une phrase qui dit quoi faire ensuite.
- **Chaque indicateur est doublé d'une phrase en clair** (« si le nombre de lignes à
  valider est élevé, le total est mécaniquement bas : c'est un signal, pas une économie »).
- **Glossaire de 17 termes** (DCE, CCTP, DPGF, métré, DS, FG, PU, HT/TTC, TCE, fourchette
  de phase, « à valider », variante, ratio €/m², nomenclature 0–17, contrôle C…).
- **Catalogue des 26 contrôles** C01–C28 : intitulé, ce que le contrôle détecte, gravité.
  Chaque point du rapport porte l'un de ces codes, donc chaque alerte est explicable.
- **Limites assumées** en clair : ce que l'agent lit aujourd'hui, ce qu'il ne fait pas
  encore (analyse des offres, conformité réglementaire, prix de vente).
- **Aucune ressource externe** : CSS et JavaScript sont en ligne dans la page, le service
  fonctionne hors réseau. Vérifié par test (`tests/test_ui.py`).
- Correctif trouvé pendant la revue : la plage du récapitulatif de la feuille
  `Controles` devenait inversée en dessous de 7 alertes (`A5:A3`), ce qui faisait échouer
  le recalcul de vérification. La plage est désormais calculée sur les alertes réelles, et
  un dossier sans alerte écrit `0` au lieu d'une formule dégénérée.


## Nouveautés v0.6 — comparer des offres, projeter la dépense

La comparaison à l'état de l'art open source (OpenConstructionERP, IfcOpenShell/Ifc5D,
qto_buccaneer, pdf2takeoff) est consignée dans
[`docs/BENCHMARK_outils_similaires.md`](docs/BENCHMARK_outils_similaires.md) : ce qui a été
repris, ce qui a été refusé, et pourquoi.

- **Analyse comparative des offres** (`offres.py`) : chaque offre d'entreprise est lue
  (CSV/Excel, entêtes tolérants) puis comparée **ligne à ligne** à la DPGF de l'agent.
  Verdicts : `comparable`, `à examiner`, `haute`, `anormalement basse`, `non comparable`.
  Une ligne absente n'est jamais un prix nul ; une offre incomplète n'est jamais classée
  première. Trois contrôles de plus : **C29** (offre incomplète), **C30** (offre
  anormalement basse), **C31** (offre non comparable).
- **Échéancier prévisionnel** (`echeancier.py`) : répartition mensuelle du montant, mois de
  pointe, seuil des 80 %. Un `planning.csv` fourni est utilisé tel quel ; sinon l'hypothèse
  est écrite noir sur blanc. Cumuls et pourcentages restent des formules dans le classeur.
- **Base de prix Excel** : `bibliotheque_prix.xlsx` accepté en plus du CSV.
- Classeur : deux feuilles de plus (`Offres`, `Echeancier`), recalcul de vérification
  inchangé (0 écart), 115 tests.
- Interface : sections « Offres reçues » et « Échéancier » sur chaque résultat, deux
  sections de guide, quatre entrées de glossaire, trois contrôles au catalogue (29).


## Nouveautés v0.7 — dessiner sur les plans pour relever les caractéristiques

- **Relevé sur plans PDF** (`plans.py`, `plans_ui.py`, page `/plans`) : le plan est rendu
  page par page, l'échelle est lue dans le PDF ou calibrée sur une cote, puis l'économiste
  **dessine** les pièces (rectangle ou polygone), les linéaires, les ouvertures et les
  équipements. Les contours fermés lus dans le PDF sont **proposés** — jamais repris sans
  validation.
- **Note de caractéristiques** (`note_plans.md`) : surface, périmètre, murs nets (ouvertures
  déduites), plafond, plinthes, volumes, puis les **besoins process** par local — sol,
  peinture ou faïence, plafond, plinthes, éclairage, prises, sanitaires, ventilation — avec
  la règle appliquée et la **liste de ce qui reste à lever**.
- **Exports** : `caracteristiques_locaux.csv` (un local par ligne) et
  `plans_releves_annotes.csv` au **format des relevés de plans**, réutilisable par le métré.
- **Quatre contrôles de plus** : C32 (page sans échelle), C33 (local sans hauteur), C34
  (local sans revêtement), C35 (local sans équipement) — **33 contrôles** au total.
- **Page de résultat** : section « Plans annotés » avec le tableau des locaux, ce qui reste
  à lever et les quantités par lot ; lien direct pour reprendre le relevé.
- **Sans réseau, sans bibliothèque externe côté navigateur** : plan chargé par `<img>`,
  enregistrement par formulaire classique, aucune fenêtre `alert`/`prompt`.
- Dépendance nouvelle : **PyMuPDF** (lecture et rendu des PDF), facultative — sans elle,
  l'agent continue de fonctionner et la page de relevé le dit.
- Démonstration : un plan fictif (`data/exemple_reel_creche/plans/plan_rdc_demo.pdf`),
  9 pièces, 118 px/m, annoté — **161,99 m²** relevés, 62 besoins déduits, 3 à lever.

## Nouveautés v0.8 — le métré est modifiable, soumis à validation, et mis au regard

- **Chaque grandeur est modifiable** : surface au sol, surface de murs, surface de plafond,
  linéaire de plinthes. On corrige la valeur retenue, la valeur **calculée reste affichée**
  à côté avec l'écart — la trace du relevé sur plan n'est jamais écrasée.
- **Le motif est obligatoire** : une correction sans explication sort en **C36**. C'est le
  motif qui rend la note défendable en réunion de mise au point.
- **Visa grandeur par grandeur** : nom et date. Une valeur modifiée après le visa repasse
  **« à revalider »** (C37) — aucun visa périmé n'est présenté comme valable. Quatre états :
  à valider, corrigée à valider, validée, à revalider. Sur le plan de démonstration :
  **36 grandeurs** à viser (4 par pièce, 9 pièces).
- **Le métré ne touche jamais la DPGF** : il est **mis au regard** des quantités du dossier,
  lot par lot et par unité. Quatre lectures — concordant, écart à examiner (> 15 %), lot
  hors périmètre de la DPGF, aucun relevé sur ce lot — et un contrôle **C39** pour les écarts
  notables. Un écart se discute ; il ne se corrige pas tout seul.
- **Page `/plans/validation`** : le récapitulatif complet, grandeur par grandeur (calculé,
  retenu, écart, motif, statut, qui a validé et quand), puis le tableau du regard sur la
  DPGF. Trois exports : `metres_valides.csv`, `journal_metres.json`,
  `comparaison_metres_dpgf.csv`.
- **Note de caractéristiques enrichie** : colonne *État* par local, tableau
  calculé / retenu / écart / motif par grandeur, et §5 « Au regard de la DPGF ».
- **Quatre contrôles de plus** (C36 à C39) — **37 contrôles** au total.
- Chiffrages **inchangés** : 27 826,65 € · 745 267,67 € · 3 352 217,07 €. **166 tests**.

## Nouveautés v0.9 — la plateforme : un fichier HTML pour répondre à un DCE

`out/plateforme/plateforme_dce.html` : **un seul fichier** (426 Ko), sans serveur ni réseau,
qui range tout le travail dans l'ordre d'une réponse à un DCE.

```bash
PYTHONPATH=src python3 tools/exporter_plateforme.py --out out/plateforme
# -> out/plateforme/plateforme_dce.html   (trois dossiers, huit étapes)
PYTHONPATH=src python3 tools/exporter_plateforme.py --dossier demo_sans_lots
# -> out/plateforme/plateforme_dce_demo_sans_lots.html
```

- **Huit étapes** : Réception · Pièces · Analyse · Métré · Chiffrage · Variantes · Offres et
  planning · Documents. Rail avec compteurs, sous-onglets par étape, raccourcis `1` à `8`,
  sélecteur de dossier, adresse partageable (`#/metre/validation`).
- **Métré visible et modifiable** : plan annoté (image + polygones colorés par état de visa),
  locaux, puis validation grandeur par grandeur : valeur retenue éditable, motif obligatoire
  en cas d'écart (C36), visa périmé si la valeur change (C37), export
  `mes_corrections_metre_<dossier>.csv`.
- **Rien n'est pré-visé** : la page part de 0 / 36 et c'est le geste de l'utilisateur qui crée
  le visa.
- **Aucune ressource externe** : pas de `http://`, pas de CDN, pas de police distante — un
  test le vérifie.

## Nouveautés v0.10 — la plateforme pilote l'agent local

La page unique ne se contente plus d'afficher des dossiers : elle **travaille** sur les vôtres.

```bash
PYTHONPATH=src python3 -m agent_chiffrage.server --port 8000
# puis : http://127.0.0.1:8000/plateforme
```

- **Déposer un DCE** depuis l'étape 1 : CCTP, DPGF, prix, quantitatif, plans, variantes. Le
  service range, lit, chiffre et écrit les livrables ; la progression s'affiche dans la page.
- Un dossier **déjà au format de l'agent** est repris **à l'identique** (même chiffrage que
  dans `data/`) ; un DCE brut est préparé et le dit.
- Les **plans et leurs annotations sont conservés** au dépôt : un dossier déposé a donc son
  métré, ses 36 grandeurs, et rien n'est inventé.
- Le **visa du métré est écrit sur le poste** (`annotations/*.json`, livrables de métré
  réécrits), toujours grandeur par grandeur, motif obligatoire (C36), visa périmé si la
  valeur change (C37).
- Les **livrables sont cliquables** : le nom ouvre le fichier réel du dossier.
- La page s'ouvre aussi par double-clic : elle cherche l'agent sur `127.0.0.1:8000`, s'y
  connecte si elle le trouve, et reste en lecture seule sinon — sans erreur ni ressource
  externe.

Nouvelles routes du service : `/plateforme`, `/api/dossiers`, `/api/plateforme?dossier=…`,
`/livrable?dossier=…&nom=…`, `POST /api/plans/grandeur`.

## Démarrage rapide

```bash
# dossier d'exemple 30 logements (générique, 14 lots)
PYTHONPATH=src python3 -m agent_chiffrage --racine . --dossier exemple_dce --out out/exemple_dce --llm offline

# dossier réel : crèche d'Arcis-sur-Aube, lot 02 façades (dossier pédagogique Éduscol)
bash tools/run_exemple_creche.sh

# avec un LLM pour la lecture du CCTP (aucune autre partie du pipeline ne change)
export AGENT_API_KEY=...          # compatible OpenAI / Mistral / vLLM / Ollama
export AGENT_MODEL=gpt-4.1-mini
PYTHONPATH=src python3 -m agent_chiffrage --racine . --out out --llm llm
```

Dépendances : Python ≥ 3.12 (le code utilise les f-strings de Python 3.12), `openpyxl` (classeur), `requests` (uniquement si LLM).

Les libellés d'ouvrages des jeux de données et des sorties sont volontairement en ASCII
(sans accents) : c'est une contrainte fréquente des imports CSV vers les outils de DPGF
et les ERP. La normalisation du moteur (accents, casse, ponctuation) est insensible à
cette question : un CCTP accentué est lu de la même façon.

## Le classeur : Métré, Ressources, DPGF reliés par formules

Le livrable principal n'est pas une DPGF figée, c'est un **modèle de calcul** à sept
feuilles. Toute cellule issue d'une opération contient une formule : rien n'est recopié à
la main.

| Feuille | Rôle | Formules clés |
| :-- | :-- | :-- |
| `Notice` | paramètres nommés : FG, marge, TVA, surface de plancher, incertitude de phase, seuil de confiance | tout le classeur en dépend |
| `DPGF` | quantités et prix appelés par formule | `SUMIFS` → `Metre`, `INDEX/MATCH` → `Ressources`, P.U. vente `=DS×(1+FG/100)×(1+MARGE/100)`, montant, statut, sous-totaux, total |
| `Synthese` | ventilation par lot et indicateurs | `SUMIF`, parts, ratio €/m², total minoré/majoré, TVA, TTC |
| `Metre` | **une ligne par élément de plan** : descriptif, dimensions, déduction, coefficient de perte, **commentaire du cas particulier**, formule de calcul | `=ROUND(Nb×L×H − déduction; 2)`, `=ROUND(brut×(1+perte); 2)` |
| `Ressources` | bibliothèque de prix + **colonne de saisie** pour valider un P.U. | `DS calculé = D+E+F`, `DS retenu = SI(saisi; saisi; calculé)` |
| `Controles` | contrôles C01 → C17 avec gravité | — |
| `Hypotheses` | ce que l'agent a supposé, et ce qu'il n'a pas fait | — |

Trois usages concrets :

1. **contester une quantité** → feuille `Metre`, colonne de la dimension ; la DPGF et le
   total se recalculent ;
2. **valider un prix unitaire** → feuille `Ressources`, colonne H ; idem ;
3. **changer une hypothèse d'entreprise** (FG, marge, TVA, incertitude) → feuille `Notice`.

Deux fichiers sont écrits : `DPGF_chiffree.xlsx` (formules, recalcul forcé à l'ouverture)
et `DPGF_chiffree_valeurs.xlsx` (mêmes feuilles, valeurs figées pour l'archivage).

## Ce que produit une exécution

| Livrable | Contenu |
| :-- | :-- |
| `DPGF_chiffree.xlsx` | classeur de travail : Métré, Ressources, DPGF, Synthèse, Notice, Contrôles, Hypothèses |
| `DPGF_chiffree_valeurs.xlsx` | même classeur en valeurs figées |
| `DPGF_chiffree.csv` | DPGF chiffrée, exploitable en import |
| `note_hypotheses.md` | périmètre, base de prix, hypotheses de métré, incertitude de phase, ce que l'agent n'a pas fait |
| `points_a_valider.csv` | liste des points à trancher, par gravité, avec décision attendue |
| `rapport_controles.md` | rapport de contrôles C01 → C17 |
| `tracabilite_metre.csv` | traçabilité inverse : chaque quantité → élément de plan |
| `note_decision.md` | note de décision : ce que l'agent décide, ce qu'il refuse de décider |
| `journal_execution.json` | journal auditable : étapes, rapprochements, alertes, garde-fous |
| `verification_classeur.md` | recalcul indépendant des formules, cellule par cellule, avec écart |
| `comparaison_avec_le_corrige.md` | (dossier réel) écart aux quantités du corrigé Éduscol |
| `rapport_analyse.md` | **rapport d'analyse documentaire** : incohérences CCTP / plans / DPGF, pièces non exploitables, DPGF fournie → produite |
| `rapport_variantes.md` | **présentation des variantes** : chaque écart rattaché à une ligne, lignes ajoutées signalées |
| `rapport_agent.html` | rapport de synthèse autonome (aucune ressource externe) |

Le classeur porte en plus les feuilles **Analyse** (constats par pièce, diff DPGF) et
**Variantes** (une section par variante), et la colonne 14 de la feuille DPGF
« Origine de la ligne » : les **lignes insérées** par l'agent y sont **surlignées en vert**
(`D8F0DC`), les quantités recalculées en jaune, les lignes hors CCTP en rouge.

## Service HTTP local

```bash
PYTHONPATH=src python3 -m agent_chiffrage.server --port 8000
# puis ouvrir http://localhost:8000
```

L'interface, en une page, fait trois choses et rien d'autre :

1. **déposer un DCE** (glisser-déposer) — CCTP `.pdf/.md/.txt`, DPGF `.xlsx/.xls/.csv`,
   quantitatif de plans `.csv`, bibliothèque de prix `.csv`, `projet.json`, `variantes.csv` ;
2. **suivre l'exécution** étape par étape (lecture des pièces, décomposition, métré,
   chiffrage, contrôles, analyse, livrables) ;
3. **lire le résultat** : synthèse, rapport d'analyse documentaire (chaque point localisé
   sur une pièce, avec gravité et action attendue), diff DPGF fournie → produite avec les
   lignes insérées surlignées, DPGF chiffrée, variantes présentées, livrables à télécharger.

Trois dossiers de démonstration sont lançables en un clic depuis la page d'accueil
(crèche complète, dossier volontairement incomplet, dossier générique 30 logements).

Le service ne se connecte à rien : `http.server` de la bibliothèque standard, aucune
dépendance, aucun envoi de vos pièces à l'extérieur. Les travaux sont écrits dans
`out/jobs/<id>/` (dépôt reçu + livrables) et l'historique est propre au processus.

## Page autonome : tester et visualiser sans serveur

```bash
PYTHONPATH=src python3 tools/exporter_visualisation.py
# -> out/visualisation/rapport_interactif.html   (un seul fichier, ~90 Ko)
```

Un **instantané** de trois exécutions réelles (crèche, dossier incomplet, dossier
générique) dans une page HTML unique : styles et script en ligne, données embarquées en
JSON, **aucune ressource externe**. Elle s'ouvre par double-clic, fonctionne hors réseau,
s'imprime en PDF, et se lit aussi bien dans un aperçu que dans un navigateur.

On y trouve six vues : synthèse (KPI, points à trancher, répartition des gravités,
variantes), analyse documentaire (filtres par gravité et par pièce, recherche pleine texte),
DPGF fournie → produite (isolant les seules lignes insérées), DPGF chiffrée (statuts,
source de chaque prix), variantes (écarts ligne à ligne) et pièces & livrables.

Chaque travail lancé depuis le service produit aussi sa propre page autonome
(`rapport_interactif.html`), téléchargeable depuis la page de résultat.

## Structure

```
agent-chiffrage-tce/
├── docs/SPECIFICATION_agent_economiste_TCE.md   fiche de spécification
├── docs/schema_pipeline.svg                     schéma du pipeline
├── src/agent_chiffrage/
│   ├── core.py          modèles (Ouvrage, Projet, Alerte) et formats français
│   ├── ingest.py        étape 0 — lecture DCE, bibliothèque, relevés de plans
│   ├── decompose.py     étape 1 — CCTP → ouvrages élémentaires + rapprochement prix
│   ├── metre.py         étape 2 — moteur de métré (métreurs enregistrés)
│   ├── pricing.py       étape 3 — déboursé sec → prix de vente proposé
│   ├── controls.py      étape 4 — contrôles de cohérence C01 à C17
│   ├── deliverables.py  étape 5 — écriture de tous les livrables
│   ├── workbook.py      classeur 7 feuilles reliées par formules
│   ├── verify.py        recalcul indépendant du classeur et comparaison au moteur
│   ├── report.py        rapport HTML autonome
│   ├── llm.py           adaptateur LLM optionnel (compatible /chat/completions)
│   └── cli.py           ligne de commande
├── data/
│   ├── bibliotheque/bibliotheque_prix.csv       prix sourceés (déboursé sec)
│   ├── referentiels/ratios_lots.csv             bandes de part par lot
│   ├── referentiels/ratios_globaux.csv          fourchettes €/m², pertes
│   ├── exemple_dce/                             dossier d'exemple (30 logements + process CU/ECS)
│   ├── demo_sans_lots/                          CCTP unique sans découpage en lots (nomenclature 0 à 17)
│   └── exemple_reel_creche/                     dossier réel : crèche d'Arcis-sur-Aube, lot 02
│       ├── sources/                             CCTP, plans de DCE, DPGF corrigée, rapport de métré
│       ├── plans_releves.csv                    relevés reconstitués depuis le rapport de métré
│       ├── DPGF_vierge.csv, bibliotheque_prix.csv
├── tools/generer_releves_plans.py               génère le quantitatif de plans de l'exemple
├── tools/comparer_corrige.py                    compare le chiffrage au corrigé Éduscol
├── tools/run_exemple_creche.sh                  exécution complète du dossier réel
└── tests/test_agent.py                          tests de non-régression
```

## Étendre l'agent

* **Ajouter un ouvrage** : une ligne dans `bibliotheque_prix.csv` (code, désignation,
  alias, unité, fournitures, main d'œuvre, matériel, **code métreur**, taux de perte, source).
* **Ajouter une règle de métré** : une fonction dans `metre.py`, enregistrée dans
  `METREURS` et `METREUR_CATEGORIES`, puis référencée par `code_metreur`.
* **Ajouter un contrôle** : une fonction dans `controls.py` avec un code stable `Cxx`,
  branchée dans `executer_controles`.
* **Brancher un LLM** : `AGENT_API_KEY` + `AGENT_MODEL` ; le prompt est isolé dans
  `llm.py`. Le reste du pipeline reste déterministe.

## Dossiers sans découpage en lots (nomenclature 0 à 17)

Un DCE peut arriver en **CCTP unique**, sans titre de lot et avec une DPGF sans colonne
« lot ». L'agent applique alors la nomenclature de référence **0 à 17** (0 préparation,
1 gros œuvre, … 17 VRD & espaces verts), et seulement dans ce cas :

- si le dossier apporte son propre découpage (titres `# LOT`, colonne lot DPGF, ou
  `hypotheses.lots` dans `projet.json`), **rien n'est modifié** ;
- sinon chaque article est rattaché par mots-clés, la **désignation primant** sur la
  description ; un article non classable reste au lot **99 « à rattacher »** et l'analyse
  le signale ;
- les bandes de parts par lot du référentiel (14 lots) ne sont pas comparées : le contrôle
  **C20** le dit au lieu de produire de fausses alertes ;
- la décision est tracée dans la feuille **Analyse** du classeur (bloc « Cadre de lots »,
  montants par `SUMIF`), dans le rapport HTML et dans la page de visualisation.

Démonstration : `data/demo_sans_lots/` (22 articles, 14 lots attribués, 745 267,67 € HT).

```bash
PYTHONPATH=src python3 -m agent_chiffrage --racine . --dossier demo_sans_lots --out out/demo_sans_lots --llm offline
```

## Le dossier d'exemple réel

`data/exemple_reel_creche/` : crèche d'Arcis-sur-Aube (A1184), **lot 02 « gros œuvre –
façades »**, dossier pédagogique « Quantitatif façades » publié par la STI d'Éduscol
(ressource n° 15847 ; MOA CC Arcis-Mailly-Ramerupt, MOE TDA architectes, BET GECIBAT).
Usage pédagogique, source citée dans tous les livrables.

Ce que le dossier contient réellement : CCTP du lot 02, plans de DCE, DPGF vierge, DPGF
corrigée, rapport de métré QuoterPlan (surfaces brutes, déductions, tableaux de baies).

Ce qui est reconstitué et signalé comme tel : `plans_releves.csv` (surfaces et linéaires
repris du rapport de métré, un élément par façade et par teinte), `bibliotheque_prix.csv`
(ordres de grandeur 2026 fournitures + main d'œuvre, **à valider par l'entreprise**).

Ce que la comparaison démontre : les 8 quantités du corrigé sont reproduites **au centime**
(`comparaison_avec_le_corrige.md`), et les 2 lignes du lot que le dossier ne quantifie pas
(02.2.2.11, 02.2.2.12) sortent en « à valider » avec un contrôle bloquant — elles ne sont
pas comblées.

## Tests

```bash
PYTHONPATH=src python3 -m pytest tests -q      # ou : PYTHONPATH=src python3 tests/test_agent.py
```

21 tests couvrent : aucun prix sans source, aucune quantité inventée, somme des lignes =
total, signalements attendus, quantités conformes au corrigé Éduscol, structure et formules
du classeur, recalcul indépendant sans écart, complétude des livrables.
