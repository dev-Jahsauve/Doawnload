# SmartDownload

Télécharge une vidéo à partir de son seul lien : colle-le, choisis la qualité
(MP4 360p/720p/1080p ou audio MP3), récupère le fichier. **Gratuit, sans
inscription, sans publicité obligatoire, sans compte à rebours.**

> **Avertissement légal** : l'utilisateur est responsable du respect des droits
> d'auteur du contenu téléchargé. SmartDownload n'héberge aucun fichier et ne
> conserve rien au-delà de 30 minutes.

## Plateformes prises en charge

| Plateforme | État | Notes |
|---|---|---|
| YouTube | ✅ | Vidéos publiques, MP4 et MP3 |
| Facebook | ✅ | Vidéos publiques (sans cookies nécessaires) |
| Instagram | ✅ | Posts et reels publics |
| TikTok | ✅ | Liens `tiktok.com`, `vm.` / `vt.tiktok.com` |

Les liens sont vérifiés par une **whitelist stricte** (client et serveur) :
aucune requête sortante vers un autre domaine.

## Fonctionnement

```
Navigateur ── /api/analyze + /api/download ──▶ Extracteur (Vercel)
                                               │  principal : Cobalt
                                               │  repli : service yt-dlp (Render)
                                               ▼
                                    réponse {direct: true, url}
                                               ▼
                        le navigateur récupère le fichier directement
```

- **Un seul bouton « Télécharger gratuitement »** : analyse → choix du format →
  téléchargement. Pas de modale, pas de pub préalable, pas d'attente imposée.
- **Analyse** : whitelist, métadonnées (titre, durée, miniature) et formats
  disponibles.
- **Téléchargement (mode serverless)** : l'extracteur renvoie un lien direct
  livré immédiatement au navigateur — aucun fichier stocké, pas de file
  d'attente.
- **Repli yt-dlp** : si le fournisseur principal refuse (ou pour Facebook,
  directement), la route appelle le service yt-dlp auto-hébergé sur Render
  (`infra/ytdlp-service/`) : cookies YouTube réparés automatiquement, jar
  copié dans un fichier temporaire inscriptible, serveur de jetons PO
  (bgutil) intégré, repli de client `web_safari`.
- **Rate limiting** : 10 téléchargements/heure par IP
  (`RATE_LIMIT_MAX` / `RATE_LIMIT_WINDOW_SECONDS`), Upstash Redis REST avec
  repli mémoire.
- **Historique local** : stocké uniquement dans le navigateur (localStorage,
  20 dernières entrées), aucune inscription, aucune donnée serveur.

## Publicité (politique complète : [`docs/ads-policy.md`](docs/ads-policy.md))

- **Un seul format actif : le Native Banner Adsterra** (`components/NativeBanner.tsx`),
  placé sous la zone de travail, hauteur réservée (anti-CLS), une seule charge
  par session.
- La pub reste visible **pendant l'analyse et le téléchargement** et est
  **masquée dès la fin effective** du téléchargement, jusqu'à la nouvelle
  opération.
- **Retirés du code** : Social Bar, Popunder, bannière iframe 728×90,
  interstitiel, modale Standard/Priorité.
- Le bouton de téléchargement pointe **toujours** vers le vrai fichier, jamais
  vers un lien pub.

## Assistant intégré (chatbot)

Bulle flottante discrète en bas à droite (`components/ChatAssistant.tsx`),
moteur de règles en français côté serveur (**sans LLM, coût zéro**) :

- explique la plateforme, les 4 sources prises en charge, les formats, la
  gratuité, l'installation PWA ;
- guide l'utilisateur vers son fichier (notification Android, galerie, dossier
  Téléchargements) ;
- **capture automatiquement** les signalements de problèmes, suggestions et
  avis → enregistrés et consultables dans le tableau de bord ;
- sert de canal d'**annonces** : les publications de l'admin déclenchent un
  badge à la prochaine visite.

Endpoints : `POST /api/chat` (20 msg/h/IP), `GET /api/announcements` (public).

## Supervision

- Les erreurs JavaScript inattendues chez les visiteurs remontent via
  `POST /api/monitor` (public, 10/h/IP) : message, page, stack, navigateur.
- Toutes les réponses d'erreur de l'extracteur incluent un `detail` (stderr
  yt-dlp) consultable dans l'interface via « Détails techniques ».
- Le service yt-dlp expose un health complet : cookies, jetons PO, ffmpeg,
  node — plus un endpoint `GET /debug?key=<TUNNEL_SECRET>` pour diagnostiquer
  l'extraction à distance.

## Structure

```
app/               frontend Next.js 14 (accueil, historique, admin, routes API serverless)
components/        composants React (flux de téléchargement, chatbot, pub, PWA)
lib/               client API, historique local, plateformes
lib/server/        extracteur, validateurs, stats, feedback, rate limit
server/            API Fastify + worker BullMQ (mode VPS optionnel, pas utilisé en prod)
infra/ytdlp-service/  service yt-dlp Python déployé sur Render (repli d'extraction)
docs/              politique publicitaire, documentation, assets vidéo promo
```

### Routes API

| Route | Auth | Rôle |
|---|---|---|
| `POST /api/analyze` | — | analyse d'un lien (whitelist + formats) |
| `POST /api/download` | rate limit 10/h | renvoie un lien direct (ou un job en mode VPS) |
| `GET /api/adconfig` | — | config Adsterra au runtime |
| `POST /api/chat` | 20/h/IP | assistant + capture des retours |
| `GET /api/announcements` | — | annonces actives (badge chatbot) |
| `POST /api/monitor` | 10/h/IP | remontée des bugs navigateur |
| `GET /api/admin/stats` | `x-admin-password` | statistiques d'usage |
| `GET/POST /api/admin/feedback` | `x-admin-password` | avis/suggestions + « traité » |
| `GET/POST/DELETE /api/admin/announcements` | `x-admin-password` | gestion des annonces |

## Tableau de bord administrateur (`/admin`)

Protégé par `ADMIN_PASSWORD` (401 si faux, 503 si absent). Quatre onglets :

1. **Activité** — liens analysés, téléchargements, visiteurs uniques,
   téléchargements par plateforme, graphique 14 jours (auto-refresh 30 s).
2. **Avis & suggestions** — retours captés par le chatbot, badge de nouveautés,
   bouton « Marquer comme traité » (persiste).
3. **Bugs** — erreurs remontées automatiquement par le site (supervision).
4. **Annonces** — publier/supprimer une annonce pour les utilisateurs.

Stockage à trois niveaux (pattern commun à stats/feedback/annonces/bugs) :
**Upstash Redis REST → fichier local (dev) → mémoire d'instance**. Sans Upstash,
le tableau l'indique honnêtement (données par instance, perdues au
redéploiement).

## Installation

### Avec Docker (mode VPS complet, optionnel)

```bash
cp .env.example .env    # renseigne les clés pub si tu en as déjà
docker compose up --build
```

L'application est sur http://localhost:3000.

### En local (développement)

Prérequis : Node 20+, Python 3 (`pip install yt-dlp`), ffmpeg, Redis en cours
d'exécution (pour le mode VPS).

```bash
npm install                 # frontend (Next.js)
npm run install:server      # dépendances de server/
npm run dev                 # frontend sur :3000
npm run dev:server          # API sur :4000
npm run dev:worker          # worker + purge
```

### Variables d'environnement

| Variable | Rôle | Défaut |
|---|---|---|
| `EXTRACT_PROVIDER` | fournisseur d'extraction | `cobalt` |
| `EXTRACT_API_URL` | endpoint principal (Cobalt/RapidAPI) | — |
| `EXTRACT_FALLBACK_URL` | repli (service yt-dlp Render) | — |
| `UPSTASH_REDIS_REST_URL` / `UPSTASH_REDIS_REST_TOKEN` | stockage partagé (stats, retours, annonces, rate limit) | — |
| `ADMIN_PASSWORD` | déverrouille `/admin` | — (page désactivée) |
| `RATE_LIMIT_MAX` | téléchargements/heure par IP | `10` |
| `NEXT_PUBLIC_ADSTERRA_NATIVE_SRC` | script Native Banner Adsterra | — |

## Déploiement production actuel

- **Frontend + API** : Vercel, branche `smartdownload` →
  https://smartdoawnload.vercel.app (déploiement auto à chaque fusion).
- **Repli d'extraction** : service yt-dlp Docker sur Render
  (`smartdownload-ytdlp.onrender.com`, plan Free — se met en veille, se réveille
  seul ; surveillé par UptimeRobot toutes les 5 min).
- **PWA** : manifeste complet, service worker, bouton d'installation flottant
  sur mobile (Android + iOS) et dans l'en-tête sur PC.

## Sécurité

- Whitelist de domaines vérifiée à l'entrée **et** à nouveau dans le service.
- Aucune donnée personnelle : pas de compte, historique 100 % côté navigateur.
- Les retours du chatbot sont anonymes (message + page + date).
- Routes admin toutes protégées par `ADMIN_PASSWORD` (jamais exposé côté client).
- Rate limiting sur toutes les routes publiques (téléchargement, chat, monitor).
