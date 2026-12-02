"""Pagination : listes complètes malgré les 12 éléments par page de Pod (3.4.3).

Le serveur de l'université impose 12 éléments par page et ignore `limit`.
Les plafonds fixes (calculés pour 100 par page) coupaient l'annuaire des
co-propriétaires vers 960 comptes et la lecture complète du fonds vers
3 600 vidéos ; types, disciplines et sites n'étaient lus que sur une page.
Correctif repris de PodAdmin 1.13.2. Lecture de 4 pages à la fois une fois
le total connu (3.6.1, reprise de PodAdmin 1.13.6).
"""
import json
import threading
import time
from urllib.parse import parse_qs, urlsplit

import pytest

import pod_api
from pod_api import PodAPI

BASE = "https://pod.exemple.fr/rest"
PAR_PAGE = 12


class ServeurPagine:
    """Doublure de requests.Session : sert `total` éléments par pages de 12,
    comme le serveur réel, quel que soit le `limit` demandé."""

    class _Reponse:
        def __init__(self, donnees):
            self.status_code = 200
            self.url = BASE
            self._donnees = donnees
            self.text = json.dumps(donnees)

        def json(self):
            return self._donnees

    def __init__(self, total, annonce=None, en_panne=(), delai=0.0):
        self.total = total
        self.annonce = total if annonce is None else annonce
        self.en_panne = set(en_panne)     # pages qui échouent une fois
        self.delai = delai
        self.appels = 0
        self.en_cours = 0
        self.simultanees_max = 0
        self.headers = {}
        self._verrou = threading.Lock()

    def get(self, url, params=None, **kw):
        # Le numéro de page arrive dans l'URL `next` (lecture séquentielle)
        # ou dans `params` (lecture parallèle), comme sur le vrai serveur.
        page = int((params or {}).get("page")
                   or parse_qs(urlsplit(url).query).get("page", ["1"])[0])
        with self._verrou:
            self.appels += 1
            self.en_cours += 1
            self.simultanees_max = max(self.simultanees_max, self.en_cours)
        try:
            time.sleep(self.delai)
            with self._verrou:
                if page in self.en_panne:
                    self.en_panne.discard(page)
                    return self._Reponse(None)
        finally:
            with self._verrou:
                self.en_cours -= 1
        debut = (page - 1) * PAR_PAGE
        fin = min(debut + PAR_PAGE, self.total)
        chemin = urlsplit(url).path
        suivante = f"https://pod.exemple.fr{chemin}?page={page + 1}" if fin < self.total else None
        return self._Reponse({"count": self.annonce, "next": suivante,
                              "results": [{"id": i} for i in range(debut, fin)]})


def _api(total, annonce=None, **kw):
    api = PodAPI("https://pod.exemple.fr", "jeton-de-test")
    api.session = ServeurPagine(total, annonce, **kw)
    return api


class TestListesCompletes:

    def test_annuaire_au_dela_de_80_pages(self):
        """get_all_users plafonnait à 80 pages : 960 comptes sur 5 000."""
        api = _api(5000)
        assert len(api.get_all_users()) == 5000

    def test_fonds_au_dela_de_300_pages(self):
        """Lecture complète de « Mes vidéos » (filtre refusé) : 3 600 au plus."""
        api = _api(4000)
        assert len(api.get_all_videos()) == 4000

    @pytest.mark.parametrize("methode", ["get_types", "get_disciplines", "get_sites"])
    def test_listes_de_reference_sur_plusieurs_pages(self, methode):
        api = _api(30)
        assert [x["id"] for x in getattr(api, methode)()] == list(range(30))


class TestPagesNecessaires:

    def test_le_plafond_est_un_minimum(self):
        assert PodAPI._pages_necessaires({"count": 24, "results": [{}] * 12}, 300) == 300

    def test_releve_d_apres_le_total(self):
        # 1 000 / 12 = 83,3 → 84 pages, + 1 pour un ajout pendant la lecture.
        assert PodAPI._pages_necessaires({"count": 1000, "results": [{}] * 12}, 80) == 85

    def test_garde_fou_absolu(self):
        page = {"count": 10**9, "results": [{}] * 12}
        assert PodAPI._pages_necessaires(page, 80) == pod_api.PAGES_MAX_ABSOLU

    @pytest.mark.parametrize("page", [
        [], None, {"results": [{}] * 12}, {"count": "12", "results": [{}]},
        {"count": 50, "results": []},
    ])
    def test_reponse_inattendue_garde_le_plafond(self, page):
        assert PodAPI._pages_necessaires(page, 80) == 80

    def test_total_sous_estime_ne_boucle_pas_sans_fin(self, monkeypatch):
        """Un serveur qui annonce un total énorme mais dont `next` ne s'arrête
        jamais : la lecture s'arrête au garde-fou."""
        monkeypatch.setattr(pod_api, "PAGES_MAX_ABSOLU", 50)
        api = _api(10**6, annonce=10**6)
        api._paginate("/videos/", max_pages=10)
        assert api.session.appels == 50


class TestPagesEnParallele:
    """3.6.1 : pages 2 à N lues 4 à la fois (PodAdmin 1.13.6)."""

    def test_pages_lues_en_meme_temps(self):
        api = _api(12 * 20, delai=0.02)
        assert [x["id"] for x in api.get_all_videos()] == list(range(240))
        assert 1 < api.session.simultanees_max <= pod_api.OUVRIERS_PAGES

    def test_ordre_et_nombre_d_appels_inchanges(self):
        api = _api(100)
        assert [x["id"] for x in api.get_all_videos()] == list(range(100))
        assert api.session.appels == 9          # ceil(100 / 12), aucune page relue

    def test_page_en_echec_repli_sequentiel_sans_doublon(self):
        """Une page illisible abandonne le lot entier : la lecture reprend
        par `next` à la page 2, sans trou ni doublon."""
        api = _api(60, en_panne={3})
        assert [x["id"] for x in api.get_all_videos()] == list(range(60))

    def test_element_ajoute_pendant_la_lecture(self):
        """Total annoncé dépassé : le `next` de la dernière page est suivi."""
        api = _api(30, annonce=24)
        assert [x["id"] for x in api.get_all_videos()] == list(range(30))

    def test_pagination_par_decalage_reste_sequentielle(self):
        """Sans `?page=` dans `next`, le numéro de page n'a pas de sens."""
        api = PodAPI("https://pod.exemple.fr", "jeton-de-test")
        page1 = {"count": 24, "next": "https://pod.exemple.fr/rest/videos/?offset=12",
                 "results": [{}] * 12}
        assert api._pages_en_parallele(BASE, {}, page1, 300, None, 12) is None
