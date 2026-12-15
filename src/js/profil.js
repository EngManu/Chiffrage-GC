/* ===== js/profil.js ===== */
/* ============================================================
   BatiChif v6 — profil d'entreprise
   Identité, taux horaires, coefficients, marge, TVA, trame
   documentaire et prix personnalisés. Alimente le chiffrage.
   ============================================================ */
window.App = window.App || {};

App.profil = (function () {
  'use strict';

  const C = () => App.core;
  const CLE = 'batchif.profil.v6';

  const DEFAUT = {
    raisonSociale: '',
    siret: '',
    dirigeant: '',
    departement: '75',
    tauxHoraire: { macon: 38, coffreur: 40, ferrailleur: 42, electricien: 45, plombier: 44, peintre: 36, chefEquipe: 48 },
    coefficientDepartemental: 1.0,
    fraisChantier: 8,
    benefice: 5,
    tva: 20,
    modulation: 1.0,
    devise: '€',
    trame: {
      entete: 'BatiChif',
      mentions: 'Devis valable 3 mois. Acompte 30 % à la commande. Solde à réception.',
      garanties: 'Garantie décennale · RC professionnelle',
      delai: 'Délai indicatif issu des cadences de l\'entreprise.'
    },
    prixPersonnalises: []
  };

  let profil = cloner(DEFAUT);

  function cloner(o) { return JSON.parse(JSON.stringify(o)); }

  function charger() {
    try {
      const brut = localStorage.getItem(CLE);
      if (brut) {
        const p = JSON.parse(brut);
        profil = Object.assign(cloner(DEFAUT), p);
        return profil;
      }
    } catch (e) { console.warn('Profil illisible', e); }
    return profil;
  }
  function sauver() {
    try { localStorage.setItem(CLE, JSON.stringify(profil)); } catch (e) {}
  }
  function maj(champs) {
    Object.assign(profil, champs || {});
    sauver();
    appliquerAuProjet();
  }

  /* Applique le profil au projet courant */
  function appliquerAuProjet() {
    const p = C().getProjet();
    if (!p) return false;
    p.devise = profil.devise || '€';
    p.tva = C().num(profil.tva, 20);
    p.reglages = {
      modulation: C().num(profil.modulation, 1),
      fraisChantier: C().num(profil.fraisChantier, 8),
      benefice: C().num(profil.benefice, 5)
    };
    /* Les taux horaires et le coefficient départemental ajustent le coefficient global de main-d'œuvre */
    const taux = Object.values(profil.tauxHoraire || {}).reduce((s, v) => s + C().num(v), 0);
    const nb = Object.keys(profil.tauxHoraire || {}).length || 1;
    const coefDep = C().num(profil.coefficientDepartemental, 1);
    p.coefficientMainOeuvre = (taux / nb) / 40 * coefDep;
    C().sauver();
    return true;
  }

  /* Import CSV : ref;designation;unite;pu */
  function importerPrix(texte) {
    const lignes = String(texte || '').split(/\r?\n/).map(l => l.trim()).filter(Boolean);
    let ajoutes = 0, maj2 = 0;
    lignes.forEach(l => {
      const c = l.split(/[;,\t]/);
      if (c.length < 4) return;
      const ref = c[0].trim(), designation = c[1].trim(), unite = c[2].trim(), pu = C().num(c[3].replace(',', '.'));
      if (!ref || !designation) return;
      const existant = profil.prixPersonnalises.find(x => x.ref === ref);
      if (existant) { existant.designation = designation; existant.unite = unite; existant.pu = pu; maj2++; }
      else { profil.prixPersonnalises.push({ ref: ref, designation: designation, unite: unite, pu: pu }); ajoutes++; }
    });
    sauver();
    return { ajoutes: ajoutes, maj: maj2 };
  }

  function prixPoste(ref) {
    const p = profil.prixPersonnalises.find(x => x.ref === ref);
    return p ? p.pu : null;
  }

  function resume() {
    const T = C().totaux();
    return {
      raisonSociale: profil.raisonSociale || 'Entreprise non renseignée',
      departement: profil.departement,
      marge: profil.benefice,
      tva: profil.tva,
      ht: T.ht,
      ttc: T.ttc
    };
  }

  /* ---------------- rendu ---------------- */
  function rendre() {
    const zone = document.getElementById('tab-profil');
    if (!zone) return;
    const t = profil.tauxHoraire || {};
    zone.innerHTML = `
      <div class="carte">
        <div class="carte-titre">Profil d'entreprise</div>
        <p class="hint">Ces informations alimentent automatiquement le chiffrage, les documents et le planning.</p>
        <div class="grille-2">
          <label>Raison sociale<input id="pr-raison" value="${ech(profil.raisonSociale)}" placeholder="Mon entreprise"></label>
          <label>SIRET<input id="pr-siret" value="${ech(profil.siret)}" placeholder="000 000 000 00000"></label>
          <label>Dirigeant<input id="pr-dirigeant" value="${ech(profil.dirigeant)}"></label>
          <label>Département<input id="pr-dep" value="${ech(profil.departement)}" placeholder="75"></label>
        </div>
        <div class="carte-sous">Taux horaires (€/h)</div>
        <div class="grille-3">
          ${Object.keys(t).map(k => `<label>${libelleTaux(k)}<input type="number" step="0.5" data-taux="${k}" value="${t[k]}"></label>`).join('')}
        </div>
        <div class="carte-sous">Économie du projet</div>
        <div class="grille-3">
          <label>Coef. départemental<input type="number" step="0.01" id="pr-coefdep" value="${profil.coefficientDepartemental}"></label>
          <label>Frais de chantier (%)<input type="number" step="0.5" id="pr-frais" value="${profil.fraisChantier}"></label>
          <label>Bénéfice (%)<input type="number" step="0.5" id="pr-benef" value="${profil.benefice}"></label>
          <label>TVA (%)<input type="number" step="0.1" id="pr-tva" value="${profil.tva}"></label>
          <label>Modulation<input type="number" step="0.01" id="pr-mod" value="${profil.modulation}"></label>
          <label>Devise<input id="pr-devise" value="${ech(profil.devise)}"></label>
        </div>
        <div class="carte-sous">Trame documentaire</div>
        <label>Mentions du devis<textarea id="pr-mentions" rows="2">${ech(profil.trame.mentions)}</textarea></label>
        <label>Garanties<textarea id="pr-garanties" rows="1">${ech(profil.trame.garanties)}</textarea></label>
        <div class="rangée">
          <button class="btn" id="pr-sauver">💾 Enregistrer le profil</button>
          <button class="btn btn-gris" id="pr-reinit">Réinitialiser</button>
        </div>
      </div>
      <div class="carte">
        <div class="carte-titre">Prix personnalisés</div>
        <p class="hint">Import CSV <code>ref;designation;unite;pu</code> — s'ajoutent au recueil de l'entreprise.</p>
        <textarea id="pr-csv" rows="4" placeholder="EX01;Fourniture + pose menuiserie;u;650"></textarea>
        <div class="rangée"><button class="btn" id="pr-import">📥 Importer</button></div>
        <div id="pr-liste">${listePrix()}</div>
      </div>`;

    zone.querySelector('#pr-sauver').onclick = () => {
      const champs = {
        raisonSociale: val('#pr-raison'), siret: val('#pr-siret'), dirigeant: val('#pr-dirigeant'),
        departement: val('#pr-dep'), coefficientDepartemental: C().num(val('#pr-coefdep'), 1),
        fraisChantier: C().num(val('#pr-frais'), 8), benefice: C().num(val('#pr-benef'), 5),
        tva: C().num(val('#pr-tva'), 20), modulation: C().num(val('#pr-mod'), 1), devise: val('#pr-devise') || '€',
        trame: Object.assign({}, profil.trame, { mentions: val('#pr-mentions'), garanties: val('#pr-garanties') })
      };
      const taux = {};
      zone.querySelectorAll('[data-taux]').forEach(i => taux[i.dataset.taux] = C().num(i.value, 0));
      champs.tauxHoraire = taux;
      maj(champs);
      App.ui.toast && App.ui.toast('Profil enregistré et appliqué au projet');
    };
    zone.querySelector('#pr-reinit').onclick = () => { profil = cloner(DEFAUT); sauver(); appliquerAuProjet(); rendre(); };
    zone.querySelector('#pr-import').onclick = () => {
      const r = importerPrix(zone.querySelector('#pr-csv').value);
      rendre();
      App.ui.toast && App.ui.toast('Import : ' + r.ajoutes + ' ajouté(s), ' + r.maj + ' mis à jour');
    };
  }

  function listePrix() {
    if (!profil.prixPersonnalises.length) return '<p class="hint">Aucun prix personnalisé.</p>';
    return '<table class="table"><thead><tr><th>Réf.</th><th>Désignation</th><th>Unité</th><th>PU</th></tr></thead><tbody>' +
      profil.prixPersonnalises.map(x => `<tr><td>${ech(x.ref)}</td><td>${ech(x.designation)}</td><td>${ech(x.unite)}</td><td>${C().fmt(x.pu, 2)} €</td></tr>`).join('') +
      '</tbody></table>';
  }

  function libelleTaux(k) {
    return ({ macon: 'Maçon', coffreur: 'Coffreur', ferrailleur: 'Ferrailleur', electricien: 'Électricien', plombier: 'Plombier', peintre: 'Peintre', chefEquipe: 'Chef d\'équipe' })[k] || k;
  }
  function val(sel) { const e = document.querySelector(sel); return e ? e.value : ''; }
  function ech(s) { return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/"/g, '&quot;'); }

  charger();
  return { charger, sauver, maj, appliquerAuProjet, importerPrix, prixPoste, resume, rendre, DEFAUT };
})();
