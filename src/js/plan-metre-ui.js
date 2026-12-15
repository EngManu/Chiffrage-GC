/* ===== js/plan-metre-ui.js ====================================================
   BatiChif — plan & métré : interface

   Un seul onglet, trois zones (combo des deux maquettes) :
     • gauche  : arborescence étages / locaux, avec ajout, renommage, suppression ;
     • centre  : le plan (PDF ou image) avec dessin par-dessus — pièces, linéaires,
                 points singuliers, calibrage de l'échelle ;
     • droite  : propriétés du local sélectionné (usage, hauteurs, finitions,
                 ouvertures, utilités) ;
     • bas     : quantités et P.U validés par défaut, prêts pour les documents.

   Une fenêtre « Paramètres du plan & DCE » porte l'échelle, les hypothèses et
   les données d'affaire reprises dans la note.
   ============================================================================ */
window.App = window.App || {};

App.planMetreUi = (function () {
  'use strict';

  const M = () => App.planMetre;
  const C = () => App.core;
  const ech = (s) => String(s == null ? '' : s)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  const num = (v, d) => { const n = parseFloat(v); return isFinite(n) ? n : (d == null ? 0 : d); };

  const COULEURS = {
    sejour: '#0891b2', chambre: '#2563eb', cuisine: '#d97706', sdb: '#0d9488',
    wc: '#7c3aed', bureau: '#db2777', circulation: '#64748b', entree: '#0e7490',
    technique: '#525252', buanderie: '#65a30d', garage: '#b45309',
    terrasse: '#16a34a', autre: '#94a3b8'
  };

  const ui = {
    outil: 'piece',
    trace: [],
    sel: null,          // {type:'local'|'lineaire'|'point', id}
    zoom: 1,
    doc: null,          // document pdf.js
    page: 0,
    plan: { w: 1200, h: 800 },
    nomFichier: '',
    chargement: false,
    calib: [],          // points de calibrage en attente
    historique: [],
    futur: [],
    glisse: null,
    sectionParams: 'affaire'
  };

  const r2 = (n) => new Intl.NumberFormat('fr-FR', { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(num(n, 0));
  const r0 = (n) => new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 0 }).format(num(n, 0));

  /* ---------------- instantanés (annuler / rétablir) ---------------- */
  function avant() {
    try {
      ui.historique.push(M().exporterJSON());
      if (ui.historique.length > 40) ui.historique.shift();
      ui.futur.length = 0;
    } catch (e) { /* ignoré */ }
  }
  function annuler() {
    if (!ui.historique.length) return false;
    ui.futur.push(M().exporterJSON());
    M().importerJSON(ui.historique.pop());
    rendre();
    return true;
  }
  function retablir() {
    if (!ui.futur.length) return false;
    ui.historique.push(M().exporterJSON());
    M().importerJSON(ui.futur.pop());
    rendre();
    return true;
  }

  /* ---------------- chargement du plan ---------------- */
  function chargerFichier(fichier) {
    if (!fichier) return;
    ui.nomFichier = fichier.name || 'plan';
    ui.chargement = true;
    majBarre();
    const estPdf = /pdf/i.test(fichier.type || '') || /\.pdf$/i.test(fichier.name || '');
    if (estPdf) {
      App.plan.ensurePdfJs().then(pdfjsLib => {
        const lecteur = new FileReader();
        lecteur.onload = () => {
          pdfjsLib.getDocument({ data: lecteur.result }).promise.then(doc => {
            ui.doc = doc;
            const pages = [];
            let reste = doc.numPages;
            for (let n = 1; n <= doc.numPages; n++) {
              doc.getPage(n).then(pg => {
                const vp = pg.getViewport({ scale: 2 });
                pages[n - 1] = { n: n, w: Math.round(vp.width), h: Math.round(vp.height) };
                if (--reste === 0) {
                  const e = M().etat();
                  e.pages = pages.filter(Boolean);
                  if (!e.etages.length) M().ajouterEtage('Rez-de-chaussée', 0);
                  ui.page = 0;
                  M().definirPlanActif(fichier.name, pages.filter(Boolean));
                  M().sauver();
                  rendrePage(1).then(() => {
                    ui.chargement = false;
                    rendre();
                    toast('Plan actif : ' + fichier.name + ' — c\'est lui qui sera chiffré');
                  });
                }
              }).catch(() => { if (--reste === 0) { ui.chargement = false; rendre(); } });
            }
          }).catch(err => {
            ui.chargement = false;
            rendre();
            toast('PDF illisible : ' + err.message, true);
          });
        };
        lecteur.onerror = () => { ui.chargement = false; rendre(); toast('Fichier illisible', true); };
        lecteur.readAsArrayBuffer(fichier);
      }).catch(err => {
        ui.chargement = false;
        rendre();
        toast('Lecteur PDF indisponible : ' + err.message, true);
      });
    } else {
      App.plan.chargerImage(fichier).then(charge => {
        ui.doc = null;
        const e = M().etat();
        e.pages = [{ n: 1, w: charge.largeur, h: charge.hauteur }];
        if (!e.etages.length) M().ajouterEtage('Rez-de-chaussée', 0);
        ui.page = 0;
        M().definirPlanActif(fichier.name, e.pages);
        M().sauver();
        dessinerImage(charge.image, charge.largeur, charge.hauteur);
        ui.chargement = false;
        rendre();
        toast('Plan actif : ' + fichier.name + ' — c\'est lui qui sera chiffré');
      }).catch(err => {
        ui.chargement = false;
        rendre();
        toast('Image illisible : ' + err.message, true);
      });
    }
  }

  function dessinerImage(img, w, h) {
    const cv = document.getElementById('pm-canvas');
    if (!cv) return;
    ui.plan = { w: w, h: h };
    cv.width = w; cv.height = h;
    const ctx = cv.getContext('2d');
    ctx.fillStyle = '#fff'; ctx.fillRect(0, 0, w, h);
    ctx.drawImage(img, 0, 0, w, h);
    appliquerTaille();
  }

  function rendrePage(n) {
    return new Promise((resolve) => {
      if (!ui.doc) { resolve(false); return; }
      ui.doc.getPage(n).then(pg => {
        const vp = pg.getViewport({ scale: 2 });
        const cv = document.getElementById('pm-canvas');
        if (!cv) { resolve(false); return; }
        ui.plan = { w: Math.round(vp.width), h: Math.round(vp.height) };
        cv.width = ui.plan.w; cv.height = ui.plan.h;
        const ctx = cv.getContext('2d');
        ctx.fillStyle = '#fff'; ctx.fillRect(0, 0, cv.width, cv.height);
        pg.render({ canvasContext: ctx, viewport: vp }).promise.then(() => {
          ui.page = n - 1;
          M().etat().pageCourante = ui.page;
          appliquerTaille();
          majOverlay();
          resolve(true);
        }).catch(() => resolve(false));
      }).catch(() => resolve(false));
    });
  }

  /* fond blanc quand aucun plan n'est chargé : le dessin reste possible */
  function fondBlanc() {
    const cv = document.getElementById('pm-canvas');
    if (!cv || cv.width) return;
    /* on reprend les dimensions du plan mémorisé : les annotations restent cadrées */
    const pages = M().etat().pages || [];
    const pg = pages[ui.page];
    if (pg && pg.w > 0 && pg.h > 0) ui.plan = { w: pg.w, h: pg.h };
    cv.width = ui.plan.w; cv.height = ui.plan.h;
    const ctx = cv.getContext('2d');
    ctx.fillStyle = '#fff'; ctx.fillRect(0, 0, cv.width, cv.height);
    ctx.strokeStyle = '#eef2f7'; ctx.lineWidth = 1;
    for (let x = 0; x < cv.width; x += 100) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, cv.height); ctx.stroke(); }
    for (let y = 0; y < cv.height; y += 100) { ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(cv.width, y); ctx.stroke(); }
    appliquerTaille();
  }

  function appliquerTaille() {
    const cv = document.getElementById('pm-canvas');
    const svg = document.getElementById('pm-svg');
    if (!cv || !svg) return;
    cv.style.width = (ui.plan.w * ui.zoom) + 'px';
    cv.style.height = (ui.plan.h * ui.zoom) + 'px';
    svg.style.width = (ui.plan.w * ui.zoom) + 'px';
    svg.style.height = (ui.plan.h * ui.zoom) + 'px';
    svg.setAttribute('viewBox', '0 0 ' + ui.plan.w + ' ' + ui.plan.h);
  }

  /* ---------------- construction ---------------- */
  function construire(zone) {
    zone.innerHTML = `
      <div class="pm">
        <div class="pm-barre" id="pm-barre"></div>
        <input type="file" id="pm-fichier" accept="application/pdf,image/*" hidden>
        <div class="pm-corps">
          <aside class="pm-panneau pm-gauche" id="pm-arbo"></aside>
          <div class="pm-scene" id="pm-scene">
            <div class="pm-vide" id="pm-vide"></div>
            <canvas id="pm-canvas"></canvas>
            <svg id="pm-svg" xmlns="http://www.w3.org/2000/svg"></svg>
          </div>
          <aside class="pm-panneau pm-droite" id="pm-props"></aside>
        </div>
        <div class="pm-bas" id="pm-bas"></div>
      </div>`;

    const champ = zone.querySelector('#pm-fichier');
    champ.onchange = () => {
      const f = champ.files && champ.files[0];
      if (f) chargerFichier(f);
      champ.value = '';
    };
    const svg = zone.querySelector('#pm-svg');
    svg.addEventListener('click', surClic);
    svg.addEventListener('mousemove', surDeplacement);
    svg.addEventListener('mousedown', surAppui);
    svg.addEventListener('dblclick', surDoubleClic);
    const scene = zone.querySelector('#pm-scene');
    scene.addEventListener('wheel', surMolette, { passive: false });
    window.addEventListener('keydown', surTouche);
  }

  /* une seule fenêtre modale pour tout l'onglet (et pour les autres onglets) */
  function conteneurModale() {
    let m = document.getElementById('pm-modale');
    if (!m) {
      m = document.createElement('div');
      m.id = 'pm-modale';
      m.className = 'pm-modale';
      m.hidden = true;
      document.body.appendChild(m);
    }
    return m;
  }

  function toast(msg, erreur) {
    try { App.ui.toast(msg, erreur); } catch (e) { console.log(msg); }
  }

  /* ---------------- barre d'outils ---------------- */
  const OUTILS = [
    { id: 'piece', libelle: 'Pièce', aide: 'Cliquez les angles, double-clic ou clic sur le premier point pour fermer' },
    { id: 'lineaire', libelle: 'Linéaire', aide: 'Deux clics : début et fin. Le tracé continue pour enchaîner' },
    { id: 'point', libelle: 'Point', aide: 'Un clic : poteau, regard, gaine, point singulier' },
    { id: 'calibrer', libelle: 'Échelle', aide: 'Deux clics sur une cote connue, puis saisie de la longueur réelle' },
    { id: 'select', libelle: 'Sélection', aide: 'Cliquez un élément ; glissez les sommets pour corriger' }
  ];

  function majBarre() {
    const z = document.getElementById('pm-barre');
    if (!z) return;
    const e = M().etat();
    const pages = e.pages || [];
    const outil = OUTILS.find(o => o.id === ui.outil) || OUTILS[0];
    z.innerHTML = `
      <button class="btn btn-grand btn-petit" id="pm-charger">📂 ${ui.nomFichier ? 'Changer de plan' : 'Charger un plan (PDF / image)'}</button>
      <span class="pm-fichier">${ui.nomFichier ? ech(ui.nomFichier) : 'aucun plan chargé'}</span>
      ${pages.length > 1 ? `<span class="pm-pages">
        <button class="btn btn-petit" id="pm-page-prec" ${ui.page <= 0 ? 'disabled' : ''}>◀</button>
        <b>page ${ui.page + 1}/${pages.length}</b>
        <button class="btn btn-petit" id="pm-page-suiv" ${ui.page >= pages.length - 1 ? 'disabled' : ''}>▶</button>
      </span>` : ''}
      <span class="pm-sep"></span>
      <span class="pm-outils">
        ${OUTILS.map(o => `<button class="btn btn-petit pm-outil${ui.outil === o.id ? ' on' : ''}" data-outil="${o.id}" title="${ech(o.aide)}">${o.libelle}</button>`).join('')}
      </span>
      <span class="pm-sep"></span>
      <button class="btn btn-petit" id="pm-zoom-moins">−</button>
      <b class="pm-zoom">${Math.round(ui.zoom * 100)} %</b>
      <button class="btn btn-petit" id="pm-zoom-plus">+</button>
      <button class="btn btn-petit" id="pm-ajuster">Ajuster</button>
      <span class="pm-sep"></span>
      <button class="btn btn-petit" id="pm-annuler" ${ui.historique.length ? '' : 'disabled'}>↶</button>
      <button class="btn btn-petit" id="pm-retablir" ${ui.futur.length ? '' : 'disabled'}>↷</button>
      <span class="pm-pousse"></span>
      <button class="btn btn-petit" id="pm-demo">🧪 Démo</button>
      <button class="btn btn-grand btn-petit" id="pm-defaut">⚡ Chiffrage par défaut</button>
      <button class="btn btn-petit" id="pm-params">⚙ Paramètres du plan (DCE)</button>
      <button class="btn btn-petit" id="pm-apercu">👁 Aperçu de la note</button>
      <button class="btn btn-grand btn-petit" id="pm-note">📄 Note → PDF</button>
      <div class="pm-aide">${ech(outil.aide)}${M().pxM() > 0 ? ' · échelle ' + r2(M().pxM()) + ' px/m' : ' · ⚠ échelle non définie'}</div>
    `;
    const $ = (s) => z.querySelector(s);
    $('#pm-charger').onclick = () => document.getElementById('pm-fichier').click();
    const pp = $('#pm-page-prec'), ps = $('#pm-page-suiv');
    if (pp) pp.onclick = () => rendrePage(Math.max(1, ui.page));
    if (ps) ps.onclick = () => rendrePage(Math.min(pages.length, ui.page + 2));
    z.querySelectorAll('[data-outil]').forEach(b => {
      b.onclick = () => {
        ui.outil = b.dataset.outil;
        ui.trace = [];
        if (ui.outil === 'calibrer') ui.calib = [];
        majBarre(); majOverlay(); majProprietes();
      };
    });
    $('#pm-zoom-moins').onclick = () => { ui.zoom = Math.max(0.15, ui.zoom / 1.25); appliquerTaille(); majBarre(); };
    $('#pm-zoom-plus').onclick = () => { ui.zoom = Math.min(6, ui.zoom * 1.25); appliquerTaille(); majBarre(); };
    $('#pm-ajuster').onclick = () => ajuster();
    $('#pm-annuler').onclick = () => { if (annuler()) toast('Annulé'); };
    $('#pm-retablir').onclick = () => { if (retablir()) toast('Rétabli'); };
    $('#pm-params').onclick = () => ouvrirParams('affaire');
    $('#pm-demo').onclick = () => lancerDemo();
    $('#pm-defaut').onclick = () => lancerChiffrageDefaut();
    $('#pm-apercu').onclick = () => apercuNote();
    $('#pm-note').onclick = () => exporterPDF();
    const vide = document.getElementById('pm-vide');
    const annotations = e.locaux.length + e.lineaires.length + e.points.length;
    const vierge = !ui.nomFichier && !annotations;
    if (vide) {
      vide.innerHTML = (!ui.nomFichier && annotations) ?
        `<div class="pm-rappel-plan">📄 Plan non chargé — rechargez le fichier : les ${annotations} annotation(s) sont déjà en place.</div>` :
        vierge ?
        `<div class="pm-vide-boite">
          <div class="pm-vide-ic">📐</div>
          <b>Chargez un plan pour commencer</b>
          <div class="hint">PDF (multi-pages) ou image. Les annotations sont conservées dans le projet ;
          après un rechargement, il suffit de recharger le même plan.<br>
          Sans plan, vous pouvez tout de même saisir les paramètres et les locaux à la main.</div>
          <button class="btn btn-grand btn-petit" id="pm-vide-charger">📂 Charger un plan</button>
        </div>` : '';
      const b = document.getElementById('pm-vide-charger');
      if (b) b.onclick = () => document.getElementById('pm-fichier').click();
    }
  }

  function ajuster() {
    const scene = document.getElementById('pm-scene');
    if (!scene) return;
    const lw = scene.clientWidth - 24, lh = scene.clientHeight - 24;
    if (!lw || !lh) return;
    ui.zoom = Math.max(0.15, Math.min(4, Math.min(lw / ui.plan.w, lh / ui.plan.h)));
    appliquerTaille(); majBarre();
  }

  /* ---------------- arborescence ---------------- */
  function majArbo() {
    const z = document.getElementById('pm-arbo');
    if (!z) return;
    const e = M().etat();
    const etages = e.etages;
    z.innerHTML = `
      <div class="pm-titre-panneau">
        <span>Étages et locaux</span>
        <button class="btn btn-petit" id="pm-add-etage" title="Ajouter un niveau">+ Étage</button>
      </div>
      <div class="pm-arbo-liste">
        ${etages.length ? etages.map(et => {
          const ls = M().locaux(et.id);
          const surf = ls.reduce((s, l) => s + M().quantites(l).surface, 0);
          return `
            <div class="pm-etage" data-etage="${et.id}">
              <div class="pm-etage-tete">
                <input class="pm-etage-nom" data-etage-nom="${et.id}" value="${ech(et.nom)}" aria-label="Nom de l'étage">
                <span class="pm-etage-s">${r2(surf)} m²</span>
                <button class="btn btn-petit pm-petit" data-page-etage="${et.id}" title="Page du plan pour ce niveau">p${num(et.page, 0) + 1}</button>
                <button class="btn btn-petit pm-petit" data-del-etage="${et.id}" title="Supprimer l'étage et ses locaux">🗑</button>
              </div>
              ${ls.length ? ls.map(l => {
                const q = M().quantites(l);
                const on = ui.sel && ui.sel.type === 'local' && ui.sel.id === l.id;
                return `<div class="pm-local${on ? ' on' : ''}" data-local="${l.id}">
                  <span class="pm-puce" style="background:${COULEURS[l.type] || '#94a3b8'}"></span>
                  <span class="pm-local-nom">${ech(l.nom)}</span>
                  <span class="pm-local-usage">${ech((M().TYPES[l.type] || {}).libelle || l.type)}</span>
                  <span class="pm-local-s">${M().pxM() > 0 ? r2(q.surface) + ' m²' : '—'}</span>
                </div>`;
              }).join('') : '<div class="pm-vide-liste">Aucun local — utilisez l\'outil « Pièce » sur le plan.</div>'}
            </div>`;
        }).join('') : '<div class="pm-vide-liste">Aucun étage. Cliquez sur « + Étage ».</div>'}
      </div>
      <div class="pm-arbo-pied">
        <button class="btn btn-petit" id="pm-import">📥 Importer un métré (JSON)</button>
        <button class="btn btn-petit" id="pm-export">💾 Exporter le métré (JSON)</button>
      </div>`;

    z.querySelector('#pm-add-etage').onclick = () => {
      avant();
      const et = M().ajouterEtage();
      toast('Étage ajouté : ' + et.nom);
      rendre();
    };
    z.querySelectorAll('[data-local]').forEach(d => {
      d.onclick = () => { ui.sel = { type: 'local', id: d.dataset.local }; majArbo(); majProprietes(); majOverlay(); };
    });
    z.querySelectorAll('[data-etage-nom]').forEach(inp => {
      inp.onchange = () => { avant(); M().majEtage(inp.dataset.etageNom, { nom: inp.value }); majArbo(); };
    });
    z.querySelectorAll('[data-del-etage]').forEach(b => {
      b.onclick = () => {
        const et = M().etage(b.dataset.delEtage);
        if (!et) return;
        const nb = M().locaux(et.id).length;
        if (!confirm('Supprimer « ' + et.nom + ' »' + (nb ? ' et ses ' + nb + ' local(aux)' : '') + ' ?')) return;
        avant(); M().supprimerEtage(et.id); ui.sel = null; rendre();
      };
    });
    z.querySelectorAll('[data-page-etage]').forEach(b => {
      b.onclick = () => {
        const et = M().etage(b.dataset.pageEtage);
        if (!et) return;
        avant();
        M().majEtage(et.id, { page: ui.page });
        toast('« ' + et.nom + ' » rattaché à la page ' + (ui.page + 1));
        majArbo();
      };
    });
    z.querySelector('#pm-export').onclick = () => {
      C().telecharger(nomFichier('metre-plan') + '.json', M().exporterJSON(), 'application/json', true);
      toast('Métré exporté en JSON');
    };
    z.querySelector('#pm-import').onclick = () => {
      const inp = document.createElement('input');
      inp.type = 'file'; inp.accept = '.json,application/json';
      inp.onchange = () => {
        const f = inp.files && inp.files[0];
        if (!f) return;
        const fr = new FileReader();
        fr.onload = () => {
          if (M().importerJSON(fr.result)) { ui.sel = null; rendre(); toast('Métré importé'); }
          else toast('Fichier de métré non reconnu', true);
        };
        fr.readAsText(f);
      };
      inp.click();
    };
  }

  /* ---------------- propriétés ---------------- */
  function majProprietes() {
    const z = document.getElementById('pm-props');
    if (!z) return;
    const sel = ui.sel;
    if (!sel) {
      z.innerHTML = `
        <div class="pm-titre-panneau"><span>Propriétés</span></div>
        <div class="pm-aide-props">
          <p>Sélectionnez un local sur le plan ou dans la liste pour régler :</p>
          <ul>
            <li>son <b>usage</b> (séjour, chambre, salle de bain…) qui préremplit les finitions et les utilités ;</li>
            <li>sa <b>hauteur sous plafond</b> et ses <b>ouvertures</b> (déduites des murs) ;</li>
            <li>ses <b>revêtements</b> de sol et de mur, ses <b>plinthes</b> ;</li>
            <li>ses <b>utilités</b> : prises, points lumineux, points d'eau, évacuations, VMC.</li>
          </ul>
          <p class="hint">Astuce : après avoir dessiné, passez en outil « Sélection » pour glisser un sommet
          et corriger la forme. <b>Suppr.</b> efface l'élément sélectionné.</p>
        </div>`;
      return;
    }
    if (sel.type === 'local') return propsLocal(z, M().local(sel.id));
    if (sel.type === 'lineaire') return propsLineaire(z, M().etat().lineaires.find(x => x.id === sel.id));
    if (sel.type === 'point') return propsPoint(z, M().etat().points.find(x => x.id === sel.id));
  }

  function propsLocal(z, l) {
    if (!l) { z.innerHTML = '<div class="hint" style="padding:12px">Local introuvable.</div>'; return; }
    const q = M().quantites(l);
    const etages = M().etages();
    z.innerHTML = `
      <div class="pm-titre-panneau"><span>Local</span>
        <span class="pm-chip" style="background:${COULEURS[l.type] || '#94a3b8'}">${ech((M().TYPES[l.type] || {}).libelle || l.type)}</span>
      </div>
      <div class="pm-form">
        <label>Nom<input data-ch="nom" value="${ech(l.nom)}"></label>
        <label>Usage
          <select data-ch="type">
            ${Object.keys(M().TYPES).map(k => `<option value="${k}"${l.type === k ? ' selected' : ''}>${ech(M().TYPES[k].libelle)}</option>`).join('')}
          </select>
        </label>
        <label>Étage
          <select data-ch="etageId">
            ${etages.map(x => `<option value="${x.id}"${l.etageId === x.id ? ' selected' : ''}>${ech(x.nom)}</option>`).join('')}
          </select>
        </label>
        <div class="pm-duo">
          <label>HSP (m)<input data-ch="hsp" type="number" step="0.01" min="0" value="${num(l.hsp, 2.5)}"></label>
          <label>Chauffage (W/m²)<input data-ch="wm2" type="number" step="1" min="0" value="${num(l.wm2, 50)}"></label>
        </div>
        <div class="pm-duo">
          <label>Sol
            <select data-ch="sol">${M().SOLS.map(s => `<option value="${s.code}"${l.sol === s.code ? ' selected' : ''}>${ech(s.libelle)}</option>`).join('')}</select>
          </label>
          <label>Murs
            <select data-ch="mur">${M().MURS.map(s => `<option value="${s.code}"${l.mur === s.code ? ' selected' : ''}>${ech(s.libelle)}</option>`).join('')}</select>
          </label>
        </div>
        <label class="pm-case"><input type="checkbox" data-ch="plinthe" ${l.plinthe ? 'checked' : ''}> Plinthes dans ce local</label>

        <div class="carte-sous">Ouvertures (déduites des murs)</div>
        <div class="pm-trio">
          <label>Portes<input data-ch="ouv" data-ouv="portes" type="number" min="0" step="1" value="${num((l.ouvertures || {}).portes, 0)}"></label>
          <label>Fenêtres<input data-ch="ouv" data-ouv="fenetres" type="number" min="0" step="1" value="${num((l.ouvertures || {}).fenetres, 0)}"></label>
          <label>Baies<input data-ch="ouv" data-ouv="baies" type="number" min="0" step="1" value="${num((l.ouvertures || {}).baies, 0)}"></label>
        </div>

        <div class="carte-sous">Utilités</div>
        <div class="pm-trio">
          <label>Prises<input data-ch="uit" data-uit="prises" type="number" min="0" step="1" value="${num((l.uit || {}).prises, 0)}"></label>
          <label>Lumineux<input data-ch="uit" data-uit="lumieres" type="number" min="0" step="1" value="${num((l.uit || {}).lumieres, 0)}"></label>
          <label>Points d'eau<input data-ch="uit" data-uit="eau" type="number" min="0" step="1" value="${num((l.uit || {}).eau, 0)}"></label>
        </div>
        <div class="pm-duo">
          <label>Évacuations<input data-ch="uit" data-uit="evac" type="number" min="0" step="1" value="${num((l.uit || {}).evac, 0)}"></label>
          <label>Bouches VMC<input data-ch="uit" data-uit="vmc" type="number" min="0" step="1" value="${num((l.uit || {}).vmc, 0)}"></label>
        </div>
        <label>Note<textarea data-ch="note" rows="2">${ech(l.note || '')}</textarea></label>
      </div>

      <div class="pm-mesures">
        <div><span>Surface</span><b>${M().pxM() > 0 ? r2(q.surface) + ' m²' : '—'}</b></div>
        <div><span>Périmètre</span><b>${M().pxM() > 0 ? r2(q.perimetre) + ' ml' : '—'}</b></div>
        <div><span>Murs nets</span><b>${M().pxM() > 0 ? r2(q.murs) + ' m²' : '—'}</b></div>
        <div><span>Plafond</span><b>${M().pxM() > 0 ? r2(q.plafond) + ' m²' : '—'}</b></div>
        <div><span>Plinthes</span><b>${l.plinthe ? (M().pxM() > 0 ? r2(q.plinthes) + ' ml' : '—') : '—'}</b></div>
        <div><span>Chauffage</span><b>${r2(q.chauffageKW)} kW</b></div>
      </div>

      <div class="pm-actions">
        <button class="btn btn-petit" data-act="dupliquer">⧉ Dupliquer</button>
        <button class="btn btn-petit" data-act="centre">⊙ Recentrer</button>
        <button class="btn btn-petit pm-danger" data-act="supprimer">🗑 Supprimer</button>
      </div>`;

    z.querySelectorAll('[data-ch]').forEach(inp => {
      inp.onchange = () => {
        avant();
        const ch = inp.dataset.ch;
        if (ch === 'ouv') {
          const o = Object.assign({}, l.ouvertures || {});
          o[inp.dataset.ouv] = num(inp.value, 0);
          M().majLocal(l.id, { ouvertures: o });
        } else if (ch === 'uit') {
          const u = Object.assign({}, l.uit || {});
          u[inp.dataset.uit] = num(inp.value, 0);
          M().majLocal(l.id, { uit: u });
        } else if (ch === 'type') {
          M().changerType(l.id, inp.value);
        } else if (ch === 'plinthe') {
          M().majLocal(l.id, { plinthe: inp.checked });
        } else if (ch === 'hsp' || ch === 'wm2') {
          M().majLocal(l.id, { [ch]: num(inp.value, ch === 'hsp' ? 2.5 : 50) });
        } else {
          M().majLocal(l.id, { [ch]: inp.value });
        }
        majArbo(); majProprietes(); majTableaux(); majOverlay();
      };
    });
    z.querySelectorAll('[data-act]').forEach(b => {
      b.onclick = () => {
        if (b.dataset.act === 'dupliquer') { avant(); const c = M().dupliquerLocal(l.id); if (c) { ui.sel = { type: 'local', id: c.id }; rendre(); } }
        if (b.dataset.act === 'supprimer') {
          if (!confirm('Supprimer « ' + l.nom + ' » ?')) return;
          avant(); M().supprimerLocal(l.id); ui.sel = null; rendre();
        }
        if (b.dataset.act === 'centre') {
          const scene = document.getElementById('pm-scene');
          const cx = l.points.reduce((s, p) => s + p[0], 0) / l.points.length * ui.zoom;
          const cy = l.points.reduce((s, p) => s + p[1], 0) / l.points.length * ui.zoom;
          scene.scrollTo({ left: Math.max(0, cx - scene.clientWidth / 2), top: Math.max(0, cy - scene.clientHeight / 2), behavior: 'smooth' });
        }
      };
    });
  }

  function propsLineaire(z, li) {
    if (!li) { z.innerHTML = '<div class="hint" style="padding:12px">Linéaire introuvable.</div>'; return; }
    const lg = M().enMetres(M().dist(li.a, li.b));
    z.innerHTML = `
      <div class="pm-titre-panneau"><span>Linéaire</span></div>
      <div class="pm-form">
        <label>Désignation<input data-lch="nom" value="${ech(li.nom)}"></label>
        <label>Type
          <select data-lch="type">
            ${['cloison', 'reseau', 'gaine', 'limite', 'autre'].map(t => `<option value="${t}"${li.type === t ? ' selected' : ''}>${t}</option>`).join('')}
          </select>
        </label>
        <div class="pm-duo">
          <label>Hauteur (m)<input data-lch="hauteur" type="number" step="0.01" min="0" value="${num(li.hauteur, 2.5)}"></label>
          <label>Épaisseur (m)<input data-lch="epaisseur" type="number" step="0.01" min="0" value="${num(li.epaisseur, 0.1)}"></label>
        </div>
      </div>
      <div class="pm-mesures">
        <div><span>Longueur</span><b>${M().pxM() > 0 ? r2(lg) + ' ml' : '—'}</b></div>
        <div><span>Développé</span><b>${M().pxM() > 0 && li.type === 'cloison' ? r2(lg * num(li.hauteur, 2.5)) + ' m²' : '—'}</b></div>
      </div>
      <div class="pm-actions"><button class="btn btn-petit pm-danger" data-lact="supprimer">🗑 Supprimer</button></div>`;
    z.querySelectorAll('[data-lch]').forEach(inp => {
      inp.onchange = () => {
        avant();
        const v = inp.dataset.lch === 'nom' || inp.dataset.lch === 'type' ? inp.value : num(inp.value, 0);
        M().majLineaire(li.id, { [inp.dataset.lch]: v });
        majTableaux(); majOverlay();
      };
    });
    z.querySelector('[data-lact="supprimer"]').onclick = () => {
      avant(); M().supprimerLineaire(li.id); ui.sel = null; rendre();
    };
  }

  function propsPoint(z, pt) {
    if (!pt) { z.innerHTML = '<div class="hint" style="padding:12px">Point introuvable.</div>'; return; }
    z.innerHTML = `
      <div class="pm-titre-panneau"><span>Point singulier</span></div>
      <div class="pm-form">
        <label>Désignation<input data-pch="nom" value="${ech(pt.nom)}"></label>
        <label>Type
          <select data-pch="type">
            ${['poteau', 'regard', 'gaine', 'reservation', 'autre'].map(t => `<option value="${t}"${pt.type === t ? ' selected' : ''}>${t}</option>`).join('')}
          </select>
        </label>
        <label>Quantité<input data-pch="quantite" type="number" min="1" step="1" value="${num(pt.quantite, 1)}"></label>
      </div>
      <div class="pm-actions"><button class="btn btn-petit pm-danger" data-pact="supprimer">🗑 Supprimer</button></div>`;
    z.querySelectorAll('[data-pch]').forEach(inp => {
      inp.onchange = () => {
        avant();
        const v = inp.dataset.pch === 'quantite' ? num(inp.value, 1) : inp.value;
        M().majPoint(pt.id, { [inp.dataset.pch]: v });
        majTableaux(); majOverlay();
      };
    });
    z.querySelector('[data-pact="supprimer"]').onclick = () => {
      avant(); M().supprimerPoint(pt.id); ui.sel = null; rendre();
    };
  }

  /* ---------------- tableaux du bas ---------------- */
  function majTableaux() {
    const z = document.getElementById('pm-bas');
    if (!z) return;
    const T = M().totauxGlobaux();
    const TP = M().totauxPostes();
    const etages = M().etages();
    const nomEtage = (id) => (etages.find(e => e.id === id) || {}).nom || '—';

    z.innerHTML = `
      <div class="pm-bas-grille">
        <div class="carte pm-tableau">
          <div class="pm-tableau-tete">
            <b>Quantités par local</b>
            <span class="hint">${T.nbLocaux} local(aux) · ${M().pxM() > 0 ? r2(T.surface) + ' m²' : 'échelle à définir'}</span>
          </div>
          <div class="pm-defile">
            <table class="table">
              <thead><tr><th>Local</th><th>Étage</th><th>Usage</th><th>Sol m²</th><th>Périm. ml</th>
                <th>Murs m²</th><th>Plafond m²</th><th>Plinthes ml</th><th>Portes</th><th>Fen.</th><th>Baies</th>
                <th>Prises</th><th>Lum.</th><th>Eau</th><th>VMC</th><th>Chauff. kW</th></tr></thead>
              <tbody>
                ${M().quantitesToutes().map(x => {
                  const q = x.q, l = x.local;
                  return `<tr data-ligne="${l.id}" class="${ui.sel && ui.sel.id === l.id ? 'on' : ''}">
                    <td><b>${ech(l.nom)}</b></td><td>${ech(nomEtage(l.etageId))}</td>
                    <td>${ech((M().TYPES[l.type] || {}).libelle || l.type)}</td>
                    <td>${r2(q.surface)}</td><td>${r2(q.perimetre)}</td><td>${r2(q.murs)}</td>
                    <td>${r2(q.plafond)}</td><td>${l.plinthe ? r2(q.plinthes) : '—'}</td>
                    <td>${q.ouvertures.portes}</td><td>${q.ouvertures.fenetres}</td><td>${q.ouvertures.baies}</td>
                    <td>${q.uit.prises}</td><td>${q.uit.lumieres}</td><td>${q.uit.eau}</td><td>${q.uit.vmc}</td>
                    <td>${r2(q.chauffageKW)}</td></tr>`;
                }).join('') || '<tr><td colspan="16" class="hint">Aucun local : dessinez une pièce sur le plan.</td></tr>'}
              </tbody>
              <tfoot><tr><th>Total</th><th colspan="2">${T.nbLocaux} local(aux)</th>
                <th>${r2(T.surface)}</th><th>${r2(T.perimetre)}</th><th>${r2(T.murs)}</th><th>${r2(T.plafond)}</th>
                <th>${r2(T.plinthes)}</th><th>${r0(T.portes)}</th><th>${r0(T.fenetres)}</th><th>${r0(T.baies)}</th>
                <th>${r0(T.prises)}</th><th>${r0(T.lumieres)}</th><th>${r0(T.eau)}</th><th>${r0(T.vmc)}</th>
                <th>${r2(T.chauffageKW)}</th></tr></tfoot>
            </table>
          </div>
        </div>

        <div class="carte pm-tableau">
          <div class="pm-tableau-tete">
            <b>P.U du métré sur plan</b>
            <span class="hint">${TP.nonValides ? '<b class="pm-alerte">' + TP.nonValides + ' à valider</b>' : 'tous validés'} · chiffrage complet du projet : onglet Chiffrage</span>
          </div>
          <div class="pm-defile">
            <table class="table">
              <thead><tr><th>Réf.</th><th>Désignation</th><th>Lot</th><th>U</th><th>Qté</th><th>P.U HT</th><th>Total HT</th><th>Validé</th></tr></thead>
              <tbody>
                ${TP.postes.map(p => `<tr class="${p.valide ? '' : 'pm-nonvalide'}">
                  <td><b>${ech(p.ref)}</b></td>
                  <td>${ech(p.designation)}<div class="pm-detail">${ech(p.detail)}</div></td>
                  <td>${ech(p.lot)}</td><td>${ech(p.unite)}</td>
                  <td>${r2(p.qte)}</td>
                  <td><input class="pm-pu" data-pu="${p.ref}" type="number" step="0.01" min="0" value="${p.pu}"></td>
                  <td>${r2(p.total)} €</td>
                  <td><input type="checkbox" data-val="${p.ref}" ${p.valide ? 'checked' : ''} title="P.U validé"></td></tr>`).join('')
                  || '<tr><td colspan="8" class="hint">Aucun poste : dessinez des locaux ou saisissez des linéaires.</td></tr>'}
              </tbody>
              <tfoot><tr><th colspan="6">Total</th><th>${r2(TP.ht)} €</th><th></th></tr></tfoot>
            </table>
          </div>
          <div class="pm-totaux">
            <div><span>Total HT</span><b>${r2(TP.ht)} €</b></div>
            <div><span>TVA ${TP.tvaTaux} %</span><b>${r2(TP.tva)} €</b></div>
            <div class="pm-ttc"><span>Total TTC</span><b>${r2(TP.ttc)} €</b></div>
          </div>
          <div class="pm-actions pm-actions-bas">
            <button class="btn btn-petit" id="pm-valider-tout">✓ Valider tous les P.U</button>
            <button class="btn btn-petit" id="pm-reset-pu">↺ P.U par défaut</button>
            <button class="btn btn-petit" id="pm-csv">📊 DQE (CSV)</button>
            <button class="btn btn-petit" id="pm-md">📝 Note (Markdown)</button>
            <button class="btn btn-grand btn-petit" id="pm-envoyer">⚡ Intégrer au chiffrage (agents)</button>
          </div>
          <div class="hint pm-note-bas">Ce tableau chiffre <b>le plan seul</b>. Pour le chiffrage complet du projet
          (agents métier + indivisibles), utilisez <b>⚡ Chiffrage par défaut</b> : il alimente les onglets
          <b>Chiffrage</b> et <b>Documents</b>.</div>
        </div>
      </div>`;

    z.querySelectorAll('[data-ligne]').forEach(tr => {
      tr.onclick = () => { ui.sel = { type: 'local', id: tr.dataset.ligne }; majArbo(); majProprietes(); majOverlay(); majTableaux(); };
    });
    z.querySelectorAll('[data-pu]').forEach(inp => {
      inp.onchange = () => {
        avant();
        M().majPU(inp.dataset.pu, num(inp.value, 0));
        majTableaux();
      };
    });
    z.querySelectorAll('[data-val]').forEach(cb => {
      cb.onchange = () => { M().validerPU(cb.dataset.val, cb.checked); majTableaux(); };
    });
    z.querySelector('#pm-valider-tout').onclick = () => { avant(); M().validerTout(); majTableaux(); toast('Tous les P.U sont validés'); };
    z.querySelector('#pm-reset-pu').onclick = () => { avant(); M().reinitialiserPU(); majTableaux(); toast('P.U remis aux valeurs par défaut'); };
    z.querySelector('#pm-csv').onclick = () => {
      C().telecharger(nomFichier('dqe') + '.csv', M().dqeCSV(), 'text/csv', true);
      toast('DQE exporté en CSV');
    };
    z.querySelector('#pm-md').onclick = () => {
      C().telecharger(nomFichier('note') + '.md', M().noteMarkdown(), 'text/markdown', true);
      toast('Note exportée en Markdown');
    };
    z.querySelector('#pm-envoyer').onclick = () => lancerChiffrageDefaut();
  }

  /* ---------------- overlay SVG ---------------- */
  function majOverlay() {
    const svg = document.getElementById('pm-svg');
    if (!svg) return;
    const e = M().etat();
    const page = ui.page;
    const morceaux = [];

    M().locaux().filter(l => num(l.page, 0) === page).forEach(l => {
      const col = COULEURS[l.type] || '#94a3b8';
      const pts = l.points.map(p => p[0].toFixed(1) + ',' + p[1].toFixed(1)).join(' ');
      const on = ui.sel && ui.sel.type === 'local' && ui.sel.id === l.id;
      morceaux.push(`<polygon points="${pts}" fill="${col}" fill-opacity="${on ? 0.28 : 0.16}"
        stroke="${col}" stroke-width="${on ? 3 : 2}" data-sel="local:${l.id}" class="pm-forme"/>`);
      /* étiquette : nom + surface */
      const cx = l.points.reduce((s, p) => s + p[0], 0) / l.points.length;
      const cy = l.points.reduce((s, p) => s + p[1], 0) / l.points.length;
      const q = M().quantites(l);
      const txt = l.nom + (M().pxM() > 0 ? ' · ' + r2(q.surface) + ' m²' : '');
      const largeur = Math.max(80, txt.length * 9);
      morceaux.push(`<g class="pm-etiquette" data-sel="local:${l.id}" pointer-events="all">
        <rect x="${cx - largeur / 2}" y="${cy - 16}" width="${largeur}" height="22" rx="5" fill="#0b1220" fill-opacity=".82"/>
        <text x="${cx}" y="${cy}" text-anchor="middle" dominant-baseline="middle" fill="#fff"
          font-size="13" font-weight="600">${ech(txt)}</text></g>`);
    });

    e.lineaires.filter(li => num(li.page, 0) === page).forEach(li => {
      const on = ui.sel && ui.sel.type === 'lineaire' && ui.sel.id === li.id;
      const col = on ? '#0e7490' : '#7c3aed';
      morceaux.push(`<line x1="${li.a[0]}" y1="${li.a[1]}" x2="${li.b[0]}" y2="${li.b[1]}"
        stroke="${col}" stroke-width="${on ? 5 : 4}" stroke-linecap="round" data-sel="lineaire:${li.id}" class="pm-ligne"/>`);
      const mx = (li.a[0] + li.b[0]) / 2, my = (li.a[1] + li.b[1]) / 2;
      const lg = M().enMetres(M().dist(li.a, li.b));
      morceaux.push(`<text x="${mx}" y="${my - 8}" text-anchor="middle" font-size="12" fill="#5b21b6" font-weight="700"
        data-sel="lineaire:${li.id}">${ech(li.nom)}${M().pxM() > 0 ? ' · ' + r2(lg) + ' ml' : ''}</text>`);
    });

    e.points.filter(pt => num(pt.page, 0) === page).forEach(pt => {
      const on = ui.sel && ui.sel.type === 'point' && ui.sel.id === pt.id;
      morceaux.push(`<circle cx="${pt.p[0]}" cy="${pt.p[1]}" r="${on ? 10 : 7}" fill="${on ? '#b45309' : '#d97706'}"
        stroke="#fff" stroke-width="2" data-sel="point:${pt.id}" class="pm-point"/>`);
      morceaux.push(`<text x="${pt.p[0] + 12}" y="${pt.p[1] + 4}" font-size="11" fill="#92400e" font-weight="600"
        data-sel="point:${pt.id}">${ech(pt.nom)}</text>`);
    });

    /* calibrage en cours */
    if (ui.calib.length === 1) {
      morceaux.push(`<circle cx="${ui.calib[0][0]}" cy="${ui.calib[0][1]}" r="7" fill="#dc2626" stroke="#fff" stroke-width="2"/>`);
    }
    if (ui.calib.length === 2) {
      morceaux.push(`<line x1="${ui.calib[0][0]}" y1="${ui.calib[0][1]}" x2="${ui.calib[1][0]}" y2="${ui.calib[1][1]}"
        stroke="#dc2626" stroke-width="3" stroke-dasharray="8 6"/>`);
    }

    /* tracé en cours */
    if (ui.trace.length) {
      const d = ui.trace.map(p => p[0].toFixed(1) + ',' + p[1].toFixed(1)).join(' ');
      morceaux.push(`<polyline points="${d}" fill="none" stroke="#0891b2" stroke-width="3" stroke-dasharray="7 5"/>`);
      const a = M().aire(ui.trace);
      const p = M().perimetre(ui.trace, ui.trace.length > 2);
      if (ui.trace.length > 2) {
        const cx = ui.trace.reduce((s, q) => s + q[0], 0) / ui.trace.length;
        const cy = ui.trace.reduce((s, q) => s + q[1], 0) / ui.trace.length;
        morceaux.push(`<text x="${cx}" y="${cy}" text-anchor="middle" font-size="14" font-weight="700" fill="#0e7490">
          ${M().pxM() > 0 ? r2(M().enM2(a)) + ' m² · ' + r2(M().enMetres(p)) + ' ml' : Math.round(a) + ' px²'}</text>`);
      }
      ui.trace.forEach((p2, i) => {
        morceaux.push(`<circle cx="${p2[0]}" cy="${p2[1]}" r="${i === 0 ? 7 : 5}" fill="${i === 0 ? '#0891b2' : '#67e8f9'}"
          stroke="#fff" stroke-width="2"/>`);
      });
    }

    /* sommets du local sélectionné */
    if (ui.sel && ui.sel.type === 'local') {
      const l = M().local(ui.sel.id);
      if (l && num(l.page, 0) === page) {
        l.points.forEach((p, i) => {
          morceaux.push(`<circle cx="${p[0]}" cy="${p[1]}" r="7" fill="#fff" stroke="#0e7490" stroke-width="3"
            data-sommet="${l.id}:${i}" class="pm-sommet"/>`);
        });
      }
    }

    svg.innerHTML = morceaux.join('');
  }

  /* ---------------- interactions plan ---------------- */
  function pointDepuisEvt(evt) {
    const svg = document.getElementById('pm-svg');
    const rect = svg.getBoundingClientRect();
    return [
      (evt.clientX - rect.left) / rect.width * ui.plan.w,
      (evt.clientY - rect.top) / rect.height * ui.plan.h
    ];
  }

  function surClic(evt) {
    if (ui.glisse && ui.glisse.bouge) { ui.glisse = null; return; }
    const p = pointDepuisEvt(evt);
    const cible = evt.target.closest ? evt.target.closest('[data-sel]') : null;

    if (ui.outil === 'select') {
      if (cible) {
        const [type, id] = cible.getAttribute('data-sel').split(':');
        ui.sel = { type: type, id: id };
      } else {
        ui.sel = null;
      }
      majArbo(); majProprietes(); majOverlay(); majTableaux();
      return;
    }

    if (ui.outil === 'calibrer') {
      ui.calib.push(p);
      if (ui.calib.length === 2) {
        const d = M().dist(ui.calib[0], ui.calib[1]);
        if (d < 5) { ui.calib = []; toast('Cote trop courte : cliquez deux points distincts', true); return; }
        ouvrirParams('echelle');
      }
      majOverlay();
      return;
    }

    if (ui.outil === 'point') {
      avant();
      const pt = M().ajouterPoint(null, p, 'poteau', 'Point ' + (M().etat().points.length + 1));
      ui.sel = { type: 'point', id: pt.id };
      rendre();
      return;
    }

    if (ui.outil === 'lineaire') {
      ui.trace.push(p);
      if (ui.trace.length === 2) {
        avant();
        const li = M().ajouterLineaire(null, ui.trace[0], ui.trace[1], 'cloison', 'Cloison ' + (M().etat().lineaires.length + 1));
        ui.sel = { type: 'lineaire', id: li.id };
        rendre();
        ui.trace = [p];           /* on enchaîne : le point de fin devient le début */
        majOverlay();
      } else {
        majOverlay();
      }
      return;
    }

    if (ui.outil === 'piece') {
      /* clic sur le premier point (tolérance de 12 px écran) → fermeture */
      if (ui.trace.length >= 3) {
        const premier = ui.trace[0];
        const tol = 12 / ui.zoom;
        if (M().dist(premier, p) < tol) { fermerPiece(); return; }
      }
      ui.trace.push(p);
      majOverlay();
    }
  }

  function surDoubleClic(evt) {
    if (ui.outil === 'piece' && ui.trace.length >= 3) {
      evt.preventDefault();
      /* le double-clic a déjà ajouté un point au même endroit : on nettoie */
      const n = ui.trace.length;
      if (n > 3 && M().dist(ui.trace[n - 1], ui.trace[n - 2]) < 3) ui.trace.pop();
      fermerPiece();
    }
  }

  function fermerPiece() {
    if (ui.trace.length < 3) { ui.trace = []; majOverlay(); return; }
    avant();
    const etages = M().etages();
    if (!etages.length) M().ajouterEtage('Rez-de-chaussée', 0);
    const l = M().nouveauLocal(null, ui.trace);
    ui.trace = [];
    ui.sel = { type: 'local', id: l.id };
    rendre();
    toast('Local ajouté — réglez son usage dans le panneau de droite');
  }

  function surAppui(evt) {
    /* glisser un sommet, ou déplacer le plan avec le bouton du milieu */
    const cible = evt.target.closest ? evt.target.closest('[data-sommet]') : null;
    if (cible && ui.outil === 'select') {
      const [idLocal, index] = cible.getAttribute('data-sommet').split(':');
      ui.glisse = { type: 'sommet', idLocal: idLocal, index: num(index, 0), bouge: false };
      evt.preventDefault();
      return;
    }
    if (evt.button === 1 || (ui.outil === 'select' && !cible && evt.button === 0 && evt.shiftKey)) {
      const scene = document.getElementById('pm-scene');
      ui.glisse = { type: 'pan', x: evt.clientX, y: evt.clientY, l: scene.scrollLeft, t: scene.scrollTop, bouge: false };
      evt.preventDefault();
    }
  }

  function surDeplacement(evt) {
    if (ui.outil === 'piece' && ui.trace.length) {
      /* aperçu du segment courant */
      const p = pointDepuisEvt(evt);
      const svg = document.getElementById('pm-svg');
      let apercu = svg.querySelector('#pm-apercu-seg');
      if (!apercu) {
        apercu = document.createElementNS('http://www.w3.org/2000/svg', 'line');
        apercu.id = 'pm-apercu-seg';
        apercu.setAttribute('stroke', '#0891b2');
        apercu.setAttribute('stroke-width', '2');
        apercu.setAttribute('stroke-dasharray', '4 4');
        svg.appendChild(apercu);
      }
      const dernier = ui.trace[ui.trace.length - 1];
      apercu.setAttribute('x1', dernier[0]); apercu.setAttribute('y1', dernier[1]);
      apercu.setAttribute('x2', p[0]); apercu.setAttribute('y2', p[1]);
    }
    if (!ui.glisse) return;
    ui.glisse.bouge = true;
    if (ui.glisse.type === 'pan') {
      const scene = document.getElementById('pm-scene');
      scene.scrollLeft = ui.glisse.l - (evt.clientX - ui.glisse.x);
      scene.scrollTop = ui.glisse.t - (evt.clientY - ui.glisse.y);
      return;
    }
    if (ui.glisse.type === 'sommet') {
      const l = M().local(ui.glisse.idLocal);
      if (!l) return;
      l.points[ui.glisse.index] = pointDepuisEvt(evt);
      majOverlay();
    }
  }

  function surMolette(evt) {
    if (!evt.ctrlKey && !evt.metaKey) return;   /* molette simple = défilement */
    evt.preventDefault();
    ui.zoom = Math.max(0.15, Math.min(6, ui.zoom * (evt.deltaY < 0 ? 1.12 : 0.9)));
    appliquerTaille(); majBarre();
  }

  function surTouche(evt) {
    const zone = document.getElementById('tab-planmetre');
    if (!zone || !zone.classList.contains('actif')) return;
    const dansChamp = /input|textarea|select/i.test((evt.target.tagName || ''));
    if (dansChamp) return;
    if (evt.key === 'Escape') {
      ui.trace = []; ui.calib = []; majOverlay(); return;
    }
    if (evt.key === 'Enter' && ui.outil === 'piece' && ui.trace.length >= 3) { fermerPiece(); return; }
    if ((evt.key === 'Delete' || evt.key === 'Backspace') && ui.sel) {
      evt.preventDefault();
      avant();
      if (ui.sel.type === 'local') M().supprimerLocal(ui.sel.id);
      if (ui.sel.type === 'lineaire') M().supprimerLineaire(ui.sel.id);
      if (ui.sel.type === 'point') M().supprimerPoint(ui.sel.id);
      ui.sel = null;
      rendre();
      return;
    }
    if (evt.key === 'z' && (evt.ctrlKey || evt.metaKey)) { evt.preventDefault(); annuler(); return; }
    if (evt.key === 'y' && (evt.ctrlKey || evt.metaKey)) { evt.preventDefault(); retablir(); return; }
    /* raccourcis d'outils */
    const raccourcis = { p: 'piece', l: 'lineaire', o: 'point', s: 'select', c: 'calibrer' };
    if (raccourcis[evt.key.toLowerCase()]) {
      ui.outil = raccourcis[evt.key.toLowerCase()];
      ui.trace = [];
      majBarre(); majOverlay();
    }
  }

  /* ---------------- fenêtre : paramètres du plan & DCE ---------------- */
  function ouvrirParams(section) {
    ui.sectionParams = section || 'affaire';
    const modale = conteneurModale();
    modale.hidden = false;
    rendreParams();
  }
  function fermerParams() {
    const modale = document.getElementById('pm-modale');
    if (modale) { modale.hidden = true; modale.innerHTML = ''; }
  }

  function rendreParams() {
    const modale = conteneurModale();
    const e = M().etat();
    const d = e.dce, h = e.hyp, ec = e.echelle;
    const calibPret = ui.calib.length === 2;
    modale.innerHTML = `
      <div class="pm-modale-fond" data-fermer></div>
      <div class="pm-modale-boite" role="dialog" aria-label="Paramètres du plan et du DCE">
        <div class="pm-modale-tete">
          <b>Paramètres du plan & du DCE</b>
          <button class="btn btn-petit" data-fermer>✕</button>
        </div>
        <div class="pm-modale-corps">
          <section>
            <h4>1. Affaire (données du DCE)</h4>
            <div class="pm-g2">
              <label>Affaire<input data-dce="affaire" value="${ech(d.affaire)}" placeholder="Ex. Maison R+1 — 120 m²"></label>
              <label>Référence / marché<input data-dce="reference" value="${ech(d.reference)}" placeholder="Ex. 2026-014"></label>
            </div>
            <div class="pm-g4">
              <label>Indice du plan<input data-dce="indice" value="${ech(d.indice)}"></label>
              <label>Date<input data-dce="date" type="date" value="${ech(d.date)}"></label>
              <label>Lot concerné<input data-dce="lot" value="${ech(d.lot)}" placeholder="TCE, 03, 07…"></label>
              <label>Entreprise<input data-dce="entreprise" value="${ech(d.entreprise)}"></label>
            </div>
            <div class="pm-g2">
              <label>Maître d'ouvrage<input data-dce="maitreOuvrage" value="${ech(d.maitreOuvrage)}"></label>
              <label>Maître d'œuvre / BET<input data-dce="maitreOeuvre" value="${ech(d.maitreOeuvre)}"></label>
            </div>
            <label>Observations reprises dans la note<textarea data-dce="notes" rows="2">${ech(d.notes)}</textarea></label>
          </section>

          <section>
            <h4>2. Échelle du plan</h4>
            <div class="pm-echelle">
              <div>
                <div class="pm-etat ${M().pxM() > 0 ? 'ok' : 'ko'}">
                  ${M().pxM() > 0 ? 'Échelle définie : <b>' + r2(M().pxM()) + ' px/m</b>' : 'Aucune échelle : les surfaces resteront à zéro'}
                </div>
                <p class="hint">Calibrage : cliquez deux points sur une cote connue du plan, puis saisissez la longueur réelle.
                ${calibPret ? '<b>Deux points relevés — ' + r2(M().dist(ui.calib[0], ui.calib[1])) + ' px.</b>' : ''}</p>
                <div class="pm-g2">
                  <label>Longueur réelle (m)<input id="pm-cote" type="number" step="0.01" min="0.1" value="${calibPret ? num(ec.cote, 2) : 2}"></label>
                  <label>ou pixels par mètre<input id="pm-pxm" type="number" step="0.01" min="0" value="${M().pxM() > 0 ? Math.round(M().pxM() * 100) / 100 : ''}" placeholder="ex. 118.5"></label>
                </div>
                <div class="pm-actions">
                  <button class="btn btn-petit" id="pm-recalibrer">✎ Relever deux points sur le plan</button>
                  <button class="btn btn-grand btn-petit" id="pm-appliquer-calib" ${calibPret ? '' : 'disabled'}>Appliquer le calibrage</button>
                  <button class="btn btn-petit" id="pm-appliquer-direct">Appliquer les px/m</button>
                </div>
              </div>
              <div class="pm-methode">
                <b>Repères</b>
                <ul class="hint">
                  <li>échelle 1/50 scannée à 300 dpi ≈ 236 px/m</li>
                  <li>échelle 1/100 à 300 dpi ≈ 118 px/m</li>
                  <li>un A4 paysage 300 dpi fait 3508 px de large</li>
                </ul>
              </div>
            </div>
          </section>

          <section>
            <h4>3. Hypothèses de métré</h4>
            <div class="pm-g3">
              <label>HSP par défaut (m)<input data-hyp="hsp" type="number" step="0.01" min="0" value="${num(h.hsp, 2.5)}"></label>
              <label>Hauteur de plinthe (m)<input data-hyp="hPlinthe" type="number" step="0.01" min="0" value="${num(h.hPlinthe, 0.1)}"></label>
              <label>Seuil de déduction (m²)<input data-hyp="seuilBaie" type="number" step="0.1" min="0" value="${num(h.seuilBaie, 1)}"></label>
              <label>Hauteur de faïence (m)<input data-hyp="hFaience" type="number" step="0.05" min="0" value="${num(h.hFaience, 2)}"></label>
            </div>
            <div class="pm-g3">
              <label>Porte L × H (m)<span class="pm-couple">
                <input data-hyp="largeurPorte" type="number" step="0.01" value="${num(h.largeurPorte, 0.9)}">
                <input data-hyp="hauteurPorte" type="number" step="0.01" value="${num(h.hauteurPorte, 2.04)}"></span></label>
              <label>Fenêtre L × H (m)<span class="pm-couple">
                <input data-hyp="largeurFenetre" type="number" step="0.01" value="${num(h.largeurFenetre, 1.2)}">
                <input data-hyp="hauteurFenetre" type="number" step="0.01" value="${num(h.hauteurFenetre, 1.25)}"></span></label>
              <label>Baie L × H (m)<span class="pm-couple">
                <input data-hyp="largeurBaie" type="number" step="0.01" value="${num(h.largeurBaie, 2.4)}">
                <input data-hyp="hauteurBaie" type="number" step="0.01" value="${num(h.hauteurBaie, 2.15)}"></span></label>
            </div>
            <div class="pm-g4">
              <label>Pertes revêtements (%)<input data-hyp="pertesPct" type="number" step="1" min="0" value="${Math.round(num(h.pertes, 0.05) * 100)}"></label>
              <label>Marge d'incertitude (%)<input data-hyp="margePct" type="number" step="1" min="0" value="${Math.round(num(h.marge, 0.02) * 100)}"></label>
              <label>TVA (%)<input data-hyp="tva" type="number" step="0.1" min="0" value="${num(h.tva, 20)}"></label>
              <label>Décimales<input data-hyp="decimals" type="number" step="1" min="0" max="3" value="${num(h.decimals, 2)}"></label>
            </div>
          </section>

          <section>
            <h4>4. Remise à zéro</h4>
            <p class="hint">Ces actions ne touchent pas aux prix validés ni aux ouvrages déjà envoyés au chiffrage.</p>
            <div class="pm-actions">
              <button class="btn btn-petit" id="pm-reset-pu2">↺ Remettre les P.U par défaut</button>
              <button class="btn btn-petit pm-danger" id="pm-vider">🗑 Vider le métré (étages, locaux, linéaires)</button>
            </div>
          </section>
        </div>
        <div class="pm-modale-pied">
          <span class="hint">Les paramètres sont enregistrés avec le projet.</span>
          <button class="btn btn-grand" id="pm-params-ok">Enregistrer et fermer</button>
        </div>
      </div>`;

    modale.querySelectorAll('[data-fermer]').forEach(b => { b.onclick = fermerParams; });
    modale.querySelector('#pm-recalibrer').onclick = () => {
      ui.outil = 'calibrer'; ui.calib = []; fermerParams(); majBarre(); majOverlay();
      toast('Cliquez deux points sur une cote connue du plan');
    };
    modale.querySelector('#pm-appliquer-calib').onclick = () => {
      const cote = num(modale.querySelector('#pm-cote').value, 0);
      if (ui.calib.length !== 2) { toast('Relevez d\'abord deux points sur le plan', true); return; }
      lireParams();     /* les autres champs déjà saisis ne sont pas perdus */
      avant();
      M().calibrer(ui.calib[0], ui.calib[1], cote);
      ui.calib = [];
      rendreParams(); majBarre(); majOverlay(); majTableaux();
      toast('Échelle appliquée : ' + r2(M().pxM()) + ' px/m');
    };
    modale.querySelector('#pm-appliquer-direct').onclick = () => {
      const v = num(modale.querySelector('#pm-pxm').value, 0);
      if (!(v > 0)) { toast('Saisissez une valeur en pixels par mètre', true); return; }
      lireParams();
      avant();
      M().echelleDirecte(v);
      rendreParams(); majBarre(); majOverlay(); majTableaux();
      toast('Échelle appliquée : ' + r2(M().pxM()) + ' px/m');
    };
    modale.querySelector('#pm-params-ok').onclick = () => { lireParams(); fermerParams(); rendre(); toast('Paramètres enregistrés'); };
    modale.querySelector('#pm-reset-pu2').onclick = () => {
      lireParams(); avant(); M().reinitialiserPU(); rendreParams(); toast('P.U par défaut rétablis');
    };
    modale.querySelector('#pm-vider').onclick = () => {
      if (!confirm('Vider tous les étages, locaux, linéaires et points ? Les paramètres sont conservés.')) return;
      avant();
      const e2 = M().etat();
      e2.etages = []; e2.locaux = []; e2.lineaires = []; e2.points = [];
      M().sauver(); ui.sel = null; ui.trace = [];
      fermerParams(); rendre(); toast('Métré vidé');
    };
  }

  function lireParams() {
    const modale = document.getElementById('pm-modale');
    if (!modale) return;
    const e = M().etat();
    modale.querySelectorAll('[data-dce]').forEach(inp => { e.dce[inp.dataset.dce] = inp.value; });
    modale.querySelectorAll('[data-hyp]').forEach(inp => {
      const k = inp.dataset.hyp;
      const v = num(inp.value, 0);
      if (k === 'pertesPct') e.hyp.pertes = v / 100;
      else if (k === 'margePct') e.hyp.marge = v / 100;
      else e.hyp[k] = v;
    });
    M().sauver();
  }

  /* ---------------- note : aperçu et export ---------------- */
  function apercuNote() {
    const modale = conteneurModale();
    modale.hidden = false;
    modale.innerHTML = `
      <div class="pm-modale-fond" data-fermer></div>
      <div class="pm-modale-boite pm-modale-note" role="dialog" aria-label="Aperçu de la note">
        <div class="pm-modale-tete">
          <b>Aperçu de la note de caractéristiques</b>
          <span class="pm-pousse"></span>
          <button class="btn btn-petit" id="pm-note-md">📝 Markdown</button>
          <button class="btn btn-grand btn-petit" id="pm-note-pdf">📄 PDF</button>
          <button class="btn btn-petit" data-fermer>✕</button>
        </div>
        <div class="pm-modale-corps pm-apercu-doc">${M().note()}</div>
      </div>`;
    modale.querySelectorAll('[data-fermer]').forEach(b => { b.onclick = fermerParams; });
    modale.querySelector('#pm-note-pdf').onclick = () => exporterPDF();
    modale.querySelector('#pm-note-md').onclick = () => {
      C().telecharger(nomFichier('note') + '.md', M().noteMarkdown(), 'text/markdown', true);
      toast('Note exportée en Markdown');
    };
  }

  function nomFichier(suffixe) {
    const e = M().etat();
    const base = (e.dce.affaire || C().getProjet().nom || 'plan') + (e.dce.reference ? '-' + e.dce.reference : '');
    return (base + '-' + (suffixe || 'note')).replace(/[^\w\-]+/g, '_');
  }

  function exporterPDF() {
    try {
      App.docs.exporterPDF(M().note(), 'Note — ' + (M().etat().dce.affaire || C().getProjet().nom));
      toast('Note prête à imprimer (Ctrl+P → Enregistrer en PDF)');
    } catch (e) {
      toast('Export PDF impossible : ' + e.message, true);
    }
  }


  /* ---------------- démonstration et chiffrage par défaut ---------------- */
  /* Tracé du plan de démonstration : mêmes coordonnées que les locaux
     créés par App.planMetre.chargerDemo() (100 px/m, maison 10 × 7 m). */
  function dessinerDemo() {
    const cv = document.getElementById('pm-canvas');
    if (!cv) return false;
    ui.doc = null;
    ui.nomFichier = 'Démo BatiChif (plan généré)';
    ui.plan = { w: 1100, h: 800 };
    ui.page = 0;
    cv.width = 1100; cv.height = 800;
    const ctx = cv.getContext('2d');
    ctx.fillStyle = '#fff'; ctx.fillRect(0, 0, 1100, 800);
    ctx.fillStyle = '#334155';
    ctx.font = '600 17px -apple-system, "Segoe UI", Roboto, sans-serif';
    ctx.fillText('Démo BatiChif — niveau 0 · 10,00 × 7,00 m · échelle 1/100', 50, 38);
    /* murs extérieurs */
    ctx.strokeStyle = '#94a3b8'; ctx.lineWidth = 14;
    ctx.strokeRect(50, 60, 1000, 700);
    /* cloisons */
    ctx.strokeStyle = '#64748b'; ctx.lineWidth = 8;
    [[500, 60, 500, 410], [800, 60, 800, 410], [50, 410, 1050, 410],
     [400, 410, 400, 760], [650, 410, 650, 760], [800, 410, 800, 760]]
      .forEach(([x1, y1, x2, y2]) => {
        ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
      });
    /* échelle graphique : 1 m */
    ctx.strokeStyle = '#0f172a'; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.moveTo(50, 785); ctx.lineTo(150, 785); ctx.stroke();
    [50, 150].forEach(x => { ctx.beginPath(); ctx.moveTo(x, 778); ctx.lineTo(x, 792); ctx.stroke(); });
    ctx.fillStyle = '#475569'; ctx.font = '12px -apple-system, "Segoe UI", Roboto, sans-serif';
    ctx.fillText('1 m', 60, 776);
    appliquerTaille();
    majOverlay();
    majBarre();
    return true;
  }

  function lancerDemo() {
    const L = App.liaison;
    if (!L || !L.demo) { toast('Démo indisponible', true); return; }
    const r = L.demo();
    if (!r || !r.ok) { toast((r && r.erreur) || 'Démo impossible', true); return; }
    rendre();            /* construit l'onglet et le canvas si besoin */
    dessinerDemo();      /* trace le plan de démonstration */
    ui.sel = null;
    rendre();
    toast('Plan de démonstration : ' + r.locaux + ' locaux · ' + r2(r.surface) + ' m²');
    const c = L.chiffrageParDefaut();
    if (!c || !c.ok) { toast((c && c.erreur) || 'Chiffrage impossible', true); return; }
    rendre();
    apercuChiffrage(c);
  }

  function lancerChiffrageDefaut() {
    const L = App.liaison;
    if (!L || !L.chiffrageParDefaut) { toast('Module de liaison indisponible', true); return; }
    const r = L.chiffrageParDefaut();
    if (!r.ok) { toast(r.erreur, true); return; }
    try { if (App.ui && App.ui.majHeader) App.ui.majHeader(); } catch (e) { /* ignoré */ }
    rendre();
    apercuChiffrage(r);
  }

  /* Récapitulatif : ce qui a été fait, les indivisibles ajoutés, les lots */
  function apercuChiffrage(r) {
    const modale = conteneurModale();
    const devis = C().devisParLot().filter(n => n.total > 0.005);
    const T = C().totaux();
    modale.hidden = false;
    modale.innerHTML = `
      <div class="pm-modale-fond" data-fermer></div>
      <div class="pm-modale-boite pm-modale-chiffrage" role="dialog" aria-label="Chiffrage par défaut">
        <div class="pm-modale-tete">
          <b>⚡ Chiffrage par défaut</b>
          <span class="hint">plan → pièces → agents → indivisibles → chiffrage</span>
          <span class="pm-pousse"></span>
          <button class="btn btn-petit" data-fermer>✕</button>
        </div>
        <div class="pm-modale-corps">
          <div class="pm-recap">
            <div><span>Surface chiffrée</span><b>${r2(r.surface)} m²</b></div>
            <div><span>Ouvrages</span><b>${r.ouvrages}</b></div>
            <div><span>Lignes</span><b>${r.lignes}</b></div>
            <div><span>Indivisibles ajoutés</span><b>${(r.manquants || []).length}</b></div>
            <div class="pm-ttc"><span>Total HT</span><b>${r2(r.ht)} €</b></div>
          </div>

          <section>
            <h4>Ce qui vient d'être fait</h4>
            <ul class="pm-journal">${(r.messages || []).map(m => '<li>' + ech(m) + '</li>').join('')}</ul>
          </section>

          ${(r.manquants || []).length ? `<section>
            <h4>Indivisibles ajoutés au chiffrage</h4>
            <p class="hint">Ce qu'une pièce exige même quand le plan ne le dessine pas (interrupteur, prise,
            plinthes, porte, évacuation…) et que les agents n'avaient pas déjà chiffré.</p>
            <table class="table"><thead><tr><th>Réf.</th><th>Désignation</th><th>U</th><th>Qté</th><th>P.U</th><th>Total</th><th>Origine du prix</th></tr></thead>
            <tbody>${r.manquants.map(l => `<tr><td><b>${ech(l.ref)}</b></td><td>${ech(l.designation)}</td>
              <td>${ech(l.unite)}</td><td>${r2(l.qte)}</td><td>${r2(l.pu)} €</td><td>${r2(l.total)} €</td>
              <td class="hint">${ech(l.source)}</td></tr>`).join('')}</tbody></table>
          </section>` : ''}

          <section>
            <h4>Répartition par lot</h4>
            <table class="table"><thead><tr><th>Lot</th><th>Intitulé</th><th>Ouvrages</th><th>Total HT</th><th>Part</th></tr></thead>
            <tbody>${devis.map(n => `<tr><td><b>${ech(n.lot.code)}</b></td><td>${ech(n.lot.nom)}</td>
              <td>${n.ouvrages.length + n.sous.reduce((s, x) => s + x.ouvrages.length, 0)}</td>
              <td>${r2(n.total)} €</td><td>${T.ht > 0 ? r0(n.total / T.ht * 100) + ' %' : '—'}</td></tr>`).join('')
              || '<tr><td colspan="5" class="hint">Aucun ouvrage.</td></tr>'}</tbody>
            <tfoot><tr><th colspan="3">Total</th><th>${r2(T.ht)} €</th><th>100 %</th></tr></tfoot></table>
          </section>
        </div>
        <div class="pm-modale-pied">
          <span class="hint">Métré, Chiffrage, Planning, Documents et Audit lisent désormais ce chiffrage.</span>
          <div class="pm-actions" style="padding:0">
            <button class="btn btn-petit" id="pm-aller-metre">📏 Métré</button>
            <button class="btn btn-petit" id="pm-aller-devis">💶 Chiffrage</button>
            <button class="btn btn-grand btn-petit" id="pm-aller-docs">📄 Documents</button>
          </div>
        </div>
      </div>`;
    modale.querySelectorAll('[data-fermer]').forEach(b => { b.onclick = fermerParams; });
    const aller = (nom) => { fermerParams(); try { App.ui.activerTab(nom); } catch (e) { /* ignoré */ } };
    modale.querySelector('#pm-aller-metre').onclick = () => aller('metre');
    modale.querySelector('#pm-aller-devis').onclick = () => aller('devis');
    modale.querySelector('#pm-aller-docs').onclick = () => aller('docs');
  }

  /* ---------------- rendu principal ---------------- */
  function rendre() {
    const zone = document.getElementById('tab-planmetre');
    if (!zone) return;
    if (!zone.querySelector('.pm')) construire(zone);
    fondBlanc();
    majBarre();
    majArbo();
    majProprietes();
    majTableaux();
    majOverlay();
    if (!zone.dataset.ajuste) {
      zone.dataset.ajuste = '1';
      setTimeout(ajuster, 60);
    }
  }

  return {
    rendre, ouvrirParams, fermerParams, exporterPDF, apercuNote,
    chargerFichier, rendrePage, annuler, retablir,
    dessinerDemo, lancerDemo, lancerChiffrageDefaut, apercuChiffrage,
    get etatUi() { return ui; }
  };
})();
