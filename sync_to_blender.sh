#!/bin/bash
# Repo'yu Blender'ın kurulu extension kopyasına sync eder.
# Her kaynak değişikliğinden sonra çalıştır, ardından Blender'ı yeniden başlat.

DEST="$HOME/.config/blender/5.2/extensions/user_default/citygml_importer_exporter"

rsync -av --delete \
  --exclude='__pycache__' \
  --exclude='*.pyc' \
  --exclude='.git' \
  --exclude='agent-output' \
  --exclude='docs' \
  --exclude='scripts' \
  --exclude='test_files' \
  "$(dirname "$0")/" \
  "$DEST/"

echo ""
echo "Sync tamamlandı → $DEST"
echo "Blender'ı tamamen kapatıp yeniden aç."
