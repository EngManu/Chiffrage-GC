---
name: maconnerie-dtu20
description: "Chiffre murs en blocs béton, briques ou pierre : blocs, mortier, linteaux, chaînages, enduits d'accrochage et heures de pose. À utiliser sur les lots 03.1 : Murs porteurs ou de remplissage en petits éléments; Cloisons maçonnées; Rénovation avec reprises ponctuelles. Fournit la méthode, les formules de métré, les points de contrôle et les ratios de maçonnerie de petits éléments (dtu 20.1)."
license: MIT
compatibility: BatiChif (plateforme autonome) ; tout agent lisant le format Agent Skills
metadata:
  famille: Gros œuvre
  lots: 03.1
  source: src/data/competences (généré — ne pas éditer à la main)
---

# Maçonnerie de petits éléments (DTU 20.1)

**Famille** : Gros œuvre · **Lots** : 03.1

Chiffre murs en blocs béton, briques ou pierre : blocs, mortier, linteaux, chaînages, enduits d'accrochage et heures de pose.

## Quand l'utiliser

- Murs porteurs ou de remplissage en petits éléments
- Cloisons maçonnées
- Rénovation avec reprises ponctuelles

## Quand ne pas l'utiliser

- Le plan, le descriptif ou le CCTP n'est pas disponible : demander les pièces avant de chiffrer.
- La décision relève d'un bureau d'études (note de calcul signée, dimensionnement structurel) : ce skill prépare le chiffrage, il ne signe pas le calcul.

## Entrées nécessaires

- Plans ou métré existant, avec indice de révision
- Descriptif / CCTP et niveau de finition attendu
- Base de prix ou bordereau de l'entreprise (à défaut, les ratios ci-dessous, explicitement signalés comme indicatifs)

## Méthode

1. Distinguer murs porteurs (blocs pleins, B40) et non porteurs (blocs creux, B20)
2. Compter les blocs au m² selon le format : 20×20×50 ≈ 12,5 U/m² ; 20×25×50 ≈ 10 U/m²
3. Prévoir mortier (≈ 0,02 m³/m² en blocs creux), chaînages horizontaux et verticaux, linteaux au-dessus des baies
4. Chiffrer les heures de pose selon l'épaisseur et le type de bloc (cadences 0,8 à 1,6 h/m²)
5. Intégrer échafaudage, approvisionnement en étage, protections et évacuation des gravois
6. Vérifier le chainage périphérique et les renforts de baies

## Formules

| Grandeur | Formule | Remarque |
| --- | --- | --- |
| Nombre de blocs | `S mur / (L bloc × H bloc) × 1,05` | 5 % de casse et de coupes |
| Volume de mortier | `S mur × 0,015 à 0,025 m³/m²` | selon le type de bloc |
| Linéaire de chaînage | `Σ périmètres + Σ verticales de baie` | chaînage tous les 1,50 m maxi de hauteur libre |
| Linteau | `largeur de baie + 2 × 0,20 m` | appui minimal 20 cm |
| Heures de pose | `S mur × cadence` | cadence 0,8 h/m² (B40) à 1,6 h/m² (brique) |

## Points de contrôle

Chaque point a une gravité : **bloquant** (le dossier ne sort pas), **majeur** (à traiter avant envoi), **mineur** (à signaler).

| Gravité | Point | Référence |
| --- | --- | --- |
| bloquant | Blocs conformes à l'usage porteur ou non porteur | DTU 20.1 |
| bloquant | Linteaux et chaînages prévus pour chaque baie | DTU 20.1 §8 |
| majeur | Échafaudage chiffré pour toute maçonnerie en hauteur | Code du travail R4323 |
| majeur | Joint de dilatation tous les 25 m environ | DTU 20.1 |
| mineur | Casse et coupes intégrées (≥ 5 %) | bonne pratique chiffrage |

## Ratios de contrôle

| Poste | Valeur | Unité |
| --- | --- | --- |
| Mur en blocs béton 20 cm | 90 – 160 | €/m² |
| Cloison 10 cm | 55 – 95 | €/m² |
| Linteau préfabriqué | 45 – 90 | €/ml |

*Ratios indicatifs, non contractuels : à remplacer par la base de prix de l'entreprise.*

## Erreurs fréquentes

- Compter les blocs au m² sans majoration de casse
- Oublier les linteaux et les chaînages dans le quantitatif
- Négliger le coût d'approvisionnement en étage
- Chiffrer un enduit d'accrochage séparé alors qu'il est inclus dans l'enduit

## Questions à poser avant de chiffrer

- Quel type et quel format de bloc ?
- Quelle est la résistance attendue (B20, B40) ?
- Maçonnerie portante ou de remplissage ?
- Quelle finition : enduit, parement, bardage ?

## Livrables attendus

- Quantitatif maçonnerie
- Plan de calepinage des baies
- Liste des linteaux

## Ce que ce skill ne fait pas

- Il ne remplace ni une note de calcul signée, ni une étude géotechnique, ni un contrôle réglementaire.
- Il ne certifie pas un prix : un prix n'est juste que rapporté à une base, une date et un lieu.
- Il ne tranche pas une responsabilité contractuelle : les clauses du CCAP priment.

## Utilisation dans BatiChif

La même fiche est embarquée dans la plateforme (onglet **Compétences**) : appliquée à un projet,
ses points de contrôle alimentent l'onglet **Audit** et son avancement est suivi.
