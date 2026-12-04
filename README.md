# Pod Téléverseur

Application de bureau (Windows / macOS) destinée aux enseignants de l'Université
de Toulouse pour **déposer des vidéos par lot** sur l'instance Esup-Pod
`videos.utoulouse.fr` et **gérer leurs propres vidéos**, sans passer par
l'interface web.

Version légère dérivée de **PodAdmin** : les modules d'administration (groupes
d'accès, réaffectation, inventaire, modération…) ont été retirés.

---

## Fonctions

- **📂 Téléversement** — dépôt par lot (glisser-déposer), titres éditables,
  propriétaires additionnels communs, lancement automatique de l'encodage.
  Les gros fichiers (> 150 Mo) passent par le téléversement **par morceaux**
  (chunké) pour absorber les coupures de la passerelle.
- **🎞️ Mes vidéos** — gestion des vidéos **du propriétaire sélectionné**,
  et de celles dont il est co-propriétaire :
  - tableau triable, recherche et filtres en pastilles (statut, encodage,
    chaîne, type, rôle) ;
  - renommer, changer le **statut** (Brouillon / Public / Restreint) ;
  - changer le **type** et les **disciplines**, gérer les **co-propriétaires**,
    les **chaînes et thèmes** ;
  - **sous-titres** (ajout / suppression de pistes `.vtt` / `.srt`) ;
  - **Remplacer** le fichier source puis **ré-encoder** (le titre, les chaînes
    et les droits sont conservés) ;
  - **sélection multiple** : statut, chaîne, type et disciplines sur un lot.

  Pas de suppression de vidéo (retirée en 3.4.2).

  L'onglet **se rafraîchit automatiquement** quand on change de propriétaire
  (dans l'onglet Téléversement).
- **⚙️ Configuration** — connexion à l'instance (jeton) + choix du compte
  déposant.
- **📋 Journal** — historique horodaté des opérations.

---

## Installation (utilisateurs)

Télécharger le livrable adapté depuis la page **Releases** du dépôt :

| Système  | Fichier                          | Usage                                   |
|----------|----------------------------------|-----------------------------------------|
| Windows  | `PodTeleverseur-Setup.exe`       | Installeur (menu Démarrer + désinstalleur) |
| Windows  | `PodTeleverseur.exe`             | Version portable (sans installation)    |
| macOS    | `PodTeleverseur.dmg`             | Glisser l'app dans Applications         |
| macOS    | `PodTeleverseur-macOS.zip`       | Archive `.app`                          |

**macOS — premier lancement** : l'app n'étant pas signée, Gatekeeper la bloque.
Faire un **clic droit → Ouvrir**, ou Réglages Système → Confidentialité et
sécurité → « Ouvrir quand même », ou en Terminal : `xattr -cr /Applications/PodTeleverseur.app`.
Les runners macOS de GitHub étant Apple Silicon, l'app est **arm64**.

---

## Compilation (mainteneur)

Les exécutables sont fabriqués automatiquement par **GitHub Actions**
(`.github/workflows/build.yml`), pour Windows et macOS en un seul run.

- **Build manuel** : onglet *Actions* → *Build installers* → *Run workflow*.
  Récupérer les fichiers dans les *artifacts* du run.
- **Release** : pousser un tag `v*` (ex. `v3.0.0`) crée une *Release* GitHub
  avec tous les livrables attachés.

  ```bash
  git tag v3.0.0
  git push origin v3.0.0
  ```

> ⚠️ Le dossier caché `.github/` est souvent oublié lors d'un premier envoi.
> Vérifier qu'il est bien présent dans le dépôt (sinon le workflow n'existe pas).

### Compilation locale (optionnelle)

```bash
python -m pip install -r requirements.txt pyinstaller
# Windows :
python -m PyInstaller --onefile --windowed --name PodTeleverseur ^
  --collect-all customtkinter --collect-all keyring --collect-all tkinterdnd2 ^
  --add-data "assets;assets" app.py
# macOS/Linux : remplacer "assets;assets" par "assets:assets"
```

---

## Architecture (fichiers)

| Fichier                  | Rôle                                                        |
|--------------------------|-------------------------------------------------------------|
| `app.py`                 | Interface graphique (CustomTkinter) + logique des onglets   |
| `pod_api.py`             | Client de l'API REST Esup-Pod (jeton Bearer)                |
| `pod_chunked.py`         | Téléversement / remplacement **par morceaux** (session web) |
| `tableau.py`             | Tableau natif stylé, filtres en pastilles (repris de PodAdmin) |
| `cache_mes_videos.py`    | Dernière liste « Mes vidéos » gardée sur le poste (affichage immédiat) |
| `groupes_coproprietaires.py` | Groupes de co-propriétaires enregistrés sur le poste, ajout en lot (logique pure) |
| `config.py`              | Configuration + stockage sécurisé du jeton (keyring OS)     |
| `verifier_mes_videos.py` | Sonde de diagnostic (filtre propriétaire côté serveur)      |
| `assets/`                | Logo Université de Toulouse + icônes                        |

---

## Sécurité — compte véhicule DEPOT

Le téléversement par morceaux (gros fichiers, et le **Remplacer**) exige une
**session web**. L'application embarque pour cela un compte véhicule **DEPOT**
(identifiants dans `config.py`). Ce compte a le **statut d'équipe** (is_staff),
ce qui lui permet de créer une vidéo puis de la réattribuer au bon propriétaire,
et de finaliser un remplacement de fichier sur la vidéo d'un enseignant.

> ⚠️ **Conséquence** : les identifiants DEPOT étant embarqués dans l'exécutable
> distribué, ils sont techniquement **extractibles**. Comme DEPOT est is_staff,
> quiconque récupère l'exe obtient une session web disposant des droits d'équipe
> sur l'instance. Le dépôt de ce code doit donc rester **privé** et la diffusion
> de l'exécutable maîtrisée (usage interne, enseignants de confiance).

Le **jeton API** de l'utilisateur, lui, n'est jamais embarqué : il est stocké
dans le coffre-fort de l'OS (Windows Credential Manager / macOS Keychain), par
poste, avec repli fichier à permissions restreintes.

---

## Diagnostic

Avant d'ajouter ou de fiabiliser une fonction, valider le protocole API par
sonde plutôt que supposer. `verifier_mes_videos.py` (lecture seule) teste si
l'instance sait filtrer les vidéos par propriétaire côté serveur (`?owner=`),
ce qui permettrait à l'onglet « Mes vidéos » d'éviter un scan complet.

```bash
python verifier_mes_videos.py
```

---

*Développé par Cédric MONNA (support-pod@utoulouse.fr) — service MFCA,
Université de Toulouse. Usage interne, non redistribuable.*

---

## Apparence — module partagé `theme.py`

`theme.py` est **commun à PodAdmin, au Téléverseur v2 et au Téléverseur v3**.
Les faire diverger reviendrait à corriger trois fois le même défaut — et à en
oublier deux. Une correction de palette faite ici bénéficie aux trois outils.

⚠️ **Toute couleur est un COUPLE `(clair, sombre)`.** Une teinte écrite seule
s'applique telle quelle aux deux thèmes. L'application en comptait **124** avant
le portage : chacune serait devenue illisible dès l'ouverture du mode clair.
Un test l'interdit désormais.

⚠️ **Le contraste se calcule, il ne s'apprécie pas à l'œil.** Toutes les teintes
de texte atteignent 4,5:1 (WCAG 2.1 AA) sur l'ensemble de l'échelle de surfaces,
dans les deux modes ; `theme.verifier_palette()` le contrôle et un test l'appelle.

## Mode clair / sombre

L'application était figée en mode sombre. Un bouton de bascule figure en pied de
barre latérale, et le choix est **enregistré** : un enseignant qui préfère le
mode clair ne doit pas le redemander à chaque dépôt. Sombre reste le défaut —
c'était le seul mode avant la 3.1.

## Tests

Premiers tests de cette application (elle n'en avait aucun) :

```bash
python -m pytest tests/ -q
```

Ils couvrent la palette, la bascule de thème, la structure des onglets et
l'absence de superposition de widgets. ⚠️ Pour ce dernier point, **ne pas
filtrer sur `winfo_class()`** : il renvoie « Frame » pour tous les widgets
CustomTkinter, `CTkOptionMenu` compris — un filtre sur cette base ne compare
plus rien et laisse passer le défaut qu'il devait détecter.

⚠️ **Lancer les fichiers de tests un par un** sur un poste en Python 3.14 :
la suite complète en un seul processus plante (« access violation » à la
création d'une deuxième fenêtre CTk, constaté le 04/12/2026, même sur main).

```powershell
Get-ChildItem tests\test_*.py | % { python -m pytest $_.FullName -q }
```

Échecs connus et antérieurs : 2 tests de `test_mise_a_jour.py`.


---

## Mises à jour (depuis la 3.2.0)

Même dispositif que Pod Téléverseur v2, pour que cette version puisse le
remplacer sans changer les habitudes :

- **Bandeau** en pied de barre latérale quand une version plus récente existe.
- **Mise à jour obligatoire** (`obligatoire: true` dans `version.json`) : une
  fenêtre modale empêche d'utiliser l'application. Message fixe et neutre
  (`MESSAGE_BLOCAGE`), sans raison ; deux issues seulement — télécharger ou
  quitter (la croix et Alt+F4 quittent aussi).
- **Verrou local** : un blocage confirmé par le serveur reste actif même sans
  réseau, pour qu'on ne puisse pas le contourner en coupant la connexion. Il ne
  vaut que pour la version qui l'a déclenché.

⚠️ **La version n'est définie qu'à UN endroit : `__version__.py`.** À la
reprise de cette v3, `app.py` annonçait 3.0.0 et `config.py` 3.1.0 — c'est
`app.py` qui fait foi, l'application se serait donc crue en retard en
permanence. `version.txt` doit concorder : un test le vérifie.

La mise en place (dépôt public, jeton, secret) et la procédure de publication
obligatoire sont décrites dans **`MISE_EN_PLACE_MISES_A_JOUR.md`**. Le
**blocage à distance** (« bloquer » / « débloquer » dans Run workflow, repris
de PodAdmin) est décrit dans **`BLOCAGE.md`**.

## Onglet « Mes vidéos »

N'affiche **que** les vidéos du propriétaire sélectionné. Le filtrage est
demandé au serveur (paramètre `owner`) **et refait systématiquement côté
client** : si l'instance ignorait ce paramètre, elle renverrait toutes les
vidéos de la plateforme. ⚠️ Ne jamais supprimer le filtre client
(`TestFiltreProprietaire`). Depuis la 3.3.3, les vidéos dont le compte est
**co-propriétaire** y entrent aussi (repère 👥). Aucune suppression de vidéo
n'est proposée, ni pour une vidéo ni en lot (retirée en 3.4.2,
`tests/test_sans_suppression.py`).

⚠️ Le filtre serveur `owner=` ne renvoie que les vidéos POSSÉDÉES. Les vidéos
en co-propriété exigent le filtre `additional_owners`, ou à défaut une lecture
complète — jamais le seul filtre `owner`.

⚠️ Défaut corrigé en 3.3.3 : sur une URL de compte finissant par « / » (la
forme de l'API), l'id numérique n'était jamais extrait, et une vidéo dont
`owner` est l'URL n'était pas reconnue. Les tests passent désormais par la
vraie fonction `_myvids_owner_ids`, et non par un ensemble fourni à la main.

⚠️ **Le filtre serveur est facultatif.** Le format accepté pour `owner` varie
d'une instance à l'autre : sur videos.utoulouse.fr, `owner=<URL>` est refusé
(« Sélectionnez un choix valide »). Une version antérieure ne tentait que cette
forme, et son échec vidait tout l'onglet. L'application essaie désormais l'id
numérique, l'URL, puis `owner__username`, et se rabat sur une lecture complète
— toujours re-filtrée côté client (`TestFiltreServeurFacultatif`).

**Tableau natif et pastilles (depuis la 3.5.0, repris de PodAdmin 1.12/1.13).**
La liste est un `ttk.Treeview` (`myvids_tree`, colonnes `ENTETES_MES_VIDEOS`) :
plus de plafond à 300 lignes, tri par les en-têtes Titre et Ajoutée le
(`_myvids_tri`), flèches haut et bas. Les filtres sont des `PastilleFiltre`
(module `tableau.py`) dans une `RangeeFluide` qui passe à la ligne ; ils gardent
l'interface d'un menu déroulant (get, set, values), le filtrage n'a pas changé.
Pastille « Rôle » : propriétaire ou co-propriétaire.

- ⚠️ Un Treeview n'a que des couleurs simples : `_basculer_theme` appelle
  `styler_tableaux` à chaque changement de mode.
- ⚠️ Sélection native coupée (`selectmode="none"`) : les teintes « courante »
  et « multi » sont des étiquettes posées par `_myvids_teinter_lignes`, une
  seule par ligne.


## Discipline au téléversement (depuis la 3.3.0)

Réglage commun au lot, à côté du Type, comme dans PodAdmin. **Facultatif** :
l'imposer pousserait à choisir au hasard. Rattachée après la création de chaque
vidéo, par PATCH avec une **liste** d'URLs ; un échec ne fait pas échouer le
dépôt. Mémorisée pour la relance des échecs.

⚠️ Placée en ligne 1 : la ligne 2, colonnes 2-3, porte déjà « Propriétaires
additionnels », et Tk superpose sans prévenir deux widgets sur la même cellule.


## Couleurs (depuis la 3.3.1)

Mêmes règles que PodAdmin : utilitaires en gris (`C_NEUTRE`) avec texte sombre
en mode clair (`T_SUR_NEUTRE` — du blanc sur ce gris donne 2,44:1, illisible),
action de masse en orange, une seule action principale colorée par écran,
menus et listes en `STYLE_CHAMP` / `STYLE_ZONE`. Aucune teinte seule : un test
(`TestHierarchieDesCouleurs`) l'interdit.


## Remplacement de la v2 (depuis la 3.3.2)

La v3 publie dans le **même dépôt de releases** que la v2
(`podteleverseur-releases`) et son installeur porte le **même AppId**
Inno Setup : installée sur un poste en v2, elle la remplace sur place.

⚠️ Conséquence de ce dépôt commun : publier une v3 y réécrit `version.json`
en 3.x — tous les postes en v2 reçoivent alors le bandeau et téléchargent la
v3, avec l'onglet « Mes vidéos ». Ne publier la v3 qu'au moment de la bascule ;
cocher « obligatoire » bloquerait tous les postes encore en v2.


## Sélection multiple dans « Mes vidéos » (depuis la 3.4.0)

Ctrl+clic, Maj+clic (plage) et « ☑ Tout sélectionner ». Le panneau de lot a
la même présentation que celui de PodAdmin (`_myvids_render_lot`, teintes
`COULEURS_LOT`) : liste des vidéos concernées, boutons Mettre en brouillon /
Rendre public / Rendre restreint / Affecter à une chaîne (ajout ou
remplacement, calcul `calculer_chaines_themes` repris de PodAdmin), Classement
(type, disciplines), « 🛑 Interrompre le traitement », « ✖ Annuler la
sélection ». Chaque action demande confirmation. Absents par rapport à
PodAdmin : « Restreindre au groupe… » (pas de groupes d'accès) et la zone de
suppression (retirée en 3.4.2).

- ⚠️ L'interruption est **propre** : la vidéo en cours est terminée, le lot
  s'arrête avant la suivante (`myvids_lot_interrompu`).
- ⚠️ Chaque vidéo est traitée **indépendamment** : un échec n'arrête pas le lot,
  le bilan compte réussites et échecs (détail au Journal).
- ⚠️ CTkButton agit au **relâchement** du clic : les liaisons
  `<Control-ButtonRelease-1>` / `<Shift-ButtonRelease-1>` doivent renvoyer
  "break", sinon un Ctrl+clic déclenche aussi une sélection simple.

Sur une vidéo seule : « 🏷️ Disciplines… » à côté du type (section
Classement) et « 🗂 Chaînes et thèmes… » dans Relations. Les sélecteurs
`ChannelPicker` et `ChainesThemesPicker` sont repris de PodAdmin à l'identique.


La barre « Modifier en masse » a été retirée en 3.4.1 (comme dans PodAdmin) :
le type d'un lot passe par le panneau de sélection, bouton « Appliquer le type
à N vidéos » puis confirmation.

**Rapidité (3.8.0, repris de PodAdmin 1.18.1).** Le panneau de lot est
construit une fois (`_myvids_construire_lot`) puis seulement rempli
(`_myvids_remplir_lot`) ; `_myvids_repeindre_selection` ne repeint que les
lignes dont la teinte change. 2000 vidéos, 50 Ctrl+clics : 29,9 s → 1,7 s.
⚠️ Ne jamais revenir à un widget par ligne ni à une reconstruction par clic.

**Petite fenêtre (3.8.0, repris de PodAdmin 1.17.1).** Panneau de détail à
`LARGEUR_MIN_DETAIL` (320 px) au moins, textes en `fill="x"` +
`theme.replier_a_la_largeur`, colonne Titre recalculée par
`tableau.colonne_elastique` : `stretch=True` seul rognait les colonnes de
droite d'un Treeview jamais élargi.

## État (04/12/2026)

- **3.8.0 publiée** depuis main (c8e3934, run 47269304191) sur
  `podteleverseur-releases` : groupes de co-propriétaires, sélecteur en
  tableau natif, sélection multiple rapide, petite fenêtre lisible.
- Publication : Actions → « Build installers » → Run workflow sur main,
  `version` = OUI (numéro lu dans `__version__.py`, `version.txt` à aligner).
- Pistes non faites : proposer de fermer l'appli après ouverture de la page de
  mise à jour (PodAdmin 1.18.0) ; démarrage sans WMI (`demarrage_rapide.py` de
  PodAdmin) seulement si le build passe en Python 3.12 ou plus.
