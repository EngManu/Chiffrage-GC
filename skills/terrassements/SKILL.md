---
name: terrassements
description: "Calcule les déblais, remblais, évacuations et la classification des terres, en intégrant foisonnement et réemploi sur site. À utiliser sur les lots 01 : Ouverture de fouilles, plateforme, sous-sol ou nivellement; Il faut chiffrer l'évacuation des terres et les apports; Un réemploi sur site est possible et doit être arbitré. Fournit la méthode, les formules de métré, les points de contrôle et les ratios de terrassements et mouvements de terres."
license: MIT
compatibility: BatiChif (plateforme autonome) ; tout agent lisant le format Agent Skills
metadata:
  famille: Gros œuvre
  lots: 01
  source: src/data/competences (généré — ne pas éditer à la main)
---

# Terrassements et mouvements de terres

**Famille** : Gros œuvre · **Lots** : 01

Calcule les déblais, remblais, évacuations et la classification des terres, en intégrant foisonnement et réemploi sur site.

## Quand l'utiliser

- Ouverture de fouilles, plateforme, sous-sol ou nivellement
- Il faut chiffrer l'évacuation des terres et les apports
- Un réemploi sur site est possible et doit être arbitré

## Quand ne pas l'utiliser

- Le plan, le descriptif ou le CCTP n'est pas disponible : demander les pièces avant de chiffrer.
- La décision relève d'un bureau d'études (note de calcul signée, dimensionnement structurel) : ce skill prépare le chiffrage, il ne signe pas le calcul.

## Entrées nécessaires

- Plans ou métré existant, avec indice de révision
- Descriptif / CCTP et niveau de finition attendu
- Base de prix ou bordereau de l'entreprise (à défaut, les ratios ci-dessous, explicitement signalés comme indicatifs)

## Méthode

1. Établir le profil en long et les coupes types ; identifier les cotes de terrain naturel et du projet
2. Classer les terres (végétale, sableuse, argileuse, rocheuse, polluée) : le prix au m³ varie du simple au quadruple
3. Calculer déblais en place, puis appliquer le foisonnement pour le transport et le stockage
4. Distinguer terre végétale à stocker pour les espaces verts, terres réutilisables en remblai, terres évacuées
5. Prendre en compte la surlargeur de travail, les pentes de talus, le compactage (foisonnement résiduel après compactage ≈ 10 à 15 %)
6. Chiffrer le transport : distance, tonnage, nombre de rotations, coût de mise en décharge ou de la filière de valorisation

## Formules

| Grandeur | Formule | Remarque |
| --- | --- | --- |
| Volume en fouille | `L × l × h` | h = profondeur de fouille, inclure le béton de propreté |
| Talus en excavation | `1/1 en terrain courant, 3/2 en terrain instable` | chaque mètre de hauteur élargit la fouille de h × fruit |
| Volume foisonné | `V × (1 + f)` | f ≈ 0,25 terre ordinaire, 0,35 argile, 0,50 roche |
| Remblai compacté | `V déblai × 0,85 à 0,90` | le compactage réduit le volume ; apport si insuffisant |
| Tonnage à évacuer | `V foisonné × densité` | densité 1,6 à 2,0 t/m³ selon le sol |

## Points de contrôle

Chaque point a une gravité : **bloquant** (le dossier ne sort pas), **majeur** (à traiter avant envoi), **mineur** (à signaler).

| Gravité | Point | Référence |
| --- | --- | --- |
| bloquant | Classification des terres documentée (étude géotechnique G2) | NF P 94-500 |
| majeur | Foisonnement et compactage appliqués séparément | méthode terrassement |
| majeur | Filière d'évacuation et distance identifiées | devis |
| mineur | Terre végétale stockée sur site si espaces verts prévus | bonne pratique |
| bloquant | Sécurité des fouilles : blindage si h > 1,30 m | Code du travail R4534-51 |

## Ratios de contrôle

| Poste | Valeur | Unité |
| --- | --- | --- |
| Déblai en masse | 8 – 35 | €/m³ |
| Évacuation en décharge | 20 – 60 | €/m³ |
| Terre végétale | 25 – 45 | €/m³ |

*Ratios indicatifs, non contractuels : à remplacer par la base de prix de l'entreprise.*

## Erreurs fréquentes

- Oublier la surlargeur de travail autour des semelles
- Chiffrer le remblai au volume de déblai sans appliquer le compactage
- Ignorer une terre polluée : surcoût de filière majeur
- Négliger les accès et la portance pour les engins

## Questions à poser avant de chiffrer

- Une étude géotechnique est-elle disponible ?
- Où vont les terres et à quelle distance ?
- Le réemploi sur site est-il autorisé ?
- Existe-t-il des réseaux enterrés (DT/DICT) ?

## Livrables attendus

- Tableau déblais / remblais / évacuation
- Plan de terrassement
- Note de filière terres

## Ce que ce skill ne fait pas

- Il ne remplace ni une note de calcul signée, ni une étude géotechnique, ni un contrôle réglementaire.
- Il ne certifie pas un prix : un prix n'est juste que rapporté à une base, une date et un lieu.
- Il ne tranche pas une responsabilité contractuelle : les clauses du CCAP priment.

## Utilisation dans BatiChif

La même fiche est embarquée dans la plateforme (onglet **Compétences**) : appliquée à un projet,
ses points de contrôle alimentent l'onglet **Audit** et son avancement est suivi.
