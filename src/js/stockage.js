/* ===== js/stockage.js =========================================================
   BatiChif — stockage de secours

   Certains environnements interdisent localStorage : aperçu en iframe
   sandboxée, navigation privée stricte, politique d'entreprise, quota atteint.
   Sans précaution, chaque lecture lève une SecurityError et le dossier ne
   s'ouvre pas.

   Ce module teste le stockage réel ; s'il est indisponible, il installe en
   mémoire un objet de même interface. La plateforme fonctionne alors
   normalement — simplement, le projet n'est pas conservé d'une session à
   l'autre : c'est exactement le comportement attendu d'un aperçu.
   ============================================================================ */
(function () {
  'use strict';

  const CLE_TEST = '__batchif_test__';
  try {
    window.localStorage.setItem(CLE_TEST, '1');
    window.localStorage.removeItem(CLE_TEST);
    return;                      // stockage disponible : rien à faire
  } catch (e) { /* on installe le secours */ }

  const memoire = Object.create(null);
  const secours = {
    getItem(k) { return (k in memoire) ? memoire[k] : null; },
    setItem(k, v) { memoire[k] = String(v); },
    removeItem(k) { delete memoire[k]; },
    clear() { Object.keys(memoire).forEach(k => delete memoire[k]); },
    key(i) { return Object.keys(memoire)[i] || null; },
    get length() { return Object.keys(memoire).length; }
  };

  try {
    Object.defineProperty(window, 'localStorage', { value: secours, configurable: true });
    Object.defineProperty(window, 'sessionStorage', { value: secours, configurable: true });
  } catch (e) {
    /* navigateur récalcitrant : on expose au moins l'objet, les modules
       continueront de fonctionner en mémoire pour la session courante */
    window.__stockage = secours;
  }
  window.__stockageMemoire = true;
})();
