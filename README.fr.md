# Journal alimentaire et des symptômes

[English](README.md) · [Magyar](README.hu.md) · [Deutsch](README.de.md) · [Español](README.es.md) · **Français** · [Polski](README.pl.md) · [Português](README.pt.md) · [中文](README.zh.md)

Une petite application web auto-hébergée qui permet aux familles de noter les repas, les symptômes et les selles d'un enfant, et de remettre au médecin une synthèse claire. Interface en français, anglais, hongrois, allemand, espagnol, polonais, portugais et chinois.

- Repas avec ingrédients, les 14 allergènes de l'UE, déclencheurs digestifs (FODMAP, histamine, graisses…) et origine des aliments
- Symptômes avec intensité, durée et repas qui les a précédés ; selles selon l'échelle de Bristol
- Tableaux de fréquence comparés à la moyenne générale, avec une mention statistique « à surveiller »
- Phases d'éviction / réintroduction / traitement, comparées à la période précédente
- Rapport imprimable (A4 / PDF) et lien de partage en lecture seule, à durée limitée, avec code QR pour le médecin
- Plusieurs profils d'enfants, connexion avec sessions, thème clair/sombre, sauvegarde complète en JSON

Bibliothèque standard Python + SQLite : aucune dépendance externe, et le navigateur ne charge rien depuis d'autres serveurs.

> **Important :** le journal fournit des statistiques de fréquence, pas un diagnostic, et ne remplace pas le médecin. N'excluez un aliment qu'après avis d'un allergologue ou d'un gastro-entérologue : une éviction prématurée peut fausser les résultats des examens. En cas de symptômes aigus (difficultés respiratoires, gonflement du visage ou de la langue, vomissements répétés, somnolence inhabituelle), appelez immédiatement le 112 (ou le 15).

## Démarrage rapide (Docker)

Image prête à l'emploi sur GitHub Packages (`ghcr.io/maallsipsec-maker/food-diary`, amd64 et arm64, reconstruite à chaque version) :

```
docker run -d --name food-diary --restart unless-stopped -p 127.0.0.1:8080:8080 -v naplo-data:/data \
  -e AUTH_USERS="anne:motdepasse1,paul:motdepasse2" ghcr.io/maallsipsec-maker/food-diary:latest
```

Ou avec le `docker-compose.yml` fourni : `docker compose pull && docker compose up -d` (image prête) ou `docker compose up -d --build` (compilation depuis les sources). Modifiez d'abord les mots de passe qu'il contient. La base de données se trouve dans le volume `naplo-data` et est conservée lors des mises à jour de l'image.

Le conteneur écoute sur `127.0.0.1:8080` ; placez devant un proxy inverse avec HTTPS, par exemple Caddy :

```
journal.example.fr {
    reverse_proxy 127.0.0.1:8080
}
```

Ne l'exposez pas sans HTTPS : le mot de passe et le cookie de session circuleraient en clair.

Derrière un proxy inverse, le conteneur voit le proxy comme la passerelle du réseau Docker. Indiquez cette adresse dans `TRUSTED_PROXIES` (voir `docker network inspect`), sinon la limite de tentatives de connexion considère tous les clients comme une seule IP.

L'image est construite et publiée par `.github/workflows/docker.yml` à chaque nouvelle version GitHub (par ex. le tag `v1.2.0`) ; elle peut aussi être lancée manuellement depuis l'onglet Actions.

## Proxmox LXC (sans Docker)

Dans un conteneur Debian/Ubuntu (nesting inutile), en root, depuis le dossier décompressé :

```
sh install.sh
nano /etc/naplo.env        # définir les mots de passe
systemctl enable --now naplo
```

Mise à jour vers une nouvelle version depuis le dossier décompressé : `sh deploy.sh` (la base de données et les mots de passe sont conservés).

Mise à jour en un seul fichier : `sh tools/build-deploy.sh` génère `naplo-deploy.sh`, un fichier unique contenant tout le programme (avec sauvegarde, somme de contrôle et retour arrière automatique). Copiez-le dans le conteneur et lancez `sh naplo-deploy.sh`. Il fait environ 170 Ko : transférez-le sous forme de fichier, le coller dans un terminal peut bloquer la console. Il est aussi joint à chaque version GitHub.

Le service tourne sous l'utilisateur `naplo`, les données sont dans `/var/lib/naplo/naplo.db`. Faites pointer le proxy inverse vers le port 8080 du conteneur et réservez ce port au proxy par le pare-feu. Les sauvegardes de conteneurs Proxmox (`vzdump`) incluent la base de données.

## Configuration

Variables d'environnement (`/etc/naplo.env` en LXC, `environment:` sous Docker) :

| Variable | Signification |
|---|---|
| `AUTH_USERS` | `anne:motdepasse1,paul:motdepasse2` – page de connexion avec cookie de session. Pas de virgule dans le mot de passe, pas de deux-points dans le nom d'utilisateur. |
| `TRUSTED_PROXIES` | Adresses IP du proxy inverse (par défaut `127.0.0.1,::1`). Seul le dernier élément `X-Forwarded-For` venant de ces adresses est pris en compte pour le journal et la limite de tentatives. |
| `TRUST_PROXY_USER_HEADER` | par ex. `Remote-User` : le proxy inverse (Authelia, Authentik…) gère la connexion et transmet le nom d'utilisateur dans cet en-tête. Le serveur ne doit alors être accessible que via le proxy. |
| `DB_PATH` | Fichier SQLite (par défaut `./data/naplo.db` ; Docker : `/data/naplo.db`) |
| `HOST`, `PORT` | par défaut `0.0.0.0`, `8080` |

Sans variable d'authentification, n'importe qui peut accéder au journal : uniquement pour les tests.

## Connexion

- Page de connexion sur `/login`, cookie de session (HttpOnly, SameSite=Lax, Secure derrière un proxy HTTPS). « Rester connecté » dure 30 jours, sinon 1 jour. Chaque entrée indique qui l'a saisie. Le menu de déconnexion permet de se déconnecter sur cet appareil ou sur tous les appareils.
- L'authentification HTTP Basic fonctionne pour les scripts (curl, Home Assistant…), mais pas dans le navigateur : celui-ci renverrait silencieusement les identifiants Basic mémorisés après la déconnexion.
- Limite de tentatives : en 5 minutes, 10 échecs par IP et 50 au total entraînent une réponse HTTP 429. La limite globale protège contre les changements d'IP, mais lors d'une attaque elle peut aussi bloquer les connexions légitimes pendant 5 minutes.
- Derrière un proxy, le journal du service (`journalctl -u naplo`) affiche l'IP réelle du client et celle du proxy entre parenthèses ; au démarrage, il liste les proxys de confiance.
- Si le proxy gère la connexion, excluez `/r/*` et `/api/shared/*` de la protection, sinon le lien de partage du médecin demandera aussi une connexion.

## Utilisation

**Types d'entrées**
- Repas : aliment, produit/ingrédients, quantité, préparation, origine (fait maison / cantine, restaurant / plat préparé), allergènes (« contient » et « peut contenir des traces »), autres déclencheurs.
- Symptôme : étiquettes de symptômes, intensité, repas qui l'a précédé, durée, mesure prise.
- Selles : échelle de Bristol 1–7. Seule une consistance anormale (1–2, 5–7) compte comme symptôme dans la synthèse ; le rapport montre la répartition à part.

**Vue du journal.** Par défaut, seul le jour même est déplié (ou le dernier jour si rien n'a été saisi aujourd'hui) ; les autres jours affichent un résumé et s'ouvrent d'un clic. Le navigateur mémorise le choix « Déplier tous les jours ».

**Synthèse.** Les tableaux affichent « suivi d'un symptôme / total » (par ex. `4 / 6`) à côté de la moyenne de tous les repas. « À surveiller » n'apparaît que pour les éléments ayant au moins 5 occurrences dont la borne inférieure de Wilson à 95 % reste au-dessus de la moyenne ; les éléments plus rares sont atténués. Ce sont des hypothèses, pas des preuves : de nombreux éléments sont comparés, les ingrédients vont souvent ensemble et la fenêtre temporelle reflète aussi le moment de la journée. Un symptôme relié à un repas pris après lui n'est pas attribué à ce repas ; il est compté selon la fenêtre temporelle. Les jours d'une phase de traitement sont exclus des tableaux par défaut (option dans la synthèse et le rapport).

**Phases.** Dans l'onglet de synthèse, on peut enregistrer une éviction, une réintroduction ou un traitement (par ex. antibiotique) : quoi, depuis quand, jusqu'à quand (vide : en cours). Le journal affiche la phase en cours et son numéro de jour. La synthèse et le rapport comparent les jours avec symptômes de chaque phase à une période précédente de même durée ; pour une éviction, ils signalent si un aliment contenant l'élément exclu (ou des traces) a quand même été consommé.

**Profils.** L'enfant se choisit dans l'en-tête ; chaque vue et chaque lien de partage n'affiche que ce profil. Un profil ne peut être supprimé que s'il est vide et n'est pas le dernier.

**Rapport et partage.** L'onglet « Synthèse pour le médecin » ouvre le rapport : événements de symptômes, tableaux des allergènes et des aliments, phases, répartition des selles et journal complet par jour. « Imprimer / Enregistrer en PDF » imprime au format A4. « Partager par lien » crée un lien impossible à deviner, en lecture seule (`/r/<token>`, valable 1, 7 ou 30 jours), qui s'ouvre sans connexion ; seule une empreinte est stockée et chaque lien peut être révoqué. Le rapport montre tout le journal (sans le nom de ceux qui ont saisi les entrées) : ne le transmettez qu'au médecin et révoquez-le après la consultation. Les pages partagées envoient `X-Robots-Tag: noindex`.

**Sauvegarde.** En bas de la synthèse : « Télécharger la sauvegarde complète (JSON) » exporte tous les profils, entrées et phases (`GET /api/export`). « Restaurer depuis un fichier » n'ajoute que les données manquantes : rien n'est écrasé ni supprimé, le même fichier peut donc être importé plusieurs fois. Les liens de partage ne sont pas inclus. Taille maximale d'import : 20 Mo ; augmentez si besoin la limite du proxy (nginx par défaut 1 Mo : `client_max_body_size`).

Sauvegarde de la base en fonctionnement sous Docker :

```
docker compose exec naplo python -c "import sqlite3;s=sqlite3.connect('/data/naplo.db');d=sqlite3.connect('/data/backup.db');s.backup(d)"
```

## Langues

Français, anglais, hongrois, allemand, espagnol, polonais, portugais et chinois. L'interface suit la langue du navigateur (hongrois s'il n'existe pas de dictionnaire pour celle-ci) et peut être changée dans l'en-tête, sur la page de connexion et dans le rapport ; le choix est mémorisé par navigateur.

Les valeurs enregistrées (allergènes, symptômes, déclencheurs, origine, préparation, durée) restent en hongrois dans la base de données : changer de langue n'affecte donc jamais les entrées existantes, seul leur affichage est traduit.

Pour ajouter une langue, voir la section [Languages du README anglais](README.md#languages).

Les textes générés par le serveur (page de lien expiré, erreurs de l'API) sont en hongrois ; la page de connexion traduit les erreurs d'après le code d'état.

## Structure du projet

Voir le [README anglais](README.md#project-layout).

Les listes d'allergènes, de déclencheurs et d'origines figurent à deux endroits : `static/js/model.js` et `server.py`. Modifiez-les toujours ensemble.

## Tests

`sh tests/run.sh` : chaque test utilise sa propre base temporaire et son propre port. Nécessite `pip install playwright opencv-python` et `playwright install chromium`.

## Licence

MIT, voir [LICENSE](LICENSE). La bibliothèque de codes QR incluse (`static/js/vendor/qrcode.js`, qrcode-generator, © Kazuhiko Arase) est également sous licence MIT ; son en-tête de licence est conservé dans le fichier.
