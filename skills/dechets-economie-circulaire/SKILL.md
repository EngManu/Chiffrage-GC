---
name: dechets-economie-circulaire
description: "Chiffre la gestion des déchets de chantier : tri, contenants, évacuations, traçabilité et réemploi, avec les obligations réglementaires. À utiliser sur les lots 00, 10 : Tout chantier produisant des déchets (neuf ou rénovation); Dépose et démolition; Objectif de valorisation imposé au marché. Fournit la méthode, les formules de métré, les points de contrôle et les ratios de déchets et économie circulaire."
license: MIT
compatibility: BatiChif (plateforme autonome) ; tout agent lisant le format Agent Skills
metadata:
  famille: Exécution & gestion
  lots: 00, 10
  source: src/data/competences (généré — ne pas éditer à la main)
---

# Déchets et économie circulaire

**Famille** : Exécution & gestion · **Lots** : 00, 10

Chiffre la gestion des déchets de chantier : tri, contenants, évacuations, traçabilité et réemploi, avec les obligations réglementaires.

## Quand l'utiliser

- Tout chantier produisant des déchets (neuf ou rénovation)
- Dépose et démolition
- Objectif de valorisation imposé au marché

## Quand ne pas l'utiliser

- Le plan, le descriptif ou le CCTP n'est pas disponible : demander les pièces avant de chiffrer.
- La décision relève d'un bureau d'études (note de calcul signée, dimensionnement structurel) : ce skill prépare le chiffrage, il ne signe pas le calcul.

## Entrées nécessaires

- Plans ou métré existant, avec indice de révision
- Descriptif / CCTP et niveau de finition attendu
- Base de prix ou bordereau de l'entreprise (à défaut, les ratios ci-dessous, explicitement signalés comme indicatifs)

## Méthode

1. Estimer les volumes par flux : gravats, bois, métaux, plâtres, emballages, DEEE, déchets dangereux
2. Dimensionner les contenants et la fréquence d'enlèvement selon la durée et la place disponible
3. Chiffrer les bennes, le transport et les coûts de dépôt ou de valorisation (filières REP)
4. Prévoir le tri à la source, la signalétique et le registre de suivi des déchets
5. Identifier les possibilités de réemploi (terres, tuiles, pavés) et les plateformes locales
6. Prévoir le diagnostic PEMD en rénovation significative

## Formules

| Grandeur | Formule | Remarque |
| --- | --- | --- |
| Volume de gravats | `surface démolie × épaisseur × foisonnement 1,3 à 1,5` | puis conversion en bennes de 3 à 7 m³ |
| Nombre de bennes | `volume total / volume de benne` | ajouter une benne par flux trié |
| Taux de valorisation | `masse valorisée / masse totale` | objectif réglementaire croissant |

## Points de contrôle

Chaque point a une gravité : **bloquant** (le dossier ne sort pas), **majeur** (à traiter avant envoi), **mineur** (à signaler).

| Gravité | Point | Référence |
| --- | --- | --- |
| majeur | Flux de déchets identifiés et chiffrés | loi AGEC / décret 2020-1817 |
| majeur | Contenants et évacuations prévus | bonne pratique chantier |
| bloquant | Diagnostic PEMD en rénovation significative | décret 2020-1817 |
| majeur | Traçabilité et registre de suivi prévus | décret 2021-1344 |

## Ratios de contrôle

| Poste | Valeur | Unité |
| --- | --- | --- |
| Déchets de démolition | 0,6 – 1,2 | m³/m² démoli |
| Benne et évacuation | 250 – 600 | €/benne |
| Coût déchets en neuf | 1 – 3 | % des travaux |

*Ratios indicatifs, non contractuels : à remplacer par la base de prix de l'entreprise.*

## Erreurs fréquentes

- Oublier les déchets dans le chiffrage ou les sous-estimer
- Mélanger les flux et perdre la valorisation
- Négliger les déchets dangereux (amiante, plomb, peintures)

## Questions à poser avant de chiffrer

- Quelle surface et quelles démolitions ?
- Quel objectif de valorisation ?
- Un diagnostic PEMD ou amiante existe-t-il ?
- Quelle place pour les bennes sur site ?

## Livrables attendus

- Estimation des flux
- Plan de tri
- Bordereau de suivi des déchets

## Ce que ce skill ne fait pas

- Il ne remplace ni une note de calcul signée, ni une étude géotechnique, ni un contrôle réglementaire.
- Il ne certifie pas un prix : un prix n'est juste que rapporté à une base, une date et un lieu.
- Il ne tranche pas une responsabilité contractuelle : les clauses du CCAP priment.

## Utilisation dans BatiChif

La même fiche est embarquée dans la plateforme (onglet **Compétences**) : appliquée à un projet,
ses points de contrôle alimentent l'onglet **Audit** et son avancement est suivi.
