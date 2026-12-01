#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SmartDownload — service d'extraction yt-dlp, compatible avec l'API Cobalt.

Endpoint unique (POST /) qui imite le contrat Cobalt utilise par
lib/server/extractor.ts :
    { "url": "...", "downloadMode": "auto"|"audio",
      "videoQuality": "1080"|"720"|"360", "audioFormat": "mp3" }
reponse : { "status": "tunnel", "url": "<tunnel signe>", "filename": "..." }

Endpoints supplementaires :
    POST /info    -> { "title", "duration", "thumbnail" } (metadonnees yt-dlp)
    GET  /tunnel  -> stream du fichier telecharge (signature HMAC + expiration)
    GET  /        -> sante (JSON), utile pour UptimeRobot

Cookies Facebook/YouTube : si l'environnement COOKIES_PATH pointe vers un
fichier cookies.txt (export Netscape) existant, il est passe a yt-dlp.

Python stdlib uniquement (hors yt-dlp) : aucune dependance de framework.
"""
import base64
import hashlib
import hmac
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs, quote
import urllib.request
import urllib.error

PORT = int(os.environ.get("PORT", "9000"))
COOKIES_PATH = os.environ.get("COOKIES_PATH", "")
COOKIES_EFFECTIVE_PATH = ""  # chemin reel passe a yt-dlp (repare au demarrage si besoin)
COOKIES_STATS = {"lines": 0, "repaired": False, "session_cookie": False}
TUNNEL_SECRET = os.environ.get("TUNNEL_SECRET", "smartdownload-change-me")
TUNNEL_TTL = int(os.environ.get("TUNNEL_TTL", "1800"))  # 30 min
YT_DLP = os.environ.get("YT_DLP_BIN", "yt-dlp")
POT_SERVER_DIR = os.environ.get("POT_SERVER_DIR", "/opt/bgutil/server")
POT_URL = "http://127.0.0.1:4416"
POT_ARGS = []  # rempli au demarrage si le serveur PO token repond
POT_STATUS = "non demarre"  # diagnostic expose dans le health (sans secret)

# Meme whitelist que lib/server/validators.ts — jamais de requete ailleurs.
ALLOWED_HOSTS = {
    "youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com", "youtu.be",
    "facebook.com", "www.facebook.com", "m.facebook.com", "web.facebook.com",
    "fb.watch", "fb.me",
    "instagram.com", "www.instagram.com", "m.instagram.com", "instagr.am",
    "tiktok.com", "www.tiktok.com", "m.tiktok.com", "vm.tiktok.com", "vt.tiktok.com",
}


class ApiError(Exception):
    def __init__(self, code, status=400, detail=""):
        super().__init__(code)
        self.code = code
        self.status = status
        self.detail = detail


def prepare_cookies_file():
    """Charge le fichier cookies Netscape et le repare si les tabulations ont saute.

    Un collage dans une interface web transforme souvent les tabulations en
    espaces ; yt-dlp exige des tabulations. Les valeurs de cookies etant
    URL-encodees (sans espace interne), on reconstruit chaque ligne.
    Le resultat est toujours copie dans un fichier temporaire inscriptible :
    /etc/secrets est en lecture seule et yt-dlp reecrit le jar.
    """
    global COOKIES_EFFECTIVE_PATH, COOKIES_STATS
    if not COOKIES_PATH or not os.path.exists(COOKIES_PATH):
        return
    try:
        with open(COOKIES_PATH, "r", encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
        out, repaired = [], 0
        for line in lines:
            stripped = line.strip()
            if not stripped or line.lstrip().startswith("#"):
                if stripped:
                    out.append(line)
                continue
            if "\t" in line:
                out.append(line)
                continue
            fields = line.split(None, 6)
            if len(fields) == 7:
                out.append("\t".join(fields))
                repaired += 1
            else:
                out.append(line)
        data_lines = [l for l in out if l.strip() and not l.lstrip().startswith("#")]
        has_session = any("PSID" in l or "LOGIN_INFO" in l for l in data_lines)
        # Copie TOUJOURS vers un fichier inscriptible : /etc/secrets est en
        # lecture seule sur Render et yt-dlp reecrit le jar (rotation PSIDTS).
        fd, tmp = tempfile.mkstemp(prefix="cookies-", suffix=".txt")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write("\n".join(out) + "\n")
        COOKIES_EFFECTIVE_PATH = tmp
        COOKIES_STATS = {
            "lines": len(data_lines),
            "repaired": repaired > 0,
            "session_cookie": has_session,
        }
        print(f"[cookies] {len(data_lines)} lignes, reparees={repaired}, "
              f"session={'oui' if has_session else 'non'}", flush=True)
    except Exception as exc:
        print("[cookies] erreur de lecture:", repr(exc), flush=True)


def has_ffmpeg():
    return shutil.which("ffmpeg") is not None


def start_pot_server():
    """Demiare le serveur PO token (bgutil) : YouTube exige un jeton de preuve
    aux IP de datacenter, sinon "Sign in to confirm you're not a bot"."""
    global POT_ARGS, POT_STATUS
    main = os.path.join(POT_SERVER_DIR, "build", "main.js")
    node = shutil.which("node")
    if not os.path.exists(main) or not node:
        POT_STATUS = "serveur absent (main.js ou node manquant)"
        print("[pot]", POT_STATUS, flush=True)
        return
    # Sortie capturee : exposee dans le health pour diagnostiquer un crash
    log = open("/tmp/pot-server.log", "w")
    try:
        subprocess.Popen([node, main], stdout=log, stderr=subprocess.STDOUT)
    except Exception as exc:
        log.close()
        POT_STATUS = f"demarrage impossible: {exc!r}"
        print("[pot]", POT_STATUS, flush=True)
        return
    # Plan gratuit Render = CPU tres limite : demarrage lent possible
    for i in range(60):
        try:
            urllib.request.urlopen(f"{POT_URL}/ping", timeout=1)
            POT_ARGS = ["--extractor-args", "youtubepot-bgutilhttp:base_url=" + POT_URL]
            POT_STATUS = "actif"
            print(f"[pot] serveur pret ({i * 0.5:.0f}s), jetons actives", flush=True)
            return
        except Exception:
            time.sleep(0.5)
    try:
        log.flush()
        tail = open("/tmp/pot-server.log", errors="replace").read()[-300:]
    except Exception:
        tail = ""
    POT_STATUS = "sans reponse au ping: " + (tail.strip()[-200:] or "aucune sortie")
    print("[pot]", POT_STATUS, flush=True)


def debug_diagnostics(client=None, nocookies=False, nopot=False):
    """Diagnostic protege par TUNNEL_SECRET (endpoint /debug temporaire).
    Parametres (query) : client=<client yt-dlp>, nocookies=1, nopot=1 —
    permettent de tester des combinaisons sans redéployer."""
    out = {"params": {"client": client, "nocookies": nocookies, "nopot": nopot}}
    # 1. Le serveur bgutil genere-t-il reellement un jeton ?
    if not nopot:
        try:
            t0 = time.time()
            req = urllib.request.Request(
                f"{POT_URL}/get_pot",
                data=json.dumps({"content_binding": "diagnostic"}).encode(),
                headers={"Content-Type": "application/json"})
            resp = json.loads(urllib.request.urlopen(req, timeout=60).read().decode())
            out["pot_token"] = "ok" if resp.get("poToken") else f"reponse inattendue: {str(resp)[:200]}"
            out["pot_token_ms"] = int((time.time() - t0) * 1000)
        except Exception as exc:
            out["pot_token"] = f"echec: {exc!r}"
    # 2. Extraction YouTube verbeuse : lignes PO token + fin de stderr
    cmd = ytdlp_common_args()
    def drop_pairs(args, flag, value_startswith=None):
        """Retire flag+value (paires completes) du diagnostic seulement."""
        out, i = [], 0
        while i < len(args):
            if args[i] == flag and i + 1 < len(args) \
                    and (value_startswith is None or args[i + 1].startswith(value_startswith)):
                i += 2
                continue
            out.append(args[i])
            i += 1
        return out
    if nopot:
        cmd = drop_pairs(cmd, "--extractor-args", "youtubepot")
    if nocookies:
        cmd = drop_pairs(cmd, "--cookies")
    if client:
        cmd += ["--extractor-args", f"youtube:player_client={client}"]
    cmd += ["-v", "--simulate", "https://youtu.be/GwWZ0qIIsCc"]
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=120)
        err = r.stderr.decode("utf-8", "replace")
        pot_lines = [l for l in err.splitlines()
                     if "pot" in l.lower() or "token" in l.lower() or "bgutil" in l.lower()]
        out["ytdlp_rc"] = r.returncode
        out["pot_log"] = pot_lines[-10:]
        out["stderr_tail"] = err[-500:]
    except Exception as exc:
        out["ytdlp"] = f"echec: {exc!r}"
    return out


def recheck_pot():
    """Re-teste le serveur PO token s'il n'etait pas pret au demarrage :
    un ping de sante (UptimeRobot) suffit a l'activer plus tard."""
    global POT_ARGS, POT_STATUS
    if POT_ARGS:
        return
    try:
        urllib.request.urlopen(f"{POT_URL}/ping", timeout=2)
        POT_ARGS = ["--extractor-args", "youtubepot-bgutilhttp:base_url=" + POT_URL]
        POT_STATUS = "actif (detecte tardivement)"
        print("[pot] serveur pret lors d'une re-verif, jetons actives", flush=True)
    except Exception:
        pass


def ytdlp_common_args():
    args = [YT_DLP, "--no-playlist", "--no-warnings", "--no-progress", "--no-check-certificates"]
    # Runtime JavaScript explicite : par defaut yt-dlp n'active que deno, absent
    # de l'image ; node est installe dans le Dockerfile (challenge "n" YouTube).
    node = shutil.which("node")
    if node:
        args += ["--js-runtimes", f"node:{node}"]
    if COOKIES_EFFECTIVE_PATH:
        args += ["--cookies", COOKIES_EFFECTIVE_PATH]
    args += POT_ARGS
    return args


def is_youtube(url):
    host = (urlparse(url).hostname or "").lower()
    return host in ("youtube.com", "www.youtube.com", "m.youtube.com",
                    "music.youtube.com", "youtu.be")


def ytdlp_youtube_retry_args():
    """Client web_safari : le seul qui sert des flux completes depuis une IP
    de datacenter quand le client par defaut n'en expose aucune (SABR/PO token)."""
    return ["--extractor-args", "youtube:player_client=web_safari"]


def validate_url(raw):
    try:
        u = urlparse(raw.strip())
    except Exception:
        raise ApiError("error.api.link.invalid")
    if u.scheme not in ("http", "https") or not u.hostname:
        raise ApiError("error.api.link.invalid")
    if u.hostname.lower() not in ALLOWED_HOSTS:
        raise ApiError("error.api.service.unsupported")
    return raw.strip()


def ytdlp_json(url):
    """Metadonnees completes (-J), avec repli client YouTube si besoin."""
    cmd = ytdlp_common_args() + ["-J", url]
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=90)
    except subprocess.TimeoutExpired:
        raise ApiError("error.api.fetch.timeout", 504)
    if r.returncode != 0 and is_youtube(url):
        cmd = ytdlp_common_args() + ytdlp_youtube_retry_args() + ["-J", url]
        try:
            r = subprocess.run(cmd, capture_output=True, timeout=90)
        except subprocess.TimeoutExpired:
            raise ApiError("error.api.fetch.timeout", 504)
    if r.returncode != 0:
        tail = r.stderr.decode("utf-8", "replace")[-400:]
        print("[ytdlp-json] echec:", tail, flush=True)
        low = tail.lower()
        if "log-in" in low or "sign in" in low or "login required" in low or "please log in" in low:
            raise ApiError("error.api.fetch.auth_required", detail=tail)
        raise ApiError("error.api.fetch.fail", detail=tail)
    try:
        return json.loads(r.stdout.decode("utf-8", "replace"))
    except Exception:
        raise ApiError("error.api.fetch.empty")


def pick_format(meta, mode, quality):
    """Choisit le format yt-dlp selon le mode et la qualite demandee."""
    if mode == "audio":
        return "bestaudio[abr<=160]/bestaudio/best"
    h = {"1080": 1080, "720": 720, "360": 360}.get(str(quality), 720)
    return (
        f"best[ext=mp4][height<={h}][vcodec!=none][acodec!=none]"
        f"/best[height<={h}][vcodec!=none][acodec!=none]"
        f"/best[ext=mp4][height<={h}]/best[height<={h}]/best"
    )


def safe_filename(title, ext):
    name = re.sub(r"[^A-Za-z0-9._ -]+", "", (title or "video"))[:80].strip() or "video"
    return f"{name}.{ext}"


def sign(payload_b64):
    return hmac.new(TUNNEL_SECRET.encode(), payload_b64.encode(), hashlib.sha256).hexdigest()


def make_tunnel_url(base, url, fmt, mode, filename):
    payload = json.dumps({
        "u": url, "f": fmt, "m": mode, "n": filename, "e": int(time.time()) + TUNNEL_TTL,
    }, separators=(",", ":")).encode()
    p = base64.urlsafe_b64encode(payload).decode().rstrip("=")
    return f"{base}/tunnel?p={quote(p)}&s={sign(p)}"


def read_tunnel_payload(p, s):
    try:
        payload = json.loads(base64.urlsafe_b64decode(p + "=" * (-len(p) % 4)))
    except Exception:
        raise ApiError("error.api.tunnel.invalid", 403)
    if not hmac.compare_digest(sign(p), s or ""):
        raise ApiError("error.api.tunnel.invalid", 403)
    if payload.get("e", 0) < time.time():
        raise ApiError("error.api.tunnel.expired", 410)
    validate_url(payload["u"])
    return payload


def download_to_file(url, fmt, mode):
    """Telecharge dans un dossier temporaire, renvoie (chemin, content_type)."""
    tmp = tempfile.mkdtemp(prefix="sd-")
    out_tpl = os.path.join(tmp, "out.%(ext)s")
    base_cmd = ytdlp_common_args() + ["-f", fmt, "--print", "after_move:filepath", "-o", out_tpl]
    if has_ffmpeg():
        base_cmd += ["--merge-output-format", "mp4"]
        if mode == "audio":
            base_cmd += ["-x", "--audio-format", "mp3", "--audio-quality", "5"]
    cmd = base_cmd + [url]
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=900)
    except subprocess.TimeoutExpired:
        shutil.rmtree(tmp, ignore_errors=True)
        raise ApiError("error.api.fetch.timeout", 504)
    if r.returncode != 0 and is_youtube(url):
        # Repli client web_safari : souvent le seul a servir des formats depuis une IP de datacenter.
        cmd = base_cmd + ytdlp_youtube_retry_args() + [url]
        try:
            r = subprocess.run(cmd, capture_output=True, timeout=900)
        except subprocess.TimeoutExpired:
            shutil.rmtree(tmp, ignore_errors=True)
            raise ApiError("error.api.fetch.timeout", 504)
    if r.returncode != 0:
        shutil.rmtree(tmp, ignore_errors=True)
        tail = r.stderr.decode("utf-8", "replace")[-300:]
        print("[tunnel] echec:", tail, flush=True)
        raise ApiError("error.api.fetch.fail", detail=tail)
    path = ""
    for line in r.stdout.decode("utf-8", "replace").strip().splitlines():
        if os.path.exists(line.strip()):
            path = line.strip()
    if not path:
        # repli : premier fichier du dossier temporaire
        files = [os.path.join(tmp, f) for f in os.listdir(tmp)]
        if not files:
            shutil.rmtree(tmp, ignore_errors=True)
            raise ApiError("error.api.fetch.empty")
        path = files[0]
    ctype = "audio/mpeg" if path.endswith(".mp3") else (
        "audio/mp4" if path.endswith((".m4a", ".mp4a")) else "video/mp4")
    return tmp, path, ctype


class Handler(BaseHTTPRequestHandler):
    server_version = "SmartDownloadExtractor/1.0"
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        print("[http]", fmt % args, flush=True)

    def _send_json(self, obj, status=200):
        body = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def _read_body(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = 0
        if n <= 0 or n > 64_000:
            return {}
        try:
            return json.loads(self.rfile.read(n).decode("utf-8", "replace"))
        except Exception:
            return {}

    def _base_url(self):
        host = self.headers.get("X-Forwarded-Host") or self.headers.get("Host") or f"localhost:{PORT}"
        proto = self.headers.get("X-Forwarded-Proto") or ("https" if self.headers.get("X-Forwarded-Ssl") else "http")
        return f"{proto}://{host}"

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Accept")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/":
            recheck_pot()
            return self._send_json({
                "status": "ok",
                "service": "smartdownload-extractor",
                "backend": "yt-dlp",
                "cookies": bool(COOKIES_EFFECTIVE_PATH),
                "cookies_lines": COOKIES_STATS["lines"],
                "cookies_repaired": COOKIES_STATS["repaired"],
                "session_cookie": COOKIES_STATS["session_cookie"],
                "node": shutil.which("node"),
                "pot": bool(POT_ARGS),
                "pot_status": POT_STATUS,
                "ffmpeg": has_ffmpeg(),
            })
        if parsed.path == "/debug":
            q = parse_qs(parsed.query)
            if not hmac.compare_digest(q.get("key", [""])[0], TUNNEL_SECRET):
                return self._send_json({"status": "error", "error": {"code": "error.api.tunnel.invalid"}}, 403)
            recheck_pot()
            q = parse_qs(parsed.query)
            return self._send_json({"status": "ok", "debug": debug_diagnostics(
                client=(q.get("client", [None])[0] or None),
                nocookies=q.get("nocookies", [""])[0] == "1",
                nopot=q.get("nopot", [""])[0] == "1",
            )})
        if parsed.path == "/tunnel":
            q = parse_qs(parsed.query)
            try:
                payload = read_tunnel_payload(q.get("p", [""])[0], q.get("s", [""])[0])
            except ApiError as e:
                return self._send_json({"status": "error", "error": {"code": e.code, "detail": e.detail}}, e.status)
            tmp, path, ctype = download_to_file(
                payload["u"], payload["f"], payload.get("m", "video"))
            try:
                size = os.path.getsize(path)
                fname = payload.get("n") or os.path.basename(path)
                self.send_response(200)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(size))
                self.send_header("Content-Disposition",
                                 f'attachment; filename="{fname}"')
                self.end_headers()
                with open(path, "rb") as f:
                    while True:
                        chunk = f.read(262144)
                        if not chunk:
                            break
                        self.wfile.write(chunk)
            except (BrokenPipeError, ConnectionResetError):
                pass
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
            return
        return self._send_json({"status": "error", "error": {"code": "error.api.not_found"}}, 404)

    def do_POST(self):
        body = self._read_body()
        if urlparse(self.path).path == "/info":
            try:
                url = validate_url(body.get("url", ""))
                meta = ytdlp_json(url)
                return self._send_json({
                    "title": meta.get("title") or "Video partagee",
                    "duration": int(meta.get("duration") or 0),
                    "thumbnail": meta.get("thumbnail") or "",
                })
            except ApiError as e:
                return self._send_json({"status": "error", "error": {"code": e.code, "detail": e.detail}}, e.status)
        if urlparse(self.path).path != "/":
            return self._send_json({"status": "error", "error": {"code": "error.api.not_found"}}, 404)

        try:
            url = validate_url(body.get("url", ""))
            mode = "audio" if body.get("downloadMode") == "audio" else "video"
            quality = body.get("videoQuality") or "720"
            meta = ytdlp_json(url)
            fmt = pick_format(meta, mode, quality)
            ext = "mp3" if mode == "audio" else "mp4"
            filename = safe_filename(meta.get("title"), ext)
            tunnel = make_tunnel_url(self._base_url(), url, fmt, mode, filename)
            return self._send_json({"status": "tunnel", "url": tunnel, "filename": filename})
        except ApiError as e:
            return self._send_json({"status": "error", "error": {"code": e.code, "text": e.code, "detail": e.detail}}, e.status)
        except Exception as exc:  # filet de securite
            print("[post] erreur inattendue:", repr(exc), flush=True)
            return self._send_json(
                {"status": "error", "error": {"code": "error.api.fetch.fail"}}, 500)


if __name__ == "__main__":
    prepare_cookies_file()
    start_pot_server()
    print(f"SmartDownload extractor (yt-dlp) sur le port {PORT} — "
          f"cookies={'oui' if COOKIES_EFFECTIVE_PATH else 'non'} "
          f"({COOKIES_STATS['lines']} lignes, session={'oui' if COOKIES_STATS['session_cookie'] else 'non'}), "
          f"pot={'oui' if POT_ARGS else 'non'}, "
          f"node={shutil.which('node') or 'absent'}, "
          f"ffmpeg={'oui' if has_ffmpeg() else 'non'}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
