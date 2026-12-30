#!/usr/bin/env python3
"""Toma filas al azar de base-con-mail.csv y confirma que el mail está en la página de origen.

Uso:
    python3 verificar_base.py --datos CARPETA [--n 20] [--semilla 1]
    python3 verificar_base.py --datos CARPETA --senales     (las primeras 15 frases, para leerlas)
"""

import argparse
import csv
import os
import random
import sys
import time

import comun
from sacar_mails import bajar, mails_de


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--datos", required=True)
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--semilla", type=int, default=None)
    ap.add_argument("--senales", action="store_true", help="muestra las frases de las señales; las juzga una persona")
    a = ap.parse_args()
    datos = comun.carpeta(a.datos)
    ruta = os.path.join(datos, "base-con-mail.csv")
    if not os.path.exists(ruta):
        sys.exit("Falta base-con-mail.csv: corré armar_base.py primero.")
    with open(ruta, newline="", encoding="utf-8") as f:
        filas = list(csv.DictReader(f))
    if a.senales:
        con = [r for r in filas if r.get("senal")]
        print(f"filas con señal: {len(con)} de {len(filas)}")
        for r in con[:15]:
            print(f"{r['senal']} | {r['nombre'][:40]} | «{r['frase_senal']}» | {r['fuente_senal']}")
        return
    muestra = random.Random(a.semilla).sample(filas, min(a.n, len(filas)))
    bien = 0
    for r in muestra:
        try:
            texto, _ = bajar(r["fuente_email"])
            marca = "OK" if r["email"] in mails_de(texto) else "NO"
        except Exception as e:
            marca = "ERR " + type(e).__name__
        bien += marca == "OK"
        print(f"{marca:4} {r['ref']} | {r['nombre'][:40]:40} | {r['categoria'][:20]:20} | {r['email']}")
        time.sleep(1)
    print(f"mail en la fuente: {bien}/{len(muestra)}")
    sys.exit(0 if bien == len(muestra) else 1)


if __name__ == "__main__":
    main()
