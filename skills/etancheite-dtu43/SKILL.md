---
name: etancheite-dtu43
description: "Chiffre toitures-terrasses, relevés, protection, isolation et évacuations d'eaux pluviales, avec la gestion des points singuliers. À utiliser sur les lots 04, 08 : Toiture-terrasse, balcon, loggia; Étanchéité de sous-sol ou de cuvelage; Réfection d'une étanchéité existante. Fournit la méthode, les formules de métré, les points de contrôle et les ratios de étanchéité (dtu 43.1 / 43.5)."
license: MIT
compatibility: BatiChif (plateforme autonome) ; tout agent lisant le format Agent Skills
metadata:
  famille: Enveloppe
  lots: 04, 08
  source: src/data/competences (généré — ne pas éditer à la main)
---

# Étanchéité (DTU 43.1 / 43.5)

**Famille** : Enveloppe · **Lots** : 04, 08

Chiffre toitures-terrasses, relevés, protection, isolation et évacuations d'eaux pluviales, avec la gestion des points singuliers.

## Quand l'utiliser

- Toiture-terrasse, balcon, loggia
- Étanchéité de sous-sol ou de cuvelage
- Réfection d'une étanchéité existante

## Quand ne pas l'utiliser

- Le plan, le descriptif ou le CCTP n'est pas disponible : demander les pièces avant de chiffrer.
- La décision relève d'un bureau d'études (note de calcul signée, dimensionnement structurel) : ce skill prépare le chiffrage, il ne signe pas le calcul.

## Entrées nécessaires

- Plans ou métré existant, avec indice de révision
- Descriptif / CCTP et niveau de finition attendu
- Base de prix ou bordereau de l'entreprise (à défaut, les ratios ci-dessous, explicitement signalés comme indicatifs)

## Méthode

1. Identifier le support : béton, bois, métal, existant avec diagnostic d'adhérence
2. Choisir le système : bicouche bitume, membrane synthétique (PVC, TPO), résine liquide
3. Chiffrer surface courante + relevés (hauteur de relevé × linéaire) + points singuliers (EEP, noues, pénétrations)
4. Prévoir pare-vapeur, isolation, protection lourde ou autoprotection, et les relevés avec bande porte-solin
5. Dimensionner les évacuations d'eaux pluviales selon la surface et la pluviométrie
6. Intégrer les accès, garde-corps, échafaudage et l'évacuation des gravats en réfection

## Formules

| Grandeur | Formule | Remarque |
| --- | --- | --- |
| Surface d'étanchéité | `S courante + Σ (linéaire relevé × hauteur)` | relevé 0,15 m minimum, 0,25 m si accessible |
| Développement de relevé | `L × h` | h = 0,15 m + hauteur d'isolation + protection |
| Débit d'eaux pluviales | `Q = i × S × C` | i intensité en l/s/ha, C coefficient de ruissellement ≈ 0,9 |
| Nombre d'EEP | `1 pour 250 à 400 m² selon zone` | vérifier DTU 43.1 selon région |

## Points de contrôle

Chaque point a une gravité : **bloquant** (le dossier ne sort pas), **majeur** (à traiter avant envoi), **mineur** (à signaler).

| Gravité | Point | Référence |
| --- | --- | --- |
| bloquant | Pentes d'évacuation ≥ 1 % (ou 0,5 % selon système) | DTU 43.1 |
| majeur | Relevés et bandes porte-solin prévus | DTU 43.1 |
| majeur | Protection de l'étanchéité (lourde ou autoprotégée) | DTU 43.1 |
| majeur | Évacuations dimensionnées et protégées par crapaudines | DTU 43.1 / NF EN 12056 |
| bloquant | Support sec, propre et compatible (diagnostic en réfection) | DTU 43.1 |

## Ratios de contrôle

| Poste | Valeur | Unité |
| --- | --- | --- |
| Étanchéité bicouche + isolation | 55 – 110 | €/m² |
| Relevé d'étanchéité | 20 – 45 | €/ml |
| Dépose d'ancienne étanchéité | 12 – 30 | €/m² |

*Ratios indicatifs, non contractuels : à remplacer par la base de prix de l'entreprise.*

## Erreurs fréquentes

- Oublier les relevés et points singuliers (souvent 20 à 30 % du poste)
- Chiffrer une étanchéité sans protection ni isolation
- Ignorer l'existant : dépose, gravats, diagnostic d'amiante

## Questions à poser avant de chiffrer

- Quel support et quel système d'étanchéité ?
- Toiture accessible, technique ou végétalisée ?
- Faut-il déposer l'ancienne étanchéité ?
- Quelle pente existante et quelles évacuations ?

## Livrables attendus

- Plan d'étanchéité
- Détail des points singuliers
- Quantitatif EEP

## Ce que ce skill ne fait pas

- Il ne remplace ni une note de calcul signée, ni une étude géotechnique, ni un contrôle réglementaire.
- Il ne certifie pas un prix : un prix n'est juste que rapporté à une base, une date et un lieu.
- Il ne tranche pas une responsabilité contractuelle : les clauses du CCAP priment.

## Utilisation dans BatiChif

La même fiche est embarquée dans la plateforme (onglet **Compétences**) : appliquée à un projet,
ses points de contrôle alimentent l'onglet **Audit** et son avancement est suivi.
