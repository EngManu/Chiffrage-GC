---
name: beton-arme-dtu21
description: "Chiffre voiles, poteaux, poutres et planchers béton : coffrage, béton, acier, étaiement, avec les contrôles de conformité essentiels. À utiliser sur les lots 03 : Voiles banchés, poteaux, poutres, planchers coulés en place; Préfabrication partielle envisagée; Contrôle d'un quantitatif de structure. Fournit la méthode, les formules de métré, les points de contrôle et les ratios de structures en béton armé (dtu 21, eurocode 2)."
license: MIT
compatibility: BatiChif (plateforme autonome) ; tout agent lisant le format Agent Skills
metadata:
  famille: Gros œuvre
  lots: 03
  source: src/data/competences (généré — ne pas éditer à la main)
---

# Structures en béton armé (DTU 21, Eurocode 2)

**Famille** : Gros œuvre · **Lots** : 03

Chiffre voiles, poteaux, poutres et planchers béton : coffrage, béton, acier, étaiement, avec les contrôles de conformité essentiels.

## Quand l'utiliser

- Voiles banchés, poteaux, poutres, planchers coulés en place
- Préfabrication partielle envisagée
- Contrôle d'un quantitatif de structure

## Quand ne pas l'utiliser

- Le plan, le descriptif ou le CCTP n'est pas disponible : demander les pièces avant de chiffrer.
- La décision relève d'un bureau d'études (note de calcul signée, dimensionnement structurel) : ce skill prépare le chiffrage, il ne signe pas le calcul.

## Entrées nécessaires

- Plans ou métré existant, avec indice de révision
- Descriptif / CCTP et niveau de finition attendu
- Base de prix ou bordereau de l'entreprise (à défaut, les ratios ci-dessous, explicitement signalés comme indicatifs)

## Méthode

1. Lister les éléments porteurs avec dimensions, hauteurs et niveaux
2. Calculer coffrage, béton et acier séparément (trois postes de prix très différents)
3. Estimer le ratio d'acier par élément (voile 60–100 kg/m³, poteau 100–160, poutre 120–200, plancher 80–130)
4. Chiffrer l'étaiement et les reprises de charge pour les planchers coulés en place
5. Intégrer les sujétions : réservations, trémies, incorporations, joints de dilatation, cure du béton
6. Vérifier classe d'exposition (XC1 logement, XC4 extérieur, XS1 bord de mer) et enrobage associé

## Formules

| Grandeur | Formule | Remarque |
| --- | --- | --- |
| Volume de béton d'un voile | `L × H × e` | déduire les ouvertures > 0,50 m² |
| Coffrage de voile | `2 × L × H` | 1 côté si banché contre paroi existante |
| Volume de plancher | `S × e` | e = 0,15 à 0,25 m, majorer 5 % pour la flèche |
| Quantité d'acier | `V béton × ratio kg/m³` | affiner avec le plan de ferraillage |
| Poids d'une barre HA | `(d²/162) kg/m` | d en mm : HA12 = 0,888 kg/m |
| Étaiement | `m² de plancher × nombre de niveaux étayés` | postes et filets de sécurité |

## Points de contrôle

Chaque point a une gravité : **bloquant** (le dossier ne sort pas), **majeur** (à traiter avant envoi), **mineur** (à signaler).

| Gravité | Point | Référence |
| --- | --- | --- |
| bloquant | Classe de béton et classe d'exposition définies | NF EN 206/CN, Eurocode 2 |
| bloquant | Enrobage conforme à la classe d'exposition | Eurocode 2 §4.4 |
| majeur | Coffrage et étaiement quantifiés séparément du béton | décomposition de prix |
| majeur | Ouvertures et réservations déduites ou reconstituées | cohérence métré |
| majeur | Joints de dilatation et de retrait prévus | DTU 21 |
| mineur | Cure du béton prévue au CCTP | DTU 21 |

## Ratios de contrôle

| Poste | Valeur | Unité |
| --- | --- | --- |
| Voile BA 20 cm | 160 – 260 | €/m² |
| Plancher BA 20 cm | 120 – 200 | €/m² |
| Béton C25/30 pompé | 130 – 190 | €/m³ |

*Ratios indicatifs, non contractuels : à remplacer par la base de prix de l'entreprise.*

## Erreurs fréquentes

- Chiffrer le béton sans le coffrage, qui coûte souvent plus cher
- Oublier l'étaiement des planchers coulés en place
- Utiliser un ratio d'acier unique pour tous les éléments
- Ne pas déduire les trémies, puis les compter deux fois

## Questions à poser avant de chiffrer

- Quel plan de ferraillage et quel bureau d'études ?
- Quelles classes d'exposition par élément ?
- Béton prêt à l'emploi ou chantier ?
- Quelles cadences de décoffrage attendues ?

## Livrables attendus

- Quantitatif structure
- Plan de coffrage
- Note d'hypothèses béton / acier

## Ce que ce skill ne fait pas

- Il ne remplace ni une note de calcul signée, ni une étude géotechnique, ni un contrôle réglementaire.
- Il ne certifie pas un prix : un prix n'est juste que rapporté à une base, une date et un lieu.
- Il ne tranche pas une responsabilité contractuelle : les clauses du CCAP priment.

## Utilisation dans BatiChif

La même fiche est embarquée dans la plateforme (onglet **Compétences**) : appliquée à un projet,
ses points de contrôle alimentent l'onglet **Audit** et son avancement est suivi.
