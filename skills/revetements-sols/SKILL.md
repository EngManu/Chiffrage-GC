---
name: revetements-sols
description: "Chiffre carrelages, parquets, sols souples et faïences : surfaces, calepinage, préparation, plinthes et pertes de coupe. À utiliser sur les lots 07, 10 : Pose de carrelage ou de sol souple; Faïence de salle de bain ou cuisine; Vérification d'un métré de revêtement. Fournit la méthode, les formules de métré, les points de contrôle et les ratios de revêtements de sols et murals (dtu 52.1 / 52.2)."
license: MIT
compatibility: BatiChif (plateforme autonome) ; tout agent lisant le format Agent Skills
metadata:
  famille: Second œuvre
  lots: 07, 10
  source: src/data/competences (généré — ne pas éditer à la main)
---

# Revêtements de sols et murals (DTU 52.1 / 52.2)

**Famille** : Second œuvre · **Lots** : 07, 10

Chiffre carrelages, parquets, sols souples et faïences : surfaces, calepinage, préparation, plinthes et pertes de coupe.

## Quand l'utiliser

- Pose de carrelage ou de sol souple
- Faïence de salle de bain ou cuisine
- Vérification d'un métré de revêtement

## Quand ne pas l'utiliser

- Le plan, le descriptif ou le CCTP n'est pas disponible : demander les pièces avant de chiffrer.
- La décision relève d'un bureau d'études (note de calcul signée, dimensionnement structurel) : ce skill prépare le chiffrage, il ne signe pas le calcul.

## Entrées nécessaires

- Plans ou métré existant, avec indice de révision
- Descriptif / CCTP et niveau de finition attendu
- Base de prix ou bordereau de l'entreprise (à défaut, les ratios ci-dessous, explicitement signalés comme indicatifs)

## Méthode

1. Calculer la surface par pièce en ajoutant les pertes de coupe (5 % en droit, 10 à 15 % en diagonale ou grande longueur)
2. Vérifier la planéité et la nature du support : ragréage, primaire, désolidarisation, chauffage au sol
3. Chiffrer colles, joints, profils, plinthes, seuils et nez de marche
4. Distinguer pose droite, diagonale, à joints décalés ou bain de ciment pour l'ancien
5. Prévoir les coupes, les réservations et la protection après pose

## Formules

| Grandeur | Formule | Remarque |
| --- | --- | --- |
| Surface avec pertes | `S × (1 + p)` | p = 5 à 15 % selon calepinage |
| Nombre de carreaux | `S / (L × l du carreau) × (1 + p)` | grand format : plus de pertes |
| Linéaire de plinthes | `périmètre − ouvertures` | majorer 5 % |
| Consommation de colle | `3 à 5 kg/m²` | double encollage pour grand format |

## Points de contrôle

Chaque point a une gravité : **bloquant** (le dossier ne sort pas), **majeur** (à traiter avant envoi), **mineur** (à signaler).

| Gravité | Point | Référence |
| --- | --- | --- |
| majeur | Pertes de coupe intégrées au quantitatif | bonne pratique chiffrage |
| majeur | Préparation du support (ragréage) prévue | DTU 52.1 |
| bloquant | Classement UPEC compatible avec l'usage | DTU 52.1 / e-cahier CSTB |
| mineur | Plinthes et profils de finition comptés | descriptif |
| majeur | Compatibilité avec chauffage au sol | DTU 52.1 |

## Ratios de contrôle

| Poste | Valeur | Unité |
| --- | --- | --- |
| Carrelage grès cérame posé | 45 – 110 | €/m² |
| Sol souple PVC | 30 – 60 | €/m² |
| Faïence murale | 50 – 100 | €/m² |

*Ratios indicatifs, non contractuels : à remplacer par la base de prix de l'entreprise.*

## Erreurs fréquentes

- Chiffrer la surface exacte sans pertes
- Oublier le ragréage et la primaire
- Négliger les plinthes et les seuils
- Poser un carrelage non adapté au local humide

## Questions à poser avant de chiffrer

- Quel type de revêtement et quel format ?
- Quel support et quel état de planéité ?
- Chauffage au sol ?
- Pose droite, diagonale ou à joints décalés ?

## Livrables attendus

- Quantitatif par pièce
- Plan de calepinage
- Liste des profils et plinthes

## Ce que ce skill ne fait pas

- Il ne remplace ni une note de calcul signée, ni une étude géotechnique, ni un contrôle réglementaire.
- Il ne certifie pas un prix : un prix n'est juste que rapporté à une base, une date et un lieu.
- Il ne tranche pas une responsabilité contractuelle : les clauses du CCAP priment.

## Utilisation dans BatiChif

La même fiche est embarquée dans la plateforme (onglet **Compétences**) : appliquée à un projet,
ses points de contrôle alimentent l'onglet **Audit** et son avancement est suivi.
