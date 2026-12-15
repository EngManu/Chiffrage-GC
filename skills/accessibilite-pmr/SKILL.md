---
name: accessibilite-pmr
description: "Vérifie et chiffre les adaptations d'accessibilité : largeurs de passage, pentes, sanitaires adaptés, signalétique et cheminements. À utiliser sur les lots 05, 06, 10 : Établissement recevant du public; Logement adapté ou rénovation pour mobilité réduite; Contrôle d'un plan avant dépôt de permis. Fournit la méthode, les formules de métré, les points de contrôle et les ratios de accessibilité et usage (pmr)."
license: MIT
compatibility: BatiChif (plateforme autonome) ; tout agent lisant le format Agent Skills
metadata:
  famille: Réglementaire & sécurité
  lots: 05, 06, 10
  source: src/data/competences (généré — ne pas éditer à la main)
---

# Accessibilité et usage (PMR)

**Famille** : Réglementaire & sécurité · **Lots** : 05, 06, 10

Vérifie et chiffre les adaptations d'accessibilité : largeurs de passage, pentes, sanitaires adaptés, signalétique et cheminements.

## Quand l'utiliser

- Établissement recevant du public
- Logement adapté ou rénovation pour mobilité réduite
- Contrôle d'un plan avant dépôt de permis

## Quand ne pas l'utiliser

- Le plan, le descriptif ou le CCTP n'est pas disponible : demander les pièces avant de chiffrer.
- La décision relève d'un bureau d'études (note de calcul signée, dimensionnement structurel) : ce skill prépare le chiffrage, il ne signe pas le calcul.

## Entrées nécessaires

- Plans ou métré existant, avec indice de révision
- Descriptif / CCTP et niveau de finition attendu
- Base de prix ou bordereau de l'entreprise (à défaut, les ratios ci-dessous, explicitement signalés comme indicatifs)

## Méthode

1. Identifier le cadre applicable : ERP neuf/existant, logement adapté, habitation individuelle
2. Contrôler les cheminements : largeur ≥ 1,20 m, pente ≤ 5 %, palier de repos, contraste visuel
3. Vérifier les portes : largeur de passage ≥ 0,83 m, manœuvre, poignée à 0,90 m
4. Contrôler les sanitaires adaptés : surface, barres d'appui, hauteur de cuvette, lavabo accessible
5. Chiffrer les adaptations : élargissements, rampes, sanitaires, signalétique, automatismes
6. Documenter l'attestation d'accessibilité et les dérogations éventuelles

## Formules

| Grandeur | Formule | Remarque |
| --- | --- | --- |
| Longueur de rampe | `dénivelé / pente` | 5 % maxi : 1 m de dénivelé = 20 m de rampe |
| Aire de rotation | `diamètre 1,50 m` | sanitaire et paliers |
| Largeur de passage utile | `≥ 0,83 m porte, ≥ 1,20 m couloir` | Arrêté du 20 avril 2017 |

## Points de contrôle

Chaque point a une gravité : **bloquant** (le dossier ne sort pas), **majeur** (à traiter avant envoi), **mineur** (à signaler).

| Gravité | Point | Référence |
| --- | --- | --- |
| bloquant | Largeurs de passage et pentes conformes | arrêté du 20 avril 2017 |
| bloquant | Sanitaire adapté en nombre suffisant | arrêté du 20 avril 2017 |
| majeur | Contrastes visuels et signalétique prévus | arrêté du 20 avril 2017 |
| majeur | Attestation d'accessibilité prévue | code de la construction L111-7-4 |

## Ratios de contrôle

| Poste | Valeur | Unité |
| --- | --- | --- |
| Rampe extérieure | 600 – 1 300 | €/ml |
| Salle de bain adaptée | 5 000 – 12 000 | €/U |
| Élargissement de porte | 500 – 1 200 | €/U |

*Ratios indicatifs, non contractuels : à remplacer par la base de prix de l'entreprise.*

## Erreurs fréquentes

- Prévoir une rampe trop courte donc trop pentue
- Oublier les aires de rotation devant les portes
- Compter les barres d'appui sans vérifier les fixations

## Questions à poser avant de chiffrer

- ERP, logement adapté ou habitation ?
- Quel type de handicap cible ?
- Quelles dérogations sont envisagées ?
- Qui établit l'attestation ?

## Livrables attendus

- Fiche de contrôle accessibilité
- Plan des adaptations
- Quantitatif des travaux d'adaptation

## Ce que ce skill ne fait pas

- Il ne remplace ni une note de calcul signée, ni une étude géotechnique, ni un contrôle réglementaire.
- Il ne certifie pas un prix : un prix n'est juste que rapporté à une base, une date et un lieu.
- Il ne tranche pas une responsabilité contractuelle : les clauses du CCAP priment.

## Utilisation dans BatiChif

La même fiche est embarquée dans la plateforme (onglet **Compétences**) : appliquée à un projet,
ses points de contrôle alimentent l'onglet **Audit** et son avancement est suivi.
