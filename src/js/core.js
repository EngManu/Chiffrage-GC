/* ===== js/core.js ===== */
/* ============================================================
   BatiChif v6 — cœur : projet, pièces, ouvrages, métré, chiffrage
   ============================================================ */
window.App = window.App || {};

App.core = (function () {
  'use strict';

  const D = App.DATA;
  const CLE = 'batchif.projet.v6';

  /* ---------------- utilitaires ---------------- */
  function uid() {
    return 'id' + Math.random().toString(36).slice(2, 9) + Date.now().toString(36).slice(-4);
  }
  function num(v, def) {
    const n = parseFloat(v);
    return isFinite(n) ? n : (def == null ? 0 : def);
  }
  function fmt(n, dec) {
    dec = (dec == null) ? 2 : dec;
    if (!isFinite(n)) n = 0;
    return new Intl.NumberFormat('fr-FR', { minimumFractionDigits: dec, maximumFractionDigits: dec }).format(n);
  }
  function fmtPrix(n) { return fmt(n, 2) + ' ' + (projet ? projet.devise : '€'); }
  function round3(n) { return Math.round(n * 1000) / 1000; }
  function ech(n, dec) {
    dec = (dec == null) ? 2 : dec;
    return fmt(n, dec);
  }

  /* ---------------- bus d'événements ---------------- */
  const abonnes = {};
  function on(evt, cb) { (abonnes[evt] = abonnes[evt] || []).push(cb); }
  function emit(evt, data) {
    (abonnes[evt] || []).forEach(cb => { try { cb(data); } catch (e) { console.error(e); } });
  }

  /* ---------------- construction des lots ---------------- */
  function defautLots() {
    const lots = D.LOTS.map(l => ({ id: uid(), code: l.code, nom: l.nom, parent: null, couleur: l.couleur }));
    lots.forEach(l => {
      const def = D.LOTS.find(x => x.code === l.code);
      if (def && def.parent) {
        const p = lots.find(x => x.code === def.parent);
        l.parent = p ? p.id : null;
      }
    });
    return lots;
  }
  function lotParCode(code) {
    const l = projet.lots.find(x => x.code === code);
    return l || null;
  }
  function lotParId(id) {
    return projet.lots.find(x => x.id === id) || null;
  }
  function defautPostes(lots) {
    return D.BPU.map(p => Object.assign({}, p, {
      id: uid(),
      lotId: (lots.find(x => x.code === p.lot) || lots[0]).id,
      actif: true
    }));
  }

  /* ---------------- état du projet ---------------- */
  let projet = null;

  function nouveauProjet() {
    const lots = defautLots();
    return {
      version: 6,
      idProjet: uid(),
      nom: 'Nouveau projet',
      devise: '€',
      tva: 20,
      reglages: { modulation: 1.0, fraisChantier: 8, benefice: 5 },
      lots: lots,
      pieces: [],
      ouvrages: [],
      postes: defautPostes(lots),
      analyse: null,
      images: [],
      descriptif: '',
      cctp: '',
      hypothese: Object.assign({}, D.REGLES),
      questions: [],
      etapes: {},
      planning: { debut: new Date().toISOString().slice(0, 10), pxJour: 26, taches: [] }
    };
  }

  /* ---------------- persistance ---------------- */
  function charger() {
    try {
      const brut = localStorage.getItem(CLE);
      if (brut) {
        const p = JSON.parse(brut);
        if (p.version !== 6) return false;
        projet = Object.assign(nouveauProjet(), p);
        return true;
      }
    } catch (e) { console.warn('Projet illisible', e); }
    return false;
  }
  function sauver() {
    try {
      localStorage.setItem(CLE, JSON.stringify(projet));
      emit('sauvegarde');
    } catch (e) {
      emit('erreur', 'Sauvegarde locale impossible (plan trop lourd ?)');
    }
  }
  function reinitialiser(p) {
    projet = p;
    sauver();
    emit('tout');
  }
  function getProjet() { return projet; }
  function setProjet(p) { projet = p; }

  /* ---------------- métré / chiffrage ---------------- */
  function totalOuvrage(o) {
    return o.lignes.reduce((s, l) => s + (num(l.qte) * num(l.pu)), 0);
  }
  function computeOuvrage(o) { return totalOuvrage(o); }

  function ouvragesDuLot(lotId) {
    return projet.ouvrages.filter(o => o.lotId === lotId);
  }
  function totalLot(lotId) {
    return ouvragesDuLot(lotId).reduce((s, o) => s + totalOuvrage(o), 0);
  }
  function devisParLot() {
    const racines = projet.lots.filter(l => !l.parent);
    return racines.map(l => ({
      lot: l,
      ouvrages: ouvragesDuLot(l.id),
      sous: projet.lots.filter(x => x.parent === l.id).map(s => ({
        lot: s, ouvrages: ouvragesDuLot(s.id), total: totalLot(s.id)
      })),
      total: totalLot(l.id) + projet.lots.filter(x => x.parent === l.id).reduce((a, s) => a + totalLot(s.id), 0)
    }));
  }
  /* Totaux d'un projet quelconque (utilisé aussi pour l'historique et le portefeuille) */
  function totauxDe(p) {
    p = p || projet;
    const brut = (p.ouvrages || []).reduce((s, o) => s + totalOuvrage(o), 0);
    const mod = num(p.reglages && p.reglages.modulation, 1);
    const deb = brut * mod;
    const frais = deb * num(p.reglages && p.reglages.fraisChantier, 0) / 100;
    const benef = (deb + frais) * num(p.reglages && p.reglages.benefice, 0) / 100;
    const ht = deb + frais + benef;
    const tva = ht * num(p.tva, 0) / 100;
    return { brut, mod, deb, frais, benef, ht, tva, ttc: ht + tva };
  }
  function totaux() { return totauxDe(projet); }

  /* ---------------- modification du métré / du chiffrage ---------------- */
  function trouverOuvrage(id) {
    return projet.ouvrages.find(o => o.id === id) || null;
  }
  function modifierLigne(ouvrageId, ligneId, champ, valeur) {
    const o = trouverOuvrage(ouvrageId);
    if (!o) return false;
    const l = o.lignes.find(x => x.id === ligneId);
    if (!l) return false;
    if (champ !== 'qte' && champ !== 'pu') return false;
    l[champ] = num(valeur);
    l.total = round3(l.qte * l.pu);
    sauver();
    emit('tout');
    return true;
  }
  function modifierQuantitePiece(pieceId, surface) {
    const x = projet.pieces.find(p => p.id === pieceId);
    if (!x) return false;
    x.surface = num(surface);
    sauver();
    emit('tout');
    return true;
  }

  /* ---------------- pièces ---------------- */
  function surfaceTotale(type) {
    return projet.pieces.reduce((s, p) => s + (type && p.type !== type ? 0 : num(p.surface)), 0);
  }
  function nbPieces(type) {
    return projet.pieces.filter(p => !type || p.type === type).length;
  }
  function viderPieces() { projet.pieces = []; }
  function viderOuvrages() { projet.ouvrages = []; }

  /* ---------------- planning ---------------- */
  function majPlanning() {
    const taches = [];
    devisParLot().forEach(n => {
      n.ouvrages.forEach(o => {
        const duree = o.duree || 1;
        taches.push({ id: o.id, nom: o.designation, lot: n.lot, phase: n.lot.id, debut: 0, duree: Math.max(1, Math.round(duree)) });
      });
      n.sous.forEach(s => s.ouvrages.forEach(o => {
        taches.push({ id: o.id, nom: o.designation, lot: s.lot, phase: s.lot.id, debut: 0, duree: Math.max(1, Math.round(o.duree || 1)) });
      }));
    });
    projet.planning.taches = taches;
  }

  /* ---------------- export Excel / CSV ---------------- */
  function lignesCSV() {
    const L = [];
    devisParLot().forEach(n => {
      n.ouvrages.forEach(o => o.lignes.forEach(l => L.push([n.lot.code, o.designation, l.designation, l.unite, l.qte, l.pu, l.total])));
      n.sous.forEach(s => s.ouvrages.forEach(o => o.lignes.forEach(l => L.push([s.lot.code, o.designation, l.designation, l.unite, l.qte, l.pu, l.total]))));
    });
    return L;
  }

  /* ---------------- téléchargement robuste ---------------- */
  function telecharger(nom, contenu, type, sansBom) {
    const t = type || 'text/plain;charset=utf-8';
    const source = (contenu instanceof Blob) ? contenu : ((sansBom ? '' : '﻿') + contenu);
    let url;
    try {
      const blob = (source instanceof Blob) ? source : new Blob([source], { type: t });
      url = (window.URL && URL.createObjectURL) ? URL.createObjectURL(blob)
        : ('data:' + t + ',' + encodeURIComponent(source));
    } catch (e) {
      url = 'data:' + t + ',' + encodeURIComponent(source);
    }
    const a = document.createElement('a');
    a.href = url;
    a.download = nom;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => { try { URL.revokeObjectURL && URL.revokeObjectURL(url); } catch (e) {} }, 5000);
    return true;
  }

  return {
    uid, num, fmt, fmtPrix, round3, ech, telecharger,
    on, emit,
    getProjet, setProjet, nouveauProjet, reinitialiser, charger, sauver,
    defautLots, lotParCode, lotParId, devisParLot, ouvragesDuLot, totalLot,
    totalOuvrage, computeOuvrage, totaux, totauxDe, lignesCSV, majPlanning,
    surfaceTotale, nbPieces, viderPieces, viderOuvrages,
    trouverOuvrage, modifierLigne, modifierQuantitePiece
  };
})();
