/* ===== js/main.js ===== */
/* ============================================================
   BatiChif v6 — démarrage
   ============================================================ */
window.App = window.App || {};

App.main = (function () {
  'use strict';

  document.addEventListener('DOMContentLoaded', init);

  async function init() {
    if (!App.core.charger()) {
      App.core.reinitialiser(App.core.nouveauProjet());
    }
    App.profil.charger();
    App.profil.appliquerAuProjet();
    App.ui.init();
    bindHeader();

    /* Premier lancement : on produit un dossier de démonstration complet
       pour que la plateforme soit immédiatement lisible. */
    const p = App.core.getProjet();
    if (!p.ouvrages.length) {
      App.ui.toast('Préparation du dossier de démonstration…');
      try {
        await App.pipeline.lancer({
          descriptif: 'maison 120 m², 3 chambres, parking 20 m², terrasse 30 m², murs béton banché, dalle 15 cm, toiture tuile, isolation, électricité, plomberie, VMC, VRD',
          cctp: 'Salon, Séjour, Cuisine, 3 chambres, Salle de bain, WC'
        });
        App.ui.rafraichir();
      } catch (e) { console.error(e); }
    }
  }

  function bindHeader() {
    const nom = document.getElementById('nom-projet');
    nom.addEventListener('input', () => {
      App.core.getProjet().nom = nom.value;
      App.core.sauver();
    });
    document.getElementById('hdr-json').onclick = () => {
      const p = App.core.getProjet();
      App.core.telecharger(p.nom.replace(/[^\w\-]+/g, '_') + '.json', JSON.stringify(p, null, 2), 'application/json', true);
      App.ui.toast('Projet exporté en JSON');
    };
    document.getElementById('hdr-pdf').onclick = () => {
      App.docs.exporterPDF(App.pipeline.dossierComplet(true), App.core.getProjet().nom);
    };
    document.getElementById('hdr-xls').onclick = () => {
      App.excel.telecharger(App.excel.classeurProjet(), App.core.getProjet().nom);
    };
  }

  return { init };
})();
