/* ===== js/onglets.js ==========================================================
   BatiChif — onglets additionnels

   Permet d'ajouter des onglets sans toucher au cœur de l'interface :
   le bouton est créé dans #onglets, la section dans #tabs, et le rendu est
   branché sur App.ui / App.onglets.

   Utilisé par js/plan-metre-ui.js (« Plan & métré »), js/skills.js (« Compétences »)
   et js/audit.js (« Audit »).
   ============================================================================ */
window.App = window.App || {};

App.onglets = (function () {
  'use strict';

  const registre = {};   // nom -> { libelle, icone, rendre }

  function ajouter(nom, libelle, rendre) {
    if (!nom || typeof rendre !== 'function') return false;
    registre[nom] = { libelle: libelle, rendre: rendre };
    return true;
  }
  function estEtendu(nom) { return !!registre[nom]; }

  function activer(nom) {
    document.querySelectorAll('.tab-btn').forEach(b => b.classList.toggle('actif', b.dataset.tab === nom));
    document.querySelectorAll('.tab').forEach(t => t.classList.toggle('actif', t.id === 'tab-' + nom));
    if (registre[nom]) {
      try { registre[nom].rendre(); } catch (e) { console.error(e); }
      return;
    }
    if (App.ui && App.ui.activerTab) App.ui.activerTab(nom);
  }

  function construire() {
    const nav = document.getElementById('onglets');
    const zone = document.getElementById('tabs');
    if (!nav || !zone) return;
    Object.keys(registre).forEach(nom => {
      if (!document.querySelector('.tab-btn[data-tab="' + nom + '"]')) {
        const b = document.createElement('button');
        b.className = 'tab-btn tab-btn-ext';
        b.dataset.tab = nom;
        b.textContent = registre[nom].libelle;
        nav.appendChild(b);
      }
      if (!document.getElementById('tab-' + nom)) {
        const s = document.createElement('section');
        s.className = 'tab';
        s.id = 'tab-' + nom;
        zone.appendChild(s);
      }
    });
    /* quelques onglets supplémentaires tiennent mal sur une hauteur d'écran :
       la nav est déjà défilante (overflow-y: auto) */
  }

  function init() {
    /* enregistrement des onglets fournis par les modules présents */
    if (App.planMetreUi && App.planMetreUi.rendre) ajouter('planmetre', '📐 Plan & métré', App.planMetreUi.rendre);
    if (App.skills && App.skills.rendre) ajouter('skills', '🧠 Compétences', App.skills.rendre);
    if (App.audit && App.audit.rendre) ajouter('audit', '🔍 Audit', App.audit.rendre);

    construire();

    document.querySelectorAll('.tab-btn').forEach(b => {
      b.onclick = () => activer(b.dataset.tab);
    });

    /* le rafraîchissement global doit aussi rafraîchir l'onglet étendu actif */
    if (App.ui && App.ui.rafraichir) {
      const base = App.ui.rafraichir;
      App.ui.rafraichir = function () {
        const actif = document.querySelector('.tab.actif');
        if (actif && registre[actif.id.replace(/^tab-/, '')]) {
          try { registre[actif.id.replace(/^tab-/, '')].rendre(); } catch (e) { console.error(e); }
          if (App.ui.majHeader) App.ui.majHeader();
          return;
        }
        return base.apply(App.ui, arguments);
      };
    }
  }

  document.addEventListener('DOMContentLoaded', init);

  return { ajouter, activer, estEtendu, registre, init };
})();
