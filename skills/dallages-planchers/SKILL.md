---
name: dallages-planchers
description: "Chiffre dallages sur terre-plein, planchers préfabriqués et chapes : épaisseurs, treillis, isolant, ravoirage, planéité. À utiliser sur les lots 03.2, 07 : Dalle sur terre-plein ou plancher hourdis; Chape fluide, chape sèche ou chape ciment; Reprise de planéité avant revêtement. Fournit la méthode, les formules de métré, les points de contrôle et les ratios de dallages, chapes et planchers."
license: MIT
compatibility: BatiChif (plateforme autonome) ; tout agent lisant le format Agent Skills
metadata:
  famille: Gros œuvre
  lots: 03.2, 07
  source: src/data/competences (généré — ne pas éditer à la main)
---

# Dallages, chapes et planchers

**Famille** : Gros œuvre · **Lots** : 03.2, 07

Chiffre dallages sur terre-plein, planchers préfabriqués et chapes : épaisseurs, treillis, isolant, ravoirage, planéité.

## Quand l'utiliser

- Dalle sur terre-plein ou plancher hourdis
- Chape fluide, chape sèche ou chape ciment
- Reprise de planéité avant revêtement

## Quand ne pas l'utiliser

- Le plan, le descriptif ou le CCTP n'est pas disponible : demander les pièces avant de chiffrer.
- La décision relève d'un bureau d'études (note de calcul signée, dimensionnement structurel) : ce skill prépare le chiffrage, il ne signe pas le calcul.

## Entrées nécessaires

- Plans ou métré existant, avec indice de révision
- Descriptif / CCTP et niveau de finition attendu
- Base de prix ou bordereau de l'entreprise (à défaut, les ratios ci-dessous, explicitement signalés comme indicatifs)

## Méthode

1. Distinguer dallage porté, dallage sur terre-plein et plancher préfabriqué : les prix et les postes diffèrent
2. Chiffrer film polyane, hérisson, isolant, treillis, béton, cure, joint de retrait
3. Vérifier la classe de planéité exigée par le revêtement (P3 pour carrelage, P4 pour souple)
4. Prévoir les joints de retrait et de dilatation, et les seuils
5. Intégrer les réservations, les passages de gaines et les relevés en périphérie

## Formules

| Grandeur | Formule | Remarque |
| --- | --- | --- |
| Volume de dalle | `S × e` | e = 0,10 à 0,20 m selon usage |
| Treillis | `S × 1,10` | 10 % de recouvrements |
| Chape fluide | `S × e (ép. 4 à 7 cm)` | consommation ≈ 20 kg/m²/cm |
| Isolant sous dallage | `S × 1,05` | R requis RE 2020 selon zone et usage |
| Joints de retrait | `surface / 40 m² environ` | tous les 5 à 6 m |

## Points de contrôle

Chaque point a une gravité : **bloquant** (le dossier ne sort pas), **majeur** (à traiter avant envoi), **mineur** (à signaler).

| Gravité | Point | Référence |
| --- | --- | --- |
| majeur | Épaisseur et classe de béton adaptées à l'usage | DTU 13.3 / DTU 26.2 |
| majeur | Film polyane et hérisson prévus sur terre-plein | DTU 13.3 |
| bloquant | Planéité compatible avec le revêtement | DTU 52.1 / 26.2 |
| majeur | Joints de retrait dimensionnés | DTU 13.3 |
| majeur | Résistance thermique de l'isolant vérifiée | RE 2020 |

## Ratios de contrôle

| Poste | Valeur | Unité |
| --- | --- | --- |
| Dallage béton 12 cm sur terre-plein | 55 – 95 | €/m² |
| Chape ciment 5 cm | 28 – 45 | €/m² |
| Chape fluide 5 cm | 32 – 55 | €/m² |

*Ratios indicatifs, non contractuels : à remplacer par la base de prix de l'entreprise.*

## Erreurs fréquentes

- Oublier le polyane et le hérisson
- Chiffrer la chape sans la préparation de support
- Ignorer la planéité exigée par le carreau grande format

## Questions à poser avant de chiffrer

- Dalle portée ou sur terre-plein ?
- Quelle planéité et quel revêtement final ?
- Quel niveau d'isolation et quel R ?
- Chauffage au sol intégré ?

## Livrables attendus

- Coupe de dallage
- Quantitatif chape / dalle
- Note de planéité

## Ce que ce skill ne fait pas

- Il ne remplace ni une note de calcul signée, ni une étude géotechnique, ni un contrôle réglementaire.
- Il ne certifie pas un prix : un prix n'est juste que rapporté à une base, une date et un lieu.
- Il ne tranche pas une responsabilité contractuelle : les clauses du CCAP priment.

## Utilisation dans BatiChif

La même fiche est embarquée dans la plateforme (onglet **Compétences**) : appliquée à un projet,
ses points de contrôle alimentent l'onglet **Audit** et son avancement est suivi.
