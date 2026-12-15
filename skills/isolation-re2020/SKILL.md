---
name: isolation-re2020
description: "Chiffre les isolants et vérifie les résistances thermiques, l'étanchéité à l'air et les points faibles de l'enveloppe selon la RE 2020. À utiliser sur les lots 04, 06, 07 : Construction neuve soumise à la RE 2020; Rénovation avec objectif de performance; Vérification du R annoncé dans un devis. Fournit la méthode, les formules de métré, les points de contrôle et les ratios de isolation et exigences re 2020."
license: MIT
compatibility: BatiChif (plateforme autonome) ; tout agent lisant le format Agent Skills
metadata:
  famille: Enveloppe
  lots: 04, 06, 07
  source: src/data/competences (généré — ne pas éditer à la main)
---

# Isolation et exigences RE 2020

**Famille** : Enveloppe · **Lots** : 04, 06, 07

Chiffre les isolants et vérifie les résistances thermiques, l'étanchéité à l'air et les points faibles de l'enveloppe selon la RE 2020.

## Quand l'utiliser

- Construction neuve soumise à la RE 2020
- Rénovation avec objectif de performance
- Vérification du R annoncé dans un devis

## Quand ne pas l'utiliser

- Le plan, le descriptif ou le CCTP n'est pas disponible : demander les pièces avant de chiffrer.
- La décision relève d'un bureau d'études (note de calcul signée, dimensionnement structurel) : ce skill prépare le chiffrage, il ne signe pas le calcul.

## Entrées nécessaires

- Plans ou métré existant, avec indice de révision
- Descriptif / CCTP et niveau de finition attendu
- Base de prix ou bordereau de l'entreprise (à défaut, les ratios ci-dessous, explicitement signalés comme indicatifs)

## Méthode

1. Identifier la paroi et le R exigé : combles perdus R ≥ 7 à 8, rampants R ≥ 6, murs R ≥ 4, plancher bas R ≥ 4 (ordres de grandeur usuels)
2. Calculer R = e / λ pour chaque couche et additionner les résistances de surface
3. Chiffrer isolant + pare-vapeur + étanchéité à l'air + finition, jamais l'isolant seul
4. Traiter les ponts thermiques : liaisons mur/plancher, tableaux, appuis de baie, acrotères
5. Prévoir le test d'étanchéité à l'air (valeur cible ≤ 0,6 m³/h/m² en maison) et les reprises
6. Vérifier la compatibilité : isolant biosourcé et épaisseur, lame d'air ventilée, gestion de la vapeur selon la paroi

## Formules

| Grandeur | Formule | Remarque |
| --- | --- | --- |
| Résistance thermique | `R = e / λ` | e en m, λ en W/m·K |
| Résistance totale de paroi | `Rtot = ΣR + Rsi + Rse` | Rsi 0,13 / Rse 0,04 en horizontal |
| Transmittance | `U = 1 / Rtot` | plus U est bas, plus la paroi isole |
| Épaisseur pour un R visé | `e = R × λ` | R6 avec λ 0,032 → 19 cm |
| Déperditions par paroi | `U × S × ΔT` | comparaison relative des parois |

## Points de contrôle

Chaque point a une gravité : **bloquant** (le dossier ne sort pas), **majeur** (à traiter avant envoi), **mineur** (à signaler).

| Gravité | Point | Référence |
| --- | --- | --- |
| bloquant | R de chaque paroi ≥ exigence RE 2020 ou objectif du marché | RE 2020 |
| majeur | Pare-vapeur et étanchéité à l'air chiffrés | DTU 25.41 / RE 2020 |
| majeur | Points singuliers et ponts thermiques traités | RE 2020 |
| majeur | Test d'étanchéité à l'air prévu au marché | RE 2020 |
| bloquant | Compatibilité vapeur / humidité de la paroi | DTU 20.1 / règles CAPRICCI |

## Ratios de contrôle

| Poste | Valeur | Unité |
| --- | --- | --- |
| Isolation combles soufflée | 20 – 40 | €/m² |
| Isolation rampants laine minérale | 30 – 65 | €/m² |
| ITE polystyrène 16 cm | 120 – 190 | €/m² |

*Ratios indicatifs, non contractuels : à remplacer par la base de prix de l'entreprise.*

## Erreurs fréquentes

- Annoncer un R sans vérifier l'épaisseur réelle posée
- Oublier le pare-vapeur, puis constater des condensations
- Négliger les ponts thermiques, qui annulent le gain
- Comparer des isolants sur le seul λ sans regarder le comportement à l'humidité

## Questions à poser avant de chiffrer

- Quelle exigence RE 2020 ou quel niveau de performance visé ?
- Quel isolant et quelle épaisseur disponible ?
- Un test d'étanchéité à l'air est-il demandé ?
- Y a-t-il des contraintes d'épaisseur (tableaux, rampant) ?

## Livrables attendus

- Fiche de résistances par paroi
- Quantitatif isolants
- Liste des ponts thermiques traités

## Ce que ce skill ne fait pas

- Il ne remplace ni une note de calcul signée, ni une étude géotechnique, ni un contrôle réglementaire.
- Il ne certifie pas un prix : un prix n'est juste que rapporté à une base, une date et un lieu.
- Il ne tranche pas une responsabilité contractuelle : les clauses du CCAP priment.

## Utilisation dans BatiChif

La même fiche est embarquée dans la plateforme (onglet **Compétences**) : appliquée à un projet,
ses points de contrôle alimentent l'onglet **Audit** et son avancement est suivi.
