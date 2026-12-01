#!/usr/bin/env python3
"""Voix v8 — 6 repliques : l'evolution de SmartDownload (V1 deux boutons ->
bouton unique -> 4 plateformes -> PWA -> chatbot -> final). Sync audio->video :
les durees mesurees pilotent le plan de montage (voice-plan-v8.json)."""
import asyncio, json, os, subprocess
import edge_tts, imageio_ffmpeg

VOICE = "fr-FR-VivienneMultilingualNeural"
FF = imageio_ffmpeg.get_ffmpeg_exe()
D = "/tmp/promo"

LINES = {
    "k1": "Au depart, SmartDownload faisait une seule chose : telecharger une video depuis un lien. Mais il fallait choisir entre deux options, et attendre une publicite.",
    "k2": "Alors on a tout simplifie. Un seul bouton : telecharger gratuitement. Zero pub obligatoire, zero attente.",
    "k3": "Aujourd'hui, quatre grandes plateformes sont prises en charge : YouTube, Facebook, Instagram et TikTok. Video en MP4, ou juste le son en MP3.",
    "k4": "Et SmartDownload s'installe comme une vraie application, directement depuis ton navigateur. Sans store, sans compte.",
    "k5": "Un assistant integre repond maintenant a toutes tes questions, te guide vers ton fichier, et transmet tes idees a l'equipe.",
    "k6": "SmartDownload. L'evolution continue. Telecharge, simplement, sur smartdoawnload point vercel point app. Le lien est en description.",
}

RATES = {k: "-3%" for k in LINES}

async def gen(k, t, rate):
    for attempt in range(5):
        try:
            c = edge_tts.Communicate(t, VOICE, rate=rate)
            await c.save(f"{D}/{k}-v8.mp3")
            if os.path.getsize(f"{D}/{k}-v8.mp3") > 1000:
                return
        except Exception as e:
            print(f"  {k} tentative {attempt + 1} echouee: {e}")
            await asyncio.sleep(2 + attempt * 2)
    raise RuntimeError(f"{k} : impossible de generer la voix")

async def main():
    for k, t in LINES.items():
        await gen(k, t, RATES[k])
        print("  ok", k)

asyncio.run(main())

out = {}
for k in LINES:
    wav = f"{D}/{k}-v8.wav"
    subprocess.run([FF, "-y", "-i", f"{D}/{k}-v8.mp3", "-ar", "44100", "-ac", "1", wav],
                   capture_output=True, check=True)
    r = subprocess.run([FF, "-i", wav], capture_output=True, text=True)
    dur = None
    for ln in r.stderr.splitlines():
        if "Duration" in ln:
            h, m, s = ln.split("Duration: ")[1].split(",")[0].split(":")
            dur = int(h) * 3600 + int(m) * 60 + float(s)
    out[k] = {"wav": wav, "dur": round(dur, 2)}
    print(f"  {k} : {dur:.2f}s")

json.dump(out, open(f"{D}/voice-plan-v8.json", "w"), indent=1)
print("voice-plan-v8.json ecrit")
