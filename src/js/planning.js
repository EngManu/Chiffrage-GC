/* ===== js/planning.js ===== */
/* ============================================================
   BatiChif v6 — planning de travaux (Gantt)
   Généré depuis les ouvrages chiffrés et les cadences.
   ============================================================ */
window.App = window.App || {};

App.planning = (function () {
  'use strict';

  const C = () => App.core;
  const ech = (s) => String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;');

  function dureeOuvrage(o) {
    if (o.duree) return o.duree;
    const d = o.lignes.reduce((s, l) => {
      const p = C().getProjet().postes.find(x => x.ref === l.ref);
      const prod = p ? C().num(p.prod, 0) : 0;
      return s + (prod > 0 ? l.qte / prod : 0);
    }, 0);
    return Math.max(1, Math.ceil(d / 8));
  }

  function generer() {
    const p = C().getProjet();
    const taches = [];
    let curseur = 0;
    C().devisParLot().forEach(n => {
      n.ouvrages.forEach(o => {
        const duree = dureeOuvrage(o);
        taches.push({ id: o.id, nom: o.designation, lot: n.lot, phase: n.lot.id, debut: curseur, duree: duree });
        curseur += duree;
      });
      n.sous.forEach(s => s.ouvrages.forEach(o => {
        const duree = dureeOuvrage(o);
        taches.push({ id: o.id, nom: o.designation, lot: s.lot, phase: s.lot.id, debut: curseur, duree: duree });
        curseur += duree;
      }));
    });
    p.planning.taches = taches;
    C().sauver();
    return taches;
  }

  function exporterCSV() {
    const p = C().getProjet();
    const L = [];
    L.push(['Tâche', 'Lot', 'Début', 'Fin', 'Durée (j)', 'Prédécesseur'].join(';'));
    p.planning.taches.forEach(t => {
      const d = new Date(p.planning.debut + 'T00:00:00Z');
      d.setUTCDate(d.getUTCDate() + (t.debut || 0));
      const f = new Date(p.planning.debut + 'T00:00:00Z');
      f.setUTCDate(f.getUTCDate() + (t.debut || 0) + t.duree);
      L.push([`"${t.nom.replace(/"/g, '""')}"`, ech(t.lot ? t.lot.code : ''), d.toISOString().slice(0, 10), f.toISOString().slice(0, 10), t.duree, '-'].join(';'));
    });
    C().telecharger('planning-' + p.nom.replace(/[^\w\-]+/g, '_') + '.csv', L.join('\r\n'), 'text/csv;charset=utf-8');
  }

  /* Représentation graphique (Gantt) — partagée entre l'onglet Planning et les documents */
  function ganttHTML(opts) {
    opts = opts || {};
    const p = C().getProjet();
    const taches = p.planning.taches || [];
    const total = taches.reduce((s, t) => s + t.duree, 0) || 1;
    const debut = new Date((p.planning.debut || new Date().toISOString().slice(0, 10)) + 'T00:00:00Z');
    const compact = !!opts.compact;
    return taches.map(t => {
      const gauche = (t.debut / total) * 100;
      const largeur = Math.max(1.2, (t.duree / total) * 100);
      const d1 = new Date(debut); d1.setUTCDate(d1.getUTCDate() + (t.debut || 0));
      const d2 = new Date(debut); d2.setUTCDate(d2.getUTCDate() + (t.debut || 0) + t.duree);
      const couleur = (t.lot && t.lot.couleur) ? t.lot.couleur : '#0891b2';
      const lotCode = (t.lot && t.lot.code) ? t.lot.code : '';
      return `<div class="gantt-ligne${compact ? ' gantt-compact' : ''}">
        <div class="gantt-nom">${ech(t.nom)}${compact ? '' : `<span class="gantt-lot">${ech(lotCode)}</span>`}</div>
        <div class="gantt-piste"><div class="gantt-barre" style="left:${gauche}%;width:${largeur}%;background:${couleur}">
          <span>${t.duree} j</span></div></div>
        <div class="gantt-date">${d1.toLocaleDateString('fr-FR', { day: '2-digit', month: 'short' })} → ${d2.toLocaleDateString('fr-FR', { day: '2-digit', month: 'short' })}</div>
      </div>`;
    }).join('');
  }

  function rendre() {
    const zone = document.getElementById('tab-planning');
    if (!zone) return;
    const p = C().getProjet();
    if (!p.planning.taches.length) generer();
    const taches = p.planning.taches;
    const total = taches.reduce((s, t) => s + t.duree, 0) || 1;

    zone.innerHTML = `
      <div class="carte">
        <div class="carte-titre">Planning de travaux</div>
        <p class="hint">${taches.length} tâches · ${total} jours · début le ${ech(p.planning.debut)}. Durées issues des cadences du recueil de prix.</p>
        <div class="rangée">
          <label>Date de début<input type="date" id="pl-debut" value="${ech(p.planning.debut)}"></label>
          <button class="btn" id="pl-regen">↻ Régénérer</button>
          <button class="btn btn-gris" id="pl-csv">📋 Export CSV</button>
        </div>
      </div>
      <div class="carte">
        <div class="gantt">${ganttHTML()}</div>
      </div>`;

    zone.querySelector('#pl-debut').onchange = (e) => { p.planning.debut = e.target.value; C().sauver(); rendre(); };
    zone.querySelector('#pl-regen').onclick = () => { generer(); rendre(); App.ui.toast && App.ui.toast('Planning régénéré'); };
    zone.querySelector('#pl-csv').onclick = () => exporterCSV();
  }

  return { rendre, generer, exporterCSV, dureeOuvrage, ganttHTML };
})();
