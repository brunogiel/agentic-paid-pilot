#!/usr/bin/env python3
"""Arma el documento del piloto: mete el JSON del piloto adentro de la plantilla HTML.

Uso:
    python3 scripts/armar_documento.py {NEGOCIO}/documento-piloto.json
    python3 scripts/armar_documento.py datos.json -o salida.html [--permitir-contacto]

Sale 1 y no escribe nada si los datos tienen un problema. Solo librería estándar.
Cuándo correrlo y de qué .md sale cada bloque: reference/documento-piloto.md.
"""
import argparse
import base64
import datetime
import html
import json
import re
import sys
from pathlib import Path

PLANTILLA = Path(__file__).resolve().parent.parent / "templates" / "documento-piloto.html"
ESTADOS = ("hecho", "en_curso", "espera", "todavia_no", "no_va")
DONDE = ("frenar", "cambiar", "seguir")
IMAGENES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
            ".webp": "image/webp", ".gif": "image/gif", ".svg": "image/svg+xml"}

MAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
URL = re.compile(r"https?://\S+")
LINK_TELEFONO = re.compile(r"(wa\.me/\+?\d|api\.whatsapp\.com/send|\btel:\+?\d)", re.I)
CANDIDATO = re.compile(r"(?<![\w.,/$€])\+?\(?\d[\d ()\-]{6,}\d(?![\w%])")
NO_SON_TELEFONO = re.compile(r"\d{4}-\d{2}-\d{2}|\b(?:19|20)\d\d ?- ?(?:19|20)\d\d\b|(?:USD|ARS|EUR)\s*\d+")
CLAVES_SECRETAS = re.compile(
    r"sk-[A-Za-z0-9_\-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|github" r"_pat_\w{20,}|xox[abprs]-[A-Za-z0-9\-]{10,}"
    r"|AIza[0-9A-Za-z_\-]{20,}|AKIA[0-9A-Z]{16}|EAA[A-Za-z0-9]{30,}"
    r"|eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\."
    r"|Bearer\s+[A-Za-z0-9._\-]{20,}"
    r"|(?:token|api[_-]?key|secret|password|contraseña)\s*[=:]\s*\S{8,}", re.I)


def recorrer(valor, ruta=""):
    """Todos los nodos del JSON como (ruta, clave, valor)."""
    if isinstance(valor, dict):
        for k, v in valor.items():
            r = f"{ruta}.{k}" if ruta else str(k)
            yield r, k, v
            yield from recorrer(v, r)
    elif isinstance(valor, list):
        for i, v in enumerate(valor):
            r = f"{ruta}[{i}]"
            yield r, None, v
            yield from recorrer(v, r)


def es_fecha(s):
    if not isinstance(s, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        return False
    try:
        datetime.date.fromisoformat(s)
    except ValueError:
        return False
    return True


def bloque(d, *claves):
    for c in claves:
        d = d.get(c) if isinstance(d, dict) else None
    return d


def tiene_telefono(texto):
    if LINK_TELEFONO.search(texto):
        return True
    limpio = NO_SON_TELEFONO.sub(" · ", URL.sub(" ", texto))
    return any(8 <= len(re.sub(r"\D", "", m.group())) <= 15 for m in CANDIDATO.finditer(limpio))


def validar(datos, permitir_contacto=False):
    """Devuelve la lista de problemas que frenan el armado."""
    if not isinstance(datos, dict):
        return ["el JSON tiene que ser un objeto"]
    errores = []
    if not datos.get("piloto"):
        errores.append("falta «piloto» (el nombre del piloto)")
    cuanto = bloque(datos, "resumen", "meta", "cuanto")
    if isinstance(cuanto, bool) or not isinstance(cuanto, (int, float)) or cuanto <= 0:
        errores.append("falta la meta: «resumen.meta.cuanto» tiene que ser un número mayor que 0")
    if not bloque(datos, "resumen", "meta", "que"):
        errores.append("falta la meta: «resumen.meta.que» (clientes, charlas, formularios)")
    if not es_fecha(bloque(datos, "resumen", "meta", "fecha")):
        errores.append("falta la fecha de la meta: «resumen.meta.fecha» en formato AAAA-MM-DD")
    if not es_fecha(datos.get("actualizado")):
        errores.append("falta «actualizado» en formato AAAA-MM-DD")
    cadencia = datos.get("cadencia_dias", 7)
    if not isinstance(cadencia, int) or cadencia <= 0:
        errores.append("«cadencia_dias» tiene que ser un número entero de días")
    necesito = bloque(datos, "resumen", "necesito")
    if isinstance(necesito, list) and len(necesito) > 3:
        errores.append(f"«resumen.necesito» tiene {len(necesito)} pedidos: el máximo es 3")

    for ruta, clave, valor in recorrer(datos):
        if clave == "estado" and valor not in ESTADOS:
            errores.append(f"estado desconocido en {ruta}: {valor!r} (valen: {', '.join(ESTADOS)})")
        if isinstance(valor, dict) and valor.get("estado") == "espera" and not valor.get("espera_a"):
            errores.append(f"{ruta}: el estado «espera» necesita «espera_a» (a quién se espera)")
        if clave == "donde" and valor not in (None, "") and valor not in DONDE:
            errores.append(f"{ruta}: «donde» vale {', '.join(DONDE)} o vacío, no {valor!r}")

    textos = []
    for ruta, _, valor in recorrer(datos):
        if isinstance(valor, str):
            textos.append((ruta, valor))
    for ruta, texto in textos:
        if "{{" in texto:
            errores.append(f"quedó un «{{{{» sin completar en {ruta}")
        if texto.startswith("data:image/"):
            continue
        # El mensaje no repite el dato encontrado, para no copiarlo en logs.
        if CLAVES_SECRETAS.search(texto):
            errores.append(f"parece haber una clave o un token en {ruta}: sacalo")
        if not permitir_contacto:
            if MAIL.search(texto):
                errores.append(f"hay un mail en {ruta} (si es tuyo y va a propósito: --permitir-contacto)")
            elif tiene_telefono(texto):
                errores.append(f"hay un teléfono en {ruta} (si es tuyo y va a propósito: --permitir-contacto)")
    return errores


def avisos(datos, carpeta):
    """Cosas para revisar que no frenan el armado."""
    salida = []
    actualizado = datetime.date.fromisoformat(datos["actualizado"])
    fuentes = []
    for _, clave, valor in recorrer(datos):
        if clave == "fuente":
            fuentes += valor if isinstance(valor, list) else [valor]
    for f in sorted({str(f).split(" §")[0].strip() for f in fuentes if f}):
        ruta = carpeta / f
        if ruta.is_file():
            cambio = datetime.date.fromtimestamp(ruta.stat().st_mtime)
            if cambio > actualizado:
                salida.append(f"{f} cambió el {cambio}, después de «actualizado» ({actualizado}): revisá los datos")

    numeros = [("resumen.meta", bloque(datos, "resumen", "meta"), "llevamos"),
               ("plan.gasto", bloque(datos, "plan", "gasto"), "va")]
    for i, m in enumerate(bloque(datos, "plan", "decision", "metricas") or []):
        numeros.append((f"plan.decision.metricas[{i}]", m, "valor"))
    for ruta, b, clave in numeros:
        if isinstance(b, dict) and b.get(clave) not in (None, "") and not b.get("dato_al"):
            salida.append(f"{ruta}.{clave} no trae «dato_al»")
    return salida


def incrustar_imagenes(datos, carpeta):
    """Las imágenes que son archivos locales pasan a data:, para que el HTML viaje solo."""
    errores = []
    nodos = [v for _, _, v in recorrer(datos) if isinstance(v, dict)]
    for nodo in nodos:
        src = nodo.get("imagen")
        if not src or not isinstance(src, str) or re.match(r"(https:|data:image/)", src):
            continue
        ruta = (carpeta / src).resolve()
        if carpeta.resolve() not in ruta.parents or ruta.suffix.lower() not in IMAGENES or not ruta.is_file():
            errores.append(f"no puedo usar la imagen {src!r}: tiene que ser https o un archivo de imagen "
                           "dentro de la carpeta del JSON")
            continue
        contenido = base64.b64encode(ruta.read_bytes()).decode("ascii")
        nodo["imagen"] = f"data:{IMAGENES[ruta.suffix.lower()]};base64,{contenido}"
    return errores


def json_para_script(datos):
    """JSON que se puede meter dentro de <script> sin que un texto lo cierre."""
    texto = json.dumps(datos, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    for crudo, escapado in (("<", "\\u003c"), (">", "\\u003e"), ("&", "\\u0026"),
                            ("\u2028", "\\u2028"), ("\u2029", "\\u2029")):
        texto = texto.replace(crudo, escapado)
    return texto


def armar(datos, plantilla):
    patron = re.compile(r'(<script id="datos" type="application/json">)(.*?)(</script>)', re.S)
    if len(patron.findall(plantilla)) != 1:
        raise ValueError("la plantilla no tiene el bloque <script id=\"datos\">")
    titulo = html.escape(f"Piloto {datos['piloto']}")
    salida = re.sub(r"<title>.*?</title>", lambda m: f"<title>{titulo}</title>", plantilla, count=1, flags=re.S)
    return patron.sub(lambda m: m.group(1) + json_para_script(datos) + m.group(3), salida)


def main(argv=None):
    p = argparse.ArgumentParser(description="Arma el documento del piloto (HTML) desde su JSON.")
    p.add_argument("datos", type=Path, help="JSON del piloto")
    p.add_argument("-o", "--salida", type=Path, help="HTML a escribir (por defecto, junto al JSON)")
    p.add_argument("--plantilla", type=Path, default=PLANTILLA)
    p.add_argument("--permitir-contacto", action="store_true",
                   help="dejar pasar un mail o teléfono propio que va a propósito")
    args = p.parse_args(argv)

    try:
        datos = json.loads(args.datos.read_text(encoding="utf-8"))
        plantilla = args.plantilla.read_text(encoding="utf-8")
    except OSError as e:
        print(f"ERROR: no puedo leer {e.filename}: {e.strerror}", file=sys.stderr)
        return 1
    except ValueError as e:
        print(f"ERROR: {args.datos} no es un JSON válido: {e}", file=sys.stderr)
        return 1

    carpeta = args.datos.resolve().parent
    errores = validar(datos, args.permitir_contacto)
    if not errores:
        errores = incrustar_imagenes(datos, carpeta)
    if errores:
        print("No armé el documento:", file=sys.stderr)
        for e in errores:
            print(f"  - {e}", file=sys.stderr)
        return 1

    for a in avisos(datos, carpeta):
        print(f"AVISO: {a}", file=sys.stderr)
    salida = args.salida or args.datos.with_suffix(".html")
    if salida.resolve() == args.datos.resolve():
        print("ERROR: la salida pisaría el JSON", file=sys.stderr)
        return 1
    try:
        salida.write_text(armar(datos, plantilla), encoding="utf-8")
    except (OSError, ValueError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1
    print(f"Listo: {salida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
