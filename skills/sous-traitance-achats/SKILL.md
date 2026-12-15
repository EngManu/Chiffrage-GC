---
name: sous-traitance-achats
description: "Organise la sous-traitance et les achats : mise en concurrence, contractualisation, paiement direct et garantie de paiement. À utiliser sur les lots 00 : Un lot est confié à un sous-traitant; Il faut comparer plusieurs offres fournisseurs; Marché public avec obligation d'acceptation et de paiement direct. Fournit la méthode, les formules de métré, les points de contrôle et les ratios de sous-traitance et achats."
license: MIT
compatibility: BatiChif (plateforme autonome) ; tout agent lisant le format Agent Skills
metadata:
  famille: Exécution & gestion
  lots: 00
  source: src/data/competences (généré — ne pas éditer à la main)
---

# Sous-traitance et achats

**Famille** : Exécution & gestion · **Lots** : 00

Organise la sous-traitance et les achats : mise en concurrence, contractualisation, paiement direct et garantie de paiement.

## Quand l'utiliser

- Un lot est confié à un sous-traitant
- Il faut comparer plusieurs offres fournisseurs
- Marché public avec obligation d'acceptation et de paiement direct

## Quand ne pas l'utiliser

- Le plan, le descriptif ou le CCTP n'est pas disponible : demander les pièces avant de chiffrer.
- La décision relève d'un bureau d'études (note de calcul signée, dimensionnement structurel) : ce skill prépare le chiffrage, il ne signe pas le calcul.

## Entrées nécessaires

- Plans ou métré existant, avec indice de révision
- Descriptif / CCTP et niveau de finition attendu
- Base de prix ou bordereau de l'entreprise (à défaut, les ratios ci-dessous, explicitement signalés comme indicatifs)

## Méthode

1. Définir le périmètre exact du lot sous-traité, avec limites de prestations et interfaces
2. Mettre en concurrence sur un cadre identique (mêmes quantités, mêmes exigences)
3. Comparer en niveau de prix : écarts, postes manquants, hypothèses, options
4. Vérifier la capacité du sous-traitant : qualifications, assurances, références, capacité financière
5. Contractualiser : prix, délais, pénalités, retenue, garanties, obligations de moyens
6. En marché public : demander l'acceptation du sous-traitant et les conditions de paiement, acter la garantie de paiement

## Formules

| Grandeur | Formule | Remarque |
| --- | --- | --- |
| Écart de prix | `(prix offre − prix référence) / prix référence` | à analyser poste par poste |
| Taux de sous-traitance | `montant sous-traité / montant du marché` | plafonds possibles au CCAP |
| Caution de garantie de paiement | `montant du contrat de sous-traitance` | à obtenir avant tout paiement direct |

## Points de contrôle

Chaque point a une gravité : **bloquant** (le dossier ne sort pas), **majeur** (à traiter avant envoi), **mineur** (à signaler).

| Gravité | Point | Référence |
| --- | --- | --- |
| bloquant | Périmètre et interfaces écrits, sans zone grise | contrat de sous-traitance |
| bloquant | Qualifications et assurances vérifiées | loi 75-1334 |
| bloquant | Acceptation du sous-traitant en marché public | CCP L2193-2 |
| bloquant | Garantie de paiement obtenue avant paiement direct | CCP R2193-12 |
| majeur | Comparaison à périmètre identique | bonne pratique achats |

## Ratios de contrôle

| Poste | Valeur | Unité |
| --- | --- | --- |
| Taux de sous-traitance courant | 20 – 60 | % du marché |
| Marge sur sous-traitance | 5 – 12 | % |
| Retenue sur sous-traitant | 5 | % |

*Ratios indicatifs, non contractuels : à remplacer par la base de prix de l'entreprise.*

## Erreurs fréquentes

- Comparer des offres aux périmètres différents
- Oublier la clause de pénalités dans le contrat de sous-traitance
- Payer directement sans garantie de paiement en marché public

## Questions à poser avant de chiffrer

- Quel périmètre exact et quelles interfaces ?
- Quelles qualifications et assurances exigées ?
- Marché public avec paiement direct ?
- Quel taux de sous-traitance autorisé ?

## Livrables attendus

- Tableau comparatif des offres
- Contrat de sous-traitance
- Dossier d'acceptation et garantie de paiement

## Ce que ce skill ne fait pas

- Il ne remplace ni une note de calcul signée, ni une étude géotechnique, ni un contrôle réglementaire.
- Il ne certifie pas un prix : un prix n'est juste que rapporté à une base, une date et un lieu.
- Il ne tranche pas une responsabilité contractuelle : les clauses du CCAP priment.

## Utilisation dans BatiChif

La même fiche est embarquée dans la plateforme (onglet **Compétences**) : appliquée à un projet,
ses points de contrôle alimentent l'onglet **Audit** et son avancement est suivi.
