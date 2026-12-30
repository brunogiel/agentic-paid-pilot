"""Funciones que comparten los scripts de la base de prospectos."""

import csv
import html
import json
import os
import re
import sys
from urllib.parse import urlparse


def carpeta(ruta):
    """La carpeta de datos, creada. Se niega si está dentro de un repositorio."""
    d = os.path.realpath(os.path.expanduser(ruta))
    p = d
    while True:
        if os.path.exists(os.path.join(p, ".git")):
            sys.exit(f"FRENO: {d} está dentro de un repositorio. La base vive fuera: elegí otra carpeta.")
        if os.path.dirname(p) == p:
            break
        p = os.path.dirname(p)
    os.makedirs(d, exist_ok=True)
    return d


def config(datos):
    ruta = os.path.join(datos, "config.json")
    if not os.path.exists(ruta):
        sys.exit(f"Falta {ruta}. Copiá config.example.json ahí y editalo.")
    with open(ruta, encoding="utf-8") as f:
        return json.load(f)


def leer_jsonl(ruta):
    if not os.path.exists(ruta):
        return []
    with open(ruta, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def leer_lugares(datos):
    """lugares.jsonl (del scraper) más lugares.csv (a mano o base propia)."""
    lugares = leer_jsonl(os.path.join(datos, "lugares.jsonl"))
    ruta = os.path.join(datos, "lugares.csv")
    if os.path.exists(ruta):
        with open(ruta, newline="", encoding="utf-8-sig") as f:
            lugares += [{k: (v or "").strip() for k, v in fila.items() if k} for fila in csv.DictReader(f)]
    return lugares


def con_esquema(url):
    url = (url or "").strip()
    if url and "://" not in url:
        url = "https://" + url
    return url


def host(url):
    h = urlparse(con_esquema(url)).netloc.lower()
    return h[4:] if h.startswith("www.") else h


def en_lista(h, lista):
    return any(h == x or h.endswith("." + x) for x in lista)


def texto_visible(crudo):
    """Lo que lee una persona: sin código, estilos ni etiquetas."""
    t = re.sub(r"(?is)<(script|style|noscript|template)\b[^>]*>.*?</\1\s*>", " ", crudo)
    t = re.sub(r"(?s)<!--.*?-->", " ", t)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]*>", " ", t))).strip()


def senales_de(crudo, patrones, url, margen=60):
    """Una entrada por señal encontrada, con la frase textual y la página. Sin frase no hay señal."""
    visible, salida = texto_visible(crudo), []
    for nombre, patron in patrones.items():
        m = re.search(patron, visible, re.I)
        if not m or not m.group(0).strip():
            continue
        desde, hasta = max(0, m.start() - margen), min(len(visible), m.end() + margen)
        while 0 < desde and visible[desde - 1] != " ":
            desde -= 1
        while hasta < len(visible) and visible[hasta] != " ":
            hasta += 1
        salida.append({"senal": nombre, "frase": visible[desde:hasta].strip(), "url": url})
    return salida
