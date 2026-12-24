#!/usr/bin/env python3
"""Opcional y pago: busca «{rubro} en {zona}» en Google Maps con un actor de Apify.

Agrega los lugares nuevos a lugares.jsonl y recuerda las búsquedas hechas.
El token se lee solo de la variable de entorno APIFY_TOKEN.

Uso:
    python3 buscar_en_mapas.py --datos CARPETA [--zonas "A;B"] [--tope-usd 0.5] [--seco]
"""

import argparse
import json
import os
import sys
import time
import urllib.parse
import urllib.request

import comun

API = "https://api.apify.com/v2"
LOTE = 40


def api(metodo, ruta, token, cuerpo=None, params=None):
    url = API + ruta + ("?" + urllib.parse.urlencode(params) if params else "")
    datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
    pedido = urllib.request.Request(url, data=datos, method=metodo, headers={
        "Authorization": "Bearer " + token, "Content-Type": "application/json"})
    with urllib.request.urlopen(pedido, timeout=120) as r:
        return json.loads(r.read().decode())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--datos", required=True)
    ap.add_argument("--zonas", default="", help="separadas por punto y coma; vacío = todas las de config")
    ap.add_argument("--tope-usd", type=float, default=0.5)
    ap.add_argument("--seco", action="store_true", help="muestra búsquedas y costo, no corre nada")
    a = ap.parse_args()

    datos = comun.carpeta(a.datos)
    cfg = comun.config(datos)
    m = cfg["mapas"]
    zonas = [z.strip() for z in a.zonas.split(";") if z.strip()] or cfg["zonas"]
    hechas_ruta = os.path.join(datos, "busquedas-hechas.txt")
    hechas = set()
    if os.path.exists(hechas_ruta):
        with open(hechas_ruta, encoding="utf-8") as f:
            hechas = {l.strip() for l in f}
    pendientes = [(f"{r} en {z}", z) for z in zonas for r in cfg["rubros"] if f"{r} en {z}" not in hechas]
    por_busqueda = m["resultados_por_busqueda"] * m["precio_por_lugar_usd"]
    costo = len(pendientes) * por_busqueda
    print(f"búsquedas pendientes: {len(pendientes)} · costo estimado: USD {costo:.2f} · tope: USD {a.tope_usd:.2f}")
    for q, _ in pendientes[:10]:
        print("  " + q)
    if a.seco or not pendientes:
        return
    if costo > a.tope_usd:
        sys.exit("FRENO: el costo estimado pasa el tope. Subí --tope-usd o achicá las zonas.")
    token = os.environ.get("APIFY_TOKEN")
    if not token:
        sys.exit("Falta la variable de entorno APIFY_TOKEN.")

    ruta = os.path.join(datos, "lugares.jsonl")
    vistos = {x.get("placeId") for x in comun.leer_jsonl(ruta)}
    autorizado = 0.0
    for i in range(0, len(pendientes), LOTE):
        lote = pendientes[i:i + LOTE]
        zona_de = dict(lote)
        tope = round(min(len(lote) * por_busqueda * 1.2 + 0.01, a.tope_usd - autorizado), 3)
        if tope <= 0:
            print("Se llegó al tope de gasto; quedan búsquedas sin correr.")
            break
        autorizado += tope
        run = api("POST", f"/acts/{m['actor']}/runs", token,
                  cuerpo={"query": [q for q, _ in lote], "num": m["resultados_por_busqueda"],
                          "gl": m["pais"], "hl": m["idioma"], "google_domain": m["dominio_google"]},
                  params={"maxTotalChargeUsd": tope})["data"]
        estado = run
        for _ in range(180):
            if estado["status"] in ("SUCCEEDED", "FAILED", "ABORTED", "TIMED-OUT"):
                break
            time.sleep(10)
            estado = api("GET", f"/actor-runs/{run['id']}", token)["data"]
        if estado["status"] != "SUCCEEDED":
            print(f"corrida {run['id']}: {estado['status']}. No marco esas búsquedas como hechas.")
            continue
        items, desde = [], 0
        while True:
            pagina = api("GET", f"/datasets/{estado['defaultDatasetId']}/items", token,
                         params={"clean": "true", "format": "json", "limit": 1000, "offset": desde})
            items += pagina
            if len(pagina) < 1000:
                break
            desde += 1000
        nuevos = 0
        with open(ruta, "a", encoding="utf-8") as f:
            for it in items:
                pid = it.get("placeId")
                if not pid or pid in vistos:
                    continue
                vistos.add(pid)
                f.write(json.dumps({
                    "placeId": pid, "nombre": it.get("title") or "", "categoria": it.get("categoryName") or "",
                    "zona": zona_de.get(it.get("query"), ""), "direccion": it.get("address") or "",
                    "telefono": it.get("phone") or "", "web": it.get("website") or "",
                    "mapa": it.get("googleMapsUrl") or "", "fecha": time.strftime("%Y-%m-%d"),
                }, ensure_ascii=False) + "\n")
                nuevos += 1
        with open(hechas_ruta, "a", encoding="utf-8") as f:
            f.writelines(q + "\n" for q, _ in lote)
        print(f"{len(items)} lugares · {nuevos} nuevos")


if __name__ == "__main__":
    main()
