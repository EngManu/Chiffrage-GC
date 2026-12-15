/* ===== js/plan.js ===== */
/* ============================================================
   BatiChif v6 — lecture du plan
   Charge une image (ou un PDF), détecte l'emprise, les murs,
   les ouvertures et découpe les pièces. Dessine le plan de
   repérage (pièces colorées, cotes, légende).
   ============================================================ */
window.App = window.App || {};

App.plan = (function () {
  'use strict';

  const C = () => App.core;
  let derniereImage = null;
  const LARGEUR_MAX = 1600;
  const SEUIL_ENCRE = 150;      // niveau de gris sous lequel on considère de l'encre
  const TOLERANCE = 5;          // px, fusion des lignes proches

  /* ---------------- chargement ---------------- */
  function chargerImage(fichier) {
    return new Promise((res, rej) => {
      if (!fichier) return rej(new Error('Aucun fichier'));
      if (/^image\//.test(fichier.type)) {
        const url = URL.createObjectURL(fichier);
        const img = new Image();
        img.onload = () => {
          URL.revokeObjectURL(url);
          res({ image: img, largeur: img.naturalWidth, hauteur: img.naturalHeight, type: 'image' });
        };
        img.onerror = () => { URL.revokeObjectURL(url); rej(new Error('Image illisible')); };
        img.src = url;
      } else if (/pdf/i.test(fichier.type) || /\.pdf$/i.test(fichier.name)) {
        chargerPDF(fichier).then(res).catch(rej);
      } else {
        rej(new Error('Format non pris en charge : ' + (fichier.type || fichier.name)));
      }
    });
  }

  let pdfjsPromise = null;
  function ensurePdfJs() {
    if (pdfjsPromise) return pdfjsPromise;
    pdfjsPromise = new Promise((res, rej) => {
      if (window['pdfjsLib']) return res(configurerWorker(window['pdfjsLib']));
      const s = document.createElement('script');
      s.src = 'js/vendor/pdf.min.js';
      s.onload = () => {
        try { res(configurerWorker(window['pdfjsLib'])); }
        catch (e) { rej(e); }
      };
      s.onerror = () => rej(new Error('Lecteur PDF indisponible'));
      document.head.appendChild(s);
    });
    return pdfjsPromise;
  }

  /* Le worker est embarqué en base64 dans le fichier autonome (BatiChif.html),
     sinon on utilise la copie locale, avec repli sur le CDN. */
  function configurerWorker(pdfjsLib) {
    if (!pdfjsLib) throw new Error('Lecteur PDF indisponible');
    if (pdfjsLib.GlobalWorkerOptions.workerSrc) return pdfjsLib;
    if (window.__PDFWORKER_B64) {
      try {
        const binaire = atob(window.__PDFWORKER_B64);
        const octets = new Uint8Array(binaire.length);
        for (let i = 0; i < binaire.length; i++) octets[i] = binaire.charCodeAt(i);
        pdfjsLib.GlobalWorkerOptions.workerSrc = URL.createObjectURL(new Blob([octets], { type: 'application/javascript' }));
      } catch (e) { /* repli ci-dessous */ }
    }
    if (!pdfjsLib.GlobalWorkerOptions.workerSrc) {
      pdfjsLib.GlobalWorkerOptions.workerSrc = 'js/vendor/pdf.worker.min.js';
    }
    return pdfjsLib;
  }

  function chargerPDF(fichier) {
    return ensurePdfJs().then(pdfjsLib => new Promise((res, rej) => {
      const lecture = new FileReader();
      lecture.onload = () => {
        pdfjsLib.getDocument({ data: lecture.result }).promise.then(doc => {
          doc.getPage(1).then(page => {
            const base = page.getViewport({ scale: 2 });
            const echelle = Math.min(3, 1600 / base.width);
            const vp = page.getViewport({ scale: echelle });
            const cv = document.createElement('canvas');
            cv.width = Math.floor(vp.width); cv.height = Math.floor(vp.height);
            const ctx = cv.getContext('2d');
            ctx.fillStyle = '#fff'; ctx.fillRect(0, 0, cv.width, cv.height);
            page.render({ canvasContext: ctx, viewport: vp }).promise.then(() => {
              const img = new Image();
              img.onload = () => res({ image: img, largeur: img.naturalWidth, hauteur: img.naturalHeight, type: 'pdf' });
              img.onerror = () => rej(new Error('PDF illisible'));
              img.src = cv.toDataURL('image/png');
            }).catch(rej);
          }).catch(rej);
        }).catch(rej);
      };
      lecture.onerror = () => rej(new Error('PDF illisible'));
      lecture.readAsArrayBuffer(fichier);
    }));
  }

  /* ---------------- analyse ---------------- */
  function analyser(image, opts) {
    opts = opts || {};
    const lmax = opts.largeurMax || LARGEUR_MAX;
    const ratio = Math.min(1, lmax / (image.naturalWidth || image.width));
    const W = Math.max(50, Math.round((image.naturalWidth || image.width) * ratio));
    const H = Math.max(50, Math.round((image.naturalHeight || image.height) * ratio));

    derniereImage = image;
    let cv, ctx;
    try {
      cv = document.createElement('canvas');
      cv.width = W; cv.height = H;
      ctx = cv.getContext('2d', { willReadFrequently: true });
      if (!ctx) throw new Error('canvas indisponible');
      ctx.fillStyle = '#fff'; ctx.fillRect(0, 0, W, H);
      ctx.drawImage(image, 0, 0, W, H);
    } catch (e) {
      return analyseSecours(opts.texte || '', opts);
    }

    let data;
    try { data = ctx.getImageData(0, 0, W, H).data; }
    catch (e) { return analyseSecours(opts.texte || '', opts); }

    const n = W * H;
    const encre = new Uint8Array(n);
    let minX = W, minY = H, maxX = -1, maxY = -1;
    for (let i = 0; i < n; i++) {
      const r = data[i * 4], g = data[i * 4 + 1], b = data[i * 4 + 2];
      const gris = (r * 0.299 + g * 0.587 + b * 0.114);
      if (gris < SEUIL_ENCRE) {
        encre[i] = 1;
        const x = i % W, y = (i / W) | 0;
        if (x < minX) minX = x; if (x > maxX) maxX = x;
        if (y < minY) minY = y; if (y > maxY) maxY = y;
      }
    }
    if (maxX < 0) return analyseVide(W, H);

    /* Profil d'encre par ligne / colonne */
    const nbL = new Uint32Array(H), nbC = new Uint32Array(W);
    for (let y = 0; y < H; y++) {
      let c = 0;
      for (let x = 0; x < W; x++) c += encre[y * W + x];
      nbL[y] = c;
    }
    for (let x = 0; x < W; x++) {
      let c = 0;
      for (let y = 0; y < H; y++) c += encre[y * W + x];
      nbC[x] = c;
    }

    const largeurEmprise = maxX - minX + 1, hauteurEmprise = maxY - minY + 1;
    const seuilH = Math.max(6, largeurEmprise * 0.25);
    const seuilV = Math.max(6, hauteurEmprise * 0.25);

    /* Bandes horizontales (murs) : lignes dont l'encre couvre une grande largeur */
    const bandesH = bandes(nbL, seuilH, H);
    const bandesV = bandes(nbC, seuilV, W);

    /* Segments de murs */
    const murs = [];
    bandesH.forEach(b => {
      const seg = etendue(encre, W, H, b.debut, b.fin, true);
      if (seg && (seg.max - seg.min) >= largeurEmprise * 0.25) {
        murs.push({ x1: seg.min, y1: b.milieu, x2: seg.max, y2: b.milieu, horiz: true, epaisseur: b.fin - b.debut + 1 });
      }
    });
    bandesV.forEach(b => {
      const seg = etendue(encre, W, H, b.debut, b.fin, false);
      if (seg && (seg.max - seg.min) >= hauteurEmprise * 0.25) {
        murs.push({ x1: b.milieu, y1: seg.min, x2: b.milieu, y2: seg.max, horiz: false, epaisseur: b.fin - b.debut + 1 });
      }
    });

    /* Échelle : épaisseur de mur moyenne ≈ 0,20 m */
    const ep = murs.map(m => m.epaisseur).sort((a, b) => a - b);
    const epMédiane = ep.length ? ep[(ep.length / 2) | 0] : 0;
    let pxM = opts.pxM || 0;
    let confiance = 'moyenne';
    if (!pxM) {
      if (epMédiane >= 3) { pxM = epMédiane / 0.20; confiance = 'bonne'; }
      else { pxM = 22; confiance = 'faible'; }
    }
    if (pxM <= 0) pxM = 22;

    /* Ouvertures : interruptions d'encre le long des murs.
       On écarte les débords de mur (jonctions) et les trop grands vides
       (mur manquant), qui ne sont pas des baies. */
    const ouvertures = [];
    const seuilOuverture = Math.max(6, pxM * 0.5);
    const maxOuverture = pxM * 2.6;
    murs.forEach(m => {
      const len = m.horiz ? m.x2 - m.x1 : m.y2 - m.y1;
      let libre = 0, debut = null;
      const retenir = (d, f) => {
        if (d === null) return;
        if (d <= 1 || f >= len - 1) return;                 /* jonction de mur */
        if (f - d < seuilOuverture || f - d > maxOuverture) return;
        ouvertures.push({ mur: m, debut: d, fin: f, largeur: (f - d) / pxM });
      };
      for (let i = 0; i <= len; i++) {
        const x = m.horiz ? m.x1 + i : m.x1;
        const y = m.horiz ? m.y1 : m.y1 + i;
        let plein = 0;
        for (let o = -2; o <= 2; o++) {
          const xx = m.horiz ? x : x + o, yy = m.horiz ? y + o : y;
          if (xx >= 0 && xx < W && yy >= 0 && yy < H && encre[yy * W + xx]) plein++;
        }
        if (!plein) { if (debut === null) debut = i; libre++; }
        else { retenir(debut, i); libre = 0; debut = null; }
      }
      retenir(debut, len);
    });

    /* Découpage en pièces par la grille des murs */
    const xs = miner(murs.filter(m => !m.horiz).map(m => m.x1), W);
    const ys = miner(murs.filter(m => m.horiz).map(m => m.y1), H);
    const grilleX = [minX, ...xs.filter(v => v > minX + 4 && v < maxX - 4), maxX].sort((a, b) => a - b);
    const grilleY = [minY, ...ys.filter(v => v > minY + 4 && v < maxY - 4), maxY].sort((a, b) => a - b);

    /* Cellules de la grille, puis fusion de cellules séparées par une
       frontière sans mur (évite de couper une pièce le long d'un mur
       qui ne traverse pas toute la hauteur). */
    const cellules = [];
    const parCle = {};
    const aireMinPx = Math.pow(Math.max(0.5, 0.5) * pxM, 2);
    for (let j = 0; j < grilleY.length - 1; j++) {
      for (let i = 0; i < grilleX.length - 1; i++) {
        const x0 = grilleX[i], x1 = grilleX[i + 1];
        const y0 = grilleY[j], y1 = grilleY[j + 1];
        if (x1 - x0 < pxM * 0.5 || y1 - y0 < pxM * 0.5) continue;
        if ((x1 - x0) * (y1 - y0) < aireMinPx) continue;
        let tot = 0, pleine = 0;
        const mx = Math.max(1, Math.floor((x1 - x0) * 0.15));
        const my = Math.max(1, Math.floor((y1 - y0) * 0.15));
        for (let y = y0 + my; y < y1 - my; y += 2) {
          for (let x = x0 + mx; x < x1 - mx; x += 2) {
            tot++; if (encre[y * W + x]) pleine++;
          }
        }
        const densite = tot ? pleine / tot : 0;
        if (densite > 0.25) continue;
        const k = cellules.length;
        cellules.push({
          i: i, j: j, x0: x0, x1: x1, y0: y0, y1: y1,
          surface: ((x1 - x0) / pxM) * ((y1 - y0) / pxM),
          perimetre: 2 * ((x1 - x0) / pxM + (y1 - y0) / pxM),
          densite: densite
        });
        parCle[i + '_' + j] = k;
      }
    }

    const parent = cellules.map((_, k) => k);
    function find(k) { while (parent[k] !== k) { parent[k] = parent[parent[k]]; k = parent[k]; } return k; }
    function union(a, b) { const ra = find(a), rb = find(b); if (ra !== rb) parent[rb] = ra; }

    function couvertureVerticale(x, y0, y1) {
      let tot = 0, pleine = 0;
      for (let y = y0; y <= y1; y++) {
        for (let o = -2; o <= 2; o++) {
          const yy = y + o;
          if (yy >= 0 && yy < H) { tot++; if (encre[yy * W + x]) pleine++; }
        }
      }
      return tot ? pleine / tot : 0;
    }
    function couvertureHorizontale(y, x0, x1) {
      let tot = 0, pleine = 0;
      for (let x = x0; x <= x1; x++) {
        for (let o = -2; o <= 2; o++) {
          const xx = x + o;
          if (xx >= 0 && xx < W) { tot++; if (encre[y * W + xx]) pleine++; }
        }
      }
      return tot ? pleine / tot : 0;
    }

    cellules.forEach(c => {
      const a = parCle[(c.i + 1) + '_' + c.j];
      if (a !== undefined && couvertureVerticale(grilleX[c.i + 1], c.y0, c.y1) < 0.25) union(find(parCle[c.i + '_' + c.j]), find(a));
      const b = parCle[c.i + '_' + (c.j + 1)];
      if (b !== undefined && couvertureHorizontale(grilleY[c.j + 1], c.x0, c.x1) < 0.25) union(find(parCle[c.i + '_' + c.j]), find(b));
    });

    const groupes = {};
    cellules.forEach((c, k) => {
      const r = find(k);
      (groupes[r] = groupes[r] || { surface: 0, rects: [], x0: 1e9, y0: 1e9, x1: -1, y1: -1 }).rects.push(c);
      const g = groupes[r];
      g.surface += c.surface;
      g.x0 = Math.min(g.x0, c.x0); g.y0 = Math.min(g.y0, c.y0);
      g.x1 = Math.max(g.x1, c.x1); g.y1 = Math.max(g.y1, c.y1);
    });
    const pieces = Object.keys(groupes).map(r => {
      const g = groupes[r];
      const principale = g.rects.slice().sort((a, b) => (b.x1 - b.x0) * (b.y1 - b.y0) - (a.x1 - a.x0) * (a.y1 - a.y0))[0];
      return {
        x: g.x0, y: g.y0, w: g.x1 - g.x0, h: g.y1 - g.y0,
        surface: g.surface,
        perimetre: 2 * ((g.x1 - g.x0) / pxM + (g.y1 - g.y0) / pxM),
        densite: principale.densite,
        rects: g.rects.map(c => ({ x: c.x0, y: c.y0, w: c.x1 - c.x0, h: c.y1 - c.y0 }))
      };
    });

    /* Surface et linéaires */
    const mlMurs = murs.reduce((s, m) => s + (m.horiz ? m.x2 - m.x1 : m.y2 - m.y1), 0) / pxM;
    const surfaceEmprise = (largeurEmprise / pxM) * (hauteurEmprise / pxM);
    const surfacePieces = pieces.reduce((s, p) => s + p.surface, 0);

    return {
      largeur: W, hauteur: H, pxM: pxM,
      emprise: { x: minX, y: minY, w: largeurEmprise, h: hauteurEmprise },
      murs: murs, ouvertures: ouvertures,
      piecesBrutes: pieces,
      nbMurs: murs.length,
      mlMurs: mlMurs,
      surfaceEmprise: surfaceEmprise,
      surfacePieces: surfacePieces,
      confiance: confiance,
      epaisseurMurPx: epMédiane
    };
  }

  /* Solution de secours (canvas indisponible) : reconstruit un métré
     de synthèse à partir du descriptif. */
  function analyseSecours(texte, opts) {
    const txt = (texte || '').toLowerCase();
    const surface = C().num((txt.match(/(\d+(?:[.,]\d+)?)\s*m[²2]/) || [])[1]) || 120;
    const chambres = C().num((txt.match(/(\d+)\s*chambre/) || [])[1]) || 3;
    const parking = C().num((txt.match(/(?:parking|garage)\s*(\d+)\s*m/) || [])[1]) || 0;
    const pieces = [];
    const sejour = Math.max(20, surface * 0.42);
    pieces.push({ nom: 'Séjour', type: 'seche', surface: sejour, perimetre: Math.sqrt(sejour) * 4, x: 0, y: 0, w: 0, h: 0 });
    const cuisine = Math.max(8, surface * 0.10);
    pieces.push({ nom: 'Cuisine', type: 'humide', surface: cuisine, perimetre: Math.sqrt(cuisine) * 4, x: 0, y: 0, w: 0, h: 0 });
    const sdb = Math.max(4, surface * 0.06);
    pieces.push({ nom: 'Salle de bain', type: 'humide', surface: sdb, perimetre: Math.sqrt(sdb) * 4, x: 0, y: 0, w: 0, h: 0 });
    pieces.push({ nom: 'WC', type: 'humide', surface: 2.5, perimetre: 6, x: 0, y: 0, w: 0, h: 0 });
    let reste = Math.max(0, surface - sejour - cuisine - sdb - 2.5);
    for (let i = 0; i < chambres; i++) {
      const s = reste / Math.max(1, chambres - i);
      pieces.push({ nom: 'Chambre ' + (i + 1), type: 'seche', surface: s, perimetre: Math.sqrt(s) * 4, x: 0, y: 0, w: 0, h: 0 });
      reste -= s;
    }
    if (parking) pieces.push({ nom: 'Parking', type: 'terrasse', surface: parking, perimetre: Math.sqrt(parking) * 4, x: 0, y: 0, w: 0, h: 0 });
    const plancher = pieces.reduce((s, p) => s + p.surface, 0);
    const ml = pieces.reduce((s, p) => s + p.perimetre, 0) * 0.85;
    const pxMSecours = 60;
    const cote = Math.sqrt(plancher);
    return {
      largeur: 0, hauteur: 0, pxM: pxMSecours, secours: true,
      emprise: { x: 0, y: 0, w: cote * pxMSecours, h: cote * pxMSecours },
      murs: [], ouvertures: [], piecesBrutes: pieces.map(p => ({ x: 0, y: 0, w: 0, h: 0, surface: p.surface, perimetre: p.perimetre, densite: 0 })),
      nbMurs: 0, mlMurs: ml, surfaceEmprise: plancher, surfacePieces: plancher,
      confiance: 'faible', epaisseurMurPx: 0,
      texte: texte
    };
  }

  function analyseVide(W, H) {
    return {
      largeur: W, hauteur: H, pxM: 22,
      emprise: { x: 0, y: 0, w: 0, h: 0 },
      murs: [], ouvertures: [], piecesBrutes: [], nbMurs: 0,
      mlMurs: 0, surfaceEmprise: 0, surfacePieces: 0,
      confiance: 'nulle', epaisseurMurPx: 0
    };
  }

  /* Regroupe les indices consécutifs dont le compte dépasse le seuil */
  function bandes(compte, seuil, max) {
    const out = [];
    let debut = null;
    for (let i = 0; i < max; i++) {
      if (compte[i] >= seuil) { if (debut === null) debut = i; }
      else if (debut !== null) { out.push({ debut: debut, fin: i - 1, milieu: ((debut + i - 1) / 2) | 0 }); debut = null; }
    }
    if (debut !== null) out.push({ debut: debut, fin: max - 1, milieu: ((debut + max - 1) / 2) | 0 });
    return out;
  }

  /* Étendue d'encre d'un mur (début/fin), en ignorant les taches isolées */
  function etendue(encre, W, H, d, f, horiz) {
    const len = horiz ? W : H;
    let cur = null;
    const runs = [];
    for (let i = 0; i < len; i++) {
      let pleine = 0;
      for (let o = d; o <= f; o++) {
        const x = horiz ? i : o, y = horiz ? o : i;
        if (x >= 0 && x < W && y >= 0 && y < H && encre[y * W + x]) pleine++;
      }
      if (pleine > 0) { if (!cur) cur = { debut: i, fin: i }; else cur.fin = i; }
      else if (cur) { runs.push(cur); cur = null; }
    }
    if (cur) runs.push(cur);
    const signif = runs.filter(r => r.fin - r.debut >= 3);
    if (!signif.length) return null;
    return { min: signif[0].debut, max: signif[signif.length - 1].fin };
  }

  /* Plus longue suite d'encre sur une ligne (horiz) ou une colonne (vert) */
  function plusLongueRun(encre, W, H, d, f, horiz) {
    let best = null, cur = null;
    const len = horiz ? W : H;
    for (let i = 0; i < len; i++) {
      let pleine = 0;
      for (let o = d; o <= f; o++) {
        const x = horiz ? i : o, y = horiz ? o : i;
        if (x >= 0 && x < W && y >= 0 && y < H && encre[y * W + x]) pleine++;
      }
      if (pleine > 0) {
        if (!cur) cur = { debut: i, fin: i };
        else cur.fin = i;
      } else if (cur) {
        if (!best || cur.fin - cur.debut > best.fin - best.debut) best = cur;
        cur = null;
      }
    }
    if (cur && (!best || cur.fin - cur.debut > best.fin - best.debut)) best = cur;
    if (!best) return null;
    best.longueur = best.fin - best.debut + 1;
    return best;
  }

  function miner(valeurs, max) { return valeurs.filter(v => v > 2 && v < max - 2); }

  /* ---------------- plan de démonstration ---------------- */
  /* Plan d'implantation de démonstration — deux niveaux (RDC + 1 étage).
     Chaque niveau est un rectangle 12 m × 8 m, avec murs intérieurs et ouvertures. */
  function planDemo() {
    const pxM = 60;                       // échelle du plan de démonstration
    const m = 90;                         // marge
    const L = 12 * pxM, P = 8 * pxM;      // 12 m × 8 m par niveau
    const RDC = m;
    const ETG = m + P + 1.6 * pxM;        // étage au-dessus du RDC
    const cv = document.createElement('canvas');
    cv.width = m + L + 90;
    cv.height = ETG + P + 96;
    const ctx = cv.getContext('2d');
    ctx.fillStyle = '#ffffff'; ctx.fillRect(0, 0, cv.width, cv.height);

    const niveau = (y0, murs, ouvs, label) => {
      ctx.strokeStyle = '#111827'; ctx.lineWidth = pxM * 0.20; ctx.lineCap = 'butt';
      ctx.strokeRect(m, y0, L, P);
      ctx.beginPath();
      murs.forEach(s => { ctx.moveTo(m + s[0] * pxM, y0 + s[1] * pxM); ctx.lineTo(m + s[2] * pxM, y0 + s[3] * pxM); });
      ctx.stroke();
      ctx.strokeStyle = '#ffffff'; ctx.lineWidth = pxM * 0.20 + 8;
      ctx.beginPath();
      ouvs.forEach(s => { ctx.moveTo(m + s[0] * pxM, y0 + s[1] * pxM); ctx.lineTo(m + s[2] * pxM, y0 + s[3] * pxM); });
      ctx.stroke();
      /* cotes (gris clair : pas de l'encre) */
      ctx.strokeStyle = '#d7dee8'; ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(m, y0 + P + 34); ctx.lineTo(m + L, y0 + P + 34);
      ctx.moveTo(m, y0 + P + 24); ctx.lineTo(m, y0 + P + 44);
      ctx.moveTo(m + L, y0 + P + 24); ctx.lineTo(m + L, y0 + P + 44);
      ctx.stroke();
      /* label du niveau */
      ctx.fillStyle = '#c7d0dc';
      ctx.font = '700 ' + Math.round(pxM * 0.45) + 'px sans-serif';
      ctx.textAlign = 'left';
      ctx.fillText(label, m + 8, y0 + P * 0.5);
    };

    /* RDC : séjour, deux chambres, cuisine */
    niveau(RDC, [
      [4, 0, 4, 5], [4, 5, 12, 5], [8, 5, 8, 8], [0, 5, 4, 5]
    ], [
      [1.5, 8, 2.6, 8], [6, 8, 7.4, 8], [9, 0, 10.4, 0], [0, 2, 0, 3.2], [4, 1.5, 4, 2.5], [8, 6.4, 8, 7.4]
    ], 'RDC');

    /* Étage : séjour, deux chambres, salle de bain */
    niveau(ETG, [
      [3.2, 0, 3.2, 5], [3.2, 5, 12, 5], [7, 5, 7, 8], [9.6, 0, 9.6, 5], [0, 5, 3.2, 5]
    ], [
      [1.2, 0, 2.2, 0], [5, 8, 6.2, 8], [8.4, 8, 9.4, 8], [11, 2, 11, 3.2], [9.6, 2.4, 9.6, 3.4], [3.2, 6.4, 3.2, 7.4]
    ], 'ÉTAGE');

    /* cartouche */
    ctx.fillStyle = '#c7d0dc';
    ctx.font = '600 13px sans-serif';
    ctx.fillText('Plan d\'implantation — 2 niveaux · 12,0 m × 8,0 m par niveau · échelle 1/50', m, cv.height - 24);

    try { return cv.toDataURL('image/png'); } catch (e) { return null; }
  }

  /* ---------------- repérage ---------------- */
  const COULEURS = ['#dbeafe', '#fef3c7', '#dcfce7', '#fce7f3', '#ede9fe', '#cffafe', '#ffedd5', '#f1f5f9'];

  function dessinerRepérage(canvas, analyse, pieces, opts) {
    opts = opts || {};
    const W = analyse.largeur, H = analyse.hauteur;
    const ratio = Math.min(1, (opts.largeurMax || 1200) / W);
    canvas.width = Math.round(W * ratio);
    canvas.height = Math.round(H * ratio);
    const ctx = canvas.getContext('2d');
    ctx.fillStyle = '#ffffff'; ctx.fillRect(0, 0, canvas.width, canvas.height);
    if (opts.image) {
      ctx.globalAlpha = 0.35;
      ctx.drawImage(opts.image, 0, 0, canvas.width, canvas.height);
      ctx.globalAlpha = 1;
    }
    const sx = canvas.width / W, sy = canvas.height / H;

    /* pièces */
    pieces.forEach((p, i) => {
      const coul = COULEURS[i % COULEURS.length];
      const rects = (p.rects && p.rects.length) ? p.rects : [{ x: p.x, y: p.y, w: p.w, h: p.h }];
      ctx.fillStyle = coul;
      ctx.strokeStyle = 'rgba(15,23,42,0.55)';
      ctx.lineWidth = 1.5;
      rects.forEach(r => {
        ctx.fillRect(r.x * sx, r.y * sy, r.w * sx, r.h * sy);
        ctx.strokeRect(r.x * sx, r.y * sy, r.w * sx, r.h * sy);
      });
      ctx.fillStyle = '#0f172a';
      ctx.font = '600 ' + Math.max(10, Math.min(16, 13 * ratio + 4)) + 'px sans-serif';
      const cx = (p.x + p.w / 2) * sx, cy = (p.y + p.h / 2) * sy;
      ctx.textAlign = 'center';
      ctx.fillText(p.nom, cx, cy - 2);
      ctx.font = '500 ' + Math.max(9, Math.min(14, 11 * ratio + 4)) + 'px sans-serif';
      ctx.fillText(App.core.fmt(p.surface, 1) + ' m²', cx, cy + 14);
      ctx.textAlign = 'left';
    });

    /* murs */
    ctx.strokeStyle = '#0f172a'; ctx.lineWidth = Math.max(1.5, 2 * ratio);
    analyse.murs.forEach(m => {
      ctx.beginPath();
      ctx.moveTo(m.x1 * sx, m.y1 * sy);
      ctx.lineTo(m.x2 * sx, m.y2 * sy);
      ctx.stroke();
    });

    /* ouvertures */
    ctx.strokeStyle = '#dc2626'; ctx.lineWidth = Math.max(1.5, 2.5 * ratio);
    analyse.ouvertures.forEach(o => {
      const m = o.mur;
      ctx.beginPath();
      if (m.horiz) { ctx.moveTo((m.x1 + o.debut) * sx, m.y1 * sy); ctx.lineTo((m.x1 + o.fin) * sx, m.y1 * sy); }
      else { ctx.moveTo(m.x1 * sx, (m.y1 + o.debut) * sy); ctx.lineTo(m.x1 * sx, (m.y1 + o.fin) * sy); }
      ctx.stroke();
    });

    /* échelle */
    if (opts.echelle !== false && analyse.pxM) {
      const long = 2 * analyse.pxM * sx;
      const x = 14, y = canvas.height - 20;
      ctx.strokeStyle = '#0f172a'; ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(x, y); ctx.lineTo(x + long, y);
      ctx.moveTo(x, y - 5); ctx.lineTo(x, y + 5);
      ctx.moveTo(x + long, y - 5); ctx.lineTo(x + long, y + 5);
      ctx.stroke();
      ctx.fillStyle = '#0f172a'; ctx.font = '11px sans-serif';
      ctx.fillText('2 m', x + long + 6, y + 4);
    }
    return canvas;
  }

  function getImage() { return derniereImage; }

  return { chargerImage, analyser, analyseSecours, analyserTexte: analyseSecours, dessinerRepérage, planDemo, ensurePdfJs, getImage };
})();
