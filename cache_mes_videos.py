"""
Cache disque de l'onglet « Mes vidéos ».

Garde la dernière liste lue pour un compte, afin de l'afficher dès le
lancement pendant que le serveur est relu en arrière-plan : sans lui,
l'enseignant attendait la lecture complète à chaque ouverture de l'appli.
Le fichier reste sur le poste, à côté de la configuration (~/.pod_televerseur.json).

Aucune dépendance à Tkinter ni au réseau : tout se teste seul.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timedelta

CHEMIN = os.path.join(os.path.expanduser("~"), ".pod_televerseur_mes_videos.json")

# Version du format : un fichier d'un autre format est ignoré, jamais interprété.
FORMAT = 1

# Au-delà, la liste ressemble trop peu à la réalité pour être montrée, même
# brièvement : mieux vaut attendre la lecture du serveur.
AGE_MAX = timedelta(days=30)

_ABSENT = object()   # distingue « champ absent » de « champ à None »


def _cle(url: str) -> str:
    """Forme comparable d'une URL (l'API ajoute ou non la barre finale)."""
    return str(url or "").strip().rstrip("/")


def lire(serveur: str, proprietaire: str, chemin: str | None = None,
         maintenant: datetime | None = None) -> dict | None:
    """Liste enregistrée pour ce serveur et ce compte, ou None.

    Renvoie {"date": datetime, "videos": [...], "chaines": [...], "themes": [...]}.
    None si le fichier manque, est illisible, d'un autre format, d'un autre
    compte ou d'un autre serveur, ou trop ancien. Un cache n'est qu'un
    raccourci : aucune de ces situations n'est une erreur pour l'utilisateur.
    """
    if not (_cle(serveur) and _cle(proprietaire)):
        return None
    try:
        with open(chemin or CHEMIN, encoding="utf-8") as f:
            donnees = json.load(f)
        date = datetime.fromisoformat(donnees["date"])
        if (donnees.get("format") != FORMAT
                or _cle(donnees.get("serveur")) != _cle(serveur)
                or _cle(donnees.get("proprietaire")) != _cle(proprietaire)):
            return None
        videos = donnees["videos"]
        if not isinstance(videos, list):
            return None
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if (maintenant or datetime.now()) - date > AGE_MAX:
        return None
    return {"date": date, "videos": videos,
            "chaines": donnees.get("chaines") or [],
            "themes": donnees.get("themes") or []}


def serialiser(serveur: str, proprietaire: str, videos: list, chaines: list,
               themes: list, maintenant: datetime | None = None) -> str:
    """Contenu du fichier, en texte. À appeler dans le fil de l'interface :
    les dictionnaires des vidéos y sont modifiés, et les parcourir depuis un
    autre fil pendant une modification lèverait une erreur."""
    return json.dumps({
        "format": FORMAT,
        "serveur": _cle(serveur),
        "proprietaire": _cle(proprietaire),
        "date": (maintenant or datetime.now()).isoformat(timespec="seconds"),
        "videos": videos, "chaines": chaines, "themes": themes,
    }, ensure_ascii=False)


def ecrire(contenu: str, chemin: str | None = None) -> None:
    """Écrit le fichier d'un seul coup (fichier temporaire puis remplacement) :
    une appli fermée en pleine écriture ne laisse jamais un cache tronqué.
    Lève OSError (disque plein, droits) : l'appelant la note au journal."""
    chemin = chemin or CHEMIN   # lu à l'appel, pour pouvoir le rediriger (tests)
    temporaire = chemin + ".tmp"
    with open(temporaire, "w", encoding="utf-8") as f:
        f.write(contenu)
    os.replace(temporaire, chemin)


def reporter_modifs_locales(instantane: dict, actuelles: list, nouvelles: list) -> int:
    """Reporte sur la liste relue les modifications faites PENDANT sa lecture.

    `instantane` : copie {slug: champs} des vidéos affichées au début de la
    lecture ; `actuelles` : ces mêmes vidéos maintenant. Un champ qui a changé
    entre les deux a été modifié dans l'appli (statut, chaîne…) alors que la
    lecture du serveur était peut-être déjà passée : sans ce report, la
    modification, pourtant enregistrée sur Pod, disparaîtrait de l'écran.
    Renvoie le nombre de vidéos concernées.
    """
    par_slug = {v.get("slug"): v for v in nouvelles if v.get("slug")}
    reportees = 0
    for actuelle in actuelles:
        avant = instantane.get(actuelle.get("slug"))
        cible = par_slug.get(actuelle.get("slug"))
        if avant is None or cible is None:
            continue
        changes = {k: v for k, v in actuelle.items() if avant.get(k, _ABSENT) != v}
        if changes:
            cible.update(changes)
            reportees += 1
    return reportees
