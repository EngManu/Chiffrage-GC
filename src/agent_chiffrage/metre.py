"""Etape 2 - metre : quantites calculees a partir des releves de plans.

Chaque metreur produit, en plus de la quantite totale, un **detail par element**
(LigneMetre) qui alimente la feuille Excel « Metre » : dimensions, deduction,
coefficient de perte, commentaire sur les cas particuliers. La feuille DPGF
reste reliee a ce detail par des formules SUMIF, ce qui rend chaque valeur
verifiable et modifiable.

Pour ajouter un metreur : ecrire la fonction (ctx, p) -> Mesure, l'enregistrer
dans METREURS et dans METREUR_CATEGORIES, puis renseigner son code dans la
colonne code_metreur de la bibliotheque de prix.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from .core import Batiment, Projet, num


@dataclass
class Contexte:
    projet: Projet
    batiment: Batiment
    releves: list[dict]
    hypotheses: dict

    @property
    def nb_logements(self) -> int:
        return self.batiment.nb_logements


@dataclass
class LigneMetre:
    """Une ligne de la feuille Metre : un element de plan et son calcul."""

    element_id: str
    designation: str
    nature: str = "surface"      # compte | lineaire | surface | forfait | projet
    nb: float = 1.0
    longueur: float = 0.0
    largeur: float = 0.0
    hauteur: float = 0.0
    surface: float = 0.0
    deduction: float = 0.0
    perte_pct: float = 0.0
    commentaire: str = ""

    def quantite_brute(self) -> float:
        """Quantite avant perte, arrondie au centieme : c'est la valeur que le
        classeur recalcule (cellule « Quantite brute »), donc les deux calculs
        doivent arrondir au meme endroit pour donner le meme total au centime."""
        if self.nature == "surface":
            if self.surface:
                base = self.nb * self.surface
            elif self.hauteur:
                base = self.nb * self.longueur * self.hauteur
            else:
                base = self.nb * self.longueur * self.largeur
            base -= self.deduction
        elif self.nature == "lineaire":
            base = self.nb * self.longueur
        elif self.nature in {"compte", "projet"}:
            base = self.nb
        else:  # forfait
            base = 1.0
        return round(base, 2)

    def quantite(self) -> float:
        """Quantite retenue : quantite brute x (1 + taux de perte)."""
        return round(self.quantite_brute() * (1 + self.perte_pct / 100.0), 2)


@dataclass
class Mesure:
    valeur: float | None
    origine: str = "metre_plan"
    trace: list[str] = field(default_factory=list)
    avertissements: list[str] = field(default_factory=list)
    lignes: list[LigneMetre] = field(default_factory=list)


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _lignes(ctx: Contexte, *categories: str) -> list[dict]:
    return [r for r in ctx.releves if r["categorie"] in categories]


def _somme(rows, champ: str) -> float:
    return sum(float(r.get(champ) or 0.0) for r in rows)


def _vide(ctx: Contexte, categories) -> Mesure:
    return Mesure(None, "non_metree", [],
                  [f"aucun element de type {'/'.join(categories)} dans les releves de plans"])


def mesure_surface(ctx: Contexte, categories: tuple[str, ...], *,
                   seuil: float | None = None, commentaire: str = "") -> Mesure:
    """Somme de surfaces relevees, avec deduction optionnelle des ouvertures."""
    rows = _lignes(ctx, *categories)
    if not rows:
        return _vide(ctx, categories)
    trace, lignes = [], []
    for r in rows:
        deduction = float(r["surface_ouvertures_m2"]) if seuil is not None else 0.0
        if deduction and not ctx.hypotheses.get("deduire_ouvertures", True):
            deduction = 0.0
        commentaire_ligne = commentaire
        if seuil is not None and r["nb_ouvertures"]:
            commentaire_ligne = (
                f"{int(r['nb_ouvertures'])} baies - deduction des ouvertures "
                f"> {num(seuil, 1)} m2"
            )
        lignes.append(LigneMetre(
            element_id=r["element_id"],
            designation=f"{r['designation']} ({r['niveau']})",
            nature="surface",
            nb=1.0,
            surface=float(r["surface_m2"]),
            deduction=round(deduction, 4),
            commentaire=commentaire_ligne,
        ))
        trace.append(f"{r['element_id']} : {num(r['surface_m2'])} m2"
                     + (f" - {num(deduction)} m2 d'ouvertures" if deduction else ""))
    valeur = sum(l.quantite() for l in lignes)
    trace.append(f"total : {num(valeur)} m2")
    return Mesure(round(valeur, 4), "metre_plan", trace, [], lignes)


def mesure_lineaire(ctx: Contexte, categories: tuple[str, ...],
                    commentaire: str = "") -> Mesure:
    rows = _lignes(ctx, *categories)
    if not rows:
        return _vide(ctx, categories)
    lignes, trace = [], []
    for r in rows:
        lignes.append(LigneMetre(
            element_id=r["element_id"],
            designation=f"{r['designation']} ({r['niveau']})",
            nature="lineaire",
            longueur=float(r["lineaire_ml"]),
            commentaire=commentaire,
        ))
        trace.append(f"{r['element_id']} : {num(r['lineaire_ml'])} ml")
    valeur = sum(l.quantite() for l in lignes)
    trace.append(f"total lineaire : {num(valeur)} ml")
    return Mesure(round(valeur, 4), "metre_plan", trace, [], lignes)


def mesure_compte(ctx: Contexte, categories: tuple[str, ...],
                  commentaire: str = "") -> Mesure:
    rows = _lignes(ctx, *categories)
    if not rows:
        return _vide(ctx, categories)
    lignes, trace = [], []
    for r in rows:
        lignes.append(LigneMetre(
            element_id=r["element_id"],
            designation=f"{r['designation']} ({r['niveau']})",
            nature="compte",
            nb=float(r["nb_unites"]),
            commentaire=commentaire,
        ))
        trace.append(f"{r['element_id']} : {int(r['nb_unites'])} u")
    valeur = sum(l.quantite() for l in lignes)
    trace.append(f"total : {int(valeur)} u")
    return Mesure(round(valeur, 4), "metre_plan", trace, [], lignes)


def mesure_lineaire_x_hauteur(ctx: Contexte, categories: tuple[str, ...],
                              commentaire: str = "") -> Mesure:
    """Surfaces verticales : lineaire de paroi x hauteur, moins les ouvertures."""
    rows = _lignes(ctx, *categories)
    if not rows:
        return _vide(ctx, categories)
    lignes, trace = [], []
    for r in rows:
        deduction = float(r["surface_ouvertures_m2"]) if ctx.hypotheses.get(
            "deduire_ouvertures", True) else 0.0
        lignes.append(LigneMetre(
            element_id=r["element_id"],
            designation=f"{r['designation']} ({r['niveau']})",
            nature="surface",
            nb=1.0,
            longueur=float(r["lineaire_ml"]),
            hauteur=float(r["hauteur_m"]),
            deduction=round(deduction, 4),
            commentaire=commentaire,
        ))
        trace.append(f"{r['element_id']} : {num(r['lineaire_ml'])} ml x "
                     f"H {num(r['hauteur_m'])} m - {num(deduction)} m2 d'ouvertures")
    valeur = sum(l.quantite() for l in lignes)
    trace.append(f"surface nette : {num(valeur)} m2")
    return Mesure(round(valeur, 4), "metre_plan", trace, [], lignes)


def mesure_forfait(ctx: Contexte, libelle: str) -> Mesure:
    return Mesure(
        1.0, "forfait",
        [f"forfait : 1 {libelle} pour le batiment {ctx.batiment.code}",
         "quantite non mesurable : verifiable sur plan par l'economiste"],
        [],
        [LigneMetre(element_id=f"FORFAIT-{ctx.batiment.code}", designation=libelle,
                    nature="forfait", nb=1.0,
                    commentaire="ouvrage a l'installation : quantite forfaitaire non mesurable")],
    )


def mesure_au_logement(ctx: Contexte, libelle: str) -> Mesure:
    n = ctx.nb_logements
    if not n:
        return Mesure(None, "non_metree", [], [f"{libelle} : nombre de logements inconnu"])
    return Mesure(
        float(n), "projet",
        [f"{libelle} : 1 par logement x {n} = {n}",
         "quantite deduite du programme, non des plans"],
        [],
        [LigneMetre(element_id=f"PROGRAMME-{ctx.batiment.code}", designation=libelle,
                    nature="projet", nb=float(n),
                    commentaire="1 unite par logement - quantite issue du programme")],
    )


def mesure_somme(mesures: list[Mesure], libelle: str) -> Mesure:
    """Combine plusieurs mesures (ex. peinture = murs + doublages + plafonds)."""
    if any(m.valeur is None for m in mesures):
        return Mesure(None, "non_metree", [], [f"{libelle} : composante non metree"])
    lignes = [l for m in mesures for l in m.lignes]
    trace = [f"{libelle} :"]
    trace += [t for m in mesures for t in m.trace]
    valeur = sum(m.valeur for m in mesures)
    trace.append(f"total {libelle} : {num(valeur)}")
    return Mesure(round(valeur, 4), "metre_plan", trace, [], lignes)


# --------------------------------------------------------------------------- #
# Metreurs - envelope / structure / second oeuvre
# --------------------------------------------------------------------------- #
def m_decapage(ctx, p=None):        return mesure_surface(ctx, ("emprise",))
def m_fouille(ctx, p=None):         return mesure_lineaire(ctx, ("semelle",))
def m_reseau_vrd(ctx, p=None):      return mesure_lineaire(ctx, ("vrd_reseau",))
def m_beton(ctx, p=None):           return mesure_lineaire(ctx, ("semelle",))
def m_voile(ctx, p=None):
    mes = mesure_surface(ctx, ("voile",))
    mes.trace.append("regle : pas de deduction des ouvertures < 2 m2 (coffrage en elevation)")
    return mes
def m_plancher(ctx, p=None):        return mesure_surface(ctx, ("plancher",))
def m_poteau(ctx, p=None):          return mesure_compte(ctx, ("poteau",))
def m_escalier(ctx, p=None):        return mesure_compte(ctx, ("escalier",))
def m_charpente(ctx, p=None):       return mesure_surface(ctx, ("toiture",))
def m_couverture(ctx, p=None):      return mesure_surface(ctx, ("toiture",))
def m_zinguerie(ctx, p=None):       return mesure_lineaire(ctx, ("cheneau",))
def m_ite(ctx, p=None):             return mesure_surface(ctx, ("facade_ite",), seuil=0.5)
def m_bardage(ctx, p=None):         return mesure_surface(ctx, ("facade_bardage", "bardage"), seuil=0.5)
def m_menuiserie_ext(ctx, p=None):  return mesure_compte(ctx, ("baie",))
def m_pf_coulissant(ctx, p=None):   return mesure_compte(ctx, ("baie_pf",))
def m_occultation(ctx, p=None):     return mesure_compte(ctx, ("baie", "baie_pf"))
def m_cloison(ctx, p=None):         return mesure_lineaire_x_hauteur(ctx, ("cloison",))
def m_doublage(ctx, p=None):        return mesure_surface(ctx, ("doublage",))
def m_plafond(ctx, p=None):         return mesure_surface(ctx, ("plafond",))
def m_gaine(ctx, p=None):           return mesure_lineaire(ctx, ("gaine",))
def m_porte_int(ctx, p=None):       return mesure_compte(ctx, ("porte_interieure",))
def m_porte_paliere(ctx, p=None):   return mesure_compte(ctx, ("porte_paliere",))
def m_placard(ctx, p=None):         return mesure_compte(ctx, ("placard",))
def m_chape(ctx, p=None):           return mesure_surface(ctx, ("chape",))
def m_sol_souple(ctx, p=None):      return mesure_surface(ctx, ("sol_souple",))
def m_carrelage(ctx, p=None):       return mesure_surface(ctx, ("sol_ceramique",))
def m_reseau(ctx, p=None):          return mesure_lineaire(ctx, ("reseau_ef",))
def m_sanitaire(ctx, p=None):       return mesure_compte(ctx, ("sanitaire",))
def m_colonne(ctx, p=None):         return mesure_lineaire(ctx, ("colonne",))
def m_robinetterie(ctx, p=None):    return mesure_au_logement(ctx, "robinetterie et accessoires")
def m_sous_station(ctx, p=None):    return mesure_forfait(ctx, "sous-station de production de chaleur")
def m_radiateur(ctx, p=None):       return mesure_compte(ctx, ("radiateur",))
def m_vmc(ctx, p=None):             return mesure_forfait(ctx, "centrale de ventilation double flux")
def m_bouclage(ctx, p=None):        return mesure_lineaire(ctx, ("reseau_bouclage",))
def m_tgbt(ctx, p=None):            return mesure_forfait(ctx, "tableau general basse tension")
def m_tableau_div(ctx, p=None):     return mesure_au_logement(ctx, "tableaux divisionnaires")
def m_point_elec(ctx, p=None):      return mesure_compte(ctx, ("point_elec",))
def m_colonne_elec(ctx, p=None):    return mesure_lineaire(ctx, ("colonne_elec",))
def m_ascenseur(ctx, p=None):       return mesure_compte(ctx, ("ascenseur",))
def m_gaine_machinerie(ctx, p=None): return mesure_forfait(ctx, "gaine et local de machinerie")
def m_sous_station_cu(ctx, p=None): return mesure_forfait(ctx, "sous-station de chauffage urbain")
def m_droits_racc(ctx, p=None):     return mesure_forfait(ctx, "dossier de raccordement au reseau de chaleur")
def m_charpente_metal(ctx, p=None): return mesure_compte(ctx, ("charpente_metal",))
def m_rech_ecs_ens(ctx, p=None):    return mesure_forfait(ctx, "rechauffeur de bouclage ECS")
def m_voirie(ctx, p=None):          return mesure_surface(ctx, ("voirie",))
def m_bordure(ctx, p=None):         return mesure_lineaire(ctx, ("bordure",))
def m_espace_vert(ctx, p=None):     return mesure_surface(ctx, ("espace_vert",))
def m_branchement(ctx, p=None):     return mesure_forfait(ctx, "ensemble des branchements")
def m_evac(ctx, p=None):            return mesure_lineaire(ctx, ("reseau_ev",))
def m_reseau_chauffage(ctx, p=None): return mesure_lineaire(ctx, ("reseau_chauffage",))
def m_gtb(ctx, p=None):             return mesure_forfait(ctx, "desenfumage et regulation GTB")
def m_elec_communs(ctx, p=None):    return mesure_forfait(ctx, "alimentation des communs et eclairage exterieur")
def m_vdi(ctx, p=None):             return mesure_forfait(ctx, "courants faibles VDI et interphonie")
def m_reseau_inter(ctx, p=None):    return mesure_lineaire(ctx, ("reseau_inter",))


def m_appui(ctx, p=None):
    rows = _lignes(ctx, "baie", "baie_pf")
    if not rows:
        return _vide(ctx, ("baie", "baie_pf"))
    lignes = [LigneMetre(
        element_id=r["element_id"],
        designation=f"{r['designation']} ({r['niveau']})",
        nature="lineaire",
        longueur=float(r["lineaire_ml"]),
        commentaire=f"{int(r['nb_unites'])} baies, largeur cumulee",
    ) for r in rows]
    valeur = sum(l.quantite() for l in lignes)
    return Mesure(round(valeur, 4), "metre_plan",
                  [f"{r['element_id']} : {int(r['nb_unites'])} baies - {num(r['lineaire_ml'])} ml"
                   for r in rows] + [f"total largeur d'appui : {num(valeur)} ml"],
                  [], lignes)


def m_peinture(ctx, p=None):
    """Surface developpee a peindre : murs + doublages + plafonds.

    Une composante absente des releves (pas de doublage, par exemple) est ignoree et
    signalee : elle ne doit pas annuler le metre des autres surfaces.
    """
    composantes = [("cloison", mesure_lineaire_x_hauteur(ctx, ("cloison",))),
                   ("doublage", mesure_surface(ctx, ("doublage",))),
                   ("plafond", mesure_surface(ctx, ("plafond",)))]
    retenues = [m for _, m in composantes if m.valeur is not None]
    if not retenues:
        return Mesure(None, "non_metree", [],
                      ["aucune surface a peindre (cloison/doublage/plafond) dans les releves"])
    resultat = mesure_somme(retenues, "surface developpee a peindre")
    manquantes = [nom for nom, m in composantes if m.valeur is None]
    if manquantes:
        resultat.avertissements.append(
            "composante non metree, ignoree : " + ", ".join(manquantes))
    return resultat


def m_ballon_ecs(ctx, p=None):
    rows = _lignes(ctx, "ballon_ecs")
    nb = int(sum(r["nb_unites"] for r in rows)) or None
    litres_lgt = float(ctx.hypotheses.get("stockage_ecs_litres_par_logement", 50))
    servis = max(ctx.nb_logements, ctx.projet.nb_logements_total)
    besoin = servis * litres_lgt
    trace, avert = [], []
    if servis > ctx.nb_logements:
        trace.append(f"batiment technique : ECS mutualise pour les {servis} logements du programme")
    if nb is None:
        if not besoin:
            return Mesure(None, "non_metree", [],
                          ["ballons ECS prescrits, volume et nombre non specifies"])
        nb = max(1, int(round(besoin / 1500)))
        trace.append(f"nombre de ballons non releve : hypothese {int(besoin)} l / 1500 l = {nb}")
    else:
        trace.append(f"ballons releves au plan : {nb} u")
    if besoin:
        trace.append(f"controle de dimensionnement : {servis} logements x {num(litres_lgt, 0)} l "
                     f"= {num(besoin, 0)} l necessaires")
        avert.append(f"volume de stockage ECS non prescrit au CCTP : hypothese "
                     f"{num(litres_lgt, 0)} l/logement soit {num(besoin, 0)} l - a valider")
    ligne = LigneMetre(
        element_id=(rows[0]["element_id"] if rows else f"HYPOTHESE-{ctx.batiment.code}"),
        designation="Stockage ECS",
        nature="compte",
        nb=float(nb),
        commentaire=f"hypothese {num(litres_lgt, 0)} l/logement pour {servis} logements "
                    f"= {num(besoin, 0)} l - cas particulier a valider",
    )
    return Mesure(float(nb), "metre_plan" if rows else "hypothese", trace, avert, [ligne])


# --------------------------------------------------------------------------- #
# Metreurs du dossier « facades » (creche) - regles de mesurage du dossier
# --------------------------------------------------------------------------- #
def m_echafaudage(ctx, p=None):
    """Surface d'echafaudage fournie par le quantitatif du dossier."""
    return mesure_surface(ctx, ("echafaudage",), commentaire="surface d'echafaudage reprise du "
                                                             "quantitatif du dossier (DPGF 02.2.3.1)")


def m_protection(ctx, p=None):
    return mesure_forfait(ctx, "protection des ouvrages et du chantier")


def m_joint_menuiserie(ctx, p=None):
    return mesure_lineaire(ctx, ("joint_menuiserie",),
                           commentaire="perimetre des menuiseries exterieures, mesure sur plans de "
                                       "facades")


def m_enduit_soubassement(ctx, p=None):
    return mesure_lineaire(ctx, ("enduit_etanche",),
                           commentaire="lineaire de soubassement traite en enduit etanche")


def _enduit_avec_tableaux(ctx, p, categorie_enduit: str, categorie_tableau: str,
                          libelle: str) -> Mesure:
    """Surface d'enduit = surface nette de facade + developpe des tableaux.

    Regle du dossier (corrige du metré) : les tableaux et voussures sont developpes
    sur 0,20 m de largeur et ajoutes a la surface d'enduit de la teinte concernee.
    """
    largeur_tableau = float(p.get("largeur_tableau", 0.20)) if p else 0.20
    murs = mesure_surface(ctx, (categorie_enduit,), seuil=0.5,
                          commentaire="surface de facade nette des ouvertures")
    tableaux = mesure_lineaire(ctx, (categorie_tableau,),
                               commentaire=f"tableaux de baies developpes sur "
                                           f"{num(largeur_tableau, 2)} m")
    if murs.valeur is None:
        return murs
    lignes = list(murs.lignes)
    trace = list(murs.trace)
    if tableaux.valeur is not None:
        for l in tableaux.lignes:
            l.nature = "surface"
            l.largeur = largeur_tableau
            l.commentaire = (f"tableau/voussure : {num(l.longueur)} ml x {num(largeur_tableau, 2)} m "
                             f"= {num(l.longueur * largeur_tableau)} m2")
            l.longueur = l.longueur  # conserve pour la formule longueur x largeur
            lignes.append(l)
        trace.append(f"ajout des tableaux {libelle} : +{num(tableaux.valeur * largeur_tableau)} m2")
    valeur = sum(l.quantite() for l in lignes)
    trace.append(f"total enduit {libelle} : {num(valeur)} m2")
    return Mesure(round(valeur, 4), "metre_plan", trace, [], lignes)


def m_facade_enduit(ctx, p=None):
    """Enduit de facade par teinte : parametres enduit=..., tableau=..., largeur_tableau=..."""
    p = p or {}
    enduit = p.get("enduit", "enduit")
    tableau = p.get("tableau", "")
    libelle = p.get("libelle", enduit)
    return _enduit_avec_tableaux(ctx, p, enduit, tableau, libelle)


def m_aretes_traitement(ctx, p=None):
    """Traitement des aretes = aretes d'angle + tableaux et voussures (lineaires)."""
    p = p or {}
    categories = tuple(c for c in (p.get("categories") or "arete_angle,tableau").split(",") if c)
    mes = mesure_lineaire(ctx, categories,
                          commentaire="aretes d'angle, tableaux et voussures traites")
    if mes.valeur is not None:
        mes.trace.append("regle du dossier : traitement des aretes = aretes d'angle + "
                         "developpe des tableaux et voussures")
    return mes


METREURS: dict[str, Callable] = {
    "DECAPAGE_M2": m_decapage, "FOUILLE_ML": m_fouille, "RESEAU_VRD_ML": m_reseau_vrd,
    "BETON_ML": m_beton, "VOILE_M2": m_voile, "PLANCHER_M2": m_plancher,
    "POTEAU_U": m_poteau, "ESCALIER_U": m_escalier, "CHARPENTE_M2": m_charpente,
    "COUVERTURE_M2": m_couverture, "ZINGUERIE_ML": m_zinguerie, "ITE_M2": m_ite,
    "BARDAGE_M2": m_bardage, "APPUI_ML": m_appui, "MENUISERIE_EXT_U": m_menuiserie_ext,
    "PF_COULISSANT_U": m_pf_coulissant, "OCCULTATION_U": m_occultation,
    "CLOISON_M2": m_cloison, "DOUBLAGE_M2": m_doublage, "PLAFOND_M2": m_plafond,
    "GAINE_ML": m_gaine, "PORTE_INT_U": m_porte_int, "PORTE_PALIERE_U": m_porte_paliere,
    "PLACARD_U": m_placard, "CHAPE_M2": m_chape, "SOL_SOUPLE_M2": m_sol_souple,
    "CARRELAGE_M2": m_carrelage, "PEINTURE_M2": m_peinture, "RESEAU_ML": m_reseau,
    "APPAREIL_SANITAIRE_U": m_sanitaire, "COLONNE_ML": m_colonne,
    "ROBINETTERIE_U": m_robinetterie, "SOUS_STATION_ENS": m_sous_station,
    "RADIATEUR_U": m_radiateur, "VMC_ENS": m_vmc, "BOUCLAGE_ML": m_bouclage,
    "TGBT_U": m_tgbt, "TABLEAU_DIV_U": m_tableau_div, "POINT_ELEC_U": m_point_elec,
    "COLONNE_ELEC_ML": m_colonne_elec, "ASCENSEUR_U": m_ascenseur,
    "GAINE_MACHINERIE_ENS": m_gaine_machinerie, "SOUS_STATION_CU_ENS": m_sous_station_cu,
    "DROITS_RACCORDEMENT_ENS": m_droits_racc, "BALLON_ECS_U": m_ballon_ecs,
    "RECH_ECS_ENS": m_rech_ecs_ens,
    "CHARPENTE_METAL_T": m_charpente_metal, "RESEAU_INTER_ML": m_reseau_inter,
    "VOIRIE_M2": m_voirie, "BORDURE_ML": m_bordure, "ESPACE_VERT_M2": m_espace_vert,
    "BRANCHEMENT_ENS": m_branchement, "EVAC_ML": m_evac,
    "RESEAU_CHAUFF_ML": m_reseau_chauffage, "GTB_ENS": m_gtb,
    "ELEC_COMMUNS_ENS": m_elec_communs, "VDI_ENS": m_vdi,
    # dossier facades
    "ECHAFAUDAGE_M2": m_echafaudage, "PROTECTION_ENS": m_protection,
    "JOINT_MENUISERIE_ML": m_joint_menuiserie,
    "ENDUIT_SOUBASSEMENT_ML": m_enduit_soubassement,
    "FACADE_ENDUIT": m_facade_enduit, "ARETES_TRAITEMENT_ML": m_aretes_traitement,
}


# Categories de releves consommees par chaque metreur : sert au controle des
# elements graphiques non valorises (trous de chiffrage).
METREUR_CATEGORIES: dict[str, tuple[str, ...]] = {
    "DECAPAGE_M2": ("emprise",), "FOUILLE_ML": ("semelle",), "RESEAU_VRD_ML": ("vrd_reseau",),
    "BETON_ML": ("semelle",), "VOILE_M2": ("voile",), "PLANCHER_M2": ("plancher",),
    "POTEAU_U": ("poteau",), "ESCALIER_U": ("escalier",), "CHARPENTE_M2": ("toiture",),
    "COUVERTURE_M2": ("toiture",), "ZINGUERIE_ML": ("cheneau",), "ITE_M2": ("facade_ite",),
    "BARDAGE_M2": ("facade_bardage", "bardage"), "APPUI_ML": ("baie", "baie_pf"),
    "MENUISERIE_EXT_U": ("baie",), "PF_COULISSANT_U": ("baie_pf",),
    "OCCULTATION_U": ("baie", "baie_pf"), "CLOISON_M2": ("cloison",),
    "DOUBLAGE_M2": ("doublage",), "PLAFOND_M2": ("plafond",), "GAINE_ML": ("gaine",),
    "PORTE_INT_U": ("porte_interieure",), "PORTE_PALIERE_U": ("porte_paliere",),
    "PLACARD_U": ("placard",), "CHAPE_M2": ("chape",), "SOL_SOUPLE_M2": ("sol_souple",),
    "CARRELAGE_M2": ("sol_ceramique",), "PEINTURE_M2": ("cloison", "doublage", "plafond"),
    "RESEAU_ML": ("reseau_ef",), "APPAREIL_SANITAIRE_U": ("sanitaire",),
    "COLONNE_ML": ("colonne",), "ROBINETTERIE_U": (), "SOUS_STATION_ENS": (),
    "RADIATEUR_U": ("radiateur",), "VMC_ENS": (), "BOUCLAGE_ML": ("reseau_bouclage",),
    "TGBT_U": (), "TABLEAU_DIV_U": (), "POINT_ELEC_U": ("point_elec",),
    "COLONNE_ELEC_ML": ("colonne_elec",), "ASCENSEUR_U": ("ascenseur",),
    "GAINE_MACHINERIE_ENS": (), "SOUS_STATION_CU_ENS": ("sous_station_cu",),
    "DROITS_RACCORDEMENT_ENS": ("droits_racc",), "BALLON_ECS_U": ("ballon_ecs",),
    "RECH_ECS_ENS": ("rechauffeur_ecs",), "CHARPENTE_METAL_T": ("charpente_metal",),
    "RESEAU_INTER_ML": ("reseau_inter",), "VOIRIE_M2": ("voirie",),
    "BORDURE_ML": ("bordure",), "ESPACE_VERT_M2": ("espace_vert",),
    "BRANCHEMENT_ENS": ("branchement",), "EVAC_ML": ("reseau_ev",),
    "RESEAU_CHAUFF_ML": ("reseau_chauffage",), "GTB_ENS": (), "ELEC_COMMUNS_ENS": (),
    "VDI_ENS": (),
    # dossier facades
    "ECHAFAUDAGE_M2": ("echafaudage",), "PROTECTION_ENS": (),
    "JOINT_MENUISERIE_ML": ("joint_menuiserie",),
    "ENDUIT_SOUBASSEMENT_ML": ("enduit_etanche",),
    "FACADE_ENDUIT": ("enduit_blanc", "enduit_dore", "enduit_gris",
                      "tableau_blanc", "tableau_dore", "tableau_gris"),
    "ARETES_TRAITEMENT_ML": ("arete_angle", "tableau_blanc", "tableau_dore", "tableau_gris"),
    "RECH_ECS_ENS": ("rechauffeur_ecs",),
}


def metrer(ouvrage, ctx: Contexte) -> None:
    """Applique le metreur de l'ouvrage : quantite, detail, trace, perte."""
    if not ouvrage.metreur:
        ouvrage.origine_quantite = "non_metree"
        return
    fonction = METREURS.get(ouvrage.metreur)
    if fonction is None:
        ouvrage.alertes.append(f"metreur '{ouvrage.metreur}' inconnu : quantite non calculee")
        ouvrage.origine_quantite = "non_metree"
        return
    mesure = fonction(ctx, ouvrage.parametres or {})
    ouvrage.alertes.extend(mesure.avertissements)
    ouvrage.trace_metre = list(mesure.trace)
    if mesure.valeur is None:
        ouvrage.quantite = None
        ouvrage.origine_quantite = "non_metree"
        return

    perte = float(ouvrage.taux_perte_pct or 0.0)
    ouvrage.detail_metre = mesure.lignes
    for ligne in ouvrage.detail_metre:
        ligne.perte_pct = perte
    quantite = round(sum(l.quantite() for l in ouvrage.detail_metre), 2) if ouvrage.detail_metre \
        else round(mesure.valeur * (1 + perte / 100.0), 2)
    if perte > 0 and ouvrage.detail_metre:
        ouvrage.trace_metre.append(
            f"taux de perte et chutes {num(perte, 0)} % applique ligne a ligne"
        )
    ouvrage.quantite = quantite
    ouvrage.origine_quantite = mesure.origine
