# Sources, hypothèses et limites

Ce document dit d'où viennent les références citées par les compétences, ce qui
a été volontairement simplifié, et ce qu'il faut vérifier avant d'utiliser
BatiChif sur un marché réel.

## Nature des données

| Type de donnée | Statut | Où |
| --- | --- | --- |
| Prix unitaires du BPU | **Indicatifs, non contractuels** | `src/js/data.js` |
| Ratios (€/m², kg d'acier/m³, cadences) | **Ordres de grandeur** de place | `src/data/competences/*.json` |
| Références normatives (DTU, NF C 15-100, RE 2020) | **Citées pour mémoire**, non reproduites | fiches de compétences |
| Formules de métré | Géométrie et usages de métré | `scripts/moteur/quantites.py` |
| Taux de TVA | 20 / 10 / 5,5 / 0 % — **le taux applicable dépend du chantier** | `scripts/moteur/prix.py` |

**Aucun prix de ce dépôt ne doit être envoyé tel quel à un client.** La base de
l'entreprise (onglet *Base*, import CSV) est la seule source acceptable pour un
engagement contractuel.

## Familles de références citées

- **DTU (Documents Techniques Unifiés)** — règles de mise en œuvre : 13.1 et 13.3
  (fondations, dallages), 20.1 (maçonnerie), 21 (béton armé), 25.41 (plaques de
  plâtre), 26.1 (enduits), 31.1/31.2 (charpente bois), 36.5 (menuiseries),
  40.x (couvertures), 43.1/43.5 (étanchéité), 52.1/52.2 (carrelage), 59.1
  (peinture), 60.1/60.11 (plomberie), 65.x/68.3 (CVC, VMC).
  Édités par le CSTB ; consultables via la bibliothèque de l'entreprise ou les
  boutiques CSTB/AFNOR. Ils ne sont pas reproduits ici.
- **NF C 15-100** — installations électriques basse tension (nombre de circuits,
  différentiels 30 mA, prise de terre, chutes de tension).
- **RE 2020** — réglementation environnementale des constructions neuves
  (résistances thermiques, étanchéité à l'air, confort d'été, ACV).
- **Code de la commande publique** — marchés publics : prix unitaires sur
  quantités réelles (R2112-6), variantes (R2151-1), sous-traitance
  (L2193-2, R2193-12).
- **Code du travail** — sécurité : travaux en hauteur (R4323), fouilles
  (R4534-51), installations de chantier (R4228), coordination SPS (L4532-2),
  amiante (R4412-97).
- **Loi 71-584** — retenue de garantie de 5 % et caution.
- **Loi 75-1334** — sous-traitance et garantie de paiement.
- **Loi AGEC**, décrets 2020-1817 et 2021-1344 — déchets du bâtiment,
  diagnostic PEMD, traçabilité.
- **Arrêté du 20 avril 2017** — accessibilité des ERP.
- **Arrêté du 24 mars 1982** — ventilation des logements (débits hygiéniques).
- **NF P 03-001** — cahier des clauses administratives générales des travaux de
  bâtiment (mentions du devis, révision de prix).
- **CGI** art. 278 à 279-0 bis — taux de TVA applicables aux travaux.
- **NF P 94-500** — missions géotechniques (G1 à G5) : ce que BatiChif ne peut
  pas remplacer.

## Ce qui a été volontairement simplifié

1. **La lecture de plan n'est pas un moteur de CAO.** La détection repose sur
   l'analyse des pixels (encre, continuité, ouvertures) : elle produit des ordres
   de grandeur à vérifier, pas un métré de bureau d'études. Un plan coté ou un
   export IFC/DWG reste la référence.
2. **Les cadences et durées** sont des moyennes ; elles ignorent la
   disponibilité réelle des équipes, les accès, la météo locale et les délais
   fournisseurs.
3. **Les ratios de prix** couvrent la France métropolitaine en ordre de
   grandeur ; les écarts régionaux, la tension du marché et la conjoncture ne
   sont pas modélisés.
4. **Le planning** est un réseau fin-début simple : pas de ressources lissées,
   pas de production au plus tard par ressource, pas de tampon critique.
5. **Les points de contrôle** sont des rappels de méthode : leur liste n'est pas
   exhaustive, et cocher une case n'a pas valeur de vérification technique.
6. **Les prix ne vieillissent pas tout seuls.** Aucune indexation automatique :
   les indices BT01/TP01 doivent être appliqués par l'entreprise.

## Ce que l'outil ne fait pas

- Note de calcul structurelle, dimensionnement BA, étude géotechnique.
- Diagnostic de conformité réglementaire opposable (Consuel, contrôle technique,
  rapport de vérification sécurité).
- Chiffrage de travaux spéciaux (désamiantage, cuvelage, monuments historiques).
- Signature d'un document contractuel.

## Vérifications avant diffusion

```bash
python3 scripts/batchif.py audit examples/projet-demo.json    # dossier modèle
python3 -m pytest tests -q                                    # intégrité du moteur
```

Et systématiquement : relire les prix contre sa propre base, vérifier le taux
de TVA du chantier, et faire contrôler les points signalés *bloquant* par
l'audit avant d'envoyer une offre.
