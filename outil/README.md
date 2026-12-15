# Publication Bouboule – l'outil maison

Outil qui appartient à Bouboule Assur. Il publie les vidéos **directement** sur YouTube (Shorts) et Instagram (Reels), sans Buffer,
depuis GitHub Actions (gratuit, tourne tout seul toutes les 15 minutes). Claude remplit la file d'attente ; l'outil publie à l'heure.

| Réseau | Limite réelle de la plateforme | Ce qu'il faut |
|---|---|---|
| YouTube | 100 envois par jour via l'API (plus qu'assez) | Projet Google Cloud + **audit YouTube** (gratuit) : avant l'audit, les vidéos envoyées restent bloquées en privé |
| Instagram | 50 publications par 24 h | App Meta en mode « accès standard » : **pas de validation** pour ses propres comptes |
| TikTok | ~15 par jour par compte, quel que soit l'outil | TikTok refuse à l'audit les outils qui publient sur ses propres comptes → **TikTok reste sur Buffer** |

Sécurité : rien ne part tant que la variable du dépôt `PUBLICATION_ACTIVE` ne vaut pas `oui`. Les clés sont des **secrets GitHub**,
jamais dans le code ni dans un chat (le dépôt est public, les journaux d'exécution aussi).

## Étapes pour Miky (une seule fois)

### A. Pages à mettre sur le site
Mettre en ligne `pages/confidentialite.html` et `pages/conditions.html` sur boubouleassur.fr
(par ex. `https://boubouleassur.fr/confidentialite.html` et `https://boubouleassur.fr/conditions.html`),
après avoir remplacé `[ADRESSE E-MAIL DE CONTACT]`. Google et Meta demandent ces deux liens.

### B. YouTube (≈ 15 min)
1. Aller sur https://console.cloud.google.com avec le compte Google de la chaîne → **Nouveau projet** « Publication Bouboule ».
2. Menu ☰ → **API et services → Bibliothèque** → chercher **YouTube Data API v3** → **Activer**.
3. **Google Auth Platform → Branding** : nom « Publication Bouboule », e-mail, logo facultatif, page d'accueil `https://boubouleassur.fr`,
   les deux liens de l'étape A, domaine autorisé `boubouleassur.fr`.
4. **Audience** : type **Externe**, puis bouton **Publier l'application** (statut « En production »).
   Pas besoin de demander la validation Google : seul Miky l'utilise. Sans cette étape, l'accès expire tous les 7 jours.
5. **Clients → Créer un client** : type **Application Web**, URI de redirection autorisée :
   `https://developers.google.com/oauthplayground`. Noter l'**ID client** et le **code secret**.
6. Aller sur https://developers.google.com/oauthplayground → roue ⚙️ en haut à droite → cocher **Use your own OAuth credentials** →
   coller ID client et code secret. À gauche, taper `https://www.googleapis.com/auth/youtube.upload` puis **Authorize APIs**,
   choisir le compte de la chaîne (écran « Application non validée » → **Paramètres avancés → Accéder à Publication Bouboule**).
   Cliquer **Exchange authorization code for tokens** et copier le **Refresh token**.
7. Demander l'audit : formulaire https://support.google.com/youtube/contact/yt_api_form (« YouTube API Services – Audit and Quota Extension »).
   Claude prépare les réponses à copier-coller.

### C. Instagram (≈ 10 min)
1. https://developers.facebook.com → se connecter → **Mes apps → Créer une app** → cas d'usage
   **« Gérer les messages et le contenu sur Instagram »**.
2. Dans l'app : **Configuration de l'API avec connexion Instagram** → **Générer des jetons d'accès** → **Ajouter un compte** →
   se connecter avec le compte Instagram boubouleassur (compte Créateur, déjà OK) et accepter.
3. Copier le **jeton** et l'**ID du compte Instagram** affichés.
4. Paramètres de base de l'app : coller les deux liens de l'étape A.

### D. Ranger les clés dans GitHub (≈ 5 min)
Dépôt BoubouleAssur/bouboule-videos → **Settings → Secrets and variables → Actions**.
- Onglet **Secrets** → **New repository secret**, un par un :
  `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN`, `IG_USER_ID`, `IG_TOKEN`.
- Onglet **Variables** → **New repository variable** : `PUBLICATION_ACTIVE` = `non` (Claude le passera à `oui` avec ton accord).

## Fonctionnement
- `outil/file_attente.json` : posts à publier (même format que les programmes Buffer, champ `reseaux`).
- `outil/journal.json` : ce qui est parti, avec le lien ; jamais deux fois le même post.
- `.github/workflows/publier.yml` : toutes les 15 min (`python3 outil/publier.py run`) ; chaque lundi, prolonge le jeton Instagram.
- Tester sans rien envoyer : `python3 outil/publier.py plan`.
