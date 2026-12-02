"""
Groupes de co-propriétaires enregistrés sur le poste.

Un enseignant qui travaille toujours avec la même équipe enregistre une fois
la liste de ses collègues sous un nom (« Équipe capsules L1 »), puis la coche
en un clic au téléversement ou sur une sélection de vidéos déjà en ligne.

Logique pure, sans Tkinter ni réseau : les groupes vivent dans le dict de
configuration (clé GROUPES_CLE), que l'appelant enregistre avec
config.save_config. Format : {nom: [{"url": …, "label": …}, …]}.
"""
from __future__ import annotations

import unicodedata

GROUPES_CLE = "groupes_coproprietaires"
LONGUEUR_NOM_MAX = 40          # au-delà, le bouton du groupe déborde de la fenêtre

# Texte que l'enseignant envoie à un collègue absent de l'annuaire. Pod ne
# crée un compte qu'à la PREMIÈRE connexion sur le site : tant qu'elle n'a
# pas eu lieu, aucun outil ne peut désigner ce collègue.
MESSAGE_COLLEGUE = (
    "Bonjour,\n\n"
    "Je souhaite vous ajouter comme co-propriétaire de mes vidéos sur la "
    "plateforme vidéo de l'université. Pour que votre nom apparaisse, "
    "connectez-vous une fois à {site} avec votre identifiant universitaire "
    "(bouton « Se connecter »). Cette première connexion crée votre compte ; "
    "aucune autre démarche n'est nécessaire.\n\n"
    "Merci !"
)


def _sans_barre(url) -> str:
    """URL comparable : les relations Pod arrivent avec ou sans « / » final."""
    return str(url or "").rstrip("/")


def lister_groupes(config: dict) -> dict[str, list[dict]]:
    """Groupes enregistrés, triés par nom. Ignore une entrée mal formée
    (fichier de configuration édité à la main) plutôt que de planter."""
    brut = config.get(GROUPES_CLE)
    if not isinstance(brut, dict):
        return {}
    propres = {}
    for nom, membres in brut.items():
        if not isinstance(membres, list):
            continue
        valides = [{"url": str(m["url"]), "label": str(m.get("label") or m["url"])}
                   for m in membres if isinstance(m, dict) and m.get("url")]
        if valides:
            propres[str(nom)] = valides
    return dict(sorted(propres.items(), key=lambda x: _cle_de_tri(x[0])))


def _cle_de_tri(nom: str) -> str:
    """Ordre alphabétique français : « Équipe » avant « TP », pas après."""
    return unicodedata.normalize("NFD", nom).encode("ascii", "ignore").decode().lower()


def normaliser_nom(nom) -> str:
    """Nom de groupe tel qu'enregistré : espaces superflus retirés, longueur bornée."""
    return " ".join(str(nom or "").split())[:LONGUEUR_NOM_MAX]


def enregistrer_groupe(config: dict, nom, membres: dict[str, str]) -> str:
    """Crée ou remplace le groupe `nom` avec `membres` ({url: libellé}).

    Renvoie le nom retenu. Lève ValueError si le nom est vide ou si le
    groupe n'a aucun membre : un groupe vide ne servirait qu'à encombrer."""
    nom = normaliser_nom(nom)
    if not nom:
        raise ValueError("Donnez un nom au groupe.")
    if not membres:
        raise ValueError("Cochez au moins un collègue avant d'enregistrer le groupe.")
    groupes = lister_groupes(config)
    groupes[nom] = [{"url": url, "label": label} for url, label in membres.items()]
    config[GROUPES_CLE] = groupes
    return nom


def supprimer_groupe(config: dict, nom) -> bool:
    """Retire le groupe `nom`. Renvoie False s'il n'existait pas."""
    groupes = lister_groupes(config)
    if nom not in groupes:
        return False
    del groupes[nom]
    config[GROUPES_CLE] = groupes
    return True


def ajouter_coproprietaires(actuels, ajouts, proprietaire="") -> list[str]:
    """Co-propriétaires après AJOUT : ceux d'avant, dans leur ordre, puis les
    nouveaux. Jamais de retrait, jamais de doublon (URL avec ou sans « / »
    final), et jamais le propriétaire lui-même : il a déjà tous les droits,
    et Pod le compterait deux fois.

    `actuels` peut contenir des URLs ou des objets {"url": …} selon le
    sérialiseur Pod ; on renvoie des URLs."""
    deja = {_sans_barre(proprietaire)} if proprietaire else set()
    sortie = []
    for x in list(actuels or []) + list(ajouts or []):
        url = x.get("url", "") if isinstance(x, dict) else str(x or "")
        cle = _sans_barre(url)
        if cle and cle not in deja:
            deja.add(cle)
            sortie.append(url)
    return sortie
