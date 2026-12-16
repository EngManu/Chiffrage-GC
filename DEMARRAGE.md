# Comment activer l'agent — démarrage en 5 minutes

L'agent n'est **pas un service en ligne** : c'est un programme Python que vous lancez
vous-même. Il n'a besoin d'aucun compte, d'aucune clé, d'aucun réseau pour fonctionner
(mode `offline`). Le LLM n'est qu'une option de lecture du CCTP.

Ce qui est dans le Drive est le **résultat** (classeurs, notes, contrôles). Ce qui
« active » l'agent est le code : `agent_chiffrage_prototype_v0.8.zip`.

---

## 1. Prérequis

| Élément | Version | Remarque |
| :-- | :-- | :-- |
| Python | ≥ 3.12 | `python3 --version` |
| openpyxl | ≥ 3.1 | écriture du classeur |
| requests | ≥ 2.31 | uniquement si vous activez le LLM |
| formulas | ≥ 1.3 | optionnel : recalcul de vérification du classeur |

```bash
pip install openpyxl requests formulas pymupdf
```

## 2. Activer (mode sans réseau, celui qui a produit les livrables)

```bash
unzip agent_chiffrage_prototype_v0.8.zip
cd agent-chiffrage-tce

# dossier réel : crèche d'Arcis-sur-Aube, lot 02 façades
PYTHONPATH=src python3 -m agent_chiffrage --racine . --dossier exemple_reel_creche --out out/creche --llm offline

# ou le dossier générique 30 logements (14 lots)
PYTHONPATH=src python3 -m agent_chiffrage --racine . --dossier exemple_dce --out out/exemple_dce --llm offline

# ou un CCTP unique, sans aucun découpage en lots : la nomenclature 0 à 17 s'applique
PYTHONPATH=src python3 -m agent_chiffrage --racine . --dossier demo_sans_lots --out out/demo_sans_lots --llm offline
```

Le script `tools/run_exemple_creche.sh` fait la même chose et ajoute la comparaison au
corrigé Éduscol.

Durée : **moins de 5 secondes** par dossier. Sorties dans `out/creche/` : classeur
7 feuilles, classeur valeurs, CSV, note de décision, note d'hypothèses, points à valider,
rapport de contrôles, traçabilité, vérification, journal, rapport HTML.

---

## 2 bis. L'interface : trois pages, un bouton retour partout (v0.5)

Le prototype n'est pas seulement un exécutable : c'est aussi une interface locale qui
explique ce qu'elle fait. Aucune connaissance du BTP n'est nécessaire pour la parcourir.

```bash
PYTHONPATH=src python3 -m agent_chiffrage.server --port 8000
# puis ouvrir localhost:8000 dans le navigateur
```

| Page | Adresse | Ce qu'on y trouve |
| :-- | :-- | :-- |
| Accueil | `/` | dépôt guidé (glisser-déposer), 4 dossiers de démonstration en un clic, historique de la session, « pour qui », glossaire, questions fréquentes |
| Guide | `/guide` | parcours en 9 étapes, comment lire un résultat, les 6 règles de l'agent, nomenclature 0–17, glossaire complet (17 termes), limites assumées, FAQ |
| Contrôles | `/controles` | les 26 contrôles C01–C28 : ce que chacun détecte et sa gravité |
| Résultat | `/jobs/<id>` | bandeau d'état du dossier (prêt / à vérifier / à corriger), total et fourchette expliqués en clair, sommaire, analyse, DPGF comparée, variantes, livrables, glossaire |
| Rapport autonome | `/jobs/<id>/f/rapport_interactif.html` | la même synthèse dans un seul fichier HTML, ouvrable sans le service |

Chaque page possède une navigation commune (Accueil · Guide · Contrôles), un fil
d'Ariane et un retour explicite : il n'existe aucune page sans issue. Les liens sont de
simples `<a href>` : ils fonctionnent même si le JavaScript est bloqué.


---

## 2 ter. Comparer des offres et projeter la dépense (v0.6)

Deux modules de plus, tous deux utilisables sans réseau :

### Comparer les offres reçues

Placer les offres dans `data/<dossier>/offres/`, **un fichier par entreprise** (CSV « ; »
ou Excel) :

```
lot;ref_cctp;designation;unite;quantite;prix_unitaire
02;2.3.1;Echafaudage;m2;332,93;25,34
```

À l'exécution, l'agent produit `analyse_offres.md`, `comparaison_offres.csv` et la feuille
`Offres` du classeur : total par entreprise, écart à la DPGF de l'agent, verdict
(`comparable`, `à examiner`, `haute`, `anormalement basse`, `non comparable`), lignes
manquantes, prix hors seuil, et classement **restreint aux offres de périmètre identique**.
Trois contrôles de plus : C29 (offre incomplète), C30 (offre anormalement basse),
C31 (offre non comparable).

### Échéancier prévisionnel

- Avec un `planning.csv` (`lot;mois_debut;duree_mois`) : il est utilisé tel quel.
- Sans planning : hypothèse explicite (lots enchaînés, durée proportionnelle au poids,
  répartition uniforme), écrite en tête du document.

Livrables : `echeancier.md`, `echeancier_previsionnel.csv`, feuille `Echeancier`
(cumuls et pourcentages en formules), et une courbe mensuelle dans la page de résultat.

### Base de prix au format Excel

`bibliotheque_prix.xlsx` est désormais accepté comme `bibliotheque_prix.csv` (mêmes
colonnes, entêtes tolérants).


---

## 2 quater. Relever directement sur les plans (v0.7)

Ouvrez **`/plans`** dans le navigateur. Aucun plan n'est envoyé à l'extérieur : le PDF est lu
et rendu localement par PyMuPDF, l'annotation est un fichier JSON à côté du dossier.

### Déposer un plan

Placez les plans dans `data/<dossier>/plans/` (PDF, PNG ou JPG). Le sélecteur de la page
liste les dossiers qui en contiennent.

### Relever

1. **Calibrer l'échelle.** Choisissez l'outil « Calibrer », tracez un segment sur une cote
   connue du plan, saisissez la longueur réelle. Si le PDF contient « 1/50 » ou « éch.
   1:100 », l'agent le lit et propose déjà l'échelle.
2. **Dessiner les pièces.** Rectangle (glisser) ou polygone (clic par angle). Les contours
   fermés lus dans le PDF sont proposés dans le panneau de gauche : un clic les ajoute.
3. **Qualifier.** Type de local, hauteur sous plafond, revêtements de sol, de murs et de
   plafond, plinthes oui/non, ouvertures (portes, fenêtres, baies, trappes) et équipements
   (luminaires, prises, sanitaires, points d'eau, ventilation, chauffage).
4. **Dessiner les linéaires** (cloisons, gaines, allèges) avec l'outil « Linéaire ».
5. **Enregistrer.** La note `note_plans.md` est réécrite, avec `caracteristiques_locaux.csv`
   et `plans_releves_annotes.csv` (format des relevés de plans).

Raccourcis : `S` sélection, `R` rectangle, `P` polygone, `L` linéaire, `C` calibration,
`X` suppression, `Entrée` termine un tracé, `Échap` l'annule. Zoom : boutons `−`, `+`,
`Ajuster` ; la scène défile quand le plan est agrandi.

### Ce que la note contient

Un tableau par local (surface, périmètre, murs nets, plafond, plinthes, ouvertures), le
détail de chaque calcul, les **besoins déduits** (sol, peinture ou faïence, plafond, plinthes,
éclairage, prises, sanitaires, ventilation) avec la règle appliquée, les quantités consolidées
par lot de la nomenclature, la liste de ce qui reste à lever, et les hypothèses.

### Contrôles ajoutés

| Code | Ce qu'il détecte |
| :-- | :-- |
| **C32** | page annotée sans échelle : surfaces fausses |
| **C33** | local sans hauteur : murs incalculables |
| **C34** | local sans revêtement déclaré : aucun besoin déductible |
| **C35** | local sans aucun équipement relevé : utilités à chiffrer |


## 2 quinquies. Corriger, viser et mettre au regard le métré (v0.8)

Sur **`/plans`**, sélectionnez une pièce : le panneau **« Mesures — modifiables et à
valider »** donne les quatre grandeurs (sol, murs, plafond, plinthes).

### Corriger une grandeur

1. Tapez la valeur retenue dans le champ. La valeur **calculée reste affichée** au-dessus
   (`calculé : 56,00 m²`) : vous voyez toujours ce que le plan a donné et ce que vous retenez.
2. Un champ **motif** apparaît dès que la valeur s'écarte du calcul. Écrivez-le (« trémie et
   gaine technique déduites ») : sans motif, le contrôle **C36** sort en majeur.
3. *Reprendre le calcul* efface la correction et le visa de cette grandeur : c'est le retour
   au plan, pas une suppression.

### Viser

- *Valider cette pièce* vise les quatre grandeurs ; *Tout valider* vise toutes les pièces de
  la page. Le nom du signataire se saisit dans **« Visa apposé par »** (par défaut :
  « économiste ») ; la date est celle du poste de travail.
- Une valeur modifiée **après** le visa repasse « **à revalider** » (C37) : aucun visa périmé
  n'est présenté comme valable.
- Le compteur en haut de page dit combien de grandeurs restent à valider (au départ : 36 sur
  le plan de démonstration).

### Le regard sur la DPGF

Ouvrez **`/plans/validation`** (bouton *Récapitulatif*). La page donne :

| Bloc | Contenu |
| :-- | :-- |
| Tuiles | grandeurs validées / total, reste à valider, état d'ensemble |
| Grandeur par grandeur | calculé, retenu, écart, motif, statut, qui a visé et quand |
| Au regard de la DPGF | quantités du dossier et du relevé, lot par lot et par unité, avec la lecture |

Le métré **n'entre jamais** dans la DPGF : il est comparé. Un écart de plus de **15 %** sort
en **C39** — à instruire avec le maître d'œuvre, jamais corrigé d'office. « Lot hors
périmètre DPGF » n'est pas une erreur : le plan relève plus que la consultation.

Trois exports accompagnent la note : `metres_valides.csv` (une ligne par grandeur),
`journal_metres.json` (les événements de correction et de visa) et
`comparaison_metres_dpgf.csv` (le regard, lot par lot).

Dossier pour le voir en vrai : **`demo_sans_lots`** — le relevé d'un seul niveau y est
comparé à une DPGF tous niveaux : les écarts sont réels, et l'écran le dit sans les corriger.

## 2 sexies. La plateforme en un seul fichier (v0.9)

Pour remettre une réponse complète, sans lancer de service :

```bash
PYTHONPATH=src python3 tools/exporter_plateforme.py --out out/plateforme
# -> out/plateforme/plateforme_dce.html   (un seul fichier, ~426 Ko)
```

Double-cliquez le fichier : il s'ouvre dans le navigateur, sans réseau.

1. **Choisir le dossier** en haut de page (crèche, groupe scolaire, dossier générique).
2. **Suivre les huit étapes** du rail, ou les touches `1` à `8` : Réception, Pièces, Analyse,
   Métré, Chiffrage, Variantes, Offres et planning, Documents.
3. **Métrer** (étape 4) : cliquez une pièce du plan, ses quatre grandeurs s'affichent.
   Corrigez la valeur retenue, écrivez le **motif** de l'écart, puis cliquez **viser**.
   Sans motif, la page refuse le visa (C36) ; changer une valeur périme le visa (C37).
4. **Emporter vos gestes** : bouton *Télécharger mes corrections (CSV)* dans l'onglet
   Validation — le fichier reprend vos valeurs, motifs et dates de visa.
5. **Rien n'est pré-visé** : la page part de 0 / 36. Ce sont vos clics qui créent les visas,
   et ils restent dans votre navigateur.

Les montants affichés sont ceux du pipeline : corriger un métré ne change pas la DPGF, le
métré reste **au regard**.

## 2 septies. La plateforme qui pilote l'agent (v0.10)

```bash
PYTHONPATH=src python3 -m agent_chiffrage.server --port 8000
```

Ouvrez ensuite **http://127.0.0.1:8000/plateforme** : c'est le même fichier
`out/plateforme/plateforme_dce.html`, servi par le service, donc connecté.

1. **Étape 1 → Poste de travail** : *Déposer un DCE*. Choisissez le dossier de votre marché
   puis *Chiffrer ce dossier* : la progression s'affiche, et le dossier apparaît en tête de
   page avec ses pièces, ses constats et son métré.
2. **Étape 4 → Validation** : corrigez une valeur, écrivez le **motif**, puis **visez**.
   En atelier, le visa est écrit sur le poste ; les livrables de métré sont réécrits.
3. **Étape 4 → Plans** : bouton *Dessiner le relevé sur ce plan* — le tracé se fait dans
   l'atelier (`/plans?dossier=…`), les grandeurs reviennent dans la page.
4. **Étape 8 → Livrables** : chaque nom ouvre le fichier réel du dossier.

Le fichier ouvert par double-clic fonctionne aussi : il cherche l'agent sur
`127.0.0.1:8000`, s'y connecte s'il le trouve, et reste en lecture seule sinon.

## 3. Activer le LLM (option — lecture sémantique du CCTP)

Le LLM ne sert **qu'à lire le CCTP** et à en extraire les ouvrages élémentaires. Le métré,
le chiffrage et les contrôles restent déterministes : c'est ce qui garde le résultat
auditable. N'importe quelle API compatible `/chat/completions` convient (OpenAI, Mistral,
Azure OpenAI, vLLM, Ollama local).

```bash
export AGENT_API_KEY="sk-..."
export AGENT_MODEL="gpt-4.1-mini"            # facultatif (défaut : gpt-4.1-mini)
export AGENT_BASE_URL="https://api.openai.com/v1"   # facultatif
# Ollama local, exemple : AGENT_BASE_URL=http://localhost:11434/v1  AGENT_API_KEY=ollama

PYTHONPATH=src python3 -m agent_chiffrage --racine . --dossier exemple_reel_creche --out out/creche --llm llm
```

Trois modes, à choisir avec `--llm` :

| Mode | Comportement |
| :-- | :-- |
| `offline` | parseur déterministe, aucun réseau (recommandé pour reproduire les livrables) |
| `auto` (défaut) | LLM si `AGENT_API_KEY` est présente, sinon repli heuristique |
| `llm` | force le LLM (repli heuristique si l'appel échoue, l'échec est tracé) |

Le mode utilisé est écrit dans le rapport, dans la note d'hypothèses et dans
`journal_execution.json` (`lecture_cctp`).

## 3 bis. Ouvrir l'interface web (le plus simple)

```bash
PYTHONPATH=src python3 -m agent_chiffrage.server --port 8000
```

Puis ouvrir **http://localhost:8000** dans un navigateur. Trois gestes :

1. glisser les pièces du DCE dans la zone de dépôt (CCTP, DPGF, plans/quantitatif,
   bibliothèque de prix, `projet.json`, `variantes.csv` — tout ou partie) ;
2. cliquer sur **Analyser et chiffrer** ; la page suit les étapes ;
3. lire le **rapport d'analyse** (incohérences par pièce, lignes insérées surlignées en
   vert), la **DPGF chiffrée**, les **variantes** présentées, puis télécharger le classeur.

Sans aucun fichier à portée de main, le bouton **Lancer** d'un dossier de démonstration
montre la même chose en trois secondes.

### Voir le résultat sans lancer le service

```bash
PYTHONPATH=src python3 tools/exporter_visualisation.py
```

ouvre `out/visualisation/rapport_interactif.html` : une page HTML autonome (un seul
fichier, aucune ressource externe) qui présente trois exécutions réelles — synthèse,
analyse documentaire filtrable, DPGF fournie → produite avec les lignes insérées
surlignées, DPGF chiffrée, variantes. Idéale pour montrer le résultat à quelqu'un sans
installer quoi que ce soit. Le port se change avec `--port`, l'écoute avec
`--hote` (par défaut `0.0.0.0`, donc accessible depuis une autre machine du réseau local).

## 4. Activer sur VOS dossiers

Créez `data/<votre_dossier>/` avec cinq fichiers — c'est tout le contrat d'entrée :

| Fichier | Contenu |
| :-- | :-- |
| `CCTP_lot02_facades.md` | le CCTP en texte normalisé : titres `# LOT 02`, `### Article 2.3.1`, `Unite : m2`, `Mode de mesurage : ...` |
| `DPGF_vierge.csv` | `lot;ref_cctp;designation;unite;quantite;prix_unitaire` (quantités vides) |
| `plans_releves.csv` | le quantitatif de plans : `batiment;element_id;niveau;categorie;designation;surface_m2;lineaire_ml;hauteur_m;nb_unites;nb_ouvertures;surface_ouvertures_m2` |
| `bibliotheque_prix.csv` | vos prix : `code_ouvrage;designation;aliases;lot;unite;fournitures_eur;main_oeuvre_eur;materiel_eur;code_metreur;taux_perte_pct;parametres;source;date_maj` |
| `projet.json` | phase, coefficients FG/marge/TVA, incertitude, hypothèses, bâtiments, surfaces |

Puis :

```bash
PYTHONPATH=src python3 -m agent_chiffrage --racine . --dossier <votre_dossier> --out out/<votre_dossier> --llm auto
```

Le `code_metreur` relie chaque prix à une règle de métré (`METREURS` dans `metre.py`).
S'il n'existe pas encore, l'ouvrage sort en « non métré » : c'est volontaire, l'agent
n'invente pas de quantité. Pour ajouter une règle : une fonction + une ligne dans
`METREURS` et `METREUR_CLASSIFICATION`, puis son code dans la bibliothèque.

## 5. Vérifier que ça tourne

```bash
PYTHONPATH=src python3 -m pytest tests -q          # 21 tests, ~4 s
```

Les tests couvrent les garde-fous (aucun prix sans source, aucune quantité inventée),
les 8 quantités de la crèche au centime, la structure du classeur, le recalcul sans écart
et la complétude des livrables.

## 6. Si quelque chose ne démarre pas

| Symptôme | Cause | Solution |
| :-- | :-- | :-- |
| `ModuleNotFoundError: agent_chiffrage` | `PYTHONPATH` absent | préfixez par `PYTHONPATH=src` (ou `pip install -e .`) |
| `ModuleNotFoundError: openpyxl` | dépendance manquante | `pip install openpyxl` |
| tout sort en « non métré » | `code_metreur` absent de la bibliothèque | renseigner la colonne `code_metreur` |
| `lecture : heuristique` alors que `--llm llm` | clé vide ou appel échoué | vérifier `AGENT_API_KEY`, `AGENT_BASE_URL`, voir `journal_execution.json` |
| recalcul du classeur indisponible | `formulas` non installé | `pip install formulas` (facultatif : la vérification est alors notée « indisponible ») |
