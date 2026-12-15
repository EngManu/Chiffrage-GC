/* ===== js/pipeline.js ===== */
/* ============================================================
   BatiChif v6 — service autonome
   Dépôt (plan + descriptif) → lecture IA → métré → chiffrage →
   arbitrage → documents. Aucune saisie de métré.
   ============================================================ */
window.App = window.App || {};

App.pipeline = (function () {
  'use strict';

  const C = () => App.core;
  const D = App.DATA;

  const ETAPES = D.ETAPES;

  /* ---------------- helpers ---------------- */
  function dataUrlImage(url) {
    return new Promise((res, rej) => {
      const img = new Image();
      img.onload = () => res({ image: img, largeur: img.naturalWidth, hauteur: img.naturalHeight, type: 'image' });
      img.onerror = () => rej(new Error('Plan de démonstration illisible'));
      img.src = url;
    });
  }
  const sleep = ms => new Promise(r => setTimeout(r, ms));

  function analyserTexte(texte) {
    const txt = (texte || '').toLowerCase();
    const surface = C().num((txt.match(/(\d+(?:[.,]\d+)?)\s*m[²2]/) || [])[1]);
    const chambres = C().num((txt.match(/(\d+)\s*chambre/) || [])[1]);
    const parking = C().num((txt.match(/(?:parking|garage)\s*(\d+)\s*m/) || [])[1]);
    const terrasse = C().num((txt.match(/terrasse\s*(\d+)\s*m/) || [])[1]);
    const dalle = C().num((txt.match(/dalle\s*(\d+)\s*cm/) || [])[1]);
    const pieces = [];
    ['cuisine', 'séjour', 'salon', 'salle de bain', 'sdb', 'wc', 'bureau', 'garage', 'cellier']
      .filter(k => txt.indexOf(k) >= 0).forEach(k => pieces.push(k));
    const hypotheses = [];
    if (chambres) hypotheses.push(chambres + ' chambre(s)');
    ['béton', 'brique', 'parpaing', 'tuile', 'ardoise', 'bac acier', 'isolation', 'électricité', 'electricite',
      'plomberie', 'vmc', 'climatisation', 'vrd', 'réseau', 'reseau', 'parking', 'enrobé', 'enrobe', 'terrasse']
      .forEach(k => { if (txt.indexOf(k) >= 0) hypotheses.push(k); });
    return { surface: surface, chambres: chambres, parking: parking, terrasse: terrasse, dalleCm: dalle, pieces: pieces, hypotheses: hypotheses };
  }

  /* ---------------- mémoire technique ---------------- */
  function genererMemoire(ctx) {
    const p = C().getProjet();
    const a = p.analyse || {};
    const txt = p.descriptif || '';
    const anal = analyserTexte(txt + ' ' + (p.cctp || ''));
    const T = C().totaux();
    const titre = 'Mémoire technique — ' + p.nom;

    const hyp = [];
    hyp.push('Lecture du plan : ' + (a.nbMurs || 0) + ' murs détectés, ' + (a.ouvertures || []).length + ' ouvertures, échelle ' +
      (a.confiance === 'bonne' ? 'calée sur l\'épaisseur de mur' : 'approchée (à vérifier)') + '.');
    hyp.push('Hauteur sous plafond : ' + (p.hypothese.hauteurSousPlafond || 2.5) + ' m · épaisseur de mur : ' + (p.hypothese.epaisseurMur || 0.2) + ' m · dalle : ' + (p.hypothese.epaisseurDalle || 0.12) + ' m.');
    hyp.push('Prix issus du recueil de l\'entreprise (BPU indicatif, France, HT).');
    hyp.push('Cadences et temps unitaires d\'entreprise (tolérance ± 5 %).');
    hyp.push('Chantier en construction neuve, accès libre, horaires normaux.');
    anal.hypotheses.forEach(h => hyp.push('Descriptif : ' + h));
    if (p.cctp) hyp.push('CCTP pris en compte : ' + p.cctp.slice(0, 160).replace(/\s+/g, ' ') + (p.cctp.length > 160 ? '…' : ''));

    const questions = (ctx && ctx.questions ? ctx.questions : []).concat(p.questions || []);
    const contenu = `
      <div class="doc-sec">1. Cadrage</div>
      <p>Projet : <b>${p.nom}</b><br>
      Surface mesurée : <b>${C().fmt(ctx ? ctx.surfacePlancher : 0, 1)} m²</b> · Emprise : <b>${C().fmt(a.surfaceEmprise || 0, 1)} m²</b> ·
      Linéaire de murs : <b>${C().fmt(a.mlMurs || 0, 1)} ml</b> · Ouvertures : <b>${(a.ouvertures || []).length}</b>.</p>
      <div class="doc-sec">2. Note d'hypothèses</div>
      <ul>${hyp.map(h => '<li>' + h + '</li>').join('')}</ul>
      <div class="doc-sec">3. Questions à valider</div>
      ${questions.length ? '<ul>' + questions.map(q => '<li><b>' + q.titre + '</b> — ' + q.detail + ' <i>(' + q.propose + ')</i></li>').join('') + '</ul>'
        : '<p>Aucune question bloquante.</p>'}
      <div class="doc-sec">4. Chiffrage</div>
      <p>Déboursé brut : <b>${C().fmt(T.brut, 2)} €</b> · Modulation : <b>${C().fmt(T.mod, 2)}</b> ·
      Frais de chantier : <b>${C().fmt(T.frais, 2)} €</b> · Bénéfice : <b>${C().fmt(T.benef, 2)} €</b><br>
      <b>TOTAL HT : ${C().fmt(T.ht, 2)} €</b> · TVA : ${C().fmt(T.tva, 2)} € · <b>TOTAL TTC : ${C().fmt(T.ttc, 2)} €</b></p>`;
    return { titre: titre, contenu: contenu, hypotheseTxt: hyp, questions: questions };
  }

  /* ---------------- arbitrage ---------------- */
  function arbitrages(ctx) {
    const p = C().getProjet();
    const liste = [];
    const T = C().totaux();
    const a = p.analyse || {};
    const vide = p;

    if (!p.pieces.length) liste.push({ niveau: 'alerte', titre: 'Aucune pièce détectée', detail: 'Le plan n\'a pas permis de découper des pièces.', action: 'Vérifier l\'échelle ou charger un plan plus lisible' });
    if ((a.ouvertures || []).length === 0) liste.push({ niveau: 'alerte', titre: 'Aucune ouverture détectée', detail: 'Portes et fenêtres non repérées : menuiseries approchées.', action: 'Vérifier le plan ou saisir les ouvertures' });
    if (!p.ouvrages.length) liste.push({ niveau: 'alerte', titre: 'Aucun ouvrage produit', detail: 'Les agents n\'ont rien chiffré.', action: 'Relancer le pipeline' });

    const lotsSansOuvrage = C().devisParLot().filter(n => n.total <= 0.0005);
    if (lotsSansOuvrage.length > 3) liste.push({ niveau: 'info', titre: lotsSansOuvrage.length + ' lots sans ouvrage', detail: lotsSansOuvrage.map(n => n.lot.code + ' ' + n.lot.nom).join(', '), action: 'Vérifier le périmètre du projet' });

    const marge = C().num(p.reglages.benefice, 0);
    if (marge < 8) liste.push({ niveau: 'alerte', titre: 'Marge ' + C().fmt(marge, 1) + ' % < 8 %', detail: 'Bénéfice sur déboursé insuffisant.', action: 'Revoir le déboursé ou le prix de vente' });
    if (Math.abs(T.mod - 1) > 0.001) liste.push({ niveau: 'info', titre: 'Modulation ' + C().fmt(T.mod, 2), detail: 'Coefficient appliqué au déboursé.', action: 'Arbitrer la modulation' });
    if (!p.images.length) liste.push({ niveau: 'info', titre: 'Aucun plan joint', detail: 'Le métré repose sur le descriptif seul.', action: 'Charger un plan pour consolider' });
    if (!liste.length) liste.push({ niveau: 'ok', titre: 'Aucun point bloquant', detail: 'Le dossier est prêt à être produit.', action: 'Exporter PDF + Excel' });
    return liste;
  }

  /* ---------------- dossier complet ---------------- */
  function dossierComplet(avecPlans, editable) {
    const p = C().getProjet();
    const memoire = genererMemoire();
    const T = C().totaux();
    const corps = [memoire.contenu];
    C().devisParLot().forEach(n => {
      corps.push('<div class="doc-page-break"></div>');
      corps.push(App.docs.dossierLot(n.lot.id, avecPlans !== false, editable));
    });
    corps.push('<div class="doc-page-break"></div>');
    corps.push(App.docs.syntheseProjet(editable));
    return `
      <div class="doc-entete">
        <div class="doc-entete-g"><div class="doc-logo">🏗️ BatiChif</div>
          <div class="doc-mini">Service autonome · ${new Date().toLocaleDateString('fr-FR')}</div></div>
        <div class="doc-entete-d"><div class="doc-titre">${p.nom}</div>
        <div class="doc-soustitre">Mémoire · Chiffrage · Plans · Planning</div></div>
      </div>${corps.join('')}`;
  }

  /* ---------------- données Excel ---------------- */
  function donneesExcel() {
    const p = C().getProjet();
    const T = C().totaux();
    const memoire = genererMemoire();
    const synth = C().devisParLot().map(n => [n.lot.code + ' ' + n.lot.nom, n.ouvrages.length, n.total]);
    const chiffrage = [];
    C().devisParLot().forEach(n => {
      n.ouvrages.forEach(o => o.lignes.forEach(l => chiffrage.push([n.lot.code, o.designation, l.designation, l.unite, l.qte, l.pu, l.total])));
      n.sous.forEach(s => s.ouvrages.forEach(o => o.lignes.forEach(l => chiffrage.push([s.lot.code, o.designation, l.designation, l.unite, l.qte, l.pu, l.total]))));
    });
    const metrage = [];
    C().devisParLot().forEach(n => {
      n.ouvrages.forEach(o => (o.detail || []).forEach(d => metrage.push([n.lot.code, o.designation, d.piece || '', d.unite, d.qte])));
    });
    const pieces = p.pieces.map(x => [x.nom, x.type, x.surface, x.perimetre]);
    const planning = p.planning.taches.map(t => {
      const d = new Date(p.planning.debut + 'T00:00:00Z');
      d.setUTCDate(d.getUTCDate() + (t.debut || 0));
      const f = new Date(p.planning.debut + 'T00:00:00Z');
      f.setUTCDate(f.getUTCDate() + (t.debut || 0) + t.duree);
      return [t.nom, ((C().lotParId(t.phase) || {}).code) || '', d.toISOString().slice(0, 10), f.toISOString().slice(0, 10), t.duree];
    });
    const prixPerso = App.profil.charger().prixPersonnalises.map(x => [x.ref, x.designation, x.unite, x.pu]);
    const arbi = arbitrages().map(a => [a.niveau, a.titre, a.detail, a.action]);
    return {
      'Mémoire': [['Mémoire technique', memoire.titre], ['Hypothèses', ''], ...memoire.hypotheseTxt.map(h => ['', h])],
      'Synthèse': [['Lot', 'Ouvrages', 'Total HT'], ...synth, [], ['Déboursé brut', '', T.brut], ['Modulation', '', T.mod], ['Frais de chantier', '', T.frais], ['Bénéfice', '', T.benef], ['TOTAL HT', '', T.ht], ['TVA', '', T.tva], ['TOTAL TTC', '', T.ttc]],
      'Chiffrage': [['Lot', 'Ouvrage', 'Désignation', 'Unité', 'Qté', 'PU HT', 'Total HT'], ...chiffrage],
      'Métré': [['Lot', 'Ouvrage', 'Pièce', 'Unité', 'Quantité'], ...metrage],
      'Pièces': [['Pièce', 'Type', 'Surface (m²)', 'Périmètre (ml)'], ...pieces],
      'Planning': [['Tâche', 'Lot', 'Début', 'Fin', 'Durée (j)'], ...planning],
      'Arbitrages': [['Niveau', 'Titre', 'Détail', 'Action'], ...arbi]
    };
  }

  /* ---------------- lancement ---------------- */
  async function lancer(opts) {
    opts = opts || {};
    const onEtape = opts.onEtape || (() => {});
    const onProgres = opts.onProgres || (() => {});
    const note = opts.note || (() => {});
    const resultat = { etapes: [], arbitrages: [], questions: [] };
    let idx = 0;
    const etape = async id => {
      idx++;
      const e = ETAPES.find(x => x.id === id);
      onEtape(e, idx, ETAPES.length);
      onProgres(idx / ETAPES.length);
      await sleep(90);
      resultat.etapes.push(id);
      return e;
    };

    /* 1 — dépôt */
    await etape('depot');
    const p = C().getProjet();
    if (opts.descriptif != null) p.descriptif = opts.descriptif;
    if (opts.cctp != null) p.cctp = opts.cctp;
    note('Dossier reçu : ' + (opts.fichierPlan ? opts.fichierPlan.name : 'plan de démonstration'));

    /* 2 — lecture du plan */
    await etape('lecture');
    let charge = null;
    let demo = false;
    if (opts.fichierPlan) {
      charge = await App.plan.chargerImage(opts.fichierPlan);
    } else if (opts.dataUrl) {
      charge = await dataUrlImage(opts.dataUrl);
    } else {
      demo = true;
      try {
        const url = App.plan.planDemo();
        if (url) charge = await dataUrlImage(url);
      } catch (e) { charge = null; }
      p.nom = p.nom || 'Démo — maison + VRD';
    }
    const texteLecture = (p.descriptif || '') + ' ' + (p.cctp || '');
    const a = charge
      ? App.plan.analyser(charge.image, { pxM: opts.pxM || 0, texte: texteLecture })
      : App.plan.analyseSecours(texteLecture);
    p.analyse = a;
    p.images = charge ? [{ nom: opts.fichierPlan ? opts.fichierPlan.name : 'Plan de démonstration', largeur: charge.largeur, hauteur: charge.hauteur, dataUrl: null }] : [];
    C().viderPieces();
    p.pieces = a.piecesBrutes.map(x => ({
      id: C().uid(), nom: '', type: 'seche', surface: C().round3(x.surface), perimetre: C().round3(x.perimetre),
      x: x.x, y: x.y, w: x.w, h: x.h
    }));
    note('Plan lu : ' + p.pieces.length + ' pièces, ' + a.nbMurs + ' murs, ' + a.ouvertures.length + ' ouvertures (' + a.confiance + ')');

    /* 3 — métré */
    await etape('metre');
    const gen = App.agents.toutGenerer();
    p.pieces = gen.contexte.pieces.map(x => ({
      id: x.id || C().uid(), nom: x.nom, type: x.type, surface: C().round3(x.surface),
      perimetre: C().round3(x.perimetre || 0), x: x.x || 0, y: x.y || 0, w: x.w || 0, h: x.h || 0
    }));
    C().viderOuvrages();
    p.ouvrages = gen.ouvrages;
    p.questions = gen.contexte.questions;
    note('Métré produit : ' + p.ouvrages.length + ' ouvrages, ' + gen.contexte.surfacePlancher.toFixed(1) + ' m²');

    /* 4 — chiffrage */
    await etape('chiffrage');
    App.profil.appliquerAuProjet();
    const T = C().totaux();
    if (App.planning && App.planning.generer) App.planning.generer(); else C().majPlanning();
    note('Chiffrage : HT ' + C().fmt(T.ht, 2) + ' € · TTC ' + C().fmt(T.ttc, 2) + ' €');

    /* 5 — arbitrage */
    await etape('arbitrage');
    resultat.arbitrages = arbitrages(gen.contexte);
    resultat.questions = p.questions;
    resultat.memoire = genererMemoire(gen.contexte);

    /* 6 — documents */
    await etape('documents');
    C().sauver();
    /* Le groupe complet des 8 échelons se lance automatiquement après le chiffrage. */
    try {
      if (App.equipe && App.equipe.produireTous) App.equipe.produireTous();
    } catch (e) { /* contexte non prêt */ }
    /* Archivage du chiffrage dans l'historique (reprise possible). */
    try {
      if (App.historique && App.historique.enregistrer) resultat.historique = App.historique.enregistrer();
    } catch (e) { console.warn('Historique non enregistré', e); }
    onProgres(1);
    note('Pipeline terminé — ' + resultat.arbitrages.length + ' point(s) à arbitrer');

    try {
      App.planning.rendre && App.planning.rendre();
      App.equipe.rendre && App.equipe.rendre();
      App.ui && App.ui.rafraichir && App.ui.rafraichir();
    } catch (e) { /* contexte non prêt */ }
    return resultat;
  }

  return { ETAPES, analyserTexte, genererMemoire, arbitrages, dossierComplet, donneesExcel, lancer, dataUrlImage };
})();
