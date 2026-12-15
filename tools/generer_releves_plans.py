"""Genere les releves de plans (quantitatif brut) du dossier d'exemple.

En production, ces valeurs proviennent du module de lecture de plans (IFC / PDF
vectoriel / nuage de points). Pour le prototype, on les materialise dans un CSV
traçable : chaque ligne porte un identifiant d'element graphique, ce qui permet la
tracabilite inverse quantite -> piece du plan.

Usage : python tools/generer_releves_plans.py
"""
from __future__ import annotations

import csv
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "data" / "exemple_dce" / "plans_releves.csv"

CHAMPS = ["batiment", "element_id", "niveau", "categorie", "designation",
          "surface_m2", "lineaire_ml", "hauteur_m", "nb_unites", "nb_ouvertures",
          "surface_ouvertures_m2"]


def ligne(bat, eid, niveau, cat, des, surface=0.0, lineaire=0.0, hauteur=0.0,
          nb=0, nb_ouv=0, s_ouv=0.0):
    return {
        "batiment": bat, "element_id": eid, "niveau": niveau, "categorie": cat,
        "designation": des, "surface_m2": round(surface, 2), "lineaire_ml": round(lineaire, 2),
        "hauteur_m": round(hauteur, 2), "nb_unites": nb, "nb_ouvertures": nb_ouv,
        "surface_ouvertures_m2": round(s_ouv, 2),
    }


def batiment_a() -> list[dict]:
    rows = []
    # 3 niveaux : RDC (parties communes + 2 lgts), R+1 et R+2 (14 lgts chacun)
    niveaux = [
        ("RDC", 10, 2),
        ("R+1", 14, 14),
        ("R+2", 14, 14),
    ]
    idx = 0
    for niveau, nb_pieces, nb_lgt in niveaux:
        surface_plancher = 683.0 if niveau != "RDC" else 684.0
        rows.append(ligne("A", f"A-PL-{niveau}", niveau, "plancher",
                          f"Plancher courant {niveau}", surface=surface_plancher))
        # matelas de revetements
        rows.append(ligne("A", f"A-SOL-SOUPLE-{niveau}", niveau, "sol_souple",
                          f"Sol souple pieces seches {niveau}",
                          surface=surface_plancher * 0.72))
        rows.append(ligne("A", f"A-SOL-CERAME-{niveau}", niveau, "sol_ceramique",
                          f"Sol ceramique pieces humides {niveau}",
                          surface=surface_plancher * 0.12))
        rows.append(ligne("A", f"A-CHAPE-{niveau}", niveau, "chape",
                          f"Chape fluide parties seches {niveau}",
                          surface=surface_plancher * 0.72))
        # cloisons : lineaire distribue par logement + parties communes
        lineaire_cloison = 42.0 * nb_lgt + (60.0 if niveau == "RDC" else 12.0)
        rows.append(ligne("A", f"A-CLO-{niveau}", niveau, "cloison",
                          f"Cloisons distributions {niveau}", lineaire=lineaire_cloison,
                          hauteur=2.50, nb_ouv=nb_lgt * 4, s_ouv=nb_lgt * 6.8))
        rows.append(ligne("A", f"A-DBL-{niveau}", niveau, "doublage",
                          f"Doublage interieur des facades {niveau}",
                          surface=surface_plancher * 0.18, hauteur=2.50))
        rows.append(ligne("A", f"A-PLA-{niveau}", niveau, "plafond",
                          f"Plafonds suspendus {niveau}", surface=surface_plancher * 0.30))
        # gaines techniques
        rows.append(ligne("A", f"A-GAI-{niveau}", niveau, "gaine",
                          f"Gaines techniques {niveau}", lineaire=8.0 * max(nb_lgt // 7, 1) + 4.0))
        idx += 1

    # enveloppe
    rows += [
        ligne("A", "A-FAC-ITE-N", "R+0/2", "facade_ite", "Facade nord isolee",
              surface=411.0, nb_ouv=45, s_ouv=94.5),
        ligne("A", "A-FAC-ITE-S", "R+0/2", "facade_ite", "Facade sud isolee",
              surface=411.0, nb_ouv=45, s_ouv=103.5),
        ligne("A", "A-FAC-ITE-E", "R+0/2", "facade_ite", "Pignon est isole",
              surface=178.0, nb_ouv=6, s_ouv=11.0),
        ligne("A", "A-FAC-BARD-O", "R+0/2", "facade_bardage", "Pignon ouest en bardage bois",
              surface=182.0, nb_ouv=6, s_ouv=11.0),
    ]
    # baies (menuiseries exterieures)
    rows += [
        ligne("A", "A-BAI-FEN", "R+0/2", "baie", "Fenetres PVC (1,20 x 1,35)",
              nb=84, lineaire=84 * 1.20, s_ouv=84 * 1.62),
        ligne("A", "A-BAI-PF", "R+0/2", "baie_pf", "Portes-fenetres coulissantes (2,15 x 2,15)",
              nb=24, lineaire=24 * 2.15, s_ouv=24 * 4.62),
        ligne("A", "A-BAI-ACCES", "RDC", "baie_pf", "Portes-fenetres acces jardins",
              nb=12, lineaire=12 * 1.80, s_ouv=12 * 3.78),
    ]
    # structure
    rows += [
        ligne("A", "A-EMP", "TN", "emprise", "Emprise batiment", surface=750.0),
        ligne("A", "A-TOI", "R+3", "toiture", "Toiture bac acier", surface=720.0),
        ligne("A", "A-SEM", "TN", "semelle", "Semelles filantes", lineaire=186.0),
        ligne("A", "A-VOI", "R+0/2", "voile", "Voiles BA facades et pignons", surface=1280.0),
        ligne("A", "A-POT", "R+0/2", "poteau", "Poteaux BA", nb=48),
        ligne("A", "A-ESC", "R+0/2", "escalier", "Escaliers prefabriques", nb=6),
        ligne("A", "A-ZIN", "R+3", "cheneau", "Cheneaux et descentes EP", lineaire=172.0),
        ligne("A", "A-RES-VRD", "TN", "vrd_reseau", "Reseaux EP enterres", lineaire=145.0),
        ligne("A", "A-VOIRIE", "TN", "voirie", "Voirie et acces pompiers", surface=900.0),
        ligne("A", "A-BORDURE", "TN", "bordure", "Bordures et caniveaux", lineaire=220.0),
        ligne("A", "A-ESP-VERT", "TN", "espace_vert", "Espaces verts", surface=350.0),
        ligne("A", "A-BRANCHEMENT", "TN", "branchement", "Branchements et regards", nb=1),
    ]
    # lots techniques et interieurs
    rows += [
        ligne("A", "A-POR-INT", "R+0/2", "porte_interieure", "Portes interieures", nb=168),
        ligne("A", "A-POR-PAL", "R+0/2", "porte_paliere", "Blocs-portes palieres", nb=30),
        ligne("A", "A-PLA-CAB", "R+0/2", "placard", "Placards", nb=30),
        ligne("A", "A-SAN", "R+0/2", "sanitaire", "Ensembles sanitaires", nb=30),
        ligne("A", "A-RES-EF", "R+0/2", "reseau_ef", "Distribution EFS/ECS", lineaire=2200.0),
        ligne("A", "A-RES-EV", "R+0/2", "reseau_ev", "Evacuations EU/EV", lineaire=900.0),
        ligne("A", "A-COL-EU", "R+0/2", "colonne", "Colonnes EU/EV", lineaire=126.0),
        ligne("A", "A-RAD", "R+0/2", "radiateur", "Radiateurs", nb=138),
        ligne("A", "A-RES-BOU", "R+0/2", "reseau_bouclage", "Bouclage ECS batiment A", lineaire=480.0),
        ligne("A", "A-RES-CHA", "R+0/2", "reseau_chauffage", "Distribution chauffage", lineaire=1400.0),
        ligne("A", "A-ELEC-PT", "R+0/2", "point_elec", "Points lumineux, prises", nb=1500),
        ligne("A", "A-COL-ELEC", "R+0/2", "colonne_elec", "Colonnes montantes elec", lineaire=160.0),
        ligne("A", "A-ASC", "R+0/2", "ascenseur", "Ascenseurs 8 personnes", nb=2),
    ]
    return rows


def batiment_b() -> list[dict]:
    return [
        ligne("B", "B-PL", "R+0", "plancher", "Plancher beton batiment B", surface=400.0),
        ligne("B", "B-SOL-BET", "R+0", "sol_beton", "Sol beton industrialise", surface=360.0),
        ligne("B", "B-CHA-MET", "R+0", "charpente_metal", "Charpente metallique", nb=18),
        ligne("B", "B-BAR", "R+0", "bardage", "Bardage double peau", surface=395.0),
        ligne("B", "B-SS-CU", "R+0", "sous_station_cu", "Sous-station chauffage urbain", nb=1),
        ligne("B", "B-DROITS", "R+0", "droits_racc", "Droits de raccordement CU", nb=1),
        ligne("B", "B-BAL-ECS", "R+0", "ballon_ecs", "Ballons ECS (volume a definir)", nb=2),
        ligne("B", "B-RECH-ECS", "R+0", "rechauffeur_ecs", "Rechauffeur de bouclage ECS", nb=1),
        ligne("B", "B-RES-INT", "R+0", "reseau_inter", "Reseaux inter-batiments A et B", lineaire=48.0),
    ]


def main() -> None:
    rows = batiment_a() + batiment_b()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=CHAMPS, delimiter=";")
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} lignes ecrites dans {OUT}")


if __name__ == "__main__":
    main()
