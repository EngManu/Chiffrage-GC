---
name: suivi-financier-chantier
description: "Suit le budget, la avancement et la marge en cours de chantier : situations, travaux supplémentaires, dérives et reste-à-faire. À utiliser sur les lots 00 : Chantier en cours avec situations mensuelles; Apparition de travaux supplémentaires; Il faut anticiper une dérive de marge. Fournit la méthode, les formules de métré, les points de contrôle et les ratios de suivi financier de chantier."
license: MIT
compatibility: BatiChif (plateforme autonome) ; tout agent lisant le format Agent Skills
metadata:
  famille: Exécution & gestion
  lots: 00
  source: src/data/competences (généré — ne pas éditer à la main)
---

# Suivi financier de chantier

**Famille** : Exécution & gestion · **Lots** : 00

Suit le budget, la avancement et la marge en cours de chantier : situations, travaux supplémentaires, dérives et reste-à-faire.

## Quand l'utiliser

- Chantier en cours avec situations mensuelles
- Apparition de travaux supplémentaires
- Il faut anticiper une dérive de marge

## Quand ne pas l'utiliser

- Le plan, le descriptif ou le CCTP n'est pas disponible : demander les pièces avant de chiffrer.
- La décision relève d'un bureau d'études (note de calcul signée, dimensionnement structurel) : ce skill prépare le chiffrage, il ne signe pas le calcul.

## Entrées nécessaires

- Plans ou métré existant, avec indice de révision
- Descriptif / CCTP et niveau de finition attendu
- Base de prix ou bordereau de l'entreprise (à défaut, les ratios ci-dessous, explicitement signalés comme indicatifs)

## Méthode

1. Établir le budget de référence par lot (vente et coût)
2. Mesurer l'avancement physique par lot (pourcentage ou quantités réalisées)
3. Calculer le coût engagé et le reste-à-faire, puis le coût final prévisionnel
4. Comparer marge prévisionnelle et marge initiale ; expliquer chaque écart
5. Traiter les travaux supplémentaires : devis, avenant, ou renoncement écrit
6. Suivre les situations, les retenues de garantie et les délais de paiement

## Formules

| Grandeur | Formule | Remarque |
| --- | --- | --- |
| Avancement | `quantités réalisées / quantités du marché` | par lot puis pondéré par le montant |
| Coût final prévisionnel | `engagé + reste-à-faire` | recalculé chaque mois |
| Marge prévisionnelle | `(vente − coût final) / vente` | alerte si dérive > 2 points |
| Retenue de garantie | `5 % × montant des situations` | libérée après le délai de garantie |
| Délai de paiement | `date de valeur − date de facture` | pénalités de retard à appliquer |

## Points de contrôle

Chaque point a une gravité : **bloquant** (le dossier ne sort pas), **majeur** (à traiter avant envoi), **mineur** (à signaler).

| Gravité | Point | Référence |
| --- | --- | --- |
| bloquant | Budget de référence figé et versionné | gestion de projet |
| majeur | Avancement mesuré sur quantités, pas au ressenti | bonne pratique |
| bloquant | Travaux supplémentaires couverts par un écrit | NF P 03-001 / CCP |
| majeur | Retenue de garantie et cautions suivies | loi 71-584 |
| majeur | Dérive de marge > 2 points expliquée | contrôle de gestion |

## Ratios de contrôle

| Poste | Valeur | Unité |
| --- | --- | --- |
| Alerte de dérive de marge | > 2 | points |
| Provision aléas chantier | 2 – 5 | % du marché |
| Délai de parfait achèvement | 12 | mois |

*Ratios indicatifs, non contractuels : à remplacer par la base de prix de l'entreprise.*

## Erreurs fréquentes

- Facturer à l'avancement du temps passé et non du réalisé
- Exécuter des travaux supplémentaires sans écrit
- Oublier la retenue de garantie dans la trésorerie
- Ne pas réviser les prix alors que le marché le permet

## Questions à poser avant de chiffrer

- Quelle périodicité de situation ?
- Quelles pénalités de retard ?
- Quel délai de garantie et de parfait achèvement ?
- Quelles provisions pour travaux supplémentaires ?

## Livrables attendus

- Tableau de bord de marge
- Situation mensuelle
- Registre des travaux supplémentaires

## Ce que ce skill ne fait pas

- Il ne remplace ni une note de calcul signée, ni une étude géotechnique, ni un contrôle réglementaire.
- Il ne certifie pas un prix : un prix n'est juste que rapporté à une base, une date et un lieu.
- Il ne tranche pas une responsabilité contractuelle : les clauses du CCAP priment.

## Utilisation dans BatiChif

La même fiche est embarquée dans la plateforme (onglet **Compétences**) : appliquée à un projet,
ses points de contrôle alimentent l'onglet **Audit** et son avancement est suivi.
