"""Habillage commun des pages (service local, rapport, page de visualisation).

Un seul jeu de styles et de composants pour toutes les surfaces HTML du projet :
page d'accueil du service, page de résultat, pages de message, rapport autonome et
page de visualisation. Aucune ressource externe (ni police, ni CDN) : tout tient dans
le document, l'aperçu fonctionne hors réseau.

Les textes sont écrits pour deux lecteurs : l'économiste qui cherche une valeur, et
la personne extérieure au BTP qui a besoin d'une phrase en français courant. Chaque
indicateur peut donc porter une ligne « en clair », et le vocabulaire est défini dans
un glossaire repris en pied de page.
"""
from __future__ import annotations

from . import __version__

# --------------------------------------------------------------------------- #
# Palette et styles
# --------------------------------------------------------------------------- #
CSS = r"""
:root{
  --ink:#0c1526; --ink-2:#243349; --muted:#5b6b84; --muted-2:#8492a6;
  --bg:#f5f7fc; --surface:#fff; --surface-2:#fbfcff; --line:#e3e9f3; --line-2:#eef2f9;
  --primary:#2b5cf6; --primary-dark:#1b3fbd; --primary-soft:#eaefff;
  --teal:#0f766e; --teal-soft:#e6f6f3; --teal-line:#bfe4de;
  --amber:#a2540a; --amber-soft:#fff3e2; --amber-line:#f3d9b0;
  --red:#b3261e; --red-soft:#fdeceb; --red-line:#f5c7c3;
  --violet:#6d28d9; --violet-soft:#f1ecfe;
  --r:16px; --r-sm:10px;
  --shadow:0 1px 2px rgba(12,21,38,.05), 0 10px 28px -18px rgba(12,21,38,.35);
  --shadow-hi:0 2px 6px rgba(12,21,38,.08), 0 18px 40px -22px rgba(12,21,38,.45);
}
*{box-sizing:border-box}
html{scroll-behavior:smooth;scroll-padding-top:86px}
body{margin:0;background:var(--bg);color:var(--ink);line-height:1.55;font-size:14.5px;
  font-family:"Inter","Segoe UI",system-ui,-apple-system,"Helvetica Neue",Arial,sans-serif;
  -webkit-font-smoothing:antialiased}
a{color:var(--primary);text-decoration:none}
a:hover{text-decoration:underline}
h1,h2,h3,h4{letter-spacing:-.01em;line-height:1.25}
code,.mono{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:12.5px}
.shell{max-width:1200px;margin:0 auto;padding:0 22px}
.shell-narrow{max-width:880px;margin:0 auto;padding:0 22px}

/* ---- barre supérieure ---- */
header.top{position:sticky;top:0;z-index:40;background:rgba(255,255,255,.92);
  backdrop-filter:saturate(180%) blur(12px);border-bottom:1px solid var(--line)}
.top-in{display:flex;align-items:center;gap:16px;height:62px}
.logo{flex:0 0 auto;width:42px;height:34px;border-radius:9px;display:grid;place-items:center;
  background:linear-gradient(135deg,var(--primary),var(--primary-dark));color:#fff;
  font-weight:800;font-size:11.5px;letter-spacing:.6px}
.marque{font-weight:700;font-size:15px;color:var(--ink)}
.marque small{display:block;font-weight:500;font-size:11.5px;color:var(--muted-2);
  letter-spacing:.02em}
nav.top-nav{margin-left:auto;display:flex;align-items:center;gap:6px;flex-wrap:wrap}
nav.top-nav a{color:var(--ink-2);font-size:13px;font-weight:550;padding:7px 11px;border-radius:99px}
nav.top-nav a:hover{background:var(--primary-soft);color:var(--primary-dark);text-decoration:none}
nav.top-nav a.actif{background:var(--primary);color:#fff}
.retour{display:inline-flex;align-items:center;gap:7px;font-size:13px;font-weight:600;
  color:var(--ink-2);background:var(--surface);border:1px solid var(--line);
  padding:7px 13px;border-radius:99px}
.retour:hover{border-color:#c4d2ea;color:var(--primary-dark);text-decoration:none}
.retour svg{width:14px;height:14px}

/* ---- fil d'ariane ---- */
.fil{padding:14px 0 0;font-size:12.5px;color:var(--muted-2)}
.fil a{color:var(--muted)}
.fil span.sep{margin:0 7px;opacity:.6}
.fil b{color:var(--ink-2);font-weight:600}

/* ---- héros ---- */
.hero{position:relative;overflow:hidden;color:#fff;
  background:radial-gradient(120% 140% at 8% 0%,#274ec9 0%,#152a63 46%,#0b1428 100%);
  padding:54px 0 60px}
.hero:after{content:"";position:absolute;inset:0;pointer-events:none;opacity:.5;
  background:radial-gradient(60% 60% at 88% 12%,rgba(43,92,246,.55),transparent 70%),
             radial-gradient(50% 50% at 78% 92%,rgba(15,118,110,.45),transparent 72%)}
.hero .shell{position:relative;z-index:1}
.hero .eyebrow{display:inline-flex;align-items:center;gap:8px;font-size:11.5px;
  letter-spacing:.14em;text-transform:uppercase;color:#c7d8ff;
  border:1px solid rgba(255,255,255,.28);border-radius:99px;padding:5px 12px}
.hero h1{font-size:36px;margin:18px 0 12px;max-width:19ch;font-weight:750}
.hero p.accroche{font-size:16px;max-width:62ch;color:#dbe5fb;margin:0}
.hero .actions{display:flex;gap:12px;flex-wrap:wrap;margin-top:24px}
.hero .gages{display:flex;gap:8px;flex-wrap:wrap;margin-top:22px;font-size:12.5px;color:#c3d4f5}
.hero .gages span{border:1px solid rgba(255,255,255,.22);border-radius:99px;padding:5px 11px}
.hero .vitrine{margin-top:30px;display:grid;grid-template-columns:1.1fr .9fr;gap:16px}
@media(max-width:900px){.hero h1{font-size:28px}.hero .vitrine{grid-template-columns:1fr}}
.hero .panneau{background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.18);
  border-radius:var(--r);padding:16px 18px;backdrop-filter:blur(4px)}
.hero .panneau .t{font-size:11px;letter-spacing:.12em;text-transform:uppercase;color:#a9c1ee}
.hero .panneau .v{font-size:26px;font-weight:750;margin-top:4px;font-variant-numeric:tabular-nums}
.hero .panneau .n{font-size:12px;color:#b9cbea;margin-top:2px}
.hero table{font-size:12.5px;color:#e8eefb}
.hero th{background:transparent;color:#a9c1ee;border-bottom:1px solid rgba(255,255,255,.18)}
.hero td{border-bottom:1px solid rgba(255,255,255,.1)}

/* ---- boutons ---- */
.btn{display:inline-flex;align-items:center;gap:9px;border:1px solid var(--primary);
  background:var(--primary);color:#fff;padding:11px 19px;border-radius:11px;
  font-weight:650;font-size:14px;cursor:pointer;transition:.15s;font-family:inherit}
.btn:hover{background:var(--primary-dark);border-color:var(--primary-dark);text-decoration:none;
  transform:translateY(-1px);box-shadow:var(--shadow)}
.btn.ghost{background:var(--surface);color:var(--ink-2);border-color:var(--line)}
.btn.ghost:hover{background:var(--primary-soft);color:var(--primary-dark);border-color:#c4d2ea}
.btn.light{background:#fff;color:#152a63;border-color:#fff}
.btn.light:hover{background:#eef2ff;border-color:#fff;color:#152a63}
.btn.ligne{background:transparent;color:#fff;border-color:rgba(255,255,255,.5)}
.btn.ligne:hover{background:rgba(255,255,255,.12);border-color:#fff}
.btn.sm{padding:7px 13px;font-size:12.5px;border-radius:9px}
.btn:disabled{opacity:.5;cursor:not-allowed;transform:none;box-shadow:none}
.btn svg{width:15px;height:15px}

/* ---- sections ---- */
main{padding:30px 0 70px}
.section{margin:0 0 30px}
.section>h2{font-size:20px;margin:0 0 4px}
.section>p.sous{margin:0 0 18px;color:var(--muted);font-size:13.5px;max-width:78ch}
.eyebrow-s{font-size:11.5px;letter-spacing:.14em;text-transform:uppercase;color:var(--primary);
  font-weight:700;margin-bottom:6px}
.card{background:var(--surface);border:1px solid var(--line);border-radius:var(--r);
  padding:20px 22px;box-shadow:var(--shadow)}
.card>h2,.card>h3{margin:0 0 4px;font-size:15.5px}
.card>p.sub{margin:0 0 16px;color:var(--muted);font-size:13px;max-width:90ch}
.grid{display:grid;gap:14px}
.c2{grid-template-columns:repeat(auto-fit,minmax(320px,1fr))}
.c3{grid-template-columns:repeat(auto-fit,minmax(240px,1fr))}
.c4{grid-template-columns:repeat(auto-fit,minmax(196px,1fr))}
.sommaire-layout{display:grid;grid-template-columns:212px minmax(0,1fr);gap:26px;align-items:start}
@media(max-width:980px){.sommaire-layout{grid-template-columns:1fr}.toc{display:none}}

/* ---- tuiles / étapes ---- */
.tuile{background:var(--surface);border:1px solid var(--line);border-radius:var(--r);
  padding:18px 20px;box-shadow:var(--shadow);transition:.16s}
.tuile:hover{box-shadow:var(--shadow-hi);transform:translateY(-1px)}
.tuile .t{font-weight:650;font-size:14.5px}
.tuile .d{color:var(--muted);font-size:13px;margin-top:6px}
.etapes{counter-reset:etape;display:grid;gap:14px;
  grid-template-columns:repeat(auto-fit,minmax(260px,1fr))}
.etape{position:relative;background:var(--surface);border:1px solid var(--line);
  border-radius:var(--r);padding:22px 20px 20px;box-shadow:var(--shadow)}
.etape .num{width:32px;height:32px;border-radius:10px;display:grid;place-items:center;
  background:var(--primary-soft);color:var(--primary-dark);font-weight:800;font-size:14px;
  margin-bottom:12px}
.etape h3{margin:0 0 6px;font-size:15px}
.etape p{margin:0;color:var(--muted);font-size:13px}
.etape .qui{display:block;margin-top:10px;font-size:11.5px;text-transform:uppercase;
  letter-spacing:.08em;color:var(--primary);font-weight:700}

/* ---- KPI ---- */
.kpis{display:grid;gap:14px;grid-template-columns:repeat(auto-fit,minmax(228px,1fr))}
.kpi{background:var(--surface);border:1px solid var(--line);border-radius:var(--r);
  padding:16px 18px;box-shadow:var(--shadow);position:relative}
.kpi .lab{font-size:11px;text-transform:uppercase;letter-spacing:.09em;color:var(--muted-2);
  font-weight:700;display:flex;align-items:center;gap:6px}
.kpi .val{font-size:25px;font-weight:750;margin-top:7px;font-variant-numeric:tabular-nums;
  line-height:1.2;letter-spacing:-.02em}
.kpi .val.sm{font-size:18px}
.kpi .note{font-size:12.5px;color:var(--muted);margin-top:4px}
.kpi .clair{font-size:12px;color:var(--ink-2);background:var(--surface-2);
  border:1px dashed var(--line);border-radius:8px;padding:7px 9px;margin-top:10px}
.kpi .clair b{color:var(--primary-dark)}
.kpi.hl{background:linear-gradient(180deg,#f6f9ff,#fff);border-color:#cfdcfb}
.kpi.ok{border-left:4px solid var(--teal)}
.kpi.alert{border-left:4px solid var(--red)}
.kpi.warn{border-left:4px solid var(--amber)}

/* ---- badges, puces ---- */
.badge{display:inline-block;padding:2.5px 9px;border-radius:99px;font-size:11px;
  font-weight:700;white-space:nowrap;border:1px solid transparent;letter-spacing:.01em}
.b-bloquant{background:var(--red-soft);color:var(--red);border-color:var(--red-line)}
.b-majeur{background:var(--amber-soft);color:var(--amber);border-color:var(--amber-line)}
.b-mineur{background:#eef1f6;color:#4a566b;border-color:#dde3ec}
.b-information{background:var(--primary-soft);color:var(--primary-dark);border-color:#cfdcfb}
.b-ajout{background:var(--teal-soft);color:var(--teal);border-color:var(--teal-line)}
.b-neutre{background:#f2f5fa;color:var(--muted);border-color:var(--line)}
.b-ok{background:var(--teal-soft);color:var(--teal);border-color:var(--teal-line)}
.puces{display:flex;gap:8px;flex-wrap:wrap}
.puce{background:var(--surface);border:1px solid var(--line);border-radius:99px;
  padding:6px 12px;font-size:12.5px;color:var(--muted)}
.puce b{color:var(--ink)}

/* ---- tableaux ---- */
.tableau{overflow:auto;border:1px solid var(--line);border-radius:12px;background:var(--surface)}
.tableau.court{max-height:540px}
/* tableaux a nombreuses colonnes : entetes sur deux lignes plutot qu'un debordement */
.tableau.ajuste table{font-size:12.5px}
.tableau.ajuste th{white-space:normal;line-height:1.25;padding:8px 9px}
.tableau.ajuste td{padding:9px}
table{width:100%;border-collapse:collapse;font-size:13px}
th{position:sticky;top:0;background:#f3f6fc;color:var(--ink-2);text-align:left;font-size:11px;
  text-transform:uppercase;letter-spacing:.06em;padding:10px 11px;border-bottom:1px solid var(--line);
  z-index:2;font-weight:700}
td{padding:10px 11px;border-bottom:1px solid var(--line-2);vertical-align:top}
tbody tr:hover{background:#fafcff}
.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
tr.ajout{background:var(--teal-soft)}
tr.ajout td:first-child{box-shadow:inset 3px 0 0 #0f766e}
tr.non-couverte{background:var(--red-soft)}
tr.modifiee{background:var(--amber-soft)}

/* ---- constats ---- */
.constats{display:grid;gap:10px}
.constat{border:1px solid var(--line);border-left:4px solid #cbd5e4;border-radius:12px;
  padding:13px 15px;background:var(--surface)}
.constat.bloquant{border-left-color:var(--red)}
.constat.majeur{border-left-color:#d99b1c}
.constat.mineur{border-left-color:#9aa7b6}
.constat.information{border-left-color:var(--primary)}
.constat.ok{border-left-color:var(--teal)}
.constat.etat-dossier{background:var(--surface);padding:16px 18px}
.constat .t{display:flex;gap:9px;align-items:center;flex-wrap:wrap}
.constat .piece{font-size:11px;color:var(--muted-2);text-transform:uppercase;letter-spacing:.06em}
.constat .msg{margin-top:7px;font-weight:650}
.constat .det{margin-top:4px;color:var(--muted);font-size:13px}
.constat .act{margin-top:7px;font-size:12.5px;color:var(--primary-dark);
  background:var(--primary-soft);border-radius:8px;padding:6px 9px;display:inline-block}

/* ---- sommaire latéral ---- */
.toc{position:sticky;top:82px;font-size:13px}
.toc .t{font-size:11px;text-transform:uppercase;letter-spacing:.1em;color:var(--muted-2);
  font-weight:700;margin-bottom:8px}
.toc a{display:block;padding:7px 11px;border-radius:9px;color:var(--ink-2);margin-bottom:2px}
.toc a:hover{background:var(--primary-soft);color:var(--primary-dark);text-decoration:none}
.toc a b{font-weight:700}

/* ---- glossaire, FAQ, limites ---- */
.glossaire{display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(268px,1fr))}
.terme{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:14px 16px}
.terme .t{font-weight:700;font-size:13.5px;display:flex;align-items:center;gap:8px}
.terme .t .abbr{font-size:10.5px;text-transform:uppercase;letter-spacing:.08em;
  background:var(--primary-soft);color:var(--primary-dark);border-radius:6px;padding:2px 6px}
.terme p{margin:6px 0 0;font-size:12.8px;color:var(--muted)}
details.faq{background:var(--surface);border:1px solid var(--line);border-radius:12px;
  padding:0;margin-bottom:10px;overflow:hidden}
details.faq summary{cursor:pointer;padding:14px 18px;font-weight:600;font-size:13.8px;
  list-style:none;display:flex;justify-content:space-between;gap:12px;align-items:center}
details.faq summary::-webkit-details-marker{display:none}
details.faq summary:after{content:"+";font-weight:700;color:var(--primary);font-size:18px}
details.faq[open] summary:after{content:"–"}
details.faq .corps{padding:0 18px 16px;color:var(--muted);font-size:13px}
.duo{display:grid;gap:14px;grid-template-columns:1fr 1fr}
@media(max-width:760px){.duo{grid-template-columns:1fr}}
.liste{list-style:none;padding:0;margin:0;display:grid;gap:8px}
.liste li{display:flex;gap:9px;font-size:13px;color:var(--ink-2)}
.liste li:before{content:"✓";color:var(--teal);font-weight:800;flex:0 0 auto}
.liste.non li:before{content:"—";color:var(--muted-2)}

/* ---- dépôt ---- */
.depot{border:2px dashed #b9c9e2;border-radius:var(--r);padding:30px;text-align:center;
  background:var(--surface-2);transition:.15s;display:block;cursor:pointer}
.depot.hot{border-color:var(--primary);background:var(--primary-soft)}
.depot .big{font-size:15.5px;font-weight:700;color:var(--ink)}
.depot .hint{color:var(--muted);font-size:12.5px;margin-top:6px}
.files{list-style:none;padding:0;margin:14px 0 0;display:grid;gap:6px}
.files li{display:flex;justify-content:space-between;gap:10px;background:var(--surface);
  border:1px solid var(--line);border-radius:9px;padding:8px 11px;font-size:13px}
.progress{height:8px;background:#e6ecf7;border-radius:99px;overflow:hidden;margin-top:14px}
.progress i{display:block;height:100%;background:linear-gradient(90deg,var(--primary),#7aa2ff);
  width:0;transition:width .4s}
.champ{display:block;font-size:12.5px;color:var(--muted);font-weight:600}
select,input[type=text],input[type=search]{font-family:inherit;font-size:13.5px;color:var(--ink);
  padding:9px 11px;border:1px solid var(--line);border-radius:9px;background:var(--surface)}
select:focus,input:focus{outline:2px solid var(--primary-soft);border-color:var(--primary)}

/* ---- divers ---- */
.muted{color:var(--muted);font-size:12.5px}
.actions{display:flex;gap:10px;flex-wrap:wrap;align-items:center}
.sep{height:1px;background:var(--line);margin:22px 0}
.note-bas{background:var(--surface-2);border:1px solid var(--line);border-left:4px solid var(--primary);
  border-radius:10px;padding:12px 15px;font-size:13px;color:var(--ink-2)}
.note-bas.ambre{border-left-color:var(--amber);background:var(--amber-soft)}
.note-bas.vert{border-left-color:var(--teal);background:var(--teal-soft)}
.retour-haut{position:fixed;right:22px;bottom:22px;z-index:30;background:var(--surface);
  border:1px solid var(--line);border-radius:99px;padding:10px 15px;font-size:12.5px;
  font-weight:650;color:var(--ink-2);box-shadow:var(--shadow)}
.retour-haut:hover{color:var(--primary-dark);border-color:#c4d2ea;text-decoration:none}
footer.pied{background:#fff;border-top:1px solid var(--line);padding:26px 0 40px;
  color:var(--muted);font-size:12.5px}
footer.pied .ligne{display:flex;gap:18px;flex-wrap:wrap;justify-content:space-between}
footer.pied a{color:var(--ink-2)}
@media print{
  header.top,nav.top-nav,.toc,.retour-haut,footer.pied,.btn,.actions{display:none!important}
  body{background:#fff;font-size:11px}
  .card,.tuile,.kpi{box-shadow:none;border-color:#bbb}
  .tableau{border-color:#bbb}
  a[href^="/"]:after{content:""}
}
"""


# --------------------------------------------------------------------------- #
# Lexique : les mots du chiffrage, expliqués sans jargon
# --------------------------------------------------------------------------- #
GLOSSAIRE: list[tuple[str, str, str]] = [
    ("Relevé sur plan", "Ce que l'on mesure en dessinant sur les plans",
     "Contours de pièces, linéaires de cloisons, ouvertures, équipements : la matière première "
     "du métré. Ici, le relevé se fait en traçant sur le plan affiché, et chaque quantité reste "
     "rattachée au contour qui l'a produite."),
    ("Calibrer l'échelle", "Donner une longueur réelle à deux points du plan",
     "Un PDF ne dit pas toujours son échelle, et un plan scanné ne la dit jamais. On trace un "
     "segment sur une cote connue, on saisit la longueur réelle : l'agent en déduit combien de "
     "pixels valent un mètre. Sans cette étape, les surfaces seraient fausses."),
    ("Murs nets", "Surface de murs à peindre ou à habiller, ouvertures déduites",
     "Le périmètre du local moins la largeur des portes et fenêtres, multiplié par la hauteur "
     "sous plafond, puis diminué de la surface des ouvertures. C'est la surface que l'entreprise "
     "peint réellement."),
    ("Utilités du chiffrage", "Ce que le local consomme : éclairage, prises, eau, ventilation",
     "Équipements relevés sur le plan (points lumineux, prises, appareils sanitaires, bouches) "
     "et dotations attendues pour un type de local donné. L'écart entre les deux, c'est la liste "
     "des questions à poser au maître d'œuvre."),
    ("DCE", "Dossier de consultation des entreprises",
     "Le dossier envoyé aux entreprises pour qu'elles chiffrent leur offre : pièces écrites "
     "(CCTP, DPGF) et pièces graphiques (plans)."),
    ("CCTP", "Cahier des clauses techniques particulières",
     "Le texte qui décrit les travaux article par article : ce qu'il faut faire, dans quelle "
     "unité on le mesure, comment on le compte."),
    ("DPGF", "Décomposition du prix global et forfaitaire",
     "Le tableau que l'entreprise remplit : un article par ligne, une quantité, un prix "
     "unitaire, un total. C'est la sortie principale de l'agent."),
    ("Métré", "",
     "Le calcul des quantités à partir des plans : surfaces, longueurs, nombres d'ouvrages. "
     "Chaque quantité de l'agent est tracée jusqu'à l'élément de plan qui la produit."),
    ("Lot", "",
     "Un métier regroupé : gros œuvre, façades, plâtrerie, électricité… Le découpage en lots "
     "sert à consulter et à payer séparément chaque entreprise."),
    ("DS", "Déboursé sec",
     "Le coût direct d'un ouvrage : fournitures + main-d'œuvre + matériel, sans frais "
     "généraux ni marge."),
    ("FG", "Frais généraux",
     "Les frais de structure de l'entreprise (bureau, encadrement, assurances), exprimés en "
     "pourcentage du déboursé sec."),
    ("PU", "Prix unitaire",
     "Le prix d'une unité d'ouvrage (le m², le ml, l'unité). Prix unitaire × quantité = "
     "montant de la ligne."),
    ("HT", "Hors taxes",
     "Montant sans taxe : c'est ainsi qu'on compare des offres d'entreprises. Le TTC s'obtient "
     "en ajoutant la TVA (20 % en rénovation courante, à vérifier selon le chantier)."),
    ("TTC", "Toutes taxes comprises",
     "Montant payé par le maître d'ouvrage, TVA incluse. Ne jamais comparer un HT à un TTC : "
     "l'écart apparent n'est pas une économie."),
    ("TCE", "Tous corps d'état",
     "Un seul interlocuteur pour l'ensemble des lots (gros œuvre, façades, lots techniques, "
     "VRD). L'agent travaille à cette maille."),
    ("Fourchette de phase", "",
     "L'incertitude normale selon l'avancement du dossier : ± 15 % en APS (esquisse), ± 10 % "
     "en APD, ± 5 % en DCE (dossier définitif)."),
    ("À valider", "",
     "Ligne que l'agent ne peut pas chiffrer faute de prix source ou de quantité : elle est "
     "affichée mais volontairement exclue du total."),
    ("Variante", "",
     "Solution alternative chiffrée en regard de l'offre de base (autre isolant, autre "
     "technique), avec l'écart de prix correspondant."),
    ("Ratio €/m²", "",
     "Le total divisé par la surface de plancher : un ordre de grandeur pour repérer "
     "immédiatement un chiffrage anormal."),
    ("Nomenclature 0–17", "",
     "Le découpage de référence appliqué quand le dossier n'en fournit aucun : 0 préparation, "
     "1 gros œuvre, … 17 VRD & espaces verts, et 99 pour les articles non classables."),
    ("Contrôle C…", "",
     "Chaque vérification de l'agent porte un code stable (C01 à C28). Le catalogue complet "
     "est consultable dans le guide."),
    ("Offre anormalement basse", "",
     "Offre nettement en dessous du chiffrage de référence. Elle n'est jamais « une bonne "
     "affaire » en soi : l'écart vient presque toujours d'un périmètre incomplet, d'un prix "
     "d'appel ou d'une erreur de report. L'agent la signale, vous tranchez."),
    ("Échéancier prévisionnel", "",
     "La répartition du montant dans le temps, mois par mois : combien part en M1, M2…, et "
     "quand 80 % de la dépense est atteint. Sert à vérifier la trésorerie, pas à planifier "
     "le chantier."),
    ("Planning (fichier planning.csv)", "",
     "Le calendrier prévu des lots : lot;mois_debut;duree_mois. S'il est fourni, l'échéancier "
     "l'utilise tel quel. Sinon l'agent applique une hypothèse explicite, à remplacer."),
    ("Comparabilité des offres", "",
     "Deux offres ne se comparent que si elles portent sur les mêmes lignes, avec les mêmes "
     "unités et les mêmes quantités. Une ligne manquante n'est pas un prix nul : avant de "
     "classer, l'agent vérifie le périmètre."),
    ("DPGF fournie / produite", "",
     "La DPGF fournie est celle du dossier ; la DPGF produite est celle de l'agent. La "
     "comparaison des deux montre les lignes ajoutées, les quantités divergentes et les "
     "oublis."),
]

# Catalogue des contrôles : code, intitulé, ce que ça détecte, gravité par défaut
CATALOGUE_CONTROLES: list[tuple[str, str, str, str]] = [
    ("C01", "Article du CCTP absent de la DPGF", "Un article décrit dans le CCTP n'a pas de "
     "ligne dans la DPGF fournie : oubli probable de la consultation.", "majeur"),
    ("C02", "Ligne de DPGF sans article au CCTP", "La DPGF fournie contient une ligne que le "
     "CCTP ne décrit pas : périmètre ambigu.", "majeur"),
    ("C03", "Part du lot hors bande de référence", "Le poids d'un lot s'écarte de la "
     "fourchette habituelle : quantités, prix ou oublis à vérifier.", "majeur / information"),
    ("C04", "Part des lots techniques hors plage", "Les lots techniques pèsent anormalement "
     "peu ou trop : sous-métré classique en logement collectif.", "majeur / information"),
    ("C05", "Aucune ligne chiffrée", "Rien n'a pu être chiffré : les ratios sont incalculables.", "bloquant"),
    ("C06", "Prescription technique incomplète", "Le CCTP prescrit un équipement sans la "
     "caractéristique qui dimensionne le prix (ex. ECS sans volume de stockage).", "majeur"),
    ("C07", "Interface entre deux lots", "Deux métiers se touchent (façades/menuiseries, "
     "gros œuvre/électricité…) : la prestation limite doit être écrite quelque part.", "information"),
    ("C08", "Aucun prix source", "L'article n'a pas d'équivalent dans la bibliothèque : "
     "l'agent ne l'invente pas, la ligne sort « à valider ».", "bloquant"),
    ("C09", "Fourchette seule", "La bibliothèque ne donne qu'un intervalle de prix : la ligne "
     "n'est pas figée.", "majeur"),
    ("C10", "Quantité non mesurable", "Aucune règle de métré ne s'applique faute d'éléments "
     "de plan : quantité à demander au maître d'œuvre.", "bloquant"),
    ("C11", "Unité de mesurage non explicite", "Le CCTP ne dit pas si l'article se compte en "
     "m², ml ou unité : le rapprochement de prix devient incertain.", "mineur"),
    ("C12", "Clause d'exclusion repérée", "Le CCTP exclut explicitement une prestation du "
     "marché : à ne pas chiffrer, mais à signaler.", "information"),
    ("C13", "Élément de plan non repris au CCTP", "Le quantitatif de plans contient un "
     "élément qu'aucun article ne reprend : oubli de CCTP probable.", "majeur"),
    ("C14", "Rapprochement de prix incertain", "La ressemblance entre l'article et la ligne "
     "de bibliothèque est faible : vérification humaine nécessaire.", "mineur"),
    ("C15", "Ouvrages de même nature", "Deux lignes pourraient compter deux fois le même "
     "ouvrage (doublon de métré).", "mineur"),
    ("C16", "Ratio global hors fourchette", "Le €/m² de plancher sort de la plage de "
     "référence : signal d'alerte global.", "majeur / information"),
    ("C17", "Écart d'épaisseur d'isolation", "Deux pièces du DCE annoncent des épaisseurs "
     "d'isolation différentes : contradiction à arbitrer.", "majeur"),
    ("C20", "Bandes de ratios non comparables", "Le dossier est ventilé selon la nomenclature "
     "0–17 alors que les bandes de référence sont établies sur un autre découpage : l'agent "
     "s'abstient de comparer et le dit.", "information"),
    ("C21", "Pièce reçue mais non exploitable", "Un fichier n'a pas pu être lu : format, "
     "scanné sans texte, ou pièce non reconnue.", "majeur / mineur"),
    ("C22", "Aucun quantitatif exploitable", "Sans quantitatif de plans, l'agent prépare la "
     "DPGF mais ne peut pas métrer.", "majeur"),
    ("C23", "Surface de plancher absente", "Sans surface, le ratio €/m² n'a pas de sens.", "mineur"),
    ("C24", "Ligne insérée par l'agent", "Ligne absente de la DPGF fournie et ajoutée par "
     "l'agent : elle est surlignée en vert dans le classeur.", "information"),
    ("C25", "Quantité divergente", "La quantité de la DPGF fournie diffère de celle que "
     "l'agent mesure au-delà de la tolérance.", "majeur"),
    ("C26", "Unité divergente", "La DPGF compte en ml ce que l'agent mesure en m² : "
     "comparaison impossible avant alignement.", "majeur"),
    ("C27", "Ligne de DPGF non couverte", "Ligne de la DPGF fournie sans article au CCTP : "
     "elle reste hors du chiffrage et doit être tranchée.", "majeur"),
    ("C28", "DPGF déjà chiffrée", "La DPGF fournie contient des prix : ceux de l'agent sont "
     "proposés en regard, sans les remplacer.", "information"),
    ("C29", "Offre incomplète", "Une ligne de la DPGF n'est pas chiffrée par l'entreprise : "
     "l'offre n'est pas comparable en l'état, et son total est mécaniquement bas.", "majeur"),
    ("C30", "Offre anormalement basse", "L'écart global avec le chiffrage de référence dépasse "
     "le seuil bas : périmètre incomplet, prix d'appel ou erreur de report à élucider.", "majeur"),
    ("C31", "Offre non comparable", "Unité ou quantité différente de la DPGF sur une ligne : la "
     "comparaison ligne à ligne est impossible sans mise au format.", "mineur"),
    ("C32", "Page de plan annotée sans échelle", "Des contours ont été dessinés mais l'échelle "
     "n'est pas calibrée : les surfaces seraient fausses.", "bloquant"),
    ("C33", "Local sans hauteur sous plafond", "Sans hauteur, le périmètre reste un périmètre : "
     "la surface de murs ne peut pas être calculée.", "majeur"),
    ("C34", "Local sans revêtement déclaré", "Ni sol ni murs : aucun besoin ne peut être déduit "
     "de ce local pour le chiffrage.", "majeur"),
    ("C35", "Local sans équipement relevé", "Éclairage, prises, sanitaires et ventilation "
     "restent à chiffrer : c'est la liste à envoyer au maître d'œuvre.", "information"),
    ("C36", "Métré corrigé sans motif", "Une valeur retenue s'écarte du calcul sans "
     "explication (trémie, cloison non dessinée, hauteur réelle) : la correction devient "
     "indéfendable en réunion.", "majeur"),
    ("C37", "Grandeur modifiée après validation", "La valeur a changé depuis le visa : la "
     "validation est caduque, la grandeur repasse « à revalider ».", "majeur"),
    ("C38", "Métré encore à valider", "Des grandeurs ne sont pas visées : la note de relevé "
     "reste un projet, à ne pas utiliser comme référence.", "information"),
    ("C39", "Écart de plus de 15 % entre relevé et DPGF", "Le plan et la DPGF ne disent pas "
     "la même chose sur un lot : à instruire avec le maître d'œuvre, jamais corrigé d'office.",
     "majeur"),
]

FAQ: list[tuple[str, str]] = [
    ("Je peux dessiner directement sur mes plans PDF ?",
     "Oui. Ouvrez « Plans », choisissez le dossier et la page, calibrez l'échelle sur une cote "
     "connue, puis tracez les pièces (rectangle ou polygone) et les linéaires. Chaque pièce "
     "reçoit un type, une hauteur, des revêtements, ses ouvertures et ses équipements. "
     "L'enregistrement réécrit la note de caractéristiques. Le PDF n'est jamais modifié : "
     "l'annotation est un fichier à part, dans le dossier."),
    ("D'où viennent les surfaces et les linéaires de la note ?",
     "Uniquement de ce qui a été dessiné et de l'échelle. La surface est celle du contour "
     "(formule du lacet) ; les murs valent le périmètre moins les ouvertures, fois la hauteur "
     "déclarée ; les plinthes valent le périmètre moins les portes. Les dotations en éclairage, "
     "prises et ventilation sont des règles de repérage internes, écrites dans la note, qui "
     "servent à repérer les oublis — pas à remplacer les pièces écrites."),
    ("Est-ce que l'agent décide du prix de vente ?",
     "Non. Il calcule un déboursé sec à partir de prix sourcés, applique les frais généraux "
     "et la marge de l'entreprise (paramètres du dossier), et laisse l'arbitrage final à "
     "l'économiste. Les prix sans source ne sont jamais inventés."),
    ("Que se passe-t-il si un prix manque ?",
     "La ligne est produite quand même — désignation, unité, quantité si elle est mesurable — "
     "mais elle porte le statut « à valider » et reste hors du total. Un contrôle bloquant "
     "C08 la signale, avec l'action attendue (devis fournisseur ou ligne de bibliothèque)."),
    ("Faut-il des plans pour que ça marche ?",
     "Pas forcément. Sans quantitatif de plans, l'agent décompose le CCTP, rapproche les "
     "prix, prépare la DPGF et signale C22 : le métré reste à faire. Avec un quantitatif "
     "(CSV d'éléments, export IFC ou relevé), il calcule les quantités et les trace."),
    ("Pourquoi certains dossiers sortent « à rattacher » (lot 99) ?",
     "Quand le dossier ne fournit pas de découpage en lots, l'agent applique la nomenclature "
     "de référence 0–17. Un article que rien ne rattache n'est pas classé d'office : il va au "
     "lot 99 et l'analyse le signale."),
    ("Comment vérifier un chiffre ?",
     "Chaque ligne porte sa traçabilité : la quantité vient d'éléments de plan nommés, le "
     "prix vient d'une ligne de bibliothèque datée et sourcée. Dans le classeur, le métré, les "
     "ressources et la DPGF sont reliés par des formules : le total se recalcule sous vos yeux."),
    ("Ça fonctionne sans connexion internet ?",
     "Oui. Le service, le classeur et les rapports sont produits localement ; la page de "
     "visualisation est un fichier unique qui s'ouvre sans réseau."),
    ("Quels formats de fichiers déposer ?",
     "PDF (CCTP, plans), Excel ou CSV (DPGF, variantes), CSV (quantitatif de plans, "
     "bibliothèque de prix), JSON (paramètres du projet), Markdown ou texte (CCTP converti). "
     "Les offres des entreprises vont dans offres/ (un fichier par entreprise)."),
    ("Comment comparer des offres d'entreprises ?",
     "Déposez les offres avec le dossier, dans un sous-dossier offres/ : un fichier par "
     "entreprise (CSV ';' ou Excel), avec les colonnes ref_cctp, designation, unite, quantite, "
     "prix_unitaire. L'agent compare chaque offre à sa DPGF ligne à ligne, signale les lignes "
     "manquantes et les prix hors seuil, et ne classe que les offres réellement comparables."),
    ("Pourquoi un échéancier si je n'ai pas de planning ?",
     "Parce que la question « combien part ce trimestre ? » se pose même sans planning. Si "
     "aucun planning.csv n'est fourni, l'agent applique une hypothèse explicite (lots "
     "enchaînés, durée proportionnelle au poids) et le dit en tête de l'échéancier : c'est un "
     "ordre de grandeur de trésorerie, pas un planning d'exécution."),
]

LIMITES_LIT = [
    "CCTP en PDF texte ou en Markdown, DPGF en Excel/CSV",
    "Quantitatif de plans en CSV (un élément par ligne : surface, linéaire, hauteur, ouvertures)",
    "Bibliothèque de prix avec code de métré, source et date de mise à jour",
    "Paramètres du projet en JSON (surface, frais généraux, marge, phase)",
    "Travaux tous corps d'état du bâtiment et VRD, en neuf comme en réhabilitation",
]
LIMITES_PAS = [
    "Relevé automatique des surfaces sans intervention : l'agent propose des contours lus "
    "dans le PDF, mais c'est l'économiste qui les valide et fixe l'échelle",
    "Plans scannés (image sans texte) : l'échelle doit être calibrée à la main, et aucun "
    "contour n'est proposé",
    "Norme de mesurage (surface utile, épaisseurs de cloisons) : la note donne la surface du "
    "contour dessiné, pas une surface réglementaire",
    "Maquettes IFC/DWG natives : exportez d'abord un quantitatif",
    "Calcul de structure, notes de calcul, dimensionnement réglementaire",
    "Décision du prix de vente et négociation avec l'entreprise",
    "Comparer les offres sur autre chose que le prix : la valeur technique, les références "
    "et le planning d'une entreprise ne sont pas lus par l'agent",
]

PERSONAS = [
    ("Vous recevez un DCE et vous n'êtes pas du métier",
     "Déposez les pièces : l'agent vous rend un total, une fourchette, la liste des points "
     "bloquants expliqués en français, et le vocabulaire est défini dans le glossaire."),
    ("Vous êtes économiste de la construction",
     "Vous récupérez une DPGF pré-remplie, un métré traçable, un contrôle croisé CCTP / DPGF / "
     "plans et un classeur dont les formules tiennent debout."),
    ("Vous êtes artisan ou petite entreprise",
     "Vous chiffrez un lot sans repartir de zéro : quantités mesurées, prix de votre "
     "bibliothèque, et les oublis du dossier signalés noir sur blanc."),
]


# --------------------------------------------------------------------------- #
# Petites fabriques HTML
# --------------------------------------------------------------------------- #
def e(texte) -> str:
    """Échappe un texte pour HTML (None devient une chaîne vide)."""
    if texte is None:
        return ""
    return (str(texte).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def badge(gravite: str) -> str:
    return f'<span class="badge b-{e(gravite)}">{e(gravite)}</span>'


def retour(href: str = "/", libelle: str = "Retour") -> str:
    """Bouton retour : toujours présent en haut de page, et de simples liens (sans JS)."""
    fleche = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" '
              'stroke-linecap="round" stroke-linejoin="round"><path d="M19 12H5"/>'
              '<path d="M11 18l-6-6 6-6"/></svg>')
    return f'<a class="retour" href="{e(href)}">{fleche}<span>{e(libelle)}</span></a>'


def fil_ariane(elements: list[tuple[str, str | None]]) -> str:
    """Fil d'Ariane : [(libellé, lien ou None pour la page courante)]."""
    morceaux = []
    for libelle, lien in elements:
        if lien:
            morceaux.append(f'<a href="{e(lien)}">{e(libelle)}</a>')
        else:
            morceaux.append(f"<b>{e(libelle)}</b>")
    separateur = "<span class='sep'>›</span>"
    return '<div class="fil">' + separateur.join(morceaux) + "</div>"


def entete(actif: str = "", liens: list[tuple[str, str]] | None = None) -> str:
    """Barre supérieure : marque, navigation courte, et version du prototype."""
    liens = liens or [("/", "Accueil"), ("/plans", "Plans"), ("/guide", "Guide"),
                      ("/controles", "Contrôles")]
    nav = "".join(
        f'<a href="{e(href)}"{" class=\'actif\'" if libelle == actif else ""}>{e(libelle)}</a>'
        for href, libelle in liens)
    return f"""<header class="top"><div class="shell top-in">
  <div class="logo">TCE</div>
  <div class="marque">Agent économiste TCE
    <small>chiffrage &amp; analyse de DCE — prototype v{__version__}</small></div>
  <nav class="top-nav">{nav}</nav>
</div></header>"""


def pied(retour_haut: bool = True) -> str:
    haut = ('<a class="retour-haut" href="#haut">↑ Haut de page</a>' if retour_haut else "")
    return f"""{haut}
<footer class="pied"><div class="shell">
  <div class="ligne">
    <div><b>Agent économiste TCE</b> — prototype v{__version__}. Aucun prix sans source,
      aucune quantité inventée : une ligne sans prix ou sans métré sort « à valider » et
      reste hors du total.</div>
    <div><a href="/">Accueil</a> · <a href="/guide">Guide &amp; glossaire</a> ·
      <a href="/controles">Catalogue des contrôles</a></div>
  </div>
</div></footer>"""


def page(titre: str, corps: str, actif: str = "", fil: str = "",
         ancre_haut: bool = True, css: str = "") -> str:
    """Document complet : en-tête, contenu, pied de page. Aucune ressource externe.

    `css` permet à une page d'ajouter ses propres règles (relevé sur plans) sans
    dupliquer la feuille de style commune ni charger quoi que ce soit du réseau.
    """
    haut = '<div id="haut"></div>' if ancre_haut else ""
    supplement = f"<style>{css}</style>" if css else ""
    return f"""<!doctype html><html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(titre)}</title><style>{CSS}</style>{supplement}</head><body>
{haut}
{entete(actif)}
{fil}
{corps}
{pied()}
</body></html>"""


def kpi(libelle: str, valeur: str, note: str = "", classe: str = "",
        en_clair: str = "", info: str = "") -> str:
    """Indicateur. `en_clair` explique la valeur à quelqu'un qui n'est pas du métier."""
    aide = f' <span class="badge b-neutre" title="{e(info)}">?</span>' if info else ""
    clair = f'<div class="clair">{en_clair}</div>' if en_clair else ""
    taille = " sm" if len(str(valeur)) > 14 else ""
    return (f'<div class="kpi {classe}"><div class="lab">{e(libelle)}{aide}</div>'
            f'<div class="val{taille}">{valeur}</div>'
            + (f'<div class="note">{note}</div>' if note else "") + clair + "</div>")


def tuile(titre: str, detail: str, badge_html: str = "") -> str:
    return (f'<div class="tuile"><div class="t">{titre}{badge_html}</div>'
            f'<div class="d">{detail}</div></div>')


def etapes_html(etapes: list[tuple[str, str, str]]) -> str:
    """Étapes numérotées : (titre, texte, qui agit)."""
    blocs = "".join(
        f'<div class="etape"><div class="num">{i}</div><h3>{titre}</h3><p>{texte}</p>'
        + (f'<span class="qui">{qui}</span>' if qui else "") + "</div>"
        for i, (titre, texte, qui) in enumerate(etapes, start=1))
    return f'<div class="etapes">{blocs}</div>'


def glossaire_html(titre: str = "Le vocabulaire, sans jargon",
                   intro: str = "Les mots du chiffrage expliqués une fois pour toutes : "
                                "utile quand on reçoit un DCE sans être du métier.",
                   limite: int | None = None) -> str:
    termes = GLOSSAIRE[:limite] if limite else GLOSSAIRE
    cartes = "".join(
        f'<div class="terme"><div class="t">{e(terme)}'
        + (f'<span class="abbr">{e(sigle)}</span>' if sigle and sigle != terme else "")
        + f'</div><p>{e(definition)}</p></div>'
        for terme, sigle, definition in termes)
    return (f'<section class="section" id="glossaire"><div class="eyebrow-s">Glossaire</div>'
            f"<h2>{e(titre)}</h2><p class=\"sous\">{e(intro)}</p>"
            f'<div class="glossaire">{cartes}</div></section>')


def faq_html(titre: str = "Questions fréquentes", questions=None) -> str:
    questions = questions or FAQ
    blocs = "".join(
        f'<details class="faq"><summary>{e(q)}</summary>'
        f'<div class="corps">{e(r)}</div></details>' for q, r in questions)
    return (f'<section class="section" id="faq"><div class="eyebrow-s">Questions fréquentes</div>'
            f'<h2>{e(titre)}</h2><div>{blocs}</div></section>')


def limites_html() -> str:
    lit = "".join(f"<li>{e(x)}</li>" for x in LIMITES_LIT)
    pas = "".join(f"<li>{e(x)}</li>" for x in LIMITES_PAS)
    return f"""<section class="section" id="limites">
  <div class="eyebrow-s">Transparence</div>
  <h2>Ce que l'agent sait lire — et ce qu'il ne fait pas</h2>
  <p class="sous">Mieux vaut le dire avant l'essai : ce qui suit est vrai pour cette version.</p>
  <div class="duo">
    <div class="card"><h3>Il lit et exploite</h3><ul class="liste">{lit}</ul></div>
    <div class="card"><h3>Il ne fait pas (encore)</h3><ul class="liste non">{pas}</ul></div>
  </div>
</section>"""


def personas_html() -> str:
    cartes = "".join(tuile(e(t), e(d)) for t, d in PERSONAS)
    return f"""<section class="section" id="pour-qui">
  <div class="eyebrow-s">Pour qui</div>
  <h2>Trois façons de s'en servir</h2>
  <p class="sous">Le même moteur, trois lectures : le dirigeant qui découvre un dossier,
  l'économiste qui doit produire, l'artisan qui répond sur un lot.</p>
  <div class="grid c3">{cartes}</div>
</section>"""


def catalogue_html(limite: int | None = None, avec_sommaire: bool = False) -> str:
    lignes = CATALOGUE_CONTROLES[:limite] if limite else CATALOGUE_CONTROLES
    corps = "".join(
        f'<tr><td class="mono"><b>{e(code)}</b></td><td><b>{e(intitule)}</b></td>'
        f'<td class="muted">{e(detecte)}</td><td>{badge(gravite.split(" /")[0])}</td></tr>'
        for code, intitule, detecte, gravite in lignes)
    return (f'<div class="tableau court"><table><thead><tr><th>Code</th><th>Contrôle</th>'
            f'<th>Ce qu\'il détecte</th><th>Gravité usuelle</th></tr></thead>'
            f'<tbody>{corps}</tbody></table></div>')


def sommaire(ancres: list[tuple[str, str]], titre: str = "Sommaire") -> str:
    liens = "".join(f'<a href="#{e(a)}">{e(libelle)}</a>' for a, libelle in ancres)
    return f'<aside class="toc"><div class="t">{e(titre)}</div>{liens}</aside>'


def en_clair(texte: str) -> str:
    """Une phrase de traduction, pour un lecteur qui n'est pas économiste."""
    return f'<div class="clair">{texte}</div>'
