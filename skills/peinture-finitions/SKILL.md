---
name: peinture-finitions
description: "Chiffre peintures, enduits de lissage, papiers peints et laques : surfaces développées, préparation et nombre de couches. À utiliser sur les lots 07, 10 : Peinture neuve ou rénovation; Finition après travaux (lot 10); Vérification d'une prestation de finition. Fournit la méthode, les formules de métré, les points de contrôle et les ratios de peinture et finitions (dtu 59.1)."
license: MIT
compatibility: BatiChif (plateforme autonome) ; tout agent lisant le format Agent Skills
metadata:
  famille: Second œuvre
  lots: 07, 10
  source: src/data/competences (généré — ne pas éditer à la main)
---

# Peinture et finitions (DTU 59.1)

**Famille** : Second œuvre · **Lots** : 07, 10

Chiffre peintures, enduits de lissage, papiers peints et laques : surfaces développées, préparation et nombre de couches.

## Quand l'utiliser

- Peinture neuve ou rénovation
- Finition après travaux (lot 10)
- Vérification d'une prestation de finition

## Quand ne pas l'utiliser

- Le plan, le descriptif ou le CCTP n'est pas disponible : demander les pièces avant de chiffrer.
- La décision relève d'un bureau d'études (note de calcul signée, dimensionnement structurel) : ce skill prépare le chiffrage, il ne signe pas le calcul.

## Entrées nécessaires

- Plans ou métré existant, avec indice de révision
- Descriptif / CCTP et niveau de finition attendu
- Base de prix ou bordereau de l'entreprise (à défaut, les ratios ci-dessous, explicitement signalés comme indicatifs)

## Méthode

1. Calculer les surfaces développées : murs (périmètre × hauteur), plafonds, menuiseries (développé × 2,5), déduire les baies
2. Identifier l'état du support : neuf, rebouchage, enduit de lissage, lessivage, décollage
3. Définir le système : primaire + 2 couches, ou 3 couches sur support neuf absorbant
4. Chiffrer les protections, masquages, échafaudages roulants et le nettoyage final
5. Distinguer les finitions : mate, satinée, laquée, et les teintes (impact sur le nombre de couches)

## Formules

| Grandeur | Formule | Remarque |
| --- | --- | --- |
| Surface de murs | `périmètre × hauteur − baies` | déduire les baies > 0,5 m² |
| Surface de plafond | `surface au sol` | sauf sous-pente |
| Développé menuiserie | `(L + H) × 2 × 0,10 m + faces` | facteur usuel 2,5 × la surface de la baie |
| Consommation | `8 à 12 m²/l par couche` | dépend du rendement du produit |

## Points de contrôle

Chaque point a une gravité : **bloquant** (le dossier ne sort pas), **majeur** (à traiter avant envoi), **mineur** (à signaler).

| Gravité | Point | Référence |
| --- | --- | --- |
| majeur | Préparation du support et rebouchages inclus | DTU 59.1 |
| majeur | Nombre de couches et système décrits au devis | DTU 59.1 |
| mineur | Protections et masquages prévus | bonne pratique |
| bloquant | Compatibilité du produit avec le support | DTU 59.1 |

## Ratios de contrôle

| Poste | Valeur | Unité |
| --- | --- | --- |
| Peinture murs 2 couches | 18 – 35 | €/m² |
| Peinture plafond | 22 – 40 | €/m² |
| Enduit de lissage | 12 – 25 | €/m² |

*Ratios indicatifs, non contractuels : à remplacer par la base de prix de l'entreprise.*

## Erreurs fréquentes

- Ne chiffrer qu'une couche
- Oublier les plafonds ou les boiseries
- Négliger la préparation sur support ancien
- Promettre une teinte foncée sans majorer les couches

## Questions à poser avant de chiffrer

- Neuf ou rénovation ?
- Quel niveau de finition attendu ?
- Quelles teintes et quel brillant ?
- Le mobilier est-il présent (protection renforcée) ?

## Livrables attendus

- Quantitatif par pièce
- Fiche de système de peinture
- Liste des teintes

## Ce que ce skill ne fait pas

- Il ne remplace ni une note de calcul signée, ni une étude géotechnique, ni un contrôle réglementaire.
- Il ne certifie pas un prix : un prix n'est juste que rapporté à une base, une date et un lieu.
- Il ne tranche pas une responsabilité contractuelle : les clauses du CCAP priment.

## Utilisation dans BatiChif

La même fiche est embarquée dans la plateforme (onglet **Compétences**) : appliquée à un projet,
ses points de contrôle alimentent l'onglet **Audit** et son avancement est suivi.
