"""Tests : liste « Mes vidéos » affichée depuis le disque, puis actualisée (3.7.0).

Avant, chaque lancement attendait la lecture complète du serveur avant de
montrer quoi que ce soit. La dernière liste est désormais gardée sur le poste,
affichée tout de suite, puis remplacée par la lecture du serveur sans perdre
la sélection, les filtres ni ce qui a été modifié entre-temps.
"""
import json
from datetime import datetime, timedelta

import pytest

import cache_mes_videos as cache

SERVEUR = "https://pod.exemple.fr"
PROPRIO = "https://pod.exemple.fr/rest/users/42/"
MAINTENANT = datetime(2026, 12, 2, 10, 14)


@pytest.fixture
def fichier(tmp_path, monkeypatch):
    chemin = tmp_path / "mes_videos.json"
    monkeypatch.setattr(cache, "CHEMIN", str(chemin))
    return chemin


def _enregistrer(videos, serveur=SERVEUR, proprio=PROPRIO, quand=MAINTENANT):
    cache.ecrire(cache.serialiser(serveur, proprio, videos, [{"url": "c1"}], [], quand))


class TestFichier:

    def test_aller_retour(self, fichier):
        _enregistrer([{"slug": "a", "title": "Cours 1"}])
        lu = cache.lire(SERVEUR, PROPRIO, maintenant=MAINTENANT)
        assert lu["videos"] == [{"slug": "a", "title": "Cours 1"}]
        assert lu["chaines"] == [{"url": "c1"}]
        assert lu["date"] == MAINTENANT

    def test_barre_finale_indifferente(self, fichier):
        _enregistrer([{"slug": "a"}])
        assert cache.lire(SERVEUR + "/", PROPRIO.rstrip("/"), maintenant=MAINTENANT)

    @pytest.mark.parametrize("serveur, proprio", [
        (SERVEUR, "https://pod.exemple.fr/rest/users/7/"),     # autre compte
        ("https://autre.exemple.fr", PROPRIO),                 # autre serveur
        (SERVEUR, ""), ("", PROPRIO)])
    def test_jamais_la_liste_d_un_autre(self, fichier, serveur, proprio):
        _enregistrer([{"slug": "a"}])
        assert cache.lire(serveur, proprio, maintenant=MAINTENANT) is None

    def test_liste_trop_ancienne_ignoree(self, fichier):
        _enregistrer([{"slug": "a"}])
        plus_tard = MAINTENANT + cache.AGE_MAX + timedelta(minutes=1)
        assert cache.lire(SERVEUR, PROPRIO, maintenant=plus_tard) is None

    @pytest.mark.parametrize("contenu", [
        "", "{pas du json", "[]", json.dumps({"format": 1}),
        json.dumps({"format": 99, "serveur": SERVEUR, "proprietaire": PROPRIO,
                    "date": MAINTENANT.isoformat(), "videos": []}),
        json.dumps({"format": 1, "serveur": SERVEUR, "proprietaire": PROPRIO,
                    "date": "hier", "videos": []}),
        json.dumps({"format": 1, "serveur": SERVEUR, "proprietaire": PROPRIO,
                    "date": MAINTENANT.isoformat(), "videos": "abc"}),
    ])
    def test_fichier_abime_ignore_sans_erreur(self, fichier, contenu):
        fichier.write_text(contenu, encoding="utf-8")
        assert cache.lire(SERVEUR, PROPRIO, maintenant=MAINTENANT) is None

    def test_fichier_absent(self, fichier):
        assert cache.lire(SERVEUR, PROPRIO) is None

    def test_ecriture_complete_sans_reste(self, fichier):
        _enregistrer([{"slug": "a"}])
        _enregistrer([{"slug": "b"}])
        assert cache.lire(SERVEUR, PROPRIO, maintenant=MAINTENANT)["videos"] == [{"slug": "b"}]
        assert [p.name for p in fichier.parent.iterdir()] == [fichier.name]


class TestReportModifsLocales:

    def test_champ_modifie_pendant_la_lecture_reporte(self):
        actuelle = {"slug": "a", "is_draft": True, "title": "T"}
        instantane = {"a": dict(actuelle)}
        actuelle["is_draft"] = False                  # publiée pendant la lecture
        relue = {"slug": "a", "is_draft": True, "title": "T (serveur)"}
        assert cache.reporter_modifs_locales(instantane, [actuelle], [relue]) == 1
        assert relue == {"slug": "a", "is_draft": False, "title": "T (serveur)"}

    def test_champ_ajoute_pendant_la_lecture_reporte(self):
        actuelle = {"slug": "a"}
        instantane = {"a": dict(actuelle)}
        actuelle["channel"] = None
        relue = {"slug": "a", "channel": ["c1"]}
        cache.reporter_modifs_locales(instantane, [actuelle], [relue])
        assert relue["channel"] is None

    def test_rien_de_modifie_rien_de_reporte(self):
        actuelle = {"slug": "a", "title": "vieux"}
        relue = {"slug": "a", "title": "neuf"}
        assert cache.reporter_modifs_locales({"a": dict(actuelle)}, [actuelle], [relue]) == 0
        assert relue["title"] == "neuf"

    def test_video_disparue_ignoree(self):
        actuelle = {"slug": "a", "title": "x"}
        instantane = {"a": dict(actuelle)}
        actuelle["title"] = "y"
        assert cache.reporter_modifs_locales(instantane, [actuelle], []) == 0


# --- Dans l'application -------------------------------------------------

class TestOnglet:
    """Vraie fenêtre (fixture `app` du conftest), réseau remplacé."""

    VIDEOS_DISQUE = [{"slug": "a", "title": "Ancien titre", "owner": PROPRIO},
                     {"slug": "b", "title": "B", "owner": PROPRIO}]

    @pytest.fixture
    def fen(self, app, fichier, monkeypatch):
        lances = []
        monkeypatch.setattr(app, "api", object())
        monkeypatch.setattr(app, "_myvids_current_owner", lambda: (PROPRIO, "marie"))
        monkeypatch.setitem(app.config_data, "url", SERVEUR)
        # Les fils d'arrière-plan sont notés, pas lancés : chaque test
        # décide de ce que « le serveur » répond.
        monkeypatch.setattr(app, "_run", lambda fn, *a: lances.append((fn, a)))
        app.myvids_videos, app.myvids_filtered, app.myvids_multi = [], [], []
        app.myvids_selected, app.myvids_loaded = None, False
        app._myvids_date_cache = None
        _enregistrer(self.VIDEOS_DISQUE, quand=datetime.now())
        yield app, lances
        app.myvids_videos, app.myvids_filtered, app.myvids_multi = [], [], []
        app.myvids_selected, app.myvids_loaded = None, False
        app._myvids_en_cours, app._myvids_lot_actif = False, False
        app._myvids_date_cache = None
        if app._myvids_minuterie_cache is not None:   # aucune écriture après le test
            app.after_cancel(app._myvids_minuterie_cache)
            app._myvids_minuterie_cache = None
        app._myvids_date_lecture, app._myvids_contenu_enregistre = None, ""
        app._myvids_vider_tableau()

    def _charger(self, app, lances):
        app._myvids_load()
        fn, args = lances[-1]
        assert fn == app._do_myvids_load
        return args                                  # (owner_url, génération, instantané)

    def test_liste_du_disque_affichee_tout_de_suite(self, fen):
        app, lances = fen
        self._charger(app, lances)
        assert [v["slug"] for v in app.myvids_videos] == ["a", "b"]
        assert set(app.myvids_tree.get_children()) == {"a", "b"}
        assert "actualisation" in app.myvids_status.cget("text")
        assert app.myvids_loaded is False            # pas encore à jour

    def test_liste_relue_remplace_et_garde_la_selection(self, fen, monkeypatch):
        app, lances = fen
        owner, gen, instantane = self._charger(app, lances)
        app.myvids_selected = app.myvids_videos[0]
        app.myvids_multi = []
        reconstructions = []
        monkeypatch.setattr(app, "_myvids_render_detail",
                            lambda *a: reconstructions.append(1))
        relues = [{"slug": "a", "title": "Nouveau titre", "owner": PROPRIO}]
        app._myvids_appliquer_chargement(gen, owner, relues, [], [], instantane)
        assert app.myvids_selected is relues[0]
        assert reconstructions == [], "le panneau de détail a été reconstruit"
        assert app.myvids_loaded and not app._myvids_en_cours
        assert "✅" in app.myvids_status.cget("text")

    def test_video_selectionnee_disparue(self, fen, monkeypatch):
        app, lances = fen
        owner, gen, instantane = self._charger(app, lances)
        app.myvids_selected = app.myvids_videos[1]
        app._myvids_appliquer_chargement(gen, owner, [dict(self.VIDEOS_DISQUE[0])],
                                         [], [], instantane)
        assert app.myvids_selected is None

    def test_selection_multiple_reduite_aux_videos_restantes(self, fen):
        app, lances = fen
        owner, gen, instantane = self._charger(app, lances)
        app.myvids_multi = ["a", "b"]
        app._myvids_appliquer_chargement(gen, owner, [dict(self.VIDEOS_DISQUE[0])],
                                         [], [], instantane)
        assert app.myvids_multi == ["a"]

    def test_modification_pendant_l_actualisation_conservee(self, fen):
        app, lances = fen
        owner, gen, instantane = self._charger(app, lances)
        app.myvids_videos[0]["is_draft"] = False     # action faite sur la liste du disque
        relues = [{"slug": "a", "is_draft": True, "owner": PROPRIO}]
        app._myvids_appliquer_chargement(gen, owner, relues, [], [], instantane)
        assert app.myvids_videos[0]["is_draft"] is False

    def test_chargement_depasse_ignore(self, fen):
        app, lances = fen
        owner, gen, instantane = self._charger(app, lances)
        self._charger(app, lances)                   # un second chargement part
        app._myvids_appliquer_chargement(gen, owner, [], [], [], instantane)
        assert [v["slug"] for v in app.myvids_videos] == ["a", "b"]

    def test_lot_en_cours_application_differee(self, fen, monkeypatch):
        app, lances = fen
        owner, gen, instantane = self._charger(app, lances)
        differes = []
        monkeypatch.setattr(app, "after", lambda ms, fn: differes.append(fn))
        app._myvids_lot_actif = True
        app._myvids_appliquer_chargement(gen, owner, [], [], [], instantane)
        assert differes and [v["slug"] for v in app.myvids_videos] == ["a", "b"]

    def test_liste_enregistree_apres_lecture(self, fen):
        app, lances = fen
        owner, gen, instantane = self._charger(app, lances)
        relues = [{"slug": "z", "owner": PROPRIO}]
        app._myvids_appliquer_chargement(gen, owner, relues, [], [], instantane)
        fn, args = lances[-1]
        assert fn == app._myvids_sauver_cache
        fn(*args)
        assert cache.lire(SERVEUR, PROPRIO)["videos"] == relues

    def test_echec_garde_la_liste_du_disque(self, fen):
        app, lances = fen
        owner, gen, instantane = self._charger(app, lances)
        app._myvids_echec_chargement(gen, ConnectionError("coupure"))
        app.update()
        assert [v["slug"] for v in app.myvids_videos] == ["a", "b"]
        assert "actualisation impossible" in app.myvids_status.cget("text")
        assert not app._myvids_en_cours

    def test_sans_fichier_chargement_classique(self, fen, fichier):
        app, lances = fen
        fichier.unlink()
        self._charger(app, lances)
        assert app.myvids_videos == []
        assert "Chargement" in app.myvids_status.cget("text")

    # --- Réenregistrement après une modification dans l'appli -----------

    def _charge(self, app, lances):
        owner, gen, instantane = self._charger(app, lances)
        app._myvids_appliquer_chargement(
            gen, owner, [{"slug": "a", "is_draft": True, "owner": PROPRIO}],
            [], [], instantane)
        fn, args = lances[-1]
        fn(*args)                                    # écriture de la lecture
        return cache.lire(SERVEUR, PROPRIO)["date"]

    def test_modification_reenregistree_date_de_lecture_gardee(self, fen):
        app, lances = fen
        self._charge(app, lances)
        # Lecture faite une heure plus tôt : la date ne doit pas devenir « maintenant ».
        date_lecture = datetime.now().replace(microsecond=0) - timedelta(hours=1)
        app._myvids_date_lecture = date_lecture
        app.myvids_videos[0]["is_draft"] = False     # ex. passée en public
        app._myvids_enregistrer_si_change()
        fn, args = lances[-1]
        assert fn == app._myvids_sauver_cache
        fn(*args)
        lu = cache.lire(SERVEUR, PROPRIO)
        assert lu["videos"][0]["is_draft"] is False
        assert lu["date"] == date_lecture, "« Liste du … » ferait croire à une lecture récente"

    def test_simple_filtre_aucune_ecriture(self, fen):
        app, lances = fen
        self._charge(app, lances)
        avant = len(lances)
        app._myvids_enregistrer_si_change()
        assert len(lances) == avant

    def test_liste_du_disque_jamais_reecrite(self, fen):
        app, lances = fen
        self._charger(app, lances)                   # pas encore relue
        avant = len(lances)
        app.myvids_videos[0]["title"] = "modifié"
        app._myvids_enregistrer_si_change()
        assert len(lances) == avant

    def test_rafale_une_seule_ecriture_planifiee(self, fen, monkeypatch):
        app, lances = fen
        self._charger(app, lances)                   # une liste à filtrer
        app.after_cancel(app._myvids_minuterie_cache)   # minuterie de cet affichage
        app._myvids_minuterie_cache = None
        planifiees, annulees = [], []
        monkeypatch.setattr(app, "after", lambda ms, fn: planifiees.append(fn) or len(planifiees))
        monkeypatch.setattr(app, "after_cancel", annulees.append)
        for _ in range(3):
            app._myvids_apply_filter()
        assert len(planifiees) == 3 and annulees == [1, 2]
        app._myvids_minuterie_cache = None
