# Architecture SmartDownload

Dernière mise à jour : décembre 2025 (après le grand chantier UX).

## Vue d'ensemble

SmartDownload est un téléchargeur de vidéos sans inscription. Le site tourne
sur Vercel (serverless), l'extraction des liens s'appuie sur un fournisseur
principal avec repli auto-hébergé sur Render.

```
                    ┌───────────────────────────────────────────┐
                    │                Vercel (prod)              │
  Navigateur  ─────▶│  Next.js 14 App Router (branche smartdownload)
                    │  - pages : /  /historique  /admin         │
                    │  - routes API avec handlers (voir plus bas)
                    │  - rewrites /api/:path* → API_ORIGIN (mode VPS)
                    └───────────────┬───────────────────────────┘
                                    │
              ┌─────────────────────┴──────────────────────┐
              ▼                                            ▼
   Extracteur principal (Cobalt / RapidAPI)    Service yt-dlp (Render, Docker)
   EXTRACT_PROVIDER + EXTRACT_API_URL          smartdownload-ytdlp.onrender.com
              │                                EXTRACT_FALLBACK_URL
              │   repli automatique sur échec  │
              └───────────────┬────────────────┘
                              ▼
                réponse {direct: true, url} → navigateur
                (aucun fichier stocké côté serveur)
```

## Composants du dépôt

| Dossier | Rôle | Production |
|---|---|---|
| `app/` | pages + routes API Next.js | Vercel |
| `components/` | UI React (flux, chatbot, pub, PWA) | Vercel |
| `lib/` | client API, historique local, whitelist plateformes | Vercel |
| `lib/server/` | extracteur, validateurs, stats, feedback, rate limit | Vercel |
| `server/` | API Fastify + worker BullMQ + provider yt-dlp | **non déployé** (mode VPS optionnel) |
| `infra/ytdlp-service/` | service HTTP Python yt-dlp (compatible Cobalt) | Render (plan Free) |
| `docs/` | politique pub, architecture, assets promo | — |

## Flux de téléchargement (mode serverless, production)

1. L'utilisateur colle un lien → `POST /api/analyze`
   (whitelist `lib/platforms.ts` côté client, `lib/server/validators.ts` côté
   serveur → formats MP4 1080/720/360 + MP3).
2. Choix du format → bouton unique **« Télécharger gratuitement »** →
   `POST /api/download` (rate limit 10/h/IP, Upstash → repli mémoire).
3. `lib/server/extractor.ts` :
   - Cobalt d'abord, **sauf** pour Facebook et YouTube depuis l'ajout du
     contournement direct (économie de requêtes) ;
   - en cas d'échec → `EXTRACT_FALLBACK_URL` (service yt-dlp Render) ;
   - erreurs enrichies : message humain côté UI (`humanizeError`) +
     `detail` technique repliable.
4. Réponse `{direct: true, url}` → `window.location.href` côté navigateur →
   fichier dans les téléchargements de l'appareil. Fin effective détectée en
   « meilleur effort » (pageshow / visibilitychange / focus, fallback 60 s) —
   le mode taches BullMQ (`server/`) reste la voie fiable si un jour un VPS
   est utilisé.

## Service yt-dlp (Render)

`infra/ytdlp-service/service.py` — HTTP Cobalt-compatible :

- **Health `GET /`** : `{status, service, backend, cookies, cookies_lines,
  cookies_repaired, session_cookie, node, pot, pot_status, ffmpeg}`.
- **Cookies YouTube** : `COOKIES_PATH=/etc/secrets/cookies.txt` (Secret Files
  Render). `prepare_cookies_file()` répare les tabulations Netscape et copie
  **toujours** vers un `mkstemp` inscriptible (yt-dlp réécrit le jar pour la
  rotation PSIDTS).
- **Jetons PO** : serveur bgutil (`/opt/bgutil`, node 22, port 4416) démarré au
  boot, `POT_ARGS` transmis à yt-dlp, `recheck_pot()` à chaque ping.
- **Replis clients YouTube** : si « Requested format is not available » →
  `youtube:player_client=web_safari` (extraction et téléchargement).
- **Diagnostic** : `GET /debug?key=<TUNNEL_SECRET>` — test génération jeton +
  extraction verbeuse, paramétrable (`client=`, `nocookies=1`, `nopot=1`).
- **Limitation connue** : Google bloque l'extraction YouTube depuis l'IP
  datacenter de Render avec un compte récent (« Sign in to confirm you're not
  a bot ») — non résolvable côté code ; options : cookies d'un compte ancien
  ou changement d'hébergeur.

## Stockage partagé (pattern à 3 niveaux)

Utilisé par `lib/server/stats.ts`, `lib/server/feedback.ts` et
`lib/server/rate-limit.ts` :

1. **Upstash Redis REST** (`UPSTASH_REDIS_REST_URL`/`TOKEN`) — partagé entre
   toutes les instances serverless, persistant.
2. **Fichier JSON local** (dev uniquement, `os.tmpdir()`).
3. **Mémoire d'instance** (Vercel sans Upstash — par instance, perdu au
   redéploiement ; le dashboard l'affiche honnêtement).

Clés Redis :

| Clé | Contenu |
|---|---|
| `smartdownload:stats:total:{analyze\|download}` | compteurs globaux |
| `smartdownload:stats:day:{YYYY-MM-DD}:{type}` | compteurs par jour |
| `smartdownload:stats:platforms` | hash par plateforme |
| `smartdownload:stats:uv:{jour}` + `:all` | visiteurs uniques (HyperLogLog) |
| `smartdownload:feedback` | liste JSON des retours (LTRIM 500) |
| `smartdownload:feedback:handled` | set des retours traités |
| `smartdownload:bugs` | liste JSON des rapports de bugs (LTRIM 300) |
| `smartdownload:announcements` | JSON des annonces (20 max) |
| `smartdownload:ratelimit:{scope}:{ip}` | compteurs de rate limit |

## Assistant chatbot

- Client : `components/ChatAssistant.tsx` (bulle flottante, panneau, chips,
  badge annonces via `localStorage:smartdownload:chat:lastseen`), monté dans
  `app/layout.tsx`.
- Serveur : `app/api/chat/route.ts` — moteur de règles FR (normalisation sans
  accents + scoring par mots-clés), priorité au signalement de panne sur la
  réponse tutoriel, capture silencieuse (`saveFeedback`) des problèmes,
  suggestions et avis. 20 messages/h/IP.

## Supervision

- Client → serveur : erreurs JS non capturées → `POST /api/monitor`
  (message, url, stack, user-agent) → `saveBugReport`.
- Dashboard `/admin` : onglets **Activité | Avis & suggestions | Bugs |
  Annonces**, pastilles de nouveautés, « Marquer comme traité » persistant.
- Externe : UptimeRobot ping `smartdownload-ytdlp.onrender.com` toutes les
  5 minutes (maintient le service éveillé + alerte e-mail).

## Publicité

Voir [`docs/ads-policy.md`](ads-policy.md) — principe : un seul Native Banner
Adsterra sous la zone de travail, visible pendant l'analyse et le
téléchargement, masqué après la fin effective ; Social Bar / Popunder /
interstitiel retirés du code ; config Adsterra recommandée + procédure de
signalement dans la doc.

## PWA

- Manifeste `/manifest.webmanifest`, icônes 192/512 + apple-touch.
- `components/ServiceWorkerRegister.tsx` (cache offline de base).
- `components/InstallPwa.tsx` : bouton flottant mobile (Android + iOS) visible
  à chaque visite tant que l'app n'est pas installée (sessionStorage), prompt
  natif `beforeinstallprompt` sinon guide modal ; bouton en-tête sur PC.
- APK signé : générable via PWABuilder (hors dépôt).

## Scalabilité

- Serverless Vercel : chaque requête isolée, scale natif.
- Rate limiting sur toutes les routes publiques (téléchargement 10/h, chat
  20/h, monitor 10/h par IP) — aucune requête utilisateur ne peut saturer le
  service d'extraction.
- Listes Redis trimees (feedback 500, bugs 300, annonces 20) : taille mémoire
  bornée.
- Le mode taches (BullMQ + Redis + worker, dossier `server/`) existe si un
  passage sur VPS devient nécessaire ; il apporte une vraie file d'attente
  avec priorités et progression serveur-fiable.
