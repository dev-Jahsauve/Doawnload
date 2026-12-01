import { NextRequest, NextResponse } from "next/server";
import {
  deleteAnnouncement,
  readAnnouncements,
  saveAnnouncement,
} from "@/lib/server/feedback";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

/**
 * CRUD des annonces (reserve a l'administrateur).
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
  const announcements = await readAnnouncements();
  return NextResponse.json({ announcements });
}

export async function POST(request: NextRequest) {
  const denied = authorized(request);
  if (denied) return denied;

  let body: { title?: string; body?: string };
  try {
    body = (await request.json()) as { title?: string; body?: string };
  } catch {
    return NextResponse.json({ error: "Requete invalide." }, { status: 400 });
  }

  const title = (body.title ?? "").trim();
  const bodyText = (body.body ?? "").trim();
  if (!title) {
    return NextResponse.json({ error: "Le titre de l'annonce est requis." }, { status: 400 });
  }
  const announcement = await saveAnnouncement(title, bodyText);
  return NextResponse.json({ announcement });
}

export async function DELETE(request: NextRequest) {
  const denied = authorized(request);
  if (denied) return denied;

  const id = new URL(request.url).searchParams.get("id");
  if (!id) {
    return NextResponse.json({ error: "Identifiant d'annonce manquant." }, { status: 400 });
  }
  await deleteAnnouncement(id);
  return NextResponse.json({ ok: true });
}
