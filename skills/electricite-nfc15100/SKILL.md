---
name: electricite-nfc15100
description: "Chiffre les installations électriques : circuits, points lumineux, prises, tableau, protections et réseaux de communication. À utiliser sur les lots 06 : Installation électrique neuve; Rénovation avec mise en sécurité; Vérification de conformité Consuel. Fournit la méthode, les formules de métré, les points de contrôle et les ratios de électricité et courants faibles (nf c 15-100)."
license: MIT
compatibility: BatiChif (plateforme autonome) ; tout agent lisant le format Agent Skills
metadata:
  famille: Lots techniques
  lots: 06
  source: src/data/competences (généré — ne pas éditer à la main)
---

# Électricité et courants faibles (NF C 15-100)

**Famille** : Lots techniques · **Lots** : 06

Chiffre les installations électriques : circuits, points lumineux, prises, tableau, protections et réseaux de communication.

## Quand l'utiliser

- Installation électrique neuve
- Rénovation avec mise en sécurité
- Vérification de conformité Consuel

## Quand ne pas l'utiliser

- Le plan, le descriptif ou le CCTP n'est pas disponible : demander les pièces avant de chiffrer.
- La décision relève d'un bureau d'études (note de calcul signée, dimensionnement structurel) : ce skill prépare le chiffrage, il ne signe pas le calcul.

## Entrées nécessaires

- Plans ou métré existant, avec indice de révision
- Descriptif / CCTP et niveau de finition attendu
- Base de prix ou bordereau de l'entreprise (à défaut, les ratios ci-dessous, explicitement signalés comme indicatifs)

## Méthode

1. Définir le niveau d'équipement (NF C 15-100 : 1, 2 ou 3) et le nombre minimal de circuits par logement
2. Compter par type : points d'éclairage, prises 16 A, prises 32 A spécialisées, inter ou va-et-vient, télérupteurs
3. Dimensionner le tableau : nombre de modules, différentiels 30 mA, parafoudre selon zone, repérage
4. Prévoir les liaisons équipotentielles, la prise de terre et la GTL
5. Chiffrer les courants faibles : réseau informatique, TV, téléphone, interphone, alarme, domotique
6. Intégrer les essais, la mesure de terre et l'attestation Consuel

## Formules

| Grandeur | Formule | Remarque |
| --- | --- | --- |
| Nombre de circuits | `≥ 5 circuits minimum (logement) + 1 par tranche de 6 prises` | NF C 15-100 tableau 771D |
| Section de câble | `selon intensité et chute de tension` | éclairage 1,5 mm², prises 2,5 mm², cuisine 6 mm² |
| Chute de tension | `≤ 3 % en éclairage, 5 % en force` | une longueur mal servie se voit à l'usage |
| Nombre de points | `surface × ratio par type` | 3 à 5 points lumineux et 6 à 10 prises pour 80 m² (niveau 1) |

## Points de contrôle

Chaque point a une gravité : **bloquant** (le dossier ne sort pas), **majeur** (à traiter avant envoi), **mineur** (à signaler).

| Gravité | Point | Référence |
| --- | --- | --- |
| bloquant | Niveau d'équipement et nombre de circuits conformes | NF C 15-100 |
| bloquant | Différentiel 30 mA sur tous les circuits | NF C 15-100 §5.3 |
| bloquant | Prise de terre et liaisons équipotentielles prévues | NF C 15-100 |
| majeur | Attestation Consuel et essais inclus | décret 2010-1118 |
| mineur | Réservations et goulottes prévues avec les autres lots | coordination |

## Ratios de contrôle

| Poste | Valeur | Unité |
| --- | --- | --- |
| Installation électrique logement complet | 90 – 160 | €/m² |
| Point lumineux posé | 60 – 110 | €/point |
| Tableau électrique équipé | 900 – 2 000 | €/U |

*Ratios indicatifs, non contractuels : à remplacer par la base de prix de l'entreprise.*

## Erreurs fréquentes

- Oublier les circuits spécialisés (four, plaque, lave-linge)
- Négliger le nombre de modules du tableau
- Chiffrer sans essais ni Consuel
- Sous-estimer les saignées et rebouchages

## Questions à poser avant de chiffrer

- Quel niveau d'équipement (1, 2, 3) ?
- Rénovation complète ou partielle ?
- Quels courants faibles et quelle domotique ?
- Consuel obligatoire ?

## Livrables attendus

- Schéma unifilaire
- Nomenclature points
- Attestation Consuel

## Ce que ce skill ne fait pas

- Il ne remplace ni une note de calcul signée, ni une étude géotechnique, ni un contrôle réglementaire.
- Il ne certifie pas un prix : un prix n'est juste que rapporté à une base, une date et un lieu.
- Il ne tranche pas une responsabilité contractuelle : les clauses du CCAP priment.

## Utilisation dans BatiChif

La même fiche est embarquée dans la plateforme (onglet **Compétences**) : appliquée à un projet,
ses points de contrôle alimentent l'onglet **Audit** et son avancement est suivi.
