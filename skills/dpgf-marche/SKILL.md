---
name: dpgf-marche
description: "Met en forme les pièces écrites d'un marché : DPGF, BPU, décomposition du prix global et forfaitaire, cadre de mémoire technique. À utiliser sur les lots 00 : Réponse à un appel d'offres public ou privé; Le maître d'ouvrage impose un cadre de DPGF; Il faut produire un bordereau de prix unitaires réutilisable. Fournit la méthode, les formules de métré, les points de contrôle et les ratios de dpgf, bpu et pièces de marché."
license: MIT
compatibility: BatiChif (plateforme autonome) ; tout agent lisant le format Agent Skills
metadata:
  famille: Études & métré
  lots: 00
  source: src/data/competences (généré — ne pas éditer à la main)
---

# DPGF, BPU et pièces de marché

**Famille** : Études & métré · **Lots** : 00

Met en forme les pièces écrites d'un marché : DPGF, BPU, décomposition du prix global et forfaitaire, cadre de mémoire technique.

## Quand l'utiliser

- Réponse à un appel d'offres public ou privé
- Le maître d'ouvrage impose un cadre de DPGF
- Il faut produire un bordereau de prix unitaires réutilisable

## Quand ne pas l'utiliser

- Le plan, le descriptif ou le CCTP n'est pas disponible : demander les pièces avant de chiffrer.
- La décision relève d'un bureau d'études (note de calcul signée, dimensionnement structurel) : ce skill prépare le chiffrage, il ne signe pas le calcul.

## Entrées nécessaires

- Plans ou métré existant, avec indice de révision
- Descriptif / CCTP et niveau de finition attendu
- Base de prix ou bordereau de l'entreprise (à défaut, les ratios ci-dessous, explicitement signalés comme indicatifs)

## Méthode

1. Reprendre strictement la structure imposée par le DCE (numérotation, unités, libellés) — ne jamais renommer une ligne
2. Renseigner prix unitaires HT et totaux, laisser vides les lignes non chiffrées plutôt que de mettre 0
3. Vérifier que chaque ligne du BPU est utilisable : désignation, unité, prix, et conditions d'application
4. Pour un marché à forfait, produire la décomposition du prix global : lots, ouvrages, quantités, PU, total
5. Contrôler la somme des lots = montant de l'offre, et que les options/variantes sont chiffrées à part
6. Joindre les sous-détails de prix demandés et la liste des prix nouveaux

## Formules

| Grandeur | Formule | Remarque |
| --- | --- | --- |
| Total d'une ligne | `qté × PU HT` | arrondi au centime, pas au millier |
| Montant de l'offre | `Σ totaux de lots + options retenues` | hors variantes non demandées |
| Prix moyen pondéré | `Σ(qté × PU) / Σ qté` | utile pour comparer deux BPU |

## Points de contrôle

Chaque point a une gravité : **bloquant** (le dossier ne sort pas), **majeur** (à traiter avant envoi), **mineur** (à signaler).

| Gravité | Point | Référence |
| --- | --- | --- |
| bloquant | Structure et unités conformes au cadre du DCE | Code de la commande publique R2112-6 |
| bloquant | Somme des lignes = montant de l'offre | contrôle arithmétique |
| bloquant | Aucune ligne modifiée, ajoutée ou supprimée sans réserve écrite | règlement de consultation |
| majeur | Variantes et options chiffrées séparément | CCP R2151-1 |
| mineur | Prix unitaires cohérents avec le BPU de l'entreprise | cohérence interne |

## Ratios de contrôle

| Poste | Valeur | Unité |
| --- | --- | --- |
| Taux de TVA marché public de travaux | 20 | % |
| Retenue de garantie | 5 | % du marché |

*Ratios indicatifs, non contractuels : à remplacer par la base de prix de l'entreprise.*

## Erreurs fréquentes

- Ajouter une ligne « divers » non prévue au cadre
- Laisser un prix à 0 au lieu de ne rien indiquer : l'offre devient ambiguë
- Oublier de chiffrer une option demandée, ce qui rend l'offre irrégulière

## Questions à poser avant de chiffrer

- Quel cadre de DPGF est imposé et sous quel format (XLSX, PDF) ?
- Les variantes sont-elles autorisées, exigées, interdites ?
- Un sous-détail de prix est-il demandé pour certaines lignes ?

## Livrables attendus

- DPGF rempli
- BPU de l'entreprise
- Sous-détails de prix
- Liste des prix nouveaux

## Ce que ce skill ne fait pas

- Il ne remplace ni une note de calcul signée, ni une étude géotechnique, ni un contrôle réglementaire.
- Il ne certifie pas un prix : un prix n'est juste que rapporté à une base, une date et un lieu.
- Il ne tranche pas une responsabilité contractuelle : les clauses du CCAP priment.

## Utilisation dans BatiChif

La même fiche est embarquée dans la plateforme (onglet **Compétences**) : appliquée à un projet,
ses points de contrôle alimentent l'onglet **Audit** et son avancement est suivi.
