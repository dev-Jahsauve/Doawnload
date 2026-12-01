import { NextResponse } from "next/server";
import { readAnnouncements } from "@/lib/server/feedback";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

/**
 * GET /api/announcements — annonces actives publiees depuis l'administration.
 * Public (sans authentification) : sert au badge du chatbot.
 */
export async function GET() {
  const announcements = await readAnnouncements();
  return NextResponse.json(
    { announcements: announcements.slice(0, 5) },
    { headers: { "Cache-Control": "no-store" } },
  );
}
