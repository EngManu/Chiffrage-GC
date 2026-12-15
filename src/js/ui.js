/* ===== js/ui.js ===== */
/* ============================================================
   BatiChif v6 — interface
   Dépôt · Métré · Chiffrage · Arbitrage · Planning · Documents
   ============================================================ */
window.App = window.App || {};

App.ui = (function () {
  'use strict';

  const C = () => App.core;
  const ech = (s) => String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  const D = App.DATA;

  let planEnAttente = null;   // {fichier, charge, analyse}
  let toastTimer = null;

  function toast(msg, erreur) {
    let t = document.getElementById('toast');
    if (!t) {
      t = document.createElement('div');
      t.id = 'toast';
      document.body.appendChild(t);
    }
    t.textContent = msg;
    t.className = 'toast' + (erreur ? ' toast-erreur' : '');
    t.classList.add('toast-visible');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => t.classList.remove('toast-visible'), 3200);
  }

  /* ---------------- header ---------------- */
  function majHeader() {
    const p = C().getProjet();
    const T = C().totaux();
    const nom = document.getElementById('nom-projet');
    if (nom) nom.value = p.nom;
    const tot = document.getElementById('total-ht');
    if (tot) tot.textContent = C().fmt(T.ht, 2) + ' € HT';
    const ttc = document.getElementById('total-ttc');
    if (ttc) ttc.textContent = C().fmt(T.ttc, 2) + ' € TTC';
  }

  /* ---------------- Dépôt ---------------- */
  function renderDepot() {
    const zone = document.getElementById('tab-depot');
    if (!zone) return;
    const p = C().getProjet();
    zone.innerHTML = `
      <div class="depot-hero">
        <div>
          <div class="depot-titre">Le chiffrage du BTP, automatisé.</div>
          <div class="depot-sous">Déposez votre plan, décrivez le projet : les agents lisent, mesurent et chiffrent. Vous gardez le contrôle.</div>
        </div>
        <div class="depot-actions">
          <button class="btn btn-grand" id="dp-lancer">▶ Lancer le chiffrage</button>
          <button class="btn" id="dp-demo">🧪 Plan de démonstration</button>
        </div>
      </div>

      <div class="grille-depot">
        <div class="carte">
          <div class="carte-titre">1 · Le plan</div>
          <div class="depot-zone" id="dp-zone" tabindex="0">
            <div class="depot-zone-icone">📐</div>
            <div class="depot-zone-txt">Glissez votre plan ici<br><span class="hint">PNG, JPG ou PDF — un plan de plusieurs pages : choisissez la page à mesurer</span></div>
            <button class="btn" id="dp-choisir">📂 Choisir un plan</button>
            <input type="file" id="dp-fichier" accept="image/*,.pdf" style="display:none">
          </div>
          <div id="dp-apercu"></div>
          <div class="grille-2" style="margin-top:10px">
            <label>Échelle (px / m) — auto si vide<input type="number" step="0.5" id="dp-pxm" placeholder="auto"></label>
            <label>&nbsp;<button class="btn btn-gris btn-petit" id="dp-effacer-plan">Retirer le plan</button></label>
          </div>
        </div>

        <div class="carte">
          <div class="carte-titre">2 · Le projet</div>
          <label>Nom du projet<input id="dp-nom" value="${ech(p.nom)}"></label>
          <label>Descriptif / CCTP<textarea id="dp-descriptif" rows="6" placeholder="maison 120 m², 3 chambres, parking 20 m², murs béton banché, toiture tuile, VRD…">${ech(p.descriptif)}</textarea></label>
          <label>Pièces écrites (CCTP)<textarea id="dp-cctp" rows="3" placeholder="Salon, Séjour, Cuisine, 3 chambres, SDB, WC…">${ech(p.cctp)}</textarea></label>
          <div class="hint">Les agents lisent le descriptif pour nommer les pièces et pré-remplir les hypothèses.</div>
        </div>
      </div>

      <div class="carte">
        <div class="carte-titre">3 · Lancement</div>
        <div class="depot-etapes" id="dp-etapes"></div>
        <div class="pil-progres" id="dp-barre-zone"><div class="pil-barre" id="dp-barre"></div></div>
        <div class="rangée">
          <button class="btn btn-grand" id="dp-lancer-2">▶ Lancer le chiffrage</button>
          <button class="btn" id="dp-pdf">📄 Dossier complet → PDF</button>
          <button class="btn" id="dp-excel">📊 Classeur Excel</button>
        </div>
        <div class="depot-arbitrages" id="dp-arbitrages"></div>
      </div>

      <div class="carte">
        <div class="carte-titre">Historique des chiffrages & portefeuille</div>
        <p class="hint">Chaque chiffrage est archivé : reprenez-le à tout moment, lancez des chiffrages différents,
        cochez plusieurs projets pour produire un document d'analyse & synthèse unique.</p>
        <div class="rangée">
          <button class="btn" id="dp-nouveau">＋ Nouveau projet</button>
          <button class="btn" id="dp-analyse">📊 Analyse & synthèse → PDF</button>
          <button class="btn btn-gris" id="dp-analyse-xls">📊 Analyse → Excel</button>
          <button class="btn btn-gris" id="dp-hist-vide">🗑 Vider</button>
        </div>
        <div id="dp-historique" class="liste-lots"></div>
      </div>`;

    const zoneDrop = zone.querySelector('#dp-zone');
    const champ = zone.querySelector('#dp-fichier');
    zone.querySelector('#dp-choisir').onclick = () => champ.click();
    zoneDrop.onclick = (e) => { if (e.target === zoneDrop) champ.click(); };
    champ.onchange = (e) => { if (e.target.files[0]) choisirPlan(e.target.files[0]); };
    zoneDrop.ondragover = (e) => { e.preventDefault(); zoneDrop.classList.add('depot-zone-actif'); };
    zoneDrop.ondragleave = () => zoneDrop.classList.remove('depot-zone-actif');
    zoneDrop.ondrop = (e) => {
      e.preventDefault(); zoneDrop.classList.remove('depot-zone-actif');
      const f = e.dataTransfer.files && e.dataTransfer.files[0];
      if (f) choisirPlan(f);
    };
    zone.querySelector('#dp-effacer-plan').onclick = () => { planEnAttente = null; renderDepot(); };

    zone.querySelector('#dp-lancer').onclick = () => lancer(false);
    zone.querySelector('#dp-lancer-2').onclick = () => lancer(false);
    zone.querySelector('#dp-demo').onclick = () => { planEnAttente = null; renderDepot(); lancer(true); };
    zone.querySelector('#dp-pdf').onclick = () => App.docs.exporterPDF(App.pipeline.dossierComplet(true), p.nom);
    zone.querySelector('#dp-excel').onclick = () => App.excel.telecharger(App.excel.classeurProjet(), p.nom);
    zone.querySelector('#dp-nom').oninput = (e) => { p.nom = e.target.value; C().sauver(); majHeader(); };

    /* -------- historique & portefeuille -------- */
    const hist = App.historique.liste();
    const zoneHist = zone.querySelector('#dp-historique');
    zoneHist.innerHTML = hist.length ? hist.map(s => {
      const coche = App.historique.selectionIds().indexOf(s.id) >= 0;
      return `<div class="lot-ligne hist-ligne">
        <input type="checkbox" class="hist-check" data-hist="${ech(s.id)}"${coche ? ' checked' : ''} title="Inclure dans l'analyse & synthèse">
        <div class="hist-corps">
          <b>${ech(s.nom)}</b>
          <div class="hint">${ech(App.historique.dateFr(s.date))} · ${C().fmt(s.surface, 1)} m² · ${s.nbPieces} pièce(s) · ${s.nbOuvrages} ouvrage(s) · ${s.nbLots} lot(s)</div>
        </div>
        <span class="lot-total">${C().fmt(s.ht, 2)} €</span>
        <button class="btn btn-petit" data-reprendre="${ech(s.id)}">Reprendre</button>
        <button class="btn btn-petit btn-gris" data-pdf="${ech(s.id)}">PDF</button>
        <button class="btn btn-petit btn-gris" data-suppr="${ech(s.id)}" title="Supprimer ce chiffrage">✕</button>
      </div>`;
    }).join('') : '<p class="hint">Aucun chiffrage archivé pour le moment. Lancez le chiffrage : il sera conservé ici.</p>';

    zoneHist.querySelectorAll('.hist-check').forEach(c => {
      c.onchange = () => { App.historique.basculerSelection(c.dataset.hist); majAnalyse(); };
    });
    zoneHist.querySelectorAll('[data-reprendre]').forEach(b => {
      b.onclick = () => {
        const s = App.historique.reprendre(b.dataset.reprendre);
        if (s) { toast('Projet repris : ' + s.nom); activerTab('depot'); }
      };
    });
    zoneHist.querySelectorAll('[data-pdf]').forEach(b => {
      b.onclick = () => {
        const s = App.historique.prendre(b.dataset.pdf);
        if (!s) return;
        App.core.reinitialiser(JSON.parse(JSON.stringify(s.projet)));
        App.docs.exporterPDF(App.pipeline.dossierComplet(true), s.nom);
      };
    });
    zoneHist.querySelectorAll('[data-suppr]').forEach(b => {
      b.onclick = () => {
        App.historique.supprimer(b.dataset.suppr);
        App.historique.selectionner(App.historique.selectionIds().filter(x => x !== b.dataset.suppr));
        renderDepot(); toast('Chiffrage supprimé de l\'historique');
      };
    });

    zone.querySelector('#dp-nouveau').onclick = () => {
      App.historique.nouveauProjet();
      toast('Nouveau projet vierge — déposez un plan pour chiffrer');
      activerTab('depot');
    };
    zone.querySelector('#dp-analyse').onclick = () => {
      const ids = App.historique.selectionIds();
      const tous = hist.map(x => x.id);
      if (!tous.length) { toast('Aucun projet archivé à analyser', true); return; }
      App.docs.exporterPDF(App.historique.documentAnalyse(ids.length ? ids : tous), 'Analyse & synthèse');
    };
    zone.querySelector('#dp-analyse-xls').onclick = () => {
      const ids = App.historique.selectionIds();
      const tous = hist.map(x => x.id);
      if (!tous.length) { toast('Aucun projet archivé à analyser', true); return; }
      App.excel.telecharger(App.historique.classeurPortefeuille(ids.length ? ids : tous), 'Portefeuille');
    };
    zone.querySelector('#dp-hist-vide').onclick = () => {
      if (!hist.length) return;
      App.historique.supprimerTout(); App.historique.selectionner([]);
      renderDepot(); toast('Historique vidé');
    };
    majAnalyse();
  }

  function majAnalyse() {
    const n = App.historique.selectionIds().length;
    const btn = document.getElementById('dp-analyse');
    if (btn) btn.textContent = n ? ('📊 Analyse & synthèse → PDF (' + n + ' projet' + (n > 1 ? 's' : '') + ')') : '📊 Analyse & synthèse → PDF';
  }

  function choisirPlan(fichier) {
    const apercu = document.getElementById('dp-apercu');
    apercu.innerHTML = '<div class="hint">Lecture du plan…</div>';
    App.plan.chargerImage(fichier).then(charge => {
      const pxm = C().num(document.getElementById('dp-pxm').value, 0);
      const analyse = App.plan.analyser(charge.image, { pxM: pxm });
      planEnAttente = { fichier: fichier, charge: charge, analyse: analyse };
      apercu.innerHTML = `
        <div class="depot-analyse">
          <div><b>${ech(fichier.name)}</b><div class="hint">${charge.largeur} × ${charge.hauteur} px · ${analyse.confiance === 'bonne' ? 'échelle calée sur les murs' : 'échelle approchée'}</div></div>
          <div class="depot-chiffres">
            <div><b>${analyse.piecesBrutes.length}</b><span>pièces</span></div>
            <div><b>${analyse.nbMurs}</b><span>murs</span></div>
            <div><b>${analyse.ouvertures.length}</b><span>ouvertures</span></div>
            <div><b>${C().fmt(analyse.surfaceEmprise, 1)}</b><span>m² emprise</span></div>
          </div>
        </div>
        <canvas id="dp-canvas" class="depot-canvas"></canvas>`;
      App.plan.dessinerRepérage(apercu.querySelector('#dp-canvas'), analyse, analyse.piecesBrutes.map((x, i) => ({
        x: x.x, y: x.y, w: x.w, h: x.h, surface: x.surface, nom: 'Pièce ' + (i + 1)
      })), { image: charge.image });
      toast('Plan lu : ' + analyse.piecesBrutes.length + ' pièces détectées');
    }).catch(err => {
      apercu.innerHTML = '<div class="hint">⚠ ' + ech(err.message || 'Plan illisible') + '</div>';
      toast(err.message || 'Plan illisible', true);
    });
  }

  async function lancer(demo) {
    const p = C().getProjet();
    p.descriptif = document.getElementById('dp-descriptif').value;
    p.cctp = document.getElementById('dp-cctp').value;
    p.nom = document.getElementById('dp-nom').value || p.nom;
    C().sauver();
    const etapes = document.getElementById('dp-etapes');
    const barre = document.getElementById('dp-barre');
    etapes.innerHTML = ''; barre.style.width = '0%';
    const opts = {
      descriptif: p.descriptif, cctp: p.cctp,
      fichierPlan: (!demo && planEnAttente) ? planEnAttente.fichier : null,
      pxM: C().num(document.getElementById('dp-pxm').value, 0) || null,
      onEtape: (e, i, total) => {
        barre.style.width = Math.round(i / total * 100) + '%';
        const div = document.createElement('div');
        div.className = 'pil-etape';
        div.innerHTML = `<span class="pil-etape-n">${i}/${total}</span><b>${e.nom}</b><span class="pil-etape-d">${e.detail}</span>`;
        etapes.appendChild(div);
      }
    };
    try {
      const res = await App.pipeline.lancer(opts);
      etapes.innerHTML = App.pipeline.ETAPES.map((e, i) =>
        `<div class="pil-etape fait"><span class="pil-etape-n">${i + 1}/${App.pipeline.ETAPES.length}</span><b>${e.nom}</b><span class="pil-etape-d">${e.detail}</span></div>`).join('');
      const arbi = document.getElementById('dp-arbitrages');
      arbi.innerHTML = res.arbitrages.map(a => `
        <div class="arb arb-${a.niveau}">
          <div class="arb-titre">${a.niveau === 'ok' ? '✅' : a.niveau === 'alerte' ? '⚠️' : 'ℹ️'} ${ech(a.titre)}</div>
          <div class="arb-detail">${ech(a.detail)}</div>
          <div class="arb-action">→ ${ech(a.action)}</div>
        </div>`).join('');
      toast('Chiffrage terminé : ' + C().fmt(C().totaux().ht, 2) + ' € HT');
      activerTab('metre');
    } catch (e) {
      toast('Erreur : ' + (e.message || e), true);
    }
  }

  /* ---------------- Métré ---------------- */
  function renderMetre() {
    const zone = document.getElementById('tab-metre');
    if (!zone) return;
    const p = C().getProjet();
    const ctx = App.agents.contexte();
    const syn = App.agents.synthese(ctx);
    zone.innerHTML = `
      <div class="carte">
        <div class="carte-titre">Métré — pièces détectées</div>
        <p class="hint">${p.pieces.length} pièces · ${C().fmt(ctx.surfacePlancher, 1)} m² de plancher · ${C().fmt(ctx.mlMurs, 1)} ml de murs. Cliquez sur « Repérage » pour le plan.</p>
        <table class="table"><thead><tr><th>Pièce</th><th>Type</th><th>Surface (m²)</th><th>Périmètre (ml)</th></tr></thead><tbody>
          ${p.pieces.map(x => `<tr><td><b>${ech(x.nom)}</b></td><td>${ech(libellePiece(x.type))}</td><td>${C().fmt(x.surface, 2)}</td><td>${C().fmt(x.perimetre, 2)}</td></tr>`).join('') || '<tr><td colspan="4">Aucune pièce.</td></tr>'}
        </tbody></table>
        <div class="rangée">
          <button class="btn" id="mt-reperage">🖼 Voir le plan de repérage</button>
          <button class="btn btn-gris" id="mt-reperage-png">⬇ PNG</button>
        </div>
        <div id="mt-zone-canvas"></div>
      </div>
      <div class="carte">
        <div class="carte-titre">Quantités par lot</div>
        <table class="table"><thead><tr><th>Lot</th><th>Ouvrage</th><th>Désignation</th><th>Unité</th><th>Qté</th><th>PU HT</th><th>Total HT</th></tr></thead><tbody>
          ${lignesQuantites()}
        </tbody></table>
      </div>
      <div class="carte">
        <div class="carte-titre">Synthèse de la lecture</div>
        <table class="table"><tbody>${syn.map(s => `<tr><td><b>${ech(s[0])}</b></td><td>${ech(s[1])}</td><td>${ech(s[2])}</td></tr>`).join('')}</tbody></table>
      </div>`;

    zone.querySelector('#mt-reperage').onclick = () => {
      const z = zone.querySelector('#mt-zone-canvas');
      z.innerHTML = '<canvas id="mt-canvas" class="depot-canvas"></canvas>';
      App.plan.dessinerRepérage(z.querySelector('#mt-canvas'), p.analyse, p.pieces, { image: App.plan.getImage() });
      z.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    };
    zone.querySelector('#mt-reperage-png').onclick = () => {
      const cv = document.createElement('canvas');
      App.plan.dessinerRepérage(cv, p.analyse, p.pieces, { image: App.plan.getImage() });
      const [e, b64] = cv.toDataURL('image/png').split(',');
      const b = atob(b64); const u8 = new Uint8Array(b.length);
      for (let i = 0; i < b.length; i++) u8[i] = b.charCodeAt(i);
      C().telecharger('reperage.png', new Blob([u8], { type: 'image/png' }), 'image/png', true);
    };
  }

  function lignesQuantites() {
    const L = [];
    const ajouter = (code, o, l) => {
      L.push('<tr><td>' + ech(code) + '</td><td>' + ech(o.designation) + '</td><td>' + ech(l.designation) +
        '</td><td>' + ech(l.unite) + '</td><td>' + C().fmt(l.qte, 2) + '</td><td>' + C().fmt(l.pu, 2) +
        '</td><td>' + C().fmt(l.total, 2) + '</td></tr>');
    };
    C().devisParLot().forEach(n => {
      n.ouvrages.forEach(o => o.lignes.forEach(l => ajouter(n.lot.code, o, l)));
      n.sous.forEach(s => s.ouvrages.forEach(o => o.lignes.forEach(l => ajouter(s.lot.code, o, l))));
    });
    return L.join('') || '<tr><td colspan="7">Aucun métré. Lancez le chiffrage.</td></tr>';
  }

  function libellePiece(t) {
    return (D.PIECES.find(x => x[0] === t) || [, t || 'Pièce'])[1];
  }

  /* ---------------- Chiffrage ---------------- */
  function renderDevis() {
    const zone = document.getElementById('tab-devis');
    if (!zone) return;
    const p = C().getProjet();
    const T = C().totaux();
    zone.innerHTML = `
      <div class="carte">
        <div class="carte-titre">Réglages du chiffrage</div>
        <div class="grille-4">
          <label>Modulation<input type="number" step="0.01" id="dv-mod" value="${p.reglages.modulation}"></label>
          <label>Frais de chantier (%)<input type="number" step="0.5" id="dv-frais" value="${p.reglages.fraisChantier}"></label>
          <label>Bénéfice (%)<input type="number" step="0.5" id="dv-benef" value="${p.reglages.benefice}"></label>
          <label>TVA (%)<input type="number" step="0.1" id="dv-tva" value="${p.tva}"></label>
        </div>
        <div class="totaux">
          <div><span>Déboursé brut</span><b>${C().fmt(T.brut, 2)} €</b></div>
          <div><span>Modulation</span><b>${C().fmt(T.mod, 2)}</b></div>
          <div><span>Frais de chantier</span><b>${C().fmt(T.frais, 2)} €</b></div>
          <div><span>Bénéfice</span><b>${C().fmt(T.benef, 2)} €</b></div>
          <div class="totaux-ht"><span>TOTAL HT</span><b>${C().fmt(T.ht, 2)} €</b></div>
          <div><span>TVA</span><b>${C().fmt(T.tva, 2)} €</b></div>
          <div class="totaux-ttc"><span>TOTAL TTC</span><b>${C().fmt(T.ttc, 2)} €</b></div>
        </div>
      </div>
      <div class="carte">
        <div class="carte-titre">Chiffrage par lot (DPGF)</div>
        ${C().devisParLot().map(n => `
          <div class="devis-lot">
            <div class="devis-lot-tete"><span class="pastille" style="background:${n.lot.couleur}"></span>
              <b>${ech(n.lot.code)} — ${ech(n.lot.nom)}</b><span class="devis-lot-total">${C().fmt(n.total, 2)} €</span></div>
            <table class="table"><thead><tr><th>Ouvrage</th><th>Désignation</th><th>Unité</th><th>Qté</th><th>PU HT</th><th>Total HT</th></tr></thead><tbody>
              ${n.ouvrages.map(o => o.lignes.map(l => `<tr><td>${ech(o.designation)}</td><td>${ech(l.designation)}</td><td>${ech(l.unite)}</td><td>${C().fmt(l.qte, 2)}</td><td>${C().fmt(l.pu, 2)}</td><td>${C().fmt(l.total, 2)}</td></tr>`).join('')).join('')}
            </tbody></table>
            ${n.sous.map(s => `
              <div class="devis-sous"><b>${ech(s.lot.code)} — ${ech(s.lot.nom)}</b><span>${C().fmt(s.total, 2)} €</span></div>
              <table class="table"><thead><tr><th>Ouvrage</th><th>Désignation</th><th>Unité</th><th>Qté</th><th>PU HT</th><th>Total HT</th></tr></thead><tbody>
                ${s.ouvrages.map(o => o.lignes.map(l => `<tr><td>${ech(o.designation)}</td><td>${ech(l.designation)}</td><td>${ech(l.unite)}</td><td>${C().fmt(l.qte, 2)}</td><td>${C().fmt(l.pu, 2)}</td><td>${C().fmt(l.total, 2)}</td></tr>`).join('')).join('')}
              </tbody></table>`).join('')}
          </div>`).join('')}
      </div>`;

    const maj = () => {
      p.reglages = {
        modulation: C().num(zone.querySelector('#dv-mod').value, 1),
        fraisChantier: C().num(zone.querySelector('#dv-frais').value, 0),
        benefice: C().num(zone.querySelector('#dv-benef').value, 0)
      };
      p.tva = C().num(zone.querySelector('#dv-tva').value, 0);
      C().sauver();
      renderDevis(); majHeader();
    };
    ['dv-mod', 'dv-frais', 'dv-benef', 'dv-tva'].forEach(id => {
      zone.querySelector('#' + id).onchange = maj;
    });
  }

  /* ---------------- Arbitrage ---------------- */
  function renderArbitrage() {
    const zone = document.getElementById('tab-arbitrage');
    if (!zone) return;
    const p = C().getProjet();
    const arbi = App.pipeline.arbitrages();
    const questions = p.questions || [];
    zone.innerHTML = `
      <div class="carte">
        <div class="carte-titre">Points à arbitrer</div>
        <p class="hint">${arbi.length} point(s) — la validation finale reste humaine.</p>
        <div class="arbitrages">${arbi.map(a => `
          <div class="arb arb-${a.niveau}">
            <div class="arb-titre">${a.niveau === 'ok' ? '✅' : a.niveau === 'alerte' ? '⚠️' : 'ℹ️'} ${ech(a.titre)}</div>
            <div class="arb-detail">${ech(a.detail)}</div>
            <div class="arb-action">→ ${ech(a.action)}</div>
          </div>`).join('')}</div>
      </div>
      <div class="carte">
        <div class="carte-titre">Questions posées par les agents</div>
        ${questions.length ? '<ul class="mentions">' + questions.map(q => `<li><b>${ech(q.titre)}</b> — ${ech(q.detail)} <i>(${ech(q.propose)})</i></li>`).join('') + '</ul>'
        : '<p class="hint">Aucune question : le dossier est complet.</p>'}
      </div>
      <div class="carte">
        <div class="carte-titre">Équipe de production</div>
        <p class="hint">Les 8 échelons de l'entreprise, du cadrage à la réalisation.</p>
        <div class="rangée"><button class="btn" id="ar-eq">▶ Lancer le groupe complet</button></div>
        <div id="ar-eq-zone"></div>
      </div>`;
    zone.querySelector('#ar-eq').onclick = () => {
      App.equipe.produireTous();
      zone.querySelector('#ar-eq-zone').innerHTML = App.equipe.historique().slice(0, 8).map(x =>
        `<div class="eq-ligne"><b>${ech(x.qui)}</b><div class="hint">${ech(x.texte)}</div></div>`).join('');
      toast('Les 8 échelons ont produit leurs livrables');
    };
  }

  /* ---------------- rafraichissement ---------------- */
  function rafraichir() {
    majHeader();
    const actif = document.querySelector('.tab.actif');
    if (!actif) return;
    const id = actif.id;
    if (id === 'tab-metre') renderMetre();
    else if (id === 'tab-devis') renderDevis();
    else if (id === 'tab-arbitrage') renderArbitrage();
    else if (id === 'tab-planning') App.planning.rendre();
    else if (id === 'tab-docs') App.docs.rendre();
    else if (id === 'tab-depot') renderDepot();
  }

  function activerTab(nom) {
    document.querySelectorAll('.tab-btn').forEach(b => b.classList.toggle('actif', b.dataset.tab === nom));
    document.querySelectorAll('.tab').forEach(t => t.classList.toggle('actif', t.id === 'tab-' + nom));
    const fn = {
      depot: renderDepot, metre: renderMetre, devis: renderDevis, arbitrage: renderArbitrage,
      planning: () => App.planning.rendre(), docs: () => App.docs.rendre(),
      profil: () => App.profil.rendre(), base: () => App.base.rendre(), equipe: () => App.equipe.rendre()
    }[nom] || renderDepot;
    if (fn) fn();
    const t = document.getElementById('tab-' + nom);
    if (t) t.classList.add('actif');
  }

  function init() {
    document.querySelectorAll('.tab-btn').forEach(b => { b.onclick = () => activerTab(b.dataset.tab); });
    majHeader();
    activerTab('depot');
  }

  return { init, activerTab, rafraichir, toast, renderDepot, renderMetre, renderDevis, renderArbitrage, majHeader };
})();
