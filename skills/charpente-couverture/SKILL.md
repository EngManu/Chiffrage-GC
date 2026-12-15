---
name: charpente-couverture
description: "Chiffre charpente bois et couverture : surfaces de rampant, pureaux, faîtages, écrans, isolation et heures de pose. À utiliser sur les lots 04 : Toiture neuve en tuile, ardoise ou bac acier; Réfection de couverture ou de charpente; Vérification d'un quantitatif de toiture. Fournit la méthode, les formules de métré, les points de contrôle et les ratios de charpente et couverture (dtu 31.1 / 31.2 / 40.1)."
license: MIT
compatibility: BatiChif (plateforme autonome) ; tout agent lisant le format Agent Skills
metadata:
  famille: Enveloppe
  lots: 04
  source: src/data/competences (généré — ne pas éditer à la main)
---

# Charpente et couverture (DTU 31.1 / 31.2 / 40.1)

**Famille** : Enveloppe · **Lots** : 04

Chiffre charpente bois et couverture : surfaces de rampant, pureaux, faîtages, écrans, isolation et heures de pose.

## Quand l'utiliser

- Toiture neuve en tuile, ardoise ou bac acier
- Réfection de couverture ou de charpente
- Vérification d'un quantitatif de toiture

## Quand ne pas l'utiliser

- Le plan, le descriptif ou le CCTP n'est pas disponible : demander les pièces avant de chiffrer.
- La décision relève d'un bureau d'études (note de calcul signée, dimensionnement structurel) : ce skill prépare le chiffrage, il ne signe pas le calcul.

## Entrées nécessaires

- Plans ou métré existant, avec indice de révision
- Descriptif / CCTP et niveau de finition attendu
- Base de prix ou bordereau de l'entreprise (à défaut, les ratios ci-dessous, explicitement signalés comme indicatifs)

## Méthode

1. Calculer la surface de rampant à partir des pentes réelles (ne jamais utiliser la surface projetée)
2. Lister la charpente : fermes, pannes, chevrons, voliges, contreventements, selon la portée et l'entraxe
3. Chiffrer la couverture : tuiles ou ardoises (+ 5 % de casse), liteaux, écran de sous-toiture, faîtage, rives, closoirs, noues
4. Prévoir zinguerie : gouttières, descentes, chéneaux, avec le développement et les fixations
5. Intégrer les sujétions : cheminée, fenêtres de toit, sorties de toiture, échafaudage et garde-corps
6. Vérifier la ventilation de la toiture et la compatibilité isolation / écran

## Formules

| Grandeur | Formule | Remarque |
| --- | --- | --- |
| Surface de rampant | `S projetée / cos(pente)` | pente 30° → facteur 1,155 ; 45° → 1,414 |
| Longueur de rampant | `largeur du versant / cos(pente)` | pour le calcul des chevrons et de la volige |
| Nombre de tuiles | `S rampant × nb au m² (11 à 22)` | dépend du modèle, majorer 5 % |
| Liteaux | `S rampant / entraxe × 1,05` | entraxe 0,32 à 0,45 m |
| Développement de gouttière | `longueur d'égout + 2 × abouts` | descentes tous les 10 à 15 m |

## Points de contrôle

Chaque point a une gravité : **bloquant** (le dossier ne sort pas), **majeur** (à traiter avant envoi), **mineur** (à signaler).

| Gravité | Point | Référence |
| --- | --- | --- |
| bloquant | Pente conforme au DTU et au matériau | DTU 40.11 / 40.21 |
| majeur | Écran de sous-toiture et ventilation prévus | DTU 40.x / RE 2020 |
| majeur | Zinguerie et évacuation des eaux dimensionnées | DTU 40.5 / NF EN 12056 |
| majeur | Traitement des points singuliers (noues, faîtage, rives, pénétrations) | DTU couverture |
| bloquant | Échafaudage et sécurités de toiture chiffrés | Code du travail R4323-69 |

## Ratios de contrôle

| Poste | Valeur | Unité |
| --- | --- | --- |
| Couverture tuile avec charpente | 110 – 200 | €/m² |
| Couverture bac acier | 70 – 130 | €/m² |
| Zinguerie | 10 – 15 | % du lot couverture |

*Ratios indicatifs, non contractuels : à remplacer par la base de prix de l'entreprise.*

## Erreurs fréquentes

- Chiffrer au m² projeté et sous-estimer de 15 à 40 % de surface
- Oublier la zinguerie, souvent 10 à 15 % du lot
- Négliger les points singuliers et les reprises d'étanchéité
- Choisir une couverture non compatible avec la pente

## Questions à poser avant de chiffrer

- Quelle pente par versant et quel matériau de couverture ?
- Charpente traditionnelle, fermettes ou préfabriquée ?
- Quelle isolation en toiture et quel R ?
- Y a-t-il des pénétrations (cheminée, VMC, fenêtres de toit) ?

## Livrables attendus

- Quantitatif couverture par versant
- Plan de charpente
- Liste des points singuliers

## Ce que ce skill ne fait pas

- Il ne remplace ni une note de calcul signée, ni une étude géotechnique, ni un contrôle réglementaire.
- Il ne certifie pas un prix : un prix n'est juste que rapporté à une base, une date et un lieu.
- Il ne tranche pas une responsabilité contractuelle : les clauses du CCAP priment.

## Utilisation dans BatiChif

La même fiche est embarquée dans la plateforme (onglet **Compétences**) : appliquée à un projet,
ses points de contrôle alimentent l'onglet **Audit** et son avancement est suivi.
