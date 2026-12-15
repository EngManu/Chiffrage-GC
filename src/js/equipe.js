/* ===== js/equipe.js ===== */
/* ============================================================
   BatiChif v6 — groupe d'agents IA : les 8 échelons de l'entreprise
   Chaque échelon produit un livrable ; le coordinateur orchestre.
   ============================================================ */
window.App = window.App || {};

App.equipe = (function () {
  'use strict';

  const C = () => App.core;
  const ech = (s) => String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;');

  const ORDRE = ['direction', 'secretaire', 'inge_etude', 'inge_travaux', 'methode', 'dessinateur', 'technicien', 'ouvrier'];

  const ECHELONS = [
    { id: 'direction',   nom: 'Direction / Chef d\'entreprise', role: 'Note de cadrage : déboursé, marge, arbitrage' },
    { id: 'secretaire',  nom: 'Secrétaire / Assistant',         role: 'Dossier administratif et mentions' },
    { id: 'inge_etude',  nom: 'Ingénieur d\'étude',             role: 'Note de calcul et dimensionnement' },
    { id: 'inge_travaux', nom: 'Ingénieur travaux',             role: 'Plan d\'exécution et séquencement' },
    { id: 'methode',     nom: 'Méthode / Conducteur',           role: 'Fiches de méthode et cadences' },
    { id: 'dessinateur', nom: 'Dessinateur / DAO',              role: 'Plan de repérage des pièces' },
    { id: 'technicien',  nom: 'Technicien / Métreur',            role: 'Métré détaillé par pièce' },
    { id: 'ouvrier',     nom: 'Ouvrier / Compagnon',            role: 'Retour terrain et aléas' }
  ];

  let journal = [];

  function journaliser(type, qui, texte) {
    journal.push({ d: new Date().toISOString(), type: type, qui: qui, texte: texte });
    if (journal.length > 200) journal.shift();
  }
  function historique() { return journal.slice().reverse(); }

  function produire(id) {
    const p = C().getProjet();
    const T = C().totaux();
    const a = p.analyse || {};
    const e = ECHELONS.find(x => x.id === id);
    if (!e) return null;
    let texte = '';
    if (id === 'direction') {
      texte = 'Cadrage : déboursé brut ' + C().fmt(T.brut, 2) + ' €, modulation ' + C().fmt(T.mod, 2) +
        ', frais ' + C().fmt(T.frais, 2) + ' €, bénéfice ' + C().fmt(T.benef, 2) + ' €. Marge retenue : ' + C().fmt(p.reglages.benefice, 1) + ' %.';
    } else if (id === 'secretaire') {
      texte = 'Mentions : devis valable 3 mois, acompte 30 %, garantie décennale. ' + (p.descriptif ? 'Descriptif archivé.' : 'Aucun descriptif.');
    } else if (id === 'inge_etude') {
      texte = 'Dimensionnement : ' + C().fmt(a.mlMurs || 0, 1) + ' ml de murs, hauteur ' + (p.hypothese.hauteurSousPlafond || 2.5) +
        ' m, épaisseur ' + (p.hypothese.epaisseurMur || 0.2) + ' m. Ratios béton ~ 110 kg/m³ (fondations), 100 kg/m³ (murs).';
    } else if (id === 'inge_travaux') {
      texte = 'Plan d\'exécution : ' + p.planning.taches.length + ' tâches séquencées par lot, ' +
        p.planning.taches.reduce((s, t) => s + t.duree, 0) + ' jours.';
    } else if (id === 'methode') {
      texte = 'Cadences appliquées : maçon 12 m²/j, coffreur 9 m²/j, ferrailleur 250 kg/j, peintre 25 m²/j.';
    } else if (id === 'dessinateur') {
      texte = 'Plan de repérage : ' + p.pieces.length + ' pièces tracées et colorées, échelle ' + C().fmt(a.pxM || 0, 1) + ' px/m.';
    } else if (id === 'technicien') {
      texte = 'Métré : ' + p.ouvrages.length + ' ouvrages, ' + C().fmt(C().surfaceTotale(), 1) + ' m² de plancher mesuré.';
    } else if (id === 'ouvrier') {
      texte = 'Retour terrain : aléas pris en compte dans la modulation (' + C().fmt(T.mod, 2) + ').';
    }
    journaliser('production', e.nom, texte);
    return { echelon: e, texte: texte };
  }

  function produireTous() {
    ORDRE.forEach(id => produire(id));
    return historique().slice(0, ORDRE.length);
  }

  function rendre() {
    const zone = document.getElementById('tab-equipe');
    if (!zone) return;
    zone.innerHTML = `
      <div class="carte">
        <div class="carte-titre">Les 8 échelons de l'entreprise</div>
        <p class="hint">La chaîne complète de production du chiffrage, du cadrage à la réalisation.</p>
        <div class="rangée"><button class="btn btn-grand" id="eq-tous">▶ Lancer le groupe complet</button></div>
        <div class="equipe">${ECHELONS.map((e, i) => `
          <div class="equipe-ligne">
            <span class="equipe-n">${i + 1}</span>
            <div><b>${ech(e.nom)}</b><div class="hint">${ech(e.role)}</div></div>
          </div>`).join('')}</div>
      </div>
      <div class="carte">
        <div class="carte-titre">Journal de production</div>
        <div id="eq-journal">${rendreJournal()}</div>
      </div>`;
    zone.querySelector('#eq-tous').onclick = () => {
      produireTous();
      zone.querySelector('#eq-journal').innerHTML = rendreJournal();
      App.ui.toast && App.ui.toast('Les 8 échelons ont produit leurs livrables');
    };
  }

  function rendreJournal() {
    const h = historique();
    if (!h.length) return '<p class="hint">Aucune production pour l\'instant.</p>';
    return '<table class="table"><thead><tr><th>Échelon</th><th>Livrable</th></tr></thead><tbody>' +
      h.map(x => `<tr><td>${ech(x.qui)}</td><td>${ech(x.texte)}</td></tr>`).join('') + '</tbody></table>';
  }

  return { liste: ECHELONS, ORDRE, produire, produireTous, rendre, journal: journaliser, historique };
})();
