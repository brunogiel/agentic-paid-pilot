#!/usr/bin/env python3
"""Junta lugares y mails, filtra, revisa MX, deja un contacto por negocio y escribe la base.

Salidas en la carpeta de datos: base-con-mail.csv y base-sin-mail.csv.

Uso:
    python3 armar_base.py --datos CARPETA
"""

import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from collections import defaultdict
from urllib.parse import urlparse

import comun

WEBMAIL = ("gmail.com", "hotmail.com", "yahoo.com", "yahoo.com.ar", "outlook.com", "live.com",
           "hotmail.com.ar", "outlook.com.ar", "live.com.ar", "icloud.com")
GENERICOS = ("info", "contacto", "contact", "hola", "hello", "consultas", "admin", "secretaria",
             "recepcion", "administracion", "mail", "office", "ventas", "turnos")
EMAIL_OK = re.compile(r"^[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,}$")
COLUMNAS = ["ref", "nombre", "categoria", "zona", "email", "telefono", "instagram", "web",
            "fuente_email", "mail_otro_dominio", "mapa", "fecha", "senal", "frase_senal", "fuente_senal"]
_mx = {}


def tiene_mx(dominio):
    """True o False; None si no se pudo comprobar."""
    if dominio in WEBMAIL:
        return True
    if dominio not in _mx:
        if shutil.which("dig"):
            orden = ["dig", "+short", "+time=3", "+tries=2", "MX", dominio]
        elif shutil.which("nslookup"):
            orden = ["nslookup", "-type=MX", dominio]
        else:
            sys.exit("FRENO: no encuentro dig ni nslookup, no puedo revisar el MX.")
        try:
            r = subprocess.run(orden, capture_output=True, text=True, timeout=15)
        except (subprocess.TimeoutExpired, OSError):
            _mx[dominio] = None
            return None
        lineas = [l.strip() for l in r.stdout.splitlines() if l.strip()]
        if orden[0] == "dig":
            if r.returncode != 0 or any(l.startswith(";") for l in lineas):
                _mx[dominio] = None
            else:
                _mx[dominio] = any(re.match(r"\d+\s+[^.\s]", l) for l in lineas)
        else:
            salida = (r.stdout + r.stderr).lower()
            if "mail exchanger" in salida:
                _mx[dominio] = True
            elif "timed out" in salida or "servfail" in salida:
                _mx[dominio] = None
            else:
                _mx[dominio] = False
    return _mx[dominio]


def telefono(t):
    d = re.sub(r"\D", "", t or "")
    return d[-8:] if len(d) >= 8 else ""


def usuario_ig(*valores):
    for v in valores:
        v = (v or "").strip()
        if "instagram.com" in v.lower():
            partes = urlparse(comun.con_esquema(v)).path.strip("/").split("/")
            if partes[0] and partes[0] not in ("p", "reel", "stories"):
                return partes[0].lower()
        elif re.fullmatch(r"@[\w.]+", v):
            return v[1:].lower()
    return ""


def prioridad(email, dominio_web):
    """Menor es mejor: casilla personal, nombre en dominio propio, genérica, dominio ajeno."""
    usuario, dom = email.split("@", 1)
    propio = bool(dominio_web) and (dom == dominio_web or dom.endswith("." + dominio_web))
    generico = usuario in GENERICOS
    if dom in WEBMAIL:
        return 2 if generico else 0
    if propio or not dominio_web:
        return 2 if generico else 1
    return 4 if generico else 3


def exclusiones(datos):
    mails, dominios, tels, igs = set(), set(), set(), set()
    ruta = os.path.join(datos, "exclusiones.txt")
    lineas = []
    if os.path.exists(ruta):
        with open(ruta, encoding="utf-8-sig") as f:
            lineas = f.read().splitlines()
    for l in lineas:
        v = l.split("#")[0].strip().lower()
        if not v:
            continue
        if v.startswith("ig:"):
            igs.add(v[3:].strip().lstrip("@"))
        elif "@" in v[1:]:
            mails.add(v)
        elif re.fullmatch(r"[\d\s()+\-.]{8,}", v):
            tels.add(telefono(v))
        else:
            dominios.add(comun.host(v.lstrip("@")))
    # las bajas anotadas por tanda.py también quedan afuera
    for x in comun.leer_jsonl(os.path.join(datos, "envios.jsonl")):
        if x.get("baja") and x.get("email"):
            mails.add(x["email"].lower())
    return mails, dominios, tels, igs


def claves_de(mails, dominio_web, tel, ig):
    """Las señas que identifican a un negocio."""
    claves = set()
    for e in mails:
        if "@" in e:
            claves.add("e:" + e)
            dom = e.split("@")[1]
            if dom not in WEBMAIL:
                claves.add("d:" + dom)
    if dominio_web:
        claves.add("d:" + dominio_web)
    if tel:
        claves.add("t:" + tel)
    if ig:
        claves.add("i:" + ig)
    return claves


def celda(v):
    """Evita que una planilla lea como fórmula un texto sacado de la web."""
    v = str(v or "")
    return "'" + v if v[:1] in ("=", "@") else v


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--datos", required=True)
    a = ap.parse_args()
    datos = comun.carpeta(a.datos)
    cfg = comun.config(datos)
    lugares = comun.leer_lugares(datos)
    if not lugares:
        sys.exit("No hay lugares.jsonl ni lugares.csv en la carpeta de datos.")
    webs = {r.get("clave") or r["dominio"]: r for r in comun.leer_jsonl(os.path.join(datos, "webs.jsonl"))}
    compartidos = cfg.get("hosts_compartidos", []) + cfg.get("hosts_sin_email", [])
    categorias = {c.lower() for c in cfg.get("categorias_ok", [])}
    nombre_ok = re.compile(cfg["nombre_ok"], re.I) if cfg.get("nombre_ok") else None
    ex_mails, ex_dominios, ex_tels, ex_igs = exclusiones(datos)
    descartes = defaultdict(int)

    sedes = defaultdict(set)
    for it in lugares:
        h = comun.host(it.get("web"))
        if h and not comun.en_lista(h, compartidos):
            sedes[h].add((it.get("direccion") or "")[:30].lower())

    candidatos, excluidas = [], set()
    for it in lugares:
        nombre = it.get("nombre") or ""
        categoria = it.get("categoria") or ""
        if (categorias or nombre_ok) and not (
                categoria.lower() in categorias or (nombre_ok and nombre_ok.search(nombre))):
            descartes["categoría que no sirve"] += 1
            continue
        h = comun.host(it.get("web"))
        compartido = bool(h) and comun.en_lista(h, compartidos)
        if h and len(sedes.get(h, ())) > cfg.get("max_sedes_por_dominio", 2):
            descartes["cadena"] += 1
            continue

        # solo entran mails con la URL de la página donde están escritos
        clave = comun.con_esquema(it.get("web")) if comun.en_lista(h, cfg.get("hosts_compartidos", [])) else h
        fuentes = dict(webs.get(clave, {}).get("emails") or {})
        a_mano = (it.get("email") or "").strip().lower()
        if a_mano:
            if it.get("fuente_email"):
                fuentes[a_mano] = it["fuente_email"]
            else:
                descartes["mail sin URL de origen"] += 1
        propio = "" if compartido else h
        validos = [e for e in fuentes if EMAIL_OK.match(e)
                   and not comun.en_lista(e.split("@")[1], cfg.get("excluir_emails_dominio", []))]
        todos = set(validos) | ({a_mano} if a_mano else set())
        ig = usuario_ig(it.get("instagram"), it.get("web"))
        tel = telefono(it.get("telefono"))
        dominios_fila = {e.split("@")[1] for e in todos if "@" in e} - set(WEBMAIL)
        if propio:
            dominios_fila.add(propio)
        if (todos & ex_mails) or any(comun.en_lista(d, ex_dominios) for d in dominios_fila) \
                or (tel and tel in ex_tels) or (ig and ig in ex_igs):
            descartes["cliente, contacto o baja"] += 1
            # que tampoco vuelva a entrar por una ficha repetida del mismo negocio
            excluidas |= claves_de(todos, propio, tel, ig)
            continue

        email = ""
        for e in sorted(validos, key=lambda e: (prioridad(e, propio), len(e), e)):
            mx = tiene_mx(e.split("@")[1])
            if mx:
                email = e
                break
            descartes["mail sin MX" if mx is False else "MX sin comprobar (volvé a correr)"] += 1
        if not (email or tel or ig):
            descartes["sin mail, teléfono ni Instagram"] += 1
            continue
        # la primera señal según el orden de config.json; sin frase textual no hay señal
        halladas = {s["senal"]: s for s in webs.get(clave, {}).get("senales") or [] if s.get("frase")}
        senal = next((halladas[k] for k in cfg.get("senales") or {} if k in halladas), {})
        candidatos.append({
            "nombre": nombre, "categoria": categoria, "zona": it.get("zona") or "", "email": email,
            "telefono": it.get("telefono") or "", "instagram": f"https://instagram.com/{ig}" if ig else "",
            "web": "" if "instagram.com" in (it.get("web") or "") else it.get("web") or "",
            "fuente_email": fuentes.get(email, ""),
            "mail_otro_dominio": "sí" if email and prioridad(email, propio) >= 3 else "",
            "mapa": it.get("mapa") or "", "fecha": it.get("fecha") or "",
            "senal": senal.get("senal", ""), "frase_senal": senal.get("frase", ""),
            "fuente_senal": senal.get("url", ""),
            "_dom": propio, "_tel": tel, "_ig": ig,
        })

    # un contacto por negocio; los que tienen mail se quedan primero
    vistos, refs, filas = set(), set(), []
    for c in sorted(candidatos, key=lambda c: not c["email"]):
        claves = claves_de({c["email"]} if c["email"] else set(), c["_dom"], c["_tel"], c["_ig"])
        if claves & excluidas:
            descartes["cliente, contacto o baja"] += 1
            continue
        if claves & vistos:
            descartes["repetido"] += 1
            vistos |= claves
            continue
        vistos |= claves
        huella = hashlib.sha1((c["email"] or c["_tel"] or c["_ig"]).encode()).hexdigest()
        largo = 8
        while huella[:largo] in refs:
            largo += 1
        c["ref"] = huella[:largo]
        refs.add(c["ref"])
        filas.append(c)

    for nombre_csv, grupo in (("base-con-mail.csv", [f for f in filas if f["email"]]),
                              ("base-sin-mail.csv", [f for f in filas if not f["email"]])):
        ruta = os.path.join(datos, nombre_csv)
        if os.path.exists(ruta):
            shutil.copy2(ruta, ruta + ".bak")
        with open(ruta, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=COLUMNAS, extrasaction="ignore")
            w.writeheader()
            w.writerows({k: celda(v) if k in ("nombre", "categoria", "zona", "frase_senal") else v for k, v in f.items()}
                        for f in grupo)
        print(f"{nombre_csv}: {len(grupo)}")
    print(f"lugares leídos: {len(lugares)}")
    print("descartes:", json.dumps(dict(descartes), ensure_ascii=False) if descartes else "ninguno")


if __name__ == "__main__":
    main()
