#!/usr/bin/env python3
"""Outil de publication maison de Bouboule Assur (propriété de Miky).

Publie directement, sans Buffer, sur :
  - YouTube (Shorts)  : API YouTube Data v3, envoi du fichier vidéo
  - Instagram (Reels) : API Instagram (connexion Instagram), vidéo via une URL publique
TikTok n'est pas géré ici (TikTok refuse en audit les outils internes) : il reste sur Buffer.

Usage :
  python3 outil/publier.py plan                 # montre ce qui partirait maintenant, n'envoie rien
  python3 outil/publier.py run                  # publie les posts arrivés à l'heure (file_attente.json)
  python3 outil/publier.py youtube-lien         # 1re fois : affiche le lien d'autorisation Google
  python3 outil/publier.py youtube-code CODE    # 1re fois : échange le code contre le jeton durable
  python3 outil/publier.py instagram-rafraichir # prolonge le jeton Instagram (60 jours)

Verrou : rien ne part tant que la variable PUBLICATION_ACTIVE ne vaut pas "oui".
Secrets (variables d'environnement, jamais dans le dépôt) :
  YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN, IG_USER_ID, IG_TOKEN

file_attente.json : liste de posts, même format que les programmes Buffer :
  {"produit": "...", "title": "...", "description": "...", "hashtags": "...", "mentions": "...",
   "video_url": "https://...mp4", "due_at": "2026-12-21T18:30:00+01:00",
   "reseaux": ["youtube", "instagram"]}
journal.json garde ce qui est parti (une entrée par post et par réseau) : jamais de doublon.
"""
import datetime as dt, json, os, sys, time, urllib.error, urllib.parse, urllib.request

ICI = os.path.dirname(os.path.abspath(__file__))
FILE = os.path.join(ICI, "file_attente.json")
JOURNAL = os.path.join(ICI, "journal.json")
RESEAUX_GERES = ("youtube", "instagram")
IG_API = "https://graph.instagram.com/v23.0"

MENTIONS = ("Bouboule Assur – Benedicto Courtage, mandataire d'intermédiaire d'assurance, "
            "ORIAS n° 26001739 (www.orias.fr).\n"
            "Informations générales, ne constituent pas un conseil personnalisé. Aucun montant garanti.\n"
            "Vidéo créée avec l'aide de l'IA. Voix : SIWIS, licence CC BY 4.0. Musique originale Bouboule Assur.")
SITE = "https://boubouleassur.fr/"
LIENS = {"emprunteur": "#emprunteur", "mutuelle": "#mutuelle", "prevoyance": "#prevoyance",
         "decennale": "#decennale", "epargne": "#epargne", "retraite": "#retraite", "marque": ""}


# ---------- utilitaires ----------
def http(url, data=None, headers=None, method=None, raw=False):
    if isinstance(data, dict):
        data = urllib.parse.urlencode(data).encode()
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            body = r.read()
            return (r, body) if raw else json.loads(body or b"{}")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{e.code} sur {url.split('?')[0]} : {e.read().decode(errors='replace')[:500]}")


def env(nom):
    v = os.environ.get(nom, "").strip()
    if not v:
        raise RuntimeError(f"Secret {nom} manquant")
    return v


def lire(chemin, defaut):
    if not os.path.exists(chemin):
        return defaut
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def ecrire(chemin, donnees):
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(donnees, f, ensure_ascii=False, indent=1)
        f.write("\n")


def lien(produit, source):
    if produit not in LIENS:
        raise RuntimeError(f"Produit inconnu « {produit} »")
    return f"{SITE}?utm_source={source}&utm_campaign={produit}{LIENS[produit]}"


def texte(post, reseau):
    url = lien(post["produit"], reseau)
    tete = f"👉 {url}" if reseau == "youtube" else f"👉 Lien en bio : {url}"
    t = (tete + "\n\n" + post["description"].strip() + "\n\n" + (post.get("mentions") or MENTIONS)
         + "\n\n" + post.get("hashtags", "").strip())
    if "ORIAS n° 26001739" not in t or "[à compléter]" in t:
        raise RuntimeError("Mention ORIAS absente ou texte incomplet : refusé")
    return t


def cle(post, reseau):
    return f"{post['video_url']}|{post['due_at']}|{reseau}"


# ---------- YouTube ----------
YT_SCOPE = "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.force-ssl"
YT_REDIRECT = "http://localhost"


def yt_lien():
    q = urllib.parse.urlencode({"client_id": env("YT_CLIENT_ID"), "redirect_uri": YT_REDIRECT,
                                "response_type": "code", "scope": YT_SCOPE,
                                "access_type": "offline", "prompt": "consent"})
    print("https://accounts.google.com/o/oauth2/v2/auth?" + q)


def yt_code(code):
    r = http("https://oauth2.googleapis.com/token", {
        "code": code, "client_id": env("YT_CLIENT_ID"), "client_secret": env("YT_CLIENT_SECRET"),
        "redirect_uri": YT_REDIRECT, "grant_type": "authorization_code"})
    if "refresh_token" not in r:
        raise RuntimeError("Pas de jeton durable reçu : recommencer avec un nouveau lien")
    print("YT_REFRESH_TOKEN à enregistrer en secret (ne pas le coller dans un chat) :")
    print(r["refresh_token"])


def yt_jeton():
    return http("https://oauth2.googleapis.com/token", {
        "client_id": env("YT_CLIENT_ID"), "client_secret": env("YT_CLIENT_SECRET"),
        "refresh_token": env("YT_REFRESH_TOKEN"), "grant_type": "refresh_token"})["access_token"]


def yt_publier(post):
    jeton = yt_jeton()
    with urllib.request.urlopen(post["video_url"], timeout=600) as r:
        video = r.read()
    meta = {"snippet": {"title": post["title"][:100], "description": texte(post, "youtube")[:5000],
                        "categoryId": "27", "defaultLanguage": "fr"},
            "status": {"privacyStatus": post.get("visibilite_youtube", "public"),
                       "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True}}
    rep, _ = http("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable"
                  "&part=snippet,status&notifySubscribers=true",
                  json.dumps(meta).encode(),
                  {"Authorization": f"Bearer {jeton}", "Content-Type": "application/json; charset=UTF-8",
                   "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(len(video))},
                  raw=True)
    fin = http(rep.headers["Location"], video, {"Authorization": f"Bearer {jeton}",
                                                "Content-Type": "video/mp4"}, method="PUT")
    return {"id": fin["id"], "url": f"https://www.youtube.com/shorts/{fin['id']}",
            "statut": fin.get("status", {}).get("privacyStatus")}


# ---------- Instagram ----------
def ig_publier(post):
    uid, jeton = env("IG_USER_ID"), env("IG_TOKEN")
    c = http(f"{IG_API}/{uid}/media", {"media_type": "REELS", "video_url": post["video_url"],
                                       "caption": texte(post, "instagram")[:2200],
                                       "share_to_feed": "true", "access_token": jeton})["id"]
    for _ in range(60):  # Instagram traite la vidéo : jusqu'à 10 min
        s = http(f"{IG_API}/{c}?fields=status_code,status&access_token={jeton}")
        if s.get("status_code") == "FINISHED":
            break
        if s.get("status_code") in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram a refusé la vidéo : {s}")
        time.sleep(10)
    else:
        raise RuntimeError("Instagram n'a pas fini de traiter la vidéo en 10 min")
    mid = http(f"{IG_API}/{uid}/media_publish", {"creation_id": c, "access_token": jeton})["id"]
    p = http(f"{IG_API}/{mid}?fields=permalink&access_token={jeton}")
    return {"id": mid, "url": p.get("permalink")}


def ig_rafraichir():
    r = http("https://graph.instagram.com/refresh_access_token?grant_type=ig_refresh_token"
             f"&access_token={env('IG_TOKEN')}")
    jours = int(r.get("expires_in", 0)) // 86400
    meme = r.get("access_token") == os.environ.get("IG_TOKEN")
    print(f"Jeton Instagram prolongé : valable {jours} jours."
          + ("" if meme else " ATTENTION : nouveau jeton renvoyé, mettre à jour le secret IG_TOKEN."))


PUBLIER = {"youtube": yt_publier, "instagram": ig_publier}


# ---------- file d'attente ----------
def a_publier(maintenant):
    file, journal = lire(FILE, []), lire(JOURNAL, {})
    for post in file:
        if dt.datetime.fromisoformat(post["due_at"]) > maintenant:
            continue
        for reseau in post.get("reseaux", RESEAUX_GERES):
            if reseau in RESEAUX_GERES and cle(post, reseau) not in journal:
                yield post, reseau


def run(envoyer):
    maintenant = dt.datetime.now(dt.timezone.utc)
    actif = os.environ.get("PUBLICATION_ACTIVE", "").lower() == "oui"
    journal, erreurs, n = lire(JOURNAL, {}), 0, 0
    for post, reseau in a_publier(maintenant):
        n += 1
        print(f"- {reseau:9} {post['due_at']} {post['title']}")
        if not (envoyer and actif):
            continue
        try:
            res = PUBLIER[reseau](post)
            journal[cle(post, reseau)] = dict(res, le=maintenant.isoformat(timespec="seconds"))
            print(f"  OK {res.get('url')}")
        except Exception as e:  # on continue avec les autres, l'erreur est notée
            erreurs += 1
            print(f"  ERREUR {e}")
        ecrire(JOURNAL, journal)
    if n == 0:
        print("Rien à publier pour l'instant.")
    elif envoyer and not actif:
        print("Verrou actif (PUBLICATION_ACTIVE ≠ oui) : rien n'a été envoyé.")
    return 1 if erreurs else 0


def main():
    a = sys.argv[1:] or ["plan"]
    cmd = a[0]
    if cmd == "plan":
        sys.exit(run(False))
    if cmd == "run":
        sys.exit(run(True))
    if cmd == "youtube-lien":
        return yt_lien()
    if cmd == "youtube-code" and len(a) == 2:
        return yt_code(a[1])
    if cmd == "instagram-rafraichir":
        return ig_rafraichir()
    sys.exit(__doc__)


if __name__ == "__main__":
    main()
