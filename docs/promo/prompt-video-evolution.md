# Prompt vidéo promo — L'évolution de SmartDownload

Format : vertical 9:16 (TikTok/Reels/Shorts) + déclinaison 16:9 possible.
Durée cible : 45–60 s. Style : motion design flat, dégradés chauds (ivoire +
corail, identité du site), typographie grosse et lisible, rythme rapide,
voix off FR naturelle, musique rythmée sans basses envahissantes.

---

## PROMPT MAÎTRE (à coller dans un outil IA vidéo — Sora, Runway, Pika, Kling...)

Crée une vidéo de motion design verticale 9:16 de 50 secondes, style flat
design moderne, palette ivoire/corail/blanc (identique au site
SmartDownload), transitions fluides par balayage et zoom doux, typographie
sans-serif très lisible en français, musique électronique légère sans basses
profondes, voix off française chaleureuse.

La vidéo raconte L'ÉVOLUTION de SmartDownload en 6 tableaux numérotés, comme
un escalier qui monte ou une timeline qui progresse :

SCÈNE 1 (0-6 s) — « Chapitre 1 : Le début ». Écran de téléphone stylisé : une
page simple avec UNE barre de recherche et DEUX boutons « Standard » et
« Priorité ». Voix off : « Au départ, SmartDownload faisait une seule chose :
télécharger une vidéo depuis un lien. Mais il fallait choisir entre deux
options, et attendre une pub. » Étiquette « V1 » qui s'estompe.

SCÈNE 2 (6-14 s) — « Chapitre 2 : La simplification ». Les deux boutons se
fondent en UN SEUL gros bouton corail « Télécharger gratuitement ». Un compte
à rebours et une pub s'envolent en petits morceaux hors de l'écran. Voix off :
« Puis on a tout simplifié : un seul bouton, zéro pub obligatoire, zéro
attente. Tu colles ton lien, tu choisis ta qualité, c'est tout. » Texte à
l'écran : « Gratuit. Sans inscription. »

SCÈNE 3 (14-24 s) — « Chapitre 3 : Plus de plateformes ». Quatre logos
stylisés apparaissent en cascade dans des bulles : YouTube, Facebook,
Instagram, TikTok. Un lien est collé dans la barre de recherche, une
miniature de vidéo apparaît avec ses formats « MP4 1080p, 720p, 360p, MP3 ».
Voix off : « Aujourd'hui, quatre grandes plateformes sont prises en charge :
YouTube, Facebook, Instagram et TikTok. Vidéo en MP4, ou juste le son en
MP3. »

SCÈNE 4 (24-34 s) — « Chapitre 4 : Une vraie application ». L'écran du
téléphone montre le site, puis une icône d'app SmartDownload se pose sur
l'écran d'accueil comme une vraie application installée. Voix off :
« SmartDownload s'installe comme une application, directement depuis le
navigateur, sans store, sans compte. » Badge « PWA » discret.

SCÈNE 5 (34-44 s) — « Chapitre 5 : Un assistant qui répond ». Une bulle de
chat mignonne apparaît en bas à droite de l'écran, avec un petit badge rouge
« 1 ». Des bulles de conversation s'enchaînent : « Où est mon fichier ? » →
réponse avec une flèche vers une galerie de téléphone. Voix off : « Et
maintenant, un assistant intégré répond à toutes tes questions, te guide vers
ton fichier, et transmet tes idées directement à l'équipe. »

SCÈNE 6 (44-50 s) — « L'histoire continue ». Les 6 chapitres défilent en
frise, le logo SmartDownload s'agrandit au centre, texte final : «
SmartDownload — Télécharge, simplement. » puis l'URL « smartdoawnload.vercel.app ».
Voix off : « SmartDownload. L'évolution continue — et ce n'est que le début. »

Contraintes visuelles : pas de texte anglais à l'écran, pas de visages réels,
pas de logos officiels pixelisés (les retravailler en flat design), animations
souples (easing), aucune coupe brutale, lisibilité parfaite en petit écran.

---

## DÉCOUPAGE SCÈNE PAR SCÈNE (pour production maison, pipeline docs/promo/)

| # | Durée | Visuel clé | Texte à l'écran | Voix off (résumé) |
|---|---|---|---|---|
| 1 | 0-6 s | Vieux écran 2 boutons + pub | V1 | « Au départ, deux options et une pub obligatoire » |
| 2 | 6-14 s | Fusion en 1 bouton, pub expulsée | Gratuit. Sans inscription. | « Un seul bouton, zéro attente » |
| 3 | 14-24 s | 4 bulles plateformes + formats | YouTube · Facebook · Instagram · TikTok | « 4 plateformes, MP4 ou MP3 » |
| 4 | 24-34 s | Icône posée sur l'écran d'accueil | S'installe comme une app | « Sans store, sans compte » |
| 5 | 34-44 s | Bulle chat + badge « 1 » + galerie | Un assistant qui répond | « Il répond, guide, et transmet tes idées » |
| 6 | 44-50 s | Frise des chapitres + logo | smartdoawnload.vercel.app | « L'évolution continue » |

Conseils de production (pipeline déjà utilisé pour promo-android-v7b.mp4) :
- voix : edge-tts `fr-FR-VivienneMultilingualNeural`, rate -3 % ;
- musique : ta référence Forge_Rhythm bouclée, highpass 200 Hz, ducking 45 %
  sous la voix, fade-out 2,5 s ;
- rendu : 720×1280 @30 fps, scène par scène (render_v7.py comme base), mux
  final avec mix_v7b.py.
