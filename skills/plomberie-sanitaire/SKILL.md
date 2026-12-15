---
name: plomberie-sanitaire
description: "Chiffre réseaux d'eau froide, eau chaude, évacuations et appareils sanitaires : longueurs, diamètres, appareils et heures de pose. À utiliser sur les lots 06 : Création ou réfection complète de plomberie; Extension de réseau, salle de bain, cuisine; Vérification d'un devis plomberie. Fournit la méthode, les formules de métré, les points de contrôle et les ratios de plomberie et sanitaire (dtu 60.1 / 60.11)."
license: MIT
compatibility: BatiChif (plateforme autonome) ; tout agent lisant le format Agent Skills
metadata:
  famille: Lots techniques
  lots: 06
  source: src/data/competences (généré — ne pas éditer à la main)
---

# Plomberie et sanitaire (DTU 60.1 / 60.11)

**Famille** : Lots techniques · **Lots** : 06

Chiffre réseaux d'eau froide, eau chaude, évacuations et appareils sanitaires : longueurs, diamètres, appareils et heures de pose.

## Quand l'utiliser

- Création ou réfection complète de plomberie
- Extension de réseau, salle de bain, cuisine
- Vérification d'un devis plomberie

## Quand ne pas l'utiliser

- Le plan, le descriptif ou le CCTP n'est pas disponible : demander les pièces avant de chiffrer.
- La décision relève d'un bureau d'études (note de calcul signée, dimensionnement structurel) : ce skill prépare le chiffrage, il ne signe pas le calcul.

## Entrées nécessaires

- Plans ou métré existant, avec indice de révision
- Descriptif / CCTP et niveau de finition attendu
- Base de prix ou bordereau de l'entreprise (à défaut, les ratios ci-dessous, explicitement signalés comme indicatifs)

## Méthode

1. Compter les appareils sanitaires par type (WC, lavabo, douche, baignoire, évier, lave-linge) et leurs alimentations
2. Tracer les réseaux : longueurs EF/EC par diamètre (12/16, 16/20, 20/26) et évacuations (32, 40, 50, 100 mm)
3. Chiffrer les gaines techniques, fourreaux, nourrices, collecteurs, vannes d'arrêt et compteurs
4. Prévoir les pentes d'évacuation (1 à 2 cm/m), les colonnes de ventilation primaire et secondaire
5. Intégrer les essais de mise en service, la désinfection et les attestations
6. Vérifier la compatibilité avec la distribution : pression, débit, production d'eau chaude

## Formules

| Grandeur | Formule | Remarque |
| --- | --- | --- |
| Longueur de réseau | `Σ tracés horizontaux + verticaux × 1,15` | 15 % de chutes et coudes |
| Pente d'évacuation | `1 à 2 cm/m` | insuffisante : bouchons ; excessive : séparation des phases |
| Besoin en eau chaude | `≈ 50 à 60 l/jour/personne` | dimensionne le ballon ou le chauffe-eau |
| Diamètre d'alimentation | `selon appareil et longueur` | DN12 pour un lavabo, DN16 pour une douche |

## Points de contrôle

Chaque point a une gravité : **bloquant** (le dossier ne sort pas), **majeur** (à traiter avant envoi), **mineur** (à signaler).

| Gravité | Point | Référence |
| --- | --- | --- |
| bloquant | Ventilation primaire des évacuations prévue | DTU 60.1 |
| majeur | Pentes d'évacuation conformes | DTU 60.11 |
| majeur | Essais d'étanchéité et de mise en service inclus | DTU 60.1 |
| majeur | Protection contre le retour d'eau (clapet, disconnecteur) | NF EN 1717 |
| mineur | Compatibilité eau chaude / matériaux (bouclage, corrosion) | DTU 60.1 |

## Ratios de contrôle

| Poste | Valeur | Unité |
| --- | --- | --- |
| Salle de bain complète | 3 500 – 7 000 | €/U |
| Point d'eau supplémentaire | 250 – 550 | €/U |
| Réseau plomberie par logement | 2 500 – 5 000 | €/logement |

*Ratios indicatifs, non contractuels : à remplacer par la base de prix de l'entreprise.*

## Erreurs fréquentes

- Oublier la ventilation primaire et les colonnes
- Négliger les longueurs de raccordement aux appareils
- Chiffrer sans essais ni attestation de conformité
- Ignorer la production d'eau chaude dans le lot plomberie

## Questions à poser avant de chiffrer

- Quel mode de production d'eau chaude ?
- Combien d'appareils par pièce ?
- Distribution en gaine technique ou encastrée ?
- Des essais et attestations sont-ils exigés ?

## Livrables attendus

- Plan de réseaux EF/EC/EU
- Nomenclature appareils
- Quantitatif tubes et raccords

## Ce que ce skill ne fait pas

- Il ne remplace ni une note de calcul signée, ni une étude géotechnique, ni un contrôle réglementaire.
- Il ne certifie pas un prix : un prix n'est juste que rapporté à une base, une date et un lieu.
- Il ne tranche pas une responsabilité contractuelle : les clauses du CCAP priment.

## Utilisation dans BatiChif

La même fiche est embarquée dans la plateforme (onglet **Compétences**) : appliquée à un projet,
ses points de contrôle alimentent l'onglet **Audit** et son avancement est suivi.
