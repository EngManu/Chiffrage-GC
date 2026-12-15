# Benchmark — outils open source similaires, et ce que l'agent en a repris

**Date** : 2026-12-14 · **Version** : 0.6.0
**Objet** : comparer le prototype à l'état de l'art open source du chiffrage / métré, et
justifier ce qui a été ajouté, ce qui reste à faire, et ce qui a été volontairement écarté.

> Le connecteur GitHub n'est pas disponible dans cette session (l'outil répond
> « unsupported »). La veille a donc été faite sur les dépôts publics accessibles par le
> web, en lisant leurs fonctionnalités documentées — pas en installant leurs dépendances.

---

## 1. Ce qui existe ailleurs

| Projet | Ce qu'il apporte | Licence / nature |
| :-- | :-- | :-- |
| **OpenConstructionERP** (DataDrivenConstruction) | ERP de chiffrage auto-hébergé : BOQ avec assemblages, **comparaison d'offres et appel d'offres**, prise en compte 4D/5D (échéancier chargé, SPI/CPI, trésorerie), **packs de règles de validation avec rapport en feu tricolore** (DIN 276, NRM, GAEB, DPGF…), import de bases de prix Excel/CSV, export GAEB XML / Excel / PDF, appariement de prix avec score de confiance, métré CAD/BIM/PDF | AGPL-3.0 |
| **IfcOpenShell / Ifc5D** | Métré depuis IFC : `ifc5d.qto.quantify()`, calculateurs de quantités, coûts liés aux éléments (`IfcCostSchedule`, `IfcCostItem`) | LGPL-3.0 |
| **Bonsai (ex-BlenderBIM)** | Panneau de métré sur quantités IFC4, édition de modèles | GPL |
| **qto_buccaneer** | Métriques de métré configurables en YAML, export Excel, réparation de modèles IFC | open source |
| **pdf2takeoff** | Métré sur PDF dans le navigateur : échelle lue automatiquement, comptage de symboles, colonnes de formules, export CSV/XLSX, CLI + serveur MCP | Apache-2.0 |
| **BIM-Based-Quantity-Cost-Dashboard**, `ifc-quantity-takeoff`, `ifc-material-qto` | Extraire des quantités IFC et appliquer des prix unitaires pour obtenir un coût par élément | MIT |
| **IfcReport / QTOpro / Sortdesk** | Rapports de métré PDF/CSV/XLSX depuis un IFC, sans Revit | commerciaux (référence de fonctionnalités) |

Sources consultées : dépôt et documentation d'OpenConstructionERP
([github.com/datadrivenconstruction/OpenConstructionERP](https://github.com/datadrivenconstruction/OpenConstructionERP)),
[openconstructionerp.com/docs](https://openconstructionerp.com/docs?lang=en),
[ifcopenshell.org/downloads](https://ifcopenshell.org/downloads.html), l'issue FreeCAD
sur l'intégration d'Ifc5D ([FreeCAD#19186](https://github.com/FreeCAD/FreeCAD/issues/19186)),
[qto_buccaneer](https://github.com/simondilhas/qto_buccaneer),
[Awesome-Construction-Estimating](https://github.com/ishandutta2007/Awesome-Construction-Estimating),
[Awesome-Construction-Takeoff](https://github.com/nlokare/Awesome-Construction-Takeoff),
[BIM-Based-Quantity-Cost-Dashboard](https://github.com/Zia123456/BIM-Based-Quantity-Cost-Dashboard).

---

## 2. Écarts constatés, et décision

| # | Fonction présente ailleurs | Décision | Où c'est traité |
| --: | :-- | :-- | :-- |
| 1 | **Analyse comparative des offres** (périmètre, écarts, offres anormalement basses) | **fait en v0.6** | `offres.py`, contrôles C29–C31, feuille `Offres`, section de page, `analyse_offres.md` + `comparaison_offres.csv` |
| 2 | **Échéancier / 5D léger** (dépense mensuelle, mois de pointe, 80 %) | **fait en v0.6** | `echeancier.py`, feuille `Echeancier`, courbe SVG dans la page, `echeancier.md` + CSV |
| 3 | **Import d'une base de prix Excel** (et plus seulement CSV) | **fait en v0.6** | `ingest.charger_bibliotheque` accepte `.xlsx` / `.xls`, avec entêtes tolérants |
| 4 | **Rapport de validation en feu tricolore** | déjà présent, renforcé | 29 contrôles + bandeau d'état du dossier sur la page de résultat |
| 5 | **Métré depuis IFC / PDF / DWG** | **non fait** — voir § 3 | — |
| 6 | **Export GAEB XML (X83)** | **non fait** — format allemand, hors périmètre France | — |
| 7 | **Multidevise, multilingue** | hors périmètre (France, EUR) | — |
| 8 | **Assemblages multi-ressources** (fourniture + MO + matériel par ligne) | **partiellement présent** : la feuille `Ressources` porte déjà fournitures / main-d'œuvre / matériel ; l'assemblage par composition reste à faire | — |
| 9 | **Comparaison entre projets / benchmark de ratios** | partiellement présent : bandes de ratios par lot (C03/C04/C16) et base de références | — |
| 10 | **Actualisation / indexation des prix (BT01)** | **non fait** — nécessite des index datés fournis par l'utilisateur ; inventer un indice serait une faute | — |

---

## 3. Ce qui a été volontairement refusé, et pourquoi

1. **Métrer depuis un IFC ou un PDF de plans.** Les outils cités s'appuient sur
   `ifcopenshell`, `pdf2takeoff` ou des convertisseurs propriétaires : ce sont des
   dépendances lourdes, réseau et binaires. Le prototype s'est fixé la contrainte inverse
   — tourner dans un conteneur nu, sans connexion, en `http.server`. Ajouter un
   adaptateur factice serait pire que l'absence : l'agent lit un **quantitatif de plans**
   explicite, et le dit quand il n'y en a pas (C22).
   *Piste réaliste* : un adaptateur optionnel `ifc_quantities.py` qui ne s'active que si
   `ifcopenshell` est présent, et qui refuse proprement sinon.
2. **Décider entre les offres.** L'analyse comparative qualifie la forme (périmètre,
   unités, cohérence des prix) ; elle ne note pas la valeur technique, les références ni
   le planning d'une entreprise. C'est une limite assumée, écrite dans le guide et dans
   chaque rapport.
3. **Un échéancier « intelligent » sans planning.** Sans planning fourni, l'agent applique
   une hypothèse explicite (lots enchaînés, durée proportionnelle au poids) et l'écrit en
   tête du document. Il ne présente jamais cette hypothèse comme un planning.
4. **Multiplier les bases de prix embarquées.** L'agent ne détient aucune base de prix
   « prête à l'emploi » : il lit celle du dossier, avec sa date et sa source. Un prix sans
   source reste « à valider ».

---

## 4. Ce que la v0.6 ajoute, en une ligne chacune

- `offres.py` : lecture tolérante (CSV/Excel, entêtes variables), comparaison ligne à
  ligne à la DPGF de l'agent, verdicts (`comparable`, `à examiner`, `haute`,
  `anormalement basse`, `non comparable`), classement restreint aux offres de périmètre
  identique, contrôles C29/C30/C31.
- `echeancier.py` : répartition mensuelle déterministe, `planning.csv` utilisé tel quel
  sinon hypothèse explicitée, mois de pointe, seuil des 80 %, CSV + Markdown + feuille
  Excel avec cumuls en formules.
- Classeur : deux feuilles de plus (`Offres`, `Echeancier`), toujours reliées par
  formules pour les écarts, cumuls et pourcentages ; recalcul de vérification inchangé
  (0 écart).
- Interface : deux sections nouvelles, deux tuiles sur l'accueil, deux sections dans le
  guide, quatre entrées de glossaire, trois contrôles au catalogue (29 au total), deux
  questions de FAQ.
- Démonstrations : trois offres fictives sur la crèche (dont une incomplète et une
  aberrante) et trois sur le groupe scolaire (dont un lot entier oublié), clairement
  signalées comme fictives.

---

## 5. Reste à faire, par ordre d'utilité

| Priorité | Sujet | Ce que ça débloque |
| --: | :-- | :-- |
| 1 | Adaptateur IFC optionnel (`ifcopenshell` si présent, refus explicite sinon) | supprime la dépendance au quantitatif fourni |
| 2 | Assemblages multi-ressources par ouvrage | décomposition complète du déboursé, pas seulement le PU |
| 3 | Indexation des prix avec indices fournis par l'utilisateur | chiffrage à date de référence réelle |
| 4 | Comparaison de plusieurs projets (ratios historiques) | calibrage des prix par l'expérience de l'entreprise |
| 5 | Export PDF mis en page du rapport | envoi au maître d'ouvrage sans passer par le navigateur |

Chaque point reste soumis à la même règle : **aucun prix, aucune quantité, aucun indice
n'est inventé**, et ce qui n'est pas su est écrit comme tel.

---

## 6. Addendum v0.7 — le relevé sur plans PDF

Le point 5 du tableau § 3 (« métré depuis IFC/PDF ») était classé « refusé ». Il a été rouvert
partiellement en v0.7, avec une différence de nature :

| Ce que font pdf2takeoff / Bluebeam / QTOpro | Ce que fait la v0.7 |
| :-- | :-- |
| Métré sur PDF dans le navigateur, avec des bibliothèques JS externes (PDF.js, OpenSeadragon) | Rendu du PDF **côté serveur** (PyMuPDF), page livrée en `<img>`, éditeur en JavaScript autonome — zéro dépendance navigateur, zéro requête réseau |
| Comptage d'objets, surfaces par polygone, échelle lue automatiquement | Contours fermés **proposés** depuis les tracés du PDF, échelle lue (`1/50`) ou calibrée, pièces typées, ouvertures et équipements |
| Export CSV/XLSX de quantités | Note de caractéristiques + CSV + export **au format des relevés de plans** du prototype |
| Le métré s'arrête aux quantités | Les quantités deviennent des **besoins process** par local, avec la règle appliquée et la liste de ce qui reste à lever |

Ce qui reste refusé, et pourquoi : la mesure sur **IFC/DWG** (dépendances binaires lourdes et
non redistribuables ici) et le métré sur **plans scannés sans calibration** (ce serait deviner).
