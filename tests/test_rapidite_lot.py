"""Sélection multiple de « Mes vidéos » rapide, et textes repliés à la largeur
affichée (repris de PodAdmin 1.17.1 et 1.18.1).

Mesure du 2026-12-04, 2000 vidéos : 50 Ctrl+clics passaient de 29,9 s à 1,7 s
une fois le panneau de lot construit une seule fois et les lignes repeintes
au cas par cas.
"""
import time

import customtkinter as ctk
import pytest

B = "https://exemple.invalid/rest"


@pytest.fixture
def liste(app):
    """2000 vidéos factices affichées dans le tableau, sélection vide.

    Les tâches de fond (sous-titres de la vidéo ouverte) sont neutralisées :
    sans API, leur fil échouait au hasard et rendait le test instable."""
    sauvegarde = app.__dict__.get("_run")
    app._run = lambda *a, **k: None
    app.myvids_videos =[{"slug": f"{i}-v", "title": f"Vidéo {i}", "owner": f"{B}/users/1/"}
                         for i in range(2000)]
    app.myvids_multi, app.myvids_selected = [], None
    app._myvids_lot_actif = False
    app._myvids_apply_filter()
    app._myvids_render_detail()
    app.update()
    yield app
    app.myvids_videos, app.myvids_filtered = [], []
    app.myvids_multi, app.myvids_selected = [], None
    app._myvids_apply_filter()
    app._myvids_render_detail()
    if sauvegarde is None:
        app.__dict__.pop("_run", None)
    else:
        app._run = sauvegarde


def _teintes_attendues(app):
    arbre = app.myvids_tree
    return all(arbre.item(s, "tags") == (app._myvids_teinte(s, r),)
               for r, s in enumerate(arbre.get_children()))


def test_panneau_de_lot_construit_une_fois_puis_rempli(liste):
    app = liste
    v = app.myvids_videos
    app._myvids_select(v[0])
    app._myvids_toggle_multi(v[1])
    titre = app._myvids_lot_w["titre"]
    app._myvids_toggle_multi(v[2])
    assert app._myvids_lot_w["titre"] is titre                 # pas reconstruit
    assert titre.cget("text") == "☑  3 vidéos sélectionnées"
    assert app._myvids_lot_w["btn_type"].cget("text") == "Appliquer le type à 3 vidéos"
    assert app._myvids_lot_w["apercu"].cget("text").splitlines()[-1] == "• Vidéo 2"


def test_apercu_borne(liste):
    app = liste
    app._myvids_tout_selectionner()
    lignes = app._myvids_lot_w["apercu"].cget("text").splitlines()
    assert len(lignes) == 61 and lignes[-1] == "… et 1940 autre(s)"


def test_teintes_justes_apres_chaque_geste(liste):
    """Repeindre au cas par cas ne doit laisser aucune ligne mal teintée."""
    app = liste
    v = app.myvids_videos
    app._myvids_select(v[5])
    assert _teintes_attendues(app)
    app._myvids_toggle_multi(v[9])          # emporte la vidéo ouverte dans le lot
    app._myvids_plage_multi(v[12])
    assert app.myvids_multi == ["5-v", "9-v", "10-v", "11-v", "12-v"]
    assert _teintes_attendues(app)
    app._myvids_toggle_multi(v[10])
    app._myvids_vider_selection()
    assert _teintes_attendues(app)
    app._myvids_select(v[3])
    assert _teintes_attendues(app)


def test_retour_au_detail_puis_au_lot(liste):
    """Passer du lot au détail d'une vidéo et revenir reconstruit proprement."""
    app = liste
    v = app.myvids_videos
    app._myvids_select(v[0])
    app._myvids_toggle_multi(v[1])
    app._myvids_select(v[4])
    assert app._myvids_lot_w is None and app._myvids_detail_pret()
    app._myvids_toggle_multi(v[6])
    assert app._myvids_lot_pret()
    assert app._myvids_lot_w["titre"].cget("text") == "☑  2 vidéos sélectionnées"


def test_cinquante_ctrl_clics_restent_rapides(liste):
    app = liste
    app._myvids_select(app.myvids_videos[0])
    app.update()
    debut = time.perf_counter()
    for v in app.myvids_videos[1:51]:
        app._myvids_toggle_multi(v)
        app.update()
    assert time.perf_counter() - debut < 8.0     # 1,7 s mesurées, 30 s avant


def test_fin_de_lot_rend_le_bouton_d_arret_inerte(liste):
    app = liste
    v = app.myvids_videos
    app._myvids_select(v[0])
    app._myvids_toggle_multi(v[1])
    app.myvids_stop_btn.configure(state="disabled", text="⏳  Arrêt en cours…")
    app._myvids_lot_fini()
    app._myvids_render_detail()
    assert app.myvids_stop_btn.cget("text") == "🛑  Interrompre le traitement"


# ── Repli à la largeur affichée ───────────────────────────────────────────

@pytest.fixture
def racine():
    try:
        fen = ctk.CTkToplevel()
    except Exception as e:      # pas d'affichage disponible
        pytest.skip(f"Tk indisponible : {e}")
    fen.geometry("600x300")
    yield fen
    fen.destroy()


def _laisser_afficher(fen, tours=20):
    # Une fenêtre secondaire peut mettre un moment à s'afficher (machine
    # chargée) : on attend qu'elle ait une vraie largeur, 3 s au plus.
    limite = time.perf_counter() + 3
    while fen.winfo_width() <= 1 and time.perf_counter() < limite:
        fen.update()
        time.sleep(0.02)
    for _ in range(tours):
        fen.update()


def test_aide_d_etat_vide_suit_la_largeur_du_panneau(app, racine):
    from theme import etat_vide
    cadre = ctk.CTkFrame(racine, width=200)
    cadre.pack(side="left", fill="y")
    cadre.pack_propagate(False)
    etat_vide(cadre, "👈", "Sélectionnez une vidéo.", "Une aide " * 12)
    _laisser_afficher(racine)
    aide = cadre.winfo_children()[-1]
    echelle = ctk.ScalingTracker.get_widget_scaling(aide)
    assert aide.cget("wraplength") * echelle <= 200
    largeur = aide.winfo_width()
    _laisser_afficher(racine)
    assert aide.winfo_width() == largeur           # pas de boucle de mise en page


def test_le_titre_cede_et_les_colonnes_de_droite_restent(app, racine):
    """Tableau plus étroit que ses colonnes : seule la colonne Titre rétrécit."""
    from tkinter import ttk

    from tableau import colonne_elastique
    arbre = ttk.Treeview(racine, columns=("titre", "date"), show="headings")
    arbre.column("titre", width=500, stretch=True)
    arbre.column("date", width=100, stretch=False)
    colonne_elastique(arbre, "titre", mini=80)
    arbre.place(x=0, y=0, width=300, height=100)
    limite = time.perf_counter() + 3
    while arbre.column("titre", "width") == 500 and time.perf_counter() < limite:
        racine.update()
        time.sleep(0.02)
    assert arbre.column("date", "width") == 100
    assert arbre.column("titre", "width") + 100 <= 300


def test_repli_s_elargit_avec_le_panneau(app, racine):
    from theme import replier_a_la_largeur
    etiquette = ctk.CTkLabel(racine, text="mot " * 60, wraplength=100, anchor="w")
    etiquette.pack(fill="x", padx=10)
    replier_a_la_largeur(etiquette)
    # CTkToplevel se masque puis se réaffiche peu après sa création : on
    # laisse au repli jusqu'à 3 s pour suivre la largeur définitive.
    limite = time.perf_counter() + 3
    while etiquette.cget("wraplength") <= 300 and time.perf_counter() < limite:
        racine.update()
        time.sleep(0.02)
    assert etiquette.cget("wraplength") > 300
