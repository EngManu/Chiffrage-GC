---
name: menuiseries-dtu36
description: "Chiffre fenêtres, portes, volets et fermetures : dimensions de passage, types de pose, performances et finitions. À utiliser sur les lots 05 : Fourniture et pose de menuiseries extérieures ou intérieures; Remplacement avec reprise de tableau; Vérification des performances annoncées. Fournit la méthode, les formules de métré, les points de contrôle et les ratios de menuiseries et fermetures (dtu 36.5 / 37.1)."
license: MIT
compatibility: BatiChif (plateforme autonome) ; tout agent lisant le format Agent Skills
metadata:
  famille: Enveloppe
  lots: 05
  source: src/data/competences (généré — ne pas éditer à la main)
---

# Menuiseries et fermetures (DTU 36.5 / 37.1)

**Famille** : Enveloppe · **Lots** : 05

Chiffre fenêtres, portes, volets et fermetures : dimensions de passage, types de pose, performances et finitions.

## Quand l'utiliser

- Fourniture et pose de menuiseries extérieures ou intérieures
- Remplacement avec reprise de tableau
- Vérification des performances annoncées

## Quand ne pas l'utiliser

- Le plan, le descriptif ou le CCTP n'est pas disponible : demander les pièces avant de chiffrer.
- La décision relève d'un bureau d'études (note de calcul signée, dimensionnement structurel) : ce skill prépare le chiffrage, il ne signe pas le calcul.

## Entrées nécessaires

- Plans ou métré existant, avec indice de révision
- Descriptif / CCTP et niveau de finition attendu
- Base de prix ou bordereau de l'entreprise (à défaut, les ratios ci-dessous, explicitement signalés comme indicatifs)

## Méthode

1. Relever les dimensions de passage (largeur × hauteur) et non les dimensions hors-tout seules
2. Distinguer la pose en applique, en feuillure, tunnel ou rénovation : le temps de pose varie du simple au triple
3. Vérifier les performances : Uw, Sw (facteur solaire), acoustique (Rw+Ctr), classement AEV
4. Chiffrer les accessoires : quincaillerie, poignées, vitrage, allège, tablette, volets roulants avec coffre et commande
5. Intégrer les reprises : calfeutrement, bavettes, appuis, habillages intérieurs, traitement des tableaux
6. Vérifier la cohérence avec l'exposition (vent, pluie) et le classement AEV requis

## Formules

| Grandeur | Formule | Remarque |
| --- | --- | --- |
| Surface de menuiserie | `L × H (tableau)` | surface de déduction du mur |
| Linéaire de calfeutrement | `2 × (L + H)` | joint périphérique |
| Déperdition de la baie | `Uw × S × ΔT` | comparer les options de vitrage |
| Nombre de volets | `nb de baies équipées` | ajouter coffres et commandes |

## Points de contrôle

Chaque point a une gravité : **bloquant** (le dossier ne sort pas), **majeur** (à traiter avant envoi), **mineur** (à signaler).

| Gravité | Point | Référence |
| --- | --- | --- |
| bloquant | Uw et Sw conformes à l'exigence du marché | RE 2020 / DTU 36.5 |
| majeur | Classement AEV adapté à l'exposition | DTU 36.5 / NF EN 14351 |
| majeur | Type de pose identifié et chiffré | DTU 36.5 |
| majeur | Reprises de tableaux et calfeutrement inclus | DTU 36.5 |
| mineur | Coffres de volets roulants et commandes prévus | DTU 36.5 |

## Ratios de contrôle

| Poste | Valeur | Unité |
| --- | --- | --- |
| Fenêtre PVC 2 vantaux posée | 450 – 900 | €/U |
| Fenêtre alu | 700 – 1 500 | €/U |
| Volet roulant avec coffre | 350 – 750 | €/U |

*Ratios indicatifs, non contractuels : à remplacer par la base de prix de l'entreprise.*

## Erreurs fréquentes

- Confondre dimensions de passage et hors-tout
- Oublier les reprises de finition après dépose
- Négliger le classement AEV en zone exposée
- Chiffrer une rénovation comme une pose neuve

## Questions à poser avant de chiffrer

- Pose neuve ou rénovation ?
- Quelles performances Uw / Sw / acoustique ?
- Quel type de fermeture (volet roulant, battant, store) ?
- Quelles reprises de finition sont attendues ?

## Livrables attendus

- Tableau des menuiseries
- Fiche de performances
- Quantitatif accessoires

## Ce que ce skill ne fait pas

- Il ne remplace ni une note de calcul signée, ni une étude géotechnique, ni un contrôle réglementaire.
- Il ne certifie pas un prix : un prix n'est juste que rapporté à une base, une date et un lieu.
- Il ne tranche pas une responsabilité contractuelle : les clauses du CCAP priment.

## Utilisation dans BatiChif

La même fiche est embarquée dans la plateforme (onglet **Compétences**) : appliquée à un projet,
ses points de contrôle alimentent l'onglet **Audit** et son avancement est suivi.
