# Plateforme de réponse à un DCE — un fichier, deux usages

**Fichier :** `plateforme_dce.html` — un seul fichier, aucune ressource externe.
**Version de l'agent :** 0.10.0

## 1. Deux façons de l'ouvrir

| Usage | Comment | Ce que vous pouvez faire |
| :-- | :-- | :-- |
| **Atelier** (recommandé) | lancez le service local, puis ouvrez `http://127.0.0.1:8000/plateforme` | déposer **votre** DCE, le chiffrer, viser le métré sur le poste, ouvrir les livrables |
| **Lecture seule** | double-clic sur le fichier | lire les dossiers embarqués, viser et exporter un CSV de corrections |

```bash
# sur le poste, à la racine du projet
PYTHONPATH=src python3 -m agent_chiffrage.server --port 8000

# puis dans le navigateur :
#   http://127.0.0.1:8000/plateforme          la plateforme, connectée
#   http://127.0.0.1:8000/plans?dossier=…     le dessin du relevé sur les plans
```

Le fichier ouvert par double-clic cherche aussi l'agent sur `http://127.0.0.1:8000` :
s'il le trouve, il se connecte tout seul ; sinon il reste en lecture seule, sans erreur.

## 2. L'atelier : travailler sur vos dossiers

Étape **1. Réception → Poste de travail** :

- la liste des dossiers réellement présents sur le poste (`data/`, plus les dépôts) ;
- **Déposer un DCE** : choisissez le dossier de votre marché (CCTP, DPGF, bibliothèque de
  prix, quantitatif de plans, plans `.pdf`, variantes, offres) puis *Chiffrer ce dossier*.
  Le service range, lit, mesure, chiffre, et écrit les livrables ; la progression s'affiche.
- Le dossier déposé s'ajoute en tête de page, avec vos chiffres. Les huit étapes se
  remplissent avec **ses** pièces, **ses** constats, **son** métré.

Ce que le dépôt respecte :

- un dossier **déjà au format de l'agent** (`CCTP_*.md`, `DPGF_vierge.csv`, `projet.json`,
  `plans_releves.csv`, `bibliotheque_prix.csv`, `plans/`, `annotations/`) est repris **à
  l'identique** : même chiffrage que s'il était rangé dans `data/` (un test le vérifie) ;
- un DCE **brut** est préparé : le CCTP est converti en texte, la DPGF relue, le projet
  créé si absent — les constats portent alors la trace de ce que l'agent a dû interpréter ;
- les plans sont **conservés** : c'est sur eux que se dessine le relevé ; leurs annotations
  (`*_p1.json`) suivent, donc le métré est là dès le dépôt.

## 3. Le métré : modifiable, visé par vous, écrit sur le poste

Étape **4. Métré → Validation** :

- les 36 grandeurs arrivent **toutes « à valider »** : rien n'est pré-visé ;
- la valeur retenue est **modifiable**, le motif est **obligatoire** dès qu'elle s'écarte du
  calcul (C36) ;
- **viser** enregistre le visa, grandeur par grandeur ; changer une valeur le périme (C37) ;
- en atelier, chaque geste est **écrit dans les annotations du dossier** (fichiers
  `annotations/*.json`) et les livrables de métré sont réécrits (`metres_valides.csv`,
  `journal_metres.json`, `comparaison_metres_dpgf.csv`) ;
- hors atelier, les gestes restent dans le navigateur et sortent par
  **Télécharger mes corrections (CSV)**.

Le dessin du relevé se fait sur le poste, à l'adresse `http://127.0.0.1:8000/plans?dossier=…`
(bouton *Dessiner le relevé sur ce plan* à l'étape 4) : les grandeurs reviennent ensuite
dans la page.

## 4. Les livrables

Étape **8. Documents → Livrables** : chaque fichier est listé avec son rôle. En atelier, le
nom est un **lien** qui ouvre ou télécharge le fichier réel du poste (classeur, CSV, notes,
rapport HTML). Hors atelier, la page dit seulement ce que chaque livrable contient.

## 5. Ce que la page ne fait pas

- elle ne remplace pas le service : sans lui, pas de dépôt ni de calcul ;
- elle ne recalcule jamais la DPGF à partir du métré — le métré reste **au regard** ;
- elle n'invente rien : un prix ou une quantité absents s'affichent « à valider ».

## 6. Les captures

`docs/captures/v0.10/` : les huit étapes, puis l'atelier (dépôt en cours, dossier déposé
ouvert, validation, refus sans motif, visa écrit, livrables, plan annoté). Sur les images
`12_atelier_motif_obligatoire.png` et `13_atelier_visa_ecrit.png`, un visa est donné
volontairement pour montrer le mécanisme : **le fichier livré, lui, part de 0 / 36**.
