#!/usr/bin/env python3
"""Compara dos corridas de la grilla, imagen por imagen. Sirve para probar que un cambio en armar.py
no movió nada de una grilla ya aprobada: guardá esa corrida y compará contra la nueva.

Uso: python3 comparar.py <carpeta-referencia> <carpeta-nueva>

Por cada .jpg de la referencia (con-foto/, sin-foto/) dice: idéntica en bytes, igual a la vista
(ningún píxel difiere en más de 8 de 255: ruido de JPG) o distinta (con el % de píxeles que cambian).
Sale con 1 si alguna es distinta o falta.
"""
import sys
from pathlib import Path
from PIL import Image, ImageChops

ref, nueva = Path(sys.argv[1]), Path(sys.argv[2])
malas = 0
for a in sorted(x for d in ("con-foto", "sin-foto") for x in (ref / d).glob("*.jpg")):
    rel = a.relative_to(ref)
    b = nueva / rel
    if not b.exists():
        print(f"FALTA     {rel}"); malas += 1; continue
    if a.read_bytes() == b.read_bytes():
        print(f"idéntica  {rel}"); continue
    ia, ib = Image.open(a).convert("RGB"), Image.open(b).convert("RGB")
    if ia.size != ib.size:
        print(f"DISTINTA  {rel}: tamaño {ia.size} vs {ib.size}"); malas += 1; continue
    dif = ImageChops.difference(ia, ib).convert("L")
    maximo = dif.getextrema()[1]
    cambian = sum(dif.point(lambda v: 255 if v > 8 else 0).histogram()[255:]) / (ia.width * ia.height) * 100
    if maximo <= 8:
        print(f"a la vista igual  {rel} (máx. {maximo}/255)")
    else:
        print(f"DISTINTA  {rel}: {cambian:.2f}% de píxeles cambian (máx. {maximo}/255)"); malas += 1
print("\nresultado:", "igual" if not malas else f"{malas} distintas")
sys.exit(1 if malas else 0)
