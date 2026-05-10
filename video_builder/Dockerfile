FROM python:3.11-slim

# System deps: ffmpeg for video, ImageMagick for text rendering, Gujarati fonts
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    imagemagick \
    fonts-noto \
    fonts-noto-core \
    fonts-noto-extra \
    fonts-noto-ui-core \
    fontconfig \
    && rm -rf /var/lib/apt/lists/*

# ImageMagick blocks reading some file types by default; relax for MoviePy text rendering
# Remove ImageMagick's default restrictive policy (this is a controlled container)
RUN rm -f /etc/ImageMagick-6/policy.xml
RUN fc-cache -fv

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY build_video.py .
