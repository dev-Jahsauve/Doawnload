"use client";

import { useCallback, useEffect, useState } from "react";
import { motion } from "framer-motion";
import { EditionMark } from "@/components/BrandSignature";

interface AdminStats {
  source: "upstash" | "memoire";
  totals: { analyzes: number; downloads: number };
  today: { date: string; analyzes: number; downloads: number; uniqueUsers: number };
  uniqueUsersAll: number;
  platforms: Record<string, number>;
  last14Days: { date: string; analyzes: number; downloads: number }[];
}

interface FeedbackEntry {
  id: string;
  type: "suggestion" | "probleme" | "avis";
  message: string;
  page: string;
  at: string;
  handled: boolean;
}

interface BugReport {
  id: string;
  message: string;
  url: string;
  stack?: string;
  ua?: string;
  at: string;
}

interface Announcement {
  id: string;
  title: string;
  body: string;
  at: string;
}

type Tab = "activite" | "avis" | "bugs" | "annonces";

const STORAGE_KEY = "smartdownload:admin";
const PLATFORM_LABELS: Record<string, string> = {
  youtube: "YouTube",
  facebook: "Facebook",
  tiktok: "TikTok",
  instagram: "Instagram",
};
const TYPE_LABELS: Record<FeedbackEntry["type"], string> = {
  suggestion: "Suggestion",
  probleme: "Probleme",
  avis: "Avis",
};

const TABS: { id: Tab; label: string }[] = [
  { id: "activite", label: "Activite" },
  { id: "avis", label: "Avis & suggestions" },
  { id: "bugs", label: "Bugs" },
  { id: "annonces", label: "Annonces" },
];

export default function AdminPage() {
  const [password, setPassword] = useState("");
  const [input, setInput] = useState("");
  const [stats, setStats] = useState<AdminStats | null>(null);
  const [feedback, setFeedback] = useState<FeedbackEntry[]>([]);
  const [bugs, setBugs] = useState<BugReport[]>([]);
  const [announcements, setAnnouncements] = useState<Announcement[]>([]);
  const [tab, setTab] = useState<Tab>("activite");
  const [error, setError] = useState("");
  const [disabled, setDisabled] = useState(false);
  const [loading, setLoading] = useState(false);
  // Nouveautes non traitees : pastilles sur les onglets Avis et Bugs.
  const [unreadFeedback, setUnreadFeedback] = useState(0);
  const [unreadBugs, setUnreadBugs] = useState(0);
  const [annTitle, setAnnTitle] = useState("");
  const [annBody, setAnnBody] = useState("");
  const [annBusy, setAnnBusy] = useState(false);

  const adminFetch = useCallback(async (path: string, init?: RequestInit) => {
    return fetch(path, { ...init, headers: { "x-admin-password": password, ...(init?.headers ?? {}) } });
  }, [password]);

  const load = useCallback(async (pwd: string) => {
    if (!pwd) return;
    setLoading(true);
    setError("");
    try {
      const res = await fetch("/api/admin/stats", { headers: { "x-admin-password": pwd } });
      if (res.status === 401) {
        setError("Mot de passe incorrect.");
        sessionStorage.removeItem(STORAGE_KEY);
        setPassword("");
        return;
      }
      if (res.status === 503) {
        setDisabled(true);
        setError("Tableau de bord désactivé : la variable ADMIN_PASSWORD n'est pas configurée sur le serveur.");
        return;
      }
      const data = (await res.json()) as { stats: AdminStats };
      setStats(data.stats);
      setPassword(pwd);
      sessionStorage.setItem(STORAGE_KEY, pwd);
    } catch {
      setError("Impossible de joindre le serveur.");
    } finally {
      setLoading(false);
    }
  }, []);

  const loadFeedback = useCallback(async (pwd: string) => {
    try {
      const res = await fetch("/api/admin/feedback", { headers: { "x-admin-password": pwd }, cache: "no-store" });
      if (!res.ok) return;
      const data = (await res.json()) as { feedback: FeedbackEntry[]; bugs: BugReport[] };
      setFeedback(data.feedback ?? []);
      setBugs(data.bugs ?? []);
      setUnreadFeedback((data.feedback ?? []).filter((f) => !f.handled).length);
      setUnreadBugs((data.bugs ?? []).length);
    } catch {
      // lecture optionnelle : le tableau reste utilisable sans cette section
    }
  }, []);

  const loadAnnouncements = useCallback(async (pwd: string) => {
    try {
      const res = await fetch("/api/admin/announcements", { headers: { "x-admin-password": pwd }, cache: "no-store" });
      if (!res.ok) return;
      const data = (await res.json()) as { announcements: Announcement[] };
      setAnnouncements(data.announcements ?? []);
    } catch {
      // lecture optionnelle
    }
  }, []);

  useEffect(() => {
    const saved = sessionStorage.getItem(STORAGE_KEY);
    if (saved) void load(saved);
  }, [load]);

  useEffect(() => {
    if (!password) return;
    const t = setInterval(() => void load(password), 30_000);
    return () => clearInterval(t);
  }, [password, load]);

  useEffect(() => {
    if (!password) return;
    void loadFeedback(password);
    void loadAnnouncements(password);
  }, [password, loadFeedback, loadAnnouncements]);

  const logout = () => {
    sessionStorage.removeItem(STORAGE_KEY);
    setPassword("");
    setStats(null);
  };

  const publishAnnouncement = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!annTitle.trim()) return;
    setAnnBusy(true);
    try {
      const res = await adminFetch("/api/admin/announcements", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title: annTitle, body: annBody }),
      });
      const data = (await res.json().catch(() => ({}))) as { announcement?: Announcement; error?: string };
      if (!res.ok) {
        setError(data.error ?? "Publication impossible.");
        return;
      }
      if (data.announcement) setAnnouncements((prev) => [data.announcement as Announcement, ...prev]);
      setAnnTitle("");
      setAnnBody("");
    } catch {
      setError("Impossible de joindre le serveur.");
    } finally {
      setAnnBusy(false);
    }
  };

  const deleteAnnouncement = async (id: string) => {
    try {
      const res = await adminFetch(`/api/admin/announcements?id=${encodeURIComponent(id)}`, { method: "DELETE" });
      if (res.ok) setAnnouncements((prev) => prev.filter((a) => a.id !== id));
    } catch {
      // silencieux : la liste se rechargera a l'actualisation
    }
  };

  const markHandled = async (id: string) => {
    setFeedback((prev) => prev.map((f) => (f.id === id ? { ...f, handled: true } : f)));
    setUnreadFeedback((n) => Math.max(0, n - 1));
    try {
      await adminFetch("/api/admin/feedback", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action: "handled", id }),
      });
    } catch {
      // silencieux
    }
  };

  if (!password || !stats) {
    return (
      <div className="mx-auto flex min-h-[60vh] w-full max-w-sm flex-col justify-center px-6">
        <motion.div
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          className="rounded-2xl border border-line bg-card p-6 shadow-card"
        >
          <div className="flex items-center gap-2">
            <EditionMark className="h-4 w-4" />
            <h1 className="text-lg font-semibold">Tableau de bord</h1>
          </div>
          <p className="mt-2 text-sm text-muted">Acces reserve a l&apos;administrateur du site.</p>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void load(input);
            }}
            className="mt-5 flex flex-col gap-3"
          >
            <input
              type="password"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Mot de passe admin"
              aria-label="Mot de passe administrateur"
              className="h-12 w-full rounded-xl border border-line bg-bg px-4 text-[15px] outline-none focus:shadow-card"
              autoComplete="current-password"
            />
            <motion.button
              type="submit"
              disabled={loading || !input}
              whileTap={{ scale: 0.98 }}
              className="h-12 rounded-xl bg-accent font-medium text-[color:var(--accent-ink)] disabled:opacity-50"
            >
              {loading ? "Connexion..." : "Ouvrir le tableau de bord"}
            </motion.button>
          </form>
          {error && (
            <p
              role="alert"
              className="mt-4 rounded-xl bg-red-50 px-4 py-3 text-sm text-red-700 dark:bg-red-950/40 dark:text-red-300"
            >
              {error}
            </p>
          )}
        </motion.div>
      </div>
    );
  }

  const maxDay = Math.max(1, ...stats.last14Days.map((d) => Math.max(d.analyzes, d.downloads)));
  const platformEntries = Object.entries(stats.platforms).sort((a, b) => b[1] - a[1]);
  const maxPlatform = Math.max(1, ...platformEntries.map(([, v]) => v));

  const cards = [
    { label: "Liens analysés (total)", value: stats.totals.analyzes },
    { label: "Téléchargements (total)", value: stats.totals.downloads },
    { label: "Visiteurs uniques aujourd'hui", value: stats.today.uniqueUsers },
    { label: "Visiteurs uniques (depuis le début)", value: stats.uniqueUsersAll },
  ];

  return (
    <div className="mx-auto w-full max-w-3xl px-6 py-10">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold">Tableau de bord</h1>
          <p className="mt-1 text-sm text-muted">Usage du site en temps réel — jour du {stats.today.date}</p>
        </div>
        <div className="flex items-center gap-3">
          <motion.button
            whileTap={{ scale: 0.97 }}
            onClick={() => void load(password)}
            className="rounded-lg border border-line px-3 py-1.5 text-sm text-muted hover:text-ink"
          >
            Actualiser
          </motion.button>
          <button onClick={logout} className="text-sm text-muted hover:text-ink">
            Quitter
          </button>
        </div>
      </div>

      {/* Onglets */}
      <div className="mt-6 flex flex-wrap gap-2 border-b border-line pb-3">
        {TABS.map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => setTab(t.id)}
            className={`relative rounded-full px-4 py-1.5 text-sm transition-colors ${
              tab === t.id ? "bg-accent font-medium text-[color:var(--accent-ink)]" : "text-muted hover:text-ink"
            }`}
          >
            {t.label}
            {t.id === "avis" && unreadFeedback > 0 && (
              <span className="ml-1.5 inline-flex h-4 min-w-4 items-center justify-center rounded-full bg-red-500 px-1 text-[10px] font-bold text-white">
                {unreadFeedback}
              </span>
            )}
            {t.id === "bugs" && unreadBugs > 0 && (
              <span className="ml-1.5 inline-flex h-4 min-w-4 items-center justify-center rounded-full bg-red-500 px-1 text-[10px] font-bold text-white">
                {unreadBugs}
              </span>
            )}
          </button>
        ))}
      </div>

      {/* ------------------------------- Activite ------------------------------- */}
      {tab === "activite" && (
        <>
          <div className="mt-6 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {cards.map((card, i) => (
              <motion.div
                key={card.label}
                initial={{ opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: i * 0.05 }}
                className="rounded-2xl border border-line bg-card p-4 shadow-card"
              >
                <p className="text-2xl font-semibold text-accent">{card.value.toLocaleString("fr-FR")}</p>
                <p className="mt-1 text-xs text-muted">{card.label}</p>
              </motion.div>
            ))}
          </div>

          <motion.section
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.15 }}
            className="mt-6 rounded-2xl border border-line bg-card p-5 shadow-card"
          >
            <h2 className="text-sm font-medium">Activité — 14 derniers jours</h2>
            <div className="mt-4 flex h-36 items-end gap-2">
              {stats.last14Days.map((d) => (
                <div
                  key={d.date}
                  className="flex flex-1 flex-col items-center gap-1"
                  title={`${d.date} : ${d.analyzes} analyses, ${d.downloads} téléchargements`}
                >
                  <div className="flex h-32 w-full max-w-6 items-end justify-center gap-0.5">
                    <div
                      className="w-2 rounded-t bg-accent-soft"
                      style={{ height: `${Math.max(2, (d.analyzes / maxDay) * 100)}%` }}
                    />
                    <div
                      className="w-2 rounded-t bg-accent"
                      style={{ height: `${Math.max(2, (d.downloads / maxDay) * 100)}%` }}
                    />
                  </div>
                  <span className="text-[9px] text-muted">{d.date.slice(8)}</span>
                </div>
              ))}
            </div>
            <p className="mt-3 flex items-center gap-4 text-[11px] text-muted">
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2 w-2 rounded bg-accent-soft" /> analyses
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2 w-2 rounded bg-accent" /> telechargements
              </span>
            </p>
          </motion.section>

          <motion.section
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.2 }}
            className="mt-6 rounded-2xl border border-line bg-card p-5 shadow-card"
          >
            <h2 className="text-sm font-medium">Téléchargements par plateforme</h2>
            <div className="mt-4 flex flex-col gap-3">
              {platformEntries.length === 0 && (
                <p className="text-sm text-muted">Aucun téléchargement enregistré pour le moment.</p>
              )}
              {platformEntries.map(([platform, count]) => (
                <div key={platform} className="flex items-center gap-3">
                  <span className="w-24 text-sm text-muted">{PLATFORM_LABELS[platform] ?? platform}</span>
                  <div className="h-2.5 flex-1 overflow-hidden rounded-full bg-accent-soft">
                    <div className="h-full rounded-full bg-accent" style={{ width: `${(count / maxPlatform) * 100}%` }} />
                  </div>
                  <span className="w-10 text-right text-sm font-medium">{count}</span>
                </div>
              ))}
            </div>
          </motion.section>

          {stats.source === "memoire" && (
            <p className="mt-6 rounded-xl border border-line bg-card px-4 py-3 text-xs leading-relaxed text-muted">
              Compteurs conservés uniquement en mémoire (perdus au redéploiement, non partagés entre instances).
              Pour des statistiques fiables en production, ajoute les variables Upstash
              (<code>UPSTASH_REDIS_REST_URL</code> + <code>UPSTASH_REDIS_REST_TOKEN</code>) dans Vercel.
            </p>
          )}
        </>
      )}

      {/* ---------------------------- Avis & suggestions --------------------------- */}
      {tab === "avis" && (
        <div className="mt-6 space-y-3">
          {feedback.length === 0 && (
            <p className="rounded-2xl border border-line bg-card p-5 text-sm text-muted shadow-card">
              Aucun avis ou suggestion pour le moment. Les messages envoyés par les utilisateurs au chatbot
              apparaîtront ici.
            </p>
          )}
          {feedback.map((f) => (
            <motion.div
              key={f.id}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              className={`rounded-2xl border bg-card p-4 shadow-card ${f.handled ? "border-line opacity-60" : "border-accent/40"}`}
            >
              <div className="flex flex-wrap items-center gap-2">
                <span
                  className={`rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide ${
                    f.type === "probleme"
                      ? "bg-red-100 text-red-700 dark:bg-red-950/50 dark:text-red-300"
                      : f.type === "avis"
                        ? "bg-emerald-100 text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-300"
                        : "bg-accent-soft text-accent"
                  }`}
                >
                  {TYPE_LABELS[f.type] ?? f.type}
                </span>
                <span className="text-xs text-muted">
                  {new Date(f.at).toLocaleString("fr-FR")} · {f.page}
                </span>
                {f.handled && <span className="text-xs font-medium text-emerald-600 dark:text-emerald-400">Traité</span>}
              </div>
              <p className="mt-2 whitespace-pre-line text-sm leading-relaxed">{f.message}</p>
              {!f.handled && (
                <button
                  type="button"
                  onClick={() => void markHandled(f.id)}
                  className="mt-3 rounded-lg border border-line px-3 py-1.5 text-xs text-muted hover:text-ink"
                >
                  Marquer comme traité
                </button>
              )}
            </motion.div>
          ))}
        </div>
      )}

      {/* --------------------------------- Bugs --------------------------------- */}
      {tab === "bugs" && (
        <div className="mt-6 space-y-3">
          <p className="rounded-xl border border-line bg-card px-4 py-3 text-xs leading-relaxed text-muted">
            Bugs remontés automatiquement par le site (erreurs javascript inattendues chez les visiteurs).
            Chaque entrée est un signal de supervision.
          </p>
          {bugs.length === 0 && (
            <p className="rounded-2xl border border-line bg-card p-5 text-sm text-muted shadow-card">
              Aucun bug remonté pour le moment — le site tourne sans erreur côté visiteurs.
            </p>
          )}
          {bugs.map((b) => (
            <motion.div
              key={b.id}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              className="rounded-2xl border border-line bg-card p-4 shadow-card"
            >
              <p className="text-xs text-muted">
                {new Date(b.at).toLocaleString("fr-FR")} · {b.url}
              </p>
              <p className="mt-2 text-sm font-medium">{b.message}</p>
              {b.stack && (
                <details className="mt-2">
                  <summary className="cursor-pointer text-xs text-muted">Stack technique</summary>
                  <pre className="mt-1 overflow-x-auto whitespace-pre-wrap text-[11px] text-muted">{b.stack}</pre>
                </details>
              )}
              {b.ua && <p className="mt-2 text-[11px] text-muted">{b.ua}</p>}
            </motion.div>
          ))}
        </div>
      )}

      {/* -------------------------------- Annonces ------------------------------- */}
      {tab === "annonces" && (
        <div className="mt-6 space-y-4">
          <form
            onSubmit={(e) => void publishAnnouncement(e)}
            className="rounded-2xl border border-line bg-card p-5 shadow-card"
          >
            <h2 className="text-sm font-medium">Publier une annonce</h2>
            <p className="mt-1 text-xs text-muted">
              L&apos;annonce s&apos;affichera en haut du chatbot lors de la prochaine visite des utilisateurs.
            </p>
            <input
              value={annTitle}
              onChange={(e) => setAnnTitle(e.target.value)}
              placeholder="Titre de l'annonce (ex : Instagram désormais supporté !)"
              maxLength={120}
              className="mt-3 h-12 w-full rounded-xl border border-line bg-bg px-4 text-[15px] outline-none focus:shadow-card"
            />
            <textarea
              value={annBody}
              onChange={(e) => setAnnBody(e.target.value)}
              placeholder="Détail de l'annonce (optionnel)"
              maxLength={800}
              rows={3}
              className="mt-3 w-full rounded-xl border border-line bg-bg px-4 py-3 text-[15px] outline-none focus:shadow-card"
            />
            <motion.button
              type="submit"
              disabled={annBusy || !annTitle.trim()}
              whileTap={{ scale: 0.98 }}
              className="mt-3 h-11 w-full rounded-xl bg-accent font-medium text-[color:var(--accent-ink)] disabled:opacity-50 sm:w-auto sm:px-6"
            >
              {annBusy ? "Publication..." : "Publier l'annonce"}
            </motion.button>
          </form>

          <div className="space-y-3">
            {announcements.length === 0 && (
              <p className="rounded-2xl border border-line bg-card p-5 text-sm text-muted shadow-card">
                Aucune annonce publiée pour le moment.
              </p>
            )}
            {announcements.map((a) => (
              <motion.div
                key={a.id}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                className="rounded-2xl border border-line bg-card p-4 shadow-card"
              >
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="text-sm font-medium">{a.title}</p>
                    {a.body && <p className="mt-1 whitespace-pre-line text-sm text-muted">{a.body}</p>}
                    <p className="mt-1 text-xs text-muted">{new Date(a.at).toLocaleString("fr-FR")}</p>
                  </div>
                  <button
                    type="button"
                    onClick={() => void deleteAnnouncement(a.id)}
                    className="shrink-0 rounded-lg border border-line px-3 py-1.5 text-xs text-muted hover:text-red-600"
                  >
                    Supprimer
                  </button>
                </div>
              </motion.div>
            ))}
          </div>
        </div>
      )}

      {error && (
        <p
          role="alert"
          className="mt-6 rounded-xl bg-red-50 px-4 py-3 text-sm text-red-700 dark:bg-red-950/40 dark:text-red-300"
        >
          {error}
        </p>
      )}
    </div>
  );
}
