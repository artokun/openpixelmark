#!/bin/sh
set -eu
cd "$(dirname "$0")"
mkdir -p src/bp1
for module in __init__ chroma payload portable watermark; do
  cp "../bp1/$module.py" src/bp1/
done
