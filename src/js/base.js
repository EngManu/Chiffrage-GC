/* ===== js/base.js ===== */
/* ============================================================
   BatiChif v6 — base d'entreprise
   Sources françaises, gabarits d'ouvrages, cadences, mentions.
   ============================================================ */
window.App = window.App || {};

App.base = (function () {
  'use strict';

  const C = () => App.core;
  const ech = (s) => String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;');

  const CLE = 'batchif.base.v6';

  const SOURCES = [
    ['Batiprix', 'Bordereau décomposé fournitures / MO / déboursé / revient / vente', 'https://www.batiprix.com'],
    ['BatiChiffrage', '≈ 80 000 travaux fourni-posés, coefficient départemental', 'https://www.leconduc.fr'],
    ['Kalitics — guide BPU 2025', 'Structure BPU : désignation, unité, qté, PU HT, total HT', 'https://www.kalitics-btp.com'],
    ['Code de la commande publique', 'Article R2112-6 : prix unitaires sur quantités réelles', 'https://www.legifrance.gouv.fr'],
    ['NF DTU 13.1 / 13.3', 'Fondations, dallages', 'https://www.cstb.fr'],
    ['NF DTU 20.1 / 21 / 23.1', 'Maçonnerie, béton, murs banchés', 'https://www.cstb.fr'],
    ['NF DTU 25.41 / 59.1', 'Plaques, peinture', 'https://www.cstb.fr'],
    ['NF DTU 36.5 / 42.1', 'Menuiseries, ravalement', 'https://www.cstb.fr'],
    ['NF DTU 52.1 / 52.2', 'Carrelage', 'https://www.cstb.fr'],
    ['NF DTU 60.1 / 60.11', 'Plomberie, sanitaire', 'https://www.cstb.fr'],
    ['NF DTU 65.16 / 68.3', 'PAC, VMC', 'https://www.cstb.fr'],
    ['NF C 15-100', 'Installations électriques (prises, éclairage)', 'https://www.afnor.org'],
    ['RE 2020', 'Isolation : R ≥ 8 combles perdus, R ≥ 6 aménagés', 'https://www.ecologie.gouv.fr'],
    ['DDED / DPGF', 'Colonnes : prestation, unité, qté, PU HT, total', 'https://www.f2cadacademy.com']
  ];

  const GABARITS = [
    ['Semelle filante', '02', 'Fondation sous mur porteur', 'ml_fond'],
    ['Longrine', '02', 'Ceinture de fondations', 'ml_fond'],
    ['Radier / dalle', '03.2', 'Dalle béton armé', 'm2_dalle'],
    ['Mur en blocs', '03.1', 'Maçonnerie 20 cm', 'm2_mur'],
    ['Mur béton banché', '03.1', 'Béton armé coffré', 'm3_mur'],
    ['Tranchée', '08', 'Terrassement réseaux', 'ml_tranchee'],
    ['Canalisation', '08', 'Tube Ø200', 'ml_canalisation'],
    ['Regard', '08', 'Ouvrage ponctuel', 'u_regard'],
    ['Enrobé', '09', 'Chaussée', 'm2_chaussee'],
    ['Ouverture', '05', 'Porte / fenêtre', 'u_ouverture'],
    ['Cloison', '07', 'Cloison intérieure', 'm2_mur'],
    ['Installation de chantier', '00', 'Forfait de lancement', 'm2_emprise']
  ];

  const CADENCES = [
    ['Maçon — murs', '12 m²/j', 12],
    ['Coffreur', '9 m²/j', 9],
    ['Ferrailleur', '250 kg/j', 250],
    ['Carreleur', '12 m²/j', 12],
    ['Peintre', '25 m²/j', 25],
    ['Électricien', '120 m²/j', 120],
    ['Plombier', '60 ml/j', 60],
    ['Terrassier (pelle)', '300 m³/j', 300],
    ['Couverture', '90 m²/j', 90],
    ['Isolation', '150 m²/j', 150]
  ];

  const MENTIONS = [
    'Devis valable 3 mois à compter de sa date d\'établissement.',
    'Acompte de 30 % à la commande, solde à réception des travaux.',
    'Garantie décennale et responsabilité civile professionnelle.',
    'Les quantités sont mesurées sur plan ; l\'écart de ± 5 % est toléré.',
    'TVA applicable selon la réglementation en vigueur.',
    'Délai indicatif issu des cadences de l\'entreprise.',
    'Les prix sont exprimés en euros, hors taxes, sauf mention contraire.'
  ];

  function tout() {
    try {
      const brut = localStorage.getItem(CLE);
      if (brut) return JSON.parse(brut);
    } catch (e) {}
    return { sources: SOURCES, gabarits: GABARITS, cadences: CADENCES, mentions: MENTIONS };
  }
  function sauver(b) {
    try { localStorage.setItem(CLE, JSON.stringify(b)); } catch (e) {}
  }

  function rendre() {
    const zone = document.getElementById('tab-base');
    if (!zone) return;
    const b = tout();
    zone.innerHTML = `
      <div class="carte">
        <div class="carte-titre">Sources françaises</div>
        <p class="hint">${b.sources.length} références — les prix et cadences de la plateforme s'appuient sur ces travaux.</p>
        <table class="table"><thead><tr><th>Source</th><th>Apport</th><th>Lien</th></tr></thead><tbody>
          ${b.sources.map(s => `<tr><td><b>${ech(s[0])}</b></td><td>${ech(s[1])}</td><td><a href="${ech(s[2])}" target="_blank" rel="noopener">ouvrir</a></td></tr>`).join('')}
        </tbody></table>
      </div>
      <div class="carte">
        <div class="carte-titre">Gabarits d'ouvrages</div>
        <p class="hint">Prêts à l'emploi : ${b.gabarits.length} ouvrages types.</p>
        <table class="table"><thead><tr><th>Gabarit</th><th>Lot</th><th>Usage</th></tr></thead><tbody>
          ${b.gabarits.map(g => `<tr><td><b>${ech(g[0])}</b></td><td>${ech(g[1])}</td><td>${ech(g[2])}</td></tr>`).join('')}
        </tbody></table>
      </div>
      <div class="carte">
        <div class="carte-titre">Cadences de référence</div>
        <p class="hint">Utilisées pour le planning (quantité ÷ cadence = durée).</p>
        <table class="table"><thead><tr><th>Corps d'état</th><th>Cadence</th></tr></thead><tbody>
          ${b.cadences.map(c => `<tr><td>${ech(c[0])}</td><td>${ech(c[1])}</td></tr>`).join('')}
        </tbody></table>
      </div>
      <div class="carte">
        <div class="carte-titre">Mentions du devis</div>
        <ul class="mentions">${b.mentions.map(m => `<li>${ech(m)}</li>`).join('')}</ul>
        <div class="rangée"><button class="btn" id="base-exp">📤 Exporter la base (JSON)</button></div>
      </div>`;
    zone.querySelector('#base-exp').onclick = () => {
      C().telecharger('batchif-base.json', JSON.stringify(b, null, 2), 'application/json', true);
    };
  }

  return { rendre, tout, sauver, SOURCES, GABARITS, CADENCES, MENTIONS };
})();
