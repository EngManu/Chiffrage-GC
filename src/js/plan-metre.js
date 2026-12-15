/* ===== js/plan-metre.js =======================================================
   BatiChif — plan & métré : modèle, géométrie, quantités, note

   Ce module porte la partie « calcul » de l'éditeur de plan :
     • état persisté dans le projet (projet.planMetre) ;
     • géométrie : aire d'un polygone, périmètre, linéaires ;
     • quantités par local : sol, murs développés, plafond, plinthes,
       ouvertures déduites, utilités (prises, points d'eau, VMC, chauffage) ;
     • postes de chiffrage avec P.U validés par défaut ;
     • note de caractéristiques (HTML pour impression, Markdown, CSV).

   Les coordonnées sont exprimées en pixels du plan (espace « plan ») ; la
   conversion en mètres utilise l'échelle pxM (pixels par mètre) issue du
   calibrage ou saisie directement.
   ============================================================================ */
window.App = window.App || {};

App.planMetre = (function () {
  'use strict';

  const C = () => App.core;
  const num = (v, d) => { const n = parseFloat(v); return isFinite(n) ? n : (d == null ? 0 : d); };
  const r3 = (n) => Math.round(n * 1000) / 1000;
  const ech = (s) => String(s == null ? '' : s)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

  let minuteur = null;
  function sauver() {
    clearTimeout(minuteur);
    minuteur = setTimeout(() => { try { C().sauver(); } catch (e) { /* stockage plein */ } }, 250);
  }

  /* ---------------- types de locaux ----------------
     Chaque type porte ses hypothèses par défaut : revêtement de sol, de mur,
     plinthes, et les « utilités » attendues (équipements à chiffrer). Ce sont
     des valeurs de métier, modifiables local par local. */
  const TYPES = {
    sejour:       { libelle: 'Séjour',              sol: 'carrelage', mur: 'peinture', plinthe: true,  uit: { prises: 6, lumieres: 3, eau: 0, evac: 0, vmc: 0 }, wm2: 60 },
    chambre:      { libelle: 'Chambre',             sol: 'souple',    mur: 'peinture', plinthe: true,  uit: { prises: 4, lumieres: 2, eau: 0, evac: 0, vmc: 0 }, wm2: 50 },
    cuisine:      { libelle: 'Cuisine',             sol: 'carrelage', mur: 'faience',  plinthe: true,  uit: { prises: 8, lumieres: 3, eau: 2, evac: 2, vmc: 1 }, wm2: 55 },
    sdb:          { libelle: 'Salle de bain',       sol: 'carrelage', mur: 'faience',  plinthe: true,  uit: { prises: 2, lumieres: 2, eau: 3, evac: 2, vmc: 1 }, wm2: 70 },
    wc:           { libelle: 'WC',                  sol: 'carrelage', mur: 'faience',  plinthe: true,  uit: { prises: 1, lumieres: 1, eau: 1, evac: 1, vmc: 1 }, wm2: 30 },
    bureau:       { libelle: 'Bureau',              sol: 'souple',    mur: 'peinture', plinthe: true,  uit: { prises: 5, lumieres: 2, eau: 0, evac: 0, vmc: 0 }, wm2: 55 },
    circulation:  { libelle: 'Circulation',         sol: 'souple',    mur: 'peinture', plinthe: true,  uit: { prises: 2, lumieres: 2, eau: 0, evac: 0, vmc: 0 }, wm2: 40 },
    entree:       { libelle: 'Entrée',              sol: 'carrelage', mur: 'peinture', plinthe: true,  uit: { prises: 2, lumieres: 1, eau: 0, evac: 0, vmc: 0 }, wm2: 45 },
    technique:    { libelle: 'Local technique',     sol: 'beton',     mur: 'enduit',   plinthe: false, uit: { prises: 2, lumieres: 1, eau: 1, evac: 1, vmc: 1 }, wm2: 40 },
    buanderie:    { libelle: 'Buanderie',           sol: 'carrelage', mur: 'peinture', plinthe: true,  uit: { prises: 3, lumieres: 1, eau: 2, evac: 2, vmc: 1 }, wm2: 50 },
    garage:       { libelle: 'Garage',              sol: 'beton',     mur: 'enduit',   plinthe: false, uit: { prises: 2, lumieres: 1, eau: 1, evac: 1, vmc: 0 }, wm2: 30 },
    terrasse:     { libelle: 'Terrasse / extérieur',sol: 'beton',     mur: 'aucun',    plinthe: false, uit: { prises: 1, lumieres: 1, eau: 0, evac: 0, vmc: 0 }, wm2: 0 },
    autre:        { libelle: 'Autre local',         sol: 'souple',    mur: 'peinture', plinthe: true,  uit: { prises: 2, lumieres: 1, eau: 0, evac: 0, vmc: 0 }, wm2: 50 }
  };

  const SOLS = [
    { code: 'carrelage', libelle: 'Carrelage',          ref: 'CAR01' },
    { code: 'souple',    libelle: 'Sol souple (PVC)',   ref: 'REV01' },
    { code: 'parquet',   libelle: 'Parquet',            ref: 'SOL03' },
    { code: 'beton',     libelle: 'Béton / brut',       ref: '' },
    { code: 'aucun',     libelle: 'Sans revêtement',    ref: '' }
  ];

  const MURS = [
    { code: 'peinture', libelle: 'Peinture',            ref: 'PEI01' },
    { code: 'faience',  libelle: 'Faïence',             ref: 'CAR02' },
    { code: 'enduit',   libelle: 'Enduit / brut',       ref: 'END02' },
    { code: 'aucun',    libelle: 'Sans finition',       ref: '' }
  ];

  /* ---------------- postes et P.U validés par défaut ----------------
     `ref` renvoie au BPU de la plateforme quand le poste y existe ; sinon le
     poste est un complément au même format. `valide` = P.U accepté tel quel. */
  const POSTES = [
    { ref: 'CAR01', designation: 'Carrelage sol (fourniture + pose)',        unite: 'm²', lot: '07',   pu: 55,   famille: 'sol',      source: 'BPU' },
    { ref: 'REV01', designation: 'Revêtement de sol souple',                 unite: 'm²', lot: '07',   pu: 32,   famille: 'sol',      source: 'BPU' },
    { ref: 'SOL03', designation: 'Parquet (fourniture + pose)',              unite: 'm²', lot: '07',   pu: 65,   famille: 'sol',      source: 'complément' },
    { ref: 'PEI01', designation: 'Peinture murs',                            unite: 'm²', lot: '07',   pu: 14,   famille: 'mur',      source: 'BPU' },
    { ref: 'PEI02', designation: 'Peinture plafonds',                        unite: 'm²', lot: '07',   pu: 12,   famille: 'plafond',  source: 'BPU' },
    { ref: 'CAR02', designation: 'Faïence / carrelage mural',                unite: 'm²', lot: '07',   pu: 60,   famille: 'mur',      source: 'complément' },
    { ref: 'END02', designation: 'Enduit intérieur (plâtre)',                unite: 'm²', lot: '07',   pu: 22,   famille: 'mur',      source: 'BPU' },
    { ref: 'PLI01', designation: 'Plinthes (fourniture + pose)',             unite: 'ml', lot: '07',   pu: 9.5,  famille: 'plinthe',  source: 'complément' },
    { ref: 'CLO01', designation: 'Cloison distributive',                     unite: 'm²', lot: '03.1', pu: 75,   famille: 'cloison',  source: 'complément' },
    { ref: 'MEN02', designation: 'Portes intérieures',                       unite: 'u',  lot: '05',   pu: 380,  famille: 'porte',    source: 'BPU' },
    { ref: 'MEN01', designation: 'Fenêtres / baies extérieures',             unite: 'u',  lot: '05',   pu: 720,  famille: 'fenetre',  source: 'BPU' },
    { ref: 'ELC03', designation: 'Prise électrique (fourniture + pose)',     unite: 'u',  lot: '06',   pu: 65,   famille: 'prise',    source: 'BPU' },
    { ref: 'ELC04', designation: 'Point lumineux / commande',                unite: 'u',  lot: '06',   pu: 28,   famille: 'lumiere',  source: 'BPU' },
    { ref: 'PLB02', designation: 'Point d\'eau (appareil sanitaire)',        unite: 'u',  lot: '06',   pu: 320,  famille: 'eau',      source: 'BPU' },
    { ref: 'PLB03', designation: 'Évacuation EU / EP (réseau intérieur)',    unite: 'ml', lot: '06',   pu: 38,   famille: 'evac',     source: 'BPU' },
    { ref: 'CVC02', designation: 'VMC / extraction (installation)',          unite: 'u',  lot: '06',   pu: 450,  famille: 'vmc',      source: 'BPU' },
    { ref: 'CHA01', designation: 'Chauffage — puissance installée',          unite: 'kW', lot: '06',   pu: 900,  famille: 'chauffage',source: 'complément' },
    { ref: 'CVC04', designation: 'Gaine technique / réseau',                 unite: 'ml', lot: '06',   pu: 12,   famille: 'reseau',   source: 'BPU' },
    { ref: 'PTS01', designation: 'Point singulier (poteau, regard, gaine)',   unite: 'u',  lot: '03.1', pu: 120,  famille: 'point',    source: 'complément' }
  ];

  const FAMILLES_LIB = {
    sol: 'Revêtement de sol', mur: 'Revêtement mural', plafond: 'Plafond',
    plinthe: 'Plinthes', cloison: 'Cloisons', porte: 'Portes intérieures',
    fenetre: 'Menuiseries extérieures', prise: 'Prises', lumiere: 'Éclairage',
    eau: 'Points d\'eau', evac: 'Évacuations', vmc: 'Ventilation',
    chauffage: 'Chauffage', reseau: 'Réseaux', point: 'Points singuliers'
  };

  /* ---------------- état ---------------- */
  function defaut() {
    return {
      version: 1,
      actif: false,
      dce: {
        affaire: '', reference: '', indice: 'A', date: new Date().toISOString().slice(0, 10),
        lot: 'TCE', maitreOuvrage: '', maitreOeuvre: '', entreprise: '',
        notes: ''
      },
      echelle: { pxM: 0, cote: 2.00, p1: null, p2: null, methode: 'calibrage' },
      hyp: {
        hsp: 2.50, hPlinthe: 0.10, hauteurPorte: 2.04, largeurPorte: 0.90,
        largeurFenetre: 1.20, hauteurFenetre: 1.25, largeurBaie: 2.40, hauteurBaie: 2.15,
        seuilBaie: 1.00, hFaience: 2.00, pertes: 0.05, marge: 0.02, tva: 20, decimals: 2
      },
      pages: [],
      pageCourante: 0,
      etages: [],
      locaux: [],
      lineaires: [],
      points: [],
      pu: {},
      journal: []
    };
  }

  function etat() {
    const p = C() && C().getProjet();
    if (!p) return defaut();
    if (!p.planMetre || p.planMetre.version !== 1) {
      p.planMetre = defaut();
      if (p.tva) p.planMetre.hyp.tva = num(p.tva, 20);
    }
    return p.planMetre;
  }
  function remplacer(nouveau) {
    const p = C().getProjet();
    if (!p) return false;
    p.planMetre = nouveau;
    sauver();
    return true;
  }
  function journaliser(action) {
    const e = etat();
    e.journal.push({ date: new Date().toISOString(), action: action });
    if (e.journal.length > 200) e.journal.shift();
  }

  /* ---------------- étages ---------------- */
  function etages() { return etat().etages; }
  function etage(id) { return etat().etages.find(x => x.id === id) || null; }
  function ajouterEtage(nom, niveau) {
    const e = etat();
    const n = e.etages.length;
    const et = {
      id: 'et' + Math.random().toString(36).slice(2, 9),
      nom: nom || (n === 0 ? 'Rez-de-chaussée' : 'Étage ' + n),
      niveau: (niveau == null) ? n : niveau,
      page: e.pageCourante
    };
    e.etages.push(et);
    journaliser('Étage ajouté : ' + et.nom);
    sauver();
    return et;
  }
  function majEtage(id, champs) {
    const et = etage(id);
    if (!et) return false;
    Object.assign(et, champs || {});
    sauver();
    return true;
  }
  function supprimerEtage(id) {
    const e = etat();
    e.etages = e.etages.filter(x => x.id !== id);
    e.locaux = e.locaux.filter(x => x.etageId !== id);
    e.lineaires = e.lineaires.filter(x => x.etageId !== id);
    e.points = e.points.filter(x => x.etageId !== id);
    journaliser('Étage supprimé');
    sauver();
    return true;
  }

  /* ---------------- géométrie ---------------- */
  function dist(a, b) { return Math.hypot(b[0] - a[0], b[1] - a[1]); }

  function aire(points) {
    if (!points || points.length < 3) return 0;
    let s = 0;
    for (let i = 0; i < points.length; i++) {
      const a = points[i], b = points[(i + 1) % points.length];
      s += a[0] * b[1] - b[0] * a[1];
    }
    return Math.abs(s) / 2;
  }

  function perimetre(points, ferme) {
    if (!points || points.length < 2) return 0;
    let s = 0;
    for (let i = 0; i < points.length - 1; i++) s += dist(points[i], points[i + 1]);
    if (ferme !== false && points.length > 2) s += dist(points[points.length - 1], points[0]);
    return s;
  }

  /* pixels → mètres */
  function pxM() { return num(etat().echelle.pxM, 0); }
  function enMetres(px) { const k = pxM(); return k > 0 ? px / k : 0; }
  function enM2(px2) { const k = pxM(); return k > 0 ? px2 / (k * k) : 0; }

  function calibrer(p1, p2, coteMetres) {
    const e = etat();
    const d = dist(p1, p2);
    if (d <= 0 || num(coteMetres) <= 0) return false;
    e.echelle.p1 = p1.slice();
    e.echelle.p2 = p2.slice();
    e.echelle.cote = num(coteMetres);
    e.echelle.pxM = d / num(coteMetres);
    e.echelle.methode = 'calibrage';
    journaliser('Échelle calibrée : ' + r3(e.echelle.pxM) + ' px/m');
    sauver();
    return true;
  }
  function echelleDirecte(pxParMetre) {
    const e = etat();
    const v = num(pxParMetre, 0);
    if (v <= 0) return false;
    e.echelle.pxM = v;
    e.echelle.methode = 'directe';
    e.echelle.p1 = null;
    e.echelle.p2 = null;
    journaliser('Échelle saisie : ' + r3(v) + ' px/m');
    sauver();
    return true;
  }

  /* ---------------- locaux ---------------- */
  function locaux(etageId) {
    const l = etat().locaux;
    return etageId ? l.filter(x => x.etageId === etageId) : l;
  }
  function local(id) { return etat().locaux.find(x => x.id === id) || null; }

  function nouveauLocal(etageId, points, nom) {
    const e = etat();
    const type = 'sejour';
    const t = TYPES[type];
    const n = e.locaux.length + 1;
    const l = {
      id: 'lc' + Math.random().toString(36).slice(2, 9),
      etageId: etageId || (e.etages[0] ? e.etages[0].id : null),
      page: e.pageCourante,
      nom: nom || ('Local ' + n),
      type: type,
      points: (points || []).map(p => [num(p[0]), num(p[1])]),
      hsp: num(e.hyp.hsp, 2.5),
      sol: t.sol,
      mur: t.mur,
      plinthe: t.plinthe,
      ouvertures: { portes: 1, fenetres: 1, baies: 0 },
      uit: Object.assign({}, t.uit),
      wm2: num(t.wm2, 50),
      note: ''
    };
    e.locaux.push(l);
    journaliser('Local ajouté : ' + l.nom);
    sauver();
    return l;
  }

  function majLocal(id, champs) {
    const l = local(id);
    if (!l) return false;
    Object.assign(l, champs || {});
    if (champs && champs.ouvertures) l.ouvertures = Object.assign({ portes: 0, fenetres: 0, baies: 0 }, champs.ouvertures);
    if (champs && champs.uit) l.uit = Object.assign({ prises: 0, lumieres: 0, eau: 0, evac: 0, vmc: 0 }, champs.uit);
    sauver();
    return true;
  }

  function changerType(id, type) {
    const l = local(id);
    const t = TYPES[type];
    if (!l || !t) return false;
    l.type = type;
    l.sol = t.sol;
    l.mur = t.mur;
    l.plinthe = t.plinthe;
    l.uit = Object.assign({}, t.uit);
    l.wm2 = num(t.wm2, 50);
    sauver();
    return true;
  }

  function dupliquerLocal(id) {
    const l = local(id);
    if (!l) return null;
    const copie = JSON.parse(JSON.stringify(l));
    copie.id = 'lc' + Math.random().toString(36).slice(2, 9);
    copie.nom = l.nom + ' (copie)';
    /* décalage de 20 px pour rester visible */
    copie.points = l.points.map(p => [p[0] + 20, p[1] + 20]);
    etat().locaux.push(copie);
    journaliser('Local dupliqué : ' + l.nom);
    sauver();
    return copie;
  }

  function supprimerLocal(id) {
    const e = etat();
    const l = local(id);
    e.locaux = e.locaux.filter(x => x.id !== id);
    if (l) journaliser('Local supprimé : ' + l.nom);
    sauver();
    return true;
  }

  /* ---------------- linéaires et points ---------------- */
  function ajouterLineaire(etageId, a, b, type, nom) {
    const e = etat();
    const li = {
      id: 'li' + Math.random().toString(36).slice(2, 9),
      etageId: etageId || (e.etages[0] ? e.etages[0].id : null),
      page: e.pageCourante,
      nom: nom || 'Linéaire',
      type: type || 'cloison',
      a: [num(a[0]), num(a[1])],
      b: [num(b[0]), num(b[1])],
      hauteur: num(e.hyp.hsp, 2.5),
      epaisseur: 0.10
    };
    e.lineaires.push(li);
    journaliser('Linéaire ajouté');
    sauver();
    return li;
  }
  function majLineaire(id, champs) {
    const li = etat().lineaires.find(x => x.id === id);
    if (!li) return false;
    Object.assign(li, champs || {});
    sauver();
    return true;
  }
  function supprimerLineaire(id) {
    const e = etat();
    e.lineaires = e.lineaires.filter(x => x.id !== id);
    sauver();
    return true;
  }
  function ajouterPoint(etageId, p, type, nom) {
    const e = etat();
    const pt = {
      id: 'pt' + Math.random().toString(36).slice(2, 9),
      etageId: etageId || (e.etages[0] ? e.etages[0].id : null),
      page: e.pageCourante,
      nom: nom || 'Point singulier',
      type: type || 'poteau',
      p: [num(p[0]), num(p[1])],
      quantite: 1
    };
    e.points.push(pt);
    journaliser('Point ajouté');
    sauver();
    return pt;
  }
  function majPoint(id, champs) {
    const pt = etat().points.find(x => x.id === id);
    if (!pt) return false;
    Object.assign(pt, champs || {});
    sauver();
    return true;
  }
  function supprimerPoint(id) {
    const e = etat();
    e.points = e.points.filter(x => x.id !== id);
    sauver();
    return true;
  }

  /* ---------------- quantités d'un local ---------------- */
  function quantites(l) {
    const h = etat().hyp;
    const airePx = aire(l.points);
    const surf = enM2(airePx);
    const per = enMetres(perimetre(l.points, true));
    const o = Object.assign({ portes: 0, fenetres: 0, baies: 0 }, l.ouvertures || {});
    /* surfaces déduites : une ouverture n'est déduite que si elle dépasse le seuil */
    const ded = (nb, larg, haut) => {
      const s = num(larg) * num(haut);
      return s >= num(h.seuilBaie, 1) ? nb * s : 0;
    };
    const dedPortes = ded(num(o.portes), h.largeurPorte, h.hauteurPorte);
    const dedFenetres = ded(num(o.fenetres), h.largeurFenetre, h.hauteurFenetre);
    const dedBaies = ded(num(o.baies), h.largeurBaie, h.hauteurBaie);
    const dedTotal = dedPortes + dedFenetres + dedBaies;
    const hsp = num(l.hsp, h.hsp);
    const mursBruts = per * hsp;
    const murs = Math.max(0, mursBruts - dedTotal);
    const plinthesBrutes = per;
    const plinthes = Math.max(0, plinthesBrutes - num(o.portes) * num(h.largeurPorte) - num(o.baies) * num(h.largeurBaie));
    const u = Object.assign({ prises: 0, lumieres: 0, eau: 0, evac: 0, vmc: 0 }, l.uit || {});
    return {
      airePx: r3(airePx),
      surface: r3(surf),
      perimetre: r3(per),
      hsp: r3(hsp),
      mursBruts: r3(mursBruts),
      deduit: r3(dedTotal),
      murs: r3(murs),
      plafond: r3(surf),
      plinthes: r3(plinthes),
      ouvertures: { portes: num(o.portes), fenetres: num(o.fenetres), baies: num(o.baies) },
      surfacesDeduites: { portes: r3(dedPortes), fenetres: r3(dedFenetres), baies: r3(dedBaies) },
      uit: u,
      chauffageKW: r3(surf * num(l.wm2, 50) / 1000),
      evacML: r3(num(u.eau) * 1.5 + num(u.evac) * 1.0)
    };
  }

  function quantitesToutes() {
    return locaux().map(l => ({ local: l, q: quantites(l) }));
  }

  function totauxGlobaux() {
    const t = {
      surface: 0, murs: 0, plafond: 0, plinthes: 0, perimetre: 0,
      portes: 0, fenetres: 0, baies: 0,
      prises: 0, lumieres: 0, eau: 0, evac: 0, vmc: 0, chauffageKW: 0, evacML: 0,
      nbLocaux: 0
    };
    quantitesToutes().forEach(x => {
      const q = x.q;
      t.surface += q.surface; t.murs += q.murs; t.plafond += q.plafond;
      t.plinthes += q.plinthes; t.perimetre += q.perimetre;
      t.portes += q.ouvertures.portes; t.fenetres += q.ouvertures.fenetres; t.baies += q.ouvertures.baies;
      t.prises += num(q.uit.prises); t.lumieres += num(q.uit.lumieres); t.eau += num(q.uit.eau);
      t.evac += num(q.uit.evac); t.vmc += num(q.uit.vmc);
      t.chauffageKW += q.chauffageKW; t.evacML += q.evacML;
      t.nbLocaux++;
    });
    Object.keys(t).forEach(k => { t[k] = r3(t[k]); });
    return t;
  }

  /* ---------------- postes de chiffrage ---------------- */
  function puDe(ref) {
    const e = etat();
    const perso = e.pu[ref];
    if (perso && isFinite(perso.pu)) return perso;
    const def = POSTES.find(p => p.ref === ref) || { pu: 0, valide: true, source: '' };
    return { pu: num(def.pu), valide: def.valide !== false, source: def.source || '' };
  }

  function postes() {
    const e = etat();
    const h = e.hyp;
    const pertes = 1 + num(h.pertes, 0.05);
    const L = [];
    const add = (ref, qte, precision) => {
      if (!(qte > 0)) return;
      const def = POSTES.find(p => p.ref === ref);
      if (!def) return;
      const pu = puDe(ref);
      L.push({
        ref: ref,
        designation: def.designation,
        unite: def.unite,
        lot: def.lot,
        famille: def.famille,
        detail: precision || '',
        qte: r3(qte),
        pu: num(pu.pu),
        valide: pu.valide !== false,
        source: pu.source || def.source,
        total: r3(qte * num(pu.pu))
      });
    };

    const qs = quantitesToutes();
    const somme = (filtre) => qs.reduce((s, x) => s + (filtre(x.local, x.q) ? x.q.surface : 0), 0);

    /* quantités de finition : mêmes règles que les indivisibles (faïence limitée
       à sa hauteur, pertes comprises) pour que le tableau et le chiffrage concordent */
    const F = surfacesParFinition();
    add('CAR01', F.carrelage, 'sols carrelés + ' + Math.round(num(h.pertes, 0.05) * 100) + ' % de pertes');
    add('REV01', F.souple, 'sols souples + pertes');
    add('SOL03', F.parquet, 'parquets + pertes');
    add('PEI01', F.peinture, 'murs nets déduction faite des baies');
    add('CAR02', F.faience, 'faïence jusqu\'à ' + C().fmt(num(h.hFaience, 2), 2) + ' m de haut');
    add('END02', F.enduit, 'enduit sur murs nets');
    add('PEI02', qs.reduce((s, x) => s + x.q.plafond, 0), 'plafonds');
    add('PLI01', qs.reduce((s, x) => s + (x.local.plinthe ? x.q.plinthes : 0), 0), 'linéaire de plinthes, portes déduites');

    /* cloisons : linéaires saisis, développé = longueur × hauteur */
    const cloison = e.lineaires.filter(x => x.type === 'cloison')
      .reduce((s, x) => s + enMetres(dist(x.a, x.b)) * num(x.hauteur, h.hsp), 0);
    add('CLO01', cloison, 'linéaires de cloison × hauteur');

    const sommeOuv = (champ) => qs.reduce((s, x) => s + num(x.q.ouvertures[champ]), 0);
    add('MEN02', sommeOuv('portes'), 'portes intérieures comptées sur le plan');
    add('MEN01', sommeOuv('fenetres') + sommeOuv('baies'), 'fenêtres et baies extérieures');

    const sommeUit = (champ) => qs.reduce((s, x) => s + num(x.q.uit[champ]), 0);
    add('ELC03', sommeUit('prises'), 'prises des locaux');
    add('ELC04', sommeUit('lumieres'), 'points lumineux et commandes');
    add('PLB02', sommeUit('eau'), 'points d\'eau');
    add('PLB03', qs.reduce((s, x) => s + x.q.evacML, 0), 'évacuations estimées (1,5 ml/point d\'eau)');
    add('CVC02', sommeUit('vmc') > 0 ? 1 : 0, 'installation (bouches : ' + sommeUit('vmc') + ')');
    add('CHA01', qs.reduce((s, x) => s + x.q.chauffageKW, 0), 'puissance estimée par usage');
    add('CVC04', e.lineaires.filter(x => x.type === 'reseau').reduce((s, x) => s + enMetres(dist(x.a, x.b)), 0), 'réseaux et gaines');
    add('PTS01', e.points.reduce((s, x) => s + num(x.quantite, 1), 0), 'points singuliers relevés');

    return L;
  }

  function totauxPostes() {
    const P = postes();
    const ht = P.reduce((s, x) => s + x.total, 0);
    const nonValides = P.filter(x => !x.valide).length;
    const tva = etat().hyp.tva;
    return {
      postes: P, ht: r3(ht), tvaTaux: num(tva, 20),
      tva: r3(ht * num(tva, 20) / 100),
      ttc: r3(ht * (1 + num(tva, 20) / 100)),
      nonValides: nonValides
    };
  }

  function majPU(ref, valeur) {
    const e = etat();
    const v = num(valeur, -1);
    if (v < 0) return false;
    e.pu[ref] = { pu: v, valide: false, source: 'manuel' };
    sauver();
    return true;
  }
  function validerPU(ref, valide) {
    const e = etat();
    const def = POSTES.find(p => p.ref === ref);
    if (!e.pu[ref]) e.pu[ref] = { pu: def ? def.pu : 0, valide: true, source: def ? def.source : '' };
    e.pu[ref].valide = (valide == null) ? true : !!valide;
    sauver();
    return true;
  }
  function validerTout() {
    postes().forEach(p => validerPU(p.ref, true));
    return true;
  }
  function reinitialiserPU() {
    etat().pu = {};
    sauver();
    return true;
  }

  /* ---------------- alertes ---------------- */
  function alertes() {
    const e = etat();
    const A = [];
    if (!(pxM() > 0)) A.push({ gravite: 'bloquant', texte: 'Échelle non définie : les surfaces ne peuvent pas être calculées. Calibrez le plan (deux points + une cote) ou saisissez les pixels par mètre.' });
    if (!e.etages.length) A.push({ gravite: 'majeur', texte: 'Aucun étage créé : ajoutez un niveau avant de dessiner les locaux.' });
    if (!e.locaux.length) A.push({ gravite: 'majeur', texte: 'Aucun local dessiné sur le plan.' });
    e.locaux.forEach(l => {
      const q = quantites(l);
      if (!String(l.nom || '').trim()) A.push({ gravite: 'mineur', texte: 'Local sans nom (id ' + l.id + ').' });
      if (q.surface <= 0) A.push({ gravite: 'majeur', texte: 'Surface nulle pour « ' + l.nom + ' » : polygone non fermé ou dégénéré.' });
      if (q.surface > 400) A.push({ gravite: 'mineur', texte: 'Surface inhabituelle (' + q.surface + ' m²) pour « ' + l.nom + ' ».' });
    });
    if (e.locaux.length && !e.points.length && !e.lineaires.length) {
      A.push({ gravite: 'info', texte: 'Aucun linéaire ni point singulier relevé : cloisons, réseaux et poteaux ne sont pas chiffrés.' });
    }
    const np = postes().filter(p => !p.valide).length;
    if (np) A.push({ gravite: 'majeur', texte: np + ' prix unitaire(s) non validé(s) : à contrôler avant diffusion.' });
    if (!e.dce.affaire && !e.dce.reference) A.push({ gravite: 'mineur', texte: 'Référence d\'affaire non renseignée dans les paramètres du plan.' });
    return A;
  }

  /* ---------------- note de caractéristiques ---------------- */
  function note() {
    const e = etat();
    const T = totauxGlobaux();
    const TP = totauxPostes();
    const d = e.dce;
    const dateFr = (iso) => {
      if (!iso) return '';
      const p = String(iso).split('-');
      return p.length === 3 ? p[2] + '/' + p[1] + '/' + p[0] : iso;
    };
    const nl = (n) => {
      const v = num(n, 0);
      return new Intl.NumberFormat('fr-FR', { minimumFractionDigits: num(e.hyp.decimals, 2), maximumFractionDigits: num(e.hyp.decimals, 2) }).format(v);
    };
    const n0 = (n) => new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 0 }).format(num(n, 0));

    const L = [];
    L.push('<div class="doc-entete">');
    L.push('<div><div class="doc-logo">BatiChif</div>');
    L.push('<div class="doc-mini">Métré sur plan — note de caractéristiques</div>');
    L.push('<div class="doc-mini">Affaire : ' + ech(d.affaire || '—') + (d.reference ? ' · réf. ' + ech(d.reference) : '') + '</div>');
    L.push('<div class="doc-mini">Indice ' + ech(d.indice || 'A') + ' · ' + ech(dateFr(d.date)) + '</div></div>');
    L.push('<div><div class="doc-titre">Note de caractéristiques</div>');
    L.push('<div class="doc-soustitre">' + n0(T.nbLocaux) + ' locaux · ' + n0(e.etages.length) + ' niveau(x) · ' + nl(T.surface) + ' m²</div>');
    L.push('<div class="doc-soustitre">Lot : ' + ech(d.lot || 'TCE') + '</div></div></div>');

    L.push('<div class="doc-sec">1. Cadre de l\'étude</div>');
    L.push('<table class="doc-tab">');
    L.push('<tr><th>Maître d\'ouvrage</th><td>' + ech(d.maitreOuvrage || '—') + '</td><th>Maître d\'œuvre</th><td>' + ech(d.maitreOeuvre || '—') + '</td></tr>');
    L.push('<tr><th>Entreprise</th><td>' + ech(d.entreprise || '—') + '</td><th>Indice du plan</th><td>' + ech(d.indice || 'A') + '</td></tr>');
    L.push('<tr><th>Échelle appliquée</th><td>' + (pxM() > 0 ? nl(pxM()) + ' px/m' : 'non définie') +
      ' (' + (e.echelle.methode === 'calibrage' ? 'calibrage sur cote de ' + nl(e.echelle.cote) + ' m' : 'saisie directe') + ')</td>' +
      '<th>Hauteur sous plafond</th><td>' + nl(e.hyp.hsp) + ' m (défaut)</td></tr>');
    L.push('</table>');

    L.push('<div class="doc-sec">2. Caractéristiques par niveau et par local</div>');
    e.etages.forEach(et => {
      const ls = locaux(et.id);
      if (!ls.length) return;
      L.push('<div class="doc-ouvrage"><div class="doc-ouvrage-t">' + ech(et.nom) + ' <span>' + nl(ls.reduce((s, l) => s + quantites(l).surface, 0)) + ' m²</span></div></div>');
      L.push('<table class="doc-tab"><tr><th>Local</th><th>Usage</th><th>Sol (m²)</th><th>Périmètre (ml)</th>' +
        '<th>HSP (m)</th><th>Murs nets (m²)</th><th>Plafond (m²)</th><th>Plinthes (ml)</th>' +
        '<th>Portes</th><th>Fen.</th><th>Baies</th><th>Finitions</th></tr>');
      ls.forEach(l => {
        const q = quantites(l);
        L.push('<tr><td>' + ech(l.nom) + '</td><td>' + ech((TYPES[l.type] || {}).libelle || l.type) + '</td>' +
          '<td>' + nl(q.surface) + '</td><td>' + nl(q.perimetre) + '</td><td>' + nl(q.hsp) + '</td>' +
          '<td>' + nl(q.murs) + '</td><td>' + nl(q.plafond) + '</td><td>' + (l.plinthe ? nl(q.plinthes) : '—') + '</td>' +
          '<td>' + n0(q.ouvertures.portes) + '</td><td>' + n0(q.ouvertures.fenetres) + '</td><td>' + n0(q.ouvertures.baies) + '</td>' +
          '<td>' + ech((SOLS.find(s => s.code === l.sol) || {}).libelle || l.sol) + ' / ' + ech((MURS.find(m => m.code === l.mur) || {}).libelle || l.mur) + '</td></tr>');
      });
      L.push('</table>');
    });

    L.push('<div class="doc-sec">3. Synthèse des surfaces</div>');
    L.push('<table class="doc-tab"><tr><th>Surface de plancher</th><th>Surface de murs nets</th><th>Plafonds</th>' +
      '<th>Plinthes</th><th>Portes</th><th>Fenêtres / baies</th></tr>');
    L.push('<tr><td>' + nl(T.surface) + ' m²</td><td>' + nl(T.murs) + ' m²</td><td>' + nl(T.plafond) + ' m²</td>' +
      '<td>' + nl(T.plinthes) + ' ml</td><td>' + n0(T.portes) + '</td><td>' + n0(T.fenetres + T.baies) + '</td></tr></table>');

    const parType = {};
    quantitesToutes().forEach(x => {
      const k = x.local.type;
      if (!parType[k]) parType[k] = { libelle: (TYPES[k] || {}).libelle || k, surface: 0, nb: 0 };
      parType[k].surface += x.q.surface;
      parType[k].nb++;
    });
    const cles = Object.keys(parType);
    if (cles.length) {
      L.push('<table class="doc-tab"><tr><th>Usage</th><th>Nombre</th><th>Surface</th><th>Part</th></tr>');
      cles.forEach(k => {
        const x = parType[k];
        L.push('<tr><td>' + ech(x.libelle) + '</td><td>' + n0(x.nb) + '</td><td>' + nl(x.surface) + ' m²</td>' +
          '<td>' + (T.surface > 0 ? Math.round(x.surface * 100 / T.surface) : 0) + ' %</td></tr>');
      });
      L.push('</table>');
    }

    L.push('<div class="doc-sec">4. Utilités et équipements attendus</div>');
    L.push('<table class="doc-tab"><tr><th>Prises</th><th>Points lumineux</th><th>Points d\'eau</th>' +
      '<th>Évacuations</th><th>Bouches VMC</th><th>Puissance chauffage</th></tr>');
    L.push('<tr><td>' + n0(T.prises) + '</td><td>' + n0(T.lumieres) + '</td><td>' + n0(T.eau) + '</td>' +
      '<td>' + n0(T.evac) + '</td><td>' + n0(T.vmc) + '</td><td>' + nl(T.chauffageKW) + ' kW</td></tr></table>');
    if (e.lineaires.length || e.points.length) {
      L.push('<table class="doc-tab"><tr><th>Type</th><th>Désignation</th><th>Longueur / nombre</th><th>Développé</th></tr>');
      e.lineaires.forEach(x => {
        const lg = enMetres(dist(x.a, x.b));
        L.push('<tr><td>Linéaire — ' + ech(x.type) + '</td><td>' + ech(x.nom) + '</td><td>' + nl(lg) + ' ml</td>' +
          '<td>' + (x.type === 'cloison' ? nl(lg * num(x.hauteur, e.hyp.hsp)) + ' m²' : '—') + '</td></tr>');
      });
      e.points.forEach(x => {
        L.push('<tr><td>Point — ' + ech(x.type) + '</td><td>' + ech(x.nom) + '</td><td>' + n0(x.quantite) + ' u</td><td>—</td></tr>');
      });
      L.push('</table>');
    }

    L.push('<div class="doc-sec">5. Devis quantitatif estimatif — P.U validés</div>');
    L.push('<table class="doc-tab"><tr><th>Réf.</th><th>Désignation</th><th>Lot</th><th>U</th>' +
      '<th>Quantité</th><th>P.U HT</th><th>Total HT</th><th>P.U</th></tr>');
    TP.postes.forEach(p => {
      L.push('<tr><td>' + ech(p.ref) + '</td><td>' + ech(p.designation) +
        (p.detail ? '<br><span style="color:#64748b;font-size:9.5pt">' + ech(p.detail) + '</span>' : '') + '</td>' +
        '<td>' + ech(p.lot) + '</td><td>' + ech(p.unite) + '</td><td>' + nl(p.qte) + '</td>' +
        '<td>' + nl(p.pu) + ' €</td><td>' + nl(p.total) + ' €</td>' +
        '<td>' + (p.valide ? 'validé' : 'à valider') + '</td></tr>');
    });
    L.push('</table>');
    L.push('<div class="doc-total">Total HT ' + nl(TP.ht) + ' € · TVA ' + nl(TP.tvaTaux) + ' % = ' + nl(TP.tva) +
      ' € · Total TTC ' + nl(TP.ttc) + ' €</div>');

    const A = alertes();
    if (A.length) {
      L.push('<div class="doc-sec">6. Points à lever avant diffusion</div><ul class="mentions">');
      A.forEach(a => L.push('<li><b>' + ech(a.gravite) + '</b> — ' + ech(a.texte) + '</li>'));
      L.push('</ul>');
    }

    L.push('<div class="doc-mini" style="margin-top:14px">Note produite par BatiChif à partir du plan et des paramètres saisis. ' +
      'Les quantités sont issues du dessin sur plan (échelle ' + (pxM() > 0 ? nl(pxM()) + ' px/m' : 'non définie') + '). ' +
      'Les prix unitaires sont indicatifs et doivent être confirmés par l\'entreprise.</div>');
    return L.join('\n');
  }

  function noteMarkdown() {
    const e = etat();
    const T = totauxGlobaux();
    const TP = totauxPostes();
    const d = e.dce;
    const f2 = (n) => new Intl.NumberFormat('fr-FR', { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(num(n, 0));
    const L = [];
    L.push('# Note de caractéristiques — ' + (d.affaire || 'affaire sans nom'));
    L.push('');
    L.push('- Référence : ' + (d.reference || '—') + ' · indice ' + (d.indice || 'A') + ' · ' + (d.date || ''));
    L.push('- Maître d\'ouvrage : ' + (d.maitreOuvrage || '—') + ' · Maître d\'œuvre : ' + (d.maitreOeuvre || '—'));
    L.push('- Échelle : ' + (pxM() > 0 ? f2(pxM()) + ' px/m' : 'non définie') + ' · ' + T.nbLocaux + ' locaux · ' + f2(T.surface) + ' m²');
    L.push('');
    L.push('## Caractéristiques par local');
    L.push('');
    L.push('| Local | Usage | Sol m² | Périmètre ml | HSP m | Murs nets m² | Plafond m² | Plinthes ml | Portes | Fen. | Baies |');
    L.push('| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |');
    quantitesToutes().forEach(x => {
      const q = x.q, l = x.local;
      L.push('| ' + l.nom + ' | ' + ((TYPES[l.type] || {}).libelle || l.type) + ' | ' + f2(q.surface) + ' | ' + f2(q.perimetre) +
        ' | ' + f2(q.hsp) + ' | ' + f2(q.murs) + ' | ' + f2(q.plafond) + ' | ' + (l.plinthe ? f2(q.plinthes) : '—') +
        ' | ' + q.ouvertures.portes + ' | ' + q.ouvertures.fenetres + ' | ' + q.ouvertures.baies + ' |');
    });
    L.push('');
    L.push('## Synthèse');
    L.push('');
    L.push('| Surface | Murs nets | Plafonds | Plinthes | Chauffage |');
    L.push('| --- | --- | --- | --- | --- |');
    L.push('| ' + f2(T.surface) + ' m² | ' + f2(T.murs) + ' m² | ' + f2(T.plafond) + ' m² | ' + f2(T.plinthes) + ' ml | ' + f2(T.chauffageKW) + ' kW |');
    L.push('');
    L.push('## Devis quantitatif estimatif');
    L.push('');
    L.push('| Réf. | Désignation | U | Quantité | P.U HT | Total HT | P.U |');
    L.push('| --- | --- | --- | --- | --- | --- | --- |');
    TP.postes.forEach(p => L.push('| ' + p.ref + ' | ' + p.designation + ' | ' + p.unite + ' | ' + f2(p.qte) +
      ' | ' + f2(p.pu) + ' € | ' + f2(p.total) + ' € | ' + (p.valide ? 'validé' : 'à valider') + ' |'));
    L.push('');
    L.push('**Total HT ' + f2(TP.ht) + ' € — TVA ' + TP.tvaTaux + ' % : ' + f2(TP.tva) + ' € — TTC ' + f2(TP.ttc) + ' €**');
    const A = alertes();
    if (A.length) {
      L.push('');
      L.push('## Points à lever');
      A.forEach(a => L.push('- **' + a.gravite + '** — ' + a.texte));
    }
    return L.join('\n');
  }

  function dqeCSV() {
    const TP = totauxPostes();
    const lignes = ['lot;reference;designation;unite;quantite;pu_ht;total_ht;pu_valide'];
    TP.postes.forEach(p => lignes.push([p.lot, p.ref, p.designation, p.unite,
      String(p.qte).replace('.', ','), String(p.pu).replace('.', ','),
      String(p.total).replace('.', ','), p.valide ? 'oui' : 'non'].join(';')));
    lignes.push(['', '', 'TOTAL HT', '', '', '', String(TP.ht).replace('.', ','), ''].join(';'));
    return '\ufeff' + lignes.join('\r\n');
  }

  /* ---------------- envoi vers le chiffrage ---------------- */
  function envoyerAuChiffrage() {
    const p = C().getProjet();
    if (!p) return { ouvrages: 0, lignes: 0 };
    const e = etat();
    const TP = totauxPostes();
    const parLot = {};
    TP.postes.forEach(x => { (parLot[x.lot] = parLot[x.lot] || []).push(x); });
    /* on remplace les ouvrages produits par l'éditeur, jamais ceux des agents */
    p.ouvrages = (p.ouvrages || []).filter(o => o.agentId !== 'plan-metre');
    let n = 0, lignes = 0;
    Object.keys(parLot).forEach(code => {
      const lot = C().lotParCode(code) || (p.lots || [])[0];
      if (!lot) return;
      const L = parLot[code].map(x => ({
        id: C().uid(), ref: x.ref, designation: x.designation, unite: x.unite,
        qte: x.qte, pu: x.pu, total: C().round3(x.qte * x.pu)
      }));
      if (!L.length) return;
      p.ouvrages.push({
        id: C().uid(), agentId: 'plan-metre', lotId: lot.id,
        designation: 'Métré sur plan — ' + (e.dce.affaire || p.nom) + ' (lot ' + code + ')',
        type: 'detail', lignes: L, detail: [], duree: 1
      });
      n++; lignes += L.length;
    });
    journaliser('Envoi au chiffrage : ' + n + ' ouvrages');
    try { C().emit('tout'); } catch (err) { /* bus absent */ }
    C().sauver();
    return { ouvrages: n, lignes: lignes };
  }

  /* ---------------- import / export ---------------- */
  function exporterJSON() { return JSON.stringify(etat(), null, 2); }
  function importerJSON(texte) {
    try {
      const d = JSON.parse(texte);
      if (!d || d.version !== 1) return false;
      remplacer(d);
      return true;
    } catch (e) { return false; }
  }
  function reinitialiser() {
    remplacer(defaut());
    return true;
  }

  /* ================================================================
     PONT AVEC LE PROJET — le plan chargé devient le plan du projet
     ================================================================ */

  /* correspondance usage de local → type de pièce attendu par les agents */
  const TYPE_PIECE = {
    sejour: 'seche', chambre: 'seche', bureau: 'seche', autre: 'seche',
    cuisine: 'humide', sdb: 'humide', wc: 'humide', buanderie: 'humide',
    circulation: 'circulation', entree: 'circulation',
    garage: 'technique', technique: 'technique', terrasse: 'terrasse'
  };

  function definirPlanActif(nom, pages) {
    const p = C().getProjet();
    if (!p) return null;
    p.planActif = {
      nom: nom || 'plan',
      pages: (pages || []).length,
      date: new Date().toISOString(),
      source: 'plan-metre',
      pxM: r3(pxM())
    };
    sauver();
    return p.planActif;
  }
  function planActif() {
    const p = C().getProjet();
    return (p && p.planActif) || null;
  }

  /* surfaces par famille de revêtement, avec les pertes */
  function surfacesParFinition() {
    const h = etat().hyp;
    const pertes = 1 + num(h.pertes, 0.05);
    const hFaience = num(h.hFaience, 2);      /* hauteur de faïence, pas toute la hauteur */
    const s = { carrelage: 0, souple: 0, parquet: 0, beton: 0, faience: 0, peinture: 0, enduit: 0, aucun: 0, plinthes: 0 };
    quantitesToutes().forEach(x => {
      const l = x.local, q = x.q;
      s[l.sol] = num(s[l.sol]) + q.surface * (l.sol === 'beton' ? 1 : pertes);
      if (l.mur === 'faience') {
        /* faïence : périmètre × hauteur de faïence, moins les baies déduites au prorata */
        const brut = q.perimetre * Math.min(num(q.hsp, 2.5), hFaience);
        s.faience += Math.max(0, brut - num(q.deduit));
      } else {
        s[l.mur] = num(s[l.mur]) + q.murs;
      }
      if (l.plinthe) s.plinthes += q.plinthes;
    });
    Object.keys(s).forEach(k => { s[k] = r3(s[k]); });
    return s;
  }

  /* ce qu'une pièce exige même quand le plan ne le dessine pas :
     interrupteur, prise, point d'eau, porte, plinthes, revêtement… */
  function indivisibles(alt) {
    const a = alt || {};
    const T = totauxGlobaux();
    const e = etat();
    const F = surfacesParFinition();
    const h = e.hyp;
    const cloisons = e.lineaires.filter(x => x.type === 'cloison')
      .reduce((s, x) => s + enMetres(dist(x.a, x.b)) * num(x.hauteur, h.hsp), 0);
    const points = e.points.reduce((s, x) => s + num(x.quantite, 1), 0);
    /* sans plan dessiné : on ne retient que les indivisibles calculables
       à partir des pièces du projet (plinthes, chauffage) */
    if (!locaux().length) {
      const surf = num(a.surface, 0);
      const perim = num(a.perimetre, 0);
      const L0 = [
        { ref: 'PLI01', lot: '07', libelle: 'Plinthes', unite: 'ml', qte: perim },
        { ref: 'CHA01', lot: '06', libelle: 'Chauffage (puissance estimée)', unite: 'kW', qte: r3(surf * 50 / 1000) }
      ];
      return L0.filter(x => num(x.qte) > 0.0005);
    }
    const L = [
      { ref: 'ELC03', lot: '06', libelle: 'Prises électriques', unite: 'u', qte: T.prises },
      { ref: 'ELC04', lot: '06', libelle: 'Interrupteurs (1 par local)', unite: 'u', qte: T.nbLocaux },
      { ref: 'MEN02', lot: '05', libelle: 'Portes intérieures', unite: 'u', qte: T.portes },
      { ref: 'MEN01', lot: '05', libelle: 'Fenêtres et baies', unite: 'u', qte: T.fenetres + T.baies },
      { ref: 'PLB02', lot: '06', libelle: "Points d'eau", unite: 'u', qte: T.eau },
      { ref: 'PLB03', lot: '06', libelle: 'Évacuations', unite: 'ml', qte: T.evacML },
      { ref: 'CVC02', lot: '06', libelle: 'VMC (installation)', unite: 'u', qte: T.vmc > 0 ? 1 : 0 },
      { ref: 'CAR01', lot: '07', libelle: 'Carrelage sol (fourniture + pose)', unite: 'm²', qte: F.carrelage },
      { ref: 'CAR02', lot: '07', libelle: 'Faïence murale', unite: 'm²', qte: F.faience },
      { ref: 'REV01', lot: '07', libelle: 'Revêtement de sol souple', unite: 'm²', qte: F.souple },
      { ref: 'SOL03', lot: '07', libelle: 'Parquet', unite: 'm²', qte: F.parquet },
      { ref: 'PEI01', lot: '07', libelle: 'Peinture murs', unite: 'm²', qte: F.peinture },
      { ref: 'PEI02', lot: '07', libelle: 'Peinture plafonds', unite: 'm²', qte: T.plafond },
      { ref: 'END02', lot: '07', libelle: 'Enduit mural', unite: 'm²', qte: F.enduit },
      { ref: 'PLI01', lot: '07', libelle: 'Plinthes', unite: 'ml', qte: F.plinthes },
      { ref: 'CLO01', lot: '03', libelle: 'Cloisons (linéaires × hauteur)', unite: 'm²', qte: r3(cloisons) },
      { ref: 'CHA01', lot: '06', libelle: 'Chauffage (puissance estimée)', unite: 'kW', qte: T.chauffageKW },
      { ref: 'PTS01', lot: '02', libelle: 'Points singuliers relevés', unite: 'u', qte: points }
    ];
    return L.filter(x => num(x.qte) > 0.0005);
  }

  /* prix et libellé d'une référence : BPU du projet, puis recueil du métré */
  function prixEtLibelle(ref) {
    const p = C() && C().getProjet();
    const poste = p && (p.postes || []).find(x => x.ref === ref);
    const recueil = POSTES.find(x => x.ref === ref);
    const pu = num(poste ? poste.pu : 0, 0) || num(recueil ? recueil.pu : 0, 0);
    return {
      designation: (poste && poste.designation) || (recueil && recueil.designation) || ref,
      unite: (poste && poste.unite) || (recueil && recueil.unite) || '',
      pu: pu,
      source: poste ? 'BPU du projet' : (recueil ? 'recueil du métré' : 'à chiffrer')
    };
  }

  /* compléments : les indivisibles absents du chiffrage produit par les agents */
  function complements(ouvragesExistants, alt) {
    const presents = {};
    (ouvragesExistants || []).forEach(o => (o.lignes || []).forEach(l => {
      if (num(l.qte) > 0.0005) presents[l.ref] = true;
    }));
    const manquants = indivisibles(alt).filter(x => !presents[x.ref]).map(x => {
      const d = prixEtLibelle(x.ref);
      return {
        id: C().uid(), ref: x.ref, designation: x.libelle + ' — ' + d.designation,
        unite: x.unite || d.unite, qte: x.qte, pu: d.pu, lot: x.lot,
        total: r3(x.qte * d.pu), source: d.source
      };
    });
    return manquants;
  }

  /* le plan alimente le projet : pièces, analyse, image de référence */
  function synchroniserProjet() {
    const p = C().getProjet();
    if (!p) return { pieces: 0, surface: 0 };
    const ls = locaux();
    const etagesParId = {};
    etages().forEach(et => { etagesParId[et.id] = et.nom; });
    p.pieces = ls.map(l => {
      const q = quantites(l);
      const libelle = (TYPES[l.type] || {}).libelle || l.type;
      const generique = /^local\s*\d+$/i.test(l.nom || '');
      return {
        id: l.id,
        nom: generique ? libelle + (etages().length > 1 ? ' — ' + (etagesParId[l.etageId] || '') : '') : l.nom,
        type: TYPE_PIECE[l.type] || 'seche',
        surface: r3(q.surface),
        perimetre: r3(q.perimetre),
        etage: etagesParId[l.etageId] || '',
        localId: l.id,
        hsp: q.hsp
      };
    });
    const T = totauxGlobaux();
    const e = etat();
    const k = pxM();
    const pages = e.pages || [];
    const largeur = pages.length ? Math.max.apply(null, pages.map(x => x.w)) : 0;
    const hauteur = pages.length ? Math.max.apply(null, pages.map(x => x.h)) : 0;
    const ouvre = [];
    ['portes', 'fenetres', 'baies'].forEach(k2 => {
      const n = Math.round(num((T[k2])));
      const larg = k2 === 'portes' ? e.hyp.largeurPorte : k2 === 'fenetres' ? e.hyp.largeurFenetre : e.hyp.largeurBaie;
      for (let i = 0; i < n; i++) ouvre.push({ type: k2, largeur: num(larg) });
    });
    const ancienne = p.analyse || {};
    p.analyse = Object.assign({}, ancienne, {
      source: 'plan-metre',
      pxM: k,
      confiance: k > 0 ? 'bonne' : 'faible',
      surfaceEmprise: r3(largeur && hauteur && k > 0 ? (largeur / k) * (hauteur / k) : T.surface),
      mlMurs: T.perimetre,
      nbMurs: e.lineaires.filter(x => x.type === 'cloison').length + 4,
      ouvertures: ouvre,
      piecesBrutes: (ancienne.piecesBrutes || []),
      emprise: largeur && hauteur ? { w: largeur, h: hauteur } : (ancienne.emprise || { w: 0, h: 0 })
    });
    if (!p.images || !p.images.length) {
      p.images = [{ nom: (planActif() || {}).nom || 'plan chargé', largeur: largeur, hauteur: hauteur, dataUrl: null }];
    }
    journaliser('Synchronisation du projet : ' + p.pieces.length + ' pièces, ' + C().fmt(T.surface, 2) + ' m²');
    sauver();
    return { pieces: p.pieces.length, surface: T.surface, ouvertures: ouvre.length, locaux: ls.length };
  }

  /* ---------------- démonstration : un plan et un métré prêts à l'emploi */
  function chargerDemo() {
    const e = etat();
    e.echelle = { pxM: 100, cote: 10, p1: null, p2: null, methode: 'directe' };
    e.pages = [{ n: 1, w: 1100, h: 800 }];
    e.pageCourante = 0;
    e.etages = []; e.locaux = []; e.lineaires = []; e.points = []; e.pu = {};
    if (!e.dce.affaire) e.dce.affaire = 'Démo — maison 10 × 7 m';
    if (!e.dce.reference) e.dce.reference = 'DEMO-2026';
    const et = ajouterEtage('Rez-de-chaussée', 0);
    const pieces = [
      ['Séjour', 'sejour', [[50, 60], [500, 60], [500, 410], [50, 410]], { portes: 1, fenetres: 2, baies: 1 }],
      ['Cuisine', 'cuisine', [[500, 60], [800, 60], [800, 410], [500, 410]], { portes: 1, fenetres: 1, baies: 0 }],
      ['Chambre 1', 'chambre', [[800, 60], [1050, 60], [1050, 410], [800, 410]], { portes: 1, fenetres: 1, baies: 0 }],
      ['Chambre 2', 'chambre', [[50, 410], [400, 410], [400, 760], [50, 760]], { portes: 1, fenetres: 1, baies: 0 }],
      ['Salle de bain', 'sdb', [[400, 410], [650, 410], [650, 760], [400, 760]], { portes: 1, fenetres: 1, baies: 0 }],
      ['WC', 'wc', [[650, 410], [800, 410], [800, 760], [650, 760]], { portes: 1, fenetres: 0, baies: 0 }],
      ['Entrée', 'entree', [[800, 410], [1050, 410], [1050, 760], [800, 760]], { portes: 0, fenetres: 0, baies: 0 }]
    ];
    pieces.forEach(([nom, type, points, ouv]) => {
      const l = nouveauLocal(et.id, points, nom);
      changerType(l.id, type);
      majLocal(l.id, { ouvertures: ouv });
    });
    definirPlanActif('Démo — maison 10 × 7 m', 1);
    journaliser('Plan de démonstration généré');
    sauver();
    const T = totauxGlobaux();
    return { locaux: e.locaux.length, surface: T.surface, etage: et.nom };
  }

  return {
    TYPES, SOLS, MURS, POSTES, FAMILLES_LIB,
    etat, defaut, remplacer, sauver, journaliser,
    etages, etage, ajouterEtage, majEtage, supprimerEtage,
    locaux, local, nouveauLocal, majLocal, changerType, dupliquerLocal, supprimerLocal,
    ajouterLineaire, majLineaire, supprimerLineaire,
    ajouterPoint, majPoint, supprimerPoint,
    dist, aire, perimetre, pxM, enMetres, enM2, calibrer, echelleDirecte,
    quantites, quantitesToutes, totauxGlobaux, postes, totauxPostes,
    puDe, majPU, validerPU, validerTout, reinitialiserPU,
    alertes, note, noteMarkdown, dqeCSV, envoyerAuChiffrage,
    definirPlanActif, planActif, surfacesParFinition, indivisibles, complements,
    prixEtLibelle, synchroniserProjet, TYPE_PIECE, chargerDemo,
    exporterJSON, importerJSON, reinitialiser
  };
})();
