/* ===== js/docs.js ===== */
/* ============================================================
   BatiChif v6 — documents qualitatifs & techniques
   Dossier de lot, synthèse, DPGF, plan de repérage, export PDF
   (via la fenêtre d'impression du navigateur).
   ============================================================ */
window.App = window.App || {};

App.docs = (function () {
  'use strict';

  const C = () => App.core;
  const ech = (s) => String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

  function entete(titre, sous) {
    const pr = App.profil.charger();
    return `<div class="doc-entete">
      <div class="doc-entete-g"><div class="doc-logo">🏗️ ${ech(pr.raisonSociale || 'BatiChif')}</div>
        <div class="doc-mini">${ech(pr.siret)} · ${ech(pr.departement)}</div></div>
      <div class="doc-entete-d"><div class="doc-titre">${ech(titre)}</div>
      <div class="doc-soustitre">${ech(sous || '')}</div></div>
    </div>`;
  }

  /* Une cellule de quantité ou de prix devient un champ modifiable dans l'aperçu */
  function celluleEdit(o, l, champ, valeur, unite) {
    return `<td class="doc-cell-edit"><input class="doc-input" type="number" step="0.01" min="0"
      data-ouv="${ech(o.id)}" data-lig="${ech(l.id)}" data-champ="${champ}" value="${ech(valeur)}" title="${champ === 'qte' ? 'Quantité' : 'Prix unitaire HT'}"></td>`;
  }

  function dossierLot(lotId, avecPlans, editable) {
    const p = C().getProjet();
    const lot = C().lotParId(lotId);
    if (!lot) return '';
    const T = C().totaux();
    const ouvrages = C().ouvragesDuLot(lotId);
    const total = C().totalLot(lotId);
    const pieces = p.pieces || [];
    const lignes = ouvrages.map(o => {
      const tab = `<table class="doc-tab"><thead><tr><th>Désignation</th><th>Unité</th><th>Qté</th><th>PU HT</th><th>Total HT</th></tr></thead><tbody>` +
        o.lignes.map(l => `<tr><td>${ech(l.designation)}</td><td>${ech(l.unite)}</td>` +
          (editable ? celluleEdit(o, l, 'qte', C().fmt(l.qte, 2)) + celluleEdit(o, l, 'pu', C().fmt(l.pu, 2))
            : `<td>${C().fmt(l.qte, 2)}</td><td>${C().fmt(l.pu, 2)}</td>`) +
          `<td><b>${C().fmt(l.total, 2)}</b></td></tr>`).join('') + '</tbody></table>';
      const detail = (o.detail && o.detail.length)
        ? '<table class="doc-tab doc-tab-detail"><thead><tr><th>Pièce</th><th>Qté</th><th>Unité</th></tr></thead><tbody>' +
          o.detail.map(d => `<tr><td>${ech(d.piece)}</td><td>${C().fmt(d.qte, 2)}</td><td>${ech(d.unite)}</td></tr>`).join('') +
          '</tbody></table>'
        : '';
      return `<div class="doc-ouvrage"><div class="doc-ouvrage-t">${ech(o.designation)}<span>${C().fmt(C().totalOuvrage(o), 2)} €</span></div>${tab}${detail}</div>`;
    }).join('');

    return `
      ${entete(lot.code + ' — ' + lot.nom, p.nom)}
      <div class="doc-sec">Descriptif</div>
      <p>${ech(lot.nom)} — lot ${lot.code} du projet ${ech(p.nom)}. Surface mesurée : ${C().fmt(C().surfaceTotale(), 1)} m².</p>
      <div class="doc-sec">Métré & chiffrage</div>
      ${lignes || '<p>Aucun ouvrage sur ce lot.</p>'}
      <div class="doc-total">Total lot ${ech(lot.code)} : ${C().fmt(total, 2)} € HT</div>
      <div class="doc-sec">Hypothèses</div>
      <ul>${App.pipeline.genererMemoire().hypotheseTxt.slice(0, 3).map(h => '<li>' + ech(h) + '</li>').join('')}</ul>`;
  }

  function syntheseProjet(editable) {
    const p = C().getProjet();
    const T = C().totaux();
    const taches = p.planning.taches || [];
    const totalJours = taches.reduce((s, t) => s + t.duree, 0) || 1;
    const lignes = C().devisParLot().map(n => `
      <tr><td>${ech(n.lot.code)} ${ech(n.lot.nom)}</td><td>${n.ouvrages.length}</td><td>${C().fmt(n.total, 2)} €</td></tr>`).join('');
    return `
      ${entete('Synthèse du projet', p.nom)}
      <div class="doc-sec">Récapitulatif par lot</div>
      <table class="doc-tab"><thead><tr><th>Lot</th><th>Ouvrages</th><th>Total HT</th></tr></thead>
      <tbody>${lignes}</tbody></table>
      <div class="doc-sec">Décomposition du prix</div>
      <table class="doc-tab"><tbody>
        <tr><td>Déboursé brut</td><td>${C().fmt(T.brut, 2)} €</td></tr>
        <tr><td>Modulation</td><td>${C().fmt(T.mod, 2)}</td></tr>
        <tr><td>Frais de chantier</td><td>${C().fmt(T.frais, 2)} €</td></tr>
        <tr><td>Bénéfice</td><td>${C().fmt(T.benef, 2)} €</td></tr>
        <tr><td><b>TOTAL HT</b></td><td><b>${C().fmt(T.ht, 2)} €</b></td></tr>
        <tr><td>TVA (${C().fmt(p.tva, 1)} %)</td><td>${C().fmt(T.tva, 2)} €</td></tr>
        <tr><td><b>TOTAL TTC</b></td><td><b>${C().fmt(T.ttc, 2)} €</b></td></tr>
      </tbody></table>
      <div class="doc-sec">Planning de travaux</div>
      <p>${taches.length} tâches · ${totalJours} jours · début le ${ech(p.planning.debut)}</p>
      <div class="gantt gantt-doc">${(App.planning && App.planning.ganttHTML) ? App.planning.ganttHTML({ compact: true }) : ''}</div>
      <div class="doc-sec">Mentions</div>
      <p>${ech(App.profil.charger().trame.mentions)}<br>${ech(App.profil.charger().trame.garanties)}</p>`;
  }

  function exporterPDF(html, nom) {
    const fenetre = window.open('', '_blank', 'width=1100,height=800');
    if (!fenetre) { alert('Autorisez les fenêtres pop-up pour exporter le PDF.'); return false; }
    /* Les champs de métré redeviennent des valeurs figées dans le document imprimé */
    let corps = html;
    try {
      const tmp = new DOMParser().parseFromString(html, 'text/html');
      tmp.querySelectorAll('.doc-input').forEach(i => {
        const s = tmp.createElement('span');
        s.className = 'doc-val';
        s.textContent = i.value;
        i.parentNode.replaceChild(s, i);
      });
      corps = tmp.body.innerHTML;
    } catch (e) { /* on garde le HTML d'origine */ }
    fenetre.document.write(`<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>${ech(nom || 'BatiChif')}</title>
      <style>
        body{font-family:-apple-system,Segoe UI,Roboto,Arial,sans-serif;color:#0f172a;margin:32px;font-size:13px;line-height:1.5}
        .doc-entete{display:flex;justify-content:space-between;border-bottom:3px solid #0f172a;padding-bottom:12px;margin-bottom:22px}
        .doc-logo{font-size:22px;font-weight:800}.doc-mini{color:#64748b;font-size:11px}
        .doc-titre{font-size:20px;font-weight:800;text-align:right}.doc-soustitre{color:#64748b;font-size:12px;text-align:right}
        .doc-sec{font-weight:800;text-transform:uppercase;letter-spacing:.04em;font-size:11px;color:#0891b2;margin:20px 0 6px;border-bottom:1px solid #e2e8f0;padding-bottom:3px}
        .doc-tab{width:100%;border-collapse:collapse;margin:6px 0}.doc-tab th,.doc-tab td{border:1px solid #cbd5e1;padding:5px 7px;text-align:left;font-size:12px}
        .doc-tab th{background:#f1f5f9}.doc-tab-detail{margin:6px 0 12px 18px;width:70%}
        .doc-ouvrage{margin:10px 0}.doc-ouvrage-t{font-weight:700;font-size:14px;margin:10px 0 4px}
        .doc-ouvrage-t span{float:right}.doc-total{font-weight:800;text-align:right;margin:12px 0;font-size:14px}
        .doc-page-break{page-break-before:always}
        .doc-mini{color:#64748b;font-size:10px}
        .pastille{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:6px;vertical-align:middle}
        .doc-input{display:none}.doc-val{font-weight:700}
        .gantt{display:flex;flex-direction:column;gap:4px;margin-top:8px}
        .gantt-ligne{display:grid;grid-template-columns:230px 1fr 120px;gap:10px;align-items:center;padding:3px 0}
        .gantt-nom{font-size:11.5px;font-weight:600}
        .gantt-piste{position:relative;height:16px;background:#eef2f7;border-radius:5px}
        .gantt-barre{position:absolute;top:2px;height:12px;border-radius:4px;color:#fff;font-size:9px;font-weight:700;display:flex;align-items:center;justify-content:center;min-width:14px}
        .gantt-date{font-size:10px;color:#64748b;text-align:right}
        @media print{body{margin:10mm}}
      </style></head><body>${corps}</body></html>`);
    fenetre.document.close();
    setTimeout(() => { fenetre.focus(); fenetre.print(); }, 400);
    return true;
  }

  /* ---------------- onglet Documents ---------------- */
  function rendre() {
    const zone = document.getElementById('tab-docs');
    if (!zone) return;
    const p = C().getProjet();
    const T = C().totaux();
    zone.innerHTML = `
      <div class="carte">
        <div class="carte-titre">Documents produits</div>
        <p class="hint">Le dossier complet regroupe la mémoire technique, le métré détaillé par lot, la synthèse chiffrée et le planning. Export PDF via la fenêtre d'impression du navigateur (choisir « Enregistrer au format PDF »).</p>
        <div class="rangée">
          <button class="btn btn-grand" id="doc-complet">📄 Dossier complet → PDF</button>
          <button class="btn" id="doc-synthese">📊 Synthèse → PDF</button>
        </div>
        <div class="rangée">
          <button class="btn" id="doc-excel">📊 Classeur Excel (.xls)</button>
          <button class="btn" id="doc-sheets">📊 Google Sheets</button>
          <button class="btn" id="doc-csv">📋 DPGF → CSV</button>
        </div>
        <div class="rangée">
          <button class="btn" id="doc-reperage">🖼 Plan de repérage → PNG</button>
          <button class="btn" id="doc-portefeuille">📊 Analyse & synthèse (portefeuille)</button>
        </div>
        <p class="hint">Le métré (quantités) et le chiffrage (prix unitaires HT) sont modifiables directement dans l'aperçu : les totaux, le planning et les documents se mettent à jour.</p>
      </div>
      <div class="carte">
        <div class="carte-titre">Dossiers de lot</div>
        <div class="liste-lots">
          ${C().devisParLot().map(n => `<div class="lot-ligne">
            <span class="pastille" style="background:${n.lot.couleur}"></span>
            <b>${ech(n.lot.code)}</b> ${ech(n.lot.nom)}
            <span class="lot-total">${C().fmt(n.total, 2)} €</span>
            <button class="btn btn-petit" data-lot="${n.lot.id}">PDF</button>
          </div>`).join('')}
        </div>
      </div>
      <div class="carte">
        <div class="carte-titre">Aperçu — métré & chiffrage modifiables</div>
        <div class="doc-apercu" id="doc-apercu">${App.pipeline.dossierComplet(false, true)}</div>
      </div>`;

    /* Édition du métré et des prix directement dans le rapport */
    if (!zone.dataset.editBranche) {
      zone.dataset.editBranche = '1';
      zone.addEventListener('change', (e) => {
        const t = e.target;
        if (!t || !t.classList || !t.classList.contains('doc-input')) return;
        const ouv = t.dataset.ouv, lig = t.dataset.lig, champ = t.dataset.champ;
        if (!C().modifierLigne(ouv, lig, champ, t.value)) return;
        try { App.planning.generer(); } catch (err) {}
        App.ui.majHeader();
        App.ui.toast(champ === 'qte' ? 'Quantité mise à jour' : 'Prix unitaire mis à jour');
        rendre();
      });
    }

    zone.querySelector('#doc-complet').onclick = () => exporterPDF(App.pipeline.dossierComplet(true), p.nom);
    zone.querySelector('#doc-synthese').onclick = () => exporterPDF(syntheseProjet(), p.nom);
    zone.querySelector('#doc-excel').onclick = () => App.excel.telecharger(App.excel.classeurProjet(), p.nom);
    zone.querySelector('#doc-sheets').onclick = () => {
      App.excel.telecharger(App.excel.classeurProjet(), p.nom);
      App.ui.toast('Classeur .xls téléchargé : importez-le dans Google Sheets (Fichier → Importer) pour le partager en ligne.');
    };
    zone.querySelector('#doc-csv').onclick = () => {
      const lignes = [['Lot', 'Ouvrage', 'Désignation', 'Unité', 'Qté', 'PU HT', 'Total HT']]
        .concat(C().lignesCSV());
      const csv = lignes.map(l => l.map(c => `"${String(c).replace(/"/g, '""')}"`).join(';')).join('\r\n');
      C().telecharger('dpgf-' + p.nom.replace(/[^\w\-]+/g, '_') + '.csv', csv, 'text/csv;charset=utf-8');
    };
    zone.querySelector('#doc-portefeuille').onclick = () => {
      const tous = (App.historique.liste() || []).map(x => x.id);
      const ids = App.historique.selectionIds();
      exporterPDF(App.historique.documentAnalyse(ids.length ? ids : tous), 'Portefeuille');
    };
    zone.querySelector('#doc-reperage').onclick = () => {
      const cv = document.createElement('canvas');
      App.plan.dessinerRepérage(cv, p.analyse, p.pieces, { image: App.plan.getImage() });
      C().telecharger('reperage.png', dataUrlToBlob(cv.toDataURL('image/png')), 'image/png', true);
    };
    zone.querySelectorAll('[data-lot]').forEach(b => {
      b.onclick = () => exporterPDF(dossierLot(b.dataset.lot, false), p.nom);
    });
  }

  function dataUrlToBlob(dataUrl) {
    const [entete, base64] = dataUrl.split(',');
    const b = atob(base64);
    const u8 = new Uint8Array(b.length);
    for (let i = 0; i < b.length; i++) u8[i] = b.charCodeAt(i);
    return new Blob([u8], { type: 'image/png' });
  }

  return { rendre, dossierLot, syntheseProjet, exporterPDF };
})();
