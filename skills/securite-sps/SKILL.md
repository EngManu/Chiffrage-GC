---
name: securite-sps
description: "Identifie les obligations de sécurité et les moyens à chiffrer : protections collectives, échafaudages, PPSPS, coordination SPS. À utiliser sur les lots 00 : Chantier avec plusieurs entreprises; Travaux en hauteur, fouilles, coactivité; Chiffrage des installations de chantier. Fournit la méthode, les formules de métré, les points de contrôle et les ratios de sécurité et coordination sps."
license: MIT
compatibility: BatiChif (plateforme autonome) ; tout agent lisant le format Agent Skills
metadata:
  famille: Réglementaire & sécurité
  lots: 00
  source: src/data/competences (généré — ne pas éditer à la main)
---

# Sécurité et coordination SPS

**Famille** : Réglementaire & sécurité · **Lots** : 00

Identifie les obligations de sécurité et les moyens à chiffrer : protections collectives, échafaudages, PPSPS, coordination SPS.

## Quand l'utiliser

- Chantier avec plusieurs entreprises
- Travaux en hauteur, fouilles, coactivité
- Chiffrage des installations de chantier

## Quand ne pas l'utiliser

- Le plan, le descriptif ou le CCTP n'est pas disponible : demander les pièces avant de chiffrer.
- La décision relève d'un bureau d'études (note de calcul signée, dimensionnement structurel) : ce skill prépare le chiffrage, il ne signe pas le calcul.

## Entrées nécessaires

- Plans ou métré existant, avec indice de révision
- Descriptif / CCTP et niveau de finition attendu
- Base de prix ou bordereau de l'entreprise (à défaut, les ratios ci-dessous, explicitement signalés comme indicatifs)

## Méthode

1. Identifier le régime : opération de bâtiment, génie civil, ou travaux dangereux ; présence d'un CSPS selon seuils
2. Lister les risques par phase : chute de hauteur, fouille, manutention, électrique, amiante, coactivité
3. Chiffrer les protections collectives avant les EPI : garde-corps, filets, échafaudages, étaiements, blindages
4. Prévoir installations de chantier : base vie, sanitaires, vestiaires, clôtures, signalisation, accès pompiers
5. Établir le PPSPS et le plan d'installation de chantier, prévoir les réunions de coordination
6. Contrôler la conformité des sous-traitants (habilitations, PPSPS, accueil sécurité)

## Formules

| Grandeur | Formule | Remarque |
| --- | --- | --- |
| Surface d'échafaudage | `S façade × 1,0 à 1,3` | majoration pour décrochements |
| Effectif de pointe | `Σ effectifs simultanés par lot` | dimensionne base vie et sanitaires |
| Coût installations de chantier | `2 à 6 % du montant des travaux` | selon taille et durée |

## Points de contrôle

Chaque point a une gravité : **bloquant** (le dossier ne sort pas), **majeur** (à traiter avant envoi), **mineur** (à signaler).

| Gravité | Point | Référence |
| --- | --- | --- |
| bloquant | Protections collectives chiffrées (échafaudage, garde-corps, filets) | Code du travail R4323 |
| majeur | Installations de chantier dimensionnées | Code du travail R4228 |
| bloquant | PPSPS et coordination SPS prévus | Code du travail L4532-2 |
| majeur | Habilitations et accueil sécurité des intervenants | Code du travail R4141 |
| bloquant | Repérage amiante avant travaux si bâti ancien | Code du travail R4412-97 |

## Ratios de contrôle

| Poste | Valeur | Unité |
| --- | --- | --- |
| Installations de chantier | 2 – 6 | % des travaux |
| Échafaudage de façade | 12 – 28 | €/m² de façade |
| Coordination SPS | 0,3 – 1,0 | % des travaux |

*Ratios indicatifs, non contractuels : à remplacer par la base de prix de l'entreprise.*

## Erreurs fréquentes

- Chiffrer les EPI au lieu des protections collectives
- Oublier la coordination SPS dans les petits chantiers à coactivité
- Négliger les fouilles non blindées
- Démarrer sans repérage amiante en rénovation

## Questions à poser avant de chiffrer

- Y a-t-il un CSPS désigné ?
- Quelles phases ont de la coactivité ?
- Un repérage amiante est-il fourni ?
- Quelles contraintes d'accès et de voirie ?

## Livrables attendus

- Plan d'installation de chantier
- PPSPS
- Chiffrage des protections collectives

## Ce que ce skill ne fait pas

- Il ne remplace ni une note de calcul signée, ni une étude géotechnique, ni un contrôle réglementaire.
- Il ne certifie pas un prix : un prix n'est juste que rapporté à une base, une date et un lieu.
- Il ne tranche pas une responsabilité contractuelle : les clauses du CCAP priment.

## Utilisation dans BatiChif

La même fiche est embarquée dans la plateforme (onglet **Compétences**) : appliquée à un projet,
ses points de contrôle alimentent l'onglet **Audit** et son avancement est suivi.
