import { NextRequest, NextResponse } from "next/server";
import { saveBugReport } from "@/lib/server/feedback";
import { consumeSlot } from "@/lib/server/rate-limit";
import { clientIpFromHeaders } from "@/lib/server/stats";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

/**
 * POST /api/monitor — supervision cote navigateur : toute erreur javascript
 * inattendue (window.onerror / rejection non capturee) est remontee ici et
 * enregistree pour le tableau de bord. Public, rate limite, jamais bloquant.
 */
export async function POST(request: NextRequest) {
  const ip = clientIpFromHeaders(request.headers);
  const limit = await consumeSlot(ip, "monitor", 10, 3600);
  if (!limit.allowed) {
    return NextResponse.json({ ok: false }, { status: 429 });
  }

  try {
    const body = (await request.json()) as {
      message?: string;
      url?: string;
      stack?: string;
    };
    const message = (body.message ?? "").trim();
    if (!message) {
      return NextResponse.json({ error: "Message requis." }, { status: 400 });
    }
    await saveBugReport(
      message,
      body.url ?? request.headers.get("referer") ?? "/",
      body.stack,
      request.headers.get("user-agent") ?? undefined,
    );
  } catch {
    // jamais d'erreur exposee au client pour la supervision
  }
  return NextResponse.json({ ok: true });
}
