#!/usr/bin/env python3
"""Visita la web propia de cada lugar (portada y hasta 3 páginas de contacto) y saca los mails.

Guarda un resultado por sitio en webs.jsonl: una segunda corrida no repite sitios.
Solo toma mails escritos en la página. No adivina ninguno.
Si config.json trae «senales», guarda también cada señal con su frase textual y su URL.

Uso:
    python3 sacar_mails.py --datos CARPETA
"""

import argparse
import html
import json
import os
import re
import time
import urllib.request
from urllib.parse import unquote, urljoin, urlparse

import comun

AGENTE = "Mozilla/5.0 (compatible; base-de-prospectos/1.0)"
CLAVES_CONTACTO = ("contacto", "contact", "consulta", "turno", "sobre", "about", "quien", "nosotros")
EMAIL_RE = re.compile(r"[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,}")
HREF_RE = re.compile(r"href=[\"']([^\"'#]+)[\"']", re.I)
BASURA_EXT = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".css", ".js")
BASURA = ("sentry", "wixpress", "@example.", "domain.com", "tudominio", "tuemail", "noreply", "no-reply",
          "donotreply", "@godaddy", "nombre@", "usuario@", "correo@", "@ejemplo.")


def bajar(url):
    """Devuelve (html, url_final). La verificación de certificados queda siempre activa."""
    if urlparse(url).scheme not in ("http", "https"):
        raise ValueError("esquema no permitido")
    pedido = urllib.request.Request(url, headers={"User-Agent": AGENTE})
    with urllib.request.urlopen(pedido, timeout=12) as r:
        tipo = r.headers.get("content-type", "")
        if "html" not in tipo and "text" not in tipo:
            return "", r.geturl()
        crudo = r.read(600_000)
        return crudo.decode(r.headers.get_content_charset() or "utf-8", "replace"), r.geturl()


def mails_de(texto):
    texto = unquote(html.unescape(texto)).lower()
    salida = set()
    for e in EMAIL_RE.findall(texto):
        e = e.strip(".")
        if e.endswith(BASURA_EXT) or any(b in e for b in BASURA):
            continue
        if len(e.split("@")[0]) > 30 and e.split("@")[0].isalnum():
            continue
        salida.add(e)
    return salida


def paginas_de_contacto(texto, base):
    salida = []
    for href in HREF_RE.findall(texto):
        if not any(c in href.lower() for c in CLAVES_CONTACTO):
            continue
        url = urljoin(base, html.unescape(href))
        if urlparse(url).scheme in ("http", "https") and comun.host(url) == comun.host(base) and url not in salida:
            salida.append(url)
        if len(salida) == 3:
            break
    return salida


def visitar(url, pausa, patrones=None):
    res = {"dominio": comun.host(url), "web": url, "emails": {}, "error": None}
    if patrones:
        res["senales"] = []

    def sumar_senales(texto, donde):
        ya = {s["senal"] for s in res.get("senales", [])}
        faltan = {k: v for k, v in (patrones or {}).items() if k not in ya}
        if faltan:
            res["senales"] += comun.senales_de(texto, faltan, donde)

    try:
        texto, final = bajar(url)
    except Exception as e:
        res["error"] = type(e).__name__
        return res
    for m in mails_de(texto):
        res["emails"].setdefault(m, final)
    sumar_senales(texto, final)
    for pagina in paginas_de_contacto(texto, final):
        time.sleep(pausa)
        try:
            t2, f2 = bajar(pagina)
        except Exception:
            continue
        for m in mails_de(t2):
            res["emails"].setdefault(m, f2)
        sumar_senales(t2, f2)
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--datos", required=True)
    a = ap.parse_args()
    datos = comun.carpeta(a.datos)
    cfg = comun.config(datos)
    ruta = os.path.join(datos, "webs.jsonl")
    patrones = cfg.get("senales") or {}
    for nombre, patron in patrones.items():
        try:
            re.compile(patron)
        except re.error as e:
            raise SystemExit(f"FRENO: la señal «{nombre}» de config.json está mal escrita ({e})")
    # si se agregan señales, los sitios visitados antes se vuelven a visitar una vez
    hechos = {r.get("clave") or r["dominio"] for r in comun.leer_jsonl(ruta) if not patrones or "senales" in r}
    compartidos = cfg.get("hosts_compartidos", [])
    saltear = cfg.get("hosts_sin_email", [])

    webs = {}
    for lugar in comun.leer_lugares(datos):
        url = comun.con_esquema(lugar.get("web"))
        h = comun.host(url)
        # en una plataforma compartida cada página es de un negocio distinto
        clave = url if comun.en_lista(h, compartidos) else h
        if h and clave not in hechos and clave not in webs and not comun.en_lista(h, saltear):
            webs[clave] = url

    pausa = float(cfg.get("pausa_segundos", 1.5))
    print(f"webs a visitar: {len(webs)} (ya visitadas: {len(hechos)})", flush=True)
    con_mail = con_senal = 0
    with open(ruta, "a", encoding="utf-8") as f:
        for i, (clave, url) in enumerate(webs.items(), 1):
            r = visitar(url, pausa, patrones)
            r["clave"] = clave
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
            f.flush()
            con_mail += bool(r["emails"])
            con_senal += bool(r.get("senales"))
            if i % 25 == 0:
                print(f"  {i}/{len(webs)} · con mail: {con_mail}", flush=True)
            time.sleep(pausa)
    print(f"listo: {con_mail} de {len(webs)} webs con mail"
          + (f", {con_senal} con alguna señal" if patrones else ""))


if __name__ == "__main__":
    main()
