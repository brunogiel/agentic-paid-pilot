#!/bin/sh
# Baja las dos fuentes de la plantilla (licencia SIL Open Font License) desde el repo de Google Fonts.
# Uso: sh bajar-fuentes.sh   (las deja en esta carpeta)
cd "$(dirname "$0")"
base=https://github.com/google/fonts/raw/main/ofl
curl -fsSL -o Inter.ttf "$base/inter/Inter%5Bopsz,wght%5D.ttf"
curl -fsSL -o InstrumentSerif-Regular.ttf "$base/instrumentserif/InstrumentSerif-Regular.ttf"
curl -fsSL -o InstrumentSerif-Italic.ttf "$base/instrumentserif/InstrumentSerif-Italic.ttf"
ls -l *.ttf
