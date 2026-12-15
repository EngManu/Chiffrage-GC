# -*- coding: utf-8 -*-
"""Tests du moteur déterministe.

    python3 -m pytest tests/ -q          (si pytest est disponible)
    python3 tests/test_moteur.py         (sans dépendance)
"""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "scripts"))

from moteur import audit, planning, prix, quantites  # noqa: E402


# ---------------- quantités ----------------

def test_surface_mur_deduit_les_baies_utiles():
    assert quantites.surface_mur(10, 2.5) == 25
    assert quantites.surface_mur(10, 2.5, [1.5, 0.6]) == 23.5  # la baie < 1 m² reste
    assert quantites.surface_mur(10, 2.5, [1.5, 2.0]) == 21.5


def test_volume_voile_et_coffrage():
    assert quantites.volume_voile(5, 2.5, 0.20) == 2.5
    assert quantites.coffrage_mur(5, 2.5) == 25
    assert quantites.coffrage_mur(5, 2.5, faces=1) == 12.5


def test_largeur_semelle_respecte_le_minimum():
    assert quantites.largeur_semelle(50, 200) == 0.4      # 0,25 m calculé → minimum 0,40
    assert quantites.largeur_semelle(150, 200) == 0.75


def test_proprete_deborde_de_5_cm():
    # (L + 2 × 0,05) × (B + 2 × 0,05) × 0,05
    assert quantites.beton_proprete(10, 0.4) == round(10.1 * 0.5 * 0.05, 3)


def test_blocs_avec_casse():
    assert quantites.nb_blocs(100, 0.50, 0.20) == 1050     # 1000 blocs + 5 %


def test_terrassement_et_foisonnement():
    t = quantites.terrassement_rigole(36, 0.40, 0.60)
    assert t["largeur_fouille"] == 0.7
    assert t["volume"] == round(36 * 0.7 * 0.6, 3)
    assert quantites.volume_foisonne(10) == 12.5
    assert quantites.remblai_compacted(10) == 8.75
    assert quantites.tonnage(12.5, 1.8) == 22.5


def test_rampant_et_tuiles():
    assert quantites.surface_rampant(100, 30) == 115.47
    assert quantites.surface_rampant(100, 45) == 141.421
    assert quantites.nb_tuiles(100, 13) == 1365


def test_thermique():
    assert quantites.resistance_thermique(0.16, 0.032) == 5.0
    assert quantites.epaisseur_pour_R(6, 0.032) == 0.192
    assert quantites.resistance_paroi([(0.20, 0.35), (0.16, 0.032)]) == round(0.13 + 0.04 + 0.5714 + 5.0, 3)


def test_rampe_accessibilite():
    assert quantites.longueur_rampe(0.20) == 4.0
    try:
        quantites.longueur_rampe(1, 0.10)
    except ValueError:
        pass
    else:
        raise AssertionError("une pente de 10 % doit être refusée")


def test_pertes_et_duree():
    assert quantites.surface_avec_pertes(100) == 105
    assert quantites.surface_avec_pertes(100, 0.15) == 115
    assert quantites.duree_tache(240, 30, 2) == 4.0


# ---------------- prix ----------------

def test_cascade_de_prix_composee():
    ds = prix.debourse_sec(600, 300, 100)
    assert ds == 1000
    pv = prix.prix_vente(1000, 0.08, 0.05)
    assert pv == 1134.0                      # 1000 × 1,08 × 1,05, pas 1000 × 1,13
    assert prix.coefficient(pv, ds) == 1.134
    assert round(prix.marge_sur_vente(pv, ds) * 100, 2) == 11.82


def test_tva_et_ttc():
    assert prix.tva(1000, 0.20) == 200
    assert prix.ttc(1000, 0.10) == 1100
    assert prix.taux_tva_valide(0.055)
    try:
        prix.tva(1000, 0.15)
    except ValueError:
        pass
    else:
        raise AssertionError("un taux de TVA de 15 % doit être refusé")


def test_prix_m2_et_marge_chantier():
    assert prix.prix_m2(240000, 120) == 2000
    assert prix.marge_previsionnelle(100000, 92000) == 0.08


# ---------------- planning ----------------

def test_jours_feries_et_ouvres():
    feries = planning.jours_feries(2026)
    assert dt.date(2026, 5, 1) in feries
    assert dt.date(2026, 12, 25) in feries
    assert dt.date(2026, 4, 6) in feries      # lundi de Pâques 2026
    # 5 jours ouvrés à partir d'un lundi → vendredi
    assert planning.jours_ouvres(dt.date(2026, 3, 2), 5) == dt.date(2026, 3, 6)
    # le 1er mai 2026 (vendredi) est férié : on saute au lundi
    assert planning.jours_ouvres(dt.date(2026, 4, 30), 2) == dt.date(2026, 5, 4)


def test_chemin_critique():
    taches = [
        {"id": "A", "duree": 3, "apres": []},
        {"id": "B", "duree": 5, "apres": ["A"]},
        {"id": "C", "duree": 2, "apres": ["A"]},
        {"id": "D", "duree": 4, "apres": ["B", "C"]},
    ]
    res = planning.chemin_critique(taches)
    assert res["duree_totale"] == 12
    assert res["critiques"] == ["A", "B", "D"]
    assert res["taches"]["C"]["marge"] == 3


def test_cycle_detecte():
    try:
        planning.chemin_critique([
            {"id": "A", "duree": 1, "apres": ["B"]},
            {"id": "B", "duree": 1, "apres": ["A"]},
        ])
    except ValueError:
        return
    raise AssertionError("un cycle doit lever une erreur")


# ---------------- audit ----------------

def projet_minimal():
    return {
        "nom": "Test",
        "tva": 20,
        "descriptif": "maison 100 m2",
        "reglages": {"modulation": 1.0, "fraisChantier": 8, "benefice": 5},
        "lots": [{"id": "l3", "code": "03", "nom": "Gros œuvre"},
                 {"id": "l4", "code": "04", "nom": "Charpente & couverture"}],
        "pieces": [{"id": "p1", "nom": "Séjour", "surface": 100}],
        "ouvrages": [{
            "id": "o1", "lotId": "l3", "designation": "Murs",
            "total": 200000,
            "lignes": [{"id": "x1", "ref": "GO01", "designation": "Mur BA", "unite": "m²",
                        "qte": 200, "pu": 1000}],
        }],
    }


def test_audit_dossier_propre():
    res = audit.auditer(projet_minimal())
    assert res["score"] >= 90
    assert res["compte"]["bloquant"] == 0


def test_audit_detecte_prix_nul():
    p = projet_minimal()
    p["ouvrages"][0]["lignes"].append({"id": "x2", "designation": "Oubli", "unite": "U",
                                       "qte": 1, "pu": 0})
    res = audit.auditer(p)
    assert res["compte"]["bloquant"] == 1
    assert any(c["id"] == "pu0-x2" for c in res["constats"])


def test_audit_detecte_lot_non_chiffre():
    p = projet_minimal()
    p["descriptif"] = "maison 100 m2 avec toiture en tuile"
    res = audit.auditer(p)
    assert any(c["id"] == "lot-manquant-04" for c in res["constats"])
    # un lot non annoncé n'est pas signalé
    assert not any(c["id"] == "lot-manquant-05" for c in res["constats"])


def test_audit_detecte_tva_inhabituelle():
    p = projet_minimal()
    p["tva"] = 15
    res = audit.auditer(p)
    assert any(c["id"] == "tva-taux" for c in res["constats"])


def test_audit_detecte_frais_faibles():
    p = projet_minimal()
    p["reglages"]["fraisChantier"] = 1
    res = audit.auditer(p)
    assert any(c["id"] == "frais" for c in res["constats"])


def test_projet_demo_present_et_auditable():
    demo = RACINE / "examples" / "projet-demo.json"
    if not demo.exists():
        return
    projet = json.loads(demo.read_text(encoding="utf-8"))
    res = audit.auditer(projet)
    assert "score" in res and "constats" in res


# ---------------- skills ----------------

def test_skills_generes_et_valides():
    skills = RACINE / "skills"
    dossiers = [d for d in skills.iterdir() if d.is_dir()]
    assert len(dossiers) >= 20
    for d in dossiers:
        texte = (d / "SKILL.md").read_text(encoding="utf-8")
        assert texte.startswith("---")
        assert f"name: {d.name}" in texte
        assert "description:" in texte


def test_parite_audit_js_python_sur_le_demo():
    """Le CLI doit retrouver les mêmes constats que la plateforme sur le démo."""
    demo = RACINE / "examples" / "projet-demo.json"
    if not demo.exists():
        return
    projet = json.loads(demo.read_text(encoding="utf-8"))
    res = audit.auditer(projet)
    ids = {c["id"] for c in res["constats"]}
    # dossier de démonstration complet : aucun prix à zéro, aucun lot annoncé manquant
    assert not any(i.startswith("pu0-") for i in ids)
    assert not any(i.startswith("lot-manquant-") for i in ids)
    # les compétences sont appliquées mais les cases ne sont pas cochées
    assert "skills-a-traiter" in ids
    assert 60 <= res["score"] <= 100


if __name__ == "__main__":
    reussis, echoues = 0, []
    for nom, fn in sorted(globals().items()):
        if nom.startswith("test_") and callable(fn):
            try:
                fn()
                reussis += 1
                print(f"  \u2713 {nom}")
            except Exception as e:  # noqa: BLE001
                echoues.append((nom, e))
                print(f"  \u2717 {nom} : {e}")
    print(f"\n{reussis} test(s) r\u00e9ussi(s), {len(echoues)} \u00e9chec(s)")
    sys.exit(1 if echoues else 0)
