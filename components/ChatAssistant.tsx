"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";

interface Announcement {
  id: string;
  title: string;
  body: string;
  at: string;
}

interface ChatMessage {
  role: "user" | "bot";
  text: string;
}

const LAST_SEEN_KEY = "smartdownload:chat:lastseen";

const WELCOME =
  "Bonjour ! Je suis l'assistant SmartDownload. Pose-moi une question (comment telecharger, ou retrouver ton fichier...) ou signale-moi un probleme : je transmets a l'equipe.";

const QUICK_PROMPTS = [
  "Comment telecharger une video ?",
  "Ou trouver mon fichier ?",
  "Quelles plateformes sont supportees ?",
  "C'est gratuit ?",
];

export default function ChatAssistant() {
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([{ role: "bot", text: WELCOME }]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [announcements, setAnnouncements] = useState<Announcement[]>([]);
  const [hasNews, setHasNews] = useState(false);
  const [error, setError] = useState("");
  const listRef = useRef<HTMLDivElement>(null);

  // Annonces : badge sur la bulle a la prochaine ouverture si nouveaute.
  useEffect(() => {
    let cancelled = false;
    fetch("/api/announcements", { cache: "no-store" })
      .then((res) => (res.ok ? res.json() : null))
      .then((data: { announcements?: Announcement[] } | null) => {
        if (cancelled || !data?.announcements?.length) return;
        setAnnouncements(data.announcements);
        try {
          const lastSeen = localStorage.getItem(LAST_SEEN_KEY);
          if (!lastSeen || data.announcements.some((a) => a.id > lastSeen)) setHasNews(true);
        } catch {
          setHasNews(true);
        }
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    listRef.current?.scrollTo({ top: listRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, busy]);

  const openChat = () => {
    setOpen(true);
    if (hasNews) {
      setHasNews(false);
      try {
        const newest = announcements[0]?.id;
        if (newest) localStorage.setItem(LAST_SEEN_KEY, newest);
      } catch {
        // localStorage indisponible : le badge reviendra simplement
      }
    }
  };

  const send = useCallback(
    async (text: string) => {
      const message = text.trim();
      if (!message || busy) return;
      setError("");
      setMessages((prev) => [...prev, { role: "user", text: message }]);
      setInput("");
      setBusy(true);
      try {
        const res = await fetch("/api/chat", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ message, page: window.location.pathname }),
        });
        const data = (await res.json().catch(() => ({}))) as { reply?: string; error?: string };
        if (!res.ok) {
          setMessages((prev) => [
            ...prev,
            { role: "bot", text: data.error ?? "Je n'ai pas reussi a repondre. Reessaie dans un instant." },
          ]);
        } else {
          setMessages((prev) => [...prev, { role: "bot", text: data.reply ?? "" }]);
        }
      } catch {
        setMessages((prev) => [
          ...prev,
          { role: "bot", text: "Connexion impossible pour le moment. Reessaie dans un instant." },
        ]);
      } finally {
        setBusy(false);
      }
    },
    [busy],
  );

  return (
    <>
      {/* Bulle flottante */}
      <motion.button
        type="button"
        onClick={() => (open ? setOpen(false) : openChat())}
        initial={{ scale: 0, opacity: 0 }}
        animate={{ scale: 1, opacity: 1 }}
        transition={{ delay: 1.2, type: "spring", stiffness: 220, damping: 18 }}
        whileTap={{ scale: 0.92 }}
        aria-label="Ouvrir l'assistant"
        className="fixed bottom-5 right-5 z-50 flex h-14 w-14 items-center justify-center rounded-full bg-accent text-[color:var(--accent-ink)] shadow-lg"
      >
        {hasNews && !open && (
          <span className="absolute -right-0.5 -top-0.5 flex h-4 w-4 items-center justify-center rounded-full bg-red-500 text-[10px] font-bold text-white">
            1
          </span>
        )}
        {open ? (
          <svg viewBox="0 0 24 24" className="h-6 w-6" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round">
            <path d="M6 6l12 12M18 6L6 18" />
          </svg>
        ) : (
          <svg viewBox="0 0 24 24" className="h-6 w-6" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z" />
          </svg>
        )}
      </motion.button>

      {/* Panneau de chat */}
      <AnimatePresence>
        {open && (
          <motion.div
            initial={{ opacity: 0, y: 24, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 24, scale: 0.96 }}
            transition={{ type: "spring", stiffness: 260, damping: 26 }}
            className="fixed bottom-24 right-5 z-50 flex max-h-[70vh] w-[calc(100vw-2.5rem)] max-w-sm flex-col overflow-hidden rounded-2xl border border-line bg-card shadow-card"
            role="dialog"
            aria-label="Assistant SmartDownload"
          >
            {/* Annonces admin */}
            {announcements.length > 0 && (
              <div className="border-b border-line bg-accent-soft px-4 py-2.5">
                <p className="text-xs font-semibold">Nouveaute sur SmartDownload</p>
                {announcements.slice(0, 2).map((a) => (
                  <div key={a.id} className="mt-1">
                    <p className="text-xs font-medium">{a.title}</p>
                    {a.body && <p className="text-[11px] text-muted">{a.body}</p>}
                  </div>
                ))}
              </div>
            )}

            <div ref={listRef} className="flex-1 space-y-3 overflow-y-auto px-4 py-4">
              {messages.map((m, i) => (
                <div
                  key={i}
                  className={`max-w-[85%] whitespace-pre-line rounded-2xl px-3.5 py-2.5 text-sm leading-relaxed ${
                    m.role === "user"
                      ? "ml-auto bg-accent text-[color:var(--accent-ink)]"
                      : "bg-bg text-ink"
                  }`}
                >
                  {m.text}
                </div>
              ))}
              {busy && (
                <div className="flex w-16 justify-center rounded-2xl bg-bg px-3 py-2.5">
                  <motion.span
                    className="flex gap-1"
                    animate={{ opacity: [0.3, 1, 0.3] }}
                    transition={{ duration: 1.2, repeat: Infinity }}
                  >
                    <span className="h-1.5 w-1.5 rounded-full bg-muted" />
                    <span className="h-1.5 w-1.5 rounded-full bg-muted" />
                    <span className="h-1.5 w-1.5 rounded-full bg-muted" />
                  </motion.span>
                </div>
              )}
              {messages.length === 1 && !busy && (
                <div className="flex flex-wrap gap-2 pt-1">
                  {QUICK_PROMPTS.map((q) => (
                    <button
                      key={q}
                      type="button"
                      onClick={() => void send(q)}
                      className="rounded-full border border-line px-3 py-1.5 text-xs text-muted transition-colors hover:border-accent hover:text-ink"
                    >
                      {q}
                    </button>
                  ))}
                </div>
              )}
            </div>

            {error && (
              <p className="px-4 pb-1 text-xs text-red-600 dark:text-red-400" role="alert">
                {error}
              </p>
            )}

            <form
              onSubmit={(e) => {
                e.preventDefault();
                void send(input);
              }}
              className="flex items-center gap-2 border-t border-line p-3"
            >
              <input
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder="Ecris ton message..."
                aria-label="Message a l'assistant"
                maxLength={1000}
                className="h-10 flex-1 rounded-xl border border-line bg-bg px-3 text-sm outline-none focus:shadow-card"
              />
              <button
                type="submit"
                disabled={busy || !input.trim()}
                aria-label="Envoyer"
                className="flex h-10 w-10 items-center justify-center rounded-xl bg-accent text-[color:var(--accent-ink)] disabled:opacity-40"
              >
                <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M22 2L11 13M22 2l-7 20-4-9-9-4 20-7z" />
                </svg>
              </button>
            </form>
          </motion.div>
        )}
      </AnimatePresence>
    </>
  );
}
