# Architecture

## Vue d'ensemble

```
   src/data/competences/*.json      ← source unique des compétences
              │
              ├──────────────► build.py ─────────────► dist/BatiChif.html
              │                                        (fichier autonome)
              └──────────────► generer_skills.py ────► skills/<id>/SKILL.md
                                                        (format Agent Skills)
```

Deux sorties, une seule source. Modifier une compétence = modifier un seul
fichier JSON, puis relancer `build.py` et `generer_skills.py`.

## La plateforme autonome

### Assemblage

`build.py` concatène, dans cet ordre :

1. `src/head.html` (doctype, métas, titre)
2. `src/style.css` dans un `<style>`
3. `src/body.html` (squelette : volet de navigation, barre, sections d'onglets)
4. les modules de `src/js/` dans l'ordre de dépendance, chacun dans son `<script>`

L'ordre est déclaré dans `MODULES` (build.py) et compte :

```
data → core → vendor/pdf.min → plan → plan-metre → agents → profil → pipeline
→ planning → docs → excel → equipe → base → historique → skills → audit → ui → main
→ liaison → plan-metre-ui → onglets → vendor/pdf.worker.b64
```

`onglets.js` vient **après** `main.js` : il ajoute ses écouteurs
`DOMContentLoaded` après ceux du démarrage, ce qui lui permet de reprendre la
navigation une fois l'interface initialisée.

### Modules

| Module | Rôle | API principale |
| --- | --- | --- |
| `data.js` | Lots (00 à 10), grandeurs de métré, BPU, cadences, règles, mentions, gabarits, sources | `App.DATA` |
| `core.js` | État du projet, persistance `localStorage`, totaux, métré/chiffrage, bus d'événements | `App.core` |
| `plan.js` | Lecture d'image/PDF, détection murs/ouvertures/pièces, plan de repérage | `App.plan` |
| `plan-metre.js` | **Plan & métré** : étages, locaux, linéaires, points, échelle, quantités, postes et P.U validés, note et DQE | `App.planMetre` |
| `plan-metre-ui.js` | Interface du métré : barre d'outils, canvas + SVG, arborescence, propriétés, tableaux, fenêtre DCE (aucun calcul : tout passe par `App.planMetre`) | `App.planMetreUi` |
| `liaison.js` | **Chef d'orchestre** : plan actif, synchronisation plan → pièces, chiffrage par défaut (agents + indivisibles), bandeau rappelé sur chaque onglet, complétion du chiffrage issu du pipeline | `App.liaison` |
| `agents.js` | Agents métier par lot : ouvrages, quantités, prix, questions | `App.agents` |
| `pipeline.js` | Orchestration : analyse → agents → ouvrages → planning → documents | `App.pipeline` |
| `profil.js` | Profil d'entreprise : taux horaires, frais, bénéfice, TVA, trame documentaire | `App.profil` |
| `planning.js` | Gantt, durées, jalons | `App.planning` |
| `docs.js` | Documents PDF (devis, DQE, CCTP, synthèse, portefeuille) | `App.docs` |
| `excel.js` | Classeurs Excel (projet, portefeuille) | `App.excel` |
| `equipe.js` | Revue de projet par échelons | `App.equipe` |
| `base.js` | Base de prix, gabarits d'ouvrages, sources | `App.base` |
| `historique.js` | Archivage des chiffrages, portefeuille, analyse comparée | `App.historique` |
| `skills.js` | **Registre des compétences** : application, checklists, exports | `App.skills` |
| `audit.js` | **Contrôle qualité** : constats gradués, score, rapports | `App.audit` |
| `onglets.js` | Mécanisme d'onglets additionnels | `App.onglets` |
| `ui.js` | Rendu des onglets d'origine, toasts | `App.ui` |
| `main.js` | Démarrage, en-tête, dossier de démonstration au premier lancement | `App.main` |

### Modèle de données du projet

```js
{
  version: 6,
  idProjet, nom, devise, tva,
  reglages: { modulation, fraisChantier, benefice },
  lots:    [ { id, code, nom, parent, couleur } ],
  pieces:  [ { id, nom, type, surface } ],
  ouvrages:[ { id, agentId, lotId, designation, lignes: [ {id, ref, designation,
               unite, qte, pu, total} ], detail, duree } ],
  postes:  [ /* BPU : ref, designation, unite, pu, lotId, actif */ ],
  analyse: { /* résultat de la lecture du plan */ },
  descriptif, cctp, hypothese, questions, etapes,
  planning:{ debut, pxJour, taches },
  skills:  { appliquees: { [id]: date }, coches: { [id]: { [index]: true } } },
  planMetre: { /* voir ci-dessous */ }
}
```

### Le métré sur plan (`planMetre`)

```js
planMetre: {
  version: 1, actif: false,
  dce:    { affaire, reference, indice, date, lot, maitreOuvrage, maitreOeuvre,
            entreprise, notes },
  echelle:{ pxM, cote, p1, p2, methode },          // pxM = pixels par mètre
  hyp:    { hsp, hPlinthe, hauteurPorte, largeurPorte, largeurFenetre,
            hauteurFenetre, largeurBaie, hauteurBaie, seuilBaie,
            pertes, marge, tva, decimals },
  pages:  [ { n, w, h } ],                          // dimensions de chaque page
  pageCourante: 0,
  etages: [ { id, nom, niveau, page } ],
  locaux: [ { id, etageId, page, nom, type, points: [[x, y], …],
              hsp, sol, mur, plinthe, ouvertures:{ portes, fenetres, baies },
              uit:{ prises, lumieres, eau, evac, vmc }, wm2, note } ],
  lineaires: [ { id, etageId, page, a, b, type, nom, hauteur, epaisseur } ],
  points:    [ { id, etageId, page, p, type, nom, quantite } ],
  pu:     { [ref]: { pu, valide, source } },        // P.U revus à la main
  journal: [ { date, action } ]
}
```

Deux règles portent tout le module :

1. **Une seule unité de stockage : le pixel du plan.** Les points sont mémorisés
   en coordonnées du plan (`viewBox` du SVG = dimensions du canvas) ; le passage
   en mètres se fait uniquement au calcul, via `echelle.pxM`. Changer d'échelle
   recalcule donc tout le métré sans retoucher le dessin, et un zoom d'affichage
   ne modifie aucune donnée.
2. **Aucune quantité sans échelle.** `pxM = 0` ⇒ toutes les surfaces valent 0 et
   les alertes le disent. Il n'y a pas de valeur « par défaut » silencieuse.

`App.planMetre` est un module de calcul pur : il ne touche jamais au DOM (testable
en console), et `plan-metre-ui.js` ne calcule rien (il lit `quantites()`,
`totauxPostes()`, `note()`). L'envoi au chiffrage (`envoyerAuChiffrage()`) est le
seul point de contact avec `App.core` : il crée des ouvrages par lot, avec la
référence BPU et le prix validé, exactement comme le fait `js/agents.js`.

L'image du plan n'est **pas** persistée (plusieurs mégaoctets) : seules les
coordonnées le sont. Au rechargement, on recharge le même fichier et les
annotations se replacent.

`skills` est ajouté par `js/skills.js` mais vit dans le projet : il est donc
sauvegardé, exporté en JSON, repris dans l'historique et lu par l'audit — y
compris par le CLI Python.

### Persistance

`localStorage`, trois clés : `batchif.projet.v6`, `batchif.profil.v6`,
`batchif.historique.v6`, `batchif.base.v6`. Aucune requête réseau.

## Une seule chaîne : le plan actif

`liaison.js` impose une règle simple : **le plan chargé est le plan du projet**.

```
Plan & métré (locaux, linéaires, points)
        │  synchroniserProjet()
        ▼
projet.pieces  ──► App.agents.toutGenerer() ──► ouvrages par lot
        │                                            │
        │  complements()  (indivisibles absents)      │
        ▼                                            ▼
projet.planActif · projet.chiffrageDefaut ──► Métré, Chiffrage, Planning,
                                              Documents, Audit (même vérité)
```

Trois points d'attention pour qui reprend le code :

- **`projet.planActif`** (nom, pages, date, px/m) est posé au chargement d'un
  plan (Plan & métré) et au dépôt d'un fichier (Dépôt, via le pipeline patché).
- **`agents.contexte()` respecte les pièces déjà nommées** : une pièce qui arrive
  avec `nom` + `type` (cas du métré sur plan) n'est pas renommée par les
  heuristiques de surface. Sans cela, un « Séjour » de 12 m² deviendrait une
  « Cuisine ».
- **`planMetre.complements(ouvrages, alt)`** ne renvoie que les indivisibles
  absents du chiffrage existant. La fonction est donc sans effet quand on la
  rejoue : deux relances donnent le même total (vérifié par
  `tests/test_liaison.py`).

En l'absence de plan dessiné, seuls les indivisibles calculables sur les pièces
(plinthes, chauffage) sont vérifiés — et un plan chargé mais vide **bloque** le
chiffrage au lieu de chiffrer autre chose.

## Les compétences comme contrat

Une fiche `src/data/competences/*.json` :

```json
{
  "id": "fondations-dtu13",
  "nom": "Fondations superficielles (DTU 13.1 et 13.3)",
  "famille": "Gros œuvre",
  "icone": "🧱",
  "lots": ["02"],
  "resume": "…",
  "quand": ["…"],
  "methode": ["…"],
  "formules": [{ "nom": "…", "expression": "…", "note": "…" }],
  "controles": [{ "point": "…", "gravite": "bloquant", "ref": "DTU 13.1 §3" }],
  "erreurs": ["…"], "questions": ["…"], "livrables": ["…"],
  "ratios": [{ "poste": "…", "valeur": "…", "unite": "…" }]
}
```

Contraintes vérifiées par `build.py` : identifiants uniques, champs `id`,
`nom`, `famille`, `resume` présents, JSON valide.

### Ajouter une compétence

```bash
# 1. éditer le fichier de famille correspondant
$EDITOR src/data/competences/02-gros-oeuvre.json

# 2. régénérer les deux sorties
python3 build.py && python3 scripts/generer_skills.py

# 3. vérifier
python3 scripts/validate_skills.py && python3 -m pytest tests -q
```

Aucune autre modification n'est nécessaire : l'onglet Compétences, les
suggestions, l'audit et le CLI se mettent à jour d'eux-mêmes.

## Le moteur Python

`scripts/moteur/` ne dépend de rien, ne lit aucun fichier au moment du calcul
(sauf le registre des compétences, pour l'audit) et ne fait aucune hypothèse
implicite : chaque fonction porte sa formule et son unité.

| Module | Contenu |
| --- | --- |
| `quantites.py` | surfaces de murs, voiles, coffrages, semelles, blocs, terrassement, foisonnement, rampants, thermique, rampes, pertes, durées |
| `prix.py` | déboursé sec, cascade de prix, coefficient, marge sur vente, TVA, prix au m², coût final, marge prévisionnelle |
| `planning.py` | jours fériés (dont fêtes mobiles), jours ouvrés, chemin critique fin-début avec marges, détection de cycle |
| `audit.py` | mêmes règles que `src/js/audit.js`, sur un projet exporté en JSON |

Le CLI `scripts/batchif.py` expose ces modules : `audit`, `dqe`, `prix`,
`metre`, `planning`, `skills`.

## Chaîne d'intégration

```
push ─► CI : build.py --check ─► validate_skills.py ─► generer_skills.py --verifier
                                  └─► pytest
```

Le fichier `dist/BatiChif.html` est versionné : il est le livrable que l'on
ouvre, et il doit rester le reflet exact des sources.
