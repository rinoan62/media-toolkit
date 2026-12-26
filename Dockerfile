FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt opencv-python-headless

COPY . .

ENV PUBLIC_MODE=1
ENV HOST=0.0.0.0
ENV PORT=7860
ENV OUTPUT_DIR=/tmp/media-toolkit-downloads

EXPOSE 7860
CMD ["python", "app.py"]
