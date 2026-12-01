FROM python:3.12-slim

# ffmpeg : fusion video+audio (1080p) et conversion MP3.
# Node 22 : runtime JavaScript requis par yt-dlp pour resoudre le challenge
# "n" de YouTube (le nodejs de Debian est trop ancien, d'ou NodeSource).
# git : clonage du serveur PO token (bgutil).
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg ca-certificates curl gnupg git \
    && curl -fsSL https://deb.nodesource.com/setup_22.x | bash - \
    && apt-get install -y --no-install-recommends nodejs \
    && rm -rf /var/lib/apt/lists/*

# Serveur PO token (bgutil, version alignee sur le plugin pip) : YouTube exige
# un jeton de preuve aux IP de datacenter, sinon "Sign in to confirm you're
# not a bot". Version a MAJ en meme temps que requirements.txt.
RUN git clone --depth 1 --branch 2.0.2 https://github.com/Brainicism/bgutil-ytdlp-pot-provider.git /opt/bgutil \
    && cd /opt/bgutil/server \
    && npm ci --no-audit --no-fund \
    && npx tsc

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY service.py .

ENV PORT=9000
EXPOSE 9000
CMD ["python3", "service.py"]
