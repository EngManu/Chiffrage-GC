---
name: planning-ordonnancement
description: "Construit un planning réaliste : enchaînements, chemin critique, cadences, aléas climatiques et jalons contractuels. À utiliser sur les lots 00 : Il faut produire un planning contractuel ou d'exécution; Une date de livraison est imposée; Il faut arbitrer entre effectifs et durée. Fournit la méthode, les formules de métré, les points de contrôle et les ratios de planning et ordonnancement."
license: MIT
compatibility: BatiChif (plateforme autonome) ; tout agent lisant le format Agent Skills
metadata:
  famille: Exécution & gestion
  lots: 00
  source: src/data/competences (généré — ne pas éditer à la main)
---

# Planning et ordonnancement

**Famille** : Exécution & gestion · **Lots** : 00

Construit un planning réaliste : enchaînements, chemin critique, cadences, aléas climatiques et jalons contractuels.

## Quand l'utiliser

- Il faut produire un planning contractuel ou d'exécution
- Une date de livraison est imposée
- Il faut arbitrer entre effectifs et durée

## Quand ne pas l'utiliser

- Le plan, le descriptif ou le CCTP n'est pas disponible : demander les pièces avant de chiffrer.
- La décision relève d'un bureau d'études (note de calcul signée, dimensionnement structurel) : ce skill prépare le chiffrage, il ne signe pas le calcul.

## Entrées nécessaires

- Plans ou métré existant, avec indice de révision
- Descriptif / CCTP et niveau de finition attendu
- Base de prix ou bordereau de l'entreprise (à défaut, les ratios ci-dessous, explicitement signalés comme indicatifs)

## Méthode

1. Découper en tâches de durée maîtrisée (2 à 10 jours ouvrés), rattachées à un lot
2. Établir les dépendances : fin-début, chevauchements autorisés, contraintes de séchage et de décoffrage
3. Calculer le chemin critique : toute tâche dont le retard décale la livraison
4. Appliquer les cadences : heures productives par jour, nombre d'équipes, jours ouvrés réels
5. Ajouter les aléas : intempéries (1 à 3 mois non travaillés selon le lot), congés, délais de livraison fournisseurs
6. Vérifier la cohérence avec les pénalités et poser les jalons de paiement

## Formules

| Grandeur | Formule | Remarque |
| --- | --- | --- |
| Durée d'une tâche | `quantité / (cadence × effectif)` | cadence en unité/heure ou m²/jour |
| Marge totale | `date au plus tard − date au plus tôt` | marge nulle = tâche critique |
| Effectif nécessaire | `quantité / (cadence × durée disponible)` | à comparer à l'effectif réel |
| Décalage climatique | `jours calendaires × (1 − taux de jours travaillables)` | gros œuvre : 80 à 88 % |

## Points de contrôle

Chaque point a une gravité : **bloquant** (le dossier ne sort pas), **majeur** (à traiter avant envoi), **mineur** (à signaler).

| Gravité | Point | Référence |
| --- | --- | --- |
| majeur | Chemin critique identifié et documenté | gestion de projet |
| bloquant | Durées cohérentes avec les cadences et l'effectif | cohérence interne |
| majeur | Aléas climatiques et jours fériés intégrés | calendrier |
| majeur | Délais de livraison fournisseurs pris en compte | approvisionnement |
| mineur | Jalons contractuels repérés | CCAP |

## Ratios de contrôle

| Poste | Valeur | Unité |
| --- | --- | --- |
| Maison individuelle 120 m² | 8 – 12 | mois |
| Jours travaillables gros œuvre | 80 – 88 | % |
| Jours travaillables finitions | 92 – 96 | % |

*Ratios indicatifs, non contractuels : à remplacer par la base de prix de l'entreprise.*

## Erreurs fréquentes

- Enchaîner tous les lots en série sans chevauchement
- Oublier les temps de séchage et de décoffrage
- Planifier 100 % de jours travaillables
- Ignorer la disponibilité réelle des équipes

## Questions à poser avant de chiffrer

- Quelle date de livraison contractuelle ?
- Quels effectifs sont disponibles par lot ?
- Y a-t-il des contraintes d'accès ou de phasage ?
- Quels jalons de paiement ?

## Livrables attendus

- Planning Gantt
- Liste des tâches critiques
- Histogramme des effectifs

## Ce que ce skill ne fait pas

- Il ne remplace ni une note de calcul signée, ni une étude géotechnique, ni un contrôle réglementaire.
- Il ne certifie pas un prix : un prix n'est juste que rapporté à une base, une date et un lieu.
- Il ne tranche pas une responsabilité contractuelle : les clauses du CCAP priment.

## Utilisation dans BatiChif

La même fiche est embarquée dans la plateforme (onglet **Compétences**) : appliquée à un projet,
ses points de contrôle alimentent l'onglet **Audit** et son avancement est suivi.
