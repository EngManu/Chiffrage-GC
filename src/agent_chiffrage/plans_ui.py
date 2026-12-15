"""Page de relevé sur plan : dessiner les pièces et les utilités, puis lire la note.

Choix techniques assumés
------------------------
- **Aucun appel réseau depuis le navigateur** : le plan est chargé par une balise
  `<img>`, les données à annoter sont embarquées dans la page, et l'enregistrement se fait
  par une **soumission de formulaire** classique. La page fonctionne donc même dans un
  cadre restreint, sans `fetch`, sans CORS, sans bibliothèque externe.
- **Aucun `alert` ni `prompt`** : ces fenêtres sont bloquées dans les cadres isolés. Toutes
  les saisies sont des champs dans la page.
- Le calcul affiché à l'écran est le même que celui de `plans.py` (mêmes formules), mais
  **la note qui fait foi est recalculée côté serveur** à l'enregistrement.
"""

from __future__ import annotations

import html
import json
import re

from . import ui

CSS_PLANS = r"""
.pv-wrap{display:grid;grid-template-columns:236px minmax(0,1fr) 330px;gap:14px;align-items:start}
@media (max-width:1200px){.pv-wrap{grid-template-columns:1fr}}
.pv-card{background:#fff;border:1px solid var(--line);border-radius:14px;padding:12px}
.pv-card h3{margin:0 0 8px;font-size:13px;text-transform:uppercase;letter-spacing:.06em;
  color:var(--muted)}
.pv-outils{display:grid;gap:6px}
.pv-outil{display:flex;align-items:center;gap:8px;padding:8px 10px;border:1px solid var(--line);
  border-radius:10px;background:#fff;cursor:pointer;font:inherit;font-size:13px;text-align:left}
.pv-outil:hover{border-color:#b9c6dd;background:#f7faff}
.pv-outil.actif{border-color:var(--primary);background:var(--primary-soft);color:#12308f;
  font-weight:600}
.pv-outil .k{font-family:ui-monospace,monospace;font-size:11px;color:var(--muted);
  border:1px solid var(--line);border-radius:5px;padding:1px 4px}
.pv-scene{position:relative;background:#eef2f8;border:1px solid var(--line);border-radius:14px;
  overflow:auto;touch-action:none;max-height:74vh}
.pv-scene canvas{max-width:none}
canvas{display:block;width:100%;height:auto;cursor:crosshair}
.pv-barre{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:10px}
.pv-btn{border:1px solid var(--line);background:#fff;border-radius:9px;padding:7px 11px;
  font:inherit;font-size:13px;cursor:pointer}
.pv-btn:hover{background:#f6f9ff;border-color:#b9c6dd}
.pv-btn.primaire{background:var(--primary);border-color:var(--primary);color:#fff;font-weight:600}
.pv-btn.primaire:hover{background:var(--primary-dark)}
.pv-btn.danger{color:var(--red);border-color:var(--red-line);background:#fff}
.pv-liste{max-height:320px;overflow:auto;display:grid;gap:5px}
.pv-item{padding:7px 9px;border:1px solid var(--line);border-radius:9px;font-size:12.5px;
  cursor:pointer;display:flex;justify-content:space-between;gap:8px;background:#fff}
.pv-item.sel{border-color:var(--primary);background:var(--primary-soft)}
.pv-item small{color:var(--muted)}
.pv-champ{display:grid;grid-template-columns:1fr 172px;gap:6px;align-items:center;margin-bottom:6px}
.pv-champ label{font-size:12.5px;color:var(--ink-2)}
select option{font-size:13px}
input[type=text],input[type=number],select,textarea{width:100%;font:inherit;font-size:13px;
  padding:6px 8px;border:1px solid var(--line);border-radius:8px;background:#fff;color:var(--ink)}
textarea{min-height:46px;resize:vertical}
.pv-mesures{display:grid;grid-template-columns:repeat(2,1fr);gap:6px;margin-top:8px}
.pv-mesure{background:var(--surface-2);border:1px solid var(--line);border-radius:9px;
  padding:7px 9px}
.pv-mesure b{display:block;font-size:15px;font-variant-numeric:tabular-nums}
.pv-mesure span{font-size:11.5px;color:var(--muted)}
.pv-prop{display:none}
.pv-prop.on{display:block}
.pv-statut{font-size:12.5px;color:var(--muted);margin-top:6px;min-height:18px}
.pv-aide{font-size:12.5px;color:var(--muted);margin:6px 0 0}
.pv-zone-calib{display:none;margin-top:8px;background:#fff8e9;border:1px solid #f3d9b0;
  border-radius:10px;padding:9px}
.pv-zone-calib.on{display:block}
.pv-grille{display:grid;gap:6px;margin-top:8px}
.pv-ligne{display:grid;grid-template-columns:1fr 92px 30px;gap:6px;align-items:center;
  background:var(--surface-2);border:1px solid var(--line);border-radius:9px;padding:6px 8px}
.pv-ligne .lab{font-size:12px;color:var(--ink-2)}
.pv-ligne .calc{font-size:11px;color:var(--muted)}
.pv-ligne input{padding:4px 6px;font-size:12.5px;text-align:right}
.pv-ligne .unite{font-size:11.5px;color:var(--muted)}
.st{font-size:10.5px;padding:1px 6px;border-radius:20px;font-weight:700;white-space:nowrap;
  display:inline-block;margin-top:3px}
.st-a-valider{background:#eef2fb;color:#42506b;border:1px solid #d7deec}
.st-corrigee{background:var(--amber-soft);color:var(--amber);border:1px solid var(--amber-line)}
.st-validee{background:var(--teal-soft);color:#0b5148;border:1px solid var(--teal-line)}
.st-a-revalider{background:var(--red-soft);color:var(--red);border:1px solid var(--red-line)}
.pv-motif{grid-column:1 / span 3;margin-top:4px;display:none}
.pv-motif.on{display:block}
.pv-motif input{text-align:left}
.pv-visa{display:flex;gap:6px;margin-top:10px;flex-wrap:wrap}
.pv-visa button{flex:1;min-width:120px}
.pv-total{display:flex;flex-wrap:wrap;gap:10px;margin-top:10px}
.pv-total div{background:#fff;border:1px solid var(--line);border-radius:10px;padding:7px 11px;
  font-size:12.5px;color:var(--muted)}
.pv-total b{color:var(--ink);font-size:14px;font-variant-numeric:tabular-nums}
.pv-props{margin-top:8px;display:grid;gap:4px;max-height:280px;overflow:auto}
.pv-prop-item{display:flex;justify-content:space-between;gap:8px;font-size:12.5px;
  border-bottom:1px dashed var(--line-2);padding:5px 2px}
.pv-prop-item button{border:none;background:none;color:var(--primary);cursor:pointer;
  font-size:12px;padding:0}
table.md{width:100%;border-collapse:collapse;font-size:13px;margin:10px 0}
table.md th,table.md td{border-bottom:1px solid var(--line);padding:7px 9px;text-align:left}
table.md th{background:#f3f6fc;font-size:11px;text-transform:uppercase;letter-spacing:.05em;
  color:var(--ink-2)}
.bandeau-ok{background:var(--teal-soft);border:1px solid var(--teal-line);color:#0b5148;
  border-radius:12px;padding:11px 14px;margin-bottom:14px;font-size:13.5px}
"""

# --------------------------------------------------------------------------- #
# JavaScript du releveur
# --------------------------------------------------------------------------- #
JS_PLANS = r"""
(function(){
"use strict";
var donnees = JSON.parse(document.getElementById('donnees').textContent);
var TYPES = donnees.types, SOLS = donnees.sols, MURS = donnees.murs,
    PLAFONDS = donnees.plafonds, EQUIP = donnees.equipements,
    GRANDEURS = donnees.grandeurs;

// ---------- etat ----------
var S = {
  echelle: donnees.annotation.echelle || 0,
  locaux: donnees.annotation.locaux || [],
  lineaires: donnees.annotation.lineaires || [],
  outil: 'selection',
  sel: null,              // {kind:'local'|'lineaire', id:...}
  trace: [],              // points en cours de trace (pixels image)
  souris: null,
  calib: [],
  zoom: 1,
  seq: 1
};
function parId(liste, id){ for (var i=0;i<liste.length;i++){ if (liste[i].id===id) return liste[i]; } return null; }
function nouveauId(prefixe){
  var n = 1; while (parId(S.locaux, prefixe+n) || parId(S.lineaires, prefixe+n)) n++;
  return prefixe+n;
}

// ---------- canvas ----------
var img = document.getElementById('plan');
var cvs = document.getElementById('scene');
var ctx = cvs.getContext('2d');
var statut = document.getElementById('statut');

function ajusterCanvas(){
  var l = img.naturalWidth || 1200, h = img.naturalHeight || 800;
  cvs.width = Math.round(l * S.zoom);
  cvs.height = Math.round(h * S.zoom);
  cvs.style.width = (100 * S.zoom) + '%';
  cvs.style.height = 'auto';
  var za = document.getElementById('zoom-affiche');
  if (za) za.textContent = Math.round(S.zoom * 100) + ' %';
  dessiner();
}
function pxVersImage(evt){
  var r = cvs.getBoundingClientRect();
  var x = (evt.clientX - r.left) * (cvs.width / r.width);
  var y = (evt.clientY - r.top) * (cvs.height / r.height);
  return [Math.round(x / S.zoom * 10)/10, Math.round(y / S.zoom * 10)/10];
}
function saisie(v){ if (v===null||v===undefined||isNaN(v)) return '';
  return (Math.round(v*100)/100).toFixed(2); }
function uniteAffichee(u){ return u === 'm2' ? 'm²' : (u === 'm3' ? 'm³' : u); }
function fmt(v, d){ if (v===null||v===undefined||isNaN(v)) return '-';
  return v.toLocaleString('fr-FR', {minimumFractionDigits:(d===undefined?2:d),
                                    maximumFractionDigits:(d===undefined?2:d)}); }

// ---------- geometrie (memes formules que plans.py) ----------
function aire(points){
  if (points.length<3 || !S.echelle) return 0;
  var a=0; for (var i=0;i<points.length;i++){
    var p1=points[i], p2=points[(i+1)%points.length];
    a += p1[0]*p2[1] - p2[0]*p1[1];
  }
  return Math.abs(a)/2/(S.echelle*S.echelle);
}
function perimetre(points){
  if (points.length<2 || !S.echelle) return 0;
  var t=0; for (var i=0;i<points.length;i++){
    var p1=points[i], p2=points[(i+1)%points.length];
    t += Math.hypot(p2[0]-p1[0], p2[1]-p1[1]);
  }
  return t/S.echelle;
}
function longueur(points){
  if (points.length<2 || !S.echelle) return 0;
  var t=0; for (var i=0;i<points.length-1;i++){
    t += Math.hypot(points[i+1][0]-points[i][0], points[i+1][1]-points[i][1]);
  }
  return t/S.echelle;
}
function caracteristiques(l){
  var c = {surface:aire(l.points), perimetre:perimetre(l.points)};
  var portes=0, fenetres=0, surfOuv=0, largOuv=0;
  (l.ouvertures||[]).forEach(function(o){
    var s = (o.largeur||0)*(o.hauteur||0);
    surfOuv += s; largOuv += (o.largeur||0);
    if (o.type==='porte'||o.type==='trappe') portes++; else fenetres++;
  });
  var h = l.hauteur||0;
  c.portes=portes; c.fenetres=fenetres;
  // mêmes formules que plans.caracteristiques : le périmètre entier fois la hauteur,
  // moins la surface des ouvertures (ne pas déduire deux fois la largeur)
  c.lineaireMurs = Math.max(0, c.perimetre - largOuv);
  c.murs = Math.max(0, c.perimetre*h - surfOuv);
  c.plafond = (l.plafond==='aucun') ? 0 : c.surface;
  var largPortes = (l.ouvertures||[]).filter(function(o){
    return o.type==='porte'||o.type==='trappe';})
    .reduce(function(a,o){return a+(o.largeur||0);},0);
  c.plinthes = (l.plinthes && c.perimetre>0) ? Math.max(0, c.perimetre-largPortes) : 0;
  c.volume = c.surface*h;
  c.surfaceOuvertures = surfOuv;
  return c;
}

// ---------- valeurs retenues et statut (memes regles que metres_validation.py) ----------
var TOLERANCE = 0.01;
function retenues(l){
  var c = caracteristiques(l);
  var calc = {surface_sol:c.surface, surface_murs:c.murs,
              surface_plafond:c.plafond, lineaire_plinthes:c.plinthes};
  var out = {};
  Object.keys(GRANDEURS).forEach(function(cle){
    var corr = (l.corrections||{})[cle] || {};
    var saisie = (corr.valeur===null || corr.valeur===undefined || corr.valeur==='')
      ? null : parseFloat(corr.valeur);
    var ret = (saisie===null || isNaN(saisie)) ? calc[cle] : saisie;
    var visa = (l.validation||{})[cle] || null;
    var statut;
    if (visa && visa.valeur!==null && visa.valeur!==undefined
        && Math.abs(parseFloat(visa.valeur) - ret) <= TOLERANCE) statut = 'validée';
    else if (visa) statut = 'à revalider';
    else if (saisie!==null && !isNaN(saisie) && Math.abs(ret - calc[cle]) > TOLERANCE)
      statut = 'corrigée, à valider';
    else statut = 'à valider';
    out[cle] = {libelle: GRANDEURS[cle][0], unite: GRANDEURS[cle][1],
                calculee: calc[cle], retenue: ret,
                motif: (corr.motif||''), statut: statut,
                par: (visa&&visa.par)||'', le: (visa&&visa.le)||''};
  });
  return out;
}
function classeStatut(st){
  return 'st ' + ({'validée':'st-validee','à revalider':'st-a-revalider',
                   'corrigée, à valider':'st-corrigee'}[st] || 'st-a-valider');
}
function etatLocal(l){
  var vals = retenues(l), sts = Object.keys(vals).map(function(k){ return vals[k].statut; });
  if (sts.indexOf('à revalider') >= 0) return 'à revalider';
  if (sts.indexOf('corrigée, à valider') >= 0) return 'corrigée, à valider';
  if (sts.indexOf('à valider') >= 0) return 'à valider';
  return 'validée';
}
function horodatage(){
  var d = new Date();
  var p = function(n){ return (n<10?'0':'')+n; };
  return p(d.getDate())+'/'+p(d.getMonth()+1)+'/'+d.getFullYear()+' '+
         p(d.getHours())+':'+p(d.getMinutes());
}

// ---------- dessin ----------
function dessiner(){
  var l = img.naturalWidth || 1200, h = img.naturalHeight || 800;
  ctx.clearRect(0,0,cvs.width,cvs.height);
  ctx.save(); ctx.scale(S.zoom,S.zoom);
  if (img.complete && img.naturalWidth) { ctx.drawImage(img,0,0); }
  ctx.lineJoin='round';

  S.lineaires.forEach(function(x){
    var sel = S.sel && S.sel.kind==='lineaire' && S.sel.id===x.id;
    ctx.beginPath();
    x.points.forEach(function(p,i){ if(i===0) ctx.moveTo(p[0],p[1]); else ctx.lineTo(p[0],p[1]); });
    ctx.strokeStyle = sel ? '#b3261e' : '#6d28d9';
    ctx.lineWidth = (sel?4:3)/S.zoom*1.6;
    ctx.setLineDash([8/S.zoom*1.6, 5/S.zoom*1.6]);
    ctx.stroke(); ctx.setLineDash([]);
    if (x.points.length){
      var m = x.points[Math.floor(x.points.length/2)];
      etiquette(m[0], m[1], x.nom+' — '+fmt(longueur(x.points),2)+' ml', '#6d28d9');
    }
  });

  S.locaux.forEach(function(loc){
    var sel = S.sel && S.sel.kind==='local' && S.sel.id===loc.id;
    ctx.beginPath();
    loc.points.forEach(function(p,i){ if(i===0) ctx.moveTo(p[0],p[1]); else ctx.lineTo(p[0],p[1]); });
    ctx.closePath();
    ctx.fillStyle = sel ? 'rgba(43,92,246,.20)' : 'rgba(43,92,246,.10)';
    ctx.strokeStyle = sel ? '#1b3fbd' : '#2b5cf6';
    ctx.lineWidth = (sel?3.2:2)/S.zoom*1.6;
    ctx.fill(); ctx.stroke();
    var c = caracteristiques(loc);
    var cx = loc.points.reduce(function(a,p){return a+p[0];},0)/loc.points.length;
    var cy = loc.points.reduce(function(a,p){return a+p[1];},0)/loc.points.length;
    etiquette(cx, cy, loc.nom, '#12308f');
    etiquette(cx, cy+13/S.zoom*1.6, fmt(c.surface,2)+' m²', '#2b5cf6');
  });

  if (S.trace.length){
    ctx.beginPath();
    S.trace.forEach(function(p,i){ if(i===0) ctx.moveTo(p[0],p[1]); else ctx.lineTo(p[0],p[1]); });
    if (S.souris && S.outil!=='calibration') ctx.lineTo(S.souris[0],S.souris[1]);
    ctx.strokeStyle='#0f766e'; ctx.lineWidth=2.5/S.zoom*1.6; ctx.stroke();
    S.trace.forEach(function(p){
      ctx.beginPath(); ctx.arc(p[0],p[1],4/S.zoom*1.6,0,6.3);
      ctx.fillStyle='#0f766e'; ctx.fill();
    });
    if (S.outil==='polygone' && S.trace.length>2){
      ctx.beginPath(); ctx.moveTo(S.trace[S.trace.length-1][0],S.trace[S.trace.length-1][1]);
      ctx.lineTo(S.trace[0][0],S.trace[0][1]);
      ctx.setLineDash([6,4]); ctx.strokeStyle='#0f766e'; ctx.stroke(); ctx.setLineDash([]);
    }
  }
  if (S.outil==='calibration' && S.trace.length===1 && S.souris){
    ctx.beginPath(); ctx.moveTo(S.trace[0][0],S.trace[0][1]);
    ctx.lineTo(S.souris[0],S.souris[1]);
    ctx.strokeStyle='#a2540a'; ctx.lineWidth=2.5/S.zoom*1.6; ctx.stroke();
  }
  ctx.restore();
}
function etiquette(x,y,texte,couleur){
  var taille = 12/S.zoom;
  ctx.font = '600 '+taille+'px Inter, system-ui, sans-serif';
  var w = ctx.measureText(texte).width;
  ctx.fillStyle = 'rgba(255,255,255,.92)';
  ctx.fillRect(x-w/2-4/S.zoom, y-taille, w+8/S.zoom, taille+5/S.zoom);
  ctx.fillStyle = couleur;
  ctx.textAlign='center'; ctx.textBaseline='middle';
  ctx.fillText(texte, x, y-taille/2+1/S.zoom);
}

// ---------- outils ----------
function choisirOutil(o){
  S.outil = o; S.trace = []; S.calib = [];
  document.querySelectorAll('.pv-outil').forEach(function(b){
    b.classList.toggle('actif', b.getAttribute('data-outil')===o);
  });
  document.getElementById('zone-calib').classList.toggle('on', o==='calibration');
  var aides = {
    selection:'Cliquez une pièce ou un linéaire pour le modifier.',
    rectangle:'Cliquez-glissez pour tracer le contour d’une pièce.',
    polygone:'Cliquez chaque angle, puis « Terminer » (ou double-clic) pour fermer la pièce.',
    lineaire:'Cliquez chaque point du linéaire, puis « Terminer ».',
    calibration:'Cliquez les deux extrémités d’une cote connue du plan, puis saisissez sa longueur réelle.',
    suppression:'Cliquez l’élément à supprimer.'
  };
  statut.textContent = aides[o] || '';
  dessiner();
}

cvs.addEventListener('mousedown', function(evt){
  var p = pxVersImage(evt);
  if (S.outil==='selection'){ return selectionnerEn(p); }
  if (S.outil==='suppression'){ return supprimerEn(p); }
  if (S.outil==='rectangle'){ S.drag = p; S.trace = [p,p,p,p]; dessiner(); return; }
  if (S.outil==='calibration'){
    S.trace.push(p); if (S.trace.length>2) S.trace = S.trace.slice(-2);
    dessiner(); return;
  }
  S.trace.push(p); dessiner();
});
cvs.addEventListener('mousemove', function(evt){
  S.souris = pxVersImage(evt);
  if (S.outil==='rectangle' && S.drag){
    var a=S.drag, b=S.souris;
    S.trace = [[a[0],a[1]],[b[0],a[1]],[b[0],b[1]],[a[0],b[1]]];
    dessiner(); return;
  }
  if (S.trace.length || S.outil==='calibration') dessiner();
});
cvs.addEventListener('mouseup', function(){
  if (S.outil==='rectangle' && S.drag){
    S.drag = null;
    var pts = S.trace;
    var x0=Math.min.apply(null,pts.map(function(q){return q[0];}));
    var x1=Math.max.apply(null,pts.map(function(q){return q[0];}));
    var y0=Math.min.apply(null,pts.map(function(q){return q[1];}));
    var y1=Math.max.apply(null,pts.map(function(q){return q[1];}));
    if ((x1-x0)>6 && (y1-y0)>6){
      var id = nouveauId('L');
      S.locaux.push({id:id, nom:'Pièce '+S.locaux.length+1, type:'bureau',
                     points:[[x0,y0],[x1,y0],[x1,y1],[x0,y1]], hauteur:2.5,
                     sol:'souple', murs:'peinture', plafond:'dalle', plinthes:true,
                     ouvertures:[], equipements:{}, commentaire:''});
      S.sel={kind:'local', id:id};
      choisirOutil('selection'); rafraichir();
    }
    S.trace=[]; dessiner();
  }
});
cvs.addEventListener('dblclick', function(){ terminerTrace(); });

function terminerTrace(){
  if (S.trace.length<3) { statut.textContent='Il faut au moins 3 points.'; return; }
  if (S.outil==='lineaire'){
    if (S.trace.length<2) return;
    var id = nouveauId('LN');
    S.lineaires.push({id:id, nom:'Linéaire '+S.lineaires.length+1, type:'cloison',
                      points:S.trace.slice(), hauteur:2.5, commentaire:''});
    S.sel={kind:'lineaire', id:id};
  } else {
    var id2 = nouveauId('L');
    S.locaux.push({id:id2, nom:'Pièce '+S.locaux.length+1, type:'bureau',
                   points:S.trace.slice(), hauteur:2.5, sol:'souple', murs:'peinture',
                   plafond:'dalle', plinthes:true, ouvertures:[], equipements:{},
                   commentaire:''});
    S.sel={kind:'local', id:id2};
  }
  S.trace=[]; choisirOutil('selection'); rafraichir();
}

function dedans(p, points){
  var d=false;
  for (var i=0,j=points.length-1;i<points.length;j=i++){
    var xi=points[i][0], yi=points[i][1], xj=points[j][0], yj=points[j][1];
    if (((yi>p[1])!==(yj>p[1])) && (p[0] < (xj-xi)*(p[1]-yi)/(yj-yi)+xi)) d=!d;
  }
  return d;
}
function selectionnerEn(p){
  for (var i=S.locaux.length-1;i>=0;i--){
    if (dedans(p, S.locaux[i].points)){ S.sel={kind:'local', id:S.locaux[i].id}; rafraichir(); return; }
  }
  for (var j=S.lineaires.length-1;j>=0;j--){
    for (var k=0;k<S.lineaires[j].points.length-1;k++){
      if (distancePointSegment(p, S.lineaires[j].points[k], S.lineaires[j].points[k+1]) < 12/Math.max(S.zoom,.4)){
        S.sel={kind:'lineaire', id:S.lineaires[j].id}; rafraichir(); return;
      }
    }
  }
  S.sel=null; rafraichir();
}
function distancePointSegment(p,a,b){
  var dx=b[0]-a[0], dy=b[1]-a[1], l2=dx*dx+dy*dy;
  if (l2===0) return Math.hypot(p[0]-a[0], p[1]-a[1]);
  var t=Math.max(0,Math.min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/l2));
  return Math.hypot(p[0]-(a[0]+t*dx), p[1]-(a[1]+t*dy));
}
function supprimerEn(p){
  for (var i=S.locaux.length-1;i>=0;i--){
    if (dedans(p, S.locaux[i].points)){ S.locaux.splice(i,1); S.sel=null; rafraichir(); return; }
  }
  for (var j=S.lineaires.length-1;j>=0;j--){
    for (var k=0;k<S.lineaires[j].points.length-1;k++){
      if (distancePointSegment(p, S.lineaires[j].points[k], S.lineaires[j].points[k+1]) < 12/Math.max(S.zoom,.4)){
        S.lineaires.splice(j,1); S.sel=null; rafraichir(); return;
      }
    }
  }
}

// ---------- panneau de droite ----------
function rafraichir(){
  dessiner();
  var liste = document.getElementById('liste');
  liste.innerHTML = '';
  S.locaux.forEach(function(l){
    var c = caracteristiques(l);
    var d = document.createElement('div');
    d.className = 'pv-item' + (S.sel && S.sel.kind==='local' && S.sel.id===l.id ? ' sel' : '');
    d.innerHTML = '<span>'+ech(l.nom)+'<br><small>'+(TYPES[l.type]?TYPES[l.type].libelle:l.type)
      +'</small></span><b>'+fmt(c.surface,2)+' m²</b>';
    d.onclick = function(){ S.sel={kind:'local', id:l.id}; rafraichir(); };
    liste.appendChild(d);
  });
  S.lineaires.forEach(function(x){
    var d = document.createElement('div');
    d.className = 'pv-item' + (S.sel && S.sel.kind==='lineaire' && S.sel.id===x.id ? ' sel' : '');
    d.innerHTML = '<span>'+ech(x.nom)+'<br><small>linéaire — '+ech(x.type)+'</small></span><b>'
      + fmt(longueur(x.points),2)+' ml</b>';
    d.onclick = function(){ S.sel={kind:'lineaire', id:x.id}; rafraichir(); };
    liste.appendChild(d);
  });
  document.getElementById('compte-locaux').textContent = S.locaux.length;
  document.getElementById('compte-lineaires').textContent = S.lineaires.length;
  var surf = S.locaux.reduce(function(a,l){ return a+retenues(l).surface_sol.retenue; }, 0);
  var lin = S.lineaires.reduce(function(a,x){ return a+longueur(x.points); }, 0);
  var murs = S.locaux.reduce(function(a,l){ return a+retenues(l).surface_murs.retenue; }, 0);
  var aValider = 0, totalGr = 0;
  S.locaux.forEach(function(l){
    var v = retenues(l);
    Object.keys(v).forEach(function(k){ totalGr++; if (v[k].statut !== 'validée') aValider++; });
  });
  var rem = document.getElementById('reste-valider');
  if (rem) rem.textContent = aValider + ' / ' + totalGr;
  document.getElementById('total-surface').textContent = fmt(surf,2);
  document.getElementById('total-murs').textContent = fmt(murs,2);
  document.getElementById('total-lineaire').textContent = fmt(lin,2);
  document.getElementById('echelle-affichee').textContent = S.echelle
    ? fmt(S.echelle,1)+' px/m' : 'non calibrée';
  afficherProprietes();
  majPayload();
}
function ech(t){ return String(t||'').replace(/[&<>"]/g, function(c){
  return ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'})[c]; }); }

function afficherProprietes(){
  var zone = document.getElementById('proprietes');
  var vide = document.getElementById('prop-vide');
  if (!S.sel){ zone.classList.remove('on'); vide.style.display='block'; return; }
  vide.style.display='none'; zone.classList.add('on');
  var blocL = document.getElementById('prop-local');
  var blocN = document.getElementById('prop-lineaire');
  if (S.sel.kind==='local'){
    var l = parId(S.locaux, S.sel.id); if (!l) return;
    blocL.style.display='block'; blocN.style.display='none';
    document.getElementById('f-nom').value = l.nom;
    document.getElementById('f-type').value = l.type;
    document.getElementById('f-hauteur').value = l.hauteur;
    document.getElementById('f-sol').value = l.sol;
    document.getElementById('f-murs').value = l.murs;
    document.getElementById('f-plafond').value = l.plafond;
    document.getElementById('f-plinthes').checked = !!l.plinthes;
    document.getElementById('f-commentaire').value = l.commentaire || '';
    var ouv = document.getElementById('liste-ouvertures');
    ouv.innerHTML='';
    (l.ouvertures||[]).forEach(function(o,i){
      var d=document.createElement('div'); d.className='pv-prop-item';
      d.innerHTML = '<span>'+ech(o.type)+' '+fmt(o.largeur,2)+' × '+fmt(o.hauteur,2)+' m</span>';
      var b=document.createElement('button'); b.textContent='retirer';
      b.onclick=function(){ l.ouvertures.splice(i,1); rafraichir(); };
      d.appendChild(b); ouv.appendChild(d);
    });
    var eq = document.getElementById('equipements');
    eq.innerHTML='';
    Object.keys(EQUIP).forEach(function(cle){
      var d=document.createElement('div'); d.className='pv-champ';
      d.innerHTML = '<label>'+ech(EQUIP[cle])+'</label>';
      var inp=document.createElement('input'); inp.type='number'; inp.min='0'; inp.step='1';
      inp.value = (l.equipements && l.equipements[cle]) || 0;
      inp.oninput = function(){ l.equipements[cle] = parseInt(inp.value||'0',10)||0; dessiner(); majPayload(); };
      d.appendChild(inp); eq.appendChild(d);
    });
    var c = caracteristiques(l);
    document.getElementById('mes-perimetre').textContent = fmt(c.perimetre,2);
    document.getElementById('mes-volume').textContent = fmt(c.volume,2);
    document.getElementById('mes-ouvertures').textContent = fmt(c.surfaceOuvertures,2);
    document.getElementById('mes-nbouv').textContent = c.portes+' / '+c.fenetres;
    afficherGrandeurs(l);
  } else {
    var x = parId(S.lineaires, S.sel.id); if (!x) return;
    blocL.style.display='none'; blocN.style.display='block';
    document.getElementById('l-nom').value = x.nom;
    document.getElementById('l-type').value = x.type;
    document.getElementById('l-hauteur').value = x.hauteur;
    document.getElementById('l-commentaire').value = x.commentaire || '';
    document.getElementById('mes-longueur').textContent = fmt(longueur(x.points),2);
  }
}

// ---------- grandeurs editables + visa ----------
function afficherGrandeurs(l){
  var zone = document.getElementById('grandeurs');
  if (!zone) return;
  var vals = retenues(l);
  zone.innerHTML = '';
  Object.keys(GRANDEURS).forEach(function(cle){
    var v = vals[cle];
    var ligne = document.createElement('div');
    ligne.className = 'pv-ligne';
    var lab = document.createElement('div');
    lab.innerHTML = '<div class="lab">'+ech(v.libelle)+'</div>'+
      '<div class="calc">calculé : '+fmt(v.calculee,2)+' '+uniteAffichee(v.unite)+'</div>'+
      '<div class="'+classeStatut(v.statut)+'">'+ech(v.statut)+
      (v.statut==='validée'&&v.par ? ' — '+ech(v.par) : '')+'</div>';
    var inp = document.createElement('input');
    inp.type = 'number'; inp.step = '0.01'; inp.value = saisie(v.retenue);
    inp.title = 'valeur retenue en '+uniteAffichee(v.unite);
    inp.addEventListener('change', function(){
      var brut = inp.value.replace(',', '.');
      l.corrections = l.corrections || {};
      if (brut === '' || isNaN(parseFloat(brut))) { delete l.corrections[cle]; }
      else { l.corrections[cle] = {valeur: parseFloat(brut),
             motif: (l.corrections[cle]||{}).motif || ''}; }
      rafraichir();
    });
    var unite = document.createElement('div'); unite.className = 'unite';
    unite.textContent = uniteAffichee(v.unite);
    ligne.appendChild(lab); ligne.appendChild(inp); ligne.appendChild(unite);
    // motif : visible des que la valeur retenue s'ecarte du calcul
    var motif = document.createElement('div');
    motif.className = 'pv-motif' + (Math.abs(v.retenue - v.calculee) > TOLERANCE ? ' on' : '');
    var mi = document.createElement('input');
    mi.type = 'text'; mi.placeholder = 'motif de la correction (obligatoire)';
    mi.value = v.motif;
    mi.addEventListener('input', function(){
      l.corrections = l.corrections || {};
      l.corrections[cle] = {valeur: v.retenue, motif: mi.value};
      majPayload();
    });
    motif.appendChild(mi);
    ligne.appendChild(motif);
    zone.appendChild(ligne);
  });
  var etat = document.getElementById('etat-local');
  if (etat){
    etat.className = classeStatut(etatLocal(l));
    etat.textContent = 'État de la pièce : ' + etatLocal(l);
  }
}
document.getElementById('valider-piece').addEventListener('click', function(){
  var l = courant(); if (!l) return;
  var vals = retenues(l), le = horodatage();
  var par = (document.getElementById('visa-par')||{}).value || 'économiste';
  l.validation = l.validation || {};
  Object.keys(vals).forEach(function(cle){
    l.validation[cle] = {valeur: Math.round(vals[cle].retenue*1000)/1000, par: par, le: le};
  });
  rafraichir();
  statut.textContent = 'Pièce validée par ' + par + ' le ' + le + '.';
});
document.getElementById('reprendre-calcul').addEventListener('click', function(){
  var l = courant(); if (!l) return;
  l.corrections = {}; l.validation = {};
  rafraichir();
  statut.textContent = 'Valeurs calculées rétablies : la pièce repasse en « à valider ».';
});
document.getElementById('valider-tout').addEventListener('click', function(){
  var par = (document.getElementById('visa-par')||{}).value || 'économiste';
  var le = horodatage();
  S.locaux.forEach(function(l){
    var vals = retenues(l);
    l.validation = l.validation || {};
    Object.keys(vals).forEach(function(cle){
      l.validation[cle] = {valeur: Math.round(vals[cle].retenue*1000)/1000, par: par, le: le};
    });
  });
  rafraichir();
  statut.textContent = 'Toutes les pièces sont validées par ' + par + ' le ' + le + '.';
});

// ---------- saisies ----------
function lier(id, fn){
  var el = document.getElementById(id);
  el.addEventListener('input', function(){ fn(el.value); dessiner(); majPayload(); });
  el.addEventListener('change', function(){ fn(el.value); dessiner(); majPayload(); });
}
var courant = function(){ return S.sel && S.sel.kind==='local' ? parId(S.locaux, S.sel.id) : null; };
var courantLigne = function(){ return S.sel && S.sel.kind==='lineaire' ? parId(S.lineaires, S.sel.id) : null; };

lier('f-nom', function(v){ var l=courant(); if(l){ l.nom=v; rafraichir(); } });
lier('f-type', function(v){ var l=courant(); if(l){ l.type=v; rafraichir(); } });
lier('f-hauteur', function(v){ var l=courant(); if(l){ l.hauteur=parseFloat(v)||0; rafraichir(); } });
lier('f-sol', function(v){ var l=courant(); if(l){ l.sol=v; rafraichir(); } });
lier('f-murs', function(v){ var l=courant(); if(l){ l.murs=v; rafraichir(); } });
lier('f-plafond', function(v){ var l=courant(); if(l){ l.plafond=v; rafraichir(); } });
lier('f-commentaire', function(v){ var l=courant(); if(l){ l.commentaire=v; majPayload(); } });
lier('l-nom', function(v){ var x=courantLigne(); if(x){ x.nom=v; rafraichir(); } });
lier('l-type', function(v){ var x=courantLigne(); if(x){ x.type=v; rafraichir(); } });
lier('l-hauteur', function(v){ var x=courantLigne(); if(x){ x.hauteur=parseFloat(v)||0; majPayload(); } });
lier('l-commentaire', function(v){ var x=courantLigne(); if(x){ x.commentaire=v; majPayload(); } });
document.getElementById('f-plinthes').addEventListener('change', function(){
  var l=courant(); if(l){ l.plinthes=this.checked; rafraichir(); } });

document.getElementById('ajout-ouverture').addEventListener('click', function(){
  var l=courant(); if(!l) return;
  var type=document.getElementById('o-type').value;
  var larg=parseFloat(document.getElementById('o-largeur').value)||0.9;
  var haut=parseFloat(document.getElementById('o-hauteur').value)|| (type==='fenetre'?1.25:2.04);
  l.ouvertures = l.ouvertures || []; l.ouvertures.push({type:type, largeur:larg, hauteur:haut});
  rafraichir();
});
document.getElementById('supprimer-sel').addEventListener('click', function(){
  if (!S.sel) return;
  if (S.sel.kind==='local'){ S.locaux = S.locaux.filter(function(l){ return l.id!==S.sel.id; }); }
  else { S.lineaires = S.lineaires.filter(function(x){ return x.id!==S.sel.id; }); }
  S.sel=null; rafraichir();
});

// ---------- calibration ----------
document.getElementById('calib-ok').addEventListener('click', function(){
  if (S.trace.length!==2){ statut.textContent='Tracez d’abord les deux extrémités de la cote.'; return; }
  var reel = parseFloat(document.getElementById('calib-longueur').value)||0;
  if (reel<=0){ statut.textContent='Saisissez une longueur réelle en mètres.'; return; }
  var px = Math.hypot(S.trace[1][0]-S.trace[0][0], S.trace[1][1]-S.trace[0][1]);
  S.echelle = px/reel;
  document.getElementById('echelle-source').value = 'cote de '+fmt(reel,2)+' m saisie sur le plan';
  S.trace=[]; rafraichir();
  statut.textContent = 'Échelle calibrée : '+fmt(S.echelle,1)+' pixels par mètre.';
});
document.getElementById('calib-annuler').addEventListener('click', function(){
  S.trace=[]; dessiner(); statut.textContent='Calibration annulée.';
});

// ---------- propositions du plan ----------
function ajouterProposition(i){
  var pr = donnees.propositions[i];
  if (!pr) return;
  S.locaux.push({id:nouveauId('L'), nom:pr.nom, type:devinerType(pr.nom),
                 points:pr.points, hauteur:2.5, sol:'souple', murs:'peinture',
                 plafond:'dalle', plinthes:true, ouvertures:[], equipements:{},
                 commentaire:'contour proposé depuis le plan'});
  rafraichir();
}
function devinerType(nom){
  var n = (nom||'').toLowerCase();
  if (/sanit|wc|toilet|bain|douche/.test(n)) return 'sanitaire';
  if (/cuisine|office/.test(n)) return 'cuisine';
  if (/dortoir|chambre|sieste/.test(n)) return 'dortoir';
  if (/jeux|activit|motric/.test(n)) return 'salle_jeux';
  if (/hall|accueil|entr/.test(n)) return 'accueil';
  if (/circul|couloir|degag|dégag/.test(n)) return 'circulation';
  if (/techn|tgt|chaufferie|local tech/.test(n)) return 'local_technique';
  if (/stock|rangement|reserve|réserve/.test(n)) return 'stockage';
  if (/escalier/.test(n)) return 'escalier';
  if (/bureau|admin|direction/.test(n)) return 'bureau';
  return 'bureau';
}
var listeProps = document.getElementById('propositions');
if (listeProps){
  donnees.propositions.forEach(function(pr, i){
    var d = document.createElement('div'); d.className='pv-prop-item';
    d.innerHTML = '<span>'+ech(pr.nom)+' <small>'+fmt(pr.surface,2)+' m²</small></span>';
    var b = document.createElement('button'); b.textContent='ajouter';
    b.onclick = function(){ ajouterProposition(i); };
    d.appendChild(b); listeProps.appendChild(d);
  });
  var tout = document.getElementById('tout-ajouter');
  if (tout){ tout.onclick = function(){
    donnees.propositions.forEach(function(_, i){ ajouterProposition(i); }); }; }
}

// ---------- enregistrement ----------
function majPayload(){
  document.getElementById('payload').value = JSON.stringify({
    dossier: donnees.dossier, plan: donnees.plan, page: donnees.page,
    echelle: S.echelle,
    echelle_source: document.getElementById('echelle-source')
      ? document.getElementById('echelle-source').value : '',
    largeur_px: img.naturalWidth || 0, hauteur_px: img.naturalHeight || 0,
    locaux: S.locaux, lineaires: S.lineaires,
    notes: document.getElementById('notes-generales') ? document.getElementById('notes-generales').value : ''
  });
}
document.getElementById('enregistrer').addEventListener('click', function(){
  majPayload();
  document.getElementById('form-enregistrer').submit();
});
document.getElementById('tout-voir').addEventListener('click', function(){
  S.sel=null; rafraichir();
});

// zoom du plan
document.getElementById('zoom-plus').addEventListener('click', function(){
  S.zoom = Math.min(4, S.zoom * 1.5); ajusterCanvas();
});
document.getElementById('zoom-moins').addEventListener('click', function(){
  S.zoom = Math.max(0.4, S.zoom / 1.5); ajusterCanvas();
});
document.getElementById('zoom-fit').addEventListener('click', function(){
  S.zoom = 1; ajusterCanvas();
});

// boutons d'outils et raccourcis clavier (aucun prompt, aucun alert)
document.querySelectorAll('.pv-outil').forEach(function(b){
  b.addEventListener('click', function(){ choisirOutil(b.getAttribute('data-outil')); });
});
var raccourcis = {s:'selection', r:'rectangle', p:'polygone', l:'lineaire',
                  c:'calibration', x:'suppression'};
window.addEventListener('keydown', function(e){
  var t = (e.key||'').toLowerCase();
  var cible = e.target && e.target.tagName;
  if (t==='entrer' || t==='enter'){ if (S.trace.length>1) terminerTrace(); return; }
  if (t==='echap' || t==='escape'){ S.trace=[]; choisirOutil('selection'); return; }
  if (raccourcis[t] && cible!=='INPUT' && cible!=='TEXTAREA' && cible!=='SELECT'){
    choisirOutil(raccourcis[t]);
  }
});

if (img.complete) ajusterCanvas();
else img.onload = ajusterCanvas;
choisirOutil('selection');
rafraichir();
})();
"""


def _json_pour_script(donnees: dict) -> str:
    texte = json.dumps(donnees, ensure_ascii=False)
    return texte.replace("</", "<\\/")


def page_plans(dossier: str, plan: str, page: int, donnees: dict,
               dossiers_disponibles: list[tuple[str, str]] | None = None,
               plans_disponibles: list[tuple[str, int]] | None = None,
               bandeau: str = "") -> str:
    """Page de relevé : sélection, outils de tracé, propriétés, enregistrement."""
    from . import metres_validation as visa
    from . import plans as plans_mod

    options_dossiers = "".join(
        f'<option value="{html.escape(cle)}"{" selected" if cle == dossier else ""}>'
        f'{html.escape(nom)}</option>' for cle, nom in (dossiers_disponibles or []))
    options_plans = "".join(
        f'<option value="{html.escape(nom)}"{" selected" if nom == plan else ""}>'
        f'{html.escape(nom)}</option>' for nom, _ in (plans_disponibles or []))

    annotation = donnees.get("annotation", {})
    def court(texte: str) -> str:
        """Libellé court pour une liste déroulante : on coupe au « / » ou à la parenthèse."""
        court = texte.split(" / ")[0].split(" (")[0]
        for prefixe in ("Revêtement de sol ", "Plafond ", "Panneau mural"):
            court = court.replace(prefixe, "")
        return court

    types_options = "".join(
        f'<option value="{cle}">{html.escape(court(v["libelle"]))}</option>'
        for cle, v in plans_mod.TYPES_LOCAUX.items())
    sol_options = "".join(f'<option value="{k}">{html.escape(court(v))}</option>'
                          for k, v in plans_mod.REVETEMENTS_SOL.items())
    murs_options = "".join(f'<option value="{k}">{html.escape(court(v))}</option>'
                           for k, v in plans_mod.REVETEMENTS_MURS.items())
    plafond_options = "".join(f'<option value="{k}">{html.escape(court(v))}</option>'
                              for k, v in plans_mod.REVETEMENTS_PLAFOND.items())
    ouv_options = "".join(f'<option value="{k}">{html.escape(v)}</option>'
                          for k, v in {"porte": "Porte", "fenetre": "Fenêtre",
                                       "baie": "Baie", "trappe": "Trappe"}.items())

    url_image = (f"/plans/image?dossier={html.escape(dossier)}"
                 f"&plan={html.escape(plan)}&page={page}")

    propositions = donnees.get("propositions", [])
    bloc_props = ""
    if propositions:
        bloc_props = (
            '<div class="pv-card" style="margin-top:12px"><h3>Contours reconnus sur le plan '
            f'({len(propositions)})</h3>'
            '<p class="pv-aide">Le plan contient des contours fermés avec un texte. '
            'L’agent les propose : à vous de les accepter, de les renommer ou de les '
            'ignorer. Rien n’est repris sans votre validation.</p>'
            '<div class="pv-props" id="propositions"></div>'
            '<button class="pv-btn" id="tout-ajouter" style="margin-top:8px">Tout ajouter</button>'
            '</div>')

    corps = f"""
{bandeau}
<div class="shell" style="padding:18px 0 40px">
  <div class="pv-barre">
    <form method="get" action="/plans" style="display:flex;gap:8px;flex-wrap:wrap;
          align-items:center;margin:0">
      <select name="dossier" onchange="this.form.submit()" style="width:auto">
        {options_dossiers}
      </select>
      <select name="plan" onchange="this.form.submit()" style="width:auto">
        {options_plans}
      </select>
      <select name="page" onchange="this.form.submit()" style="width:auto">
        {"".join(f'<option value="{i}"{" selected" if i == page else ""}>Page {i + 1}</option>'
                 for i in range(donnees.get("nb_pages", 1)))}
      </select>
    </form>
    <span style="flex:1"></span>
    <span class="badge b-neutre">Échelle : <b id="echelle-affichee">non calibrée</b></span>
    <span class="badge b-neutre">À valider : <b id="reste-valider">0 / 0</b></span>
    <button class="pv-btn" id="valider-tout" title="apposer le visa sur toutes les pièces">
      Tout valider</button>
    <a class="pv-btn" href="/plans/validation?dossier={html.escape(dossier)}">
      Récapitulatif</a>
    <span class="pv-btn" style="cursor:default">Zoom <b id="zoom-affiche">100 %</b></span>
    <button class="pv-btn" id="zoom-moins" title="réduire">−</button>
    <button class="pv-btn" id="zoom-plus" title="agrandir">+</button>
    <button class="pv-btn" id="zoom-fit" title="revenir à la largeur">Ajuster</button>
    <button class="pv-btn primaire" id="enregistrer"
            title="Enregistrer le relevé et réécrire la note de caractéristiques">Enregistrer</button>
  </div>

  <div class="pv-wrap">
    <div>
      <div class="pv-card">
        <h3>Outils</h3>
        <div class="pv-outils">
          <button class="pv-outil actif" data-outil="selection">Sélectionner <span class="k">S</span></button>
          <button class="pv-outil" data-outil="rectangle">Pièce — rectangle <span class="k">R</span></button>
          <button class="pv-outil" data-outil="polygone">Pièce — polygone <span class="k">P</span></button>
          <button class="pv-outil" data-outil="lineaire">Linéaire <span class="k">L</span></button>
          <button class="pv-outil" data-outil="calibration">Calibrer l’échelle <span class="k">C</span></button>
          <button class="pv-outil" data-outil="suppression">Supprimer <span class="k">X</span></button>
        </div>
        <button class="pv-btn" id="tout-voir" style="margin-top:8px;width:100%">
          Terminer le tracé en cours
        </button>
        <div class="pv-zone-calib" id="zone-calib">
          <div class="pv-champ" style="grid-template-columns:1fr">
            <label>Longueur réelle de la cote (m)</label>
            <input type="number" id="calib-longueur" step="0.01" value="1.00">
          </div>
          <div class="pv-champ" style="grid-template-columns:1fr">
            <label>Origine de l’échelle</label>
            <input type="text" id="echelle-source" value="{html.escape(annotation.get('echelle_source', ''))}">
          </div>
          <div style="display:flex;gap:6px">
            <button class="pv-btn primaire" id="calib-ok">Appliquer</button>
            <button class="pv-btn" id="calib-annuler">Annuler</button>
          </div>
        </div>
        <p class="pv-aide">Le tracé se fait à la souris. Rien n’est envoyé à un serveur
          extérieur : le plan reste dans le dossier.</p>
      </div>
      {bloc_props}
    </div>

    <div>
      <div class="pv-scene">
        <img id="plan" src="{url_image}" alt="Plan {html.escape(plan)}, page {page + 1}"
             style="display:none">
        <canvas id="scene"></canvas>
      </div>
      <div class="pv-total">
        <div><b id="compte-locaux">0</b> pièce(s)</div>
        <div><b id="compte-lineaires">0</b> linéaire(s)</div>
        <div>Surface relevée <b id="total-surface">0</b> m²</div>
        <div>Murs <b id="total-murs">0</b> m²</div>
        <div>Linéaires <b id="total-lineaire">0</b> ml</div>
      </div>
      <div class="pv-statut" id="statut"></div>
      <div class="pv-card" style="margin-top:10px">
        <h3>Ce qui est dessiné sur cette page</h3>
        <div class="pv-liste" id="liste"></div>
      </div>
    </div>

    <div>
      <div class="pv-card">
        <h3>Propriétés</h3>
        <p class="pv-aide" id="prop-vide">Sélectionnez une pièce ou un linéaire sur le plan.</p>
        <div class="pv-prop" id="proprietes">
          <div id="prop-local">
            <div class="pv-champ"><label>Nom</label><input type="text" id="f-nom"></div>
            <div class="pv-champ"><label>Type</label><select id="f-type">{types_options}</select></div>
            <div class="pv-champ"><label>Hauteur (m)</label>
              <input type="number" step="0.05" id="f-hauteur"></div>
            <div class="pv-champ"><label>Sol</label><select id="f-sol">{sol_options}</select></div>
            <div class="pv-champ"><label>Murs</label><select id="f-murs">{murs_options}</select></div>
            <div class="pv-champ"><label>Plafond</label>
              <select id="f-plafond">{plafond_options}</select></div>
            <div class="pv-champ"><label>Plinthes</label>
              <input type="checkbox" id="f-plinthes" style="justify-self:start"></div>
            <div class="pv-champ" style="grid-template-columns:1fr"><label>Commentaire</label>
              <textarea id="f-commentaire"></textarea></div>
            <h3 style="margin-top:14px">Mesures — modifiables et à valider</h3>
            <div class="pv-grille" id="grandeurs"></div>
            <div class="pv-mesures">
              <div class="pv-mesure"><span>Périmètre</span><b id="mes-perimetre">0</b> ml</div>
              <div class="pv-mesure"><span>Volume</span><b id="mes-volume">0</b> m³</div>
              <div class="pv-mesure"><span>Ouvertures</span><b id="mes-ouvertures">0</b> m²</div>
              <div class="pv-mesure"><span>Portes / fenêtres</span><b id="mes-nbouv">0 / 0</b></div>
            </div>
            <div class="pv-champ" style="grid-template-columns:1fr;margin-top:8px">
              <label>Visa apposé par</label>
              <input type="text" id="visa-par" value="économiste">
            </div>
            <div class="pv-visa">
              <button class="pv-btn primaire" id="valider-piece">Valider cette pièce</button>
              <button class="pv-btn" id="reprendre-calcul">Reprendre le calcul</button>
            </div>
            <span class="st st-a-valider" id="etat-local">État de la pièce : à valider</span>
            <h3 style="margin-top:14px">Ouvertures</h3>
            <div id="liste-ouvertures"></div>
            <div class="pv-champ" style="grid-template-columns:1fr 62px 62px">
              <select id="o-type">{ouv_options}</select>
              <input type="number" step="0.05" id="o-largeur" value="0.90" title="largeur (m)">
              <input type="number" step="0.05" id="o-hauteur" value="2.04" title="hauteur (m)">
            </div>
            <button class="pv-btn" id="ajout-ouverture" style="width:100%">Ajouter l’ouverture</button>
            <h3 style="margin-top:14px">Équipements relevés</h3>
            <div id="equipements"></div>
          </div>
          <div id="prop-lineaire" style="display:none">
            <div class="pv-champ"><label>Nom</label><input type="text" id="l-nom"></div>
            <div class="pv-champ"><label>Nature</label>
              <select id="l-type">
                <option value="cloison">Cloison</option>
                <option value="gaine">Gaine technique</option>
                <option value="allee">Allège / tablette</option>
                <option value="reseau">Réseau</option>
                <option value="autre">Autre</option>
              </select></div>
            <div class="pv-champ"><label>Hauteur (m)</label>
              <input type="number" step="0.05" id="l-hauteur"></div>
            <div class="pv-champ" style="grid-template-columns:1fr"><label>Commentaire</label>
              <textarea id="l-commentaire"></textarea></div>
            <div class="pv-mesures">
              <div class="pv-mesure"><span>Longueur</span><b id="mes-longueur">0</b> ml</div>
            </div>
          </div>
          <button class="pv-btn danger" id="supprimer-sel" style="width:100%;margin-top:12px">
            Supprimer cet élément
          </button>
        </div>
      </div>
      <div class="pv-card" style="margin-top:12px">
        <h3>Note générale sur cette page</h3>
        <textarea id="notes-generales" placeholder="Ce que le plan ne montre pas, ce qu’il faut demander…">{html.escape(annotation.get("notes", ""))}</textarea>
        <p class="pv-aide">À l’enregistrement, la note de caractéristiques est réécrite avec
          toutes les pièces de toutes les pages. Les quantités sont recalculées côté serveur.</p>
        <a class="pv-btn" href="/plans/note?dossier={html.escape(dossier)}"
           style="display:block;text-align:center;text-decoration:none;margin-top:8px">
          Voir la note de caractéristiques
        </a>
      </div>
    </div>
  </div>
</div>

<form id="form-enregistrer" method="post" action="/api/plans" style="display:none">
  <input type="hidden" name="dossier" value="{html.escape(dossier)}">
  <input type="hidden" name="plan" value="{html.escape(plan)}">
  <input type="hidden" name="page" value="{page}">
  <textarea id="payload" name="payload"></textarea>
</form>

<script type="application/json" id="donnees">{_json_pour_script(donnees)}</script>
<script>{JS_PLANS}</script>
"""
    fil = ui.fil_ariane([("Accueil", "/"), ("Relevé sur plans", None)])
    return ui.page("Relevé sur plans — agent économiste TCE", corps, actif="plans", fil=fil,
                   css=CSS_PLANS)


def _unite(unite: str) -> str:
    """m2 → m², comme dans les notes : on écrit la vraie unité."""
    return {"m2": "m²", "m3": "m³"}.get(unite, unite)


def _ecart(ligne: dict) -> str:
    """Écart en pourcentage, ou tiret quand il n'y a rien à comparer.

    Sans quantité d'un côté ou de l'autre, un pourcentage n'aurait aucun sens : on écrit
    un tiret plutôt qu'un « -100 % » qui laisserait croire à une erreur de relevé.
    """
    valeur = ligne.get("ecart_pct")
    if valeur is None or not ligne.get("dpgf") or not ligne.get("releve"):
        return "—"
    from .core import num
    return f"{num(valeur, 1)} %"


_CLASSES_REGARD = {
    "concordant": ("st-validee", "concordant"),
    "écart à examiner": ("st-a-revalider", "écart à examiner"),
    "lot hors périmètre DPGF": ("st-a-valider", "lot hors périmètre DPGF"),
    "aucun relevé sur ce lot": ("st-a-valider", "aucun relevé sur ce lot"),
}


def _badge_regard(statut: str) -> str:
    """Lecture de la comparaison : le mot exact, avec la couleur qui va avec."""
    classe, libelle = _CLASSES_REGARD.get(statut, ("st-a-valider", statut))
    return f'<span class="st {classe}">{html.escape(libelle)}</span>'


def _badge_statut(statut: str) -> str:
    classes = {"validée": "st-validee", "à revalider": "st-a-revalider",
               "corrigée, à valider": "st-corrigee"}
    return f'<span class="st {classes.get(statut, "st-a-valider")}">{html.escape(statut)}</span>'


def page_validation(dossier: str, annotations: list, synthese: dict,
                    comparaison: list | None = None, regard: dict | None = None,
                    nom_dossier: str = "", bandeau: str = "") -> str:
    """Récapitulatif du métré : chaque grandeur, son état, et le regard sur la DPGF."""
    from . import metres_validation as visa

    from .core import num

    etat = synthese.get("validation") or {}
    lignes: list[str] = []
    for a in annotations:
        for local in a.locaux:
            valeurs = visa.valeurs(local, a.echelle)
            for cle, v in valeurs.items():
                rectif = ""
                if abs(v["ecart"]) > visa.TOLERANCE:
                    rectif = (f'<div class="muted" style="font-size:11.5px">'
                              f'calculé {v["calculee"]:,.2f} · {html.escape(v["motif"] or "motif à préciser")}'
                              f'</div>')
                visa_html = ""
                if v["statut"] == "validée" and v["valide_par"]:
                    visa_html = (f'<div class="muted" style="font-size:11px">'
                                 f'{html.escape(v["valide_par"])} · {html.escape(v["valide_le"])}</div>')
                lignes.append(
                    f'<tr><td><b>{html.escape(local.nom)}</b>'
                    f'<div class="muted" style="font-size:11px">{html.escape(a.plan)} · '
                    f'p.{a.page + 1}</div></td>'
                    f'<td class="mono">{cle}</td>'
                    f'<td class="n">{num(v["calculee"], 2)}</td>'
                    f'<td class="n"><b>{num(v["retenue"], 2)}</b>{rectif}</td>'
                    f'<td>{html.escape(_unite(v["unite"]))}</td>'
                    f'<td>{_badge_statut(v["statut"])}{visa_html}</td></tr>')

    total, validees = etat.get("total", 0), etat.get("validees", 0)
    reste = etat.get("reste_a_valider", 0)

    bloc_regard = ""
    if comparaison:
        corps = "".join(
            f'<tr><td class="mono">{html.escape(l["lot"])}</td>'
            f'<td>{html.escape(_unite(l["unite"]))}</td>'
            f'<td class="n">{num(l["dpgf"], 2) if l["dpgf"] else "—"}</td>'
            f'<td class="n">{num(l["releve"], 2) if l["releve"] else "—"}</td>'
            f'<td class="n">{_ecart(l)}</td>'
            f'<td>{_badge_regard(l["statut"])}</td></tr>'
            for l in comparaison)
        r = regard or {}
        bloc_regard = f"""
  <div class="card" style="margin-top:18px">
    <h2>Au regard de la DPGF — comparaison, jamais report</h2>
    <p class="sub">Le métré relevé sur les plans est mis en regard des quantités de la DPGF,
    lot par lot et par unité. <b>Rien n'est reporté automatiquement</b> : un écart se discute
    avec le maître d'œuvre, il ne se corrige pas dans son dos. Seuil de lecture :
    {r.get('seuil', 15):,.0f} %.</p>
    <p class="muted">{r.get('comparables', 0)} couple(s) lot/unité comparable(s) ·
    {r.get('concordantes', 0)} concordant(s) · <b>{r.get('signalees', 0)} à examiner</b> ·
    {r.get('hors_perimetre', 0)} lot(s) hors périmètre de la DPGF ·
    {r.get('sans_releve', 0)} lot(s) sans relevé.</p>
    <div class="tableau"><table><thead><tr><th>Lot</th><th>Unité</th>
      <th class="n">Quantité DPGF</th><th class="n">Quantité relevée</th><th class="n">Écart</th>
      <th>Lecture</th></tr></thead><tbody>{corps}</tbody></table></div>
    <p class="note-bas" style="margin-top:12px">La comparaison se fait sur les totaux par lot :
    apparier une ligne de DPGF et un local serait une supposition. Les quantités de la DPGF
    ne sont pas modifiées par cet écran.</p>
  </div>"""

    corps = f"""
{bandeau}
<div class="shell" style="padding:18px 0 46px">
  <div class="pv-barre">
    <a class="pv-btn" href="/plans?dossier={html.escape(dossier)}">← Retour au plan</a>
    <a class="pv-btn" href="/plans/note?dossier={html.escape(dossier)}">Note de caractéristiques</a>
    <a class="pv-btn" href="/plans/csv?dossier={html.escape(dossier)}">Caractéristiques (CSV)</a>
    <span style="flex:1"></span>
    <a class="pv-btn" href="/plans/metres?dossier={html.escape(dossier)}">Métré validé (CSV)</a>
  </div>

  <div class="card">
    <h1 style="font-size:22px;margin:0 0 6px">Récapitulatif du métré — {html.escape(nom_dossier or dossier)}</h1>
    <p class="muted" style="margin:0">Chaque grandeur calculée sur plan peut être corrigée
    (avec un motif) puis validée. Une valeur modifiée après validation repasse
    «&nbsp;à revalider&nbsp;» : aucun visa périmé n'est présenté comme valable.</p>
    <div class="grid c3" style="margin-top:14px">
      <div class="tuile"><div class="t">Grandeurs validées</div>
        <div class="v" style="font-size:22px;font-weight:700">{validees} / {total}</div>
        <div class="d">{num(etat.get('part_validee', 0), 1)} % du métré</div></div>
      <div class="tuile"><div class="t">Reste à valider</div>
        <div class="v" style="font-size:22px;font-weight:700">{reste}</div>
        <div class="d">corrections et visas à faire</div></div>
      <div class="tuile"><div class="t">État</div>
        <div class="v" style="font-size:18px;font-weight:700">
          {'validé' if etat.get('termine') else 'en cours'}</div>
        <div class="d">le métré n'entre pas dans la DPGF : il est relu</div></div>
    </div>
    <div class="actions" style="margin-top:14px">
      <a class="btn primaire" href="/plans?dossier={html.escape(dossier)}">Corriger sur le plan</a>
      <a class="btn ghost" href="/plans/note?dossier={html.escape(dossier)}">Lire la note</a>
    </div>
  </div>

  <div class="card" style="margin-top:18px">
    <h2>Grandeur par grandeur</h2>
    <p class="sub">Le tableau reprend chaque mesure : valeur calculée, valeur retenue,
    statut, et qui a validé. C'est la pièce à montrer en réunion de mise au point.</p>
    <div class="tableau ajuste"><table><thead><tr><th>Local</th><th>Grandeur</th>
      <th class="n">Calculé</th><th class="n">Retenu</th><th>Unité</th><th>État</th>
      </tr></thead><tbody>{''.join(lignes)}</tbody></table></div>
  </div>
{bloc_regard}
</div>
"""
    fil = ui.fil_ariane([("Accueil", "/"), ("Relevé sur plans", f"/plans?dossier={dossier}"),
                         ("Validation du métré", None)])
    return ui.page("Validation du métré — agent économiste TCE", corps, actif="plans",
                   fil=fil, css=CSS_PLANS)


def page_note_plans(dossier: str, note_texte: str, synthese: dict | None = None,
                    dossier_nom: str = "") -> str:
    corps = f"""
<div class="shell" style="padding:18px 0 46px">
  <div class="pv-barre">
    <a class="pv-btn" href="/plans?dossier={html.escape(dossier)}">← Retour au plan</a>
    <a class="pv-btn" href="/">Accueil</a>
    <span style="flex:1"></span>
    <a class="pv-btn" href="/plans/csv?dossier={html.escape(dossier)}">
      Caractéristiques (CSV)</a>
    <a class="pv-btn" href="/plans/validation?dossier={html.escape(dossier)}">
      Validation du métré</a>
  </div>
  <div class="card">
    {markdown_vers_html(note_texte)}
  </div>
</div>
"""
    fil = ui.fil_ariane([("Accueil", "/"), ("Relevé sur plans", f"/plans?dossier={dossier}"),
                         ("Note de caractéristiques", None)])
    return ui.page("Note de caractéristiques relevées — agent économiste TCE",
                   corps, actif="plans", fil=fil, css=CSS_PLANS)


# --------------------------------------------------------------------------- #
# Rendu Markdown minimal (titres, tableaux, listes, gras, code)
# --------------------------------------------------------------------------- #
_GRAS = re.compile(r"\*\*(.+?)\*\*")
_CODE = re.compile(r"`([^`]+)`")


def _en_ligne(texte: str) -> str:
    sortie = html.escape(texte)
    sortie = _GRAS.sub(r"<b>\1</b>", sortie)
    sortie = _CODE.sub(r"<code>\1</code>", sortie)
    return sortie


def markdown_vers_html(texte: str) -> str:
    """Rendu suffisant pour nos notes : titres, tableaux, listes, gras, code."""
    lignes = texte.splitlines()
    sortie: list[str] = []
    i = 0
    while i < len(lignes):
        ligne = lignes[i]
        if not ligne.strip():
            i += 1
            continue
        m = re.match(r"^(#{1,4})\s+(.*)$", ligne)
        if m:
            niveau = len(m.group(1))
            sortie.append(f"<h{niveau}>{_en_ligne(m.group(2))}</h{niveau}>")
            i += 1
            continue
        if ligne.lstrip().startswith("|") and i + 1 < len(lignes) \
                and re.match(r"^\s*\|[\s:|-]+\|\s*$", lignes[i + 1]):
            entetes = [c.strip() for c in ligne.strip().strip("|").split("|")]
            alignements = []
            for c in lignes[i + 1].strip().strip("|").split("|"):
                c = c.strip()
                alignements.append("right" if c.endswith(":") and not c.startswith(":")
                                   else "left")
            corps = []
            i += 2
            while i < len(lignes) and lignes[i].lstrip().startswith("|"):
                cellules = [c.strip() for c in lignes[i].strip().strip("|").split("|")]
                corps.append("<tr>" + "".join(
                    f'<td style="text-align:{a}">{_en_ligne(c)}</td>'
                    for c, a in zip(cellules, alignements)) + "</tr>")
                i += 1
            tete = "<tr>" + "".join(f"<th>{_en_ligne(e)}</th>" for e in entetes) + "</tr>"
            sortie.append(f'<div class="tableau"><table class="md"><thead>{tete}</thead>'
                          f'<tbody>{"".join(corps)}</tbody></table></div>')
            continue
        if ligne.lstrip().startswith(("- ", "* ")):
            elements = []
            while i < len(lignes) and lignes[i].lstrip().startswith(("- ", "* ")):
                elements.append(f"<li>{_en_ligne(lignes[i].lstrip()[2:])}</li>")
                i += 1
            sortie.append("<ul>" + "".join(elements) + "</ul>")
            continue
        paragraphe = []
        while i < len(lignes) and lignes[i].strip() and not lignes[i].lstrip().startswith(
                ("#", "|", "- ", "* ")):
            paragraphe.append(lignes[i].strip())
            i += 1
        sortie.append(f"<p>{_en_ligne(' '.join(paragraphe))}</p>")
    return "\n".join(sortie)
