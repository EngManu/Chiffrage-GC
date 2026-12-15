/* ===== js/audit.js ============================================================
   BatiChif — contrôle qualité du chiffrage

   Passe le dossier au crible avant qu'il ne sorte :
     • complétude       : lots, ouvrages, quantités, prix
     • arithmétique     : totaux, TVA, marges
     • cohérence métré  : ratios, lots annoncés et non chiffrés, doublons
     • marché           : mentions obligatoires, validité, garanties
     • planning         : durées, dates, jalons
     • compétences      : points de contrôle non traités (js/skills.js)

   Chaque constat porte une gravité, une action et une référence : l'audit
   n'est pas une note, c'est une liste de choses à faire.
   ============================================================================ */
window.App = window.App || {};

App.audit = (function () {
  'use strict';

  const C = () => App.core;
  const ech = (s) => String(s == null ? '' : s)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

  const POIDS = { bloquant: 12, majeur: 4, mineur: 1.5, info: 0 };
  let dernier = null;
  let filtre = '';

  /* ---------------- collecte ---------------- */
  function constat(o) {
    return {
      id: o.id,
      gravite: o.gravite || 'info',
      categorie: o.categorie || 'Général',
      titre: o.titre,
      constat: o.constat || '',
      action: o.action || '',
      ref: o.ref || '',
      lot: o.lot || null
    };
  }

  function lotsChiffres(p) {
    const res = {};
    (p.ouvrages || []).forEach(o => {
      const l = (p.lots || []).find(x => x.id === o.lotId);
      if (!l) return;
      const code = l.parent ? (p.lots.find(x => x.id === l.parent) || {}).code || l.code : l.code;
      const total = (o.lignes || []).reduce((s, x) => s + (C().num(x.qte) * C().num(x.pu)), 0);
      res[code] = (res[code] || 0) + total;
    });
    return res;
  }

  const SIGNAUX_LOT = {
    '01': /terrass|fouille|d[ée]blai/,
    '02': /fondation|semelle|radier|longrine/,
    '03': /ma[cç]onnerie|b[ée]ton|dalle|voile|plancher|bloc|brique/,
    '04': /toiture|couverture|charpente|tuile|[ée]tanch[ée]/,
    '05': /menuiserie|fen[êe]tre|porte|volet|baie/,
    '06': /plomberie|[ée]lectric|chauffage|vmc|ventilation|sanitaire|clim/,
    '07': /enduit|peinture|carrelage|isolant|isolation|revetement|rev[êe]tement/,
    '08': /vrd|r[ée]seau|assainissement|voirie/,
    '09': /chauss[ée]e|espace vert|cl[oô]ture/,
    '10': /nettoyage|r[ée]ception|finitions|essai/
  };

  function lancer() {
    const p = C() && C().getProjet();
    if (!p) return [];
    const R = [];
    const T = C().totaux();
    const surface = C().surfaceTotale();
    const lots = lotsChiffres(p);
    const dec = (n, d) => C().fmt(n, d == null ? 2 : d);

    /* --- 1. complétude --- */
    if (!(p.ouvrages || []).length) {
      R.push(constat({
        id: 'vide', gravite: 'bloquant', categorie: 'Complétude',
        titre: 'Aucun ouvrage chiffré',
        constat: 'Le dossier ne contient aucune ligne de chiffrage.',
        action: 'Lancer le chiffrage depuis le Dépôt (plan + descriptif) puis vérifier le métré.',
        ref: 'js/pipeline.js'
      }));
    }
    if (!surface) {
      R.push(constat({
        id: 'surface', gravite: 'majeur', categorie: 'Complétude',
        titre: 'Aucune surface de plancher renseignée',
        constat: 'Sans surface, les ratios de contrôle et les prix au m² ne peuvent pas être calculés.',
        action: 'Renseigner les pièces et leurs surfaces, ou importer un plan.',
        ref: 'js/plan.js'
      }));
    }
    (p.ouvrages || []).forEach(o => {
      if (!(o.lignes || []).length) {
        R.push(constat({
          id: 'ouvrage-vide-' + o.id, gravite: 'majeur', categorie: 'Complétude', lot: o.lotId,
          titre: 'Ouvrage sans ligne de prix : ' + o.designation,
          constat: 'Un ouvrage sans décomposition ne peut pas être contrôlé ni négocié.',
          action: 'Décomposer l\'ouvrage ou le supprimer.',
          ref: 'décomposition de prix'
        }));
      }
      (o.lignes || []).forEach(l => {
        if (C().num(l.pu) <= 0) {
          R.push(constat({
            id: 'pu0-' + l.id, gravite: 'bloquant', categorie: 'Prix', lot: o.lotId,
            titre: 'Prix unitaire à zéro : ' + (l.designation || l.ref),
            constat: `Quantité ${dec(l.qte, 3)} ${l.unite || ''} valorisée à 0.`,
            action: 'Renseigner un prix unitaire ou retirer la ligne.',
            ref: 'contrôle DQE'
          }));
        }
        if (C().num(l.qte) <= 0) {
          R.push(constat({
            id: 'qte0-' + l.id, gravite: 'mineur', categorie: 'Quantités', lot: o.lotId,
            titre: 'Quantité nulle : ' + (l.designation || l.ref),
            constat: 'Une ligne à quantité nulle alourdit le devis sans le valoriser.',
            action: 'Vérifier le métré ou supprimer la ligne.',
            ref: 'contrôle métré'
          }));
        }
      });
    });

    /* --- 2. arithmétique --- */
    const sommeLignes = (p.ouvrages || []).reduce((s, o) => s + (o.lignes || []).reduce((a, l) => a + C().num(l.qte) * C().num(l.pu), 0), 0);
    if (Math.abs(sommeLignes - T.brut) > 0.02) {
      R.push(constat({
        id: 'somme', gravite: 'bloquant', categorie: 'Arithmétique',
        titre: 'Le total ne correspond pas à la somme des lignes',
        constat: `Somme des lignes ${dec(sommeLignes)} € contre total brut ${dec(T.brut)} €.`,
        action: 'Recalculer le chiffrage (Régénérer) et vérifier les arrondis.',
        ref: 'contrôle arithmétique'
      }));
    }
    const tvaAttendue = T.ht * C().num(p.tva, 0) / 100;
    if (Math.abs(tvaAttendue - T.tva) > 0.02) {
      R.push(constat({
        id: 'tva-calcul', gravite: 'bloquant', categorie: 'Arithmétique',
        titre: 'TVA incohérente avec le taux du projet',
        constat: `TVA calculée ${dec(T.tva)} €, attendue ${dec(tvaAttendue)} € pour ${p.tva} %.`,
        action: 'Vérifier le taux de TVA et le calcul.',
        ref: 'CGI art. 279'
      }));
    }
    if ([0, 5.5, 10, 20].indexOf(C().num(p.tva, -1)) < 0) {
      R.push(constat({
        id: 'tva-taux', gravite: 'majeur', categorie: 'Fiscalité',
        titre: 'Taux de TVA inhabituel : ' + p.tva + ' %',
        constat: 'Les taux courants en travaux sont 20 %, 10 % et 5,5 %.',
        action: 'Vérifier la nature des travaux et le taux applicable.',
        ref: 'CGI art. 278 à 279-0 bis'
      }));
    }

    /* --- 3. marge et frais --- */
    const reg = p.reglages || {};
    if (C().num(reg.fraisChantier, 0) < 3) {
      R.push(constat({
        id: 'frais', gravite: 'majeur', categorie: 'Marge',
        titre: 'Frais de chantier très faibles : ' + dec(reg.fraisChantier, 2) + ' %',
        constat: 'Installation, conduite, protections et nettoyage sont rarement couverts sous 3 %.',
        action: 'Remonter les frais de chantier ou les intégrer explicitement dans les prix.',
        ref: 'Pratique économiste : 6 à 12 % du déboursé'
      }));
    }
    if (C().num(reg.benefice, 0) < 0) {
      R.push(constat({
        id: 'benefice-neg', gravite: 'bloquant', categorie: 'Marge',
        titre: 'Bénéfice négatif',
        constat: 'Le dossier est vendu sous son coût de revient.',
        action: 'Corriger le coefficient ou revoir les prix.',
        ref: 'contrôle de gestion'
      }));
    }
    if (C().num(reg.benefice, 0) > 40) {
      R.push(constat({
        id: 'benefice-haut', gravite: 'info', categorie: 'Marge',
        titre: 'Bénéfice élevé : ' + dec(reg.benefice, 2) + ' %',
        constat: 'Un taux de bénéfice supérieur à 40 % expose à un rejet ou à une négociation dure.',
        action: 'Vérifier que le prix reste défendable au regard du marché.',
        ref: 'retour d\'expérience'
      }));
    }
    if (T.ht > 0) {
      const marge = (T.ht - T.deb) / T.ht * 100;
      if (marge < 8) {
        R.push(constat({
          id: 'marge-faible', gravite: 'majeur', categorie: 'Marge',
          titre: 'Marge sur prix de vente faible : ' + dec(marge, 1) + ' %',
          constat: 'Après frais de chantier et bénéfice, la marge ne couvre pas les aléas courants.',
          action: 'Réviser les prix unitaires ou les coefficients.',
          ref: 'contrôle de gestion'
        }));
      }
    }

    /* --- 4. ratios de cohérence --- */
    if (surface > 0 && T.ht > 0) {
      const parM2 = T.ht / surface;
      const bornes = /r[ée]nov|r[ée]habilit|extension/i.test(p.descriptif || '') ? [700, 3200] : [1100, 3200];
      if (parM2 < bornes[0] || parM2 > bornes[1]) {
        R.push(constat({
          id: 'ratio-m2', gravite: 'majeur', categorie: 'Cohérence',
          titre: 'Prix au m² hors plage : ' + dec(parM2, 0) + ' €/m²',
          constat: `Plage de contrôle ${bornes[0]} à ${bornes[1]} €/m² pour ce type de projet (surface ${dec(surface, 2)} m²).`,
          action: 'Vérifier le métré, les surfaces et les prix unitaires ; justifier l\'écart si le projet est atypique.',
          ref: 'ratios indicatifs — à remplacer par votre base'
        }));
      }
    }
    const m2mur = (p.ouvrages || []).reduce((s, o) => s + (o.lignes || [])
      .filter(l => /^m2/.test(l.unite || '') && /mur|ma[cç]onnerie/i.test(l.designation || ''))
      .reduce((a, l) => a + C().num(l.qte), 0), 0);
    if (surface > 0 && m2mur > 0) {
      const r = m2mur / surface;
      if (r < 1.5 || r > 3.5) {
        R.push(constat({
          id: 'ratio-mur', gravite: 'mineur', categorie: 'Cohérence',
          titre: 'Ratio surface de murs / surface au sol hors plage : ' + dec(r, 2),
          constat: 'Pour un logement, ce ratio se situe le plus souvent entre 2,2 et 3,0.',
          action: 'Contrôler le métré des murs et la surface de plancher.',
          ref: 'ratio de métré'
        }));
      }
    }

    /* --- 5. lots annoncés mais non chiffrés --- */
    const texte = ((p.descriptif || '') + ' ' + (p.cctp || '')).toLowerCase();
    Object.keys(SIGNAUX_LOT).forEach(code => {
      if (SIGNAUX_LOT[code].test(texte) && !(lots[code] > 0)) {
        const lot = (p.lots || []).find(l => l.code === code);
        R.push(constat({
          id: 'lot-manquant-' + code, gravite: 'majeur', categorie: 'Complétude', lot: code,
          titre: 'Lot annoncé et non chiffré : ' + (lot ? lot.nom : code),
          constat: 'Le descriptif mentionne ce poste mais aucune ligne de prix ne le couvre.',
          action: 'Chiffrer le lot ou l\'exclure explicitement du devis.',
          ref: 'contrôle de complétude'
        }));
      }
    });

    /* --- 6. doublons --- */
    const vus = {};
    (p.ouvrages || []).forEach(o => {
      const cle = (o.designation || '').toLowerCase().replace(/\s+/g, ' ').trim();
      if (!cle) return;
      if (vus[cle]) {
        R.push(constat({
          id: 'doublon-' + o.id, gravite: 'mineur', categorie: 'Cohérence', lot: o.lotId,
          titre: 'Ouvrage en doublon : ' + o.designation,
          constat: 'La même désignation apparaît plusieurs fois dans le dossier.',
          action: 'Fusionner ou différencier les deux ouvrages.',
          ref: 'contrôle DQE'
        }));
      }
      vus[cle] = true;
    });

    /* --- 7. mentions du devis --- */
    const tr = (App.profil && App.profil.charger && (App.profil.charger() || {}).trame) || {};
    const mentions = {
      assurance: /d[ée]cennale|assurance/i,
      validite: /valable|validit[ée]/i,
      acompte: /acompte|situation/i,
      delai: /d[ée]lai/i,
      garantie: /garantie/i
    };
    const sac = JSON.stringify(tr).toLowerCase();
    Object.keys(mentions).forEach(k => {
      if (!mentions[k].test(sac)) {
        R.push(constat({
          id: 'mention-' + k, gravite: 'majeur', categorie: 'Marché',
          titre: 'Mention manquante au devis : ' + k,
          constat: 'La trame documentaire ne contient pas cette mention.',
          action: 'Compléter la trame dans l\'onglet Profil (assurance décennale, validité, acompte, délai, garanties).',
          ref: 'NF P 03-001 / loi 71-584'
        }));
      }
    });

    /* --- 8. planning --- */
    const pl = p.planning || {};
    const taches = pl.taches || [];
    if (taches.length) {
      const maxFin = Math.max.apply(null, taches.map(t => C().num(t.fin, 0)));
      const sansDuree = taches.filter(t => C().num(t.duree, 0) <= 0).length;
      if (sansDuree) {
        R.push(constat({
          id: 'planning-duree', gravite: 'mineur', categorie: 'Planning',
          titre: sansDuree + ' tâche(s) sans durée',
          constat: 'Une tâche sans durée ne peut pas être suivie.',
          action: 'Renseigner les durées ou relancer la génération du planning.',
          ref: 'js/planning.js'
        }));
      }
      if (maxFin > 0) {
        const fin = new Date();
        fin.setDate(fin.getDate() + maxFin);
        R.push(constat({
          id: 'planning-fin', gravite: 'info', categorie: 'Planning',
          titre: 'Fin de chantier prévisionnelle : ' + fin.toLocaleDateString('fr-FR'),
          constat: `${taches.length} tâches planifiées sur ${maxFin} jours ouvrés.`,
          action: 'Vérifier la compatibilité avec le délai contractuel et les pénalités.',
          ref: 'CCAP'
        }));
      }
    } else {
      R.push(constat({
        id: 'planning-vide', gravite: 'mineur', categorie: 'Planning',
        titre: 'Aucun planning généré',
        constat: 'Le dossier peut être chiffré sans planning, mais pas piloté.',
        action: 'Générer le planning depuis l\'onglet Planning après le chiffrage.',
        ref: 'js/planning.js'
      }));
    }

    /* --- 9. compétences -------------------------------------------------
       Les points de contrôle métier ne sont pas des anomalies : ce sont des
       vérifications à faire. Ils sont donc rendus à part (points()), et le
       score ne retient qu'un seul constat agrégé — sinon une checkliste de
       150 lignes écraserait la note et l'audit deviendrait inutile. */
    if (App.skills) {
      const app = App.skills.appliquees();
      if (!app.length) {
        R.push(constat({
          id: 'skills-vide', gravite: 'majeur', categorie: 'Compétence',
          titre: 'Aucune compétence métier appliquée',
          constat: 'Le dossier n\'est pas passé au crible d\'une méthode métier.',
          action: 'Ouvrir l\'onglet Compétences et appliquer les suggestions.',
          ref: 'js/skills.js'
        }));
      } else {
        let total = 0, faits = 0;
        app.forEach(c => { const a = App.skills.avancement(c.id); total += a.total; faits += a.faits; });
        const pct = total ? Math.round(faits * 100 / total) : 0;
        if (total && pct < 50) {
          R.push(constat({
            id: 'skills-a-traiter', gravite: 'majeur', categorie: 'Compétence',
            titre: 'Points de contrôle métier non traités : ' + (total - faits) + ' sur ' + total,
            constat: pct + ' % des vérifications des compétences appliquées sont faites (' +
              app.length + ' compétences mobilisées).',
            action: 'Ouvrir l\'onglet Compétences et cocher les points au fur et à mesure des vérifications.',
            ref: 'js/skills.js'
          }));
        }
        if (app.length < 3) {
          R.push(constat({
            id: 'skills-peu', gravite: 'mineur', categorie: 'Compétence',
            titre: 'Peu de compétences mobilisées : ' + app.length,
            constat: 'Un dossier complet mobilise en général le métré, le chiffrage et les lots techniques présents.',
            action: 'Vérifier les suggestions proposées dans l\'onglet Compétences.',
            ref: 'js/skills.js'
          }));
        }
      }
    }

    return classer(R);
  }

  function classer(R) {
    const ordre = { bloquant: 0, majeur: 1, mineur: 2, info: 3 };
    return R.sort((a, b) => (ordre[a.gravite] - ordre[b.gravite]) || a.categorie.localeCompare(b.categorie));
  }

  function score(R) {
    const R2 = R || dernier || [];
    let s = 100;
    R2.forEach(c => { s -= POIDS[c.gravite] || 0; });
    return Math.max(0, Math.round(s));
  }
  /* La mention dépend d'abord de la gravité des constats, le score n'étant
     qu'un indicateur : un seul « bloquant » interdit la diffusion, même si
     le score reste élevé. */
  function mention(s, R) {
    const c = R ? compte(R) : null;
    if (c) {
      if (c.bloquant > 0) return { note: 'D', libelle: 'Non diffusable en l\'état', classe: 'ko' };
      if (c.majeur >= 3) return { note: 'C', libelle: 'Trous à combler', classe: 'alerte' };
      if (c.majeur > 0) return { note: 'B', libelle: 'À vérifier avant envoi', classe: 'info' };
      if (c.mineur > 0) return { note: 'B', libelle: 'Bon état, points mineurs', classe: 'info' };
      return { note: 'A', libelle: 'Prêt à diffuser', classe: 'ok' };
    }
    if (s >= 90) return { note: 'A', libelle: 'Prêt à diffuser', classe: 'ok' };
    if (s >= 75) return { note: 'B', libelle: 'À vérifier avant envoi', classe: 'info' };
    if (s >= 60) return { note: 'C', libelle: 'Trous à combler', classe: 'alerte' };
    return { note: 'D', libelle: 'Non diffusable en l\'état', classe: 'ko' };
  }
  function compte(R) {
    const c = { bloquant: 0, majeur: 0, mineur: 0, info: 0 };
    (R || []).forEach(x => { c[x.gravite] = (c[x.gravite] || 0) + 1; });
    return c;
  }

  /* Points de contrôle restant à traiter, groupés par compétence :
     affichés à part des constats, sans effet sur le score. */
  function points() {
    if (!App.skills) return [];
    const par = {};
    App.skills.pointsOuverts().forEach(pt => {
      (par[pt.competence] = par[pt.competence] || { nom: pt.competenceNom, lot: pt.lot, items: [] }).items.push(pt);
    });
    return Object.keys(par).map(k => ({ id: k, nom: par[k].nom, lot: par[k].lot, items: par[k].items }));
  }

  /* ---------------- exports ---------------- */
  function rapportMarkdown(R) {
    R = R || dernier || [];
    const p = C().getProjet();
    const T = C().totaux();
    const s = score(R);
    const m = mention(s, R);
    const c = compte(R);
    const L = [];
    L.push('# Audit du chiffrage — ' + p.nom);
    L.push('');
    L.push(`Score de préparation : **${s}/100 (${m.note})** — ${m.libelle}`);
    L.push('');
    L.push(`Total HT ${C().fmt(T.ht)} € · TVA ${C().fmt(T.tva)} € · TTC ${C().fmt(T.ttc)} € · ${C().fmt(C().surfaceTotale())} m²`);
    L.push('');
    L.push(`Constats : ${c.bloquant} bloquant(s), ${c.majeur} majeur(s), ${c.mineur} mineur(s), ${c.info} information(s).`);
    L.push('');
    L.push('| Gravité | Catégorie | Constat | Action | Référence |');
    L.push('| --- | --- | --- | --- | --- |');
    R.forEach(x => L.push(`| ${x.gravite} | ${x.categorie} | ${x.titre} | ${x.action} | ${x.ref} |`));
    L.push('');
    L.push('*Audit automatique : il vérifie la cohérence, pas la justesse des prix ni la conformité réglementaire. Une relecture humaine reste indispensable.*');
    return L.join('\n');
  }
  function rapportCSV(R) {
    R = R || dernier || [];
    const lignes = ['gravite;categorie;titre;constat;action;reference'];
    R.forEach(x => lignes.push([x.gravite, x.categorie, x.titre, x.constat, x.action, x.ref]
      .map(v => '"' + String(v == null ? '' : v).replace(/"/g, '""') + '"').join(';')));
    return '\ufeff' + lignes.join('\r\n');
  }

  /* ---------------- rendu ---------------- */
  function rendre() {
    const zone = document.getElementById('tab-audit');
    if (!zone) return;
    dernier = lancer();
    const R = filtre ? dernier.filter(x => x.gravite === filtre) : dernier;
    const s = score(dernier);
    const m = mention(s, dernier);
    const c = compte(dernier);

    zone.innerHTML = `
      <div class="carte">
        <div class="audit-tete">
          <div class="audit-score audit-${m.classe}">
            <b>${s}</b><span>/100</span>
            <em>${m.note} — ${m.libelle}</em>
          </div>
          <div class="audit-paves">
            ${['bloquant', 'majeur', 'mineur', 'info'].map(g => `
              <button class="audit-pave audit-p-${g}${filtre === g ? ' on' : ''}" data-grav="${g}">
                <b>${c[g] || 0}</b><span>${g}${(c[g] || 0) > 1 ? 's' : ''}</span>
              </button>`).join('')}
          </div>
          <div class="audit-actions">
            <button class="btn btn-petit" id="au-relancer">↻ Relancer l'audit</button>
            <button class="btn btn-petit" id="au-md">⬇ Rapport (Markdown)</button>
            <button class="btn btn-petit" id="au-csv">⬇ Constats (CSV)</button>
          </div>
        </div>
        <div class="hint">
          L'audit contrôle la <b>cohérence</b> du dossier : complétude des lots, prix à zéro, totaux et TVA,
          ratios, mentions du devis, planning et points de contrôle des compétences appliquées.
          Il ne juge pas la justesse des prix : celle-ci relève de votre base et de votre expérience.
        </div>
      </div>

      ${(() => {
        const pts = points();
        if (!pts.length) return '';
        const n = pts.reduce((s, g) => s + g.items.length, 0);
        return `<details class="carte audit-details">
          <summary>✅ Points de contrôle métier à traiter — ${n} point${n > 1 ? 's' : ''} sur ${pts.length} compétence${pts.length > 1 ? 's' : ''}</summary>
          <div class="hint" style="margin:8px 0 12px">Ces vérifications ne pèsent pas sur le score : ce sont les cases à cocher de l'onglet Compétences.</div>
          ${pts.map(g => `
            <div class="audit-groupe">
              <div class="carte-sous">${ech(g.nom)}${g.lot ? ' · lot ' + ech(g.lot) : ''}</div>
              ${g.items.map(pt => `<div class="audit-pt audit-i-${pt.gravite}">
                <b>${pt.gravite}</b> ${ech(pt.point)}${pt.ref ? `<em>${ech(pt.ref)}</em>` : ''}</div>`).join('')}
            </div>`).join('')}
        </details>`;
      })()}

      ${R.length ? `<div class="audit-liste">
        ${R.map(x => `
          <div class="audit-item audit-i-${x.gravite}">
            <div class="audit-grav">${x.gravite}</div>
            <div class="audit-corps">
              <div class="audit-titre">${ech(x.titre)}</div>
              ${x.constat ? `<div class="audit-detail">${ech(x.constat)}</div>` : ''}
              ${x.action ? `<div class="audit-action">→ ${ech(x.action)}</div>` : ''}
              <div class="audit-meta">${ech(x.categorie)}${x.ref ? ' · ' + ech(x.ref) : ''}</div>
            </div>
          </div>`).join('')}
      </div>` : `<div class="carte arb arb-ok"><div class="arb-titre">Aucun constat sur ce filtre</div>
        <div class="arb-detail">Le dossier ne présente pas de point ouvert pour cette gravité.</div></div>`}
    `;

    zone.querySelectorAll('[data-grav]').forEach(b => {
      b.onclick = () => { filtre = (filtre === b.dataset.grav) ? '' : b.dataset.grav; rendre(); };
    });
    zone.querySelector('#au-relancer').onclick = () => { filtre = ''; rendre(); App.ui.toast('Audit relancé : ' + score(dernier) + '/100'); };
    zone.querySelector('#au-md').onclick = () => {
      C().telecharger(C().getProjet().nom.replace(/[^\w\-]+/g, '_') + '-audit.md', rapportMarkdown(dernier), 'text/markdown', true);
      App.ui.toast('Rapport d\'audit exporté');
    };
    zone.querySelector('#au-csv').onclick = () => {
      C().telecharger(C().getProjet().nom.replace(/[^\w\-]+/g, '_') + '-audit.csv', rapportCSV(dernier), 'text/csv', true);
      App.ui.toast('Constats exportés en CSV');
    };
  }

  return { lancer, points, score, mention, compte, rapportMarkdown, rapportCSV, rendre };
})();
