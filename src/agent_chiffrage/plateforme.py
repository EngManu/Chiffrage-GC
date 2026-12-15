"""Plateforme DCE — un seul fichier HTML, organisé comme une réponse à un DCE.

Le service HTTP (`agent_chiffrage.server`) suppose un processus vivant et se parcourt en
plusieurs pages. Ce module fait l'inverse : il produit **un fichier unique**, ouvrable par
double-clic, sans réseau, dont les onglets suivent l'ordre exact dans lequel un économiste
répond à un DCE :

  1. Réception — ce qui est arrivé, l'état du dossier, ce qu'il faut faire ensuite ;
  2. Pièces    — ce que chaque pièce contient, ce qui manque, ce qui bloque ;
  3. Analyse   — les constats (par gravité), les lignes insérées, DPGF fournie / produite ;
  4. Métré     — plans annotés, locaux, validation grandeur par grandeur, regard sur la DPGF ;
  5. Chiffrage — DPGF chiffrée, totaux par lot, prix et leur source, ratios, points à valider ;
  6. Variantes — ce qui change si l'on répond en variante ;
  7. Offres    — comparaison des offres reçues et échéancier prévisionnel ;
  8. Documents — les livrables produits, le glossaire, le guide et les limites.

Rien n'est inventé ici : tout vient d'une exécution réelle du pipeline, embarquée en JSON.
Une ressource absente est écrite « à valider », jamais estimée.

Usage :
    PYTHONPATH=src python3 tools/exporter_plateforme.py --out out/plateforme
"""
from __future__ import annotations

import base64
import json
from datetime import datetime
from pathlib import Path

from . import execution, metres_validation as visa, plans, ui

# --------------------------------------------------------------------------- #
# Ce que chaque livrable sert — le lecteur n'a pas à deviner
# --------------------------------------------------------------------------- #
ROLE_LIVRABLE = {
    "note_plans.md": "Note de caractéristiques relevées : ce que les plans disent, pièce par pièce",
    "caracteristiques_locaux.csv": "Caractéristiques par local, pour le tableur",
    "plans_releves_annotes.csv": "Relevé de plans au format du métré",
    "metres_valides.csv": "Métré soumis à validation : calculé, retenu, motif, visa",
    "journal_metres.json": "Journal des corrections et des visas",
    "comparaison_metres_dpgf.csv": "Le regard : relevé et DPGF lot par lot",
    "DPGF_chiffree.csv": "DPGF chiffrée, prête à être reprise",
    "DPGF_chiffree.xlsx": "Classeur DPGF chiffrée (formules et recalcul de vérification)",
    "DPGF_chiffree_valeurs.xlsx": "Classeur en valeurs figées, pour lecture seule",
    "rapport_analyse.md": "Rapport d'analyse documentaire, constat par constat",
    "rapport_controles.md": "Contrôles exécutés et leur résultat",
    "rapport_variantes.md": "Variantes étudiées et écarts",
    "rapport_agent.html": "Rapport HTML autonome",
    "note_hypotheses.md": "Hypothèses de chiffrage et de métré",
    "points_a_valider.csv": "Points à valider, à envoyer au maître d'œuvre",
    "tracabilite_metre.csv": "Traçabilité du métré : d'où vient chaque quantité",
    "comparaison_offres.csv": "Comparaison des offres reçues",
    "analyse_offres.md": "Analyse des offres : écarts, anomalies, verdict",
    "echeancier_previsionnel.csv": "Échéancier prévisionnel mensuel",
    "echeancier.md": "Note d'échéancier et hypothèses de planning",
    "note_decision.md": "Note de décision",
    "verification_classeur.md": "Vérification du classeur : recalcul et écarts",
    "journal_execution.json": "Journal d'exécution : étapes, durées, mode de lecture",
}

# Les huit étapes d'une réponse à un DCE, dans l'ordre où elles se traquent
ETAPES = [
    ("reception", "1", "Réception",
     "Ce qui est arrivé, l'état du dossier, ce qu'il faut faire ensuite"),
    ("pieces", "2", "Pièces",
     "Ce que chaque pièce contient, ce qui manque, ce qui bloque la réponse"),
    ("analyse", "3", "Analyse",
     "Constats par gravité, lignes insérées, DPGF fournie comparée à la DPGF produite"),
    ("metre", "4", "Métré",
     "Plans annotés, locaux, validation grandeur par grandeur, regard sur la DPGF"),
    ("chiffrage", "5", "Chiffrage",
     "DPGF chiffrée, totaux par lot, prix et leur source, points à valider"),
    ("variantes", "6", "Variantes",
     "Ce que change une réponse en variante, ligne à ligne"),
    ("offres", "7", "Offres et planning",
     "Comparaison des offres reçues et échéancier prévisionnel"),
    ("documents", "8", "Documents",
     "Les livrables produits, le glossaire, le guide et les limites"),
]


# --------------------------------------------------------------------------- #
# Le plan, en image, pour que le métré se voie
# --------------------------------------------------------------------------- #
def image_plan(chemin: Path, page: int = 0, largeur_max: int = 1200) -> str:
    """Image de la page de plan en `data:` URI (JPEG) — aucune ressource externe."""
    chemin = Path(chemin)
    if not plans.DISPONIBLE:
        return ""
    try:
        if chemin.suffix.lower() != ".pdf":
            brut = chemin.read_bytes()
            suffixe = "png" if chemin.suffix.lower() == ".png" else "jpeg"
            return f"data:image/{suffixe};base64," + base64.b64encode(brut).decode("ascii")
        doc = plans._fitz.open(chemin)
        page_obj = doc[max(0, min(page, doc.page_count - 1))]
        zoom = min(2.0, largeur_max / max(1.0, page_obj.rect.width))
        matrice = plans._fitz.Matrix(zoom, zoom)
        pix = page_obj.get_pixmap(matrix=matrice)
        donnees = pix.tobytes("jpg")
        doc.close()
        return "data:image/jpeg;base64," + base64.b64encode(donnees).decode("ascii")
    except Exception:
        return ""


def bloc_metre(dossier: Path) -> dict:
    """Tout le métré d'un dossier : pages de plan, grandeurs, validation, regard."""
    annotations = plans.charger_annotations(dossier)
    if not annotations:
        return {"pages": [], "grandeurs": [], "validation": {}, "comparaison": [],
                "regard": {}, "synthese": {}}
    synthese = plans.synthese(annotations)
    pages_html = []
    grandeurs = []
    for annotation in annotations:
        chemin = plans.dossier_plans(dossier) / annotation.plan
        locaux = []
        for local in annotation.locaux:
            valeurs = visa.valeurs(local, annotation.echelle)
            etat_local = visa.etat_local(valeurs)
            caracteristiques = plans.caracteristiques(local, annotation.echelle)
            locaux.append({
                "id": local.id, "nom": local.nom,
                "type": plans.TYPES_LOCAUX.get(local.type, {}).get("libelle", local.type),
                "points": local.points, "hauteur": local.hauteur,
                "sol": plans.REVETEMENTS_SOL.get(local.sol, local.sol),
                "murs": plans.REVETEMENTS_MURS.get(local.murs, local.murs),
                "plafond": plans.REVETEMENTS_PLAFOND.get(local.plafond, local.plafond),
                "plinthes": local.plinthes,
                "ouvertures": [{"type": o.type, "largeur": o.largeur, "hauteur": o.hauteur,
                                "nom": o.nom} for o in local.ouvertures],
                "equipements": local.equipements, "commentaire": local.commentaire,
                "surface": round(caracteristiques.surface_sol, 2),
                "perimetre": round(caracteristiques.perimetre, 2),
                "murs_calc": round(caracteristiques.surface_murs, 2),
                "plafond_calc": round(caracteristiques.surface_plafond, 2),
                "plinthes_calc": round(caracteristiques.lineaire_plinthes, 2),
                "etat": etat_local,
            })
            for cle, v in valeurs.items():
                grandeurs.append({
                    "plan": annotation.plan, "page": annotation.page + 1,
                    "local": local.nom, "local_id": local.id, "grandeur": cle,
                    "libelle": v["libelle"], "unite": v["unite"],
                    "calculee": round(v["calculee"], 3), "retenue": round(v["retenue"], 3),
                    "ecart": round(v["ecart"], 3), "motif": v["motif"],
                    "statut": v["statut"], "par": v["valide_par"], "le": v["valide_le"],
                })
        pages_html.append({
            "plan": annotation.plan, "page": annotation.page + 1,
            "largeur": annotation.largeur_px, "hauteur": annotation.hauteur_px,
            "echelle": round(annotation.echelle, 2),
            "echelle_source": annotation.echelle_source or "",
            "image": image_plan(chemin, annotation.page) if chemin.is_file() else "",
            "locaux": locaux,
            "lineaires": [{"id": x.id, "nom": x.nom, "type": x.type, "points": x.points}
                          for x in annotation.lineaires],
        })
    return {
        "pages": pages_html, "grandeurs": grandeurs,
        "validation": visa.synthese_validation(annotations),
        "synthese": {k: v for k, v in synthese.items()
                     if k in ("surface_totale", "par_lot", "besoins", "besoins_manquants")},
        "manquants": [{"local": b.local_nom, "lot": b.lot, "besoin": b.besoin,
                       "quantite": round(b.quantite, 2), "unite": b.unite, "regle": b.regle}
                      for b in (synthese.get("besoins_manquants") or [])],
    }


# --------------------------------------------------------------------------- #
# Un dossier = un jeu complet de données
# --------------------------------------------------------------------------- #
def _livrables(chemins: list[Path]) -> list[dict]:
    sortie = []
    for chemin in chemins:
        try:
            octets = Path(chemin).stat().st_size
        except OSError:
            octets = 0
        nom = Path(chemin).name
        sortie.append({"nom": nom, "octets": octets, "type": Path(chemin).suffix.lstrip("."),
                       "role": ROLE_LIVRABLE.get(nom, "Livrable produit par l'agent")})
    return sortie


def bloc_dossier(cle: str, libelle: str, note: str, execution_dossier,
                 racine: Path | None = None) -> dict:
    """Résumé d'exécution + métré + livrables, prêts à être embarqués dans la page."""
    resultat = execution_dossier.resultat
    donnees = execution.resume_detaille(
        resultat, execution_dossier.analyse, execution_dossier.variantes,
        getattr(execution_dossier, "comparaisons", None),
        getattr(execution_dossier, "echeancier", None),
        getattr(execution_dossier, "releve", None))
    dossier_dce = (Path(racine) / "data" / cle) if racine else None
    metre = bloc_metre(dossier_dce) if dossier_dce and dossier_dce.is_dir() else {}
    regard = visa.totaux_regard(metre.get("comparaison") or [])
    if not metre.get("comparaison"):
        # le regard est recalculé ici : il ne dépend pas d'une note déjà écrite
        synthese_locaux = (getattr(execution_dossier, "releve", None) or {}).get("synthese")
        if synthese_locaux:
            comparaison = visa.comparer_dpgf(synthese_locaux, resultat)
            metre["comparaison"] = comparaison
            regard = visa.totaux_regard(comparaison)
    donnees.update({
        "cle": cle, "libelle": libelle, "note": note,
        "duree_s": round(getattr(resultat, "duree_s", 0.0) or 0.0, 2),
        "livrables": _livrables(execution_dossier.chemins),
        "metre": metre, "regard": regard or {},
    })
    return donnees


DOSSIERS_PLATEFORME = [
    {"cle": "exemple_reel_creche", "libelle": "Crèche d'Arcis-sur-Aube — DCE complet",
     "note": "CCTP lot 02, DPGF vierge, plans annotés, trois offres reçues, planning fourni"},
    {"cle": "demo_sans_lots", "libelle": "Groupe scolaire — CCTP sans découpage en lots",
     "note": "Le CCTP ne découpe pas en lots : la nomenclature 18 lots est appliquée. "
             "Le relevé ne couvre qu'un niveau : les écarts avec la DPGF sont réels."},
    {"cle": "exemple_dce", "libelle": "30 logements — dossier générique",
     "note": "Dossier générique de référence : 14 lots, base de prix complète"},
]


def construire(racine: Path, dossiers: list[dict] | None = None,
               mode_llm: str = "offline") -> dict:
    """Exécute les dossiers et renvoie la charge complète de la page."""
    racine = Path(racine)
    jeux = []
    for definition in (dossiers or DOSSIERS_PLATEFORME):
        execution_dossier = execution.executer_dossier(
            racine, definition["cle"], mode_llm=mode_llm,
            dossier_sortie=racine / "out" / "plateforme" / definition["cle"])
        jeux.append(bloc_dossier(definition["cle"], definition["libelle"],
                                 definition.get("note", ""), execution_dossier, racine))
    return {
        "genere": datetime.now().strftime("%d/%m/%Y à %H:%M"),
        "version": _version(),
        "etapes": [{"cle": c, "numero": n, "libelle": l, "resume": r} for c, n, l, r in ETAPES],
        "catalogue": [{"code": c, "intitule": i, "detecte": d, "gravite": g}
                      for c, i, d, g in ui.CATALOGUE_CONTROLES],
        "glossaire": [{"terme": t, "sigle": s, "definition": d} for t, s, d in ui.GLOSSAIRE],
        "dossiers": jeux,
    }


def _version() -> str:
    try:
        from . import __version__
        return __version__
    except Exception:  # pragma: no cover - cas dégradé
        return "0.0.0"


def ecrire_html(chemin: Path, charge: dict) -> Path:
    """Écrit le fichier HTML unique et renvoie son chemin."""
    brut = json.dumps(charge, ensure_ascii=False, default=str)
    brut = brut.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    html = (GABARIT.replace("__CSS__", CSS).replace("__JS__", JS)
            .replace("__DONNEES__", brut)
            .replace("__VERSION__", str(charge.get("version", "")))
            .replace("__GENERE__", str(charge.get("genere", ""))))
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(html, encoding="utf-8")
    return chemin


# --------------------------------------------------------------------------- #
# Styles — tout est en ligne, aucune police ni feuille externe
# --------------------------------------------------------------------------- #
CSS = """
:root{
  --nuit:#0c1a2e; --bleu:#1f3864; --bleu-2:#2d5189; --accent:#2f6fed; --accent-2:#e8effc;
  --texte:#16202d; --doux:#5b6a7b; --bord:#e0e6ee; --fond:#f4f6fa; --blanc:#fff;
  --vert:#1c7a44; --vert-bg:#e7f6ec; --vert-bord:#c4e7d1;
  --ambre:#8a5a00; --ambre-bg:#fff4d6; --ambre-bord:#f0dcae;
  --rouge:#8b1a1a; --rouge-bg:#fde8e8; --rouge-bord:#f3c9c9;
  --gris:#eef1f5; --ombre:0 1px 2px rgba(16,32,64,.05);
}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{margin:0;background:var(--fond);color:var(--texte);font-size:14px;line-height:1.5;
  font-family:"Segoe UI",Inter,system-ui,-apple-system,"Helvetica Neue",Arial,sans-serif;
  -webkit-font-smoothing:antialiased}
h1,h2,h3,h4{margin:0;font-weight:650}
a{color:var(--accent);text-decoration:none}
a:hover{text-decoration:underline}
.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.mono{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:12px}
.muted{color:var(--doux)}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}

/* ---------- bandeau ---------- */
header.top{background:linear-gradient(128deg,#08131f 0%,#16294a 52%,#28497f 100%);
  color:#fff;padding:20px 0 0;border-bottom:3px solid var(--accent)}
.top-in{max-width:1440px;margin:0 auto;padding:0 26px;display:flex;align-items:flex-start;gap:16px}
.logo{flex:0 0 auto;width:50px;height:42px;border-radius:11px;background:#fff;color:var(--bleu);
  display:grid;place-items:center;font-weight:800;font-size:12.5px;letter-spacing:.6px}
.top h1{font-size:20px;letter-spacing:.1px}
.top .sous{margin:5px 0 0;color:#c2d3ea;font-size:12.5px;max-width:900px}
.top .droite{margin-left:auto;text-align:right;font-size:11.5px;color:#a9bed9;line-height:1.6}
.top .droite b{color:#fff;font-weight:600}
.dossiers{max-width:1440px;margin:16px auto 0;padding:0 26px;display:flex;gap:8px;
  flex-wrap:wrap;align-items:stretch}
.dossier{border:1px solid rgba(255,255,255,.26);background:rgba(255,255,255,.07);color:#e6eefa;
  border-radius:10px 10px 0 0;border-bottom:none;padding:9px 15px;cursor:pointer;
  font-family:inherit;font-size:12.5px;text-align:left;max-width:340px;line-height:1.32;
  display:flex;flex-direction:column;gap:2px}
.dossier b{display:block;color:#fff;font-size:12.5px;font-weight:650;line-height:1.28}
.dossier span{color:#b6c9e4;font-size:11px}
.dossier:hover{background:rgba(255,255,255,.14)}
.dossier.actif{background:var(--fond);color:var(--texte);border-color:transparent}
.dossier.actif b{color:var(--bleu)} .dossier.actif span{color:var(--doux)}

/* ---------- rail vertical des étapes ---------- */
.corps{max-width:1440px;margin:0 auto;padding:0 26px 70px;display:grid;
  grid-template-columns:250px minmax(0,1fr);gap:22px;align-items:start}
@media(max-width:1080px){.corps{grid-template-columns:1fr}}
.rail{position:sticky;top:14px;background:var(--blanc);border:1px solid var(--bord);
  border-radius:14px;padding:12px 10px;box-shadow:var(--ombre)}
.rail .titre{font-size:10.5px;text-transform:uppercase;letter-spacing:.8px;color:var(--doux);
  padding:2px 8px 8px}
.etape{display:flex;gap:10px;align-items:flex-start;width:100%;border:none;background:none;
  font-family:inherit;text-align:left;padding:9px 10px;border-radius:10px;cursor:pointer;
  color:var(--texte);margin-bottom:2px}
.etape:hover{background:#f4f7fd}
.etape .num{flex:0 0 auto;width:22px;height:22px;border-radius:7px;background:var(--gris);
  color:var(--doux);display:grid;place-items:center;font-size:11.5px;font-weight:700}
.etape>span{flex:1 1 auto;min-width:0}
.etape .lib{display:block;font-size:13px;font-weight:600;line-height:1.25}
.etape .petit{display:block;font-size:11px;color:var(--doux);margin-top:2px;line-height:1.3}
.etape .past{flex:0 0 auto;min-width:20px;padding:1px 6px;border-radius:99px;background:var(--gris);
  color:var(--doux);font-size:10.5px;font-weight:700;text-align:center;margin-left:auto}
.etape.actif{background:var(--accent-2);box-shadow:inset 0 0 0 1px #cdd9f4}
.etape.actif .num{background:var(--bleu);color:#fff}
.etape.actif .past{background:#fff;color:var(--bleu)}
.etape.actif .lib{color:var(--bleu)}
.etape.alerte .past{background:var(--rouge-bg);color:var(--rouge)}
.rail .sep{height:1px;background:var(--bord);margin:8px 6px}
.rail .lien{display:block;padding:7px 10px;font-size:12.5px;color:var(--doux);border-radius:9px}
.rail .lien:hover{background:#f4f7fd;color:var(--bleu);text-decoration:none}

/* ---------- zone de contenu ---------- */
.zone{min-width:0}
.sous-onglets{display:flex;gap:6px;flex-wrap:wrap;margin:0 0 16px}
.so{border:1px solid var(--bord);background:#fff;font-family:inherit;font-size:12.5px;
  padding:7px 13px;border-radius:99px;cursor:pointer;color:var(--doux)}
.so:hover{border-color:#c3d2e8;color:var(--bleu)}
.so.actif{background:var(--bleu);border-color:var(--bleu);color:#fff}
.so b{font-weight:650;margin-left:6px;opacity:.85}
.entete{display:flex;gap:14px;align-items:flex-end;flex-wrap:wrap;margin-bottom:16px}
.entete h2{font-size:22px}
.nt{font-size:12.5px;color:var(--doux);margin:6px 0 0;max-width:820px}
.carte{background:var(--blanc);border:1px solid var(--bord);border-radius:13px;
  padding:18px 20px;margin-bottom:16px;box-shadow:var(--ombre)}
.carte>h3{font-size:13px;text-transform:uppercase;letter-spacing:.6px;color:var(--bleu)}
.carte>p.sous{margin:5px 0 14px;color:var(--doux);font-size:12.5px}
.grille{display:grid;gap:14px}
.kpis{grid-template-columns:repeat(auto-fit,minmax(190px,1fr))}
.deux{grid-template-columns:1.4fr 1fr;align-items:start}
@media(max-width:1000px){.deux{grid-template-columns:1fr}}
.kpi{background:var(--blanc);border:1px solid var(--bord);border-radius:12px;padding:14px 16px;
  box-shadow:var(--ombre)}
.kpi .lab{font-size:10.5px;text-transform:uppercase;letter-spacing:.7px;color:var(--doux)}
.kpi .val{font-size:21px;font-weight:700;margin-top:4px;font-variant-numeric:tabular-nums;
  line-height:1.25}
.kpi .val.sm{font-size:16px}
.kpi .note{font-size:11.5px;color:var(--doux);margin-top:3px}
.kpi.ok{border-left:4px solid var(--vert)} .kpi.alerte{border-left:4px solid #c0392b}
.kpi.attn{border-left:4px solid #d99b1c}
.bandeau{display:flex;gap:12px;align-items:baseline;flex-wrap:wrap;margin:0 0 16px;
  padding:12px 16px;border-radius:11px;background:var(--accent-2);border:1px solid #cdd9f4;
  font-size:13px;color:var(--bleu)}
.bandeau b{font-weight:650}
.bandeau.attn{background:var(--ambre-bg);border-color:var(--ambre-bord);color:var(--ambre)}
.bandeau.alerte{background:var(--rouge-bg);border-color:var(--rouge-bord);color:var(--rouge)}
.bandeau.ok{background:var(--vert-bg);border-color:var(--vert-bord);color:var(--vert)}

/* ---------- tableaux ---------- */
.outils{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:0 0 12px}
input[type=search],select{font-family:inherit;font-size:12.5px;padding:7px 10px;border-radius:9px;
  border:1px solid var(--bord);background:#fff;color:var(--texte)}
input[type=search]{flex:1 1 240px;min-width:170px}
input[type=search]:focus,select:focus{outline:2px solid var(--accent-2);border-color:var(--accent)}
.filtre{border:1px solid var(--bord);background:#fff;font-family:inherit;font-size:11.5px;
  padding:6px 11px;border-radius:99px;cursor:pointer;color:var(--doux)}
.filtre:hover{border-color:#c3d2e8;color:var(--bleu)}
.atelier{max-width:1440px;margin:0 auto;padding:8px 26px 0;display:flex;gap:8px;
  align-items:center;flex-wrap:wrap;min-height:26px}
.atelier .chemin{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:11px;
  color:rgba(255,255,255,.55);margin-left:auto}
.atelier .mini{background:rgba(255,255,255,.10);border-color:rgba(255,255,255,.28);
  color:#eaf1fb}
.atelier .mini:hover{background:rgba(255,255,255,.2);border-color:#fff}
.bandeau.ok{background:var(--vert-bg);border-color:var(--vert-bord);color:#14532d}
.depot{border:1px dashed var(--trait);border-radius:10px;padding:14px 16px;margin-top:12px;
  background:#fbfcfe}
.depot-titre{font-weight:700;font-size:13.5px;margin-bottom:4px}
.depot-aide{font-size:12px;line-height:1.5;margin-bottom:6px}
.depot-liste{display:flex;flex-direction:column;gap:6px;margin-bottom:6px}
.depot-ligne{display:flex;align-items:center;gap:12px;justify-content:space-between;
  border:1px solid var(--bord);border-radius:8px;padding:8px 12px;background:#fff}
.depot input[type="file"]{font-family:inherit;font-size:12px;max-width:100%}
.depot .champ{display:flex;flex-direction:column;gap:3px;font-size:11.5px;
  font-weight:600;color:var(--doux)}
.depot input[type="text"],.depot select{border:1px solid var(--trait);border-radius:7px;
  padding:5px 8px;font-family:inherit;font-size:12.5px;background:#fff;color:var(--encre)}
.mini{border:1px solid var(--trait);background:#fff;border-radius:7px;padding:4px 9px;
  font-family:inherit;font-size:11.5px;color:var(--bleu);cursor:pointer;font-weight:600}
.mini:hover{border-color:var(--bleu)}
.mini.actif{background:var(--bleu);border-color:var(--bleu);color:#fff}
.pv-valeur{width:92px;text-align:right;border:1px solid var(--trait);border-radius:6px;
  padding:4px 6px;font-family:inherit;font-size:12.5px;font-variant-numeric:tabular-nums;
  color:var(--encre);background:#fff}
.pv-valeur:focus{outline:2px solid rgba(47,111,237,.25);border-color:var(--bleu)}
.pv-motif{width:100%;min-width:150px;border:1px solid var(--trait);border-radius:6px;
  padding:4px 6px;font-family:inherit;font-size:11.5px;color:var(--encre);background:#fff}
.pv-motif:focus{outline:2px solid rgba(47,111,237,.25);border-color:var(--bleu)}
.filtre.actif{background:var(--bleu);border-color:var(--bleu);color:#fff}
.filtre b{font-weight:650;margin-left:5px;opacity:.85}
.tableau{overflow:auto;border:1px solid var(--bord);border-radius:11px;background:#fff}
.tableau.haut{max-height:600px}
table{width:100%;border-collapse:collapse;font-size:12.5px}
th{background:#f1f4fa;color:var(--bleu);text-align:left;font-size:10.5px;text-transform:uppercase;
  letter-spacing:.5px;padding:8px 10px;border-bottom:1px solid var(--bord);white-space:nowrap;
  position:sticky;top:0;z-index:3}
td{padding:7px 10px;border-bottom:1px solid #eef1f5;vertical-align:top}
tbody tr:hover{background:#fafcff}
tbody tr.clic{cursor:pointer}
tbody tr.sel{background:var(--accent-2)}
tr.ajout{background:var(--vert-bg)} tr.ajout td:first-child{box-shadow:inset 3px 0 0 #2e7d46}
tr.manquant{background:var(--rouge-bg)}
tr.modifie{background:var(--ambre-bg)}
.badge{display:inline-block;padding:2px 8px;border-radius:99px;font-size:10.5px;font-weight:650;
  white-space:nowrap;border:1px solid transparent}
.b-bloquant{background:var(--rouge-bg);color:var(--rouge);border-color:var(--rouge-bord)}
.b-majeur{background:var(--ambre-bg);color:var(--ambre);border-color:var(--ambre-bord)}
.b-mineur{background:var(--gris);color:#4a5563;border-color:#dde2e9}
.b-information{background:var(--accent-2);color:var(--bleu);border-color:#cdd9f4}
.b-ok{background:var(--vert-bg);color:var(--vert);border-color:var(--vert-bord)}
.b-neutre{background:#f1f4f8;color:var(--doux);border-color:var(--bord)}
.b-attn{background:var(--ambre-bg);color:var(--ambre);border-color:var(--ambre-bord)}

/* ---------- constats ---------- */
.constats{display:grid;gap:9px}
.constat{border:1px solid var(--bord);border-left:4px solid #ccc;border-radius:10px;
  padding:11px 14px;background:#fff}
.constat.bloquant{border-left-color:#c0392b} .constat.majeur{border-left-color:#d99b1c}
.constat.mineur{border-left-color:#9aa7b6} .constat.information{border-left-color:var(--accent)}
.constat .t{display:flex;gap:9px;align-items:center;flex-wrap:wrap}
.constat .piece{font-size:10.5px;color:var(--doux);text-transform:uppercase;letter-spacing:.5px}
.constat .msg{margin-top:5px;font-weight:620}
.constat .det{margin-top:3px;color:var(--doux);font-size:12.5px}
.constat .act{margin-top:5px;font-size:12px;color:var(--bleu)}
.jauge{height:7px;border-radius:99px;background:var(--gris);overflow:hidden;margin-top:6px}
.jauge i{display:block;height:100%;border-radius:99px;background:var(--accent)}
.jauge i.ok{background:var(--vert)} .jauge i.attn{background:#d99b1c}

/* ---------- plan et métré ---------- */
.plan-cadre{position:relative;background:#fff;border:1px solid var(--bord);border-radius:11px;
  overflow:hidden;line-height:0}
.plan-cadre img{width:100%;height:auto;display:block}
.plan-cadre svg{position:absolute;inset:0;width:100%;height:100%}
.plan-cadre polygon,.plan-cadre polyline{vector-effect:non-scaling-stroke;cursor:pointer}
.plan-cadre polygon:hover{fill-opacity:.35}
.legende{display:flex;gap:14px;flex-wrap:wrap;font-size:12px;color:var(--doux);margin-top:10px}
.legende span{display:flex;align-items:center;gap:6px}
.pastille{width:13px;height:13px;border-radius:4px;border:1px solid rgba(0,0,0,.1)}
.mesures{display:grid;gap:7px}
.mesure{display:grid;grid-template-columns:1fr auto auto;gap:9px;align-items:center;
  border:1px solid var(--bord);border-radius:10px;padding:9px 12px;background:#fff}
.mesure .lab{font-size:12.5px;font-weight:600}
.mesure .calc{font-size:11.5px;color:var(--doux)}
.mesure .val{font-size:14px;font-weight:700;font-variant-numeric:tabular-nums}

/* ---------- courbe d'échéancier ---------- */
.courbe{display:flex;align-items:flex-end;gap:4px;height:170px;padding:10px 4px 0;
  border-bottom:1px solid var(--bord)}
.courbe .barre{flex:1;background:linear-gradient(180deg,#4b7fe0,#2f6fed);border-radius:4px 4px 0 0;
  position:relative;min-height:2px}
.courbe .barre span{position:absolute;bottom:-20px;left:50%;transform:translateX(-50%);
  font-size:10px;color:var(--doux)}
.courbe .barre.pic{background:linear-gradient(180deg,#d99b1c,#b3760a)}
.axe{display:flex;justify-content:space-between;font-size:11px;color:var(--doux);margin-top:24px}

/* ---------- documents ---------- */
.doc{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:10px;align-items:center;
  border:1px solid var(--bord);border-radius:10px;padding:10px 13px;background:#fff;
  margin-bottom:7px}
.doc .nom{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:12px}
.doc .role{font-size:11.5px;color:var(--doux);margin-top:2px}
.doc .taille{font-size:11.5px;color:var(--doux);font-variant-numeric:tabular-nums}
.glossaire{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:10px}
.terme{border:1px solid var(--bord);border-radius:10px;padding:10px 13px;background:#fff}
.terme b{font-size:13px} .terme i{font-style:normal;color:var(--accent);font-size:11.5px;
  margin-left:6px}
.terme p{margin:4px 0 0;font-size:12px;color:var(--doux)}
.vide{padding:22px;text-align:center;color:var(--doux);font-size:12.5px;
  border:1px dashed var(--bord);border-radius:11px;background:#fbfcfe}

footer.bas{max-width:1440px;margin:0 auto;padding:0 26px 40px;color:var(--doux);font-size:11.5px}
footer.bas .ligne{border-top:1px solid var(--bord);padding-top:12px;display:flex;gap:16px;
  flex-wrap:wrap;justify-content:space-between}

/* ---------- impression ---------- */
@media print{
  header.top{background:#fff;color:#000;border-bottom:2px solid #000}
  .top .sous,.top .droite,.dossiers,.rail,.sous-onglets,.outils{display:none!important}
  .corps{display:block;padding:0}
  .carte{break-inside:avoid;box-shadow:none;border-color:#bbb}
  .tableau{max-height:none;overflow:visible;border-color:#bbb}
  body{background:#fff;font-size:11px}
}
"""


# --------------------------------------------------------------------------- #
# Script de la page — rendu côté navigateur, aucune requête réseau
# --------------------------------------------------------------------------- #
JS = r"""
(function(){
"use strict";
var D = JSON.parse(document.getElementById("donnees").textContent);
var S = {i:0, etape:"reception", sous:{}, sel:null, page:0, metre:{}, message:"",
         api:{etat:"init", dossiers:[], version:"", racine:"", job:null, erreur:"",
              message:"", chargement:""},
         fGrav:"tous", fPrix:"tous", fVisa:"tous", fType:"tous",
         qConstats:"", qDpgf:"", qGrandeurs:"", qDocs:"", qGloss:"", offre:0};

/* ------------------------------------------------------------------ format */
function e(t){ if(t===null||t===undefined) return "";
  return String(t).replace(/&/g,"&amp;").replace(/</g,"&lt;")
    .replace(/>/g,"&gt;").replace(/"/g,"&quot;"); }
function num(v,d){ if(v===null||v===undefined||v===""||isNaN(v)) return "—";
  var o=(d===undefined?2:d);
  return Number(v).toLocaleString("fr-FR",{minimumFractionDigits:o,maximumFractionDigits:o}); }
function eur(v,d){ if(v===null||v===undefined||isNaN(v)) return "—";
  return num(v,(d===undefined?2:d))+" €"; }
function pct(v,d){ if(v===null||v===undefined||isNaN(v)) return "—";
  return num(v,(d===undefined?1:d))+" %"; }
function taille(o){ if(!o) return "0 o"; if(o<1024) return o+" o";
  if(o<1048576) return (o/1024).toLocaleString("fr-FR",{maximumFractionDigits:0})+" Ko";
  return (o/1048576).toLocaleString("fr-FR",{maximumFractionDigits:1})+" Mo"; }
function coord(v){ return (Math.round(Number(v)*10)/10).toFixed(1); }
function doss(){ return D.dossiers[S.i]; }
function etape(){ return D.etapes.filter(function(x){ return x.cle===S.etape; })[0] || D.etapes[0]; }
function sous(){ return S.sous[S.etape] || null; }

/* ------------------------------------------------------------------ badges */
var GRAV = {bloquant:["b-bloquant","bloquant"], majeur:["b-majeur","majeur"],
            mineur:["b-mineur","mineur"], information:["b-information","information"]};
function bGrav(g){ var x=GRAV[g]||["b-neutre",g];
  return '<span class="badge '+x[0]+'">'+e(x[1])+'</span>'; }
var PRIX = {chiffre:["b-ok","chiffré"], chiffre_a_verifier:["b-attn","chiffré, à vérifier"],
            a_valider:["b-neutre","à valider"]};
function bPrix(s){ var x=PRIX[s]||["b-neutre",s];
  return '<span class="badge '+x[0]+'">'+e(x[1])+'</span>'; }
var VISA = {"validée":["b-ok","validée"], "à valider":["b-neutre","à valider"],
            "corrigée, à valider":["b-attn","corrigée, à valider"],
            "à revalider":["b-bloquant","à revalider"]};
function bVisa(s){ var x=VISA[s]||["b-neutre",s];
  return '<span class="badge '+x[0]+'">'+e(x[1])+'</span>'; }
var ND = {conforme:["b-ok","conforme"], ajoutee:["b-information","ligne ajoutée"],
          non_couverte:["b-bloquant","non couverte"]};
function bDiff(s){ var x=ND[s]||["b-neutre",s];
  return '<span class="badge '+x[0]+'">'+e(x[1])+'</span>'; }
var NO = {absente:["b-bloquant","ligne absente"], prix_aberrant:["b-majeur","prix aberrant"],
          en_trop:["b-attn","ligne en trop"], unite_divergente:["b-attn","unité divergente"],
          concordante:["b-ok","concordante"], ecart:["b-mineur","écart"]};
function bOffre(s){ var x=NO[s]||["b-neutre",s];
  return '<span class="badge '+x[0]+'">'+e(x[1])+'</span>'; }
var VD = {"comparable":["b-ok","comparable"], "anormalement basse":["b-majeur","anormalement basse"],
          "haute":["b-attn","haute"], "à examiner":["b-attn","à examiner"]};
function bVerdict(s){ var x=VD[s]||["b-neutre",s];
  return '<span class="badge '+x[0]+'">'+e(x[1])+'</span>'; }

/* ------------------------------------------------------------------ briques */
function tableau(entetes, lignes, opts){
  opts = opts || {};
  var t = '<div class="tableau'+(opts.haut?" haut":"")+'"><table><thead><tr>';
  entetes.forEach(function(x){ t += '<th'+(x[1]?' class="'+x[1]+'"':'')+'>'+e(x[0])+'</th>'; });
  t += '</tr></thead><tbody>';
  t += lignes.length ? lignes.join("") :
    '<tr><td colspan="'+entetes.length+'" class="muted">Rien à afficher.</td></tr>';
  return t + '</tbody></table></div>';
}
function kpi(lab, val, note, cls){
  return '<div class="kpi'+(cls?' '+cls:'')+'"><div class="lab">'+e(lab)+'</div>'+
    '<div class="val'+(String(val).length>11?' sm':'')+'">'+val+'</div>'+
    (note?'<div class="note">'+note+'</div>':'')+'</div>';
}
function carte(titre, sousTitre, contenu){
  return '<div class="carte"><h3>'+e(titre)+'</h3>'+
    (sousTitre?'<p class="sous">'+sousTitre+'</p>':'')+contenu+'</div>';
}
function vide(txt){ return '<div class="vide">'+e(txt)+'</div>'; }
function contient(objet, q){
  if(!q) return true;
  var t = (typeof objet==="string") ? objet : JSON.stringify(objet);
  return t.toLowerCase().indexOf(q.toLowerCase())>=0;
}
function filtreBouton(cle, valeur, libelle, compte){
  return '<button class="filtre'+(S[cle]===valeur?' actif':'')+
    '" data-filtre="'+cle+'" data-valeur="'+e(valeur)+'">'+e(libelle)+
    (compte!==undefined?' <b>'+compte+'</b>':'')+'</button>';
}

/* ------------------------------------------------------------------ rail */
function dessinerRail(){
  var d = doss();
  var compte = {
    reception: d.analyse.bloquants ? d.analyse.bloquants : "",
    pieces: d.pieces.length,
    analyse: d.constats.length,
    metre: (d.metre && d.metre.pages && d.metre.pages.length) ? d.metre.grandeurs.length : "",
    chiffrage: d.dpgf.length,
    variantes: (d.variantes_detail||[]).length || "",
    offres: (d.offres||[]).length || "",
    documents: d.livrables.length
  };
  var html = '<div class="titre">Réponse au DCE — étape par étape</div>';
  D.etapes.forEach(function(x){
    var n = compte[x.cle];
    var alerte = (x.cle==="reception" && d.analyse.bloquants>0) ||
                 (x.cle==="analyse" && d.analyse.bloquants>0);
    html += '<button class="etape'+(S.etape===x.cle?' actif':'')+(alerte?' alerte':'')+
      '" data-etape="'+x.cle+'"><span class="num">'+e(x.numero)+'</span>'+
      '<span><span class="lib">'+e(x.libelle)+'</span>'+
      '<span class="petit">'+e(x.resume)+'</span></span>'+
      (n!==""&&n!==undefined&&n!==null?'<span class="past">'+e(n)+'</span>':'')+'</button>';
  });
  html += '<div class="sep"></div>'+
    '<a class="lien" href="#" data-etape="documents">Livrables produits</a>'+
    '<a class="lien" href="#" data-etape="documents" data-sous="glossaire">Glossaire</a>'+
    '<a class="lien" href="#" data-etape="documents" data-sous="guide">Guide et limites</a>';
  document.getElementById("rail").innerHTML = html;
  Array.prototype.forEach.call(document.querySelectorAll("#rail [data-etape]"), function(b){
    b.addEventListener("click", function(ev){
      ev.preventDefault();
      aller(b.getAttribute("data-etape"), b.getAttribute("data-sous"));
    });
  });
}

/* ------------------------------------------------------------------ entête */
function dessinerDossiers(){
  var html = "";
  D.dossiers.forEach(function(d, i){
    html += '<button class="dossier'+(i===S.i?' actif':'')+'" data-dossier="'+i+'">'+
      '<b>'+e(d.libelle)+'</b><span>'+e(d.code||"")+" · "+eur(d.total_ht,0)+'</span></button>';
  });
  document.getElementById("dossiers").innerHTML = html;
  Array.prototype.forEach.call(document.querySelectorAll("[data-dossier]"), function(b){
    b.addEventListener("click", function(){ S.i = Number(b.getAttribute("data-dossier"));
      S.sel = null; S.offre = 0; dessinerDossiers(); rendre(); });
  });
}

/* ------------------------------------------------------------------ 1. réception */
function etatDossier(d){
  if(d.analyse.bloquants>0) return ["alerte","à corriger",
    "Des pièces bloquent la lecture : le chiffrage produit n’est pas exploitable en l’état."];
  if(d.nb_non_chiffrees>0 || d.analyse.majeurs>0) return ["attn","à vérifier",
    "Le dossier est lisible ; des points majeurs restent à lever avant de remettre un prix."];
  return ["ok","prêt","Le dossier est lisible et chiffré : reste la revue de signature."];
}

function listeSuite(d){
  var items = [];
  d.constats.forEach(function(c){
    if(c.gravite==="bloquant") items.push(["bloquant", c.code+" — "+c.constat,
      c.action || "lever le point avec le maître d’œuvre", "pieces"]);
  });
  if(d.nb_non_chiffrees>0) items.push(["majeur",
    d.nb_non_chiffrees+" ligne(s) de DPGF sans prix",
    "aucune ligne n’est estimée : elle sort en « à valider »", "chiffrage"]);
  var val = (d.metre && d.metre.validation) || {};
  if(val.total && val.validees<val.total) items.push(["information",
    (val.total-val.validees)+" grandeur(s) de métré non visée(s)",
    num(val.part_validee,1)+" % du métré validé — le métré reste un projet de relevé", "metre"]);
  if(d.regard && d.regard.signalees>0) items.push(["majeur",
    d.regard.signalees+" écart(s) de plus de "+num(d.regard.seuil,0)+" % avec la DPGF",
    "à instruire avec le maître d’œuvre — jamais corrigé d’office (C39)", "metre"]);
  d.constats.forEach(function(c){
    if(c.gravite==="majeur" && items.length<14) items.push(["majeur", c.code+" — "+c.constat,
      c.action || "à traiter avant remise", "analyse"]);
  });
  if((d.offres||[]).length) {
    var anormales = d.offres.filter(function(o){ return o.verdict!=="comparable"; });
    if(anormales.length) items.push(["information",
      anormales.length+" offre(s) à examiner", "comparez ligne à ligne dans l’étape 7", "offres"]);
  }
  return items;
}

function rendreReception(){
  var d = doss(), etat = etatDossier(d), val = (d.metre && d.metre.validation) || {};
  var kpis = '<div class="grille kpis">'+
    kpi("Total HT chiffré", eur(d.total_ht), "incertitude ±"+num(d.incertitude_pct,0)+" %",
        d.total_ht?"":"attn")+
    kpi("Ratio", d.prix_m2?eur(d.prix_m2,0)+" / m²":"—",
        (d.metre && d.metre.synthese && d.metre.synthese.surface_totale)
          ? num(d.metre.synthese.surface_totale,2)+" m² relevés" : "surface non relevée",
        d.prix_m2?"":"attn")+
    kpi("Lignes chiffrées", d.nb_chiffrees+" / "+d.nb_ouvrages,
        d.nb_non_chiffrees?d.nb_non_chiffrees+" sans prix":"toutes chiffrées",
        d.nb_non_chiffrees?"attn":"ok")+
    kpi("Constats", d.constats.length+" constat(s)",
        d.analyse.bloquants+" bloquant(s) · "+d.analyse.majeurs+" majeur(s)",
        d.analyse.bloquants?"alerte":(d.analyse.majeurs?"attn":"ok"))+
    kpi("Métré", val.total?(val.validees+" / "+val.total):"—",
        val.total?num(val.part_validee,1)+" % visé":"aucun plan annoté",
        val.total && val.validees<val.total ? "attn":"")+
    '</div>';

  var suite = listeSuite(d);
  var lignes = suite.length ? suite.map(function(x, i){
    return '<tr class="clic" data-aller="'+x[3]+'"><td class="mono">'+(i+1)+'</td>'+
      '<td>'+bGrav(x[0])+'</td><td><b>'+e(x[1])+'</b></td>'+
      '<td class="muted">'+e(x[2])+'</td>'+
      '<td class="n"><span class="badge b-information">voir</span></td></tr>';
  }) : [];

  var pieces = tableau([["Pièce",""],["Type"],["Lisible"],["Extrait"]],
    d.pieces.map(function(p){
      return '<tr><td class="mono">'+e(p.nom)+'</td><td>'+e(p.type)+'</td>'+
        '<td>'+(p.lisible?'<span class="badge b-ok">lue</span>'
                        :'<span class="badge b-majeur">non lue</span>')+'</td>'+
        '<td class="muted">'+e((p.extrait||"").slice(0,120))+'</td></tr>';
    }));

  var html = '<div class="entete"><div><h2>1. Réception du DCE</h2>'+
    '<p class="nt">Ce qui est arrivé, ce que l’agent en a lu, et ce qu’il faut faire avant de '+
    'remettre un prix. Rien n’est estimé : ce qui manque est écrit « à valider ».</p></div></div>'+
    cadreAtelier() +
    '<div class="bandeau '+etat[0]+'"><b>État du dossier : '+e(etat[1])+'</b><span>'+e(etat[2])+
    '</span></div>'+ kpis +
    carte("Ce qu’il faut faire ensuite",
      "Dans cet ordre : chaque point renvoie à l’étape qui le traite.",
      suite.length ? tableau([["#",""],["Gravité"],["Point"],["Ce qu’il faut faire"],[""]], lignes)
                   : vide("Rien en attente : le dossier peut être remis tel quel."))+
    carte("Pièces du dossier", "Telles qu’elles ont été lues par l’agent — " +
      (d.provider||"") + ", " + num(d.duree_s,1) + " s de traitement.",
      pieces);
  return html;
}

/* ------------------------------------------------------------------ 2. pièces */
function rendrePieces(){
  var d = doss();
  var manquants = d.constats.filter(function(c){
    return ["C21","C22","C23","C27","C28"].indexOf(c.code)>=0; });
  var lignes = d.pieces.map(function(p){
    var det = '<details><summary class="muted" style="cursor:pointer">extrait lu</summary>'+
      '<div class="muted" style="margin-top:6px;white-space:pre-wrap">'+
      e((p.extrait||"aucun texte extrait").slice(0,900))+'</div></details>';
    return '<tr><td class="mono"><b>'+e(p.nom)+'</b></td><td>'+e(p.type)+'</td>'+
      '<td class="n">'+num(p.octets/1024,0)+' Ko</td>'+
      '<td class="n">'+(p.pages?p.pages:"—")+'</td>'+
      '<td>'+(p.lisible?'<span class="badge b-ok">lue</span>'
                       :'<span class="badge b-majeur">non lue</span>')+'</td>'+
      '<td>'+det+'</td></tr>';
  });
  var nom = (d.nomenclature||{});
  var bloc = carte("Pièces reçues et ce que l’agent en a tiré",
    "Un extrait est donné pour chaque pièce : c’est ce que l’agent a réellement lu.",
    tableau([["Pièce",""],["Type"],["Taille","n"],["Pages","n"],["Lecture"],["Extrait"]], lignes));

  var blocManque = carte("Ce qui manque pour répondre",
    "Une pièce absente n’est pas un détail : c’est une ligne de prix qui ne peut pas être justifiée.",
    manquants.length ? '<div class="constats">'+manquants.map(function(c){
      return '<div class="constat '+e(c.gravite)+'"><div class="t">'+bGrav(c.gravite)+
        '<span class="piece">'+e(c.code)+' · '+e(c.piece)+'</span></div>'+
        '<div class="msg">'+e(c.constat)+'</div>'+
        (c.detail?'<div class="det">'+e(c.detail)+'</div>':'')+
        (c.action?'<div class="act">→ '+e(c.action)+'</div>':'')+'</div>';
    }).join("")+'</div>' : vide("Aucune pièce manquante signalée."));

  var blocNomen = carte("Découpage en lots retenu",
    nom.motif ? e(nom.motif) : "",
    (nom.nomenclature ? '<div class="tableau"><table><thead><tr><th>Lot</th><th>Libellé</th>'+
      '<th class="n">Lignes</th></tr></thead><tbody>'+
      Object.keys(nom.nomenclature).sort().map(function(lot){
        var n = (nom.apres||{})[lot]||0;
        return '<tr><td class="mono">'+e(lot)+'</td><td>'+e(nom.nomenclature[lot])+'</td>'+
          '<td class="n">'+(n||"—")+'</td></tr>';
      }).join("")+'</tbody></table></div>' : vide("Dossier déjà découpé en lots : rien à appliquer.")));

  return '<div class="entete"><div><h2>2. Pièces et lecture du dossier</h2>'+
    '<p class="nt">Ce que chaque pièce contient, ce qui manque, et le découpage en lots '+
    'retenu pour le chiffrage.</p></div></div>'+ bloc + blocManque + blocNomen;
}

/* ------------------------------------------------------------------ 3. analyse */
function rendreAnalyse(){
  var d = doss();
  var sousOnglets = [
    ["constats","Constats",d.constats.length],
    ["dpgf","DPGF fournie / produite",d.diff.length],
    ["inserees","Lignes insérées",d.diff.filter(function(x){return x.nature!=="conforme";}).length]
  ];
  var courant = sous() || "constats";
  var barre = '<div class="sous-onglets">'+sousOnglets.map(function(x){
    return '<button class="so'+(x[0]===courant?' actif':'')+'" data-sous="'+x[0]+'">'+
      e(x[1])+'<b>'+x[2]+'</b></button>'; }).join("")+'</div>';

  var corps = "";
  if(courant==="constats"){
    var parGrav = function(g){ return d.constats.filter(function(c){ return c.gravite===g; }).length; };
    var outils = '<div class="outils">'+
      filtreBouton("fGrav","tous","Tous",d.constats.length)+
      filtreBouton("fGrav","bloquant","Bloquants",parGrav("bloquant"))+
      filtreBouton("fGrav","majeur","Majeurs",parGrav("majeur"))+
      filtreBouton("fGrav","mineur","Mineurs",parGrav("mineur"))+
      filtreBouton("fGrav","information","Informations",parGrav("information"))+
      '<input type="search" id="q-constats" placeholder="filtrer un constat, une pièce, un code…" value="'+e(S.qConstats)+'">'+
      '</div>';
    var liste = d.constats.filter(function(c){
      return (S.fGrav==="tous"||c.gravite===S.fGrav) && contient(c, S.qConstats); });
    var cartes = liste.length ? '<div class="constats">'+liste.map(function(c){
      return '<div class="constat '+e(c.gravite)+'"><div class="t">'+bGrav(c.gravite)+
        '<span class="piece">'+e(c.code)+' · '+e(c.piece)+'</span></div>'+
        '<div class="msg">'+e(c.constat)+'</div>'+
        (c.detail?'<div class="det">'+e(c.detail)+'</div>':'')+
        (c.action?'<div class="act">→ '+e(c.action)+'</div>':'')+'</div>';
    }).join("")+'</div>' : vide("Aucun constat ne correspond à ce filtre.");
    corps = carte("Constats de l’analyse documentaire",
      "Chaque constat porte un code stable du catalogue : vous pouvez savoir ce qui a été "+
      "vérifié et ce qui ne l’a pas été.", outils + cartes);
  } else if(courant==="dpgf" || courant==="inserees"){
    var lignes = (courant==="inserees"
      ? d.diff.filter(function(x){ return x.nature!=="conforme"; })
      : d.diff).map(function(x){
      var cls = x.nature==="ajoutee"?" class=\"ajout\"":(x.nature==="non_couverte"?" class=\"manquant\"":"");
      return '<tr'+cls+'><td class="mono">'+e(x.ref)+'</td><td>'+e(x.designation)+'</td>'+
        '<td>'+e(x.unite)+'</td>'+
        '<td class="n">'+(x.qte_fournie===null?"—":num(x.qte_fournie,2))+'</td>'+
        '<td class="n">'+(x.qte_agent===null?"—":num(x.qte_agent,2))+'</td>'+
        '<td class="n">'+((x.ecart_pct===null||!x.dpgf||!x.releve)?"—":pct(x.ecart_pct))+'</td>'+
        '<td>'+bDiff(x.nature)+'</td>'+
        '<td class="muted">'+e(x.commentaire||"")+'</td></tr>';
    });
    corps = carte(courant==="inserees"?"Lignes produites par l’agent (ajoutées ou non couvertes)"
                                       :"DPGF fournie, DPGF produite",
      current3(courant), tableau([["Réf."],["Désignation"],["U."],["Qté DPGF","n"],
        ["Qté agent","n"],["Écart","n"],["Nature"],["Commentaire"]], lignes, {haut:true}));
  }
  return '<div class="entete"><div><h2>3. Analyse du dossier</h2>'+
    '<p class="nt">Les incohérences, les lignes insérées et l’écart entre la DPGF fournie et '+
    'celle que l’agent propose. Tout est daté, codé et justifié.</p></div></div>'+
    barre + corps;
}
function current3(courant){
  return courant==="inserees"
    ? "Ce que l’agent ajoute ou ne peut pas couvrir : les lignes vertes sont des ajouts "+
      "argumentés, les rouges restent à la charge du maître d’œuvre."
    : "Colonne de gauche : ce que demande la DPGF fournie. Colonne de droite : ce que l’agent "+
      "produit. Un écart de quantité de plus de 10 % est signalé.";
}

/* ------------------------------------------------------------------ 4. métré */
var COULEUR = {"validée":"#1c7a44","corrigée, à valider":"#b3760a",
               "à revalider":"#8b1a1a","à valider":"#2f6fed"};
function couleur(etat){ return COULEUR[etat] || "#2f6fed"; }

/* --------------------------------------------------- état du métré : le geste de l'utilisateur
   Rien n'est pré-visé : les grandeurs arrivent toutes « à valider ». Corriger une valeur ou
   viser une grandeur est un geste de l'utilisateur, fait dans la page, conservé dans le
   navigateur et exportable en CSV. La valeur calculée n'est jamais écrasée.            */
function cleG(x){ return x.local_id + "|" + x.grandeur; }
function corrDe(cle){
  if(!S.metre[cle]) S.metre[cle] = {valeurs:{}, motifs:{}, visas:{}};
  return S.metre[cle];
}
function valeurDe(d,x){
  var v = corrDe(d.cle).valeurs[cleG(x)];
  return (v===undefined) ? x.retenue : v;
}
function motifDe(d,x){
  var m = corrDe(d.cle).motifs[cleG(x)];
  return (m===undefined) ? "" : m;
}
function ecartDe(d,x){ return Math.round((valeurDe(d,x) - x.calculee)*1000)/1000; }
function statutDe(d,x){
  var v = corrDe(d.cle).visas[cleG(x)];
  if(v) return v.statut;
  if(Math.abs(ecartDe(d,x))>0.01) return "corrigée, à valider";
  return x.statut || "à valider";
}
function dateDe(d,x){
  var v = corrDe(d.cle).visas[cleG(x)];
  return v ? v.le : "";
}
function grandeurParCle(d,k){
  var g = ((d.metre||{}).grandeurs)||[];
  for(var i=0;i<g.length;i++){ if(cleG(g[i])===k) return g[i]; }
  return null;
}
function grandeursDe(d, page, id){
  return ((d.metre||{}).grandeurs||[]).filter(function(x){
    return x.local_id===id && x.page===page; });
}
function etatLocal(d, l, p){
  var g = grandeursDe(d, p.page, l.id);
  if(!g.length) return l.etat;
  var st = g.map(function(x){ return statutDe(d,x); });
  if(st.indexOf("à revalider")>=0) return "à revalider";
  if(st.indexOf("corrigée, à valider")>=0) return "corrigée, à valider";
  var ok = true; st.forEach(function(s){ if(s!=="validée") ok = false; });
  return ok ? "validée" : "à valider";
}
function saisie(v){
  if(v===null||v===undefined||isNaN(v)) return "";
  return num(v,2).replace(/\u202f|\s/g,"");    /* même écriture que la colonne « calculé » */
}
function versNombre(t){
  var x = String(t).replace(/[^0-9,.\-]/g,"").replace(",",".");
  var v = parseFloat(x);
  return isNaN(v) ? null : v;
}
function chargerMetre(){
  try{
    var t = localStorage.getItem("plateforme-metre");
    if(t) S.metre = JSON.parse(t) || {};
  }catch(err){ S.metre = {}; }
  if(!S.metre || typeof S.metre !== "object") S.metre = {};
}
function sauverMetre(){
  try{ localStorage.setItem("plateforme-metre", JSON.stringify(S.metre)); }
  catch(err){ /* fichier ouvert sans stockage : les gestes restent valables dans la page */ }
}
function viser(d,x){
  var c = corrDe(d.cle), k = cleG(x);
  var deja = (statutDe(d,x)==="validée" && !!c.visas[k]);
  if(deja){
    delete c.visas[k]; S.message = "";
  } else if(Math.abs(ecartDe(d,x))>0.01 && !motifDe(d,x) && !(x.motif||"")){
    S.message = "Motif obligatoire (C36) : « "+x.local+" — "+x.libelle+
      " » s'écarte du calcul de "+num(ecartDe(d,x),2)+" "+(x.unite==="m2"?"m²":x.unite)+
      ". Écrivez le motif avant de viser.";
    sauverMetre(); rendre(); return;
  } else {
    c.visas[k] = {statut:"validée", le:new Date().toLocaleDateString("fr-FR")};
    S.message = "";
  }
  sauverMetre();
  rendre();
  /* le poste prend le même geste : les annotations du dossier sont réécrites */
  if(atelier() && dossierServeur(d)) synchroniser(d, x, deja ? "retirer" : "viser");
}

function poserValeur(d,x,texte){
  var v = versNombre(texte);
  if(v===null){ S.message = "Valeur non lue : écrivez un nombre (la virgule est acceptée)."; return; }
  var c = corrDe(d.cle), k = cleG(x);
  if(x.retenue!==null && Math.abs(v - x.retenue) <= 0.005){
    delete c.valeurs[k];                   /* valeur rendue au relevé : plus de correction */
    S.message = ""; sauverMetre(); return;
  }
  c.valeurs[k] = v;
  delete c.visas[k];                       /* une valeur changée périme le visa (C37) */
  S.message = "";
  sauverMetre();
  synchroniser(d, x, "corriger", v, motifDe(d,x));
}
function poserMotif(d,x,texte){
  corrDe(d.cle).motifs[cleG(x)] = texte;
  sauverMetre();
}
function exporterCorrections(){
  var d = doss(), m = d.metre || {};
  var entete = ["plan","page","local","grandeur","unite","calculee","retenue","ecart","motif","statut","visa_le"];
  var lignes = [entete.join(";")];
  (m.grandeurs||[]).forEach(function(x){
    var cel = [x.plan, x.page, x.local, x.libelle, x.unite==="m2"?"m2":x.unite,
               num(x.calculee,3), num(valeurDe(d,x),3), num(ecartDe(d,x),3),
               motifDe(d,x), statutDe(d,x), dateDe(d,x)];
    lignes.push(cel.map(function(t){ return '"'+String(t).replace(/"/g,'""')+'"'; }).join(";"));
  });
  lignes.push(""); lignes.push(["# dossier", d.cle, d.code, d.libelle].join(";"));
  lignes.push(["# corrections exportées le", new Date().toLocaleString("fr-FR")].join(";"));
  var blob = new Blob(["\ufeff" + lignes.join("\r\n")], {type:"text/csv;charset=utf-8"});
  var a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "mes_corrections_metre_" + d.cle + ".csv";
  document.body.appendChild(a); a.click(); document.body.removeChild(a);
  S.message = "Corrections exportées : mes_corrections_metre_"+d.cle+".csv — à joindre au dossier.";
  rendre();
}

function mesuresDuLocal(d, page, id){
  var g = ((d.metre||{}).grandeurs||[]).filter(function(x){
    return x.local_id===id && x.page===page.page; });
  if(!g.length) return vide("Aucune mesure enregistrée pour ce local.");
  return '<div class="mesures">'+g.map(function(x){
    var u = e(x.unite==="m2"?"m²":x.unite), ec = ecartDe(d,x);
    return '<div class="mesure"><div><div class="lab">'+e(x.libelle)+'</div>'+
      '<div class="calc">calculé : '+num(x.calculee,2)+' '+u+
      (Math.abs(ec)>0.01?' · écart '+num(ec,2)+' · motif « '+e(motifDe(d,x)||"à préciser")+' »':"")+
      '</div></div><div class="val">'+num(valeurDe(d,x),2)+' '+u+'</div>'+
      '<div>'+bVisa(statutDe(d,x))+
      '<button class="mini'+(statutDe(d,x)==="validée"?" actif":"")+'" data-viser="'+e(cleG(x))+
      '">'+(statutDe(d,x)==="validée"?"visé":"viser")+'</button></div></div>';
  }).join("")+'</div>' +
  '<p class="muted" style="margin-top:8px">Le visa se donne ici, grandeur par grandeur : '+
  'rien n’est pré-visé dans ce fichier.</p>';
}

function rendreMetre(){
  var d = doss(), m = d.metre || {}, pages = m.pages || [], val = m.validation || {};
  var sousOnglets = [["plans","Plans",pages.length],["locaux","Locaux",(pages[0]||{}).locaux?pages.reduce(function(a,p){return a+p.locaux.length;},0):0],
    ["validation","Validation",val.total||0],["regard","Au regard de la DPGF",(m.comparaison||[]).length]];
  var courant = sous() || "plans";
  var barre = '<div class="sous-onglets">'+sousOnglets.map(function(x){
    return '<button class="so'+(x[0]===courant?' actif':'')+'" data-sous="'+x[0]+'">'+
      e(x[1])+'<b>'+x[2]+'</b></button>'; }).join("")+'</div>';
  var corps = "";

  if(courant==="plans"){
    if(!pages.length){ corps = carte("Plans annotés", "", vide("Aucun plan annoté dans ce dossier : le métré vient des relevés fournis.")); }
    else {
      var p = pages[Math.min(S.page, pages.length-1)];
      var choix = pages.length>1 ? '<div class="outils"><select id="sel-page">'+pages.map(function(x,i){
        return '<option value="'+i+'"'+(i===S.page?" selected":"")+'>'+e(x.plan)+' — page '+x.page+'</option>';
      }).join("")+'</select></div>' : "";
      var svg = p.locaux.map(function(l){
        if(!l.points || l.points.length<3) return "";
        var pts = l.points.map(function(pt){ return coord(pt[0])+","+coord(pt[1]); }).join(" ");
        var sel = (S.sel===l.id) ? ' stroke-width="3"' : "";
        var et = etatLocal(d,l,p);
        return '<polygon data-local="'+e(l.id)+'" points="'+pts+'" fill="'+couleur(et)+
          '" fill-opacity="0.10" stroke="'+couleur(et)+'" stroke-width="2"'+sel+'>'+
          '<title>'+e(l.nom)+' — '+num(l.surface,2)+' m² — '+e(et)+'</title></polygon>';
      }).join("") + (p.lineaires||[]).map(function(x){
        var pts = (x.points||[]).map(function(pt){ return coord(pt[0])+","+coord(pt[1]); }).join(" ");
        return '<polyline points="'+pts+'" fill="none" stroke="#7a4bbf" stroke-width="2" '+
          'stroke-dasharray="6 3"><title>'+e(x.nom)+'</title></polyline>';
      }).join("");
      var cadre = '<div class="plan-cadre"><img src="'+(p.image||"")+'" alt="'+e(p.plan)+
        ', page '+p.page+'"><svg viewBox="0 0 '+p.largeur+' '+p.hauteur+'" '+
        'preserveAspectRatio="none">'+svg+'</svg></div>'+
        '<div class="legende">'+
        ['validée','corrigée, à valider','à valider','à revalider'].map(function(s){
          return '<span><i class="pastille" style="background:'+couleur(s)+'"></i>'+e(s)+'</span>';
        }).join("")+
        '<span><i class="pastille" style="background:#7a4bbf"></i>linéaire relevé</span></div>';
      var sel = null;
      p.locaux.forEach(function(l){ if(l.id===S.sel) sel = l; });
      var detail = sel ? carte(sel.nom+" — "+sel.type,
        num(sel.surface,2)+' m² · hauteur '+num(sel.hauteur,2)+' m · '+
        "murs "+num(sel.murs_calc,2)+" m² · plafond "+num(sel.plafond_calc,2)+
        " m² · plinthes "+num(sel.plinthes_calc,2)+" ml · "+sel.ouvertures.length+" ouverture(s)",
        mesuresDuLocal(d, p, sel.id))
        : carte("Mesures d’un local",
          "Cliquez une pièce sur le plan (ou dans le tableau des locaux) : ses quatre grandeurs "+
          "s’affichent avec la valeur calculée, la valeur retenue et le visa.", vide("Aucune pièce sélectionnée."));
      var outilReleve = (atelier() && dossierServeur(d)) ?
        '<div class="outils" style="margin-bottom:10px"><a class="mini" target="_blank" '+
        'rel="noopener" href="'+e(apiUrl("/plans?dossier="+encodeURIComponent(d.cle)))+'">'+
        'Dessiner le relevé sur ce plan (atelier)</a>'+
        '<span class="muted" style="font-size:11.5px">Le tracé se fait sur le poste ; '+
        'les grandeurs reviennent ici après rechargement.</span></div>' : "";
      corps = carte("Plan annoté — page "+p.page, "Échelle "+
        (p.echelle?num(p.echelle,1)+" px/m":"non calibrée")+(p.echelle_source?" · "+e(p.echelle_source):""),
        outilReleve + choix + cadre) + detail;
    }
  } else if(courant==="locaux"){
    var tous = [];
    pages.forEach(function(p){ p.locaux.forEach(function(l){ tous.push({p:p,l:l}); }); });
    corps = carte("Locaux relevés",
      "Une ligne par pièce : surfaces, murs, plafond, plinthes et l’état de validation.",
      tableau([["Pièce"],["Type"],["Plan"],["Sol","n"],["Périm. ml","n"],["Murs m²","n"],
        ["Plafond m²","n"],["Plinthes ml","n"],["Ouv."],["État"]],
        tous.map(function(x){
          var l = x.l;
          return '<tr class="clic" data-plan="'+e(x.p.plan)+'" data-id="'+e(l.id)+'"><td><b>'+
            e(l.nom)+'</b></td><td>'+e(l.type)+'</td><td class="muted">p.'+x.p.page+'</td>'+
            '<td class="n">'+num(l.surface,2)+'</td><td class="n">'+num(l.perimetre,2)+'</td>'+
            '<td class="n">'+num(l.murs_calc,2)+'</td><td class="n">'+num(l.plafond_calc,2)+'</td>'+
            '<td class="n">'+num(l.plinthes_calc,2)+'</td><td class="n">'+l.ouvertures.length+'</td>'+
            '<td>'+bVisa(etatLocal(d,l,x.p))+'</td></tr>';
        }), {haut:true}));
  } else if(courant==="validation"){
    var g = m.grandeurs || [];
    var parStatut = function(s){ return g.filter(function(x){ return statutDe(d,x)===s; }).length; };
    var outils = '<div class="outils">'+
      filtreBouton("fVisa","tous","Toutes",g.length)+
      filtreBouton("fVisa","validée","Validées",parStatut("validée"))+
      filtreBouton("fVisa","à valider","À valider",parStatut("à valider"))+
      filtreBouton("fVisa","corrigée, à valider","Corrigées",parStatut("corrigée, à valider"))+
      filtreBouton("fVisa","à revalider","À revalider",parStatut("à revalider"))+
      '<input type="search" id="q-grandeurs" placeholder="filtrer un local, une grandeur, un motif…" value="'+e(S.qGrandeurs)+'">'+
      '</div>';
    var lignes = g.filter(function(x){
      return (S.fVisa==="tous") || statutDe(d,x)===S.fVisa;
    }).filter(function(x){ return contient(x, S.qGrandeurs); }).map(function(x){
      var st = statutDe(d,x), ec = ecartDe(d,x), u = e(x.unite==="m2"?"m²":x.unite);
      var motif = '<input class="pv-motif" type="text" data-motif="'+e(cleG(x))+
        '" placeholder="motif de l’écart (obligatoire)" value="'+e(motifDe(d,x))+'">';
      return '<tr><td><b>'+e(x.local)+'</b><div class="muted" style="font-size:11px">'+
        e(x.plan)+' · p.'+x.page+'</div></td><td>'+e(x.libelle)+'</td>'+
        '<td class="n muted">'+num(x.calculee,2)+'</td>'+
        '<td class="n"><input class="pv-valeur" type="text" inputmode="decimal" data-valeur="'+
          e(cleG(x))+'" value="'+e(saisie(valeurDe(d,x)))+'"></td>'+
        '<td>'+u+'</td>'+
        '<td class="n">'+(Math.abs(ec)>0.01?'<b style="color:'+(ec>0?"#8b1a1a":"#b3760a")+'">'+
          num(ec,2)+'</b>':"—")+'</td>'+
        '<td>'+(Math.abs(ec)>0.01?motif:'<span class="muted">—</span>')+'</td>'+
        '<td>'+bVisa(st)+'</td>'+
        '<td><button class="mini'+(st==="validée"?" actif":"")+'" data-viser="'+e(cleG(x))+
          '">'+(st==="validée"?"visé":"viser")+'</button>'+
          (dateDe(d,x)?'<div class="muted" style="font-size:11px">'+e(dateDe(d,x))+'</div>':'')+
        '</td></tr>';
    });
    var visees = parStatut("validée");
    var reste = g.length - visees;
    var kp = '<div class="grille kpis">'+
      kpi("Grandeurs validées", visees+" / "+g.length,
          num(g.length?visees/g.length*100:0,1)+" % du métré", visees===g.length?"ok":"attn")+
      kpi("Reste à valider", String(reste), "corrections et visas à faire",
          reste>0?"attn":"ok")+
      kpi("État", g.length ? (visees===g.length?"visé":"en cours") : "—",
          "le métré n’entre pas dans la DPGF : il est relu")+
      '</div>';
    var gestes = '<div class="outils" style="margin-bottom:10px">'+
      '<button class="mini" data-export="1">Télécharger mes corrections (CSV)</button>'+
      '<button class="mini" data-reset-metre="1">Revenir au relevé calculé</button>'+
      '<span class="muted" style="font-size:11.5px">Vos corrections et vos visas restent dans '+
      'ce navigateur ; l’export CSV les emporte dans le dossier.</span></div>';
    var retour = S.message ? '<div class="bandeau attn" style="margin-bottom:10px">'+e(S.message)+'</div>':"";
    corps = carte("Métré soumis à validation",
      "Chaque grandeur est modifiable et visée séparément. La valeur calculée reste affichée "+
      "à côté de la valeur retenue : la trace du relevé n’est jamais écrasée. Une correction "+
      "sans motif ne peut pas être visée (C36) ; changer une valeur périme le visa (C37).",
      kp + retour + gestes + outils + tableau([["Local"],["Grandeur"],["Calculé","n"],
        ["Retenu","n"],["U."],["Écart","n"],["Motif"],["État"],["Visa"]], lignes, {haut:true}) +
      '<p class="muted" style="margin-top:10px">Aucune grandeur n’est pré-visée : le fichier '+
      'livre les 36 grandeurs « à valider », et c’est votre geste qui crée le visa.</p>');
  } else {
    var c = m.comparaison || [], r = d.regard || {};
    var lignesC = c.map(function(x){
      return '<tr><td class="mono">'+e(x.lot)+'</td><td>'+e(x.unite==="m2"?"m²":x.unite)+'</td>'+
        '<td class="n">'+(x.dpgf?num(x.dpgf,2):"—")+'</td>'+
        '<td class="n">'+(x.releve?num(x.releve,2):"—")+'</td>'+
        '<td class="n">'+(x.ecart_pct===null?"—":pct(x.ecart_pct))+'</td>'+
        '<td>'+'<span class="badge '+(x.statut==="concordant"?"b-ok":(x.statut==="écart à examiner"?"b-bloquant":
          (x.statut==="lot hors périmètre DPGF"?"b-neutre":"b-attn")))+'">'+e(x.statut)+'</span></td></tr>';
    });
    corps = carte("Au regard de la DPGF — comparaison, jamais report",
      "Le métré relevé est mis en regard des quantités du dossier, lot par lot. Rien n’est "+
      "reporté automatiquement : un écart se discute, il ne se corrige pas dans le dos du maître d’œuvre.",
      '<div class="bandeau">'+ (r.comparables||0)+' couple(s) lot/unité comparable(s) · '+
      (r.concordantes||0)+' concordant(s) · <b>'+(r.signalees||0)+' écart(s) > '+
      num(r.seuil||15,0)+' %</b> · '+(r.hors_perimetre||0)+' lot(s) hors périmètre · '+
      (r.sans_releve||0)+' lot(s) sans relevé</div>'+
      tableau([["Lot"],["Unité"],["Quantité DPGF","n"],["Quantité relevée","n"],["Écart","n"],
        ["Lecture"]], lignesC, {haut:true}) +
      '<p class="muted" style="margin-top:10px">La comparaison se fait sur les totaux par lot : '+
      'apparier une ligne de DPGF et un local serait une supposition.</p>');
  }
  return '<div class="entete"><div><h2>4. Métré</h2>'+
    '<p class="nt">Les plans, les pièces relevées, les grandeurs calculées puis visées, et ce '+
    'que la DPGF dit en regard. Aucune quantité de la DPGF n’est modifiée par cet écran.</p>'+
    '</div></div>'+ barre + corps;
}

/* ------------------------------------------------------------------ 5. chiffrage */
function totauxParLot(d){
  var par = {};
  d.dpgf.forEach(function(x){
    var k = x.lot || "99";
    if(!par[k]) par[k] = {lot:k, montant:0, lignes:0, aValider:0};
    par[k].montant += (x.montant||0);
    par[k].lignes += 1;
    if(x.statut!=="chiffre") par[k].aValider += 1;
  });
  return Object.keys(par).sort().map(function(k){ return par[k]; });
}

function rendreChiffrage(){
  var d = doss();
  var sousOnglets = [["synthese","Synthèse"],["dpgf","DPGF chiffrée",d.dpgf.length],
    ["valider","À valider",d.dpgf.filter(function(x){return x.statut!=="chiffre";}).length+
      ((d.metre&&d.metre.manquants)?d.metre.manquants.length:0)],
    ["hypotheses","Hypothèses"]];
  var courant = sous() || "synthese";
  var barre = '<div class="sous-onglets">'+sousOnglets.map(function(x){
    return '<button class="so'+(x[0]===courant?' actif':'')+'" data-sous="'+x[0]+'">'+
      e(x[1])+(x[2]!==undefined?'<b>'+x[2]+'</b>':'')+'</button>'; }).join("")+'</div>';
  var corps = "";
  if(courant==="synthese"){
    var lots = totauxParLot(d);
    var total = d.total_ht || lots.reduce(function(a,x){ return a+x.montant; },0);
    var nom = (d.nomenclature||{}).nomenclature || {};
    corps = '<div class="grille kpis">'+
      kpi("Total HT", eur(total), "hors taxes, avant options", "ok")+
      kpi("Ratio", d.prix_m2?eur(d.prix_m2,0)+" / m²":"—",
          (d.metre&&d.metre.synthese&&d.metre.synthese.surface_totale)?
          num(d.metre.synthese.surface_totale,2)+" m² relevés":"surface non relevée")+
      kpi("Lignes chiffrées", d.nb_chiffrees+" / "+d.nb_ouvrages,
          d.nb_non_chiffrees?d.nb_non_chiffrees+" sans prix":"toutes chiffrées",
          d.nb_non_chiffrees?"attn":"ok")+
      kpi("Incertitude", "±"+num(d.incertitude_pct,0)+" %",
          "fourchette de phase, à réduire par les prix")+
      '</div>'+
      carte("Totaux par lot", "Le poids de chaque lot dans la réponse — "+
        (d.nomenclature&&d.nomenclature.applique ? "nomenclature 18 lots appliquée" : "découpage du dossier"),
        tableau([["Lot"],["Libellé"],["Lignes","n"],["Montant HT","n"],["Part","n"],["À valider","n"]],
          lots.map(function(x){
            return '<tr><td class="mono">'+e(x.lot)+'</td><td>'+e(nom[x.lot]||"—")+'</td>'+
              '<td class="n">'+x.lignes+'</td><td class="n"><b>'+eur(x.montant)+'</b></td>'+
              '<td class="n">'+(total?pct(100*x.montant/total):"—")+'</td>'+
              '<td class="n">'+(x.aValider?'<span class="badge b-attn">'+x.aValider+'</span>':"—")+'</td></tr>';
          })));
  } else if(courant==="dpgf"){
    var parStatut = function(s){ return d.dpgf.filter(function(x){ return x.statut===s; }).length; };
    var outils = '<div class="outils">'+
      filtreBouton("fPrix","tous","Toutes",d.dpgf.length)+
      filtreBouton("fPrix","chiffre","Chiffrées",parStatut("chiffre"))+
      filtreBouton("fPrix","chiffre_a_verifier","À vérifier",parStatut("chiffre_a_verifier"))+
      filtreBouton("fPrix","a_valider","À valider",parStatut("a_valider"))+
      '<input type="search" id="q-dpgf" placeholder="filtrer une désignation, un lot, une référence…" value="'+e(S.qDpgf)+'">'+
      '</div>';
    var lignes = d.dpgf.filter(function(x){
      return (S.fPrix==="tous"||x.statut===S.fPrix) && contient(x, S.qDpgf); }).map(function(x){
      var cls = x.statut==="a_valider" ? ' class="manquant"' : "";
      return '<tr'+cls+'><td class="mono">'+e(x.lot)+'</td><td class="mono">'+e(x.ref)+'</td>'+
        '<td>'+e(x.designation)+'</td><td>'+e(x.unite)+'</td>'+
        '<td class="n">'+(x.quantite===null?"—":num(x.quantite,2))+'</td>'+
        '<td class="n">'+(x.pu===null?"—":eur(x.pu))+'</td>'+
        '<td class="n">'+(x.montant===null?"—":eur(x.montant))+'</td>'+
        '<td>'+bPrix(x.statut)+'</td>'+
        '<td class="muted">'+e(x.source||"—")+'</td></tr>';
    });
    corps = carte("DPGF chiffrée",
      "Chaque ligne porte sa quantité, son prix unitaire, son montant, son statut et "+
      "la source du prix. Une ligne sans prix reste « à valider » : elle n’est jamais estimée.",
      outils + tableau([["Lot"],["Réf."],["Désignation"],["U."],["Qté","n"],["PU HT","n"],
        ["Montant HT","n"],["Statut"],["Source du prix"]], lignes, {haut:true}) +
      '<div class="bandeau" style="margin:12px 0 0"><b>Total HT : '+eur(d.total_ht)+'</b>'+
      '<span>'+d.nb_chiffrees+' ligne(s) chiffrée(s) sur '+d.nb_ouvrages+
      (d.nb_non_chiffrees?', '+d.nb_non_chiffrees+' sans prix':'')+'</span></div>');
  } else if(courant==="valider"){
    var aValider = d.dpgf.filter(function(x){ return x.statut!=="chiffre"; });
    var manquants = (d.metre&&d.metre.manquants)||[];
    corps = carte("Lignes de DPGF sans prix",
      "Ces lignes existent dans le dossier mais aucune source de prix ne les couvre. "+
      "Elles sortent en « à valider » : c’est la liste à envoyer au maître d’œuvre ou à chiffrer à la main.",
      aValider.length ? tableau([["Lot"],["Réf."],["Désignation"],["U."],["Qté","n"],["Statut"]],
        aValider.map(function(x){
          return '<tr class="manquant"><td class="mono">'+e(x.lot)+'</td>'+
            '<td class="mono">'+e(x.ref)+'</td><td>'+e(x.designation)+'</td><td>'+e(x.unite)+'</td>'+
            '<td class="n">'+(x.quantite===null?"—":num(x.quantite,2))+'</td>'+
            '<td>'+bPrix(x.statut)+'</td></tr>';
        }), {haut:true}) : vide("Toutes les lignes sont chiffrées."))+
      carte("Besoins déduits du métré qui ne sont pas couverts",
        "Le plan montre un besoin, mais aucun équipement n’a été relevé : à lever avant remise.",
        manquants.length ? tableau([["Local"],["Lot"],["Besoin"],["Quantité","n"],["U."],["Règle"]],
          manquants.map(function(x){
            return '<tr><td><b>'+e(x.local)+'</b></td><td class="mono">'+e(x.lot)+'</td>'+
              '<td>'+e(x.besoin)+'</td><td class="n">'+num(x.quantite,2)+'</td>'+
              '<td>'+e(x.unite)+'</td><td class="muted">'+e(x.regle||"")+'</td></tr>';
          })) : vide("Tous les besoins déduits du métré sont couverts par le relevé."));
  } else {
    var sources = {};
    d.dpgf.forEach(function(x){ if(x.pu!==null){ sources[x.source||"—"] = (sources[x.source||"—"]||0)+1; } });
    var ech = d.echeancier || {};
    var lignesS = Object.keys(sources).sort().map(function(k){
      return '<tr><td>'+e(k)+'</td><td class="n">'+sources[k]+'</td></tr>'; });
    corps = carte("Hypothèses et limites du chiffrage",
      "Ce que le chiffrage suppose — écrit noir sur blanc, pour que le prix soit défendable.",
      '<div class="tableau"><table><thead><tr><th>Hypothèse</th><th>Valeur</th></tr></thead><tbody>'+
      '<tr><td>Lecture du CCTP</td><td>'+e(d.provider||"—")+'</td></tr>'+
      '<tr><td>Découpage en lots</td><td>'+e(((d.nomenclature||{}).motif)||"—")+'</td></tr>'+
      '<tr><td>Incertitude de phase</td><td>±'+num(d.incertitude_pct,0)+' %</td></tr>'+
      '<tr><td>Ratio de contrôle</td><td>'+(d.prix_m2?eur(d.prix_m2,0)+" / m²":"—")+'</td></tr>'+
      '<tr><td>Origine des prix</td><td>'+e(Object.keys(sources).join(" · ")||"—")+'</td></tr>'+
      '<tr><td>Échéancier</td><td>'+e(ech.source||"—")+'</td></tr>'+
      '<tr><td>Seuil de lecture du regard</td><td>'+num((d.regard||{}).seuil||15,0)+' % d’écart avec la DPGF</td></tr>'+
      '<tr><td>Ce qui n’est pas fait</td><td>Pas de prix de vente, pas de frais de chantier '+
      'inventés, pas de quantité estimée sans relevé</td></tr>'+
      '</tbody></table></div>'+
      (ech.note?'<p class="muted" style="margin-top:10px">'+e(ech.note)+'</p>':'')+
      (lignesS.length?tableau([["Source de prix utilisée"],["Lignes","n"]], lignesS):""));
  }
  return '<div class="entete"><div><h2>5. Chiffrage</h2>'+
    '<p class="nt">La DPGF chiffrée, lot par lot, avec la source de chaque prix et la liste '+
    'explicite de ce qui reste à valider.</p></div></div>'+ barre + corps;
}

/* ------------------------------------------------------------------ 6. variantes */
function rendreVariantes(){
  var d = doss(), v = d.variantes_detail || [];
  if(!v.length){
    return '<div class="entete"><div><h2>6. Variantes</h2>'+
      '<p class="nt">Aucune variante n’a été demandée ni déposée dans ce dossier.</p></div></div>'+
      carte("Variantes", "Pour en étudier une, déposez un `variantes.csv` "+
        "(code;libelle;description;ligne;designation;unite;quantite;prix_unitaire).",
        vide("Aucune variante à présenter pour ce dossier."));
  }
  var cartes = v.map(function(x){
    var lignes = (x.lignes||[]).map(function(l){
      var cls = l.nature==="ajoutee"?" class=\"ajout\"":"";
      return '<tr'+cls+'><td class="mono">'+e(l.ref||"")+'</td>'+
        '<td>'+e(l.designation||"")+(l.commentaire?'<div class="muted" style="font-size:11px">'+
          e(l.commentaire)+'</div>':'')+'</td>'+
        '<td class="n">'+(l.quantite===undefined||l.quantite===null?"—":num(l.quantite,2))+'</td>'+
        '<td class="n">'+(l.pu_base===undefined||l.pu_base===null?"—":eur(l.pu_base))+'</td>'+
        '<td class="n">'+(l.pu_variante===undefined||l.pu_variante===null?"—":eur(l.pu_variante))+'</td>'+
        '<td class="n">'+(l.montant_base===undefined||l.montant_base===null?"—":eur(l.montant_base))+'</td>'+
        '<td class="n"><b>'+(l.montant_variante===undefined||l.montant_variante===null?"—":
          eur(l.montant_variante))+'</b></td>'+
        '<td class="n">'+(l.ecart===undefined||l.ecart===null?"—":eur(l.ecart))+'</td>'+
        '<td>'+bDiff(l.nature||"conforme")+'</td></tr>';
    });
    return carte(x.libelle||x.code,
      e(x.description||"")+' — <b style="color:var(--bleu)">'+eur(x.total_ht)+
      '</b> soit '+eur(x.ecart_ht)+' ('+pct(x.ecart_pct)+') par rapport à la réponse de base.',
      lignes.length?tableau([["Réf."],["Désignation"],["Qté","n"],["PU base","n"],
        ["PU variante","n"],["Montant base","n"],["Montant variante","n"],["Écart €","n"],
        ["Nature"]], lignes, {haut:true}):vide("Aucune ligne modifiée."));
  });
  return '<div class="entete"><div><h2>6. Variantes</h2>'+
    '<p class="nt">Ce que change une réponse en variante, ligne à ligne, avec l’écart '+
    'chiffré. Une variante n’est jamais mélangée à l’offre de base.</p></div></div>'+
    '<div class="grille kpis">'+
    kpi("Réponse de base", eur(d.total_ht), "offre de référence", "ok")+
    v.map(function(x){ return kpi((x.code||"")+" — variante", eur(x.total_ht),
      "écart "+eur(x.ecart_ht)+" ("+pct(x.ecart_pct)+")", x.ecart_ht>0?"attn":""); }).join("")+
    '</div>' + cartes.join("");
}

/* ------------------------------------------------------------------ 7. offres et planning */
function rendreOffres(){
  var d = doss(), offres = d.offres || [], ech = d.echeancier || {};
  var courant = sous() || "offres";
  var barre = '<div class="sous-onglets">'+
    '<button class="so'+(courant==="offres"?' actif':'')+'" data-sous="offres">Offres reçues<b>'+
    offres.length+'</b></button>'+
    '<button class="so'+(courant==="planning"?' actif':'')+'" data-sous="planning">Échéancier'+
    (ech.mois?'<b>'+ech.duree_mois+' mois</b>':'')+'</button></div>';
  var corps = "";
  if(courant==="offres"){
    if(!offres.length){ corps = carte("Offres reçues", "", vide("Aucune offre n’a été déposée pour ce dossier.")); }
    else {
      var lignes = offres.map(function(o, i){
        var cls = (S.offre===i) ? ' class="sel"' : "";
        return '<tr class="clic" data-offre="'+i+'"'+cls+'><td class="n"><b>'+o.rang+'</b></td>'+
          '<td><b>'+e(o.entreprise)+'</b><div class="muted" style="font-size:11px">'+e(o.fichier)+'</div></td>'+
          '<td class="n"><b>'+eur(o.total_ht)+'</b></td>'+
          '<td class="n">'+eur(o.ecart_ht)+'<div class="muted" style="font-size:11px">'+pct(o.ecart_pct)+'</div></td>'+
          '<td>'+bVerdict(o.verdict)+'</td>'+
          '<td class="n">'+o.nb_concordantes+' / '+o.nb_aberrantes+' / '+o.nb_absentes+'</td>'+
          '<td class="muted">'+e(o.commentaire||"")+'</td></tr>';
      });
      var sel = offres[S.offre] || offres[0];
      var detail = (sel.lignes||[]).length ? tableau([["Réf."],["Désignation"],["U."],
        ["PU agent","n"],["PU offre","n"],["Écart","n"],["Nature"],["Lecture"]],
        sel.lignes.map(function(l){
          var cls = l.nature==="absente"?' class="manquant"':(l.nature==="prix_aberrant"?' class="modifie"':"");
          return '<tr'+cls+'><td class="mono">'+e(l.ref)+'</td><td>'+e(l.designation)+'</td>'+
            '<td>'+e(l.unite)+'</td>'+
            '<td class="n">'+(l.pu_agent===null?"—":eur(l.pu_agent))+'</td>'+
            '<td class="n">'+(l.pu_offre===null?"—":eur(l.pu_offre))+'</td>'+
            '<td class="n">'+(l.ecart_pct===null?"—":pct(l.ecart_pct))+'</td>'+
            '<td>'+bOffre(l.nature)+'</td><td class="muted">'+e(l.commentaire||"")+'</td></tr>';
        })) : vide("Aucune anomalie de prix sur cette offre.");
      corps = carte("Comparaison des offres reçues",
        "Cliquez une offre pour voir ses écarts ligne à ligne. Les lignes absentes sont des "+
        "oublis présumés ; un prix aberrant s’écarte de plus de 30 % du prix de référence.",
        tableau([["Rang","n"],["Entreprise"],["Total HT","n"],["Écart / agent","n"],["Verdict"],
          ["Conc. / aber. / abs.","n"],["Commentaire"]], lignes) +
        '<h3 style="margin:18px 0 8px;font-size:12.5px;color:var(--bleu)">Détail — '+
        e(sel.entreprise)+'</h3>' + detail);
    }
  } else {
    if(!ech.mois || !ech.mois.length){ corps = carte("Échéancier prévisionnel", "",
      vide("Aucun montant chiffré : la répartition dans le temps n’a pas de sens.")); }
    else {
      var maxi = Math.max.apply(null, ech.mois.map(function(m){ return m.montant; }));
      var barres = ech.mois.map(function(m){
        var h = maxi?Math.max(2, Math.round(100*m.montant/maxi)):2;
        var pic = ech.mois_pic && ech.mois_pic.mois===m.mois;
        return '<div class="barre'+(pic?' pic':'')+'" style="height:'+h+'%" '+
          'title="Mois '+m.mois+' — '+eur(m.montant)+'">'+
          (m.mois%2===1||ech.mois.length<14?'<span>'+m.mois+'</span>':'')+'</div>';
      }).join("");
      var lots = (ech.lots||[]).map(function(l){
        return '<tr><td class="mono">'+e(l.lot)+'</td><td>'+e(l.libelle)+'</td>'+
          '<td class="n">'+eur(l.montant)+'</td>'+
          '<td class="n">'+l.mois_debut+'</td>'+
          '<td class="n">'+l.duree_mois+'</td>'+
          '<td>'+(l.origine==="planning"?'<span class="badge b-ok">planning du dossier</span>'
            :'<span class="badge b-attn">hypothèse</span>')+'</td></tr>';
      });
      corps = '<div class="grille kpis">'+
        kpi("Durée", ech.duree_mois+" mois", e(ech.source||""), "ok")+
        kpi("Mois de pointe", "M"+(ech.mois_pic?ech.mois_pic.mois:"—"),
            ech.mois_pic?eur(ech.mois_pic.montant):"—")+
        kpi("80 % dépensés", "M"+(ech.mois_80?ech.mois_80.mois:"—"),
            ech.mois_80?pct(ech.mois_80.cumul_pct):"—")+
        kpi("Montant étalé", eur(ech.total_ht), "total HT réparti")+
        '</div>'+
        carte("Dépense mensuelle prévisionnelle", "Chaque barre est un mois de la réponse ; "+
          "le mois de pointe est en ambre.", '<div class="courbe">'+barres+'</div>'+
          '<div class="axe"><span>M1</span><span>M'+Math.round(ech.duree_mois/2)+'</span>'+
          '<span>M'+ech.duree_mois+'</span></div>')+
        carte("Répartition par lot", e(ech.note||""),
          tableau([["Lot"],["Libellé"],["Montant HT","n"],["Début","n"],["Durée","n"],["Origine"]],
            lots));
    }
  }
  return '<div class="entete"><div><h2>7. Offres et planning</h2>'+
    '<p class="nt">Les offres reçues comparées à la réponse de l’agent, et la dépense '+
    'étalée dans le temps.</p></div></div>' + barre + corps;
}

/* ------------------------------------------------------------------ 8. documents */
function rendreDocuments(){
  var d = doss();
  var courant = sous() || "livrables";
  var barre = '<div class="sous-onglets">'+
    '<button class="so'+(courant==="livrables"?' actif':'')+'" data-sous="livrables">Livrables<b>'+
    d.livrables.length+'</b></button>'+
    '<button class="so'+(courant==="glossaire"?' actif':'')+'" data-sous="glossaire">Glossaire<b>'+
    D.glossaire.length+'</b></button>'+
    '<button class="so'+(courant==="guide"?' actif':'')+'" data-sous="guide">Guide et contrôles<b>'+
    D.catalogue.length+'</b></button></div>';
  var corps = "";
  if(courant==="livrables"){
    var types = {};
    d.livrables.forEach(function(x){ types[x.type] = (types[x.type]||0)+1; });
    var outils = '<div class="outils">'+filtreBouton("fType","tous","Tous",d.livrables.length)+
      Object.keys(types).sort().map(function(t){ return filtreBouton("fType",t,t.toUpperCase(),types[t]); }).join("")+
      '<input type="search" id="q-docs" placeholder="filtrer un livrable…" value="'+e(S.qDocs)+'"></div>';
    var liste = d.livrables.filter(function(x){
      return (S.fType==="tous"||x.type===S.fType) && contient(x, S.qDocs); }).map(function(x){
      var lien = urlLivrable(d, x.nom);
      return '<div class="doc"><div><div class="nom">'+
        (lien?'<a href="'+e(lien)+'" target="_blank" rel="noopener">'+e(x.nom)+'</a>':e(x.nom))+
        '</div><div class="role">'+e(x.role)+'</div></div>'+
        '<div class="taille">'+taille(x.octets)+'</div></div>';
    });
    corps = carte("Livrables produits — "+e(d.libelle||d.cle),
      "Tous ces fichiers sont écrits dans " + e(d.racine || ("out/"+d.cle)) +
      " : ils se recoupent — le classeur porte les formules, les CSV portent les valeurs."+
      (atelier() && dossierServeur(d) ? " Chaque nom ouvre le fichier du poste." : ""),
      outils + (liste.length?liste.join(""):vide("Aucun livrable ne correspond à ce filtre.")));
  } else if(courant==="glossaire"){
    var outilsG = '<div class="outils"><input type="search" id="q-gloss" '+
      'placeholder="chercher un terme, un sigle…" value="'+e(S.qGloss)+'"></div>';
    var termes = D.glossaire.filter(function(x){ return contient(x, S.qGloss); });
    corps = carte("Glossaire", "Les mots du métier, expliqués pour quelqu’un qui n’est pas du "+
      "métier — chaque sigle du rapport est défini ici.",
      outilsG + (termes.length?'<div class="glossaire">'+termes.map(function(x){
        return '<div class="terme"><b>'+e(x.terme)+'</b><i>'+e(x.sigle||"")+'</i>'+
          '<p>'+e(x.definition)+'</p></div>';
      }).join("")+'</div>' : vide("Aucun terme ne correspond.")));
  } else {
    var etapes = D.etapes.map(function(x){
      return '<tr><td class="mono">'+e(x.numero)+'</td><td><b>'+e(x.libelle)+'</b></td>'+
        '<td class="muted">'+e(x.resume)+'</td></tr>'; }).join("");
    var cat = D.catalogue.map(function(x){
      return '<tr><td class="mono"><b>'+e(x.code)+'</b></td><td>'+e(x.intitule)+'</td>'+
        '<td class="muted">'+e(x.detecte)+'</td><td>'+bGrav(x.gravite)+'</td></tr>'; }).join("");
    corps = carte("Comment s’en servir",
      "Cette page ne demande ni serveur ni connexion : elle s’ouvre par double-clic, et tout "+
      "ce qu’elle affiche vient du dossier.",
      '<ul class="muted" style="margin:0;padding:0 0 0 18px;font-size:12.5px;line-height:1.75">'+
      '<li><b>Choisir son dossier</b> en haut de page : chaque dossier a son chiffrage, ses '+
      'constats et son métré.</li>'+
      '<li><b>Suivre les huit étapes</b> dans l’ordre du rail, ou avec les touches <b>1</b> à '+
      '<b>8</b> : chaque étape dit ce qu’il faut faire avant de remettre un prix.</li>'+
      '<li><b>Métrer</b> à l’étape 4 : cliquez une pièce du plan, ses quatre grandeurs '+
      's’affichent ; corrigez une valeur, écrivez le motif de l’écart, puis <b>visez</b> '+
      'grandeur par grandeur.</li>'+
      '<li><b>Emporter ses gestes</b> : le bouton <i>Télécharger mes corrections (CSV)</i> '+
      'sort un fichier avec vos valeurs, vos motifs et vos visas, à joindre au dossier.</li>'+
      '<li><b>Rien n’est pré-visé</b> : les 36 grandeurs sont livrées « à valider » ; c’est '+
      'votre geste qui crée le visa, et changer une valeur le périme (C37).</li>'+
      '<li>Vos corrections restent dans <b>ce navigateur</b> (stockage local) : elles ne '+
      'modifient ni la DPGF, ni les montants — le métré reste <b>au regard</b>.</li>'+
      '</ul>')+
      carte("Les huit étapes d’une réponse à un DCE",
      "Chaque onglet correspond à un moment du travail ; aucun ne saute une vérification.",
      '<div class="tableau"><table><thead><tr><th>#</th><th>Étape</th><th>Ce qu’on y fait</th>'+
      '</tr></thead><tbody>'+etapes+'</tbody></table></div>')+
      carte("Les "+D.catalogue.length+" contrôles que l’agent exécute",
        "Chaque point du rapport porte l’un de ces codes : ce qui a été vérifié est explicite, "+
        "et ce qui ne l’a pas été aussi.",
        '<div class="tableau haut"><table><thead><tr><th>Code</th><th>Contrôle</th>'+
        '<th>Ce qu’il détecte</th><th>Gravité</th></tr></thead><tbody>'+cat+'</tbody></table></div>')+
      carte("Limites assumées",
        "Mieux vaut une limite écrite qu’une promesse floue.",
        '<ul class="muted" style="margin:0;padding-left:18px;font-size:12.5px;line-height:1.7">'+
        '<li>L’agent ne fixe jamais le prix de vente : il produit un chiffrage à valider.</li>'+
        '<li>Aucune quantité n’est estimée sans relevé : elle sort « à valider ».</li>'+
        '<li>Pas de conformité réglementaire, pas de calcul de frais de chantier inventés.</li>'+
        '<li>La lecture du CCTP est heuristique hors ligne : à recouper avec les pièces écrites.</li>'+
        '<li>Le métré relevé n’entre jamais dans la DPGF : il est mis au regard.</li>'+
        '</ul>');
  }
  return '<div class="entete"><div><h2>8. Documents</h2>'+
    '<p class="nt">Les livrables, le vocabulaire et les contrôles : de quoi remettre la réponse '+
    'sans avoir à expliquer l’outil.</p></div></div>' + barre + corps;
}


function urlLivrable(d, nom){
  if(!atelier() || !dossierServeur(d)) return "";
  if(d.cle.indexOf("job:")===0){
    return apiUrl("/jobs/" + d.cle.slice(4) + "/f/" + encodeURIComponent(nom));
  }
  return apiUrl("/livrable?dossier=" + encodeURIComponent(d.cle) +
                "&nom=" + encodeURIComponent(nom));
}

/* ================================================================== atelier local
   La page est autonome pour la lecture. Pour travailler sur SES dossiers, elle pilote
   l'agent installé sur le poste (service local, même dépôt). Rien n'est envoyé au-dehors :
   le service écoute sur la machine de l'utilisateur.                                  */
function apiBase(){
  try{
    var b = localStorage.getItem("plateforme-api");
    if(b) return b.replace(/\/+$/,"");
  }catch(err){}
  if(location.protocol==="http:"||location.protocol==="https:") return "";  /* même origine */
  return "http://127.0.0.1:8000";
}
function apiUrl(p){ return apiBase() + p; }
function atelier(){ return S.api.etat==="connecte"; }
function dossierServeur(d){ return d && (d.source==="depot" || d.source==="localServeur"); }

function detecterAtelier(explicite){
  S.api.etat = "recherche";
  dessinerAtelier();
  var base = apiBase(), ctrl = null, minuteur = null;
  try{ ctrl = new AbortController(); }catch(err){ ctrl = null; }
  var options = {cache:"no-store"};
  if(ctrl){
    options.signal = ctrl.signal;
    minuteur = setTimeout(function(){ try{ ctrl.abort(); }catch(err){} }, 4000);
  }
  fetch(base + "/api/dossiers", options).then(function(r){
    if(!r.ok) throw new Error("HTTP " + r.status);
    return r.json();
  }).then(function(d){
    if(minuteur) clearTimeout(minuteur);
    S.api.etat = "connecte";
    S.api.version = d.version || "";
    S.api.racine = d.racine || "";
    S.api.dossiers = d.dossiers || [];
    S.api.message = "";
    var connus = {};
    S.api.dossiers.forEach(function(x){ connus[x.cle] = x; });
    D.dossiers.forEach(function(dd){
      if(connus[dd.cle]) dd.source = dd.source==="depot" ? "depot" : "localServeur";
    });
    dessinerAtelier(); rendre();
  }).catch(function(err){
    if(minuteur) clearTimeout(minuteur);
    S.api.etat = "absent";
    S.api.dossiers = [];
    if(explicite) S.api.message = "Aucun agent joint sur " + (base || location.origin) +
      " — lancez le service, puis réessayez.";
    dessinerAtelier(); rendre();
  });
}

function dessinerAtelier(){
  var zone = document.getElementById("atelier");
  if(!zone) return;
  var etat = S.api.etat, texte = "", classe = "b-neutre";
  if(etat==="connecte"){
    texte = "Atelier connecté — agent v" + e(S.api.version) + " · " +
      S.api.dossiers.length + " dossier(s) sur le poste";
    classe = "b-ok";
  } else if(etat==="recherche"){
    texte = "Recherche de l’agent local…"; classe = "b-attn";
  } else if(etat==="absent"){
    texte = "Lecture seule — agent local non joint"; classe = "b-neutre";
  } else {
    texte = "Lecture seule — page ouverte seule"; classe = "b-neutre";
  }
  zone.innerHTML = '<span class="badge '+classe+'">'+texte+'</span>' +
    '<button class="mini" data-atelier="rafraichir">Rafraîchir les dossiers</button>' +
    '<button class="mini" data-atelier="depot">Déposer un DCE</button>' +
    (etat==="connecte" && S.api.racine ?
      '<span class="chemin">'+e(S.api.racine)+'</span>' : "");
}

function cadreAtelier(){
  var dossiers = S.api.dossiers || [];
  var lignes = dossiers.map(function(x){
    var deja = D.dossiers.filter(function(dd){ return dd.cle===x.cle; }).length>0;
    return '<div class="depot-ligne">'+
      '<div><b>'+e(x.libelle)+'</b><div class="muted" style="font-size:11px">'+
      e(x.cle)+' · '+(x.source==="depot"?"dossier déposé":
        (x.source==="demo"?"dossier de démonstration":"dossier du poste"))+
      (x.plans?" · "+x.plans+" plan(s) annoté(s)":" · aucun plan annoté")+'</div></div>'+
      '<button class="mini'+(deja?"":" actif")+'" data-ouvrir="'+e(x.cle)+'">'+
      (deja?"ouvert":"ouvrir")+'</button></div>';
  }).join("");
  var connexion = atelier() ?
    '<div class="bandeau ok" style="margin-bottom:10px">Agent local joint ('+
      e(apiBase()||location.origin)+'). Les boutons ci-dessous agissent sur le poste : '+
      'les livrables sont écrits dans le dossier du projet.</div>' :
    '<div class="bandeau attn" style="margin-bottom:10px">Aucun agent joint : la page affiche '+
      'les dossiers embarqués et vous pouvez viser en local (export CSV). Pour travailler sur '+
      'vos dossiers, lancez sur le poste : <span class="mono">'+
      'PYTHONPATH=src python3 -m agent_chiffrage.server --port 8000</span> '+
      'puis ouvrez <span class="mono">http://127.0.0.1:8000/plateforme</span>. '+
      (S.api.message?'<br><b>'+e(S.api.message)+'</b>':"")+'</div>';
  var chargement = S.api.chargement ?
    '<div class="bandeau"><b>Ouverture de '+e(S.api.chargement)+'</b><span>le poste lit les '+
    'pièces, mesure et chiffre — quelques secondes.</span></div>' : "";
  var depot = '<div class="depot">'+
    '<div class="depot-titre">Déposer un DCE et le chiffrer</div>'+
    '<div class="depot-aide muted">Choisissez le dossier du DCE : CCTP (.md, .txt, .pdf), '+
    'DPGF (.csv, .xlsx), bibliothèque de prix (.csv), quantitatif de plans (.csv), plans '+
    '(.pdf), variantes. Le service range, lit, chiffre et écrit les livrables.</div>'+
    '<div class="outils" style="margin:10px 0">'+
      '<label class="champ">Le dossier complet<input type="file" id="f-depot-dossier" '+
        'webkitdirectory directory multiple></label>'+
      '<label class="champ">ou des fichiers<input type="file" id="f-depot-fichiers" multiple>'+
      '</label>'+
    '</div>'+
    '<div class="outils" style="margin-bottom:10px">'+
      '<input type="text" id="e-depot" placeholder="étiquette du dossier (facultatif)">'+
      '<select id="p-depot"><option value="DCE">phase DCE</option>'+
      '<option value="APD">phase APD</option><option value="APS">phase APS</option></select>'+
      '<button class="mini actif" data-atelier="envoyer">Chiffrer ce dossier</button>'+
    '</div>'+
    (S.api.job ? '<div class="bandeau" style="margin-bottom:10px">Travail '+e(S.api.job.id)+
      ' — '+e(S.api.job.etape||"en attente")+' ('+(S.api.job.avancement||0)+' %) '+
      e(S.api.job.message||"")+'</div>' : "")+
    (S.api.erreur ? '<div class="bandeau attn">'+e(S.api.erreur)+'</div>' : "")+
    '</div>';
  return carte("Poste de travail",
    "La page lit les fichiers du poste et pilote l’agent installé : aucun envoi vers "+
    "l’extérieur, tout reste dans le dossier du projet.",
    connexion + chargement + (lignes ? '<div class="depot-liste">'+lignes+'</div>' : 
      (atelier()?'<p class="muted">Aucun dossier sur le poste : déposez un DCE ci-dessous.</p>':""))+
    depot);
}

function dessinerDossiers(){
  var html = "";
  D.dossiers.forEach(function(d, i){
    var marque = dossierServeur(d) ? '<span class="past" title="dossier du poste">⌂</span>' : "";
    html += '<button class="dossier'+(i===S.i?' actif':'')+'" data-dossier="'+i+'">'+
      '<b>'+e(d.libelle)+'</b><span>'+e(d.code||"")+" · "+eur(d.total_ht,0)+marque+'</span></button>';
  });
  document.getElementById("dossiers").innerHTML = html;
  Array.prototype.forEach.call(document.querySelectorAll("[data-dossier]"), function(b){
    b.addEventListener("click", function(){ S.i = Number(b.getAttribute("data-dossier"));
      S.sel = null; S.offre = 0; dessinerDossiers(); rendre(); });
  });
}

/* Ouvrir un dossier du poste : la charge des huit étapes vient de l'agent. */
function ouvrirDossier(cle){
  var connu = -1;
  D.dossiers.forEach(function(d, i){ if(d.cle===cle) connu = i; });
  if(connu>=0){ S.i = connu; S.sel = null; S.offre = 0; dessinerDossiers(); rendre(); return; }
  S.api.chargement = cle; S.api.erreur = ""; rendre();
  fetch(apiUrl("/api/plateforme?dossier=" + encodeURIComponent(cle)))
    .then(function(r){ if(!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
    .then(function(charge){
      var jeu = charge.dossiers[0];
      jeu.cle = cle;
      D.dossiers.push(jeu);
      S.i = D.dossiers.length - 1;
      S.api.chargement = "";
      dessinerDossiers(); rendre();
    }).catch(function(err){
      S.api.chargement = "";
      S.api.erreur = "Chargement impossible : " + err.message;
      rendre();
    });
}

function rechargerDossier(cle){
  fetch(apiUrl("/api/plateforme?dossier=" + encodeURIComponent(cle)))
    .then(function(r){ if(!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
    .then(function(charge){
      var jeu = charge.dossiers[0];
      D.dossiers.forEach(function(d, i){
        if(d.cle===cle){
          jeu.cle = cle; jeu.libelle = d.libelle; jeu.source = d.source;
          D.dossiers[i] = jeu;
        }
      });
      dessinerDossiers(); rendre();
    }).catch(function(err){
      S.api.erreur = "Rechargement impossible : " + err.message; rendre();
    });
}

/* Déposer : multipart vers le service, puis suivi du travail. */
function envoyerDepot(){
  if(!atelier()){ S.api.erreur = "Aucun agent joint : impossible de déposer."; rendre(); return; }
  var entree = document.getElementById("f-depot-dossier");
  var fichiers = entree && entree.files && entree.files.length ? entree.files :
    (document.getElementById("f-depot-fichiers") || {}).files;
  if(!fichiers || !fichiers.length){
    S.api.erreur = "Aucun fichier sélectionné. Choisissez le dossier du DCE."; rendre(); return; }
  var donnees = new FormData();
  for(var i=0; i<fichiers.length; i++){
    donnees.append("fichiers", fichiers[i], fichiers[i].webkitRelativePath || fichiers[i].name);
  }
  var etiquette = (document.getElementById("e-depot") || {}).value || "";
  var phase = (document.getElementById("p-depot") || {}).value || "DCE";
  if(etiquette) donnees.append("etiquette", etiquette);
  donnees.append("phase", phase);
  S.api.erreur = ""; S.api.job = {id:"…", etape:"envoi des pièces", avancement:2};
  rendre();
  fetch(apiUrl("/api/jobs"), {method:"POST", body:donnees})
    .then(function(r){ if(!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
    .then(function(j){ S.api.job = j; suivreJob(j.id); rendre(); })
    .catch(function(err){
      S.api.job = null;
      S.api.erreur = "Dépôt refusé : " + err.message; rendre(); });
}

function suivreJob(id){
  var essais = 0;
  function tour(){
    essais += 1;
    fetch(apiUrl("/api/jobs/" + id), {cache:"no-store"}).then(function(r){ return r.json(); })
      .then(function(j){
        S.api.job = j; rendre();
        if(j.etat==="termine"){
          S.api.job = null;
          detecterAtelier();
          ouvrirDossier("job:" + id);
          return;
        }
        if(j.etat==="erreur"){
          S.api.erreur = "Le chiffrage a échoué : " + (j.erreur || j.message || "");
          S.api.job = null; rendre(); return;
        }
        if(essais < 900) setTimeout(tour, 1200);
      }).catch(function(){ if(essais < 30) setTimeout(tour, 2000); });
  }
  tour();
}

/* Le geste de visa, côté poste : il écrit dans les annotations du dossier. */
function synchroniser(d, x, action, valeur, motif){
  if(!atelier() || !dossierServeur(d)) return false;
  var corps = new URLSearchParams();
  corps.set("dossier", d.cle);
  corps.set("plan", x.plan || "");
  corps.set("local", x.local_id || "");
  corps.set("grandeur", x.grandeur || "");
  corps.set("action", action);
  if(valeur!==undefined && valeur!==null) corps.set("valeur", String(valeur));
  if(motif!==undefined && motif!==null) corps.set("motif", String(motif));
  fetch(apiUrl("/api/plans/grandeur"), {method:"POST", body:corps})
    .then(function(r){
      if(!r.ok) throw new Error("HTTP " + r.status);
      return r.json();
    }).then(function(){
      rechargerDossier(d.cle);
    }).catch(function(err){
      S.api.erreur = "Le poste n’a pas pris le geste : " + err.message +
        " — le geste reste valable dans la page (export CSV).";
      rendre();
    });
  return true;
}

/* ------------------------------------------------------------------ routage */
var RENDUS = {reception:rendreReception, pieces:rendrePieces, analyse:rendreAnalyse,
              metre:rendreMetre, chiffrage:rendreChiffrage, variantes:rendreVariantes,
              offres:rendreOffres, documents:rendreDocuments};

function aller(etape, sous){
  var h = "#/"+etape+(sous?("/"+sous):"");
  if(location.hash===h) rendre(); else location.hash = h;
}
function lireHash(){
  var h = (location.hash||"").replace(/^#\/?/,"");
  if(!h) return;
  var p = h.split("/");
  if(RENDUS[p[0]]) S.etape = p[0];
  if(p[1]) S.sous[S.etape] = p[1];
}
function rendre(){
  var d = doss();
  var zone = document.getElementById("zone");
  zone.innerHTML = (RENDUS[S.etape]||rendreReception)();
  dessinerRail();
  dessinerAtelier();
  var etat = document.getElementById("etat-gen");
  if(etat) etat.textContent = d.analyse.bloquants+" bloquant(s) · "+d.constats.length+" constat(s)";
  window.scrollTo({top:0, behavior:"auto"});
}

/* ------------------------------------------------------------------ interactions */
document.addEventListener("click", function(ev){
  var t = ev.target.closest ? ev.target.closest("[data-viser],[data-export],[data-reset-metre],[data-atelier],[data-ouvrir],[data-etape],[data-sous],[data-filtre],[data-local],[data-plan],[data-aller],[data-offre]") : null;
  if(!t) return;
  if(t.hasAttribute("data-atelier")){
    var geste = t.getAttribute("data-atelier");
    if(geste==="rafraichir") detecterAtelier(true);
    else if(geste==="depot"){ S.etape = "reception"; aller("reception", null); }
    else if(geste==="envoyer") envoyerDepot();
    return;
  } else if(t.hasAttribute("data-ouvrir")){
    ouvrirDossier(t.getAttribute("data-ouvrir")); return;
  } else if(t.hasAttribute("data-viser")){
    var g = grandeurParCle(doss(), t.getAttribute("data-viser"));
    if(!g) return;
    viser(doss(), g); rendre(); return;
  } else if(t.hasAttribute("data-export")){
    exporterCorrections(); return;
  } else if(t.hasAttribute("data-reset-metre")){
    S.metre[doss().cle] = {valeurs:{}, motifs:{}, visas:{}};
    S.message = "Relevé calculé rétabli : toutes les grandeurs repassent « à valider ».";
    sauverMetre(); rendre(); return;
  } else if(t.hasAttribute("data-etape")){
    ev.preventDefault();
    S.etape = t.getAttribute("data-etape");
    aller(S.etape, t.getAttribute("data-sous")||null);
  } else if(t.hasAttribute("data-sous")){
    S.sous[S.etape] = t.getAttribute("data-sous");
    aller(S.etape, S.sous[S.etape]);
  } else if(t.hasAttribute("data-filtre")){
    S[t.getAttribute("data-filtre")] = t.getAttribute("data-valeur");
    rendre();
  } else if(t.hasAttribute("data-local")){
    S.sel = t.getAttribute("data-local"); S.sous["metre"] = "plans"; rendre();
  } else if(t.hasAttribute("data-plan")){
    S.sel = t.getAttribute("data-id"); S.sous["metre"] = "plans"; aller("metre","plans");
  } else if(t.hasAttribute("data-aller")){
    aller(t.getAttribute("data-aller"), null);
  } else if(t.hasAttribute("data-offre")){
    S.offre = Number(t.getAttribute("data-offre")); rendre();
  }
});
document.addEventListener("input", function(ev){
  var id = ev.target.id;
  if(id==="q-constats"){ S.qConstats = ev.target.value; rendre(); garderFocus(); }
  else if(id==="q-dpgf"){ S.qDpgf = ev.target.value; rendre(); garderFocus(); }
  else if(id==="q-grandeurs"){ S.qGrandeurs = ev.target.value; rendre(); garderFocus(); }
  else if(id==="q-docs"){ S.qDocs = ev.target.value; rendre(); garderFocus(); }
  else if(id==="q-gloss"){ S.qGloss = ev.target.value; rendre(); garderFocus(); }
});
document.addEventListener("change", function(ev){
  if(ev.target.id==="sel-page"){ S.page = Number(ev.target.value); S.sel = null; rendre(); return; }
  var k = ev.target.getAttribute ? ev.target.getAttribute("data-valeur") : null;
  if(k){
    var g = grandeurParCle(doss(), k);
    if(g){ poserValeur(doss(), g, ev.target.value); rendre(); }
  }
});
document.addEventListener("input", function(ev){
  var k = ev.target.getAttribute ? ev.target.getAttribute("data-motif") : null;
  if(!k) return;
  var g = grandeurParCle(doss(), k);
  if(g) poserMotif(doss(), g, ev.target.value);
});
document.addEventListener("change", function(ev){
  if(!ev.target.getAttribute) return;
  var k = ev.target.getAttribute("data-motif");
  if(!k) return;
  var d = doss(), g = grandeurParCle(d, k);
  if(g && atelier() && dossierServeur(d)) synchroniser(d, g, "corriger", valeurDe(d,g), ev.target.value);
});
function garderFocus(){
  var champs = ["q-constats","q-dpgf","q-grandeurs","q-docs","q-gloss"];
  for(var i=0;i<champs.length;i++){
    var el = document.getElementById(champs[i]);
    if(el){ el.focus(); var v = el.value; el.value = ""; el.value = v; break; }
  }
}
document.addEventListener("keydown", function(ev){
  if(ev.target.tagName==="INPUT"||ev.target.tagName==="SELECT"||ev.target.tagName==="TEXTAREA") return;
  var n = parseInt(ev.key, 10);
  if(n>=1 && n<=D.etapes.length){ ev.preventDefault(); aller(D.etapes[n-1].cle, null); }
});
window.addEventListener("hashchange", function(){ lireHash(); rendre(); });

/* ------------------------------------------------------------------ démarrage */
chargerMetre();
lireHash();
dessinerDossiers();
dessinerAtelier();
rendre();
detecterAtelier(false);
})();
"""


# --------------------------------------------------------------------------- #
# Squelette de la page
# --------------------------------------------------------------------------- #
GABARIT = """<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Réponse à un DCE — plateforme de chiffrage TCE (v__VERSION__)</title>
<meta name="description" content="Plateforme de réponse à un DCE : pièces, analyse, métré, chiffrage, variantes, offres, planning, documents. Fichier autonome, sans réseau.">
<style>__CSS__</style>
</head>
<body>
<header class="top">
  <div class="top-in">
    <div class="logo" aria-hidden="true">TCE</div>
    <div>
      <h1>Réponse à un DCE — plateforme de chiffrage tous corps d’état</h1>
      <p class="sous">Huit étapes, de la réception des pièces à la remise de la réponse :
        pièces, analyse, métré, chiffrage, variantes, offres, planning, documents.
        Fichier autonome : aucune ressource externe, aucun serveur, il s’ouvre par double-clic.</p>
    </div>
    <div class="droite">agent v__VERSION__<br>généré le __GENERE__<br><b id="etat-gen"></b></div>
  </div>
  <div class="atelier" id="atelier" aria-label="Atelier local"></div>
  <div class="dossiers" id="dossiers" aria-label="Dossiers"></div>
</header>

<div class="corps">
  <aside class="rail" id="rail" aria-label="Étapes de la réponse"></aside>
  <main class="zone" id="zone" aria-live="polite"></main>
</div>

<footer class="bas">
  <div class="ligne">
    <span>Agent économiste TCE — prototype v__VERSION__. Aucun prix sans source, aucune
      quantité sans relevé : une ligne sans prix ou sans métré sort « à valider ».</span>
    <span>Raccourcis : touches 1 à 8 · <span class="mono">#/etape/sous-onglet</span></span>
  </div>
</footer>

<noscript>
  <div class="corps"><div class="zone"><div class="carte">
    <h3>JavaScript nécessaire</h3>
    <p class="muted">Cette page affiche ses tableaux avec un script placé dans le fichier
      lui-même : activez JavaScript, aucune connexion réseau n’est nécessaire.</p>
  </div></div></div>
</noscript>

<script type="application/json" id="donnees">__DONNEES__</script>
<script>__JS__</script>
</body>
</html>
"""
