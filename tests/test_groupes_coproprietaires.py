"""Groupes de co-propriétaires (3.8.0) : enregistrement sur le poste, coche
en un clic, ajout en lot sur « Mes vidéos » sans jamais rien retirer."""
import pytest

import groupes_coproprietaires as g

B = "https://exemple.invalid/rest"
MOI, ANNE, PAUL, LEA = (f"{B}/users/{i}/" for i in (42, 1, 2, 3))


# ── Logique pure ──────────────────────────────────────────────────────────

class TestGroupes:

    def test_enregistrer_puis_lister_trie_par_nom(self):
        conf = {}
        g.enregistrer_groupe(conf, "  Zoologie   L2 ", {ANNE: "anne"})
        g.enregistrer_groupe(conf, "capsules", {PAUL: "paul", LEA: "léa"})
        g.enregistrer_groupe(conf, "Équipe", {LEA: "léa"})
        groupes = g.lister_groupes(conf)
        assert list(groupes) == ["capsules", "Équipe", "Zoologie L2"]
        assert groupes["capsules"] == [{"url": PAUL, "label": "paul"},
                                       {"url": LEA, "label": "léa"}]

    def test_remplacer_un_groupe_existant(self):
        conf = {}
        g.enregistrer_groupe(conf, "équipe", {ANNE: "anne"})
        g.enregistrer_groupe(conf, "équipe", {PAUL: "paul"})
        assert g.lister_groupes(conf) == {"équipe": [{"url": PAUL, "label": "paul"}]}

    @pytest.mark.parametrize("nom, membres", [("", {ANNE: "anne"}), ("   ", {ANNE: "a"}),
                                              (None, {ANNE: "a"}), ("équipe", {})])
    def test_nom_vide_ou_groupe_vide_refuses(self, nom, membres):
        with pytest.raises(ValueError):
            g.enregistrer_groupe({}, nom, membres)

    def test_nom_borne(self):
        assert len(g.normaliser_nom("x" * 100)) == g.LONGUEUR_NOM_MAX

    def test_supprimer(self):
        conf = {}
        g.enregistrer_groupe(conf, "équipe", {ANNE: "anne"})
        assert g.supprimer_groupe(conf, "équipe") is True
        assert g.supprimer_groupe(conf, "équipe") is False
        assert g.lister_groupes(conf) == {}

    def test_configuration_abimee_ignoree(self):
        conf = {g.GROUPES_CLE: {"ok": [{"url": ANNE}], "pas une liste": "x",
                                "membres faux": [42, {"label": "sans url"}]}}
        assert g.lister_groupes(conf) == {"ok": [{"url": ANNE, "label": ANNE}]}
        assert g.lister_groupes({g.GROUPES_CLE: "n'importe quoi"}) == {}

    def test_message_collegue_cite_le_site(self):
        texte = g.MESSAGE_COLLEGUE.format(site="https://videos.exemple.fr")
        assert "https://videos.exemple.fr" in texte and "—" not in texte


class TestAjout:

    def test_ajoute_sans_retirer_ni_doublonner(self):
        assert g.ajouter_coproprietaires([ANNE], [PAUL, ANNE.rstrip("/")]) == [ANNE, PAUL]

    def test_jamais_le_proprietaire(self):
        assert g.ajouter_coproprietaires([], [MOI, PAUL], proprietaire=MOI.rstrip("/")) == [PAUL]

    def test_objets_imbriques_acceptes(self):
        assert g.ajouter_coproprietaires([{"url": ANNE}], [PAUL]) == [ANNE, PAUL]


# ── Interface ─────────────────────────────────────────────────────────────

def _widgets(widget):
    for enfant in widget.winfo_children():
        yield enfant
        yield from _widgets(enfant)


def _bouton(racine, debut):
    import customtkinter as ctk
    for w in _widgets(racine):
        if isinstance(w, ctk.CTkButton) and str(w.cget("text")).startswith(debut):
            return w
    raise AssertionError(f"bouton « {debut} » absent")


@pytest.fixture
def conf_isolee(app, monkeypatch, tmp_path):
    """Groupes écrits dans un fichier jetable, jamais dans la vraie configuration."""
    import config as cfg
    monkeypatch.setattr(cfg, "CONFIG_PATH", str(tmp_path / "config.json"))
    ancien = app.config_data.pop(g.GROUPES_CLE, None)
    yield app
    app.config_data.pop(g.GROUPES_CLE, None)
    if ancien is not None:
        app.config_data[g.GROUPES_CLE] = ancien


class TestFenetre:

    def test_un_clic_sur_le_groupe_coche_ses_membres(self, conf_isolee):
        import app as module_app
        app = conf_isolee
        app.all_users = [{"username": "anne", "url": ANNE}, {"username": "paul", "url": PAUL}]
        g.enregistrer_groupe(app.config_data, "équipe", {ANNE: "anne", PAUL: "paul"})
        fen = module_app.OwnerPicker(app, on_done=lambda *a: None, preselected={LEA: "léa"})
        try:
            _bouton(fen.groupes_cadre, "👥 équipe (2)").invoke()
            assert fen.selected == {LEA: "léa", ANNE: "anne", PAUL: "paul"}
        finally:
            fen.destroy()

    def test_enregistrer_la_selection_comme_groupe(self, conf_isolee, monkeypatch):
        import json

        import app as module_app
        import config as cfg
        app = conf_isolee

        class _Saisie:
            def __init__(self, **k):
                pass

            def get_input(self):
                return "Capsules L1"
        monkeypatch.setattr(module_app.ctk, "CTkInputDialog", _Saisie)
        fen = module_app.OwnerPicker(app, on_done=lambda *a: None, preselected={ANNE: "anne"})
        try:
            _bouton(fen, "💾").invoke()
            assert list(g.lister_groupes(app.config_data)) == ["Capsules L1"]
            with open(cfg.CONFIG_PATH, encoding="utf-8") as f:
                sur_disque = json.load(f)
            assert sur_disque[g.GROUPES_CLE]["Capsules L1"] == [{"url": ANNE, "label": "anne"}]
            _bouton(fen.groupes_cadre, "👥 Capsules L1 (1)")       # bouton apparu aussitôt
        finally:
            fen.destroy()

    def test_cocher_ne_repeint_que_la_ligne(self, conf_isolee):
        """Reconstruire toutes les lignes à chaque clic faisait clignoter la fenêtre."""
        import app as module_app
        app = conf_isolee
        app.all_users = [{"username": "anne", "url": ANNE}, {"username": "paul", "url": PAUL}]
        fen = module_app.OwnerPicker(app, on_done=lambda *a: None)
        try:
            fen._render()
            fen._toggle(app.all_users[0])
            assert ANNE in fen.selected
            assert fen.arbre.item(ANNE, "values")[0] == fen.CASE_COCHEE
            assert fen.arbre.item(ANNE, "tags") == ("multi",)
            assert fen.arbre.item(PAUL, "tags") == ("alt",)     # zébrure intacte
            fen.filter.insert(0, "paul")
            fen._render()
            assert fen.arbre.get_children() == (PAUL,)
            assert fen.valider_btn.cget("text") == "Valider (1)"
            fen._retirer(ANNE)                                   # ✖ de la pastille
            assert fen.selected == {}
        finally:
            fen.destroy()

    def test_grand_annuaire_reste_rapide(self, conf_isolee):
        """L'annuaire grossit avec chaque enseignant connecté : 3000 comptes
        doivent s'afficher et se filtrer sans attente perceptible."""
        import time

        import app as module_app
        app = conf_isolee
        app.all_users = [{"username": f"u{i}", "first_name": "P", "last_name": f"N{i}",
                          "url": f"{B}/users/{i}/"} for i in range(3000)]
        fen = module_app.OwnerPicker(app, on_done=lambda *a: None)
        try:
            debut = time.perf_counter()
            fen._render()
            fen._toggle(app.all_users[5])
            fen.filter.insert(0, "n12")
            fen._render()
            fen.update()
            assert time.perf_counter() - debut < 1.0
            assert len(fen.arbre.get_children()) == 111         # n12, n120…n129, n1200…
        finally:
            fen.destroy()

    def test_aucun_resultat_explique_et_copie_le_message(self, conf_isolee):
        import app as module_app
        app = conf_isolee
        app.all_users = [{"username": "anne", "url": ANNE}]
        fen = module_app.OwnerPicker(app, on_done=lambda *a: None)
        try:
            fen.filter.insert(0, "balaguer")
            fen._render()
            _bouton(fen.listbox, "📋").invoke()
            assert "connectez-vous une fois" in fen.clipboard_get()
        finally:
            fen.destroy()


@pytest.fixture
def lot(app, monkeypatch):
    sauvegarde = {n: app.__dict__.get(n) for n in ("_myvids_current_owner", "api", "_run")}
    app._myvids_current_owner = lambda: (MOI, "marie")
    app.myvids_videos = [
        {"slug": "v0", "title": "T0", "owner": MOI, "additional_owners": [ANNE]},
        {"slug": "v1", "title": "T1", "owner": MOI, "additional_owners": [ANNE, PAUL]},
        {"slug": "v2", "title": "T2", "owner": PAUL, "additional_owners": [MOI]},
    ]
    app.myvids_filtered = list(app.myvids_videos)
    app.myvids_multi, app.myvids_selected = ["v0", "v1", "v2"], None
    app._myvids_lot_actif = False
    app.myvids_lot_interrompu.clear()
    app._run = lambda fn, *x: fn(*x)
    app._myvids_render_detail()
    app.update()
    yield app
    app.myvids_multi, app.myvids_selected = [], None
    app._myvids_lot_actif = False
    for nom, valeur in sauvegarde.items():
        if valeur is None:
            app.__dict__.pop(nom, None)
        else:
            app.__dict__[nom] = valeur


class TestLot:

    def test_ajout_seulement_et_requetes_utiles_seulement(self, lot, monkeypatch):
        import app as module_app
        envois = []

        class _API:
            def set_additional_owners(self, v, urls):
                envois.append((v["slug"], list(urls)))
        lot.api = _API()
        monkeypatch.setattr(module_app.messagebox, "askyesno", lambda *x, **k: True)
        monkeypatch.setattr(module_app, "OwnerPicker",
                            lambda master, on_done, **k: on_done([PAUL], ["paul"]))
        _bouton(lot.myvids_detail, "👥  Ajouter des co-propriétaires").invoke()
        # v1 a déjà Paul ; v2 appartient à Paul : aucune requête pour elles.
        assert envois == [("v0", [ANNE, PAUL])]
        assert lot.myvids_videos[0]["additional_owners"] == [ANNE, PAUL]
        assert lot.myvids_videos[2]["additional_owners"] == [MOI]

    def test_refus_de_confirmation_n_envoie_rien(self, lot, monkeypatch):
        import app as module_app
        envois = []

        class _API:
            def set_additional_owners(self, v, urls):
                envois.append(v)
        lot.api = _API()
        monkeypatch.setattr(module_app.messagebox, "askyesno", lambda *x, **k: False)
        monkeypatch.setattr(module_app, "OwnerPicker",
                            lambda master, on_done, **k: on_done([LEA], ["léa"]))
        _bouton(lot.myvids_detail, "👥  Ajouter des co-propriétaires").invoke()
        assert envois == []
