/* ===== js/excel.js ===== */
/* ============================================================
   BatiChif v6 — export Excel (.xls, SpreadsheetML) multi-feuilles
   ============================================================ */
window.App = window.App || {};

App.excel = (function () {
  'use strict';

  const C = () => App.core;

  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function cellule(v) {
    if (typeof v === 'number' && isFinite(v)) return `<Cell><Data ss:Type="Number">${v}</Data></Cell>`;
    return `<Cell><Data ss:Type="String">${esc(v)}</Data></Cell>`;
  }

  function generer(classeur) {
    const feuilles = classeur.feuilles.map(f => {
      const lignes = f.lignes.map(l => '<Row>' + l.map(cellule).join('') + '</Row>').join('');
      return `<Worksheet ss:Name="${esc(f.nom).slice(0, 31)}"><Table>${lignes}</Table></Worksheet>`;
    }).join('\n');
    return '<?xml version="1.0"?>\n' +
      '<Workbook xmlns="urn:schemas-microsoft-com:office:spreadsheet" ' +
      'xmlns:ss="urn:schemas-microsoft-com:office:spreadsheet">\n' +
      '<Styles><Style ss:ID="entete"><Font ss:Bold="1"/><Interior ss:Color="#DDEBF7" ss:Pattern="Solid"/></Style></Styles>\n' +
      feuilles + '\n</Workbook>\n';
  }

  function telecharger(classeur, nomFichier) {
    const xml = generer(classeur);
    C().telecharger((nomFichier || 'batchif') + '.xls', xml, 'application/vnd.ms-excel', true);
    return xml.length;
  }

  /* Classeur complet du projet courant */
  function classeurProjet() {
    const p = C().getProjet();
    const T = C().totaux();
    const memoire = App.pipeline.genererMemoire();
    const donnees = App.pipeline.donneesExcel();
    const feuilles = Object.keys(donnees).map(nom => ({ nom: nom, lignes: donnees[nom] }));
    /* Prix du recueil */
    feuilles.push({
      nom: 'Prix entreprise',
      lignes: [['Réf.', 'Désignation', 'Unité', 'PU HT']]
        .concat(C().getProjet().postes.map(x => [x.ref, x.designation, x.unite, x.pu]))
    });
    /* Pièces */
    if (!donnees['Pièces']) {
      feuilles.push({ nom: 'Pièces', lignes: [['Pièce', 'Type', 'Surface (m²)', 'Périmètre (ml)']].concat(p.pieces.map(x => [x.nom, x.type, x.surface, x.perimetre])) });
    }
    return { nom: p.nom, feuilles: feuilles };
  }

  return { generer, telecharger, classeurProjet };
})();
