import { NextRequest, NextResponse } from "next/server";
import { markFeedbackHandled, readAdminFeedback } from "@/lib/server/feedback";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

/**
 * GET  /api/admin/feedback — avis, suggestions et bugs (supervision).
 * POST /api/admin/feedback — marquer un retour comme traite ({ action: "handled", id }).
 * Authentification : en-tete `x-admin-password` = ADMIN_PASSWORD (pattern admin/stats).
 */
function authorized(request: NextRequest): NextResponse | null {
  const expected = process.env.ADMIN_PASSWORD;
  if (!expected) {
    return NextResponse.json(
      { error: "Tableau de bord desactive : ADMIN_PASSWORD non configure." },
      { status: 503 },
    );
  }
  if (request.headers.get("x-admin-password") !== expected) {
    return NextResponse.json({ error: "Mot de passe incorrect." }, { status: 401 });
  }
  return null;
}

export async function GET(request: NextRequest) {
  const denied = authorized(request);
  if (denied) return denied;
  const data = await readAdminFeedback();
  return NextResponse.json(data);
}

export async function POST(request: NextRequest) {
  const denied = authorized(request);
  if (denied) return denied;

  let body: { action?: string; id?: string };
  try {
    body = (await request.json()) as { action?: string; id?: string };
  } catch {
    return NextResponse.json({ error: "Requete invalide." }, { status: 400 });
  }

  if (body.action !== "handled" || !body.id) {
    return NextResponse.json({ error: "Action inconnue." }, { status: 400 });
  }
  await markFeedbackHandled(body.id);
  return NextResponse.json({ ok: true });
}
