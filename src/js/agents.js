/* ===== js/agents.js ===== */
/* ============================================================
   BatiChif v6 — les 10 agents métier
   Chacun lit le plan analysé (pièces, murs, ouvertures) et le
   descriptif, puis produit le métré de son lot : ouvrages,
   quantités, prix unitaires, détail par pièce et questions.
   ============================================================ */
window.App = window.App || {};

App.agents = (function () {
  'use strict';

  const C = () => App.core;
  const D = App.DATA;

  /* ---------------- utilitaires ---------------- */
  function prixRef(ref) {
    const p = C().getProjet().postes.find(x => x.ref === ref);
    return p ? C().num(p.pu) : 0;
  }
  function ligne(ref, qte, designation) {
    const p = C().getProjet().postes.find(x => x.ref === ref) || {};
    const pu = C().num(p.pu);
    return {
      id: C().uid(),
      ref: ref,
      designation: designation || p.designation || ref,
      unite: p.unite || '',
      qte: C().round3(qte),
      pu: pu,
      total: C().round3(qte * pu)
    };
  }
  function ouvrage(agentId, lotId, designation, lignes, detail, duree) {
    return {
      id: C().uid(),
      agentId: agentId,
      lotId: lotId,
      designation: designation,
      type: 'detail',
      lignes: lignes.filter(l => l.qte > 0.0005),
      detail: detail || [],
      duree: duree || 1
    };
  }

  /* ---------------- contexte de lecture ----------------
     Nomme les pièces détectées à partir du descriptif et des
     surfaces, et pré-calcule les grandeurs utiles aux agents. */
  function contexte() {
    const p = C().getProjet();
    const a = p.analyse || {};
    const txt = ((p.descriptif || '') + ' ' + (p.cctp || '')).toLowerCase();
    const R = p.hypothese || D.REGLES;

    /* une pièce déjà nommée par le métré sur plan garde son nom et son type :
       les agents ne renomment pas un « Séjour » en « Cuisine » d'après sa surface */
    const pieces = (p.pieces || []).map(x => Object.assign({ _nom: !!(x.nom && x.type) }, x));
    pieces.sort((x, y) => y.surface - x.surface);

    const nbHumide = /salle de bain|sdb|salle d'eau/.test(txt) ? 1 : 0;
    const nbWC = /wc|toilettes/.test(txt) ? 1 : 0;
    const nbCuisine = /cuisine/.test(txt) ? 1 : 0;
    const nbChambres = (txt.match(/(\d+)\s*chambre/) || [])[1];
    const nbCh = nbChambres ? C().num(nbChambres) : Math.max(0, pieces.filter(x => x.surface >= 9).length);

    /* Affectation par ordre de priorité : Séjour, Cuisine, SDB, WC, chambres, divers */
    const prend = (cond, nom, type) => {
      const x = pieces.find(y => !y._nom && cond(y));
      if (x) { x._nom = true; x.nom = nom; x.type = type; }
      return !!x;
    };
    prend(y => y.surface >= 18, 'Séjour', 'seche');
    prend(y => y.surface >= 6 && y.surface < 16, 'Cuisine', 'humide');
    prend(y => y.surface >= 3.5 && y.surface < 9, 'Salle de bain', 'humide');
    prend(y => y.surface < 4, 'WC', 'humide');
    let iCh = 0;
    pieces.filter(y => !y._nom && y.surface >= 8).forEach(y => {
      if (iCh < nbCh) { iCh++; y._nom = true; y.nom = 'Chambre ' + iCh; y.type = 'seche'; }
    });
    let compteurPiece = 0;
    pieces.forEach(y => {
      if (y._nom) return;
      if (y.surface < 6) { y.nom = 'Dégagement'; y.type = 'circulation'; }
      else { compteurPiece++; y.nom = 'Pièce ' + compteurPiece; y.type = 'seche'; }
    });
    if (!pieces.length) {
      pieces.push({ id: C().uid(), nom: 'Séjour', type: 'seche', surface: 40, perimetre: 26, x: 0, y: 0, w: 0, h: 0 });
    }

    const surfacePlancher = pieces.reduce((s, x) => s + C().num(x.surface), 0);
    const surfaceEmprise = C().num(a.surfaceEmprise) || surfacePlancher;
    const mlMurs = C().num(a.mlMurs) || pieces.reduce((s, x) => s + C().num(x.perimetre), 0) * 0.8;
    const m2Murs = mlMurs * R.hauteurSousPlafond;
    const nbOuvertures = (a.ouvertures || []).length;
    const m2Humide = pieces.filter(x => x.type === 'humide').reduce((s, x) => s + x.surface, 0);
    const m2Seche = pieces.filter(x => x.type !== 'humide').reduce((s, x) => s + x.surface, 0);
    const parking = C().num((txt.match(/parking\s*(\d+)\s*m/) || [])[1]) || C().num((txt.match(/garage\s*(\d+)\s*m/) || [])[1]);
    const vrd = /vrd|réseau|reseaux|assainissement|eau pluviale|terrasse|parking|enrobé|enrobe/.test(txt);

    const questions = [];
    function question(titre, detail, propose) {
      questions.push({ titre: titre, detail: detail, propose: propose, niveau: 'question' });
    }
    if (a.confiance === 'faible' || a.confiance === 'nulle') {
      question('Échelle du plan incertaine', 'L\'épaisseur de mur n\'a pas pu être mesurée : les surfaces sont approchées.', 'Calibrer l\'échelle ou saisir une dimension connue');
    }
    if (!nbOuvertures) {
      question('Aucune ouverture détectée', 'Les portes et fenêtres n\'ont pas été repérées sur le plan.', 'Vérifier le tracé ou saisir le nombre d\'ouvertures');
    }
    if (parking && !pieces.some(x => x.type === 'terrasse' || /parking|garage/i.test(x.nom))) {
      question('Parking non localisé sur le plan', 'Le descriptif annonce ' + parking + ' m² de parking, sans zone extérieure détectée.', 'Vérifier le plan ou saisir la surface de chaussée');
    }
    if (/terrasse/.test(txt) && !pieces.some(x => /terrasse/i.test(x.nom))) {
      question('Terrasse non détectée', 'Le descriptif annonce une terrasse, absente du tracé.', 'Vérifier le plan ou préciser la surface');
    }
    if (pieces.length && pieces.length < 3) {
      question('Peu de pièces détectées', 'Seules ' + pieces.length + ' pièces ont été découpées : le plan est peut-être peu lisible.', 'Vérifier l\'échelle ou charger un plan plus net');
    }

    return {
      pieces: pieces, surfacePlancher: surfacePlancher, surfaceEmprise: surfaceEmprise,
      mlMurs: mlMurs, m2Murs: m2Murs, m3Murs: m2Murs * R.epaisseurMur,
      nbOuvertures: nbOuvertures, ouvertures: a.ouvertures || [],
      m2Humide: m2Humide, m2Seche: m2Seche, parking: parking, vrd: vrd,
      regles: R, txt: txt, questions: questions,
      analyse: a
    };
  }

  /* ---------------- les agents ---------------- */
  const AGENTS = {
    generatif: {
      nom: 'Général & installation', lot: '00', duree: 2,
      produire: (ctx) => {
        const perim = ctx.analyse.pxM
          ? 2 * (ctx.analyse.emprise.w / ctx.analyse.pxM + ctx.analyse.emprise.h / ctx.analyse.pxM)
          : ctx.pieces.reduce((s, p) => s + C().num(p.perimetre), 0);
        return [ouvrage('generatif', lotId('00'), 'Installation de chantier', [
          ligne('GEN01', 1, 'Installation de chantier'),
          ligne('GEN02', perim * 1.2, 'Clôture provisoire'),
          ligne('GEN03', 1, 'Raccordements provisoires'),
          ligne('GEN04', 1, 'Bornage / topographie')
        ], [], 2)];
      }
    },
    terrassements: {
      nom: 'Terrassements', lot: '01', duree: 3,
      produire: (ctx) => {
        const R = ctx.regles;
        const lignes = [
          ligne('TER01', ctx.surfaceEmprise * R.profondeurTerrassement, 'Terrassement en déblai'),
          ligne('TER03', ctx.surfaceEmprise, 'Nivellement / réglage'),
          ligne('GEN05', ctx.surfaceEmprise, 'Nettoyage & réception')
        ];
        return [ouvrage('terrassements', lotId('01'), 'Terrassement général', lignes, [], 3)];
      }
    },
    fondations: {
      nom: 'Fondations', lot: '02', duree: 4,
      produire: (ctx) => {
        const R = ctx.regles;
        const ml = ctx.mlMurs;
        const surfaceProprete = ml * R.largeurFondation;
        const beton = ml * R.largeurFondation * R.profondeurFondation;
        const lignes = [
          ligne('FND01', surfaceProprete, 'Béton de propreté 8 cm'),
          ligne('FND02', beton, 'Béton de fondations'),
          ligne('FND03', beton * 110, 'Ferraillage fondations'),
          ligne('FND04', ml * R.profondeurFondation * 2, 'Coffrage fondations'),
          ligne('FND05', surfaceProprete, 'Étanchéité fondations')
        ];
        return [ouvrage('fondations', lotId('02'), 'Fondations', lignes, [], 4)];
      }
    },
    gros_oeuvre: {
      nom: 'Gros œuvre', lot: '03', duree: 6,
      produire: (ctx) => {
        const R = ctx.regles;
        const m2 = ctx.m2Murs, m3 = ctx.m3Murs;
        const dalle = ctx.surfacePlancher;
        const detail = ctx.pieces.map(p => ({ piece: p.nom, qte: C().round3(p.surface), unite: 'm²' }));
        return [
          ouvrage('gros_oeuvre', lotId('03.1'), 'Murs & maçonnerie', [
            ligne('MUR01', m2, 'Murs en blocs béton'),
            ligne('MUR02', m3, 'Béton de murs'),
            ligne('MUR03', m3 * 100, 'Ferraillage murs'),
            ligne('MUR04', m2 * 2, 'Coffrage murs'),
            ligne('MUR05', ctx.nbOuvertures, 'Ouvertures (baies, seuils)')
          ], [], 4),
          ouvrage('gros_oeuvre', lotId('03.2'), 'Dalles & planchers', [
            ligne('DAL01', dalle * R.epaisseurDalle, 'Dalle béton'),
            ligne('DAL02', dalle * R.epaisseurDalle * 90, 'Ferraillage dalles'),
            ligne('DAL03', dalle, 'Chape / dalle surfacique')
          ], detail, 3)
        ];
      }
    },
    charpente: {
      nom: 'Charpente & couverture', lot: '04', duree: 5,
      produire: (ctx) => {
        const toit = ctx.surfaceEmprise * 1.15;
        const perim = ctx.analyse.pxM
          ? 2 * (ctx.analyse.emprise.w / ctx.analyse.pxM + ctx.analyse.emprise.h / ctx.analyse.pxM)
          : ctx.pieces.reduce((s, p) => s + C().num(p.perimetre), 0);
        return [ouvrage('charpente', lotId('04'), 'Charpente & couverture', [
          ligne('CHAR01', toit, 'Charpente traditionnelle'),
          ligne('COUV01', toit, 'Couverture tuiles'),
          ligne('COUV03', toit, 'Isolation toiture'),
          ligne('COUV02', perim, 'Zinguerie / gouttières')
        ], [], 5)];
      }
    },
    menuiseries: {
      nom: 'Menuiseries', lot: '05', duree: 3,
      produire: (ctx) => {
        const n = Math.max(ctx.nbOuvertures, ctx.pieces.length);
        const lignes = [
          ligne('MEN01', n, 'Menuiseries extérieures'),
          ligne('MEN03', n, 'Volets')
        ];
        const detail = ctx.ouvertures.slice(0, 12).map((o, i) => ({ piece: 'Ouverture ' + (i + 1), qte: C().round3(o.largeur), unite: 'ml' }));
        return [ouvrage('menuiseries', lotId('05'), 'Menuiseries & fermetures', lignes, detail, 3)];
      }
    },
    plomberie: {
      nom: 'Plomberie & sanitaire', lot: '06', duree: 4,
      produire: (ctx) => {
        const nbSDB = ctx.pieces.filter(p => /salle de bain|sdb/i.test(p.nom)).length || (/salle de bain|sdb/i.test(ctx.txt) ? 1 : 0);
        const nbWC = ctx.pieces.filter(p => /^WC/i.test(p.nom)).length || (/wc|toilettes/i.test(ctx.txt) ? 1 : 0);
        const lignes = [
          ligne('PLB02', nbSDB + nbWC, 'Appareils sanitaires'),
          ligne('PLB04', nbWC, 'WC'),
          ligne('PLB05', nbSDB + nbWC, 'Lavabo / lave-mains'),
          ligne('PLB06', nbSDB, 'Douche / baignoire'),
          ligne('PLB07', nbSDB, 'Chauffe-eau / ballon'),
          ligne('PLB08', ctx.mlMurs * 0.25, 'Tube Ø50 évacuation'),
          ligne('PLB09', ctx.mlMurs * 0.35, 'Tube Ø100 évacuation'),
          ligne('PLB10', ctx.mlMurs * 0.20, 'Tube Ø150 collecte'),
          ligne('PLB11', nbSDB * 4 + nbWC * 2, 'Coudes & accessoires')
        ];
        return [ouvrage('plomberie', lotId('06'), 'Plomberie & sanitaire', lignes, [], 4)];
      }
    },
    electricite: {
      nom: 'Électricité', lot: '06', duree: 4,
      produire: (ctx) => {
        let prises = 0, eclairage = 0;
        ctx.pieces.forEach(p => {
          const n = p.surface;
          const base = /chambre/.test(p.nom) ? ctx.regles.prisesChambre
            : /séjour|sejour/.test(p.nom) ? ctx.regles.prisesSejour
            : /cuisine/i.test(p.nom) ? ctx.regles.prisesCuisine
            : /bureau|pièce/.test(p.nom) ? ctx.regles.prisesBureau
            : ctx.regles.prisesCirculation;
          prises += Math.max(base, Math.round(n * ctx.regles.priseParM2));
          eclairage += Math.max(1, Math.round(n * ctx.regles.eclairageParM2));
        });
        const lignes = [
          ligne('ELC01', 1, 'Tableau électrique'),
          ligne('ELC03', prises, 'Prises électriques'),
          ligne('ELC04', ctx.pieces.length, 'Interrupteurs'),
          ligne('ELC05', eclairage, 'Points d\'éclairage'),
          ligne('ELC07', ctx.surfacePlancher * 2.2, 'Câble / gaine électrique')
        ];
        const detail = ctx.pieces.map(p => ({ piece: p.nom, qte: Math.max(1, Math.round(p.surface * ctx.regles.priseParM2)), unite: 'u' }));
        return [ouvrage('electricite', lotId('06'), 'Électricité', lignes, detail, 4)];
      }
    },
    cvc: {
      nom: 'CVC / VMC', lot: '06', duree: 2,
      produire: (ctx) => {
        const nbHum = ctx.pieces.filter(p => p.type === 'humide').length;
        const lignes = [
          ligne('CVC02', Math.max(1, nbHum), 'VMC / extraction'),
          ligne('CVC04', ctx.mlMurs * 0.30, 'Gaine technique')
        ];
        if (/clim|split|cvc|climatisation/i.test(ctx.txt)) {
          lignes.push(ligne('CVC03', Math.max(1, ctx.pieces.length), 'Climatiseurs / splits'));
        }
        if (/cvc|climatisation|ventilation/i.test(ctx.txt)) lignes.push(ligne('CVC01', 1, 'Climatisation / CVC'));
        return [ouvrage('cvc', lotId('06'), 'CVC / VMC', lignes, [], 2)];
      }
    },
    peinture: {
      nom: 'Peinture & revêtements', lot: '07', duree: 4,
      produire: (ctx) => {
        const m2Murs = ctx.m2Murs;
        const lignes = [
          ligne('END02', m2Murs, 'Enduit intérieur'),
          ligne('PEI01', m2Murs, 'Peinture murs'),
          ligne('PEI02', ctx.surfacePlancher, 'Peinture plafonds'),
          ligne('REV01', ctx.m2Seche, 'Revêtement de sol'),
          ligne('CAR01', ctx.m2Humide, 'Carrelage')
        ];
        const detail = ctx.pieces.map(p => ({ piece: p.nom, qte: C().round3(p.surface), unite: 'm²' }));
        return [ouvrage('peinture', lotId('07'), 'Peinture & revêtements', lignes, detail, 4)];
      }
    },
    vrd: {
      nom: 'VRD & réseaux', lot: '08', duree: 3,
      produire: (ctx) => {
        if (!ctx.vrd) return [];
        const ml = Math.max(ctx.mlMurs * 0.2, 10);
        const R = ctx.regles;
        const m3 = ml * R.largeurTranchee * R.profondeurTranchee;
        return [ouvrage('vrd', lotId('08'), 'Réseaux & branchements VRD', [
          ligne('VRD01', m3, 'Tranchée en déblai'),
          ligne('VRD02', ml, 'Canalisation Ø200'),
          ligne('VRD06', ml, 'Réseau eaux pluviales'),
          ligne('VRD03', Math.max(1, Math.round(ml / 15)), 'Regards béton'),
          ligne('VRD04', m3 * 0.85, 'Remblai de tranchées')
        ], [], 3)];
      }
    },
    chaussees: {
      nom: 'Chaussées & espaces verts', lot: '09', duree: 2,
      produire: (ctx) => {
        /* parking annoncé au descriptif, ou chaussée explicite (enrobé, parking, garage) */
        const park = ctx.parking || (/enrobé|enrobe|parking|garage/.test(ctx.txt) ? Math.max(20, ctx.parking) : 0);
        if (!park) return [];
        const lignes = [
          ligne('CHS01', park, 'Enrobé / chaussée'),
          ligne('CHS03', park * 0.6, 'Accotements / aire modulaire'),
          ligne('CHS02', Math.round(park / 3), 'Bordures et caniveaux'),
          ligne('ESP01', Math.round(ctx.surfaceEmprise * 0.25), 'Espaces verts / engazonnement')
        ];
        return [ouvrage('chaussees', lotId('09'), 'Chaussées & espaces verts', lignes, [], 2)];
      }
    },
    finitions: {
      nom: 'Finitions & réceptions', lot: '10', duree: 2,
      produire: (ctx) => {
        const lignes = [
          ligne('FIN01', 1, 'Essais, mise en service & réceptions'),
          ligne('FIN02', ctx.surfaceEmprise, 'Nettoyage fin de chantier'),
          ligne('FIN03', ctx.m2Murs, 'Reprises, retouches & finitions')
        ];
        if (ctx.vrd) lignes.push(ligne('FIN04', 1, 'Clôture & réception des réseaux (VRD)'));
        return [ouvrage('finitions', lotId('10'), 'Finitions & réceptions', lignes, [], 2)];
      }
    }
  };

  function lotId(code) {
    const l = C().lotParCode(code);
    return l ? l.id : null;
  }

  /* ---------------- API ---------------- */
  function liste() { return D.AGENTS; }

  function appliquer(id, ctx) {
    const a = AGENTS[id];
    if (!a) return [];
    return a.produire(ctx);
  }

  function toutGenerer() {
    const ctx = contexte();
    const ouvrages = [];
    D.AGENTS.forEach(a => {
      const res = AGENTS[a.id] && AGENTS[a.id].produire ? AGENTS[a.id].produire(ctx) : [];
      res.forEach(o => ouvrages.push(o));
    });
    return { ouvrages: ouvrages, contexte: ctx };
  }

  /* Pré-calcule les quantités affichées (murs, surfaces…) pour l'onglet Métré */
  function synthese(ctx) {
    ctx = ctx || contexte();
    return [
      ['Surface de plancher', C().fmt(ctx.surfacePlancher, 1) + ' m²', ctx.pieces.length + ' pièce(s)'],
      ['Emprise du bâti', C().fmt(ctx.surfaceEmprise, 1) + ' m²', 'surface hors murs'],
      ['Linéaire de murs', C().fmt(ctx.mlMurs, 1) + ' ml', C().fmt(ctx.m2Murs, 1) + ' m² de murs'],
      ['Ouvertures détectées', ctx.nbOuvertures + ' u', (ctx.ouvertures || []).reduce((s, o) => s + o.largeur, 0).toFixed(1) + ' ml'],
      ['Surface pièces sèches', C().fmt(ctx.m2Seche, 1) + ' m²', 'revêtements, peinture'],
      ['Surface pièces humides', C().fmt(ctx.m2Humide, 1) + ' m²', 'carrelage, sanitaire']
    ];
  }

  return { liste, appliquer, toutGenerer, contexte, synthese, AGENTS };
})();
