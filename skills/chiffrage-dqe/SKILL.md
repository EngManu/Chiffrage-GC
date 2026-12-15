---
name: chiffrage-dqe
description: "Construit un devis quantitatif estimatif défendable : déboursé sec, frais généraux, bénéfice, aléas, TVA, avec la traçabilité de chaque prix. À utiliser sur les lots 00, 01, 02, 03, 04, 05, 06, 07, 08, 09, 10 : Il faut produire un devis ou un DQE à partir d'un métré; Un prix doit être justifié ou comparé à un ratio; Il faut décider d'une marge sans perdre l'affaire. Fournit la méthode, les formules de métré, les points de contrôle et les ratios de chiffrage et dqe (décomposition du prix)."
license: MIT
compatibility: BatiChif (plateforme autonome) ; tout agent lisant le format Agent Skills
metadata:
  famille: Études & métré
  lots: 00, 01, 02, 03, 04, 05, 06, 07, 08, 09, 10
  source: src/data/competences (généré — ne pas éditer à la main)
---

# Chiffrage et DQE (décomposition du prix)

**Famille** : Études & métré · **Lots** : 00, 01, 02, 03, 04, 05, 06, 07, 08, 09, 10

Construit un devis quantitatif estimatif défendable : déboursé sec, frais généraux, bénéfice, aléas, TVA, avec la traçabilité de chaque prix.

## Quand l'utiliser

- Il faut produire un devis ou un DQE à partir d'un métré
- Un prix doit être justifié ou comparé à un ratio
- Il faut décider d'une marge sans perdre l'affaire

## Quand ne pas l'utiliser

- Le plan, le descriptif ou le CCTP n'est pas disponible : demander les pièces avant de chiffrer.
- La décision relève d'un bureau d'études (note de calcul signée, dimensionnement structurel) : ce skill prépare le chiffrage, il ne signe pas le calcul.

## Entrées nécessaires

- Plans ou métré existant, avec indice de révision
- Descriptif / CCTP et niveau de finition attendu
- Base de prix ou bordereau de l'entreprise (à défaut, les ratios ci-dessous, explicitement signalés comme indicatifs)

## Méthode

1. Classer les ouvrages par lot normalisé (00 à 10) et par unité (m², ml, m³, U, forfait, h)
2. Chiffrer le déboursé sec : fournitures + main-d'œuvre (heures × taux horaire chargé) + matériel + sous-traitance
3. Ajouter les frais généraux du chantier (installation, conduite, protections, nettoyage) puis les frais généraux de structure
4. Appliquer le bénéfice et provisionner les aléas ; ne jamais noyer un aléa dans un prix unitaire sans le dire
5. Appliquer la TVA du taux applicable et vérifier le total HT / TVA / TTC par addition indépendante
6. Contrôler le prix au m² ou au ml contre les ratios de référence et expliquer tout écart > 15 %
7. Renseigner la révision de prix, la durée de validité de l'offre et les conditions de règlement

## Formules

| Grandeur | Formule | Remarque |
| --- | --- | --- |
| Déboursé sec | `DS = Σ fournitures + Σ MO + Σ matériel + Σ ST` | MO = heures × taux horaire chargé |
| Prix de vente HT | `PV = DS × (1 + FG) × (1 + bénéfice) × (1 + aléas)` | multiplication en cascade, pas une addition de pourcentages |
| Marge sur prix de vente | `marge = (PV − DS) / PV` | distincte du coefficient d'entreprise PV / DS |
| TVA | `TTC = HT × (1 + taux)` | 20 % neuf, 10 % travaux d'amélioration > 2 ans, 5,5 % rénovation énergétique sous conditions |
| Prix au m² | `PV HT / surface traitée` | surface de plancher pour un bâtiment, surface d'ouvrage pour un lot |
| Coût horaire d'un poste | `coût annuel chargé / heures productives` | heures productives ≈ 1 500 à 1 600 h/an |

## Points de contrôle

Chaque point a une gravité : **bloquant** (le dossier ne sort pas), **majeur** (à traiter avant envoi), **mineur** (à signaler).

| Gravité | Point | Référence |
| --- | --- | --- |
| bloquant | Total HT = Σ des lignes, recalculé indépendamment | contrôle arithmétique |
| bloquant | Aucun prix unitaire à zéro sur un ouvrage quantifié | contrôle DQE |
| bloquant | Taux de TVA homogène avec la nature des travaux | CGI art. 279-0 bis |
| majeur | Frais généraux et bénéfice explicites, non fondus dans les PU | pratique économiste |
| majeur | Écart au ratio de référence ≤ 15 % ou justifié | retour d'expérience |
| majeur | Validité de l'offre et révision de prix mentionnées | NF P 03-001 |

## Ratios de contrôle

| Poste | Valeur | Unité |
| --- | --- | --- |
| Maison individuelle — coût travaux | 1 400 – 2 600 | €/m² |
| Frais généraux chantier | 6 – 12 | % du DS |
| Aléas selon avancement de l'étude | 3 – 10 | % du DS |

*Ratios indicatifs, non contractuels : à remplacer par la base de prix de l'entreprise.*

## Erreurs fréquentes

- Additionner les pourcentages au lieu de les composer en cascade
- Oublier les frais d'installation de chantier dans les petits lots
- Chiffrer au forfait sans décomposition : impossible à négocier puis à suivre
- Confondre marge et coefficient, ce qui double le prix ou écrase la marge

## Questions à poser avant de chiffrer

- Quel est le taux de TVA applicable au chantier (neuf, amélioration, rénovation énergétique) ?
- Quelle durée de validité pour l'offre ?
- La révision de prix est-elle indexée et sur quel index (BT01, TP01) ?
- Quel est le taux de frais généraux de l'entreprise ?

## Livrables attendus

- DQE détaillé par lot
- Fiche de prix unitaire (décomposition)
- Récapitulatif HT / TVA / TTC

## Ce que ce skill ne fait pas

- Il ne remplace ni une note de calcul signée, ni une étude géotechnique, ni un contrôle réglementaire.
- Il ne certifie pas un prix : un prix n'est juste que rapporté à une base, une date et un lieu.
- Il ne tranche pas une responsabilité contractuelle : les clauses du CCAP priment.

## Utilisation dans BatiChif

La même fiche est embarquée dans la plateforme (onglet **Compétences**) : appliquée à un projet,
ses points de contrôle alimentent l'onglet **Audit** et son avancement est suivi.
