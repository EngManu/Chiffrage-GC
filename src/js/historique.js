/* ===== js/historique.js ===== */
/* ============================================================
   BatiChif v6 — historique des chiffrages & portefeuille
   Chaque chiffrage est archivé (reprise possible à tout moment),
   et plusieurs projets peuvent être regroupés dans un document
   d'analyse & synthèse (PDF, Excel).
   ============================================================ */
window.App = window.App || {};

App.historique = (function () {
  'use strict';

  const C = () => App.core;
  const CLE = 'batchif.historique.v6';
  const MAX = 40;

  const ech = (s) => String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

  function liste() {
    try {
      const l = JSON.parse(localStorage.getItem(CLE));
      return Array.isArray(l) ? l : [];
    } catch (e) { return []; }
  }
  function ecrire(l) {
    try { localStorage.setItem(CLE, JSON.stringify(l.slice(0, MAX))); }
    catch (e) { console.warn('Historique trop lourd', e); }
  }

  /* ---------------- archivage ---------------- */
  function enregistrer() {
    const p = C().getProjet();
    const T = C().totaux();
    const l = liste();
    const snap = {
      id: C().uid(),
      date: new Date().toISOString(),
      idProjet: p.idProjet || null,
      nom: p.nom,
      descriptif: (p.descriptif || '').slice(0, 300),
      surface: C().surfaceTotale(),
      nbPieces: p.pieces.length,
      nbOuvrages: p.ouvrages.length,
      nbLots: C().devisParLot().filter(n => n.ouvrages.length || n.sous.some(s => s.ouvrages.length)).length,
      ht: C().round3(T.ht),
      ttc: C().round3(T.ttc),
      projet: nettoyer(p)
    };
    /* Un simple second lancement du même chiffrage met à jour l'entrée précédente
       plutôt que de créer un doublon. */
    const dernier = l[0];
    const maintenant = Date.now();
    if (dernier && dernier.idProjet === snap.idProjet && Math.abs(dernier.ht - snap.ht) < 0.005 &&
        (maintenant - new Date(dernier.date).getTime()) < 3 * 60 * 1000) {
      snap.id = dernier.id;
      l[0] = snap;
    } else {
      l.unshift(snap);
    }
    ecrire(l);
    return snap;
  }

  /* Copie profonde, allégée pour tenir dans le stockage local */
  function nettoyer(p) {
    const copie = JSON.parse(JSON.stringify(p));
    if (copie.analyse) delete copie.analyse.piecesBrutes;
    (copie.images || []).forEach(im => { im.dataUrl = null; });
    return copie;
  }

  function prendre(id) { return liste().find(x => x.id === id) || null; }
  function supprimer(id) { ecrire(liste().filter(x => x.id !== id)); }
  function supprimerTout() { ecrire([]); }

  function reprendre(id) {
    const s = prendre(id);
    if (!s) return null;
    C().reinitialiser(JSON.parse(JSON.stringify(s.projet)));
    try { App.planning && App.planning.generer && App.planning.generer(); } catch (e) {}
    try { App.ui && App.ui.rafraichir && App.ui.rafraichir(); } catch (e) {}
    return s;
  }

  /* Nouveau projet vierge : les chiffrages précédents restent dans l'historique */
  function nouveauProjet() {
    C().reinitialiser(C().nouveauProjet());
    try { App.ui && App.ui.rafraichir && App.ui.rafraichir(); } catch (e) {}
    return C().getProjet();
  }

  function selection(ids) {
    const l = liste();
    return (ids || []).map(id => l.find(x => x.id === id)).filter(Boolean);
  }

  /* Projets cochés pour le document d'analyse & synthèse */
  let selectionnes = [];
  function selectionIds() { return selectionnes.slice(); }
  function selectionner(ids) { selectionnes = (Array.isArray(ids) ? ids : (ids == null ? [] : [ids])).slice(); }
  function basculerSelection(id) {
    const i = selectionnes.indexOf(id);
    if (i >= 0) selectionnes.splice(i, 1); else selectionnes.push(id);
    return selectionnes.indexOf(id) >= 0;
  }

  /* ---------------- document d'analyse & synthèse ---------------- */
  function enteteDoc(titre, sous) {
    const pr = App.profil.charger();
    return `<div class="doc-entete">
      <div class="doc-entete-g"><div class="doc-logo">🏗️ ${ech(pr.raisonSociale || 'BatiChif')}</div>
        <div class="doc-mini">${ech(pr.siret)} · ${ech(pr.departement)}</div></div>
      <div class="doc-entete-d"><div class="doc-titre">${ech(titre)}</div>
      <div class="doc-soustitre">${ech(sous || '')}</div></div>
    </div>`;
  }

  function agreger(snaps) {
    const parLot = {};
    let ht = 0, ttc = 0, brut = 0, surface = 0, ouvrages = 0, pieces = 0;
    snaps.forEach(s => {
      const p = s.projet;
      const T = C().totauxDe(p);
      ht += T.ht; ttc += T.ttc; brut += T.brut;
      surface += s.surface; ouvrages += s.nbOuvrages; pieces += s.nbPieces;
      (p.lots || []).filter(l => !l.parent).forEach(l => {
        parLot[l.code] = parLot[l.code] || { code: l.code, nom: l.nom, couleur: l.couleur, total: 0 };
      });
      (p.ouvrages || []).forEach(o => {
        const lot = (p.lots || []).find(x => x.id === o.lotId);
        if (!lot) return;
        const code = lot.parent ? (((p.lots || []).find(x => x.id === lot.parent) || {}).code || lot.code) : lot.code;
        if (!parLot[code]) parLot[code] = { code: code, nom: lot.nom, couleur: lot.couleur, total: 0 };
        parLot[code].total += C().totalOuvrage(o);
      });
    });
    Object.keys(parLot).forEach(k => { parLot[k].total = C().round3(parLot[k].total); });
    return { parLot: Object.keys(parLot).sort().map(k => parLot[k]), ht: C().round3(ht), ttc: C().round3(ttc), brut: C().round3(brut), surface: C().round3(surface), ouvrages: ouvrages, pieces: pieces };
  }

  function documentAnalyse(ids) {
    const snaps = selection(ids);
    if (!snaps.length) return '<p>Aucun projet sélectionné.</p>';
    const A = agreger(snaps);
    const nb = snaps.length;
    const lundi = new Date().toLocaleDateString('fr-FR');
    const comparatif = snaps.map(s => {
      const T = C().totauxDe(s.projet);
      const ratio = s.surface > 0 ? T.ht / s.surface : 0;
      return `<tr><td><b>${ech(s.nom)}</b><br><span class="doc-mini">${new Date(s.date).toLocaleDateString('fr-FR')}</span></td>
        <td>${C().fmt(s.surface, 1)}</td><td>${s.nbPieces}</td><td>${s.nbOuvrages}</td><td>${s.nbLots}</td>
        <td>${C().fmt(T.brut, 2)}</td><td>${C().fmt(T.ht, 2)}</td><td>${C().fmt(T.ttc, 2)}</td>
        <td><b>${C().fmt(ratio, 0)}</b></td></tr>`;
    }).join('');

    const parLot = A.parLot.map(l => `<tr><td><span class="pastille" style="background:${l.couleur}"></span> <b>${ech(l.code)}</b> ${ech(l.nom)}</td>
      <td>${C().fmt(l.total, 2)} €</td><td>${A.ht ? C().fmt(l.total / A.ht * 100, 1) : '0,0'} %</td></tr>`).join('');

    const detail = snaps.map(s => {
      const T = C().totauxDe(s.projet);
      return `<div class="doc-ouvrage"><div class="doc-ouvrage-t">${ech(s.nom)}<span>${C().fmt(T.ht, 2)} € HT</span></div>
        <table class="doc-tab"><tbody>
        <tr><td>Surface mesurée</td><td>${C().fmt(s.surface, 1)} m²</td></tr>
        <tr><td>Déboursé brut</td><td>${C().fmt(T.brut, 2)} €</td></tr>
        <tr><td>Frais de chantier</td><td>${C().fmt(T.frais, 2)} €</td></tr>
        <tr><td>Bénéfice</td><td>${C().fmt(T.benef, 2)} €</td></tr>
        <tr><td>TOTAL HT</td><td>${C().fmt(T.ht, 2)} €</td></tr>
        <tr><td>TOTAL TTC</td><td>${C().fmt(T.ttc, 2)} €</td></tr>
        </tbody></table></div>`;
    }).join('');

    return `
      ${enteteDoc('Analyse & synthèse de ' + nb + ' projet' + (nb > 1 ? 's' : ''), 'Portefeuille du ' + lundi)}
      <div class="doc-sec">1. Comparatif</div>
      <table class="doc-tab"><thead><tr><th>Projet</th><th>Surface (m²)</th><th>Pièces</th><th>Ouvrages</th><th>Lots</th>
        <th>Déboursé brut (€)</th><th>Total HT (€)</th><th>Total TTC (€)</th><th>€ HT / m²</th></tr></thead>
      <tbody>${comparatif}</tbody>
      <tfoot><tr><td><b>Total ${nb} projet${nb > 1 ? 's' : ''}</b></td><td><b>${C().fmt(A.surface, 1)}</b></td>
        <td><b>${A.pieces}</b></td><td><b>${A.ouvrages}</b></td><td>—</td>
        <td><b>${C().fmt(A.brut, 2)}</b></td><td><b>${C().fmt(A.ht, 2)}</b></td><td><b>${C().fmt(A.ttc, 2)}</b></td>
        <td><b>${A.surface ? C().fmt(A.ht / A.surface, 0) : '—'}</b></td></tr></tfoot></table>
      <div class="doc-sec">2. Synthèse agrégée par lot</div>
      <table class="doc-tab"><thead><tr><th>Lot</th><th>Total HT</th><th>Part</th></tr></thead><tbody>${parLot}</tbody></table>
      <div class="doc-sec">3. Détail par projet</div>
      ${detail}
      <div class="doc-sec">4. Conclusions</div>
      <p>Coût moyen au m² du périmètre : <b>${A.surface ? C().fmt(A.ht / A.surface, 0) : '—'} € HT/m²</b>.
      Montant cumulé : <b>${C().fmt(A.ht, 2)} € HT</b> · <b>${C().fmt(A.ttc, 2)} € TTC</b>.
      Les écarts s'expliquent par la surface, le niveau de finition et les hypothèses de métré propres à chaque projet.</p>`;
  }

  /* ---------------- classeur Excel du portefeuille ---------------- */
  function classeurPortefeuille(ids) {
    const snaps = selection(ids);
    const A = agreger(snaps);
    const comparatif = snaps.map(s => {
      const T = C().totauxDe(s.projet);
      return [s.nom, new Date(s.date).toLocaleDateString('fr-FR'), s.surface, s.nbPieces, s.nbOuvrages, s.nbLots, T.brut, T.ht, T.ttc, s.surface ? T.ht / s.surface : 0];
    });
    const parLot = A.parLot.map(l => [l.code, l.nom, l.total, A.ht ? l.total / A.ht : 0]);
    return {
      nom: 'Portefeuille',
      feuilles: [
        { nom: 'Comparatif', lignes: [['Projet', 'Date', 'Surface (m²)', 'Pièces', 'Ouvrages', 'Lots', 'Déboursé brut', 'Total HT', 'Total TTC', '€ HT/m²'], ...comparatif, [], ['Total', '', A.surface, A.pieces, A.ouvrages, '', A.brut, A.ht, A.ttc, A.surface ? A.ht / A.surface : 0]] },
        { nom: 'Synthèse par lot', lignes: [['Lot', 'Total HT', 'Part'], ...parLot] },
        { nom: 'Projets', lignes: [['Projet', 'Date', 'Surface (m²)', 'Nb pièces', 'Nb ouvrages', 'Total HT', 'Total TTC'], ...snaps.map(s => { const T = C().totauxDe(s.projet); return [s.nom, new Date(s.date).toLocaleDateString('fr-FR'), s.surface, s.nbPieces, s.nbOuvrages, T.ht, T.ttc]; })] }
      ]
    };
  }

  function dateFr(iso) {
    try {
      return new Date(iso).toLocaleDateString('fr-FR', { day: '2-digit', month: 'short', year: '2-digit' }) + ' ' +
        new Date(iso).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' });
    } catch (e) { return iso; }
  }

  return {
    liste, enregistrer, prendre, supprimer, supprimerTout, reprendre, nouveauProjet,
    selection, selectionIds, selectionner, basculerSelection,
    documentAnalyse, classeurPortefeuille, agreger, dateFr, nettoyer, CLE
  };
})();
