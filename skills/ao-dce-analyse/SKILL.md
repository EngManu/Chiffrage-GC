---
name: ao-dce-analyse
description: "Lit un dossier de consultation : repère les exigences, les risques, les pièces à produire, et prépare une décision go / no-go argumentée. À utiliser sur les lots 00 : Un DCE est reçu et il faut décider de répondre; Il faut constituer la liste des pièces et le rétroplanning de réponse; Il faut identifier les clauses qui coûtent cher (pénalités, garanties, délais). Fournit la méthode, les formules de métré, les points de contrôle et les ratios de analyse d'appel d'offres (dce)."
license: MIT
compatibility: BatiChif (plateforme autonome) ; tout agent lisant le format Agent Skills
metadata:
  famille: Études & métré
  lots: 00
  source: src/data/competences (généré — ne pas éditer à la main)
---

# Analyse d'appel d'offres (DCE)

**Famille** : Études & métré · **Lots** : 00

Lit un dossier de consultation : repère les exigences, les risques, les pièces à produire, et prépare une décision go / no-go argumentée.

## Quand l'utiliser

- Un DCE est reçu et il faut décider de répondre
- Il faut constituer la liste des pièces et le rétroplanning de réponse
- Il faut identifier les clauses qui coûtent cher (pénalités, garanties, délais)

## Quand ne pas l'utiliser

- Le plan, le descriptif ou le CCTP n'est pas disponible : demander les pièces avant de chiffrer.
- La décision relève d'un bureau d'études (note de calcul signée, dimensionnement structurel) : ce skill prépare le chiffrage, il ne signe pas le calcul.

## Entrées nécessaires

- Plans ou métré existant, avec indice de révision
- Descriptif / CCTP et niveau de finition attendu
- Base de prix ou bordereau de l'entreprise (à défaut, les ratios ci-dessous, explicitement signalés comme indicatifs)

## Méthode

1. Inventorier les pièces du DCE et vérifier qu'elles sont complètes (RC, CCAP, CCTP, DPGF, plans, addenda)
2. Relever les critères de jugement et leur pondération : ils dictent l'effort de mémoire technique
3. Extraire les exigences contraignantes : délai, pénalités, garanties, retenue, révision, assurances, qualifications
4. Identifier les aléas techniques et les zones d'ombre du CCTP, puis décider : question écrite, hypothèse chiffrée, ou réserve
5. Construire le rétroplanning de réponse avec les dates de questions, de remise et de validité
6. Chiffrer puis décider go / no-go sur trois axes : capacité, marge, risque

## Formules

| Grandeur | Formule | Remarque |
| --- | --- | --- |
| Note pondérée d'une offre | `Σ (note critère × poids)` | vérifier la formule exacte du RC |
| Coût d'une pénalité | `montant marché × taux × jours de retard` | plafonner au montant annoncé au CCAP |
| Marge prévisionnelle après pénalités | `marge − pénalités attendues` | décision go / no-go |

## Points de contrôle

Chaque point a une gravité : **bloquant** (le dossier ne sort pas), **majeur** (à traiter avant envoi), **mineur** (à signaler).

| Gravité | Point | Référence |
| --- | --- | --- |
| bloquant | Toutes les pièces de la liste de bordereau sont fournies | règlement de consultation |
| bloquant | Addenda pris en compte et datés | RC |
| bloquant | Qualifications et assurances exigées détenues | CCAP |
| majeur | Pénalités, plafond et retenue de garantie quantifiés | CCAP |
| majeur | Rétroplanning compatible avec la date limite de remise | organisation interne |

## Ratios de contrôle

| Poste | Valeur | Unité |
| --- | --- | --- |
| Effort de réponse à un AO public | 3 – 15 | jours-homme |
| Délai type de remise | 20 – 40 | jours |

*Ratios indicatifs, non contractuels : à remplacer par la base de prix de l'entreprise.*

## Erreurs fréquentes

- Répondre sans avoir lu le CCAP (pénalités et révision y sont)
- Négliger la pondération des critères et sous-investir le mémoire technique
- Découvrir une exigence de qualification après la remise

## Questions à poser avant de chiffrer

- Quelle est la date limite et l'heure exacte de remise ?
- Quels critères et pondérations ?
- Y a-t-il des variantes, options ou tranches conditionnelles ?
- Quelles qualifications et assurances sont exigées ?

## Livrables attendus

- Fiche de synthèse du DCE
- Matrice de conformité
- Rétroplanning de réponse
- Note go / no-go

## Ce que ce skill ne fait pas

- Il ne remplace ni une note de calcul signée, ni une étude géotechnique, ni un contrôle réglementaire.
- Il ne certifie pas un prix : un prix n'est juste que rapporté à une base, une date et un lieu.
- Il ne tranche pas une responsabilité contractuelle : les clauses du CCAP priment.

## Utilisation dans BatiChif

La même fiche est embarquée dans la plateforme (onglet **Compétences**) : appliquée à un projet,
ses points de contrôle alimentent l'onglet **Audit** et son avancement est suivi.
