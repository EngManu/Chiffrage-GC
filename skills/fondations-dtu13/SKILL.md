---
name: fondations-dtu13
description: "Dimensionne et chiffre semelles filantes, radier, longrines et dallages : géométrie, béton, coffrage, armatures, béton de propreté. À utiliser sur les lots 02 : Création de fondations neuves; Extension ou surélévation avec reprise en sous-œuvre; Vérification d'un dimensionnement proposé. Fournit la méthode, les formules de métré, les points de contrôle et les ratios de fondations superficielles (dtu 13.1 et 13.3)."
license: MIT
compatibility: BatiChif (plateforme autonome) ; tout agent lisant le format Agent Skills
metadata:
  famille: Gros œuvre
  lots: 02
  source: src/data/competences (généré — ne pas éditer à la main)
---

# Fondations superficielles (DTU 13.1 et 13.3)

**Famille** : Gros œuvre · **Lots** : 02

Dimensionne et chiffre semelles filantes, radier, longrines et dallages : géométrie, béton, coffrage, armatures, béton de propreté.

## Quand l'utiliser

- Création de fondations neuves
- Extension ou surélévation avec reprise en sous-œuvre
- Vérification d'un dimensionnement proposé

## Quand ne pas l'utiliser

- Le plan, le descriptif ou le CCTP n'est pas disponible : demander les pièces avant de chiffrer.
- La décision relève d'un bureau d'études (note de calcul signée, dimensionnement structurel) : ce skill prépare le chiffrage, il ne signe pas le calcul.

## Entrées nécessaires

- Plans ou métré existant, avec indice de révision
- Descriptif / CCTP et niveau de finition attendu
- Base de prix ou bordereau de l'entreprise (à défaut, les ratios ci-dessous, explicitement signalés comme indicatifs)

## Méthode

1. Partir du rapport géotechnique : portance, tassements, profondeur d'assise hors gel (0,50 à 0,80 m selon région)
2. Choisir le type : semelle filante sous mur, semelle isolée sous poteau, radier si sol faible ou sous-sol enterré
3. Dimensionner la largeur de semelle : B ≥ charge linéique / portance, avec un minimum de 0,40 m
4. Prévoir le béton de propreté (5 cm, dosé 150 kg/m³) et la surlargeur de fouille de 0,30 m
5. Calculer armatures : ratio minimal, enrobage 3 cm, recouvrements ; ne jamais chiffrer au forfait sans plan de ferraillage
6. Prévoir longrines, amorces, passages de réseaux et joints de rupture

## Formules

| Grandeur | Formule | Remarque |
| --- | --- | --- |
| Largeur de semelle | `B = N / (σ × 1 m)` | N charge linéaire kN/ml, σ portance kN/m², minimum 0,40 m |
| Volume de béton de semelle | `L × B × h` | h hauteur de semelle, 0,25 à 0,40 m courant |
| Coffrage de semelle | `2 × L × h` | souvent inutile si le sol tient : chiffrer en coffrage bois ou en talutage |
| Section d'acier | `As ≈ 0,0013 × b × h (minimum)` | à remplacer par le calcul BA réel |
| Béton de propreté | `(B + 0,10) × (L + 0,10) × 0,05` | débord de 5 cm de chaque côté |

## Points de contrôle

Chaque point a une gravité : **bloquant** (le dossier ne sort pas), **majeur** (à traiter avant envoi), **mineur** (à signaler).

| Gravité | Point | Référence |
| --- | --- | --- |
| bloquant | Profondeur d'assise ≥ hors gel et ≥ terrain remanié | DTU 13.1 §3 |
| bloquant | Largeur de semelle ≥ 0,40 m et compatible avec la portance | DTU 13.1 |
| majeur | Béton de propreté prévu sous toutes les fondations | DTU 13.1 |
| bloquant | Enrobage des aciers ≥ 3 cm en fondation | DTU 21 / NF EN 1992 |
| majeur | Joints de rupture prévus entre bâtiments accolés | DTU 13.1 |
| majeur | Béton C25/30 minimum en fondation | NF EN 206/CN |

## Ratios de contrôle

| Poste | Valeur | Unité |
| --- | --- | --- |
| Semelle filante BA | 110 – 220 | €/ml |
| Radier BA 20 cm | 90 – 160 | €/m² |
| Acier HA en fondation | 60 – 110 | kg/m³ de béton |

*Ratios indicatifs, non contractuels : à remplacer par la base de prix de l'entreprise.*

## Erreurs fréquentes

- Asseoir une semelle sur remblai non compacté
- Oublier les surlargeurs de fouille dans le métré
- Chiffrer le ferraillage au forfait sans plan
- Négliger les passages de réseaux sous longrines

## Questions à poser avant de chiffrer

- Quelle portance et quelle profondeur hors gel ?
- Y a-t-il un sous-sol ou un vide sanitaire ?
- Existe-t-il un plan de ferraillage ou faut-il le produire ?
- Quelles attentes pour les réseaux (fourreaux) ?

## Livrables attendus

- Plan de fondations
- Note de calcul simplifiée
- Quantitatif béton / acier / coffrage

## Ce que ce skill ne fait pas

- Il ne remplace ni une note de calcul signée, ni une étude géotechnique, ni un contrôle réglementaire.
- Il ne certifie pas un prix : un prix n'est juste que rapporté à une base, une date et un lieu.
- Il ne tranche pas une responsabilité contractuelle : les clauses du CCAP priment.

## Utilisation dans BatiChif

La même fiche est embarquée dans la plateforme (onglet **Compétences**) : appliquée à un projet,
ses points de contrôle alimentent l'onglet **Audit** et son avancement est suivi.
