import { NextRequest, NextResponse } from "next/server";
import { saveFeedback, type FeedbackType } from "@/lib/server/feedback";
import { consumeSlot } from "@/lib/server/rate-limit";
import { clientIpFromHeaders } from "@/lib/server/stats";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

/**
 * POST /api/chat — assistant conversationnel (moteur de regles, sans LLM).
 * Repond en francais avec un vocabulaire non technique, et capture
 * automatiquement les suggestions et signalements pour le tableau de bord.
 */

interface Rule {
  keywords: string[];
  reply: string;
  capture?: { type: FeedbackType; prompt: string };
}

const PLATFORM_REPLY =
  "SmartDownload prend en charge 4 plateformes : YouTube, Facebook, Instagram et TikTok. Colle simplement le lien de la video dans la barre de recherche, clique sur Analyser, choisis la qualite (MP4 ou MP3), puis clique sur Telecharger gratuitement. C'est tout !";

const WHERE_REPLY =
  "Ton fichier arrive directement dans les telechargements de ton appareil :\n• Sur telephone Android : la notification de telechargement en haut de l'ecran, ou l'application Fichiers puis le dossier Download. Les videos apparaissent aussi dans ta galerie (Photos).\n• Sur iPhone : l'application Fichiers, dossier Telechargements.\n• Sur ordinateur : le dossier Telechargements de ton navigateur.\nTu peux aussi retrouver l'historique de tes telechargements sur la page Historique du site.";

const RULES: Rule[] = [
  {
    keywords: ["salut", "bonjour", "bonsoir", "hello", "coucou", "hey"],
    reply:
      "Bonjour ! Je suis l'assistant SmartDownload. Je peux t'expliquer comment telecharger une video, te dire ou retrouver ton fichier, ou recueillir tes suggestions. Que veux-tu savoir ?",
  },
  {
    keywords: ["comment", "marche", "fonctionne", "utiliser", "aide", " commencer", "telecharger"],
    reply:
      "C'est tres simple, en 3 etapes :\n1. Colle le lien de la video (YouTube, Facebook, Instagram ou TikTok) dans la barre de recherche.\n2. Clique sur Analyser, puis choisis la qualite : video MP4 ou audio MP3.\n3. Clique sur Telecharger gratuitement — le fichier arrive dans les telechargements de ton appareil.\nTout est gratuit, sans compte et sans logiciel a installer.",
  },
  {
    keywords: ["plateforme", "quelle plateforme", "supporte", "supported", "sites", "applications", "app prise"],
    reply: PLATFORM_REPLY,
  },
  {
    keywords: ["youtube", "youtu.be"],
    reply:
      "YouTube est pris en charge ! Colle le lien de la video (commence souvent par youtube.com ou youtu.be), clique sur Analyser, choisis MP4 pour la video ou MP3 pour l'audio, puis Telecharger gratuitement. Si un lien precis echoue, verifie qu'il s'agit d'une video publique — les videos privees ou en premiere ne peuvent pas etre telechargees.",
  },
  {
    keywords: ["instagram", "insta", "reels"],
    reply:
      "Instagram est pris en charge ! Les publications et reels publics passent tres bien. Colle le lien du post ou du reel, clique sur Analyser puis Telecharger gratuitement. Les contenus prives (comptes prives) ne peuvent pas etre telecharges — c'est une question de respect de la vie privee.",
  },
  {
    keywords: ["facebook", "fb.watch"],
    reply:
      "Facebook est pris en charge ! Colle le lien de la video publique, clique sur Analyser puis Telecharger gratuitement. Note : seules les videos publiques peuvent etre telechargees.",
  },
  {
    keywords: ["tiktok"],
    reply:
      "TikTok est pris en charge ! Colle le lien de la video (tiktok.com, vm.tiktok.com ou vt.tiktok.com), clique sur Analyser puis Telecharger gratuitement.",
  },
  {
    keywords: ["ou", "fichier", "galerie", "trouve", "retrouve", "emplacement", "download folder", "stocke"],
    reply: WHERE_REPLY,
  },
  {
    keywords: ["prix", "gratuit", "payer", "argent", "abonnement", "combien"],
    reply:
      "SmartDownload est 100% gratuit : aucun compte, aucun abonnement, aucune limite cachee. Le site est finance par les publicites discretes affichees pendant ton passage — c'est ce qui nous permet de tout garder gratuit pour toi.",
  },
  {
    keywords: ["compte", "inscription", "s'inscrire", "login", "mot de passe"],
    reply:
      "Aucune inscription n'est necessaire : colle ton lien, analyse, telecharge. C'est tout.",
  },
  {
    keywords: ["mp3", "audio", "musique", "son"],
    reply:
      "Oui ! Apres avoir clique sur Analyser, choisis le format audio MP3 pour recuperer uniquement le son de la video. Pour la video complete, choisis un format MP4.",
  },
  {
    keywords: ["installer", "apk", "application", "pwa", "telephone"],
    reply:
      "Tu peux installer SmartDownload comme une application :\n• Sur Android : ouvre le site dans Chrome, puis menu (3 points) en haut a droite, puis Ajouter a l'ecran d'accueil.\n• Sur iPhone : dans Safari, bouton Partager, puis Sur l'ecran d'accueil.\nL'application apparaitra comme une vraie app, sans passer par un store.",
  },
  {
    keywords: ["bug", "probleme", "erreur", "marche pas", "ne fonctionne pas", "echec", "rate", "bloque"],
    reply:
      "Desole pour ce souci ! Decris-moi ce qui se passe (quelle plateforme, quel lien, quel message d'erreur) et je transmets ton signalement a l'equipe. Tu peux aussi me rediger ton message ici meme — il sera enregistre.",
    capture: { type: "probleme", prompt: "Décris le probleme en une ou deux phrases :" },
  },
  {
    keywords: ["suggestion", "idee", "aimerais", "souhait", "pourrait", "ajouter", "ameliorer", "proposer"],
    reply:
      "Super, on adore les idees ! Dis-moi ce que tu aimerais voir sur SmartDownload et je l'enregistre pour l'equipe.",
    capture: { type: "suggestion", prompt: "Partage ton idee en une ou deux phrases :" },
  },
  {
    keywords: ["note", "noter", "avis", "notez", "partager", "recommander"],
    reply:
      "Merci beaucoup ! Si SmartDownload t'a ete utile, tu peux noter ton experience et partager le site a tes amis — c'est le meilleur soutien pour nous. Tu peux aussi laisser ton avis ici, il sera transmis a l'equipe.",
    capture: { type: "avis", prompt: "Partage ton avis en une ou deux phrases :" },
  },
  {
    keywords: ["merci", "super", "genial", "top", "parfait", "cool"],
    reply:
      "Avec plaisir ! N'hesite pas si tu as une autre question. Si tu apprecies SmartDownload, partager le site a tes amis nous aide enormement.",
  },
];

const FALLBACK =
  "Je ne suis pas sur de comprendre. Je peux t'aider sur :\n• Comment telecharger une video (YouTube, Facebook, Instagram, TikTok)\n• Ou retrouver ton fichier apres le telechargement\n• Les formats MP4 et MP3\nTu peux aussi me signaler un probleme ou proposer une idee — je transmets a l'equipe.";

const CAPTURE_KEYWORDS = [
  "je veux",
  "j aimerais",
  "j'aimerais",
  "ce serait bien",
  "il faudrait",
  "pourriez vous",
  "pourriez-vous",
  "ça ne marche pas",
  "ca ne marche pas",
  "ne marche pas",
  "marche pas",
  "erreur",
  "plante",
  "echoue",
  "échoue",
  "probleme",
  "problème",
  "bug",
];

function normalize(text: string): string {
  return text
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/\s+/g, " ")
    .trim();
}

function detectRule(message: string): Rule | null {
  const norm = ` ${normalize(message)} `;
  // Un signalement explicite de panne prime toujours sur une reponse de
  // presentation (ex. "ca ne marche pas sur instagram" = bug, pas tuto IG).
  const problemRule = RULES.find((r) => r.capture?.type === "probleme");
  if (problemRule) {
    const strong = ["marche pas", "ne marche", "plante", "echoue", "erreur", "bloque", "rate", "impossible de"];
    if (strong.some((k) => norm.includes(normalize(k)))) return problemRule;
  }
  let best: { rule: Rule; score: number } | null = null;
  for (const rule of RULES) {
    let score = 0;
    for (const kw of rule.keywords) {
      if (norm.includes(normalize(kw))) score += kw.length;
    }
    if (score > 0 && (!best || score > best.score)) best = { rule, score };
  }
  return best?.rule ?? null;
}

function detectCaptureType(message: string): FeedbackType | null {
  const norm = normalize(message);
  const normNoSpace = norm.replace(/'/g, "").replace(/\s+/g, " ");
  if (
    normNoSpace.includes("marche pas") ||
    normNoSpace.includes("ne marche") ||
    normNoSpace.includes("erreur") ||
    normNoSpace.includes("probleme") ||
    normNoSpace.includes("bug") ||
    normNoSpace.includes("plante") ||
    normNoSpace.includes("echec")
  ) {
    return "probleme";
  }
  if (
    normNoSpace.includes("idee") ||
    normNoSpace.includes("suggestion") ||
    normNoSpace.includes("aimerais") ||
    normNoSpace.includes("souhait") ||
    normNoSpace.includes("pourrait") ||
    normNoSpace.includes("ajouter")
  ) {
    return "suggestion";
  }
  if (
    normNoSpace.includes("avis") ||
    normNoSpace.includes("super") ||
    normNoSpace.includes("genial") ||
    normNoSpace.includes("parfait") ||
    normNoSpace.includes("j adore") ||
    normNoSpace.includes("jadore")
  ) {
    return "avis";
  }
  return null;
}

export async function POST(request: NextRequest) {
  const ip = clientIpFromHeaders(request.headers);
  const limit = await consumeSlot(ip, "chat", 20, 3600);
  if (!limit.allowed) {
    return NextResponse.json(
      { error: "Tu as envoye beaucoup de messages ! Reessaie dans quelques minutes." },
      { status: 429 },
    );
  }

  let body: { message?: string; page?: string };
  try {
    body = (await request.json()) as { message?: string; page?: string };
  } catch {
    return NextResponse.json({ error: "Requete invalide." }, { status: 400 });
  }

  const message = (body.message ?? "").trim();
  const page = (body.page ?? "/").trim() || "/";
  if (!message) {
    return NextResponse.json({ error: "Ecris d'abord un message." }, { status: 400 });
  }
  if (message.length > 1000) {
    return NextResponse.json(
      { error: "Message trop long (1000 caracteres maximum)." },
      { status: 400 },
    );
  }

  const rule = detectRule(message);
  const captureType = rule?.capture?.type ?? detectCaptureType(message);

  // Capture automatique : toute phrase qui ressemble a un signalement ou a une
  // suggestion est enregistree pour le tableau de bord (silencieux pour l'utilisateur).
  if (captureType && (rule?.capture || CAPTURE_KEYWORDS.some((k) => normalize(message).includes(normalize(k))))) {
    try {
      await saveFeedback(captureType, message, page);
    } catch {
      // jamais bloquant pour l'utilisateur
    }
  }

  const reply = rule?.reply ?? FALLBACK;
  return NextResponse.json({
    reply,
    suggestions: [
      "Comment telecharger une video ?",
      "Ou trouver mon fichier ?",
      "Signaler un probleme",
      "Suggérer une amelioration",
    ],
  });
}
