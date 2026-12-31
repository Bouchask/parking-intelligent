#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ ! -s yolo11s-obb.pt ]; then
  echo "Téléchargement de YOLO11s OBB depuis Ultralytics"
  if curl -fLsS --connect-timeout 6 --max-time 90 https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11s-obb.pt -o yolo11s-obb.pt.part; then
    mv yolo11s-obb.pt.part yolo11s-obb.pt
  else
    echo "Téléchargement impossible, utilisation du modèle local YOLOv8"
  fi
fi
python3 vision.py
python3 prepare.py
python3 preview.py
python3 server.py runserver 127.0.0.1:8000 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
sleep 2
kill -0 "$pid" 2>/dev/null || exit 1
NEXT_TELEMETRY_DISABLED=1 npm run dev -- --hostname 127.0.0.1
