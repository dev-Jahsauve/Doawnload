/**
 * Stockage des retours utilisateurs (suggestions, problemes, avis), des
 * annonces admin et des rapports de bugs (supervision).
 * Pattern identique a stats.ts : Upstash Redis REST en priorite (partage
 * entre instances serverless), repli memoire de l'instance.
 *
 * Cles Redis :
 *   smartdownload:feedback          liste JSON (LPUSH + LTRIM 500)
 *   smartdownload:feedback:handled  set des ids traites
 *   smartdownload:announcements     JSON unique
 *   smartdownload:bugs              liste JSON (LPUSH + LTRIM 300)
 */

export type FeedbackType = "suggestion" | "probleme" | "avis";

export interface FeedbackEntry {
  id: string;
  type: FeedbackType;
  message: string;
  page: string;
  at: string;
}

export interface Announcement {
  id: string;
  title: string;
  body: string;
  at: string;
}

export interface BugReport {
  id: string;
  message: string;
  url: string;
  stack?: string;
  ua?: string;
  at: string;
}

export interface AdminFeedback {
  source: "upstash" | "memoire";
  feedback: (FeedbackEntry & { handled: boolean })[];
  bugs: BugReport[];
}

const REST_URL = () => process.env.UPSTASH_REDIS_REST_URL;
const REST_TOKEN = () => process.env.UPSTASH_REDIS_REST_TOKEN;

async function upstashPipeline(commands: (string | number)[][]): Promise<unknown[] | null> {
  const base = REST_URL();
  const token = REST_TOKEN();
  if (!base || !token) return null;
  try {
    const res = await fetch(`${base}/pipeline`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
      body: JSON.stringify(commands.map(([cmd, ...args]) => [String(cmd).toLowerCase(), ...args])),
      cache: "no-store",
    });
    const data = (await res.json()) as { result?: unknown }[];
    if (!Array.isArray(data)) return null;
    return data.map((d) => d?.result);
  } catch {
    return null;
  }
}

async function upstashGet(key: string): Promise<string | null> {
  const base = REST_URL();
  const token = REST_TOKEN();
  if (!base || !token) return null;
  try {
    const res = await fetch(`${base}/get/${encodeURIComponent(key)}`, {
      headers: { Authorization: `Bearer ${token}` },
      cache: "no-store",
    });
    const data = (await res.json()) as { result?: string | null };
    return typeof data.result === "string" ? data.result : null;
  } catch {
    return null;
  }
}

async function upstashSet(key: string, value: string): Promise<boolean> {
  const base = REST_URL();
  const token = REST_TOKEN();
  if (!base || !token) return false;
  try {
    const res = await fetch(`${base}/set/${encodeURIComponent(key)}`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
      body: JSON.stringify(value),
      cache: "no-store",
    });
    return res.ok;
  } catch {
    return false;
  }
}

/* ------------------------------- repli memoire ------------------------------ */

const memory = {
  feedback: [] as FeedbackEntry[],
  handled: new Set<string>(),
  bugs: [] as BugReport[],
  announcements: null as Announcement[] | null,
};

export function newId(): string {
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`;
}

/* --------------------------------- feedback -------------------------------- */

export async function saveFeedback(
  type: FeedbackType,
  message: string,
  page: string,
): Promise<void> {
  const entry: FeedbackEntry = {
    id: newId(),
    type,
    message: message.slice(0, 1000),
    page: page.slice(0, 200),
    at: new Date().toISOString(),
  };

  const results = await upstashPipeline([
    ["lpush", "smartdownload:feedback", JSON.stringify(entry)],
    ["ltrim", "smartdownload:feedback", 0, 499],
  ]);
  if (results) return;

  memory.feedback.unshift(entry);
  if (memory.feedback.length > 500) memory.feedback.length = 500;
}

export async function saveBugReport(
  message: string,
  url: string,
  stack?: string,
  ua?: string,
): Promise<void> {
  const report: BugReport = {
    id: newId(),
    message: message.slice(0, 1500),
    url: url.slice(0, 300),
    stack: stack?.slice(0, 2000),
    ua: ua?.slice(0, 300),
    at: new Date().toISOString(),
  };

  const results = await upstashPipeline([
    ["lpush", "smartdownload:bugs", JSON.stringify(report)],
    ["ltrim", "smartdownload:bugs", 0, 299],
  ]);
  if (results) return;

  memory.bugs.unshift(report);
  if (memory.bugs.length > 300) memory.bugs.length = 300;
}

async function readListFromRedis(key: string): Promise<unknown[] | null> {
  const base = REST_URL();
  const token = REST_TOKEN();
  if (!base || !token) return null;
  try {
    const res = await fetch(`${base}/lrange/${encodeURIComponent(key)}/0/-1`, {
      headers: { Authorization: `Bearer ${token}` },
      cache: "no-store",
    });
    const data = (await res.json()) as { result?: unknown[] };
    return Array.isArray(data.result) ? data.result : null;
  } catch {
    return null;
  }
}

export async function readAdminFeedback(): Promise<AdminFeedback> {
  if (REST_URL() && REST_TOKEN()) {
    const [feedbackRaw, handledRaw, bugsRaw] = await Promise.all([
      readListFromRedis("smartdownload:feedback"),
      readListFromRedis("smartdownload:feedback:handled"),
      readListFromRedis("smartdownload:bugs"),
    ]);
    if (feedbackRaw && bugsRaw) {
      const handled = new Set(
        (handledRaw ?? []).filter((v): v is string => typeof v === "string"),
      );
      const feedback = feedbackRaw
        .map((raw) => {
          try {
            const entry = JSON.parse(String(raw)) as FeedbackEntry;
            return { ...entry, handled: handled.has(entry.id) };
          } catch {
            return null;
          }
        })
        .filter((v): v is FeedbackEntry & { handled: boolean } => v !== null);
      const bugs = bugsRaw
        .map((raw) => {
          try {
            return JSON.parse(String(raw)) as BugReport;
          } catch {
            return null;
          }
        })
        .filter((v): v is BugReport => v !== null);
      return { source: "upstash", feedback, bugs };
    }
  }

  return {
    source: "memoire",
    feedback: memory.feedback.map((e) => ({ ...e, handled: memory.handled.has(e.id) })),
    bugs: [...memory.bugs],
  };
}

export async function markFeedbackHandled(id: string): Promise<void> {
  const results = await upstashPipeline([["sadd", "smartdownload:feedback:handled", id]]);
  if (results) return;
  memory.handled.add(id);
}

/* -------------------------------- annonces -------------------------------- */

export async function readAnnouncements(): Promise<Announcement[]> {
  const raw = await upstashGet("smartdownload:announcements");
  if (raw) {
    try {
      const parsed = JSON.parse(raw) as Announcement[];
      if (Array.isArray(parsed)) return parsed;
    } catch {
      // JSON corrompu : on retombe sur la memoire
    }
  }
  return memory.announcements ?? [];
}

export async function saveAnnouncement(
  title: string,
  body: string,
): Promise<Announcement> {
  const list = await readAnnouncements();
  const announcement: Announcement = {
    id: newId(),
    title: title.slice(0, 120),
    body: body.slice(0, 800),
    at: new Date().toISOString(),
  };
  const updated = [announcement, ...list].slice(0, 20);
  const ok = await upstashSet("smartdownload:announcements", JSON.stringify(updated));
  if (!ok) memory.announcements = updated;
  return announcement;
}

export async function deleteAnnouncement(id: string): Promise<void> {
  const list = await readAnnouncements();
  const updated = list.filter((a) => a.id !== id);
  const ok = await upstashSet("smartdownload:announcements", JSON.stringify(updated));
  if (!ok) memory.announcements = updated;
}
