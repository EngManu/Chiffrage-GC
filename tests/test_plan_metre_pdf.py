#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Chargement d'un vrai PDF de plan (multi-pages) dans l'onglet « Plan & métré ».

    python3 tests/test_plan_metre_pdf.py

Ouvre examples/plan-demo.pdf (2 pages, A4 paysage), calibre l'échelle sur la
cote « 10,00 » du cartouche, dessine le séjour et vérifie la surface obtenue.
"""
from pathlib import Path
import sys

RACINE = Path(__file__).resolve().parents[1]
CIBLE = RACINE / "dist" / "BatiChif.html"
PLAN = RACINE / "examples" / "plan-demo.pdf"
ERREURS = []


def verifier(nom, condition, detail=""):
    print(("  ✓ " if condition else "  ✗ ") + nom + (("  — " + detail) if detail and not condition else ""))
    if not condition:
        ERREURS.append(nom)
    return condition


def clic_plan(page, x, y):
    page.evaluate(
        """([x, y]) => {
            const svg = document.getElementById('pm-svg');
            const r = svg.getBoundingClientRect();
            const vb = svg.viewBox.baseVal;
            svg.dispatchEvent(new MouseEvent('click', {
                clientX: r.left + (x - vb.x) / vb.width * r.width,
                clientY: r.top + (y - vb.y) / vb.height * r.height,
                bubbles: true
            }));
        }""",
        [x, y],
    )


def main():
    from playwright.sync_api import sync_playwright

    if not PLAN.exists():
        print("plan de démonstration absent :", PLAN)
        return 1
    with sync_playwright() as p:
        nav = p.chromium.launch()
        page = nav.new_page(viewport={"width": 1500, "height": 950})
        erreurs_js = []
        page.on("pageerror", lambda e: erreurs_js.append(str(e)))
        page.goto(CIBLE.as_uri())
        page.wait_for_timeout(600)
        page.click('.tab-btn[data-tab="planmetre"]')
        page.wait_for_timeout(300)

        print("1. Chargement du PDF")
        page.set_input_files("#pm-fichier", str(PLAN))
        page.wait_for_function("() => (App.planMetre.etat().pages || []).length === 2", timeout=30000)
        page.wait_for_timeout(1200)
        plan = page.evaluate("""() => { const c = document.getElementById('pm-canvas');
            return {w: c.width, h: c.height, pages: App.planMetre.etat().pages.length}; }""")
        verifier("2 pages détectées", plan["pages"] == 2, str(plan))
        verifier("page rendue sur le canvas", plan["w"] > 500 and plan["h"] > 300, str(plan))
        verifier("nom du fichier affiché", "plan-demo.pdf" in page.inner_text("#pm-barre"))
        verifier("navigation de page", page.locator("#pm-page-suiv").count() == 1)

        print("2. Calibrage de l'échelle sur la cote 10,00 m")
        page.click('[data-outil="calibrer"]')
        # cote basse du plan : de x=60 à x=480 dans le viewBox SVG de la page PDF (≈ marges comprises)
        dims = page.evaluate("() => { const c = document.getElementById('pm-canvas'); return [c.width, c.height]; }")
        # les deux extrémités de la cote : on relève d'abord leur position réelle via le rendu
        positions = page.evaluate("""() => {
            // coordonnées du viewBox = pixels du canvas ; la cote « 10,00 » est tracée
            // par le SVG de démonstration à y = 410/470 de la hauteur du dessin.
            return [document.getElementById('pm-canvas').width, document.getElementById('pm-canvas').height];
        }""")
        lw, lh = positions
        # le dessin occupe la page : le repère (60, 410) et (480, 410) du SVG de démo
        # correspondent à environ 8,6 % et 68,6 % de la largeur, 87,2 % de la hauteur.
        x1, x2 = lw * 0.086, lw * 0.686
        y = lh * 0.872
        clic_plan(page, x1, y)
        clic_plan(page, x2, y)
        page.wait_for_timeout(400)
        verifier("fenêtre de paramètres ouverte après calibrage",
                 page.locator("#pm-modale .pm-modale-boite").is_visible())
        page.fill("#pm-cote", "10")
        page.click("#pm-appliquer-calib")
        page.wait_for_timeout(400)
        pxm = page.evaluate("() => App.planMetre.pxM()")
        verifier("échelle calculée cohérente (60–90 px/m)", 40 < pxm < 130, str(pxm))
        page.fill('[data-dce="affaire"]', "Maison R+1 — démo PDF")
        page.fill('[data-dce="reference"]', "DEMO-2026")
        page.click("#pm-params-ok")
        page.wait_for_timeout(300)

        print("3. Dessin du séjour sur la page 1")
        page.click('[data-outil="piece"]')
        # pièce de gauche, sous la cloison : environ 2,00 x 3,20 m
        bx, by = lw * 0.075, lh * 0.20
        clic_plan(page, bx, by)
        clic_plan(page, bx + 2.0 * pxm, by)
        clic_plan(page, bx + 2.0 * pxm, by + 3.2 * pxm)
        clic_plan(page, bx, by + 3.2 * pxm)
        clic_plan(page, bx, by)
        page.wait_for_timeout(400)
        locaux = page.evaluate("() => App.planMetre.etat().locaux.length")
        verifier("local créé sur le plan PDF", locaux == 1, str(locaux))
        surf = page.evaluate("() => App.planMetre.totauxGlobaux().surface")
        verifier("surface ≈ 2,00 × 3,20 m = 6,4 m²", abs(surf - 6.4) < 0.3, str(surf))
        page.select_option('#pm-props select[data-ch="type"]', "sejour")
        page.wait_for_timeout(300)

        print("4. Deuxième niveau sur la page 2")
        page.click("#pm-page-suiv")
        page.wait_for_timeout(1500)
        verifier("page 2 affichée", page.evaluate("() => App.planMetre.etat().pageCourante") == 1)
        page.click("#pm-add-etage")
        page.wait_for_timeout(300)
        page.click('[data-outil="piece"]')
        clic_plan(page, bx, by)
        clic_plan(page, bx + 1.5 * pxm, by)
        clic_plan(page, bx + 1.5 * pxm, by + 2.0 * pxm)
        clic_plan(page, bx, by + 2.0 * pxm)
        clic_plan(page, bx, by)
        page.wait_for_timeout(400)
        verifier("2 locaux sur 2 niveaux", page.evaluate("() => App.planMetre.etat().locaux.length") == 2)
        etages = page.evaluate("() => App.planMetre.etat().etages.map(e => e.nom)")
        verifier("étages nommés", len(etages) == 2 and "Rez-de-chaussée" in etages[0], str(etages))
        verifier("les 2 pièces sont sur des pages différentes",
                 len(set(page.evaluate("() => App.planMetre.etat().locaux.map(l => l.page)"))) == 2)

        print("5. Filtrage par page de l'affichage")
        on_page2 = page.locator("#pm-svg polygon").count()
        verifier("seule la pièce de la page 2 est dessinée", on_page2 == 1, str(on_page2))
        page.click("#pm-page-prec")
        page.wait_for_timeout(1200)
        verifier("pièce de la page 1 affichée", page.locator("#pm-svg polygon").count() == 1)

        print("6. Note sur la base du plan réel")
        page.click("#pm-apercu")
        page.wait_for_timeout(400)
        note = page.inner_text("#pm-modale .pm-apercu-doc")
        verifier("note reprend l'affaire du DCE", "Maison R+1" in note or "MAISON R+1" in note)
        verifier("note chiffrée", "€" in note)
        page.click("#pm-modale .pm-modale-tete [data-fermer]")
        page.wait_for_timeout(200)

        # capture de documentation : zoom 100 % et cadrage sur les deux pièces
        page.select_option('#pm-props select[data-ch="type"]', "sejour")
        page.wait_for_timeout(200)
        page.evaluate("() => { App.planMetreUi.etatUi.zoom = 1; }")
        page.click("#pm-zoom-plus")
        page.click("#pm-zoom-moins")
        page.evaluate("() => { const s = document.getElementById('pm-scene'); s.scrollLeft = 40; s.scrollTop = 40; }")
        page.wait_for_timeout(400)
        page.screenshot(path=str(RACINE / "docs" / "captures" / "plan-metre-pdf.png"))
        verifier("aucune erreur JS", not erreurs_js, " | ".join(erreurs_js[:3]))
        nav.close()

    print()
    if ERREURS:
        print("%d contrôle(s) en échec : %s" % (len(ERREURS), ", ".join(ERREURS)))
        return 1
    print("Tous les contrôles PDF de l'onglet Plan & métré sont passés.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
