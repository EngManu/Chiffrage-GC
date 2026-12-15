#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Liaison des onglets et chiffrage par défaut (Playwright, headless).

    python3 tests/test_liaison.py

Vérifie que le plan chargé est bien celui qui est chiffré, que tous les onglets
lisent le même chiffrage, et que les indivisibles (prises, interrupteurs,
plinthes, portes…) sont ajoutés quand les agents ne les ont pas produits.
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


def refs_du_projet(page):
    return page.evaluate("""() => {
        const p = App.core.getProjet();
        const out = [];
        (p.ouvrages || []).forEach(o => o.lignes.forEach(l => { if (l.qte > 0.0005) out.push(l.ref); }));
        return out;
    }""")


def main():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        nav = p.chromium.launch()
        page = nav.new_page(viewport={"width": 1500, "height": 950})
        erreurs_js = []
        page.on("pageerror", lambda e: erreurs_js.append(str(e)))
        page.goto(CIBLE.as_uri())
        page.wait_for_timeout(800)

        print("1. Bandeau de liaison sur les onglets")
        verifier("bandeau présent sur Dépôt", page.locator("#tab-depot #lb-bandeau").count() == 1)
        verifier("aucun plan actif au départ", "Aucun plan actif" in page.inner_text("#tab-depot #lb-bandeau"))
        verifier("bouton « Chiffrage par défaut »", page.locator('#tab-depot [data-lb="chiffrer"]').count() == 1)
        verifier("bouton « Démo »", page.locator('#tab-depot [data-lb="demo"]').count() == 1)

        print("2. Démo : plan + métré + chiffrage par défaut")
        page.click('#tab-depot [data-lb="demo"]')
        page.wait_for_timeout(1200)
        verifier("récapitulatif affiché", page.locator(".pm-modale-chiffrage").count() == 1)
        recap = page.inner_text(".pm-recap")
        verifier("récap : surface", "70,00 m²" in recap)
        verifier("récap : total HT", "€" in recap)
        page.click(".pm-modale-tete [data-fermer]")
        page.wait_for_timeout(300)
        pieces = page.evaluate("() => App.core.getProjet().pieces")
        verifier("7 pièces issues du plan", len(pieces) == 7, str(len(pieces)))
        noms = [x["nom"] for x in pieces]
        verifier("noms de pièces conservés", "Séjour" in noms and "Cuisine" in noms and "Salle de bain" in noms, str(noms))
        types = {x["nom"]: x["type"] for x in pieces}
        verifier("types métier conservés", types.get("Salle de bain") == "humide" and types.get("Séjour") == "seche", str(types))
        plan = page.evaluate("() => App.planMetre.planActif()")
        verifier("plan actif enregistré", plan and "maison" in plan["nom"].lower(), str(plan))
        ch = page.evaluate("() => App.core.getProjet().chiffrageDefaut")
        verifier("chiffrage par défaut mémorisé", ch and ch["ouvrages"] > 10 and ch["ht"] > 0, str(ch and ch["ouvrages"]))
        verifier("indivisibles ajoutés", ch["indivisibles"] >= 3, str(ch["indivisibles"]))
        verifier("bandeau : plan actif", "Plan actif" in page.inner_text("#tab-depot #lb-bandeau"))

        print("3. Complétude : aucun indivisible oublié")
        refs = refs_du_projet(page)
        attendus = page.evaluate("() => App.planMetre.indivisibles().map(x => x.ref)")
        manquants = [r for r in attendus if r not in refs]
        verifier("tous les indivisibles du plan sont chiffrés", not manquants, str(manquants))
        verifier("prises chiffrées (ELC03)", "ELC03" in refs)
        verifier("interrupteurs chiffrés (ELC04)", "ELC04" in refs)
        verifier("plinthes chiffrées (PLI01)", "PLI01" in refs)
        verifier("portes chiffrées (MEN02)", "MEN02" in refs)
        verifier("pas de doublon de référence par ouvrage",
                 page.evaluate("""() => App.core.getProjet().ouvrages.every(
                     o => new Set(o.lignes.map(l => l.ref)).size === o.lignes.length)"""))

        print("4. Les autres onglets lisent le même chiffrage")
        page.click('.tab-btn[data-tab="metre"]')
        page.wait_for_timeout(400)
        verifier("bandeau sur Métré", page.locator("#tab-metre #lb-bandeau").count() == 1)
        texte_metre = page.inner_text("#tab-metre")
        verifier("Métré : les pièces du plan", "Séjour" in texte_metre and "Salle de bain" in texte_metre)
        verifier("Métré : plinthes visibles", "PLI01" in texte_metre or "Plinthes" in texte_metre)
        page.click('.tab-btn[data-tab="devis"]')
        page.wait_for_timeout(400)
        texte_devis = page.inner_text("#tab-devis")
        verifier("Chiffrage : bandeau", page.locator("#tab-devis #lb-bandeau").count() == 1)
        verifier("Chiffrage : montants", "€" in texte_devis)
        page.click('.tab-btn[data-tab="planning"]')
        page.wait_for_timeout(400)
        verifier("Planning : bandeau", page.locator("#tab-planning #lb-bandeau").count() == 1)
        page.click('.tab-btn[data-tab="docs"]')
        page.wait_for_timeout(400)
        verifier("Documents : bandeau", page.locator("#tab-docs #lb-bandeau").count() == 1)
        page.click('.tab-btn[data-tab="audit"]')
        page.wait_for_timeout(500)
        verifier("Audit : bandeau", page.locator("#tab-audit #lb-bandeau").count() == 1)

        print("5. Relance : idempotence")
        avant = page.evaluate("() => App.core.getProjet().ouvrages.length")
        page.click('.tab-btn[data-tab="devis"]')
        page.wait_for_timeout(300)
        page.click('#tab-devis [data-lb="chiffrer"]')
        page.wait_for_timeout(900)
        if page.locator(".pm-modale-tete [data-fermer]").count():
            page.click(".pm-modale-tete [data-fermer]")
            page.wait_for_timeout(300)
        apres = page.evaluate("() => App.core.getProjet().ouvrages.length")
        ht1 = page.evaluate("() => App.core.getProjet().chiffrageDefaut.ht")
        page.click('#tab-devis [data-lb="chiffrer"]')
        page.wait_for_timeout(900)
        if page.locator(".pm-modale-tete [data-fermer]").count():
            page.click(".pm-modale-tete [data-fermer]")
            page.wait_for_timeout(300)
        apres2 = page.evaluate("() => App.core.getProjet().ouvrages.length")
        ht2 = page.evaluate("() => App.core.getProjet().chiffrageDefaut.ht")
        verifier("deux relances = même nombre d'ouvrages", apres == apres2 == avant, str((avant, apres, apres2)))
        verifier("deux relances = même total", abs(ht1 - ht2) < 0.01, str((ht1, ht2)))

        print("6. Un plan PDF réel : c'est lui qui est chiffré")
        page.click('.tab-btn[data-tab="planmetre"]')
        page.wait_for_timeout(400)
        page.evaluate("""() => { App.planMetre.reinitialiser(); App.planMetreUi.rendre(); }""")
        page.wait_for_timeout(300)
        page.set_input_files("#pm-fichier", str(PLAN))
        page.wait_for_function("() => (App.planMetre.etat().pages || []).length === 2", timeout=30000)
        page.wait_for_timeout(1500)
        dims = page.evaluate("() => [document.getElementById('pm-canvas').width, document.getElementById('pm-canvas').height]")
        lw, lh = dims
        page.click('[data-outil="calibrer"]')
        clic_plan(page, lw * 0.086, lh * 0.872)
        clic_plan(page, lw * 0.686, lh * 0.872)
        page.wait_for_timeout(400)
        page.fill("#pm-cote", "10")
        page.click("#pm-appliquer-calib")
        page.wait_for_timeout(400)
        page.click("#pm-params-ok")
        page.wait_for_timeout(300)
        pxm = page.evaluate("() => App.planMetre.pxM()")
        garde = page.evaluate("() => App.liaison.chiffrageParDefaut()")
        verifier("plan chargé mais vide : chiffrage refusé", garde.get("ok") is False and "pièce" in garde.get("erreur", ""), str(garde))
        page.click('[data-outil="piece"]')
        bx, by = lw * 0.075, lh * 0.20
        for dx, dy in [(0, 0), (2.0 * pxm, 0), (2.0 * pxm, 3.2 * pxm), (0, 3.2 * pxm), (0, 0)]:
            clic_plan(page, bx + dx, by + dy)
        page.wait_for_timeout(500)
        page.click("#pm-defaut")
        page.wait_for_timeout(900)
        verifier("récapitulatif du plan", page.locator(".pm-modale-chiffrage").count() == 1)
        if page.locator(".pm-modale-tete [data-fermer]").count():
            page.click(".pm-modale-tete [data-fermer]")
            page.wait_for_timeout(300)
        ch2 = page.evaluate("() => App.core.getProjet().chiffrageDefaut")
        verifier("chiffrage issu du plan", ch2 and ch2["source"] == "plan", str(ch2 and ch2["source"]))
        pieces2 = page.evaluate("() => App.core.getProjet().pieces")
        verifier("une seule pièce (celle dessinée)", len(pieces2) == 1, str(len(pieces2)))
        verifier("surface de la pièce ≈ 6,4 m²", abs(pieces2[0]["surface"] - 6.4) < 0.3, str(pieces2[0]["surface"]))
        plan2 = page.evaluate("() => App.planMetre.planActif()")
        verifier("plan actif = le PDF chargé", plan2 and "plan-demo" in plan2["nom"], str(plan2))
        refs2 = refs_du_projet(page)
        verifier("pièce équipée : prises + interrupteurs + plinthes",
                 all(r in refs2 for r in ["ELC03", "ELC04", "PLI01"]), str(sorted(set(refs2))))

        print("7. Pipeline du Dépôt : compléments aussi")
        page.click('.tab-btn[data-tab="depot"]')
        page.wait_for_timeout(400)
        page.evaluate("""() => { const b = document.getElementById('dp-lancer-demo');
            if (b) b.click(); }""")
        page.wait_for_timeout(6000)
        ch3 = page.evaluate("() => App.core.getProjet().chiffrageDefaut")
        verifier("chiffrage du pipeline enregistré", ch3 is not None and ch3["ouvrages"] > 10, str(ch3 and ch3["ouvrages"]))
        refs3 = refs_du_projet(page)
        verifier("compléments ajoutés après le pipeline", "PLI01" in refs3, str(sorted(set(refs3))))

        page.screenshot(path=str(RACINE / "docs" / "captures" / "liaison-demo.png"))
        verifier("aucune erreur JS", not erreurs_js, " | ".join(erreurs_js[:3]))
        nav.close()

    print()
    if ERREURS:
        print("%d contrôle(s) en échec : %s" % (len(ERREURS), ", ".join(ERREURS)))
        return 1
    print("Tous les contrôles de liaison sont passés.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
