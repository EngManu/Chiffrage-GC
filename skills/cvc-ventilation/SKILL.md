---
name: cvc-ventilation
description: "Chiffre les systèmes de chauffage et de ventilation : puissances, émetteurs, réseaux, VMC et régulation, avec les vérifications RE 2020. À utiliser sur les lots 06 : Installation de chauffage neuf ou remplacement; VMC simple ou double flux; Vérification d'un dimensionnement thermique. Fournit la méthode, les formules de métré, les points de contrôle et les ratios de chauffage, ventilation et climatisation (dtu 65.x / 68.3)."
license: MIT
compatibility: BatiChif (plateforme autonome) ; tout agent lisant le format Agent Skills
metadata:
  famille: Lots techniques
  lots: 06
  source: src/data/competences (généré — ne pas éditer à la main)
---

# Chauffage, ventilation et climatisation (DTU 65.x / 68.3)

**Famille** : Lots techniques · **Lots** : 06

Chiffre les systèmes de chauffage et de ventilation : puissances, émetteurs, réseaux, VMC et régulation, avec les vérifications RE 2020.

## Quand l'utiliser

- Installation de chauffage neuf ou remplacement
- VMC simple ou double flux
- Vérification d'un dimensionnement thermique

## Quand ne pas l'utiliser

- Le plan, le descriptif ou le CCTP n'est pas disponible : demander les pièces avant de chiffrer.
- La décision relève d'un bureau d'études (note de calcul signée, dimensionnement structurel) : ce skill prépare le chiffrage, il ne signe pas le calcul.

## Entrées nécessaires

- Plans ou métré existant, avec indice de révision
- Descriptif / CCTP et niveau de finition attendu
- Base de prix ou bordereau de l'entreprise (à défaut, les ratios ci-dessous, explicitement signalés comme indicatifs)

## Méthode

1. Calculer les besoins : déperditions par paroi et renouvellement d'air, puissance en kW
2. Choisir l'émetteur : plancher chauffant, radiateurs, ventilo-convecteurs, PAC air/eau ou air/air
3. Chiffrer les réseaux : tuyauteries, isolants, collecteurs, têtes de circuit, vanne mélangeuse
4. Dimensionner la ventilation : débits hygiéniques par pièce (cuisine 75–135 m³/h, SdB 15–90, WC 15–30)
5. Prévoir la régulation (thermostat d'ambiance, sonde extérieure, programmation) et les consommables
6. Intégrer la mise en service, les essais de débit et les attestations (RE 2020, Qualibat/PG)

## Formules

| Grandeur | Formule | Remarque |
| --- | --- | --- |
| Puissance de chauffage | `P = Σ (U × S × ΔT) + pertes de renouvellement` | ΔT = T intérieure − T extérieure de base |
| Débit de ventilation | `débit hygiénique par pièce × nombre de pièces` | arrêté du 24 mars 1982 modifié |
| Puissance plancher chauffant | `≈ 50 à 80 W/m² de surface chauffée` | dépend de la température de départ |
| Consommation annuelle | `P × heures d'équivalent plein régime / rendement` | utile pour l'argumentaire client |

## Points de contrôle

Chaque point a une gravité : **bloquant** (le dossier ne sort pas), **majeur** (à traiter avant envoi), **mineur** (à signaler).

| Gravité | Point | Référence |
| --- | --- | --- |
| bloquant | Bilan thermique et puissance documentés | RE 2020 / DTU 65 |
| bloquant | Débits de ventilation conformes par pièce | arrêté du 24 mars 1982 |
| majeur | Régulation et programmation prévues | RE 2020 |
| majeur | Isolation des réseaux de distribution | DTU 65.11 |
| majeur | Mise en service et essais de débit inclus | DTU / contrat |

## Ratios de contrôle

| Poste | Valeur | Unité |
| --- | --- | --- |
| PAC air/eau posée | 8 000 – 16 000 | €/U |
| Plancher chauffant hydraulique | 55 – 95 | €/m² |
| VMC double flux | 4 000 – 8 000 | €/U |

*Ratios indicatifs, non contractuels : à remplacer par la base de prix de l'entreprise.*

## Erreurs fréquentes

- Installer une puissance sans bilan thermique
- Oublier la régulation dans le chiffrage
- Négliger les entrées d'air et les transferts en VMC simple flux
- Chiffrer une PAC sans réseau émetteur adapté

## Questions à poser avant de chiffrer

- Quelle énergie et quel système (PAC, gaz, plancher chauffant) ?
- Quelle VMC et quelle étanchéité du bâti ?
- Un bilan thermique est-il fourni ?
- Quelle régulation attendue (par pièce, programmation) ?

## Livrables attendus

- Bilan de puissance
- Schéma hydraulique
- Nomenclature VMC

## Ce que ce skill ne fait pas

- Il ne remplace ni une note de calcul signée, ni une étude géotechnique, ni un contrôle réglementaire.
- Il ne certifie pas un prix : un prix n'est juste que rapporté à une base, une date et un lieu.
- Il ne tranche pas une responsabilité contractuelle : les clauses du CCAP priment.

## Utilisation dans BatiChif

La même fiche est embarquée dans la plateforme (onglet **Compétences**) : appliquée à un projet,
ses points de contrôle alimentent l'onglet **Audit** et son avancement est suivi.
