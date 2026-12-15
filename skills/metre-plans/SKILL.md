---
name: metre-plans
description: "Extrait les quantités d'un plan : surfaces, linéaires, hauteurs, nombres d'ouvertures, avec la formule et la source de chaque quantité. À utiliser sur les lots 01, 02, 03, 04, 05, 06, 07, 08, 09 : Un plan (image, PDF, export DWG/IFC) est disponible et les quantités doivent être produites ou vérifiées; Un devis existant doit être contrôlé sur ses quantités avant signature; Il faut justifier chaque quantité devant un maître d'ouvrage ou un économiste. Fournit la méthode, les formules de métré, les points de contrôle et les ratios de métré sur plans (images, pdf, dwg)."
license: MIT
compatibility: BatiChif (plateforme autonome) ; tout agent lisant le format Agent Skills
metadata:
  famille: Études & métré
  lots: 01, 02, 03, 04, 05, 06, 07, 08, 09
  source: src/data/competences (généré — ne pas éditer à la main)
---

# Métré sur plans (images, PDF, DWG)

**Famille** : Études & métré · **Lots** : 01, 02, 03, 04, 05, 06, 07, 08, 09

Extrait les quantités d'un plan : surfaces, linéaires, hauteurs, nombres d'ouvertures, avec la formule et la source de chaque quantité.

## Quand l'utiliser

- Un plan (image, PDF, export DWG/IFC) est disponible et les quantités doivent être produites ou vérifiées
- Un devis existant doit être contrôlé sur ses quantités avant signature
- Il faut justifier chaque quantité devant un maître d'ouvrage ou un économiste

## Quand ne pas l'utiliser

- Le plan, le descriptif ou le CCTP n'est pas disponible : demander les pièces avant de chiffrer.
- La décision relève d'un bureau d'études (note de calcul signée, dimensionnement structurel) : ce skill prépare le chiffrage, il ne signe pas le calcul.

## Entrées nécessaires

- Plans ou métré existant, avec indice de révision
- Descriptif / CCTP et niveau de finition attendu
- Base de prix ou bordereau de l'entreprise (à défaut, les ratios ci-dessous, explicitement signalés comme indicatifs)

## Méthode

1. Établir l'échelle : cote connue du plan / distance mesurée à l'écran, en m par pixel ; noter l'échelle (1/50, 1/100) et la date du plan
2. Vérifier la cohérence d'échelle sur deux cotes indépendantes (horizontal et vertical) : un écart > 2 % invalide la lecture
3. Délimiter l'emprise, repérer les murs porteurs, les voiles, les trumeaux, les gaines
4. Compter les ouvertures par type (portes intérieures, portes extérieures, fenêtres, baies) et relever leurs dimensions tableau
5. Découper en pièces et nommer chaque pièce (séjour, chambre 1…) ; les surfaces servent de base aux lots 07 et 10
6. Calculer les grandeurs dérivées (surface de mur nette, surface de dalle, volume de béton, linéaire de fondation) avec leur formule
7. Consigner pour chaque quantité : valeur, unité, formule, pièce d'origine, référence du plan ; toute quantité sans formule est refusée
8. Recouper avec un ratio de contrôle (surface habitable, ratio mur/sol) et signaler les écarts > 10 %

## Formules

| Grandeur | Formule | Remarque |
| --- | --- | --- |
| Surface de mur brute | `L × H` | L = linéaire de mur, H = hauteur sous plafond + épaisseur de dalle |
| Surface de mur nette | `L × H − Σ(ouvertures)` | déduire baies et portes, pas les passages < 1,00 m² |
| Volume de béton d'un voile | `L × H × e` | e = épaisseur du voile, ≥ 0,15 m en porteur |
| Surface de coffrage de mur | `2 × L × H` | un seul côté si le mur est coulé contre terre ou un voile mitoyen |
| Linéaire de fondation | `Σ longueurs d'axes porteurs` | majorer de 5 % pour les abouts et recoupes |
| Volume de terrassement en rigole | `L × l × h` | l = largeur de semelle + 0,30 m de surlargeur de travail |
| Ratio de contrôle | `Σ surfaces de murs / surface au sol` | maison individuelle : 2,2 à 3,0 |

## Points de contrôle

Chaque point a une gravité : **bloquant** (le dossier ne sort pas), **majeur** (à traiter avant envoi), **mineur** (à signaler).

| Gravité | Point | Référence |
| --- | --- | --- |
| bloquant | Chaque quantité porte une formule et une référence de plan | NF P 03-001 / bonnes pratiques métré |
| bloquant | Échelle vérifiée sur deux cotes indépendantes (écart ≤ 2 %) | méthode métré |
| majeur | Surface habitable ≥ surface des pièces relevées | cohérence interne |
| majeur | Nombre d'ouvertures identique au tableau des menuiseries | DTU 36.5 |
| mineur | Hauteur sous plafond unique par niveau ou justifiée | cohérence interne |
| majeur | Aucune quantité négative ni nulle sur un ouvrage prévu | contrôle DQE |

## Ratios de contrôle

| Poste | Valeur | Unité |
| --- | --- | --- |
| Surface de murs / surface au sol — maison | 2,2 – 3,0 | m²/m² |
| Linéaire de cloison / m² habitable | 1,0 – 1,4 | ml/m² |
| Surface de menuiseries / m² habitable | 0,12 – 0,18 | m²/m² |

*Ratios indicatifs, non contractuels : à remplacer par la base de prix de l'entreprise.*

## Erreurs fréquentes

- Mesurer sur un plan non à jour (indice de révision non vérifié)
- Oublier de déduire les baies ou, à l'inverse, déduire les passages non munis de menuiserie
- Confondre surface de plancher, surface habitable et emprise au sol
- Prendre la hauteur sous plafond au lieu de la hauteur sous dalle pour les murs

## Questions à poser avant de chiffrer

- Quel est l'indice du plan et sa date ?
- Les hauteurs sont-elles sous plafond ou sous dalle ?
- Les gaines et trémies sont-elles déjà réservées ?
- Faut-il métrer les existants à déposer (rénovation) ?

## Livrables attendus

- Tableau de métré par pièce et par lot
- Plan de repérage coté
- Note d'hypothèses de métré

## Ce que ce skill ne fait pas

- Il ne remplace ni une note de calcul signée, ni une étude géotechnique, ni un contrôle réglementaire.
- Il ne certifie pas un prix : un prix n'est juste que rapporté à une base, une date et un lieu.
- Il ne tranche pas une responsabilité contractuelle : les clauses du CCAP priment.

## Utilisation dans BatiChif

La même fiche est embarquée dans la plateforme (onglet **Compétences**) : appliquée à un projet,
ses points de contrôle alimentent l'onglet **Audit** et son avancement est suivi.
