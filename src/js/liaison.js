/* ===== js/liaison.js ==========================================================
   BatiChif — le chef d'orchestre des onglets

   Un seul plan fait foi : celui chargé dans « Plan & métré ». Ce module le
   déclare comme plan actif du projet, synchronise les pièces, puis lance le
   **chiffrage par défaut** : les agents métier produisent leur lot, et les
   indivisibles que le plan ne dessine pas (interrupteurs, prises, plinthes,
   portes, évacuations…) sont ajoutés s'ils manquent.

   Résultat : Métré, Chiffrage, Planning, Documents et Audit lisent la même
   vérité, et un bandeau rappelle partout quel plan est pris en compte.
   ============================================================================ */
window.App = window.App || {};

App.liaison = (function () {
  'use strict';

  const C = () => App.core;
  const M = () => App.planMetre;

  /* ---------------------------------------------------------------- état */
  function etat() {
    const p = C().getProjet();
    if (!p) return { plan: null, pieces: 0, surface: 0, chiffrage: null };
    const plan = M() && M().planActif ? (M().planActif() || p.planActif) : p.planActif;
    const locaux = M() && M().locaux ? M().locaux().length : 0;
    const T = C().totaux();
    return {
      plan: plan || null,
      locaux: locaux,
      pieces: (p.pieces || []).length,
      surface: C().surfaceTotale ? C().surfaceTotale() : (p.pieces || []).reduce((s, x) => s + C().num(x.surface), 0),
      echelle: M() && M().pxM ? M().pxM() : 0,
      chiffrage: p.chiffrageDefaut || null,
      ht: T.ht, ttc: T.ttc,
      ouvrages: (p.ouvrages || []).length,
      aJour: !!(p.chiffrageDefaut && plan)
    };
  }

  /* ------------------------------------------------- chiffrage par défaut */
  /* ajoute au projet les indivisibles absents du chiffrage existant */
  function ajouterComplements(p, surface, perimetre) {
    const manquants = (M() && M().complements)
      ? M().complements(p.ouvrages || [], { surface: surface, perimetre: perimetre })
      : [];
    if (!manquants.length) return [];
    const parLot = {};
    manquants.forEach(l => { (parLot[l.lot] = parLot[l.lot] || []).push(l); });
    Object.keys(parLot).forEach(code => {
      const lot = C().lotParCode(code);
      if (!lot) return;
      p.ouvrages.push({
        id: C().uid(), agentId: 'plan-metre', lotId: lot.id,
        designation: 'Compléments indivisibles du plan — lot ' + code,
        type: 'detail',
        lignes: parLot[code].map(l => ({
          id: l.id, ref: l.ref, designation: l.designation, unite: l.unite,
          qte: l.qte, pu: l.pu, total: l.total
        })),
        detail: [], duree: 1
      });
    });
    return manquants;
  }

  function surfacesPieces(p) {
    const pieces = (p && p.pieces) || [];
    return {
      surface: pieces.reduce((s, x) => s + C().num(x.surface), 0),
      perimetre: pieces.reduce((s, x) => s + C().num(x.perimetre), 0)
    };
  }


  /* 1. le plan devient les pièces du projet
     2. les agents métier chiffrent leur lot
     3. les indivisibles manquants sont ajoutés
     4. planning + totaux + archivage                                    */
  function chiffrageParDefaut(opts) {
    opts = opts || {};
    const p = C().getProjet();
    if (!p) return { ok: false, erreur: 'Aucun projet ouvert.' };
    const messages = [];
    let source = 'plan';

    if (M() && M().locaux && M().locaux().length) {
      if (!(M().pxM() > 0)) {
        return {
          ok: false,
          erreur: "L'échelle du plan n'est pas définie : calibrez le plan (deux points + une cote) avant de chiffrer. Sans échelle, les surfaces valent zéro."
        };
      }
      const s = M().synchroniserProjet();
      messages.push(s.locaux + ' local(aux) du plan repris comme pièces (' + C().fmt(s.surface, 2) + ' m²)');
    } else if (!(p.pieces || []).length) {
      const d = demo({ silencieux: true });
      if (!d.ok) {
        return { ok: false, erreur: 'Aucun plan chargé et aucune pièce au projet : rien à chiffrer.' };
      }
      source = 'demo';
      messages.push('Aucun plan chargé : plan de démonstration généré (10 × 7 m, 7 locaux)');
    } else if (p.planActif && !opts.ignorerPlanVide) {
      return {
        ok: false,
        erreur: 'Le plan « ' + p.planActif.nom + ' » est chargé mais aucune pièce n\'est dessinée : ' +
          'dessinez au moins une pièce (outil Pièce) ou lancez la démo. Le chiffrage doit porter sur ce plan, pas sur un autre.'
      };
    } else {
      source = 'pieces';
      messages.push('Pas de plan actif : chiffrage sur les ' + (p.pieces || []).length + ' pièces déjà au projet');
    }

    /* les réglages d'entreprise (frais, bénéfice, TVA) avant de chiffrer */
    try { if (App.profil && App.profil.appliquerAuProjet) App.profil.appliquerAuProjet(); } catch (e) { /* profil absent */ }

    /* les agents métier — l'équipe spécialisée */
    const gen = App.agents.toutGenerer();
    p.pieces = gen.contexte.pieces.map(x => ({
      id: x.id || C().uid(), nom: x.nom, type: x.type,
      surface: C().round3(x.surface), perimetre: C().round3(x.perimetre || 0),
      x: x.x || 0, y: x.y || 0, w: x.w || 0, h: x.h || 0,
      localId: x.localId || null, etage: x.etage || ''
    }));
    C().viderOuvrages();
    p.ouvrages = gen.ouvrages.slice();
    messages.push(gen.ouvrages.length + ' ouvrage(s) produits par les agents sur ' +
      C().fmt(gen.contexte.surfacePlancher, 2) + ' m²');

    /* les indivisibles : ce qu'une pièce exige même quand le plan ne le dessine pas */
    const manquants = ajouterComplements(p, gen.contexte.surfacePlancher,
      gen.contexte.pieces.reduce((s2, x) => s2 + C().num(x.perimetre), 0));
    if (manquants.length) {
      messages.push(manquants.length + ' indivisible(s) ajouté(s) : ' +
        manquants.map(l => l.ref + ' ' + C().fmt(l.qte, 2) + ' ' + l.unite).join(', '));
    } else {
      messages.push(source === 'plan'
        ? 'Aucun indivisible manquant : les agents ont déjà tout couvert'
        : 'Pas de plan dessiné : seuls les indivisibles calculables sur les pièces ont été vérifiés');
    }

    p.questions = gen.contexte.questions;

    /* planning, totaux, sauvegarde */
    try { if (App.planning && App.planning.generer) App.planning.generer(); else C().majPlanning(); }
    catch (e) { try { C().majPlanning(); } catch (e2) { /* ignoré */ } }

    const T = C().totaux();
    const lignes = p.ouvrages.reduce((s, o) => s + o.lignes.length, 0);
    p.chiffrageDefaut = {
      date: new Date().toISOString(), source: source,
      ouvrages: p.ouvrages.length, lignes: lignes,
      surface: C().round3(gen.contexte.surfacePlancher),
      ht: C().round3(T.ht), ttc: C().round3(T.ttc),
      indivisibles: manquants.length, messages: messages
    };
    try { M() && M().journaliser && M().journaliser('Chiffrage par défaut (' + source + ') : ' + C().fmt(T.ht, 2) + ' € HT'); } catch (e) { /* ignoré */ }
    C().sauver();
    try { C().emit('tout'); } catch (e) { /* bus absent */ }

    return {
      ok: true, source: source, ouvrages: p.ouvrages.length, lignes: lignes,
      surface: p.chiffrageDefaut.surface, ht: T.ht, ttc: T.ttc,
      manquants: manquants, messages: messages
    };
  }

  /* Complète un chiffrage existant (celui du pipeline du Dépôt) :
     on n'écrase rien, on ajoute seulement les indivisibles oubliés. */
  function completerChiffrage(source) {
    const p = C().getProjet();
    if (!p) return { ok: false, manquants: [] };
    const S = surfacesPieces(p);
    if (M() && M().locaux && M().locaux().length && M().pxM() > 0) {
      try { M().synchroniserProjet(); } catch (e) { /* ignoré */ }
    }
    const manquants = ajouterComplements(p, S.surface, S.perimetre);
    const T = C().totaux();
    p.chiffrageDefaut = {
      date: new Date().toISOString(), source: source || (p.planActif ? 'plan' : 'pieces'),
      ouvrages: (p.ouvrages || []).length,
      lignes: (p.ouvrages || []).reduce((s2, o) => s2 + o.lignes.length, 0),
      surface: C().round3(S.surface), ht: C().round3(T.ht), ttc: C().round3(T.ttc),
      indivisibles: manquants.length,
      messages: manquants.length
        ? [manquants.length + ' indivisible(s) ajouté(s) : ' + manquants.map(l => l.ref).join(', ')]
        : ['Aucun indivisible manquant']
    };
    C().sauver();
    try { C().emit('tout'); } catch (e) { /* bus absent */ }
    return { ok: true, manquants: manquants, ht: T.ht };
  }

  /* ------------------------------------------------------------ la démo */
  function demo(opts) {
    opts = opts || {};
    if (!M() || !M().chargerDemo) return { ok: false, erreur: 'Module de métré indisponible.' };
    const r = M().chargerDemo();
    if (!r || !r.locaux) return { ok: false, erreur: 'Démo impossible.' };
    if (App.planMetreUi && App.planMetreUi.dessinerDemo) {
      try { App.planMetreUi.dessinerDemo(); } catch (e) { /* tracé facultatif */ }
    }
    if (!opts.silencieux) {
      try { if (App.planMetre && App.planMetre.definirPlanActif) App.planMetre.definirPlanActif('Démo — maison 10 × 7 m', 1); } catch (e) { /* ignoré */ }
      try { if (App.ui && App.ui.majHeader) App.ui.majHeader(); } catch (e) { /* ignoré */ }
    }
    return { ok: true, locaux: r.locaux, surface: r.surface };
  }

  /* ------------------------------------------------------------ bandeau */
  function bandeauHTML() {
    const e = etat();
    const nomPlan = e.plan ? e.plan.nom : null;
    const ch = e.chiffrage;
    const dateFr = (iso) => {
      if (!iso) return '';
      const d = new Date(iso);
      return isNaN(d) ? '' : d.toLocaleDateString('fr-FR');
    };
    const etatTxt = nomPlan
      ? '<b>Plan actif :</b> ' + ech(nomPlan) + (e.locaux ? ' · ' + e.locaux + ' local(aux)' : '') +
        ' · ' + C().fmt(e.surface, 2) + ' m²' + (e.echelle ? ' · ' + C().fmt(e.echelle, 1) + ' px/m' : '')
      : '<b>Aucun plan actif</b> — chargez un plan dans « Plan & métré » ou générez la démo';
    const chTxt = ch
      ? '<b>Chiffrage par défaut :</b> ' + C().fmt(ch.ht, 2) + ' € HT · ' + ch.ouvrages + ' ouvrages' +
        (ch.indivisibles ? ' · ' + ch.indivisibles + ' indivisible(s) ajouté(s)' : '') +
        ' <span class="lb-date">(' + ech(dateFr(ch.date)) + ')</span>'
      : '<b>Chiffrage par défaut :</b> pas encore lancé';
    return `
      <div class="lb-bandeau" id="lb-bandeau">
        <span class="lb-ic">🔗</span>
        <div class="lb-txt">
          <div class="lb-ligne">${etatTxt}</div>
          <div class="lb-ligne lb-ligne-2">${chTxt}</div>
          <div class="hint">Plan → pièces → agents → chiffrage → documents : tout est lié. Modifier le plan puis relancer recalcule l'ensemble.</div>
        </div>
        <span class="lb-pousse"></span>
        <div class="lb-actions">
          <button class="btn btn-grand btn-petit" data-lb="chiffrer">⚡ Chiffrage par défaut</button>
          <button class="btn btn-petit" data-lb="plan">📐 Plan & métré</button>
          ${nomPlan ? '' : '<button class="btn btn-petit" data-lb="demo">🧪 Démo</button>'}
        </div>
      </div>`;
  }

  function ech(s) {
    return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  function ongletActif() {
    const t = document.querySelector('.tab.actif');
    return t ? t.id.replace(/^tab-/, '') : null;
  }

  function injecterBandeau() {
    const nom = ongletActif();
    if (!nom || nom === 'planmetre') return;              /* l'onglet plan a déjà ses commandes */
    const zone = document.getElementById('tab-' + nom);
    if (!zone) return;
    const html = bandeauHTML();
    const existant = zone.querySelector('#lb-bandeau');
    /* on ne réécrit que si le contenu a changé : sinon l'observateur de DOM
       se déclencherait en boucle sur sa propre écriture */
    if (existant) {
      if (existant.getAttribute('data-sig') === html) return;
      existant.outerHTML = html;
      const maj = zone.querySelector('#lb-bandeau');
      if (maj) maj.setAttribute('data-sig', html);
      return;
    }
    zone.insertAdjacentHTML('afterbegin', html);
    const nouveau = zone.querySelector('#lb-bandeau');
    if (nouveau) nouveau.setAttribute('data-sig', html);
  }

  function majBandeau() { try { injecterBandeau(); } catch (e) { /* DOM pas prêt */ } }

  /* --------------------------------------------------------- interactions */
  function surClic(evt) {
    const b = evt.target.closest ? evt.target.closest('[data-lb]') : null;
    if (!b) return;
    const action = b.getAttribute('data-lb');
    if (action === 'plan') {
      const btn = document.querySelector('.tab-btn[data-tab="planmetre"]');
      if (btn) btn.click();
      return;
    }
    if (action === 'demo') {
      const r = demo();
      if (!r.ok) { toast(r.erreur, true); return; }
      const c = chiffrageParDefaut();
      if (!c.ok) { toast(c.erreur, true); return; }
      toast('Démo chiffrée : ' + C().fmt(c.ht, 2) + ' € HT');
      rafraichir();
      recapChiffrage(c);
      return;
    }
    if (action === 'chiffrer') {
      const r = chiffrageParDefaut();
      if (!r.ok) { toast(r.erreur, true); return; }
      toast('Chiffrage par défaut : ' + C().fmt(r.ht, 2) + ' € HT · ' + r.ouvrages + ' ouvrages');
      rafraichir();
      recapChiffrage(r);
    }
  }

  /* récapitulatif détaillé, quand l'interface du métré est chargée */
  function recapChiffrage(r) {
    try {
      if (App.planMetreUi && App.planMetreUi.apercuChiffrage) App.planMetreUi.apercuChiffrage(r);
    } catch (e) { console.warn('Récapitulatif indisponible', e); }
  }

  function rafraichir() {
    try { if (App.ui && App.ui.majHeader) App.ui.majHeader(); } catch (e) { /* ignoré */ }
    try { if (App.ui && App.ui.rafraichir) App.ui.rafraichir(); } catch (e) { /* ignoré */ }
    majBandeau();
  }

  function toast(msg, erreur) {
    try { App.ui.toast(msg, erreur); } catch (e) { console.log(msg); }
  }

  /* ------------------------------------------------------------- démarrage */
  function init() {
    if (App.ui && App.ui.activerTab) {
      const base = App.ui.activerTab;
      App.ui.activerTab = function () {
        const r = base.apply(App.ui, arguments);
        injecterBandeau();
        return r;
      };
    }
    if (App.onglets && App.onglets.activer) {
      const baseO = App.onglets.activer;
      App.onglets.activer = function () {
        const r = baseO.apply(App.onglets, arguments);
        injecterBandeau();
        return r;
      };
    }
    if (App.pipeline && App.pipeline.lancer) {
      const baseP = App.pipeline.lancer;
      App.pipeline.lancer = function (opts) {
        /* le plan déposé devient le plan actif du projet */
        try {
          const nom = (opts && opts.fichierPlan && opts.fichierPlan.name) || 'Plan de démonstration';
          if (M() && M().definirPlanActif) M().definirPlanActif(nom, 1);
        } catch (e) { /* ignoré */ }
        const res = baseP.apply(App.pipeline, arguments);
        const fin = () => {
          try { completerChiffrage('pipeline'); } catch (e) { /* ignoré */ }
          try { if (App.ui && App.ui.majHeader) App.ui.majHeader(); } catch (e) { /* ignoré */ }
          majBandeau();
        };
        if (res && typeof res.then === 'function') return res.then(r => { fin(); return r; });
        fin();
        return res;
      };
    }
    if (App.core && App.core.on) App.core.on('tout', () => majBandeau());
    document.addEventListener('click', surClic);
    /* filet de sécurité : si un onglet se réaffiche, le bandeau revient */
    const zone = document.getElementById('tabs');
    if (zone && window.MutationObserver) {
      let prevu = false;
      new MutationObserver(() => {
        if (prevu) return;
        prevu = true;
        setTimeout(() => { prevu = false; injecterBandeau(); }, 30);
      }).observe(zone, { childList: true, subtree: true });
    }
    majBandeau();
  }

  document.addEventListener('DOMContentLoaded', init);

  return { chiffrageParDefaut, completerChiffrage, demo, etat, majBandeau, injecterBandeau, bandeauHTML, init };
})();
