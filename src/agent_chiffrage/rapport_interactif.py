"""Rapport interactif autonome : un seul fichier HTML, aucune ressource externe.

Le service HTTP (`agent_chiffrage.server`) suppose un processus vivant. Ce module produit
l'inverse : un **instantané** de plusieurs exécutions réelles, embarqué dans une page HTML
unique, ouvrable par double-clic, imprimable, et lisible dans n'importe quel aperçu — y
compris sans réseau (les styles et le script sont en ligne, les données sont un JSON
embarqué).

Ce que la page permet de faire :

  - basculer entre plusieurs dossiers (crèche complète, dossier incomplet, générique) ;
  - lire le rapport d'analyse documentaire, filtré par gravité, par pièce, en pleine texte ;
  - comparer la DPGF fournie et la DPGF produite, en isolant les seules lignes insérées ;
  - parcourir la DPGF chiffrée avec ses statuts et la source de chaque prix ;
  - présenter les variantes, écarts ligne à ligne, lignes ajoutées surlignées ;
  - voir ce que l'agent a tiré de chaque pièce, et la liste des livrables produits.

Usage :
    PYTHONPATH=src python3 tools/exporter_visualisation.py
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from . import execution


def _livrables(chemins: list[Path]) -> list[dict]:
    sortie = []
    for chemin in chemins:
        try:
            octets = chemin.stat().st_size
        except OSError:
            octets = 0
        sortie.append({"nom": chemin.name, "octets": octets,
                       "type": chemin.suffix.lstrip(".")})
    return sortie


def construire_jeu(cle: str, libelle: str, note: str, execution_dossier,
                   racine: Path | None = None) -> dict:
    """Un jeu de données = une exécution réelle, résumée pour la page."""
    resultat = execution_dossier.resultat
    donnees = execution.resume_detaille(
        resultat, execution_dossier.analyse, execution_dossier.variantes,
        getattr(execution_dossier, "comparaisons", None),
        getattr(execution_dossier, "echeancier", None),
        getattr(execution_dossier, "releve", None))
    donnees.update({
        "cle": cle,
        "libelle": libelle,
        "note": note,
        "duree_s": round(getattr(resultat, "duree_s", 0.0) or 0.0, 2),
        "livrables": _livrables(execution_dossier.chemins),
        "dossier": resultat.projet.code,
    })
    return donnees


def construire_jeux(racine: Path, dossiers: list[dict], mode_llm: str = "offline") -> list[dict]:
    """Exécute une liste de dossiers et renvoie leurs jeux de données."""
    jeux = []
    for definition in dossiers:
        execution_dossier = execution.executer_dossier(
            racine, definition["dossier"], mode_llm=mode_llm,
            dossier_sortie=racine / "out" / definition["dossier"])
        jeux.append(construire_jeu(definition["cle"], definition["libelle"],
                                   definition.get("note", ""), execution_dossier, racine))
    return jeux


def ecrire_html(chemin: Path, jeux: list[dict]) -> Path:
    """Écrit la page autonome et renvoie son chemin."""
    charge = json.dumps(jeux, ensure_ascii=False, default=str)
    charge = charge.replace("<", "\\u003c").replace("&", "\\u0026")
    html = (GABARIT
            .replace("__CSS__", CSS)
            .replace("__JS__", JS)
            .replace("__DONNEES__", charge)
            .replace("__GENERE__", datetime.now().strftime("%d/%m/%Y à %H:%M")))
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(html, encoding="utf-8")
    return chemin


# --------------------------------------------------------------------------- #
# Styles
# --------------------------------------------------------------------------- #
CSS = """
:root{
  --nuit:#101f38; --bleu:#1f3864; --accent:#2f6fed; --accent-2:#e8effc;
  --texte:#18222f; --doux:#5c6b7c; --bord:#e1e7ef; --fond:#f5f7fb; --blanc:#fff;
  --vert:#1c7a44; --vert-bg:#e6f6ec; --vert-bord:#c6e8d2;
  --ambre:#8a5a00; --ambre-bg:#fff4d6; --ambre-bord:#f0dcae;
  --rouge:#8b1a1a; --rouge-bg:#fde8e8; --rouge-bord:#f3c9c9;
  --gris:#eef1f5;
}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{margin:0;background:var(--fond);color:var(--texte);
  font-family:"Segoe UI",Inter,system-ui,-apple-system,"Helvetica Neue",Arial,sans-serif;
  font-size:14px;line-height:1.5;-webkit-font-smoothing:antialiased}
a{color:var(--accent)}
.wrap{max-width:1280px;margin:0 auto;padding:0 24px}
header.top{background:linear-gradient(130deg,#0d1a2e 0%,#1f3864 58%,#2d5189 100%);
  color:#fff;padding:22px 0 0;border-bottom:3px solid var(--accent)}
.brand{display:flex;align-items:center;gap:13px}
.logo{flex:0 0 auto;width:46px;height:38px;border-radius:10px;background:#fff;color:var(--bleu);
  display:grid;place-items:center;font-weight:800;font-size:12px;letter-spacing:.5px}
header.top h1{margin:0;font-size:20px;font-weight:650;letter-spacing:.1px}
header.top .sous{margin:5px 0 0;color:#c3d3ea;font-size:12.5px;max-width:920px}
.jeux{display:flex;gap:8px;flex-wrap:wrap;margin:18px 0 0}
.jeu{border:1px solid rgba(255,255,255,.28);background:rgba(255,255,255,.07);color:#e6eefa;
  border-radius:10px 10px 0 0;border-bottom:none;padding:9px 14px;cursor:pointer;
  font-size:12.5px;font-family:inherit;text-align:left;max-width:330px;line-height:1.3}
.jeu b{display:block;font-size:12.5px;font-weight:650;color:#fff}
.jeu span{color:#b9cbe6;font-size:11px}
.jeu:hover{background:rgba(255,255,255,.13)}
.jeu.actif{background:var(--fond);color:var(--texte);border-color:transparent}
.jeu.actif b{color:var(--bleu)} .jeu.actif span{color:var(--doux)}
nav.tabs{position:sticky;top:0;z-index:20;background:rgba(245,247,251,.96);
  backdrop-filter:blur(8px);border-bottom:1px solid var(--bord)}
nav.tabs .wrap{display:flex;gap:4px;overflow-x:auto;padding-top:8px;padding-bottom:0}
.onglet{border:none;background:none;font-family:inherit;font-size:13px;color:var(--doux);
  padding:11px 13px;cursor:pointer;border-bottom:3px solid transparent;white-space:nowrap}
.onglet b{display:inline-block;min-width:20px;padding:1px 6px;margin-left:6px;border-radius:99px;
  background:var(--gris);color:var(--doux);font-size:11px;font-weight:650}
.onglet:hover{color:var(--bleu)}
.onglet.actif{color:var(--bleu);font-weight:650;border-bottom-color:var(--accent)}
.onglet.actif b{background:var(--accent-2);color:var(--bleu)}
main{padding:22px 0 64px}
.bandeau{display:flex;gap:14px;align-items:baseline;flex-wrap:wrap;
  margin:0 0 16px;padding:12px 16px;border-radius:10px;background:var(--accent-2);
  border:1px solid #cdd9f4;font-size:13px;color:var(--bleu)}
.bandeau b{font-weight:650}
.grid{display:grid;gap:14px}
.kpis{grid-template-columns:repeat(auto-fit,minmax(200px,1fr));margin-bottom:18px}
.kpi{background:var(--blanc);border:1px solid var(--bord);border-radius:12px;padding:15px 17px}
.kpi .lab{font-size:10.5px;text-transform:uppercase;letter-spacing:.7px;color:var(--doux)}
.kpi .val{font-size:21px;font-weight:700;margin-top:5px;font-variant-numeric:tabular-nums;line-height:1.25}
.kpi .val.sm{font-size:17px}
.kpi .note{font-size:12px;color:var(--doux);margin-top:3px}
.kpi.hl{background:linear-gradient(180deg,#f7faff,#fff);border-color:#c5d6f8}
.kpi.ok{border-left:4px solid var(--vert)} .kpi.alert{border-left:4px solid #c0392b}
.carte{background:var(--blanc);border:1px solid var(--bord);border-radius:12px;
  padding:18px 20px;margin-bottom:16px;box-shadow:0 1px 2px rgba(16,32,64,.04)}
.carte>h2{margin:0 0 3px;font-size:13.5px;text-transform:uppercase;letter-spacing:.6px;color:var(--bleu)}
.carte>p.sous{margin:0 0 14px;color:var(--doux);font-size:12.5px}
.deux{display:grid;grid-template-columns:1.35fr 1fr;gap:16px;align-items:start}
@media(max-width:960px){.deux{grid-template-columns:1fr}}
.outils{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:0 0 12px}
input[type=search],select{font-family:inherit;font-size:13px;padding:7px 10px;border-radius:8px;
  border:1px solid var(--bord);background:#fff;color:var(--texte)}
input[type=search]{flex:1 1 260px;min-width:180px}
input[type=search]:focus,select:focus{outline:2px solid var(--accent-2);border-color:var(--accent)}
.filtre{border:1px solid var(--bord);background:#fff;font-family:inherit;font-size:12px;
  padding:6px 11px;border-radius:99px;cursor:pointer;color:var(--doux)}
.filtre:hover{border-color:#c3d2e8;color:var(--bleu)}
.filtre.actif{background:var(--bleu);border-color:var(--bleu);color:#fff}
.filtre b{font-weight:650;margin-left:5px;opacity:.85}
table{width:100%;border-collapse:collapse;font-size:12.5px}
th{background:#f1f4fa;color:var(--bleu);text-align:left;font-size:10.5px;
  text-transform:uppercase;letter-spacing:.5px;padding:8px 10px;
  border-bottom:1px solid var(--bord);white-space:nowrap}
.pile th{position:sticky;top:0;z-index:5;box-shadow:0 1px 0 var(--bord)}
td{padding:8px 10px;border-bottom:1px solid #eef1f5;vertical-align:top}
tbody tr:hover{background:#fafcff}
.pile{max-height:560px;overflow:auto;border:1px solid var(--bord);border-radius:10px}
.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
tr.ajout{background:var(--vert-bg)} tr.ajout td{border-bottom:1px solid var(--vert-bord)}
tr.ajout td:first-child{box-shadow:inset 3px 0 0 #2e7d46}
tr.non-couverte{background:var(--rouge-bg)}
tr.modifiee{background:var(--ambre-bg)}
.badge{display:inline-block;padding:2px 8px;border-radius:99px;font-size:10.5px;font-weight:650;
  white-space:nowrap;border:1px solid transparent}
.b-bloquant{background:var(--rouge-bg);color:var(--rouge);border-color:var(--rouge-bord)}
.b-majeur{background:var(--ambre-bg);color:var(--ambre);border-color:var(--ambre-bord)}
.b-mineur{background:var(--gris);color:#4a5563;border-color:#dde2e9}
.b-information{background:var(--accent-2);color:var(--bleu);border-color:#cdd9f4}
.b-ajout{background:var(--vert-bg);color:var(--vert);border-color:var(--vert-bord)}
.b-neutre{background:#f1f4f8;color:var(--doux);border-color:var(--bord)}
.b-ok{background:var(--vert-bg);color:var(--vert);border-color:var(--vert-bord)}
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
.jauge i{display:block;height:100%;border-radius:99px}
.legende{display:flex;gap:16px;flex-wrap:wrap;font-size:12px;color:var(--doux);margin-top:10px}
.legende span{display:flex;align-items:center;gap:7px}
.pastille{width:14px;height:14px;border-radius:4px;border:1px solid rgba(0,0,0,.08)}
.variante{border:1px solid var(--bord);border-radius:12px;padding:16px 18px;margin-bottom:16px;background:#fff}
.variante h3{margin:0;font-size:15px;color:var(--bleu)}
.variante .entete{display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin-bottom:4px}
.variante .desc{color:var(--doux);font-size:12.5px;margin:6px 0 14px}
.vide{color:var(--doux);font-size:13px;padding:8px 0}
footer{border-top:1px solid var(--bord);padding:22px 0 40px;color:var(--doux);font-size:12px}
footer p{margin:6px 0}
code{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:12px;
  background:#eef2f8;padding:1px 5px;border-radius:4px}
.retourbar{display:flex;gap:10px;flex-wrap:wrap;align-items:center;
  margin:0 0 14px;font-size:12.5px}
.retourbar a{display:inline-flex;align-items:center;gap:6px;padding:6px 12px;border-radius:999px;
  background:#fff;border:1px solid var(--bord);color:#1f3864;text-decoration:none;font-weight:600}
.retourbar a:hover{background:#eef3fc;border-color:#c8d6ec}
.retourbar .sep{color:var(--doux)}
.haut{position:fixed;right:18px;bottom:18px;z-index:40;display:inline-flex;gap:6px;
  align-items:center;padding:9px 14px;border-radius:999px;background:#1f3864;color:#fff;
  text-decoration:none;font-size:12.5px;font-weight:600;box-shadow:0 6px 18px rgba(13,26,46,.28)}
.haut:hover{background:#2d5189}
@media print{
  .retourbar,.haut{display:none!important}
  header.top{background:#fff;color:#000;border-bottom:1px solid #999}
  header.top .sous,.jeux,nav.tabs,.outils,footer .noprint{display:none}
  .carte,.kpi,.variante{break-inside:avoid;box-shadow:none}
  .pile{max-height:none;overflow:visible}
  .pile th{position:static}
}
"""


# --------------------------------------------------------------------------- #
# Page
# --------------------------------------------------------------------------- #
GABARIT = """<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Agent économiste TCE — rapport interactif</title>
<style>__CSS__</style>
</head>
<body>
<div id="haut"></div>
<header class="top">
  <div class="wrap">
    <div class="brand">
      <div class="logo">TCE</div>
      <div>
        <h1>Agent économiste TCE — rapport interactif</h1>
        <p class="sous">Instantané de quatre exécutions réelles : chiffrage, rapport d'analyse
        documentaire, DPGF fournie → produite, variantes. Les dossiers sans découpage en lots
        reçoivent la nomenclature de référence 0 à 17. Aucune ressource externe : ce
        fichier s'ouvre sans réseau. Les lignes insérées par l'agent sont surlignées en vert.
        Les onglets en haut de page séparent synthèse, analyse, DPGF et variantes : commencez
        par la synthèse, l'analyse explique chaque point en français.</p>
      </div>
    </div>
    <div class="jeux" id="jeux"></div>
  </div>
</header>

<nav class="tabs"><div class="wrap" id="onglets"></div></nav>

<main class="wrap">
  <div class="retourbar noprint">
    <a href="/">← Accueil du service</a>
    <a href="/#historique">Tous les travaux de la session</a>
    <a href="/guide#glossaire">Vocabulaire (glossaire)</a>
    <a href="/controles">Catalogue des contrôles</a>
    <span class="sep">page autonome : elle s'ouvre aussi sans le service, seuls ces liens
    ramènent alors vers l'accueil.</span>
  </div>
  <div id="bandeau"></div>
  <div id="vue"></div>
</main>

<footer><div class="wrap">
  <p><b>Agent économiste TCE</b> — page générée le __GENERE__. Données issues des exécutions
  du dépôt, recalculées à la génération : rien n'est saisi à la main ici.</p>
  <p>Aucun prix sans source, aucune quantité inventée : une ligne sans prix ou sans métré
  sort « à valider » et reste hors du total. Le prix de vente n'est jamais décidé par
  l'agent — frais généraux et marge sont des hypothèses d'entreprise.</p>
  <p class="noprint"><a href="#haut">↑ Haut de page</a> · <a href="/">Accueil du service</a> ·
  <a href="/guide">Guide &amp; glossaire</a> · <a href="/controles">Catalogue des contrôles</a></p>
  <p class="noprint">Pour déposer vos propres pièces : <code>PYTHONPATH=src python3 -m
  agent_chiffrage.server --port 8000</code>, puis http://localhost:8000. Pour régénérer
  cette page : <code>PYTHONPATH=src python3 tools/exporter_visualisation.py</code>.</p>
</div></footer>

<a class="haut noprint" href="#haut">↑ Haut de page</a>

<script type="application/json" id="donnees">__DONNEES__</script>
<script>__JS__</script>
</body>
</html>
"""


JS = r"""
const DONNEES = JSON.parse(document.getElementById('donnees').textContent);
const etat = {i: 0, onglet: 'synthese', gravites: new Set(), piece: 'toutes',
              q: '', statut: 'tous', ecarts: false, qDpgf: ''};

/* ---------- utilitaires ---------- */
const e = (x) => String(x === null || x === undefined ? '' : x)
  .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const euro = (x, d = 2) => (x === null || x === undefined) ? '—'
  : Number(x).toLocaleString('fr-FR', {minimumFractionDigits: d, maximumFractionDigits: d}) + ' €';
const nombre = (x, d = 2) => (x === null || x === undefined) ? '—'
  : Number(x).toLocaleString('fr-FR', {minimumFractionDigits: d, maximumFractionDigits: d});
const entier = (x) => (x === null || x === undefined) ? '—'
  : Math.round(Number(x)).toLocaleString('fr-FR');
const pct = (x, d = 2) => (x === null || x === undefined) ? '—'
  : (x > 0 ? '+' : '') + Number(x).toLocaleString('fr-FR',
      {minimumFractionDigits: d, maximumFractionDigits: d}) + ' %';
const jeu = () => DONNEES[etat.i];
const badge = (g) => `<span class="badge b-${g}">${e(g)}</span>`;
const STATUTS = {chiffre: 'chiffré', a_valider: 'à valider', chiffre_a_verifier: 'chiffré à vérifier',
                 hors_cctp: 'hors CCTP', non_chiffre: 'non chiffré', fourchette: 'fourchette seule'};
const statut = (s) => STATUTS[s] || e(String(s).replace(/_/g, ' '));
const dpgfKey = (d) => (d.lot || '') + '|' + (d.ref || '');
const refsAjoutees = () => new Set(jeu().diff.filter(d => d.nature === 'ajoutee').map(d => d.ref));

/* ---------- sélecteurs ---------- */
function rendreJeux() {
  document.getElementById('jeux').innerHTML = DONNEES.map((j, i) => `
    <button class="jeu ${i === etat.i ? 'actif' : ''}" onclick="choisirJeu(${i})">
      <b>${e(j.libelle)}</b><span>${e(j.code)} · ${entier(j.nb_chiffrees)}/${entier(j.nb_ouvrages)} lignes chiffrées · ${euro(j.total_ht, 0)}</span>
    </button>`).join('');
}
const ONGLETS = [
  ['synthese', 'Synthèse', j => null],
  ['analyse', 'Analyse documentaire', j => j.constats.length],
  ['diff', 'DPGF fournie → produite', j => j.diff.length],
  ['dpgf', 'DPGF chiffrée', j => j.dpgf.length],
  ['variantes', 'Variantes', j => j.variantes_detail.length],
  ['pieces', 'Pièces & livrables', j => j.pieces.length],
];
function rendreOnglets() {
  document.getElementById('onglets').innerHTML = ONGLETS.map(([cle, libelle, compte]) => {
    const n = compte(jeu());
    return `<button class="onglet ${etat.onglet === cle ? 'actif' : ''}" onclick="aller('${cle}')">
      ${libelle}${n === null ? '' : `<b>${n}</b>`}</button>`;
  }).join('');
}
function choisirJeu(i) { etat.i = i; etat.gravites = new Set(); etat.piece = 'toutes';
  etat.q = ''; etat.qDpgf = ''; rendreTout(); }
function aller(onglet) { etat.onglet = onglet; rendreTout();
  window.scrollTo({top: 0, behavior: 'smooth'}); }

/* ---------- vues ---------- */
function vueSynthese() {
  const j = jeu(), a = j.analyse, inc = j.incertitude_pct || 0;
  const kpis = [
    ['Total HT des lignes chiffrées', euro(j.total_ht), `phase ${j.phase} · DS + FG + marge`, 'hl', ''],
    ['Fourchette de phase', `${entier(j.total_ht * (1 - inc / 100))} – ${entier(j.total_ht * (1 + inc / 100))} €`,
     `incertitude ± ${nombre(inc, 1)} %`, '', 'sm'],
    ['Lignes chiffrées', `${entier(j.nb_chiffrees)} / ${entier(j.nb_ouvrages)}`,
     `${entier(j.nb_non_chiffrees)} à valider, hors total`, '', ''],
    ['Lignes insérées dans la DPGF', entier(a.lignes_ajoutees),
     a.lignes_ajoutees ? 'absentes de la DPGF fournie' : 'aucune : DPGF du dossier complète', a.lignes_ajoutees ? 'ok' : '', ''],
    ['Incohérences détectées', entier(a.constats),
     `${entier(a.bloquants)} bloquants · ${entier(a.majeurs)} majeurs`, a.bloquants ? 'alert' : (a.majeurs ? 'hl' : 'ok'), ''],
  ].map(([lab, val, note, cls, taille]) => `<div class="kpi ${cls}">
      <div class="lab">${lab}</div><div class="val ${taille}">${val}</div>
      <div class="note">${note}</div></div>`).join('');

  const graves = ['bloquant', 'majeur', 'mineur', 'information'];
  const compte = g => j.constats.filter(c => c.gravite === g).length;
  const total = Math.max(1, j.constats.length);
  const barres = graves.map(g => {
    const n = compte(g), coul = {bloquant: '#c0392b', majeur: '#d99b1c', mineur: '#9aa7b6',
                                information: '#2f6fed'}[g];
    return `<div style="margin-bottom:10px">
      <div style="display:flex;justify-content:space-between;font-size:12px">
        <span>${badge(g)}</span><b style="font-variant-numeric:tabular-nums">${n}</b></div>
      <div class="jauge"><i style="width:${(100 * n / total).toFixed(1)}%;background:${coul}"></i></div>
    </div>`;
  }).join('');

  const saillants = j.constats.filter(c => ['bloquant', 'majeur'].includes(c.gravite)).slice(0, 5);
  const listeSaillants = saillants.length ? saillants.map(c => `
    <div class="constat ${c.gravite}">
      <div class="t">${badge(c.gravite)}<span class="badge b-neutre">${e(c.code)}</span>
        <span class="piece">${e(c.piece)}</span></div>
      <div class="msg">${e(c.constat)}</div>
      ${c.action ? `<div class="act">Action attendue : ${e(c.action)}</div>` : ''}
    </div>`).join('') : '<p class="vide">Aucun point bloquant ni majeur : les pièces fournies sont cohérentes entre elles.</p>';

  const variantes = j.variantes_detail.length ? `<table><thead><tr><th>Variante</th>
      <th class="n">Total HT</th><th class="n">Écart / base</th><th class="n">Écart %</th>
      <th class="n">Lignes</th></tr></thead><tbody>${j.variantes_detail.map(v => `
      <tr><td style="min-width:210px">${e(v.libelle)}</td><td class="n">${euro(v.total_ht)}</td>
      <td class="n">${euro(v.ecart_ht)}</td><td class="n">${pct(v.ecart_pct)}</td>
      <td class="n">${v.lignes.length}</td></tr>`).join('')}</tbody></table>`
    : '<p class="vide">Ce dossier ne déclare pas de variante.</p>';

  const nomen = j.nomenclature || {};
  const parLot = {};
  (j.dpgf || []).forEach(o => {
    if (!parLot[o.lot]) parLot[o.lot] = {articles: 0, montant: 0};
    parLot[o.lot].articles += 1;
    parLot[o.lot].montant += (o.montant || 0);
  });
  let carteCadre = '';
  if (nomen.applique) {
    const codes = Object.keys(nomen.apres || {}).sort();
    const pMax = Math.max.apply(null, codes.map(c => (parLot[c] || {montant: 0}).montant).concat([1]));
    const corps = codes.map(c => {
      const infos = parLot[c] || {articles: 0, montant: 0};
      const lib = (nomen.nomenclature || {})[c] || '';
      const largeur = (100 * infos.montant / pMax).toFixed(1);
      return `<tr><td class="n">${e(c)}</td><td style="min-width:230px">${e(lib)}</td>
        <td class="n">${infos.articles}</td><td class="n">${euro(infos.montant)}</td>
        <td style="width:26%"><div class="jauge"><i style="width:${largeur}%;background:#2f6fed"></i></div></td></tr>`;
    }).join('');
    const avant = Object.keys(nomen.avant || {});
    const avantTxt = avant.length === 1 && avant[0] === '(vide)'
      ? `${entier(nomen.avant['(vide)'])} article(s) sans code de lot d’origine`
      : avant.map(k => `${e(k)} : ${nomen.avant[k]}`).join(', ');
    const rattacher = (nomen.non_classes || []).length
      ? nomen.non_classes.join(', ') : 'aucun';
    carteCadre = `<div class="carte" style="border-left:5px solid #d99b1c">
      <h2>Aucun découpage en lots dans le dossier : nomenclature 0 à 17 appliquée</h2>
      <p class="sous">${e(nomen.motif || '')}. Répartition d’origine des articles : ${avantTxt}.
      Le découpage obtenu : ${codes.length} lot(s) attribué(s), articles restés « à rattacher »
      (lot 99) : <b>${e(rattacher)}</b>. Le cadre est un choix de lecture : aucune quantité ni
      aucun prix n’en est déduit.</p>
      <div class="pile"><table><thead><tr><th class="n">Lot</th><th>Libellé</th>
        <th class="n">Articles</th><th class="n">Montant HT</th><th>Poids</th></tr></thead>
        <tbody>${corps}</tbody></table></div></div>`;
  } else {
    carteCadre = `<div class="carte" style="border-left:5px solid #1c7a44">
      <h2>Découpage en lots fourni par le dossier</h2>
      <p class="sous">${e(nomen.motif || 'le dossier apporte son propre découpage')}. La nomenclature
      par défaut n’est jamais substituée à un découpage existant.</p></div>`;
  }

  return `<div class="grid kpis">${kpis}</div>
  <div class="deux">
    <div class="carte">
      <h2>Points à trancher en premier</h2>
      <p class="sous">Bloquants et majeurs, dans l'ordre de gravité. Le détail complet est dans
      l'onglet « Analyse documentaire ».</p>
      <div class="constats">${listeSaillants}</div>
    </div>
    <div>
      <div class="carte">
        <h2>Répartition des constats</h2>
        <p class="sous">${entier(j.analyse.constats)} points, dont ${entier(j.analyse.bloquants)} bloquants.</p>
        ${barres}
      </div>
      <div class="carte">
        <h2>Variantes</h2>
        <p class="sous">Chaque écart est rattaché à une ligne de l'offre de base.</p>
        ${variantes}
      </div>
    </div>
  </div>
  ${carteCadre}
  <div class="carte">
    <h2>Comment tester</h2>
    <p class="sous">Cette page est un instantané. Pour faire tourner l'agent sur vos pièces :</p>
    <div class="grid" style="grid-template-columns:repeat(auto-fit,minmax(280px,1fr))">
      <div>
        <p style="margin:0 0 4px"><b>1. Service local</b></p>
        <p class="vide" style="padding:0">Déposer un DCE dans le navigateur, suivre l'exécution,
        télécharger le classeur :</p>
        <p><code>PYTHONPATH=src python3 -m agent_chiffrage.server --port 8000</code></p>
      </div>
      <div>
        <p style="margin:0 0 4px"><b>2. Ligne de commande</b></p>
        <p class="vide" style="padding:0">Rejouer un dossier de démonstration et écrire ses livrables :</p>
        <p><code>python3 -m agent_chiffrage --dossier demo_dce_incomplet --out out/demo</code></p>
      </div>
      <div>
        <p style="margin:0 0 4px"><b>3. Régénérer cette page</b></p>
        <p class="vide" style="padding:0">Après une modification du moteur ou des dossiers :</p>
        <p><code>python3 tools/exporter_visualisation.py</code></p>
      </div>
    </div>
  </div>
  <div class="carte">
    <h2>Code couleur</h2>
    <p class="sous">Le même dans le classeur Excel, la page du service et cette page.</p>
    <div class="legende">
      <span><i class="pastille" style="background:#e6f6ec;border-color:#c6e8d2"></i>ligne insérée par l'agent</span>
      <span><i class="pastille" style="background:#fff4d6;border-color:#f0dcae"></i>quantité recalculée</span>
      <span><i class="pastille" style="background:#fde8e8;border-color:#f3c9c9"></i>hors CCTP / non couverte</span>
      <span><i class="pastille" style="background:#e8effc;border-color:#cdd9f4"></i>information</span>
    </div>
  </div>`;
}

function vueAnalyse() {
  const j = jeu();
  const graves = ['bloquant', 'majeur', 'mineur', 'information'];
  const compte = g => j.constats.filter(c => c.gravite === g).length;
  const pieces = ['toutes', ...Array.from(new Set(j.constats.map(c => c.piece))).sort()];
  const filtres = [`<button class="filtre ${etat.gravites.size ? '' : 'actif'}" onclick="gravite(null)">
      toutes <b>${j.constats.length}</b></button>`]
    .concat(graves.filter(g => compte(g)).map(g => `<button class="filtre ${etat.gravites.has(g) ? 'actif' : ''}"
      onclick="gravite('${g}')">${g} <b>${compte(g)}</b></button>`)).join('');
  const q = etat.q.toLowerCase();
  const visibles = j.constats.filter(c =>
    (!etat.gravites.size || etat.gravites.has(c.gravite)) &&
    (etat.piece === 'toutes' || c.piece === etat.piece) &&
    (!q || (c.constat + ' ' + (c.detail || '') + ' ' + (c.action || '') + ' ' + c.piece)
      .toLowerCase().includes(q)));
  const cartes = visibles.map(c => `<div class="constat ${c.gravite}">
      <div class="t">${badge(c.gravite)}<span class="badge b-neutre">${e(c.code)}</span>
        <span class="piece">${e(c.piece)}</span></div>
      <div class="msg">${e(c.constat)}</div>
      ${c.detail && c.detail !== c.action ? `<div class="det">${e(c.detail)}</div>` : ''}
      ${c.action ? `<div class="act">Action attendue : ${e(c.action)}</div>` : ''}
    </div>`).join('');
  return `<div class="carte">
    <h2>Analyse documentaire</h2>
    <p class="sous">Chaque point est localisé sur une pièce (CCTP, plans, DPGF, prix,
    chiffrage, croisé), qualifié, puis suivi de l'action attendue. Les codes C01–C17 sont les
    alertes du moteur de chiffrage ; C21–C28 celles qui portent sur les documents eux-mêmes.</p>
    <div class="outils">${filtres}
      <select onchange="pieceDe(this.value)">
        ${pieces.map(p => `<option value="${e(p)}" ${etat.piece === p ? 'selected' : ''}>
          ${p === 'toutes' ? 'toutes les pièces' : e(p)}</option>`).join('')}
      </select>
      <input type="search" placeholder="rechercher un mot, une référence…" value="${e(etat.q)}"
        oninput="recherche(this.value)">
      <span class="vide" style="padding:0">${visibles.length} point(s) affiché(s)</span>
    </div>
    <div class="constats" id="liste-constats">${cartes || '<p class="vide">Aucun point pour ce filtre.</p>'}</div>
  </div>`;
}

function vueDiff() {
  const j = jeu(), ajouts = refsAjoutees();
  const classe = n => ({ajoutee: 'ajout', non_couverte: 'non-couverte',
                        quantite: 'modifiee', unite: 'modifiee'})[n] || '';
  const libelle = n => ({ajoutee: '<span class="badge b-ajout">ligne insérée</span>',
                         non_couverte: '<span class="badge b-bloquant">non couverte</span>',
                         quantite: '<span class="badge b-majeur">quantité divergente</span>',
                         unite: '<span class="badge b-majeur">unité divergente</span>',
                         conforme: '<span class="badge b-neutre">conforme</span>'})[n] || e(n);
  const lignes = j.diff
    .filter(d => !etat.ecarts || d.nature !== 'conforme')
    .map(d => `<tr class="${classe(d.nature)}">
      <td style="font-family:ui-monospace,monospace">${e(d.ref)}</td>
      <td>${e(d.designation)}</td>
      <td>${libelle(d.nature)}</td>
      <td class="n">${nombre(d.qte_fournie)}</td>
      <td class="n">${nombre(d.qte_agent)}</td>
      <td class="n">${nombre(d.ecart)}</td>
      <td class="n">${d.ecart_pct === null || d.ecart_pct === undefined ? '' : pct(d.ecart_pct, 1)}</td>
      <td class="n">${d.montant ? euro(d.montant) : ''}</td>
      <td style="color:var(--doux)">${e(d.commentaire)}</td></tr>`).join('');
  const nbAjouts = j.diff.filter(d => d.nature === 'ajoutee').length;
  const nbNonCouvertes = j.diff.filter(d => d.nature === 'non_couverte').length;
  return `<div class="carte">
    <h2>DPGF fournie → DPGF produite</h2>
    <p class="sous">${nbAjouts} ligne(s) absente(s) de la DPGF du dossier ont été insérées par
    l'agent (surlignées en vert) ; ${nbNonCouvertes} ligne(s) de la DPGF n'ont pas d'article
    au CCTP (en rouge).</p>
    <div class="outils">
      <button class="filtre ${etat.ecarts ? 'actif' : ''}" onclick="basculerEcarts()">
        ne montrer que les écarts</button>
      <span class="vide" style="padding:0">${lignes ? (etat.ecarts ? lignes.split('<tr').length - 1 : j.diff.length) : 0} ligne(s) affichée(s) sur ${j.diff.length}</span>
    </div>
    ${j.diff.length ? `<div class="pile"><table><thead><tr><th>Réf.</th><th>Désignation</th>
      <th>Nature</th><th class="n">Qté fournie</th><th class="n">Qté agent</th>
      <th class="n">Écart</th><th class="n">Écart %</th><th class="n">Montant agent</th>
      <th>Commentaire</th></tr></thead><tbody>${lignes}</tbody></table></div>`
    : `<p class="vide">Aucune DPGF n'a été fournie avec ce dossier : il n'y a pas de
       comparaison possible, donc pas de ligne insérée à signaler.</p>`}
  </div>`;
}

function vueDpgf() {
  const j = jeu(), ajouts = refsAjoutees(), q = etat.qDpgf.toLowerCase();
  const statuts = ['tous', 'chiffre', 'chiffre_a_verifier', 'a_valider'];
  const lignes = j.dpgf.filter(d =>
    (etat.statut === 'tous' || d.statut === etat.statut) &&
    (!q || (d.designation + ' ' + d.ref + ' ' + (d.source || '')).toLowerCase().includes(q)));
  const total = lignes.reduce((s, d) => s + (d.montant || 0), 0);
  const corps = lignes.map(d => `<tr class="${ajouts.has(d.ref) ? 'ajout' : ''}">
      <td>${e(d.lot)}</td>
      <td style="font-family:ui-monospace,monospace">${e(d.ref)}</td>
      <td>${e(d.designation)}</td>
      <td>${e(d.unite)}</td>
      <td class="n">${nombre(d.quantite)}</td>
      <td class="n">${d.pu ? euro(d.pu) : '—'}</td>
      <td class="n">${d.montant ? euro(d.montant) : '—'}</td>
      <td><span class="badge ${d.statut === 'chiffre' ? 'b-information' :
        (d.ref && ajouts.has(d.ref) ? 'b-ajout' : 'b-majeur')}">${statut(d.statut)}</span></td>
      <td style="color:var(--doux)">${e((d.source || '').slice(0, 90))}</td></tr>`).join('');
  return `<div class="carte">
    <h2>DPGF chiffrée</h2>
    <p class="sous">Quantités issues de la feuille Métré, prix issus de la feuille Ressources :
    dans le classeur, tout est formule. Ici, les valeurs calculées par le moteur.</p>
    <div class="outils">
      <select onchange="statutDe(this.value)">${statuts.map(s => `<option value="${s}"
        ${etat.statut === s ? 'selected' : ''}>${s === 'tous' ? 'tous les statuts' : statut(s)}</option>`).join('')}</select>
      <input type="search" placeholder="filtrer une ligne, une référence…" value="${e(etat.qDpgf)}"
        oninput="rechercheDpgf(this.value)">
      <span class="vide" style="padding:0">${lignes.length} ligne(s) · ${euro(total)} HT</span>
    </div>
    <div class="pile"><table><thead><tr><th>Lot</th><th>Réf.</th><th>Désignation</th><th>U</th>
      <th class="n">Quantité</th><th class="n">P.U. vente</th><th class="n">Montant HT</th>
      <th>Statut</th><th>Source du prix</th></tr></thead><tbody>${corps}</tbody></table></div>
  </div>`;
}

function vueVariantes() {
  const j = jeu();
  if (!j.variantes_detail.length) {
    return `<div class="carte"><h2>Variantes</h2>
      <p class="vide">Ce dossier ne déclare aucune variante. Une variante se décrit dans
      <code>variantes.csv</code> (actions <code>substituer</code>, <code>ajouter</code>,
      <code>supprimer</code>) et se présente avec le même niveau de preuve que l'offre de base.</p></div>`;
  }
  const blocs = j.variantes_detail.map(v => {
    const lignes = v.lignes.map(l => `<tr class="${l.nature === 'ajoutee' ? 'ajout' :
        (l.nature === 'substituee' ? 'modifiee' : 'non-couverte')}">
      <td style="font-family:ui-monospace,monospace">${e(l.ref)}</td>
      <td>${e(l.designation)}</td>
      <td>${l.nature === 'ajoutee' ? '<span class="badge b-ajout">AJOUT variante</span>'
        : e(l.nature)}</td>
      <td class="n">${nombre(l.quantite)}</td>
      <td class="n">${l.pu_base ? euro(l.pu_base) : '—'}</td>
      <td class="n">${l.pu_variante ? euro(l.pu_variante) : '—'}</td>
      <td class="n">${l.montant_base ? euro(l.montant_base) : '—'}</td>
      <td class="n">${l.montant_variante ? euro(l.montant_variante) : '—'}</td>
      <td class="n"><b>${euro(l.ecart)}</b></td>
      <td style="color:var(--doux)">${e(l.commentaire)}</td></tr>`).join('');
    return `<div class="variante">
      <div class="entete">
        <h3>${e(v.libelle)}</h3><span class="badge b-neutre">${e(v.code)}</span>
        <span class="badge ${v.ecart_ht > 0 ? 'b-majeur' : 'b-ok'}">${euro(v.total_ht)} ·
          ${euro(v.ecart_ht)} (${pct(v.ecart_pct, 1)})</span>
      </div>
      ${v.description ? `<p class="desc">${e(v.description)}</p>` : '<div style="height:10px"></div>'}
      <div class="pile"><table><thead><tr><th>Réf.</th><th>Désignation</th><th>Nature</th>
        <th class="n">Qté</th><th class="n">P.U. base</th><th class="n">P.U. variante</th>
        <th class="n">Montant base</th><th class="n">Montant variante</th><th class="n">Écart</th>
        <th>Commentaire</th></tr></thead><tbody>${lignes}</tbody></table></div>
    </div>`;
  }).join('');
  return `<div class="carte"><h2>Variantes présentées</h2>
    <p class="sous">Une variante est une transformation déclarée de l'offre de base : chaque
    écart est rattaché à une ligne. Les lignes ajoutées par la variante sont surlignées en vert.</p></div>
    ${blocs}`;
}

function vuePieces() {
  const j = jeu();
  const pieces = j.pieces.map(p => `<tr>
    <td>${e(p.nom)}</td><td>${e(p.type)}</td>
    <td class="n">${(p.octets / 1024).toFixed(0)} Ko${p.pages ? ` · ${p.pages} p.` : ''}</td>
    <td>${p.lisible ? '<span class="badge b-ok">exploitée</span>' :
                     '<span class="badge b-majeur">non exploitée</span>'}</td>
    <td style="color:var(--doux)">${e((p.extrait || p.avertissement || '').slice(0, 180))}</td>
  </tr>`).join('');
  const livres = j.livrables.map(f => `<tr><td>${e(f.nom)}</td><td>${e(f.type)}</td>
    <td class="n">${(f.octets / 1024).toFixed(0)} Ko</td></tr>`).join('');
  return `<div class="deux">
    <div class="carte">
      <h2>Pièces du dossier</h2>
      <p class="sous">Aucune pièce n'est supposée lisible : ce qui n'a pas pu être exploité est dit.</p>
      <div class="pile"><table><thead><tr><th>Pièce</th><th>Type</th><th class="n">Volume</th>
        <th>Exploitée</th><th>Extrait lu / motif</th></tr></thead><tbody>${pieces}</tbody></table></div>
    </div>
    <div class="carte">
      <h2>Livrables produits</h2>
      <p class="sous">Écrits à chaque exécution. Téléchargeables depuis le service local.</p>
      <div class="pile"><table><thead><tr><th>Fichier</th><th>Type</th><th class="n">Taille</th>
        </tr></thead><tbody>${livres}</tbody></table></div>
    </div>
  </div>`;
}

/* ---------- rendu ---------- */
function rendreTout() {
  const j = jeu();
  rendreJeux(); rendreOnglets();
  document.getElementById('bandeau').innerHTML = `<div class="bandeau">
    <b>${e(j.libelle)}</b><span>${e(j.note)}</span>
    <span style="margin-left:auto">${e(j.projet)} · lecture du CCTP : ${e(j.provider)}
    ${j.duree_s ? ` · exécution ${nombre(j.duree_s, 1)} s` : ''}</span>
    <button class="filtre" onclick="window.print()" title="Imprimer ou enregistrer en PDF">imprimer</button>
    </div>`;
  const vues = {synthese: vueSynthese, analyse: vueAnalyse, diff: vueDiff, dpgf: vueDpgf,
                variantes: vueVariantes, pieces: vuePieces};
  document.getElementById('vue').innerHTML = vues[etat.onglet]();
}

/* ---------- interactions ---------- */
function gravite(g) {
  if (g === null) etat.gravites = new Set();
  else if (etat.gravites.has(g)) etat.gravites.delete(g);
  else etat.gravites.add(g);
  rendreTout();
}
function pieceDe(p) { etat.piece = p; rendreTout(); }
function recherche(v) {
  etat.q = v; rendreTout();
  const champ = document.querySelector('input[type=search]');
  if (champ) { champ.focus(); champ.setSelectionRange(v.length, v.length); }
}
function rechercheDpgf(v) {
  etat.qDpgf = v; rendreTout();
  const champs = document.querySelectorAll('input[type=search]');
  const champ = champs[champs.length - 1];
  if (champ) { champ.focus(); champ.setSelectionRange(v.length, v.length); }
}
function statutDe(s) { etat.statut = s; rendreTout(); }
function basculerEcarts() { etat.ecarts = !etat.ecarts; rendreTout(); }

rendreTout();
"""
