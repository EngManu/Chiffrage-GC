"""Rapport HTML autonome (aucune ressource externe) pour presenter le resultat."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from .core import num, pct
from .pipeline import Resultat

COULEUR_GRAVITE = {
    "bloquant": ("#8b1a1a", "#fde8e8"),
    "majeur": ("#8a5a00", "#fff4d6"),
    "mineur": ("#4a4a4a", "#eeeeee"),
    "information": ("#1f4e79", "#e8f1f8"),
}

COULEUR_STATUT = {
    "chiffre": "#e6f4ea",
    "chiffre_a_verifier": "#fff4d6",
    "a_valider": "#fde8e8",
    "non_metree": "#ececec",
}


def _badge_statut(statut: str) -> str:
    fond = COULEUR_STATUT.get(statut, "#ececec")
    libelle = statut.replace("_", " ")
    return (f'<span style="background:{fond};border-radius:4px;padding:1px 6px;'
            f'font-size:11px;white-space:nowrap">{libelle}</span>')


def ecrire_rapport_html(chemin: Path, resultat: Resultat) -> None:
    p, t = resultat.projet, resultat.totaux
    ventil = sorted(resultat.ventilation.values(), key=lambda v: v["lot"])
    part_max = max((v["part_pct"] for v in ventil), default=1.0) or 1.0
    bloquants = resultat.alertes_par_gravite("bloquant")
    majeurs = resultat.alertes_par_gravite("majeur")
    a_valider = [o for o in resultat.ouvrages if o.montant is None]

    lignes_ventilation = []
    for v in ventil:
        largeur = 100.0 * v["part_pct"] / part_max
        lignes_ventilation.append(
            f'<tr><td style="padding:6px 8px;border-bottom:1px solid #eee">{v["lot"]}</td>'
            f'<td style="padding:6px 8px;border-bottom:1px solid #eee">{v["libelle"]}</td>'
            f'<td style="padding:6px 8px;border-bottom:1px solid #eee;text-align:right">{num(v["montant"], 0)}</td>'
            f'<td style="padding:6px 8px;border-bottom:1px solid #eee;width:34%">'
            f'<div style="background:#eef2f7;height:14px;border-radius:3px">'
            f'<div style="background:#2f6f9f;height:14px;border-radius:3px;width:{largeur:.1f}%"></div></div></td>'
            f'<td style="padding:6px 8px;border-bottom:1px solid #eee;text-align:right">{pct(v["part_pct"])}</td>'
            f'<td style="padding:6px 8px;border-bottom:1px solid #eee">{v["famille"]}</td></tr>'
        )

    lignes_alertes = []
    for a in resultat.alertes:
        couleur, fond = COULEUR_GRAVITE.get(a.gravite, ("#333", "#eee"))
        lignes_alertes.append(
            f'<tr><td style="padding:6px 8px;border-bottom:1px solid #eee">'
            f'<span style="background:{fond};color:{couleur};border-radius:4px;padding:1px 7px;'
            f'font-size:11px;font-weight:600">{a.gravite}</span></td>'
            f'<td style="padding:6px 8px;border-bottom:1px solid #eee;font-family:ui-monospace,monospace;font-size:12px">{a.code}</td>'
            f'<td style="padding:6px 8px;border-bottom:1px solid #eee">{a.message}'
            + (f'<div style="color:#666;font-size:12px;margin-top:3px">{a.detail}</div>' if a.detail else "")
            + "</td>"
            f'<td style="padding:6px 8px;border-bottom:1px solid #eee;font-size:12px;color:#555">{a.cible}</td></tr>'
        )

    lignes_a_valider = []
    for o in a_valider:
        lignes_a_valider.append(
            f'<tr><td style="padding:6px 8px;border-bottom:1px solid #eee">{o.lot}</td>'
            f'<td style="padding:6px 8px;border-bottom:1px solid #eee">{o.ref_cctp}</td>'
            f'<td style="padding:6px 8px;border-bottom:1px solid #eee">{o.designation}</td>'
            f'<td style="padding:6px 8px;border-bottom:1px solid #eee">{o.unite}</td>'
            f'<td style="padding:6px 8px;border-bottom:1px solid #eee">'
            f'{"quantite : " + num(o.quantite) if o.quantite is not None else "quantite non metree"}</td>'
            f'<td style="padding:6px 8px;border-bottom:1px solid #eee;font-size:12px;color:#555">'
            f'{o.fourchette or (o.source_prix or "")}</td></tr>'
        )

    # exemple de tracabilite : premiere ligne chiffree
    exemple = next((o for o in resultat.ouvrages if o.montant and o.trace_metre), None)
    trace_html = ""
    if exemple:
        trace_html = (
            f'<div style="font-family:ui-monospace,monospace;font-size:12px;line-height:1.7;'
            f'background:#f7f9fb;border:1px solid #e3e8ee;border-radius:6px;padding:12px">'
            f'<strong>{exemple.libelle_court} - {exemple.designation}</strong><br>'
            + "<br>".join(x.replace(" ", "&nbsp;") for x in exemple.trace_metre)
            + f'<br><strong>quantite retenue : {num(exemple.quantite)} {exemple.unite}</strong>'
            f'<br>P.U. debourse sec {num(exemple.debourse_sec, 2)} EUR - P.U. vente propose '
            f'{num(exemple.prix_vente_propose, 2)} EUR - montant {num(exemple.montant, 0)} EUR</div>'
        )

    # ---- Cadre de lots : décision de l'agent, tracée dans le rapport -------------
    nomen = resultat.nomenclature or {}
    if nomen.get("applique"):
        avant = ("aucun article" if not nomen.get("avant")
                 else f"{nomen['avant'].get('(vide)', 0)} article(s) sans code de lot d'origine"
                 if set(nomen.get("avant", {})) == {"(vide)"}
                 else ", ".join(f"{k} : {v}" for k, v in sorted(nomen["avant"].items())))
        apres = ", ".join(f"{k} : {v}" for k, v in sorted(nomen.get("apres", {}).items()))
        non_classes = ", ".join(nomen.get("non_classes", [])) or "aucun"
        cadre_lots_html = (
            '<div style="background:#fff7e6;border:1px solid #f0c36d;border-left:5px solid #d98b00;'
            'border-radius:8px;padding:14px 18px;margin-top:18px">'
            '<div style="font-size:13px;font-weight:700;color:#8a5a00">'
            'Aucun découpage en lots dans le dossier &rarr; nomenclature de référence 0 à 17 appliquée</div>'
            f'<div style="font-size:12.5px;color:#4a5563;margin-top:6px">{nomen.get("motif", "")}.</div>'
            f'<div style="font-size:12.5px;color:#4a5563;margin-top:6px">'
            f'Répartition d\'origine des articles : {avant}. '
            f'Répartition après application : {apres}.</div>'
            f'<div style="font-size:12.5px;color:#4a5563;margin-top:6px">'
            f'Articles restés « à rattacher » (lot 99) : {non_classes}.</div>'
            '<div style="font-size:11.5px;color:#8a97a5;margin-top:6px">'
            'Le découpage est un cadre de lecture : aucune quantité ni aucun prix n\'en est déduit.</div>'
            '</div>'
        )
    else:
        cadre_lots_html = (
            '<div style="background:#eef6ee;border:1px solid #cfe3cf;border-radius:8px;'
            'padding:10px 16px;margin-top:18px;font-size:12.5px;color:#2f5d3a">'
            'Découpage en lots fourni par le dossier : la nomenclature par défaut n\'a pas été appliquée '
            f'({nomen.get("motif", "découpage présent")}).</div>'
        )

    vignette = (
        "display:inline-block;background:#fff;border:1px solid #e3e8ee;border-radius:8px;"
        "padding:14px 18px;margin:0 12px 12px 0;min-width:180px"
    )
    html = f"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Rapport de chiffrage - {p.nom}</title></head>
<body id="haut" style="margin:0;background:#f4f6f8;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;color:#1c2530">
<div style="max-width:1120px;margin:0 auto;padding:28px 22px 60px">

  <div style="background:#1f3864;color:#fff;border-radius:10px;padding:24px 26px">
    <div style="font-size:12px;letter-spacing:.12em;text-transform:uppercase;opacity:.8">
      Rapport d'agent - chiffrage tous corps d'etat</div>
    <h1 style="margin:8px 0 6px;font-size:25px;font-weight:600">{p.nom}</h1>
    <div style="font-size:13px;opacity:.9">
      Code {p.code} &nbsp;|&nbsp; phase {p.phase} &nbsp;|&nbsp; prix au {p.date_reference}
      &nbsp;|&nbsp; lecture du CCTP : {resultat.provider} &nbsp;|&nbsp; execution {resultat.duree_s} s
    </div>
  </div>

  <div style="margin:12px 0 0;display:flex;gap:10px;flex-wrap:wrap;align-items:center;
       font-size:12.5px">
    <a href="/" style="display:inline-block;padding:6px 12px;border-radius:999px;background:#fff;
       border:1px solid #d8e0ea;color:#1f3864;text-decoration:none;font-weight:600">
       &larr; Accueil du service</a>
    <a href="/guide#glossaire" style="display:inline-block;padding:6px 12px;border-radius:999px;
       background:#fff;border:1px solid #d8e0ea;color:#1f3864;text-decoration:none">
       Vocabulaire du chiffrage</a>
    <a href="/controles" style="display:inline-block;padding:6px 12px;border-radius:999px;
       background:#fff;border:1px solid #d8e0ea;color:#1f3864;text-decoration:none">
       Catalogue des controles</a>
    <span style="color:#5b6b7c">Rapport autonome : ces liens ramenent au service local
      lorsqu'il tourne.</span>
  </div>

  <div style="margin-top:18px">
    <div style="{vignette}">
      <div style="font-size:12px;color:#5b6b7c">Total HT chiffre</div>
      <div style="font-size:23px;font-weight:600">{num(t['total_ht'], 0)} &euro;</div>
    </div>
    <div style="{vignette}">
      <div style="font-size:12px;color:#5b6b7c">Ratio</div>
      <div style="font-size:23px;font-weight:600">{num(resultat.prix_m2, 0) if resultat.prix_m2 else '-'} &euro;/m&sup2;</div>
      <div style="font-size:11px;color:#8a97a5">de plancher</div>
    </div>
    <div style="{vignette}">
      <div style="font-size:12px;color:#5b6b7c">Incertitude phase {p.phase}</div>
      <div style="font-size:23px;font-weight:600">&plusmn; {num(p.incertitude_pct, 1)} %</div>
      <div style="font-size:11px;color:#8a97a5">{num(t['total_ht'] * (1 - p.incertitude_pct / 100), 0)} a {num(t['total_ht'] * (1 + p.incertitude_pct / 100), 0)} &euro;</div>
    </div>
    <div style="{vignette}">
      <div style="font-size:12px;color:#5b6b7c">Lignes chiffrees</div>
      <div style="font-size:23px;font-weight:600">{t['nb_lignes_chiffrees']}/{t['nb_lignes']}</div>
      <div style="font-size:11px;color:#8a97a5">{t['nb_lignes_non_chiffrees']} a valider</div>
    </div>
    <div style="{vignette}">
      <div style="font-size:12px;color:#5b6b7c">Points a valider</div>
      <div style="font-size:23px;font-weight:600">{len(resultat.alertes)}</div>
      <div style="font-size:11px;color:#8a97a5">{len(bloquants)} bloquants, {len(majeurs)} majeurs</div>
    </div>
  </div>

  {cadre_lots_html}

  <h2 style="font-size:17px;margin:26px 0 10px">Ventilation par lot</h2>
  <table style="width:100%;border-collapse:collapse;background:#fff;border-radius:8px;overflow:hidden;font-size:13px">
    <thead><tr style="background:#eef2f7;text-align:left">
      <th style="padding:9px 8px">Lot</th><th style="padding:9px 8px">Libelle</th>
      <th style="padding:9px 8px;text-align:right">Montant HT</th>
      <th style="padding:9px 8px">Poids</th><th style="padding:9px 8px;text-align:right">Part</th>
      <th style="padding:9px 8px">Famille</th></tr></thead>
    <tbody>{''.join(lignes_ventilation)}</tbody>
    <tfoot><tr style="background:#f7f9fb;font-weight:600">
      <td colspan="2" style="padding:9px 8px">Total</td>
      <td style="padding:9px 8px;text-align:right">{num(t['total_ht'], 0)} &euro;</td>
      <td colspan="3" style="padding:9px 8px"></td></tr></tfoot>
  </table>

  <h2 style="font-size:17px;margin:26px 0 10px">Points a valider ({len(resultat.alertes)})</h2>
  <table style="width:100%;border-collapse:collapse;background:#fff;border-radius:8px;overflow:hidden;font-size:13px">
    <thead><tr style="background:#eef2f7;text-align:left">
      <th style="padding:9px 8px;width:96px">Gravite</th><th style="padding:9px 8px;width:56px">Code</th>
      <th style="padding:9px 8px">Point</th><th style="padding:9px 8px;width:110px">Cible</th></tr></thead>
    <tbody>{''.join(lignes_alertes)}</tbody>
  </table>

  <h2 style="font-size:17px;margin:26px 0 10px">Lignes non chiffrees</h2>
  <table style="width:100%;border-collapse:collapse;background:#fff;border-radius:8px;overflow:hidden;font-size:13px">
    <thead><tr style="background:#eef2f7;text-align:left">
      <th style="padding:9px 8px">Lot</th><th style="padding:9px 8px">Art.</th>
      <th style="padding:9px 8px">Designation</th><th style="padding:9px 8px">Unite</th>
      <th style="padding:9px 8px">Etat</th><th style="padding:9px 8px">Source / fourchette</th></tr></thead>
    <tbody>{''.join(lignes_a_valider) if lignes_a_valider else '<tr><td colspan="6" style="padding:10px;color:#5b6b7c">Toutes les lignes sont chiffrees.</td></tr>'}</tbody>
  </table>

  <h2 style="font-size:17px;margin:26px 0 10px">Tracabilite inverse - exemple</h2>
  {trace_html}

  <h2 style="font-size:17px;margin:26px 0 10px">Garde-fous appliques</h2>
  <ul style="background:#fff;border:1px solid #e3e8ee;border-radius:8px;padding:14px 18px 14px 34px;font-size:13px;line-height:1.9">
    <li>Aucun prix sans source : chaque P.U. renvoie a une ligne de bibliotheque, un devis ou un historique de chantier.</li>
    <li>Aucune quantite inventee : une quantite non metreable sort en &laquo; a valider &raquo; au lieu d'une estimation plausible.</li>
    <li>Le prix de vente final n'est jamais fixe par l'agent : frais generaux et marge restent une decision d'entreprise.</li>
    <li>Incertitude affichee par phase : &plusmn; {num(p.incertitude_pct, 1)} % en {p.phase}.</li>
    <li>Chaque quantite se rejoue jusqu'a l'element de plan qui la produit.</li>
  </ul>

  <div style="margin-top:26px;font-size:12.5px">
    <a href="#haut" style="color:#1f3864;text-decoration:none">&uarr; Haut de page</a> &middot;
    <a href="/" style="color:#1f3864;text-decoration:none">Accueil du service</a> &middot;
    <a href="/guide" style="color:#1f3864;text-decoration:none">Guide &amp; glossaire</a> &middot;
    <a href="/controles" style="color:#1f3864;text-decoration:none">Catalogue des controles</a>
  </div>

  <div style="margin-top:26px;font-size:11px;color:#8a97a5">
    Genere par l'agent economiste TCE le {datetime.now().strftime('%d/%m/%Y a %H:%M')} -
    hypotheses de prix de vente : {(1 + p.coefficients.get('frais_generaux_pct', 0) / 100):.2f} x
    {(1 + p.coefficients.get('marge_pct', 0) / 100):.2f} sur debourse sec.
  </div>
</div></body></html>"""
    chemin.write_text(html, encoding="utf-8")
