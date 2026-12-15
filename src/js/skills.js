/* ===== js/skills.js ============================================================
   BatiChif — registre des compétences métier

   Chaque compétence est décrite une seule fois dans src/data/competences/*.json,
   puis :
     • injectée ici par build.py (les fiches sont donc lisibles hors ligne) ;
     • exportée en skills/<id>/SKILL.md par scripts/generer_skills.py, au format
       ouvert Agent Skills (frontmatter name + description), pour être utilisée
       par n'importe quel agent (Claude Code, Copilot, Cursor, Codex, Gemini…).

   Dans la plateforme, une compétence fournit :
     • une méthode en étapes et des formules de métré ;
     • une liste de points de contrôle (bloquant / majeur / mineur) qui alimente
       l'audit du chiffrage (js/audit.js) ;
     • des ratios de contrôle et des questions à poser au client.
   ============================================================================ */
window.App = window.App || {};

App.skills = (function () {
  'use strict';

  const C = () => App.core;

  /* Rempli par build.py depuis src/data/competences/*.json */
  const COMPETENCES = /*__COMPETENCES__*/[];

  const ech = (s) => String(s == null ? '' : s)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

  /* ---------------- accès ---------------- */
  function liste() { return COMPETENCES; }
  function parId(id) { return COMPETENCES.find(c => c.id === id) || null; }
  function familles() {
    const vues = [];
    COMPETENCES.forEach(c => { if (vues.indexOf(c.famille) < 0) vues.push(c.famille); });
    return vues;
  }
  function parLot(code) {
    return COMPETENCES.filter(c => (c.lots || []).indexOf(code) >= 0);
  }

  /* ---------------- état dans le projet ----------------
     L'état vit dans le projet : il est donc sauvegardé, exporté en JSON et
     repris dans l'historique comme le reste du dossier. */
  function etatProjet() {
    const p = C() && C().getProjet();
    if (!p) return { appliquees: {}, coches: {} };
    if (!p.skills || typeof p.skills !== 'object') p.skills = { appliquees: {}, coches: {} };
    if (!p.skills.appliquees) p.skills.appliquees = {};
    if (!p.skills.coches) p.skills.coches = {};
    return p.skills;
  }
  function appliquee(id) { return !!etatProjet().appliquees[id]; }
  function basculer(id, valeur) {
    const e = etatProjet();
    const v = (valeur == null) ? !e.appliquees[id] : !!valeur;
    if (v) e.appliquees[id] = new Date().toISOString().slice(0, 10);
    else delete e.appliquees[id];
    C().sauver();
    return v;
  }
  function coche(id, index) { return !!(etatProjet().coches[id] || {})[index]; }
  function basculerPoint(id, index) {
    const e = etatProjet();
    const m = e.coches[id] = e.coches[id] || {};
    m[index] = !m[index];
    C().sauver();
    return m[index];
  }
  function avancement(id) {
    const c = parId(id);
    if (!c) return { faits: 0, total: 0, pct: 0 };
    const total = (c.controles || []).length;
    const faits = (c.controles || []).filter((_, i) => coche(id, i)).length;
    return { faits: faits, total: total, pct: total ? Math.round(faits * 100 / total) : 0 };
  }
  function appliqueesIds() { return Object.keys(etatProjet().appliquees); }
  function appliquees() { return appliqueesIds().map(parId).filter(Boolean); }

  /* Points de contrôle restant à traiter pour les compétences appliquées :
     consommé par js/audit.js */
  function pointsOuverts() {
    const res = [];
    appliquees().forEach(c => {
      (c.controles || []).forEach((ctrl, i) => {
        if (!coche(c.id, i)) {
          res.push({
            competence: c.id,
            competenceNom: c.nom,
            lot: (c.lots || [])[0],
            point: ctrl.point,
            gravite: ctrl.gravite,
            ref: ctrl.ref
          });
        }
      });
    });
    return res;
  }

  /* ---------------- application automatique ----------------
     Propose les compétences utiles d'après le descriptif, le CCTP et les lots
     effectivement chiffrés. Rien n'est appliqué sans validation explicite. */
  const INDICES = {
    'metre-plans': /plan|m[ée]tr|surface|niveau/,
    'terrassements': /terrass|d[ée]blai|remblai|plateforme|sous-sol|fouille/,
    'fondations-dtu13': /fondation|semelle|radier|longrine|infrastructure/,
    'beton-arme-dtu21': /b[ée]ton|voile|poteau|poutre|banch[ée]|plancher|structure/,
    'maconnerie-dtu20': /ma[cç]onnerie|bloc|brique|parpaing|cloison/,
    'dallages-planchers': /dallage|chape|plancher|hourdis|ragr[ée]age/,
    'charpente-couverture': /toiture|charpente|couverture|tuile|ardoise|zinguerie|rampant/,
    'etancheite-dtu43': / [ée]tanch[ée]|terrasse|toiture-terrasse|balcon|sous-sol/,
    'isolation-re2020': /isolation|isolant|re ?2020|thermique|comble|rampant/,
    'menuiseries-dtu36': /menuiserie|fen[êe]tre|porte|volet|baie|vitrage/,
    'facades-ravalement': /fa[cç]ade|enduit|ravalement|ite|bardage|peinture ext/,
    'revetements-sols': /carrelage|sol|fa[iï]ence|parquet|pvc|rev[êe]tement/,
    'peinture-finitions': /peinture|finition|laque|lissage|papier peint/,
    'plomberie-sanitaire': /plomberie|sanitaire|eau|wc|salle de bain|chauffe/,
    'cvc-ventilation': /chauffage|vmc|ventilation|clim|pac|pompe [àa] chaleur/,
    'electricite-nfc15100': /[ée]lectri|tableau|consuel|prise|[ée]clairage/,
    'courants-faibles-domotique': /courants faibles|rj45|domotique|alarme|r[ée]seau/,
    'accessibilite-pmr': /pmr|accessib|handicap|erp|rampe/,
    'planning-ordonnancement': /planning|d[ée]lai|calendrier/,
    'suivi-financier-chantier': /situation|marge|budget|avenant|travaux suppl/,
    'securite-sps': /s[ée]curit|sps|ppsps|[ée]chafaud/,
    'dechets-economie-circulaire': /d[ée]chet|benne|d[ée]molition|amiante|recyclage/,
    'sous-traitance-achats': /sous-trait|achat|fournisseur|n[ée]goci/,
    'ao-dce-analyse': /appel d'offres|dce|consultation|m[ée]moire technique|r[ée]ponse/,
    'dpgf-marche': /dpgf|bpu|bordereau|march[ée] public/,
    'chiffrage-dqe': /devis|dqe|chiffrage|estimation|prix/,
    'variantes-arbitrage': /variante|option|comparaison|arbitrage/
  };
  const FAMILLES_TECHNIQUES = ['Gros œuvre', 'Enveloppe', 'Second œuvre', 'Lots techniques'];
  const TOUJOURS = ['metre-plans', 'chiffrage-dqe', 'planning-ordonnancement'];

  function suggerees() {
    const p = C() && C().getProjet();
    if (!p) return [];
    const txt = ((p.descriptif || '') + ' ' + (p.cctp || '') + ' ' + (p.nom || '')).toLowerCase();
    /* lots réellement valorisés (montant > 0), et non simplement présents */
    const lotsChiffres = {};
    (p.ouvrages || []).forEach(o => {
      const l = p.lots.find(x => x.id === o.lotId);
      if (!l) return;
      const total = (o.lignes || []).reduce((s, x) => s + C().num(x.qte) * C().num(x.pu), 0);
      if (total > 0) lotsChiffres[l.code] = true;
    });
    return COMPETENCES.filter(c => {
      if (appliquee(c.id)) return false;
      if (TOUJOURS.indexOf(c.id) >= 0) return true;
      if (INDICES[c.id] && INDICES[c.id].test(txt)) return true;
      /* les compétences de production ne sont proposées que si la famille
         correspond à un lot réellement chiffré ; gestion, marché et sécurité
         ne le sont que sur indice textuel, pour ne pas noyer le dossier */
      const technique = FAMILLES_TECHNIQUES.indexOf(c.famille) >= 0;
      const parLot = (c.lots || []).some(code => lotsChiffres[code] && code !== '00');
      return technique && parLot;
    });
  }
  function appliquerSuggerees() {
    const s = suggerees();
    s.forEach(c => basculer(c.id, true));
    return s.length;
  }

  /* ---------------- exports ---------------- */
  function ficheMarkdown(c) {
    const L = [];
    L.push(`# ${c.nom}`);
    L.push('');
    L.push(`*${c.famille}* — lots ${(c.lots || []).join(', ')}`);
    L.push('');
    L.push(c.resume || '');
    L.push('');
    L.push('## Quand l\'utiliser');
    (c.quand || []).forEach(q => L.push('- ' + q));
    L.push('');
    L.push('## Méthode');
    (c.methode || []).forEach((m, i) => L.push(`${i + 1}. ${m}`));
    if ((c.formules || []).length) {
      L.push('');
      L.push('## Formules');
      L.push('');
      L.push('| Grandeur | Formule | Remarque |');
      L.push('| --- | --- | --- |');
      (c.formules || []).forEach(f => L.push(`| ${f.nom} | \`${f.expression}\` | ${f.note || ''} |`));
    }
    L.push('');
    L.push('## Points de contrôle');
    L.push('');
    L.push('| Gravité | Point | Référence |');
    L.push('| --- | --- | --- |');
    (c.controles || []).forEach(k => L.push(`| ${k.gravite} | ${k.point} | ${k.ref || ''} |`));
    if ((c.erreurs || []).length) {
      L.push('');
      L.push('## Erreurs fréquentes');
      (c.erreurs || []).forEach(e => L.push('- ' + e));
    }
    if ((c.questions || []).length) {
      L.push('');
      L.push('## Questions à poser');
      (c.questions || []).forEach(q => L.push('- ' + q));
    }
    if ((c.ratios || []).length) {
      L.push('');
      L.push('## Ratios de contrôle (indicatifs)');
      L.push('');
      L.push('| Poste | Valeur | Unité |');
      L.push('| --- | --- | --- |');
      (c.ratios || []).forEach(r => L.push(`| ${r.poste} | ${r.valeur} | ${r.unite || ''} |`));
      L.push('');
      L.push('*Ratios indicatifs, à remplacer par la base de prix de l\'entreprise.*');
    }
    if ((c.livrables || []).length) {
      L.push('');
      L.push('## Livrables');
      (c.livrables || []).forEach(l => L.push('- ' + l));
    }
    return L.join('\n');
  }

  function exportMarkdown() {
    const p = C().getProjet();
    const L = [`# Compétences mobilisées — ${p.nom}`, '', `Projet : ${p.nom}`, ''];
    appliquees().forEach(c => {
      L.push('---', '', ficheMarkdown(c), '');
      const a = avancement(c.id);
      L.push(`**Avancement des contrôles : ${a.faits}/${a.total} (${a.pct} %)**`, '');
    });
    return L.join('\n');
  }

  /* ---------------- rendu ---------------- */
  let filtre = { texte: '', famille: '', seulement: false };

  function rendre() {
    const zone = document.getElementById('tab-skills');
    if (!zone) return;
    const fam = familles();
    const q = filtre.texte.toLowerCase();
    const vues = COMPETENCES.filter(c => {
      if (filtre.famille && c.famille !== filtre.famille) return false;
      if (filtre.seulement && !appliquee(c.id)) return false;
      if (!q) return true;
      const sac = (c.nom + ' ' + c.famille + ' ' + c.resume + ' ' + (c.lots || []).join(' ')).toLowerCase();
      return sac.indexOf(q) >= 0;
    });
    const nbApp = appliqueesIds().length;

    zone.innerHTML = `
      <div class="carte">
        <div class="carte-titre">🧠 Compétences métier</div>
        <div class="hint">
          ${COMPETENCES.length} compétences disponibles, en format ouvert <b>Agent Skills</b> : chacune apporte sa méthode,
          ses formules, ses points de contrôle et ses ratios. Ce sont les mêmes fiches que le dépôt
          <code>skills/</code> — utilisables par un agent (Claude Code, Copilot, Cursor, Codex, Gemini) comme par un humain.
          <b>${nbApp}</b> compétence${nbApp > 1 ? 's' : ''} appliquée${nbApp > 1 ? 's' : ''} à ce projet.
        </div>
        <div class="rangée">
          <input id="sk-recherche" placeholder="Rechercher (ex. fondation, PMR, planning…)" value="${ech(filtre.texte)}" style="max-width:320px">
          <select id="sk-famille" style="max-width:260px">
            <option value="">Toutes les familles</option>
            ${fam.map(f => `<option value="${ech(f)}"${filtre.famille === f ? ' selected' : ''}>${ech(f)}</option>`).join('')}
          </select>
          <label class="sk-inline"><input type="checkbox" id="sk-seulement" ${filtre.seulement ? 'checked' : ''}> Seulement les appliquées</label>
          <button class="btn btn-grand btn-petit" id="sk-sugg">✨ Appliquer les suggestions</button>
          <button class="btn btn-petit" id="sk-export">⬇ Fiches (Markdown)</button>
        </div>
        ${nbApp ? `<div class="sk-barre"><div class="sk-barre-in" style="width:${Math.round(appliquees().reduce((s, c) => s + avancement(c.id).pct, 0) / (nbApp || 1))}%"></div></div>
        <div class="hint">Avancement moyen des contrôles des compétences appliquées.</div>` : ''}
      </div>

      <div class="sk-liste">
        ${vues.map(c => carte(c)).join('') || '<div class="carte hint">Aucune compétence ne correspond à ce filtre.</div>'}
      </div>
    `;

    const rech = zone.querySelector('#sk-recherche');
    rech.oninput = () => { filtre.texte = rech.value; rendre(); };
    const sel = zone.querySelector('#sk-famille');
    sel.onchange = () => { filtre.famille = sel.value; rendre(); };
    const seul = zone.querySelector('#sk-seulement');
    seul.onchange = () => { filtre.seulement = seul.checked; rendre(); };
    zone.querySelector('#sk-sugg').onclick = () => {
      const n = appliquerSuggerees();
      rendre();
      App.ui.toast(n ? (n + ' compétence' + (n > 1 ? 's' : '') + ' appliquée' + (n > 1 ? 's' : '') + ' au projet')
                      : 'Toutes les compétences pertinentes sont déjà appliquées');
    };
    zone.querySelector('#sk-export').onclick = () => {
      C().telecharger(C().getProjet().nom.replace(/[^\w\-]+/g, '_') + '-competences.md', exportMarkdown(), 'text/markdown', true);
      App.ui.toast('Fiches des compétences exportées');
    };

    zone.querySelectorAll('[data-appl]').forEach(b => {
      b.onclick = () => {
        const v = basculer(b.dataset.appl);
        App.ui.toast(v ? 'Compétence appliquée au projet' : 'Compétence retirée du projet');
        rendre();
      };
    });
    zone.querySelectorAll('[data-pt]').forEach(cb => {
      cb.onchange = () => {
        const [id, i] = cb.dataset.pt.split('|');
        basculerPoint(id, parseInt(i, 10));
        rendre();
      };
    });
    zone.querySelectorAll('[data-fiche]').forEach(b => {
      b.onclick = () => {
        const c = parId(b.dataset.fiche);
        if (!c) return;
        C().telecharger(c.id + '.md', ficheMarkdown(c), 'text/markdown', true);
        App.ui.toast('Fiche « ' + c.nom + ' » téléchargée');
      };
    });
  }

  function carte(c) {
    const est = appliquee(c.id);
    const a = avancement(c.id);
    const g = { bloquant: 'sk-g-bloquant', majeur: 'sk-g-majeur', mineur: 'sk-g-mineur' };
    return `
      <div class="sk-card${est ? ' sk-card-on' : ''}">
        <div class="sk-tete">
          <div class="sk-icone">${c.icone || '📘'}</div>
          <div class="sk-titres">
            <div class="sk-nom">${ech(c.nom)} <span class="sk-fam">${ech(c.famille)}</span></div>
            <div class="hint">${ech(c.resume)}</div>
            <div class="sk-lots">${(c.lots || []).map(l => `<span class="sk-lot">lot ${ech(l)}</span>`).join('')}</div>
          </div>
          <div class="sk-actions">
            <button class="btn btn-petit ${est ? '' : 'btn-grand'}" data-appl="${c.id}">${est ? '✓ Appliquée' : '+ Appliquer'}</button>
            <button class="btn btn-petit btn-gris" data-fiche="${c.id}">⬇ Fiche</button>
          </div>
        </div>
        ${est ? `
          <div class="sk-corps">
            <div class="sk-col">
              <div class="carte-sous">Méthode</div>
              <ol class="sk-etapes">${(c.methode || []).map(m => `<li>${ech(m)}</li>`).join('')}</ol>
            </div>
            <div class="sk-col">
              <div class="carte-sous">Points de contrôle — ${a.faits}/${a.total}</div>
              <div class="sk-checks">
                ${(c.controles || []).map((k, i) => `
                  <label class="sk-check ${g[k.gravite] || ''}">
                    <input type="checkbox" data-pt="${c.id}|${i}" ${coche(c.id, i) ? 'checked' : ''}>
                    <span>${ech(k.point)}<em>${k.gravite}${k.ref ? ' · ' + ech(k.ref) : ''}</em></span>
                  </label>`).join('')}
              </div>
              ${(c.formules || []).length ? `
                <div class="carte-sous">Formules</div>
                <table class="table">
                  ${(c.formules || []).map(f => `<tr><td><b>${ech(f.nom)}</b></td><td><code>${ech(f.expression)}</code></td></tr>`).join('')}
                </table>` : ''}
              ${(c.ratios || []).length ? `
                <div class="carte-sous">Ratios indicatifs</div>
                <table class="table">
                  ${(c.ratios || []).map(r => `<tr><td>${ech(r.poste)}</td><td>${ech(r.valeur)}</td><td>${ech(r.unite || '')}</td></tr>`).join('')}
                </table>` : ''}
            </div>
          </div>` : ''}
      </div>`;
  }

  return {
    liste, parId, familles, parLot, appliquee, basculer, appliquees, appliqueesIds,
    coche, basculerPoint, avancement, pointsOuverts, suggerees, appliquerSuggerees,
    ficheMarkdown, exportMarkdown, rendre, COMPETENCES
  };
})();
