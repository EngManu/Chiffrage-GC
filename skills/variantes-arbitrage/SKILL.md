---
name: variantes-arbitrage
description: "Compare des solutions techniques ou des variantes sur le coût global, le délai, la performance et le risque, puis documente le choix. À utiliser sur les lots 00, 03, 04, 06, 07 : Deux solutions techniques sont possibles (ex. voile béton vs ossature bois); Une variante peut faire gagner de la marge sans dégrader le résultat; Le maître d'ouvrage demande une comparaison argumentée. Fournit la méthode, les formules de métré, les points de contrôle et les ratios de arbitrage technique et variantes."
license: MIT
compatibility: BatiChif (plateforme autonome) ; tout agent lisant le format Agent Skills
metadata:
  famille: Études & métré
  lots: 00, 03, 04, 06, 07
  source: src/data/competences (généré — ne pas éditer à la main)
---

# Arbitrage technique et variantes

**Famille** : Études & métré · **Lots** : 00, 03, 04, 06, 07

Compare des solutions techniques ou des variantes sur le coût global, le délai, la performance et le risque, puis documente le choix.

## Quand l'utiliser

- Deux solutions techniques sont possibles (ex. voile béton vs ossature bois)
- Une variante peut faire gagner de la marge sans dégrader le résultat
- Le maître d'ouvrage demande une comparaison argumentée

## Quand ne pas l'utiliser

- Le plan, le descriptif ou le CCTP n'est pas disponible : demander les pièces avant de chiffrer.
- La décision relève d'un bureau d'études (note de calcul signée, dimensionnement structurel) : ce skill prépare le chiffrage, il ne signe pas le calcul.

## Entrées nécessaires

- Plans ou métré existant, avec indice de révision
- Descriptif / CCTP et niveau de finition attendu
- Base de prix ou bordereau de l'entreprise (à défaut, les ratios ci-dessous, explicitement signalés comme indicatifs)

## Méthode

1. Formuler les options de façon comparable : même périmètre, mêmes performances, même niveau de finition
2. Chiffrer chaque option en coût de travaux puis en coût global (exploitation, entretien, durée de vie, énergie)
3. Évaluer l'impact planning (durée, criticité sur le chemin critique) et le besoin en compétences internes
4. Noter le risque : technicité, dépendance fournisseur, conformité, aléa réglementaire
5. Présenter une matrice pondérée avec les pondérations annoncées avant les résultats
6. Conclure par une recommandation, une réserve et la condition de validité du choix

## Formules

| Grandeur | Formule | Remarque |
| --- | --- | --- |
| Coût global | `travaux + exploitation × n + entretien × n − valeur résiduelle` | n = horizon d'étude en années |
| Score pondéré | `Σ (note / 5 × poids) / Σ poids × 100` | poids définis avant notation |
| Delta marge | `marge variante − marge base` | en € et en points |

## Points de contrôle

Chaque point a une gravité : **bloquant** (le dossier ne sort pas), **majeur** (à traiter avant envoi), **mineur** (à signaler).

| Gravité | Point | Référence |
| --- | --- | --- |
| bloquant | Périmètres comparés strictement identiques | méthode comparaison |
| majeur | Performances (thermique, acoustique, sécurité) au moins équivalentes | RE 2020 / DTU concernés |
| majeur | Impact planning chiffré en jours | planning |
| bloquant | Conformité au CCTP ou procédure de variante respectée | CCP / CCAP |

## Ratios de contrôle

| Poste | Valeur | Unité |
| --- | --- | --- |
| Surcoût ossature bois vs maçonnerie | 5 – 15 | % |
| Gain de délai préfabrication | 15 – 30 | % du gros œuvre |

*Ratios indicatifs, non contractuels : à remplacer par la base de prix de l'entreprise.*

## Erreurs fréquentes

- Comparer une option finie à une option brute
- Oublier le coût de l'entretien ou des reprises de finition
- Choisir une variante non autorisée par le marché

## Questions à poser avant de chiffrer

- Quelles pondérations pour coût, délai, risque, performance ?
- La variante est-elle autorisée, et sous quelle forme la présenter ?
- Quel horizon pour le coût global ?

## Livrables attendus

- Matrice de comparaison
- Note d'arbitrage
- Chiffrage des variantes

## Ce que ce skill ne fait pas

- Il ne remplace ni une note de calcul signée, ni une étude géotechnique, ni un contrôle réglementaire.
- Il ne certifie pas un prix : un prix n'est juste que rapporté à une base, une date et un lieu.
- Il ne tranche pas une responsabilité contractuelle : les clauses du CCAP priment.

## Utilisation dans BatiChif

La même fiche est embarquée dans la plateforme (onglet **Compétences**) : appliquée à un projet,
ses points de contrôle alimentent l'onglet **Audit** et son avancement est suivi.
