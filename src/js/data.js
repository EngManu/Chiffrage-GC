/* ===== js/data.js ===== */
/* ============================================================
   BatiChif v6 — données
   Lots, grandeurs de métré, recueil de prix unitaires (France, HT)
   Prix indicatifs non contractuels : tout est modifiable.
   ============================================================ */
window.App = window.App || {};

App.DATA = (function () {
  'use strict';

  /* Grandeurs de métré produites par la lecture du plan et les agents */
  const QUANTITES = {
    ml_mur:               { label: 'Murs — linéaire',                unite: 'ml' },
    m2_mur:               { label: 'Murs — surface de maçonnerie',    unite: 'm²' },
    m3_mur:               { label: 'Murs — volume de béton',          unite: 'm³' },
    m2_coffrage_mur:      { label: 'Murs — coffrage',                 unite: 'm²' },
    ml_fond:              { label: 'Fondations — linéaire',           unite: 'ml' },
    m2_fond:              { label: 'Fondations — surface (propreté)', unite: 'm²' },
    m3_fond:              { label: 'Fondations — béton',              unite: 'm³' },
    m2_coffrage_fond:     { label: 'Fondations — coffrage',           unite: 'm²' },
    m3_terrassement_fond: { label: 'Fondations — terrassement',       unite: 'm³' },
    m2_dalle:             { label: 'Dalles — surface',                unite: 'm²' },
    m3_dalle:             { label: 'Dalles — béton',                  unite: 'm³' },
    m2_emprise:           { label: 'Terrassement — emprise',          unite: 'm²' },
    m3_terrassement:      { label: 'Terrassement — déblais',          unite: 'm³' },
    ml_tranchee:          { label: 'Tranchées — linéaire',            unite: 'ml' },
    m3_tranchee:          { label: 'Tranchées — déblais',             unite: 'm³' },
    m3_remblai:           { label: 'Tranchées — remblais',            unite: 'm³' },
    ml_canalisation:      { label: 'Canalisations',                   unite: 'ml' },
    u_regard:             { label: 'Regards / ouvrages ponctuels',    unite: 'u' },
    m2_chaussee:          { label: 'Chaussée / enrobé',               unite: 'm²' },
    m2_local:             { label: 'Locaux — surface de plancher',     unite: 'm²' },
    ml_ouverture:         { label: 'Ouvertures — linéaire',            unite: 'ml' },
    u_ouverture:          { label: 'Ouvertures — nombre',              unite: 'u' }
  };

  /* Lots et sous-lots */
  const LOTS = [
    { code: '00',    nom: 'Général & installation de chantier', couleur: '#0891b2' },
    { code: '01',    nom: 'Terrassements',                       couleur: '#b45309' },
    { code: '02',    nom: 'Fondations & infrastructures',        couleur: '#7c3aed' },
    { code: '03',    nom: 'Gros œuvre',                          couleur: '#2563eb' },
    { code: '03.1',  nom: 'Murs & maçonnerie',                   couleur: '#3b82f6', parent: '03' },
    { code: '03.2',  nom: 'Dalles & planchers',                  couleur: '#0d9488', parent: '03' },
    { code: '04',    nom: 'Charpente & couverture',              couleur: '#ea580c' },
    { code: '05',    nom: 'Menuiseries & fermetures',            couleur: '#db2777' },
    { code: '06',    nom: 'Plomberie, électricité & CVC',        couleur: '#ca8a04' },
    { code: '07',    nom: 'Enduits, peinture & revêtements',     couleur: '#65a30d' },
    { code: '08',    nom: 'VRD & réseaux',                       couleur: '#d97706' },
    { code: '09',    nom: 'Chaussées & espaces verts',           couleur: '#525252' },
    { code: '10',    nom: 'Finitions & réceptions',              couleur: '#0f766e' }
  ];

  /* Types de pièces détectées sur le plan */
  const PIECES = [
    ['seche',       'Pièce sèche'],
    ['humide',      'Pièce humide'],
    ['circulation', 'Circulation / hall'],
    ['terrasse',    'Terrasse / extérieur']
  ];

  /* Constantes de métré par défaut (modifiables dans les hypothèses) */
  const REGLES = {
    hauteurSousPlafond: 2.50,   // m
    epaisseurMur: 0.20,         // m
    epaisseurDalle: 0.12,       // m
    largeurTranchee: 0.50,      // m
    profondeurTranchee: 0.80,   // m
    profondeurFondation: 0.60,  // m
    largeurFondation: 0.40,     // m
    profondeurTerrassement: 0.30,
    prisesChambre: 6,
    prisesSejour: 8,
    prisesCuisine: 6,
    prisesBureau: 4,
    prisesCirculation: 2,
    priseParM2: 0.35,
    eclairageParM2: 0.12,
    hauteurPorte: 2.04,
    largeurPorte: 0.90,
    hauteurFenetre: 1.20,
    largeurFenetre: 1.20
  };

  /* Les 10 agents métier : chacun lit le plan et produit le métré de son lot */
  const AGENTS = [
    { id: 'generatif',     lot: '00', nom: 'Général & installation', role: 'Installation de chantier, clôture, raccordements' },
    { id: 'terrassements', lot: '01', nom: 'Terrassements',        role: 'Déblais, remblais, nivellement' },
    { id: 'fondations',    lot: '02', nom: 'Fondations',           role: 'Semelles, longrines, béton, acier' },
    { id: 'gros_oeuvre',   lot: '03', nom: 'Gros œuvre',           role: 'Murs, maçonnerie, dalles, béton' },
    { id: 'charpente',     lot: '04', nom: 'Charpente & couverture', role: 'Charpente, couverture, isolation' },
    { id: 'menuiseries',   lot: '05', nom: 'Menuiseries',          role: 'Portes, fenêtres, volets' },
    { id: 'plomberie',     lot: '06', nom: 'Plomberie & sanitaire', role: 'WC, lavabo, douche, tubes' },
    { id: 'electricite',   lot: '06', nom: 'Électricité',          role: 'Prises, éclairage, tableau' },
    { id: 'cvc',           lot: '06', nom: 'CVC / VMC',            role: 'Ventilation, climatisation' },
    { id: 'peinture',      lot: '07', nom: 'Peinture & revêtements', role: 'Murs, plafonds, sols' },
    { id: 'vrd',           lot: '08', nom: 'VRD & réseaux',        role: 'Tranchées, canalisations, regards' },
    { id: 'chaussees',     lot: '09', nom: 'Chaussées & espaces verts', role: 'Enrobé, bordures, engazonnement' },
    { id: 'finitions',     lot: '10', nom: 'Finitions & réceptions', role: 'Reprises, nettoyage, essais, réceptions' }
  ];

  /* Étapes du service autonome */
  const ETAPES = [
    { id: 'depot',      nom: 'Dépôt du dossier',   detail: 'Plans, CCTP, descriptif' },
    { id: 'lecture',    nom: 'Lecture du plan',    detail: 'Détection pièces, murs, ouvertures' },
    { id: 'metre',      nom: 'Métré',              detail: 'Les 13 agents produisent les quantités' },
    { id: 'chiffrage',  nom: 'Chiffrage',          detail: 'Prix unitaires, déboursé, marge, TVA' },
    { id: 'arbitrage',  nom: 'Arbitrage',          detail: 'Questions et points à valider' },
    { id: 'documents',  nom: 'Documents',          detail: 'PDF, Excel, plan de repérage' }
  ];

  /* Recueil de prix unitaires (BPU) — France, HT.
     src = clé de QUANTITES · coef · prod = cadence (qté/jour) pour le planning */
  const BPU = [
    { ref: 'GEN01', designation: 'Installation de chantier (base de vie, clôture, raccordements)', unite: 'ff', pu: 9500,  src: null, coef: 1, prod: 3,    lot: '00' },
    { ref: 'GEN02', designation: 'Clôture provisoire de chantier',                         unite: 'ml', pu: 28,    src: null, coef: 1, prod: 120,  lot: '00' },
    { ref: 'GEN03', designation: 'Raccordements provisoires (eau, électricité)',           unite: 'u',  pu: 1450,  src: null, coef: 1, prod: 1.5,  lot: '00' },
    { ref: 'GEN04', designation: 'Bornage / topographie',                                  unite: 'u',  pu: 850,   src: null, coef: 1, prod: 1,    lot: '00' },
    { ref: 'GEN05', designation: 'Nettoyage & réception de chantier',                       unite: 'm²', pu: 2.50,  src: 'm2_emprise', coef: 1, prod: 500, lot: '00' },
    { ref: 'TER01', designation: 'Terrassement en déblai (pelle + camions)',                unite: 'm³', pu: 9.50,  src: 'm3_terrassement', coef: 1, prod: 300, lot: '01' },
    { ref: 'TER02', designation: 'Terrassement fondations (déblai)',                        unite: 'm³', pu: 12.00, src: 'm3_terrassement_fond', coef: 1, prod: 120, lot: '01' },
    { ref: 'TER03', designation: 'Nivellement / réglage de fond de forme',                  unite: 'm²', pu: 2.20,  src: 'm2_emprise', coef: 1, prod: 250, lot: '01' },
    { ref: 'FND01', designation: 'Béton de propreté 8 cm',                                  unite: 'm²', pu: 11.50, src: 'm2_fond', coef: 1, prod: 120, lot: '02' },
    { ref: 'FND02', designation: 'Béton de fondations',                                     unite: 'm³', pu: 165.0, src: 'm3_fond', coef: 1, prod: 45,  lot: '02' },
    { ref: 'FND03', designation: 'Ferraillage fondations',                                  unite: 'kg', pu: 1.65,  src: 'm3_fond', coef: 110, prod: 1500, lot: '02' },
    { ref: 'FND04', designation: 'Coffrage fondations',                                    unite: 'm²', pu: 18.00, src: 'm2_coffrage_fond', coef: 1, prod: 80, lot: '02' },
    { ref: 'FND05', designation: 'Étanchéité fondations (chape de propreté + membrane)',   unite: 'm²', pu: 14.00, src: 'm2_fond', coef: 1, prod: 90,  lot: '02' },
    { ref: 'MUR01', designation: 'Murs en blocs béton 20 cm',                               unite: 'm²', pu: 58.00, src: 'm2_mur', coef: 1, prod: 18, lot: '03.1' },
    { ref: 'MUR02', designation: 'Murs béton armé banché',                                  unite: 'm³', pu: 210.0, src: 'm3_mur', coef: 1, prod: 25, lot: '03.1' },
    { ref: 'MUR03', designation: 'Ferraillage murs',                                        unite: 'kg', pu: 1.65,  src: 'm3_mur', coef: 100, prod: 1200, lot: '03.1' },
    { ref: 'MUR04', designation: 'Coffrage murs',                                           unite: 'm²', pu: 22.00, src: 'm2_coffrage_mur', coef: 1, prod: 60, lot: '03.1' },
    { ref: 'MUR05', designation: 'Ouvertures (baies, seuils)',                              unite: 'u',  pu: 180.0, src: 'u_ouverture', coef: 1, prod: 20, lot: '03.1' },
    { ref: 'DAL01', designation: 'Dalle béton 12 cm',                                       unite: 'm³', pu: 185.0, src: 'm3_dalle', coef: 1, prod: 50, lot: '03.2' },
    { ref: 'DAL02', designation: 'Ferraillage dalles',                                      unite: 'kg', pu: 1.60,  src: 'm3_dalle', coef: 90, prod: 1500, lot: '03.2' },
    { ref: 'DAL03', designation: 'Chape / dalle surfacique',                                unite: 'm²', pu: 28.00, src: 'm2_dalle', coef: 1, prod: 100, lot: '03.2' },
    { ref: 'DAL04', designation: 'Étanchéité dalle / radier',                               unite: 'm²', pu: 16.00, src: 'm2_dalle', coef: 1, prod: 110, lot: '03.2' },
    { ref: 'CHAR01', designation: 'Charpente traditionnelle bois',                          unite: 'm²', pu: 62.0,  src: 'm2_emprise', coef: 1, prod: 60,  lot: '04' },
    { ref: 'CHAR02', designation: 'Charpente métallique (bac acier)',                       unite: 'm²', pu: 55.0,  src: 'm2_emprise', coef: 1, prod: 80,  lot: '04' },
    { ref: 'COUV01', designation: 'Couverture tuiles',                                      unite: 'm²', pu: 48.0,  src: 'm2_emprise', coef: 1, prod: 90,  lot: '04' },
    { ref: 'COUV02', designation: 'Zinguerie / gouttières',                                 unite: 'ml', pu: 32.0,  src: 'ml_mur', coef: 1, prod: 100, lot: '04' },
    { ref: 'COUV03', designation: 'Isolation toiture',                                      unite: 'm²', pu: 24.0,  src: 'm2_emprise', coef: 1, prod: 150, lot: '04' },
    { ref: 'MEN01', designation: 'Menuiseries extérieures (portes, fenêtres)',              unite: 'u',  pu: 720.0, src: 'u_ouverture', coef: 1, prod: 8,  lot: '05' },
    { ref: 'MEN02', designation: 'Menuiseries intérieures',                                 unite: 'u',  pu: 380.0, src: null, coef: 1, prod: 10, lot: '05' },
    { ref: 'MEN03', designation: 'Volets roulants / volets battants',                       unite: 'u',  pu: 420.0, src: 'u_ouverture', coef: 1, prod: 8,  lot: '05' },
    { ref: 'MEN04', designation: 'Garde-corps / rampes',                                   unite: 'ml', pu: 210.0, src: null, coef: 1, prod: 25, lot: '05' },
    { ref: 'PLB01', designation: 'Réseau eau froide / eau chaude',                          unite: 'ml', pu: 45.0,  src: 'ml_mur', coef: 1, prod: 60, lot: '06' },
    { ref: 'PLB02', designation: 'Appareils sanitaires (fourniture + pose)',                unite: 'u',  pu: 320.0, src: null, coef: 1, prod: 6,  lot: '06' },
    { ref: 'PLB03', designation: 'Évacuation EU / EP (réseau intérieur)',                  unite: 'ml', pu: 38.0,  src: 'ml_mur', coef: 1, prod: 60, lot: '06' },
    { ref: 'PLB04', designation: 'WC (fourniture + pose)',                                  unite: 'u',  pu: 280.0, src: 'eq_wc', coef: 1, prod: 4,  lot: '06' },
    { ref: 'PLB05', designation: 'Lavabo / lave-mains (fourniture + pose)',                 unite: 'u',  pu: 240.0, src: 'eq_lavabo', coef: 1, prod: 4, lot: '06' },
    { ref: 'PLB06', designation: 'Douche / baignoire (fourniture + pose)',                 unite: 'u',  pu: 950.0, src: 'eq_douche', coef: 1, prod: 2, lot: '06' },
    { ref: 'PLB07', designation: 'Chauffe-eau / ballon (fourniture + pose)',               unite: 'u',  pu: 850.0, src: 'eq_chauffe_eau', coef: 1, prod: 2, lot: '06' },
    { ref: 'PLB08', designation: 'Tube Ø50 évacuation (fourniture + pose)',                 unite: 'ml', pu: 22.0,  src: 'res_tube_50', coef: 1, prod: 60, lot: '06' },
    { ref: 'PLB09', designation: 'Tube Ø100 évacuation (fourniture + pose)',                unite: 'ml', pu: 28.0,  src: 'res_tube_100', coef: 1, prod: 60, lot: '06' },
    { ref: 'PLB10', designation: 'Tube Ø150 collecte (fourniture + pose)',                  unite: 'ml', pu: 36.0,  src: 'res_tube_150', coef: 1, prod: 60, lot: '06' },
    { ref: 'PLB11', designation: 'Coudes & accessoires de tube',                            unite: 'u',  pu: 6.0,   src: 'eq_coude', coef: 1, prod: 60, lot: '06' },
    { ref: 'ELC01', designation: 'Tableau électrique & distribution',                       unite: 'u',  pu: 650.0, src: 'eq_tableau', coef: 1, prod: 2,  lot: '06' },
    { ref: 'ELC02', designation: 'Câblage, prises & éclairage',                             unite: 'm²', pu: 22.0,  src: 'm2_local', coef: 1, prod: 120, lot: '06' },
    { ref: 'ELC03', designation: 'Prise électrique (fourniture + pose)',                    unite: 'u',  pu: 65.0,  src: 'eq_prise', coef: 1, prod: 20, lot: '06' },
    { ref: 'ELC04', designation: 'Interrupteur / va-et-vient',                              unite: 'u',  pu: 28.0,  src: 'eq_interrupteur', coef: 1, prod: 20, lot: '06' },
    { ref: 'ELC05', designation: "Point d'éclairage (fourniture + pose)",                   unite: 'u',  pu: 45.0,  src: 'eq_eclairage', coef: 1, prod: 20, lot: '06' },
    { ref: 'ELC06', designation: 'Tableau électrique & distribution',                       unite: 'u',  pu: 650.0, src: null, coef: 1, prod: 2,  lot: '06' },
    { ref: 'ELC07', designation: 'Câble / gaine électrique',                                unite: 'ml', pu: 9.0,   src: 'res_cable', coef: 1, prod: 60, lot: '06' },
    { ref: 'CVC01', designation: 'Climatisation / CVC',                                     unite: 'u',  pu: 2800.0, src: null, coef: 1, prod: 1, lot: '06' },
    { ref: 'CVC02', designation: 'VMC / extraction (fourniture + pose)',                   unite: 'u',  pu: 450.0, src: 'eq_vmc', coef: 1, prod: 4,  lot: '06' },
    { ref: 'CVC03', designation: 'Climatiseur / split (fourniture + pose)',                unite: 'u',  pu: 1200.0, src: 'eq_climatiseur', coef: 1, prod: 2, lot: '06' },
    { ref: 'CVC04', designation: 'Gaine technique (fourniture + pose)',                   unite: 'ml', pu: 12.0,  src: 'res_gaine', coef: 1, prod: 50, lot: '06' },
    { ref: 'END01', designation: 'Enduit extérieur (gratté / taloché)',                     unite: 'm²', pu: 38.0,  src: 'm2_mur', coef: 1, prod: 80,  lot: '07' },
    { ref: 'END02', designation: 'Enduit intérieur (plâtre)',                               unite: 'm²', pu: 22.0,  src: 'm2_mur', coef: 1, prod: 120, lot: '07' },
    { ref: 'PEI01', designation: 'Peinture murs & plafonds',                                unite: 'm²', pu: 14.0,  src: 'm2_mur', coef: 1, prod: 180, lot: '07' },
    { ref: 'PEI02', designation: 'Peinture plafonds',                                       unite: 'm²', pu: 12.0,  src: 'm2_local', coef: 1, prod: 200, lot: '07' },
    { ref: 'CAR01', designation: 'Carrelage (fourniture + pose)',                           unite: 'm²', pu: 55.0,  src: 'm2_local', coef: 1, prod: 60,  lot: '07' },
    { ref: 'REV01', designation: 'Revêtement de sol (PVC, moquette, parquet)',              unite: 'm²', pu: 32.0,  src: 'm2_local', coef: 1, prod: 90,  lot: '07' },
    { ref: 'VRD01', designation: 'Tranchée en déblai',                                      unite: 'm³', pu: 14.00, src: 'm3_tranchee', coef: 1, prod: 50, lot: '08' },
    { ref: 'VRD02', designation: 'Canalisation Ø200 (fourniture + pose)',                   unite: 'ml', pu: 38.00, src: 'ml_canalisation', coef: 1, prod: 45, lot: '08' },
    { ref: 'VRD03', designation: 'Regard béton',                                            unite: 'u',  pu: 520.0, src: 'u_regard', coef: 1, prod: 1.5, lot: '08' },
    { ref: 'VRD04', designation: 'Remblai de tranchées',                                    unite: 'm³', pu: 11.00, src: 'm3_remblai', coef: 1, prod: 150, lot: '08' },
    { ref: 'VRD05', designation: 'Branchements particuliers',                               unite: 'u',  pu: 890.0, src: null, coef: 1, prod: 1.5, lot: '08' },
    { ref: 'VRD06', designation: 'Réseau eaux pluviales (EP)',                              unite: 'ml', pu: 42.00, src: 'ml_canalisation', coef: 1, prod: 45, lot: '08' },
    { ref: 'CHS01', designation: 'Enrobé / chaussée',                                       unite: 'm²', pu: 42.00, src: 'm2_chaussee', coef: 1, prod: 250, lot: '09' },
    { ref: 'CHS02', designation: 'Bordures et caniveaux',                                   unite: 'ml', pu: 26.00, src: null, coef: 1, prod: 150, lot: '09' },
    { ref: 'CHS03', designation: 'Accotements / aire modulaire',                            unite: 'm²', pu: 18.00, src: 'm2_chaussee', coef: 1, prod: 300, lot: '09' },
    { ref: 'ESP01', designation: 'Espaces verts / engazonnement',                           unite: 'm²', pu: 9.50,  src: null, coef: 1, prod: 400, lot: '09' },
    { ref: 'FIN01', designation: 'Essais, mise en service & réceptions',                    unite: 'u',  pu: 950.0, src: null, coef: 1, prod: 2, lot: '10' },
    { ref: 'FIN02', designation: 'Nettoyage fin de chantier',                               unite: 'm²', pu: 3.20,  src: 'm2_emprise', coef: 1, prod: 400, lot: '10' },
    { ref: 'FIN03', designation: 'Reprises, retouches & finitions',                         unite: 'm²', pu: 6.50,  src: 'm2_mur', coef: 1, prod: 120, lot: '10' },
    { ref: 'FIN04', designation: 'Clôture & réception des réseaux (VRD)',                   unite: 'u',  pu: 650.0, src: null, coef: 1, prod: 1.5, lot: '10' }
  ];

  return { QUANTITES, LOTS, PIECES, REGLES, AGENTS, ETAPES, BPU };
})();
