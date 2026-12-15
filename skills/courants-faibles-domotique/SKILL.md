---
name: courants-faibles-domotique
description: "Chiffre les réseaux de communication, la domotique et les systèmes de sûreté : câblage, coffrets, équipements et paramétrage. À utiliser sur les lots 06 : Maison connectée ou bâtiment tertiaire; Réseau informatique et TV à distribuer; Système d'alarme ou de contrôle d'accès. Fournit la méthode, les formules de métré, les points de contrôle et les ratios de courants faibles et domotique."
license: MIT
compatibility: BatiChif (plateforme autonome) ; tout agent lisant le format Agent Skills
metadata:
  famille: Lots techniques
  lots: 06
  source: src/data/competences (généré — ne pas éditer à la main)
---

# Courants faibles et domotique

**Famille** : Lots techniques · **Lots** : 06

Chiffre les réseaux de communication, la domotique et les systèmes de sûreté : câblage, coffrets, équipements et paramétrage.

## Quand l'utiliser

- Maison connectée ou bâtiment tertiaire
- Réseau informatique et TV à distribuer
- Système d'alarme ou de contrôle d'accès

## Quand ne pas l'utiliser

- Le plan, le descriptif ou le CCTP n'est pas disponible : demander les pièces avant de chiffrer.
- La décision relève d'un bureau d'études (note de calcul signée, dimensionnement structurel) : ce skill prépare le chiffrage, il ne signe pas le calcul.

## Entrées nécessaires

- Plans ou métré existant, avec indice de révision
- Descriptif / CCTP et niveau de finition attendu
- Base de prix ou bordereau de l'entreprise (à défaut, les ratios ci-dessous, explicitement signalés comme indicatifs)

## Méthode

1. Lister les services : RJ45, TV, téléphonie, interphone, alarme, contrôle d'accès, GTB
2. Compter les points et les longueurs de câble (limite 90 m par lien cuivre)
3. Prévoir le coffret de communication, le switch, le répartiteur TV et l'onduleur
4. Distinguer le câblage à tirer du paramétrage, qui est du temps d'ingénieur
5. Prévoir les essais de certification des liens et la documentation

## Formules

| Grandeur | Formule | Remarque |
| --- | --- | --- |
| Longueur de câble | `nb points × longueur moyenne × 1,15` | 15 % de chutes et réserves |
| Limite de lien cuivre | `90 m permanent + 10 m souple` | au-delà : fibre ou switch intermédiaire |
| Besoin de ports | `nb points + 20 %` | réserve pour évolution |

## Points de contrôle

Chaque point a une gravité : **bloquant** (le dossier ne sort pas), **majeur** (à traiter avant envoi), **mineur** (à signaler).

| Gravité | Point | Référence |
| --- | --- | --- |
| majeur | Nombre de points et réserves cohérents avec l'usage | NF C 15-100 §7 |
| bloquant | Longueurs de lien ≤ 90 m ou reprise prévue | NF EN 50173 |
| majeur | Coffret de communication et protections prévus | NF C 15-100 |
| mineur | Essais et certification des liens inclus | NF EN 50173 |

## Ratios de contrôle

| Poste | Valeur | Unité |
| --- | --- | --- |
| Point RJ45 posé | 90 – 180 | €/point |
| Coffret de communication équipé | 400 – 1 200 | €/U |
| Alarme anti-intrusion | 1 500 – 4 000 | €/U |

*Ratios indicatifs, non contractuels : à remplacer par la base de prix de l'entreprise.*

## Erreurs fréquentes

- Oublier le paramétrage dans le chiffrage
- Tirer du câble au-delà des longueurs admissibles
- Négliger la séparation des courants forts et faibles

## Questions à poser avant de chiffrer

- Quels services sont attendus ?
- Quel niveau de domotique ?
- Existe-t-il un besoin de supervision à distance ?
- Faut-il certifier les liens ?

## Livrables attendus

- Schéma des courants faibles
- Nomenclature des équipements
- Rapport d'essais

## Ce que ce skill ne fait pas

- Il ne remplace ni une note de calcul signée, ni une étude géotechnique, ni un contrôle réglementaire.
- Il ne certifie pas un prix : un prix n'est juste que rapporté à une base, une date et un lieu.
- Il ne tranche pas une responsabilité contractuelle : les clauses du CCAP priment.

## Utilisation dans BatiChif

La même fiche est embarquée dans la plateforme (onglet **Compétences**) : appliquée à un projet,
ses points de contrôle alimentent l'onglet **Audit** et son avancement est suivi.
