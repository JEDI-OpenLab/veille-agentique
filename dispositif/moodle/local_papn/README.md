# Dépôt PAPN (`local_papn`)

Petit greffon Moodle qui permet à **un script** de déposer, par service web, la nouveauté de la semaine d’un cours : **une page** et **un test**, tous deux **masqués**. Un humain les relit, puis les rend visibles.

Il a été écrit pour l’expérimentation *Veiller et contredire* (JEDI-OpenLab, Centrale Lille), où une cellule d’agents d’IA prépare chaque semaine un « colis » pour un cours Moodle destiné à des enseignants. Les agents n’ont aucun accès à Moodle : c’est un script sans IA qui appelle ce greffon.

Statut : **alpha**. Éprouvé sur Moodle 5.3 (un seul site, un seul cours). Requiert Moodle 5.0 ou plus, à cause des banques de questions rattachées à une activité.

## Pourquoi un greffon

Les services web de Moodle savent poster dans un forum, mais ne savent ni créer une page avec son contenu, ni importer des questions au format GIFT. Le greffon ajoute ces deux fonctions, et seulement elles.

## Ce qu’il fait

| Fonction | Ce qu’elle crée |
|---|---|
| `local_papn_creer_page` | Une activité **Page**, masquée, dans la section indiquée, avec le HTML reçu. |
| `local_papn_creer_test` | Les questions GIFT, importées dans la **banque du cours** (catégorie `Conception PAPN / <semaine>`), puis une activité **Test** masquée qui les reprend toutes : propositions mélangées, retour immédiat, tentatives illimitées, tout visible pendant et après. |

## Ses garde-fous

- **Un seul cours** et **un seul compte**, fixés dans les réglages du greffon. Tout autre appel est refusé.
- **Une capacité propre**, `local/papn:deposer`, attribuée à aucun rôle par défaut.
- **Tout est créé masqué.** Rendre visible reste un geste humain.
- **Une semaine ne se dépose qu’une fois** : l’identifiant de l’activité (`papn-2026-S49-page`, `papn-2026-S49-test`) et la catégorie de la semaine font foi ; un second envoi est refusé, sans rien créer.
- **Rien n’est jamais modifié ni supprimé.**
- Textes limités à 200 000 caractères ; semaine au format `2026-S49`.

Le greffon ne contient aucun secret : le cours et le compte autorisés se règlent dans l’administration de Moodle, les jetons restent chez l’appelant.

## Installation

1. **Copier le dossier** sous le nom `papn` dans le répertoire des greffons locaux :
   - Moodle 5.1 et plus : `<moodle>/public/local/papn`
   - avant : `<moodle>/local/papn`

   Si votre Moodle autorise l’installation par archive, *Administration du site › Plugins › Installer des plugins*, avec `local_papn.zip`, fait la même chose.
2. **Administration du site › Notifications** : Moodle détecte le greffon et l’installe.
3. **Réglages** (*Plugins › Plugins locaux › Dépôt PAPN*) : l’identifiant du **cours**, et l’identifiant du **compte** autorisé à déposer.
4. **Capacité** : autoriser `local/papn:deposer` au rôle système du compte de dépôt (chez nous, un rôle « Service web PAPN » qui n’a, en plus, que `webservice/rest:use`).
5. **Service web** : ajouter `local_papn_creer_page` et `local_papn_creer_test` au service externe du compte, et lui créer un jeton.

Il faut aussi, bien sûr, que les services web et le protocole REST soient activés.

## Appeler les fonctions

Paramètres communs : `courseid` (le cours réglé), `section` (numéro de section, 0 à 50 ; créée si absente), `semaine` (`2026-S49`), `nom`.

- `local_papn_creer_page` : en plus, `contenu` (HTML de la page). Renvoie `cmid`, `idnumber`, `visible` (toujours faux).
- `local_papn_creer_test` : en plus, `gift` (questions au format GIFT) et `intro` (facultatif, HTML). Renvoie `cmid`, `idnumber`, `questions` (nombre importé), `categorie`, `visible`.

Exemple, en ligne de commande :

```bash
curl -s https://moodle.example/webservice/rest/server.php \
  --data-urlencode wstoken=VOTRE_JETON \
  --data-urlencode wsfunction=local_papn_creer_test \
  --data-urlencode moodlewsrestformat=json \
  --data-urlencode courseid=2 --data-urlencode section=1 \
  --data-urlencode semaine=2026-S49 \
  --data-urlencode "nom=Testez-vous" \
  --data-urlencode gift@questions.gift
```

Chez nous, l’appelant est `dispositif/moodle/deposer.py`, qui vérifie aussi la page avant l’envoi (ni script, ni iframe, ni formulaire) et **retient l’annonce du forum** si le greffon refuse la page ou le test.

## Ce qu’il ne fait pas

- Il ne vérifie pas la qualité pédagogique : c’est le travail de la cellule, puis d’un humain.
- Il ne gère pas les images ni les fichiers joints.
- La catégorie écrite dans le fichier GIFT (`$CATEGORY:`) est ignorée : c’est le greffon qui la choisit.

## Licence

Code publié avec le dépôt *Veiller et contredire*, sous licence MIT. Moodle étant sous GPL v3, une diffusion dans le répertoire officiel des plugins demanderait de passer le greffon sous GPL v3 ou plus.
