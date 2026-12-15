# Guide d'utilisation

BatiChif s'ouvre d'un double-clic sur `dist/BatiChif.html`. Rien à installer,
rien à télécharger, aucune connexion. Au premier lancement, la plateforme
fabrique un dossier de démonstration (maison de 120 m²) pour que tout soit
lisible immédiatement.

---

## 1. Dépôt — décrire le projet

- **Déposer un plan** : image (PNG, JPG) ou PDF. La plateforme détecte
  l'emprise, les murs, les ouvertures et découpe les pièces. Pour un PDF,
  chaque page est lue en local (pdf.js embarqué).
- **Échelle** : si le plan n'est pas coté, saisir les pixels par mètre. Un écart
  d'échelle de 2 % suffit à fausser un métré : vérifier sur deux cotes
  indépendantes.
- **Descriptif et CCTP** : ce sont eux qui pilotent les agents. Exemple utile :
  *« maison 120 m², 3 chambres, murs béton banché, dalle 15 cm, toiture tuile,
  isolation RE 2020, électricité, plomberie, VMC, VRD »*.
- **Lancer le chiffrage** : la chaîne analyse → agents → métré → prix → planning
  → documents s'exécute en local.
- **Historique et portefeuille** : chaque chiffrage est archivé ; on peut
  reprendre un dossier, comparer plusieurs projets dans une analyse de
  portefeuille (PDF ou Excel).

## 2. Plan & métré — dessiner, coter, valider

C'est l'onglet de travail sur plan. Il remplace le crayon, la règle et le
tableau de report : tout ce qui est mesuré ici alimente le chiffrage.

### 2.1 Charger le plan

- **Charger un plan (PDF / image)** : un PDF multi-pages est lu page par page,
  une image est prise telle quelle. Tout se passe en local (pdf.js embarqué).
- **Changer de page** avec `◀` / `▶` : chaque niveau peut pointer sur sa propre
  page (`p1`, `p2` dans la liste des étages sert à rattacher le niveau courant).
- Les annotations sont **conservées dans le projet** ; l'image du plan, non.
  Après un rechargement de la page, il suffit de recharger le même plan : les
  pièces, linéaires et points reviennent à leur place.
- Sans plan, on peut quand même saisir les paramètres et les locaux : un fond
  quadrillé sert de support au dessin.

### 2.2 Régler l'échelle (indispensable)

`⚙ Paramètres du plan (DCE)` → section 2 :

- **Calibrage** : outil `Échelle`, deux clics sur une cote connue du plan
  (« 10,00 » entre deux amorces), saisie de la longueur réelle, *Appliquer*.
  Le résultat s'affiche en pixels par mètre.
- **Direct** : saisir les pixels par mètre (un 1/100 scanné à 300 dpi ≈ 118 px/m,
  un 1/50 ≈ 236 px/m).
- Sans échelle, les surfaces restent à zéro et un avertissement le dit : c'est
  volontaire, aucun chiffre n'est inventé.
- Contrôle : recalibrer sur une **seconde** cote indépendante. Deux pour cent
  d'écart suffisent à fausser un métré.

Dans la même fenêtre : données d'affaire du DCE (affaire, référence, indice,
date, lot, maître d'ouvrage, maître d'œuvre, entreprise, observations) reprises
dans la note ; hypothèses de métré (HSP par défaut, hauteur de plinthe, seuil de
déduction des baies, dimensions de portes/fenêtres/baies, pertes, marge, TVA) ;
et les remises à zéro.

### 2.3 Dessiner

| Outil | Geste | Sert à |
| --- | --- | --- |
| **Pièce** (`P`) | un clic par angle ; fermeture par le premier point, double-clic ou `Entrée` | surfaces de sol, plafonds, murs |
| **Linéaire** (`L`) | deux clics (début, fin) ; le tracé continue ensuite | cloisons, réseaux, gaines |
| **Point** (`O`) | un clic | poteau, regard, réservation |
| **Échelle** (`C`) | deux clics + une cote | calibrage |
| **Sélection** (`S`) | clic sur un élément ; glisser un sommet pour corriger | édition |

`Échap` annule le tracé en cours, `Suppr.` efface l'élément sélectionné,
`Ctrl+Z` / `Ctrl+Y` annulent et rétablissent (40 niveaux), `Ctrl+molette` zoome,
bouton du milieu (ou `Maj`+glisser) déplace le plan.

### 2.4 Régler un local

Panneau de droite : **nom**, **usage** (13 types : séjour, chambre, cuisine,
salle de bain, WC, bureau, circulation, entrée, local technique, buanderie,
garage, terrasse, autre), **étage**, **hauteur sous plafond**, **chauffage en
W/m²**, **revêtement de sol** et **revêtement mural**, **plinthes**,
**ouvertures** (portes, fenêtres, baies) et **utilités** (prises, points
lumineux, points d'eau, évacuations, bouches VMC).

Changer d'usage **préremplit** les finitions et les utilités du type : c'est un
point de départ, chaque valeur reste modifiable. Les mesures calculées
(surface, périmètre, murs nets, plafond, plinthes, puissance de chauffage) sont
affichées juste dessous.

Règles appliquées, visibles dans la note :

- murs nets = périmètre × HSP − surfaces des ouvertures dépassant le seuil ;
- plinthes = périmètre − largeur des portes et des baies ;
- chauffage ≈ surface × W/m² du type.

### 2.5 Le plan fait foi : le chiffrage par défaut

Le plan chargé ici (ou déposé dans **Dépôt**) devient le **plan actif** du
projet. Un bandeau le rappelle en haut de chaque onglet :

```
Plan actif : plan-demo.pdf · 7 locaux · 70,00 m² · 100 px/m
Chiffrage par défaut : 159 268,10 € HT · 17 ouvrages · 5 indivisibles ajoutés
```

Le bouton **⚡ Chiffrage par défaut** — dans la barre du haut, en bas du tableau
des P.U, et sur le bandeau de chaque onglet — enchaîne :

| Étape | Ce qui se passe |
| --- | --- |
| 1. Plan → pièces | chaque local devient une pièce du projet (nom, usage, surface, périmètre). Les noms que vous avez saisis sont conservés. |
| 2. Agents métier | les 10 agents produisent leur lot : terrassement, fondations, gros œuvre, couverture, lots techniques, finitions, VRD… |
| 3. Indivisibles | ce qu'une pièce exige même quand le plan ne le dessine pas : prises, interrupteurs, plinthes, portes, évacuations, faïence, VMC, chauffage. Un poste déjà chiffré n'est pas doublé. |
| 4. Planning et totaux | planning régénéré, totaux HT/TVA/TTC à jour, récapitulatif affiché |

Le récapitulatif indique ce qui a été fait, la liste des indivisibles ajoutés
avec leur origine de prix (BPU du projet ou recueil du métré), et la répartition
par lot. On peut ensuite aller directement au **Métré**, au **Chiffrage** ou aux
**Documents**.

Deux refus assumés :

- **sans échelle, pas de chiffrage** : calibrez d'abord le plan ;
- **plan chargé mais aucune pièce dessinée** : le chiffrage est refusé, pour ne
  jamais chiffrer un autre plan que celui affiché.

Le bouton **🧪 Démo** (barre de l'onglet ou bandeau) génère un plan de maison
10 × 7 m avec 7 locaux équipés, son métré, puis le chiffrage par défaut : toute
la chaîne en un clic, sans charger de fichier.

### 2.6 Quantités et prix unitaires

En bas de l'écran, deux tableaux :

- **Quantités par local** : une ligne par local, totaux en pied ;
- **Prix unitaires** : un poste par ouvrage généré, avec lot, unité, quantité,
  P.U modifiable et case **validé**. Un P.U modifié passe en *à valider* jusqu'à
  confirmation — `✓ Valider tous les P.U` clôt la revue.

Puis :

- **→ Envoyer au chiffrage** : crée les ouvrages correspondants dans le projet
  (onglet *Chiffrage* et *Documents*), avec la référence et le prix validés ;
- **DQE (CSV)** : bordereau prêt pour le tableur ;
- **Note (Markdown)** et **Aperçu de la note** → **PDF** : la note de
  caractéristiques (locaux, surfaces, finitions, utilités, DQE, points à lever)
  avec l'en-tête d'affaire du DCE ;
- **Exporter / Importer le métré (JSON)** : pour archiver ou échanger un métré.

### 2.7 Ce que l'onglet refuse de faire

- Il ne devine pas l'échelle : sans calibrage, pas de surfaces.
- Il ne fusionne pas deux annotations qui se chevauchent : à vous de corriger.
- Il n'invente pas de prix : les P.U par défaut sont **indicatifs** et doivent
  être remplacés par la base de l'entreprise (onglet *Profil*, import CSV).

## 3. Métré — vérifier avant de chiffrer

Le métré affiche les pièces du plan actif puis les quantités par pièce et par lot. Toute quantité doit
pouvoir répondre à trois questions : **d'où vient-elle**, **quelle formule**,
**quel plan**. Les quantités sans formule sont signalées par l'audit.

## 4. Chiffrage — construire le prix

Le chiffrage par défaut (chapitre 2.5) y dépose un ouvrage par lot, plus un
ouvrage « Compléments indivisibles du plan » par lot concerné.

Par lot (00 à 10), chaque ouvrage porte ses lignes (désignation, unité,
quantité, prix unitaire, total). Le pied de page donne HT, TVA et TTC.

La cascade utilisée est :

```
déboursé sec × (1 + frais de chantier) × (1 + bénéfice)   → prix de vente HT
```

Les pourcentages se **composent**, ils ne s'additionnent pas : c'est l'erreur
la plus fréquente en chiffrage (voir `skills/chiffrage-dqe/SKILL.md`).

## 5. Compétences — passer le dossier au crible métier

L'onglet **Compétences** liste les 27 fiches. Deux façons de travailler :

- **Appliquer les suggestions** : la plateforme retient les fiches pertinentes
  d'après le descriptif et les lots réellement chiffrés.
- **Choisir à la main**, fiche par fiche.

Une fiche appliquée ouvre sa **méthode**, ses **formules**, ses **ratios** et sa
**checklist de points de contrôle** (bloquant / majeur / mineur). Cocher un
point, c'est acter qu'on l'a vérifié : l'avancement se suit et les points
restants alimentent l'audit. Chaque fiche s'exporte en Markdown (`⬇ Fiche`).

## 6. Audit — savoir si le dossier peut sortir

L'audit ne juge pas la justesse des prix : il vérifie la **cohérence**.

| Contrôle | Exemple de constat |
| --- | --- |
| Complétude | lot annoncé dans le descriptif et non chiffré ; ouvrage sans ligne |
| Prix et quantités | prix unitaire à zéro ; quantité nulle |
| Arithmétique | total qui ne correspond pas à la somme des lignes ; TVA incohérente |
| Marge | frais de chantier < 3 % ; marge sur vente < 8 % ; bénéfice négatif |
| Ratios | prix au m² hors plage ; ratio murs/sol anormal |
| Cohérence | ouvrages en doublon |
| Marché | mentions manquantes (assurance, validité, acompte, délai, garanties) |
| Planning | tâche sans durée ; fin prévisionnelle |
| Compétences | points de contrôle non traités |

Sortie : un score sur 100, une mention **A / B / C / D**, et la liste des
constats classés par gravité, chacun avec une action et une référence.
Le rapport s'exporte en **Markdown** (à joindre au dossier) ou en **CSV**
(à traiter dans un tableur).

> Le score n'est qu'un indicateur : un seul constat *bloquant* interdit la
> diffusion, même si le score reste élevé.

## 7. Documents — ce qui sort de la plateforme

- **Dossier complet (PDF)** : devis, DQE, CCTP, planning, mentions, conditions.
- **DQE / DPGF (CSV, Excel)** : bordereau prêt à être repris dans un marché.
- **Plan de repérage (PNG)** : pièces colorées, cotes, légende.
- **Analyse de portefeuille (PDF, Excel)** : comparaison de plusieurs dossiers.

Tous les montants restent modifiables dans l'aperçu avant export : une ligne de
prix se corrige dans le document lui-même.

## 8. Profil — l'entreprise dans la machine

Raison sociale, SIRET, taux horaires par métier, coefficient départemental,
frais de chantier, bénéfice, TVA, trame documentaire (mentions, garanties,
délai), prix personnalisés (import CSV `ref;designation;unite;pu`).

C'est ce profil qui rend les prix « les vôtres » — et c'est lui que l'audit
contrôle sur les mentions obligatoires.

---

## Trois conseils qui évitent des erreurs

1. **Renseigner la surface de plancher.** Sans elle, ni ratios ni prix au m² :
   l'audit le dit, mais autant le faire d'entrée.
2. **Ne jamais laisser un prix à zéro.** Une ligne à 0 rend l'offre ambiguë :
   soit on chiffre, soit on retire la ligne et on l'exclut explicitement.
3. **Cocher les points de contrôle au fur et à mesure.** Une checkliste remplie
   à la fin ne sert à rien : elle se coche pendant qu'on vérifie.

## Piège classique, en une ligne

> 1 000 € de déboursé, 8 % de frais, 5 % de bénéfice :
> **1 134 €** (1 000 × 1,08 × 1,05) et non 1 130 € (1 000 × 1,13).
> Soit 12 points de marge qui s'évaporent sur chaque affaire.
