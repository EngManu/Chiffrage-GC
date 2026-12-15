---
name: facades-ravalement
description: "Chiffre enduits, ITE, bardages et ravalements : surfaces réelles, échafaudage, préparation de support et traitements. À utiliser sur les lots 07 : Ravalement avec ou sans isolation; Enduit neuf sur maçonnerie; Traitement de fissures et d'humidité. Fournit la méthode, les formules de métré, les points de contrôle et les ratios de façades, enduits et ravalement (dtu 59.1 / 26.1)."
license: MIT
compatibility: BatiChif (plateforme autonome) ; tout agent lisant le format Agent Skills
metadata:
  famille: Enveloppe
  lots: 07
  source: src/data/competences (généré — ne pas éditer à la main)
---

# Façades, enduits et ravalement (DTU 59.1 / 26.1)

**Famille** : Enveloppe · **Lots** : 07

Chiffre enduits, ITE, bardages et ravalements : surfaces réelles, échafaudage, préparation de support et traitements.

## Quand l'utiliser

- Ravalement avec ou sans isolation
- Enduit neuf sur maçonnerie
- Traitement de fissures et d'humidité

## Quand ne pas l'utiliser

- Le plan, le descriptif ou le CCTP n'est pas disponible : demander les pièces avant de chiffrer.
- La décision relève d'un bureau d'études (note de calcul signée, dimensionnement structurel) : ce skill prépare le chiffrage, il ne signe pas le calcul.

## Entrées nécessaires

- Plans ou métré existant, avec indice de révision
- Descriptif / CCTP et niveau de finition attendu
- Base de prix ou bordereau de l'entreprise (à défaut, les ratios ci-dessous, explicitement signalés comme indicatifs)

## Méthode

1. Calculer la surface de façade réelle : développement horizontal × hauteur, en déduisant les baies > 0,5 m²
2. Ajouter les tableaux, appuis, linteaux et acrotères : postes souvent oubliés et coûteux
3. Identifier le support et sa préparation : décapage, piquage, primaire, traitement des fissures
4. Chiffrer l'échafaudage (surface de façade × facteur de complexité) et les protections
5. Prévoir les évacuations d'eau, les couvertines et le traitement des points singuliers
6. En ITE, intégrer les appuis de baie, les linteaux, les calfeutrements et les coffres de volets

## Formules

| Grandeur | Formule | Remarque |
| --- | --- | --- |
| Surface de façade | `périmètre × hauteur − Σ baies` | pignons compris |
| Linéaire de tableau | `2 × H baie (+ linteau + appui)` | les tableaux valent souvent 30 à 50 % du m² |
| Échafaudage | `S façade × 1,0 à 1,3` | majoration pour décrochements et angle |
| Consommation d'enduit | `15 à 25 kg/m²` | selon granulométrie et épaisseur |

## Points de contrôle

Chaque point a une gravité : **bloquant** (le dossier ne sort pas), **majeur** (à traiter avant envoi), **mineur** (à signaler).

| Gravité | Point | Référence |
| --- | --- | --- |
| majeur | Surface de façade avec tableaux et baies déduites | méthode métré |
| bloquant | Échafaudage chiffré et conforme | Code du travail R4323 |
| majeur | Préparation de support décrite (décapage, primaire) | DTU 59.1 |
| majeur | Traitement des fissures et points singuliers prévu | DTU 26.1 |
| bloquant | Compatibilité enduit / support (hydraulicité) | DTU 26.1 |

## Ratios de contrôle

| Poste | Valeur | Unité |
| --- | --- | --- |
| Enduit monocouche | 45 – 80 | €/m² |
| Ravalement complet | 60 – 120 | €/m² |
| Tableau de baie | 25 – 60 | €/ml |

*Ratios indicatifs, non contractuels : à remplacer par la base de prix de l'entreprise.*

## Erreurs fréquentes

- Oublier les tableaux et appuis dans le métré
- Négliger la préparation du support
- Chiffrer sans échafaudage ni protections
- Appliquer un enduit non compatible sur un support ancien

## Questions à poser avant de chiffrer

- Ravalement simple ou avec isolation ?
- Quel état du support (fissures, pollution, peeling) ?
- Y a-t-il des contraintes d'accès ou de voirie ?
- Quel traitement de l'humidité est attendu ?

## Livrables attendus

- Quantitatif façade
- Plan d'échafaudage
- Fiche de préparation des supports

## Ce que ce skill ne fait pas

- Il ne remplace ni une note de calcul signée, ni une étude géotechnique, ni un contrôle réglementaire.
- Il ne certifie pas un prix : un prix n'est juste que rapporté à une base, une date et un lieu.
- Il ne tranche pas une responsabilité contractuelle : les clauses du CCAP priment.

## Utilisation dans BatiChif

La même fiche est embarquée dans la plateforme (onglet **Compétences**) : appliquée à un projet,
ses points de contrôle alimentent l'onglet **Audit** et son avancement est suivi.
