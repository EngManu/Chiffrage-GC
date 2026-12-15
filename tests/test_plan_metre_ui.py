#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Contrôle navigateur de l'onglet « Plan & métré » (Playwright, headless).

    python3 tests/test_plan_metre_ui.py

Ouvre dist/BatiChif.html, dessine une pièce sur le plan, règle l'usage, vérifie
les quantités, les prix unitaires validés et l'aperçu de la note.
"""
from pathlib import Path
import sys

RACINE = Path(__file__).resolve().parents[1]
CIBLE = RACINE / "dist" / "BatiChif.html"
ERREURS = []


def verifier(nom, condition, detail=""):
    print(("  ✓ " if condition else "  ✗ ") + nom + (("  — " + detail) if detail and not condition else ""))
    if not condition:
        ERREURS.append(nom)
    return condition


def clic_svg(page, x, y):
    """Clic à des coordonnées exprimées dans l'espace du plan (viewBox)."""
    page.evaluate(
        """([x, y]) => {
            const svg = document.getElementById('pm-svg');
            const r = svg.getBoundingClientRect();
            const vb = svg.viewBox.baseVal;
            const cx = r.left + (x - vb.x) / vb.width * r.width;
            const cy = r.top + (y - vb.y) / vb.height * r.height;
            svg.dispatchEvent(new MouseEvent('click', {clientX: cx, clientY: cy, bubbles: true}));
        }""",
        [x, y],
    )


def main():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        nav = p.chromium.launch()
        page = nav.new_page(viewport={"width": 1500, "height": 950})
        erreurs_js = []
        page.on("pageerror", lambda e: erreurs_js.append(str(e)))
        page.goto(CIBLE.as_uri())
        page.wait_for_timeout(700)

        print("1. Ouverture de l'onglet")
        onglet = page.locator('.tab-btn[data-tab="planmetre"]')
        verifier("onglet « Plan & métré » présent", onglet.count() == 1,
                 str(page.locator(".tab-btn").all_inner_texts()))
        onglet.click()
        page.wait_for_timeout(400)
        verifier("barre d'outils construite", page.locator("#pm-barre .pm-outil").count() == 5)
        verifier("panneau étages", page.locator("#pm-arbo .pm-titre-panneau").count() == 1)

        print("2. Paramètres du plan (fenêtre DCE)")
        page.click("#pm-params")
        page.wait_for_timeout(200)
        verifier("fenêtre ouverte", page.locator("#pm-modale .pm-modale-boite").is_visible())
        page.fill('[data-dce="affaire"]', "Maison R+1 — plan test")
        page.fill('[data-dce="reference"]', "2026-014")
        page.fill("#pm-pxm", "100")
        page.click("#pm-appliquer-direct")
        page.wait_for_timeout(200)
        verifier("échelle appliquée", "100,00 px/m" in page.inner_text("#pm-modale .pm-etat"))
        page.click("#pm-params-ok")
        page.wait_for_timeout(250)
        verifier("fenêtre refermée", page.locator("#pm-modale .pm-modale-boite").count() == 0)
        verifier("échelle rappelée dans la barre", "100,00 px/m" in page.inner_text("#pm-barre"))

        print("3. Dessin d'une pièce (outil Pièce)")
        page.click('[data-outil="piece"]')
        for x, y in [(100, 100), (500, 100), (500, 400), (100, 400)]:
            clic_svg(page, x, y)
        page.wait_for_timeout(150)
        verifier("tracé en cours affiché", page.locator("#pm-svg polyline").count() == 1)
        # fermeture par clic sur le premier point
        clic_svg(page, 100, 100)
        page.wait_for_timeout(250)
        locaux = page.evaluate("() => App.planMetre.etat().locaux.length")
        verifier("local créé", locaux == 1, str(locaux))
        surface = page.evaluate("() => App.planMetre.totauxGlobaux().surface")
        verifier("surface 4 × 3 m = 12 m²", abs(surface - 12) < 0.15, str(surface))
        verifier("polygone dessiné", page.locator("#pm-svg polygon").count() == 1)

        print("4. Réglage du local")
        page.select_option('#pm-props select[data-ch="type"]', "chambre")
        page.wait_for_timeout(200)
        page.fill('#pm-props input[data-ch="ouv"][data-ouv="fenetres"]', "0")
        page.dispatch_event('#pm-props input[data-ch="ouv"][data-ouv="fenetres"]', "change")
        page.wait_for_timeout(200)
        q = page.evaluate("() => App.planMetre.quantitesToutes()[0].q")
        verifier("murs nets déduits de la porte",
                 abs(q["murs"] - (q["perimetre"] * q["hsp"] - 0.9 * 2.04)) < 0.05, str(q["murs"]))
        verifier("plinthes portes déduites", abs(q["plinthes"] - (14 - 0.9)) < 0.05, str(q["plinthes"]))
        verifier("utilités du type chambre", q["uit"]["prises"] == 4, str(q["uit"]))
        verifier("chauffage estimé", abs(q["chauffageKW"] - 0.6) < 0.02, str(q["chauffageKW"]))
        verifier("mesures affichées", "12,00 m²" in page.inner_text("#pm-props .pm-mesures"))

        print("5. Deuxième pièce et tableau des quantités")
        page.click('[data-outil="piece"]')
        for x, y in [(560, 100), (900, 100), (900, 400), (560, 400)]:
            clic_svg(page, x, y)
        clic_svg(page, 560, 100)
        page.wait_for_timeout(300)
        page.select_option('#pm-props select[data-ch="type"]', "sdb")
        page.wait_for_timeout(250)
        verifier("2 locaux", page.evaluate("() => App.planMetre.etat().locaux.length") == 2)
        verifier("tableau : 2 lignes", page.locator("#pm-bas [data-ligne]").count() == 2)
        verifier("total surface 22,20 m² (12 + 10,2)", abs(page.evaluate("() => App.planMetre.totauxGlobaux().surface") - 22.2) < 0.25,
                 str(page.evaluate("() => App.planMetre.totauxGlobaux().surface")))
        postes = page.evaluate("() => App.planMetre.totauxPostes()")
        verifier("postes de chiffrage calculés", len(postes["postes"]) >= 6, str(len(postes["postes"])))
        verifier("P.U validés par défaut", postes["nonValides"] == 0)
        verifier("total HT > 0", postes["ht"] > 0)

        print("6. P.U : modification et validation")
        ref = postes["postes"][0]["ref"]
        page.fill('[data-pu="%s"]' % ref, "42.5")
        page.dispatch_event('[data-pu="%s"]' % ref, "change")
        page.wait_for_timeout(250)
        p2 = page.evaluate("() => App.planMetre.totauxPostes()")
        ligne = [x for x in p2["postes"] if x["ref"] == ref][0]
        verifier("P.U modifié pris en compte", abs(ligne["pu"] - 42.5) < 0.01, str(ligne["pu"]))
        verifier("badge « à valider »", p2["nonValides"] == 1, str(p2["nonValides"]))
        verifier("ligne signalée", page.locator("#pm-bas tr.pm-nonvalide").count() == 1)
        page.click("#pm-valider-tout")
        page.wait_for_timeout(250)
        verifier("validation globale", page.evaluate("() => App.planMetre.totauxPostes().nonValides") == 0)

        print("7. Étage, linéaire et point")
        page.click("#pm-add-etage")
        page.wait_for_timeout(250)
        verifier("2 étages", page.evaluate("() => App.planMetre.etat().etages.length") == 2)
        page.click('[data-outil="lineaire"]')
        clic_svg(page, 200, 500)
        clic_svg(page, 700, 500)
        page.wait_for_timeout(250)
        verifier("linéaire créé", page.evaluate("() => App.planMetre.etat().lineaires.length") >= 1)
        page.click('[data-outil="point"]')
        clic_svg(page, 300, 600)
        page.wait_for_timeout(250)
        verifier("point créé", page.evaluate("() => App.planMetre.etat().points.length") == 1)
        refs = [x["ref"] for x in page.evaluate("() => App.planMetre.totauxPostes().postes")]
        verifier("poste cloison CLO01", "CLO01" in refs, str(refs))
        verifier("poste points singuliers PTS01", "PTS01" in refs, str(refs))

        print("8. Annuler / rétablir")
        avant = page.evaluate("() => App.planMetre.etat().points.length")
        page.click("#pm-annuler")
        page.wait_for_timeout(250)
        verifier("annulation", page.evaluate("() => App.planMetre.etat().points.length") == avant - 1)
        page.click("#pm-retablir")
        page.wait_for_timeout(250)
        verifier("rétablissement", page.evaluate("() => App.planMetre.etat().points.length") == avant)

        print("9. Note et DQE")
        page.click("#pm-apercu")
        page.wait_for_timeout(300)
        note = page.inner_text("#pm-modale .pm-apercu-doc")
        verifier("note ouverte", "Maison R+1" in note)
        verifier("note : quantités", "m²" in note and "ml" in note)
        verifier("note : prix validés", "HT" in note)
        page.click("#pm-modale .pm-modale-tete [data-fermer]")
        page.wait_for_timeout(200)
        csv = page.evaluate("() => App.planMetre.dqeCSV()")
        verifier("DQE CSV", csv.count("\n") >= 5 and csv.split("\n")[0].count(";") >= 3)
        md = page.evaluate("() => App.planMetre.noteMarkdown()")
        verifier("note Markdown", md.startswith("#") and "Devis quantitatif estimatif" in md)

        print("10. Envoi au chiffrage")
        r = page.evaluate("() => App.planMetre.envoyerAuChiffrage()")
        verifier("ouvrages transmis", r["ouvrages"] > 0, str(r))
        nb = page.evaluate("() => App.core.getProjet().ouvrages.length")
        verifier("ouvrages dans le projet", nb > 0, str(nb))

        print("11. Persistance du projet")
        page.wait_for_timeout(300)
        sauve = page.evaluate("() => JSON.parse(localStorage.getItem('batchif.projet.v6') || '{}').planMetre || null")
        verifier("métré sauvegardé", bool(sauve) and len(sauve.get("locaux", [])) == 2,
                 str(sauve and len(sauve.get("locaux", []))))

        page.screenshot(path=str(RACINE / "docs" / "captures" / "plan-metre.png"), full_page=False)
        verifier("aucune erreur JS", not erreurs_js, " | ".join(erreurs_js[:3]))
        nav.close()

    print()
    if ERREURS:
        print("%d contrôle(s) en échec : %s" % (len(ERREURS), ", ".join(ERREURS)))
        return 1
    print("Tous les contrôles de l'onglet Plan & métré sont passés.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
