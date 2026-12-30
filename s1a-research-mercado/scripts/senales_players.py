#!/usr/bin/env python3
"""Lee la portada y la página de precios de cada competidor y anota señales con su frase.

Entrada: JSON con una lista de {"nombre": "...", "links": ["https://..."]}.
Salida: un JSON con todo y una tabla en markdown por pantalla.

Una señal vacía quiere decir «no visto en esas páginas», nunca «no tiene».
Tener el código de medición no prueba que hoy paguen avisos: es una pista para mirar.

Uso:
    python3 senales_players.py competidores.json --salida senales.json
"""

import argparse
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin, urlparse

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..",
                                "componentes", "base-de-prospectos", "scripts"))
import comun  # noqa: E402
from sacar_mails import HREF_RE, bajar  # noqa: E402

CODIGO = {
    "mide_avisos_meta": r"connect\.facebook\.net/[^\"']*fbevents\.js|fbq\s*\(\s*['\"]init['\"]",
    "mide_avisos_google": r"googleadservices\.com|gtag/js\?id=AW-|['\"]AW-\d{6,}",
}
TEXTO = {
    "precio": r"(?:USD|US\$|U\$S|\$)\s?(?!0\b)\d[\d.,]*(?![\d.,]|\s*(?:mil\b|mill[oó]n))",
    "casos": r"casos? de [eé]xito|testimonios",
    "prueba_gratis": r"(?:prueba|demo|empez[aá]r?|auditor[ií]a|registrate|crear cuenta)\s+gratis|semana de prueba|free trial|\d+-day trial",
    "busca_gente": r"trabaj[aá] con nosotros|sumate al equipo|b[uú]squedas? abiertas?|we.?re hiring",
}
PRECIOS = re.compile(r"preci|plan(?:es)?\b|pricing|tarifa", re.I)


def leer(player):
    r = {"nombre": player["nombre"], "paginas": [], "senales": [], "error": None}
    links = [l for l in player.get("links", []) if urlparse(l).scheme in ("http", "https")]
    if not links:
        r["error"] = "sin link"
        return r
    u = urlparse(links[0])
    portada = f"{u.scheme}://{u.netloc}/"
    propios = [l for l in links if comun.host(l) == comun.host(portada)]
    cola, vistas = [portada] + [l for l in propios if PRECIOS.search(urlparse(l).path)][:1], set()
    while cola and len(vistas) < 3:
        url = cola.pop(0)
        if url.rstrip("/") in vistas:
            continue
        vistas.add(url.rstrip("/"))
        try:
            crudo, final = bajar(url)
        except Exception as e:
            r["error"] = r["error"] or f"{url}: {type(e).__name__}"
            continue
        r["paginas"].append(final)
        if url == portada and not cola:
            for href in HREF_RE.findall(crudo):
                d = urljoin(final, href)
                if comun.host(d) == comun.host(final) and PRECIOS.search(urlparse(d).path):
                    cola.append(d)
                    break
        ya = {s["senal"] for s in r["senales"]}
        for nombre, patron in CODIGO.items():
            m = re.search(patron, crudo, re.I)
            if m and nombre not in ya:
                r["senales"].append({"senal": nombre, "frase": "código: " + m.group(0)[:80], "url": final})
        r["senales"] += comun.senales_de(crudo, {k: v for k, v in TEXTO.items() if k not in ya}, final, margen=35)
    return r


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("entrada")
    ap.add_argument("--salida", required=True)
    a = ap.parse_args()
    with open(a.entrada, encoding="utf-8") as f:
        players = json.load(f)
    with ThreadPoolExecutor(8) as ex:
        filas = list(ex.map(leer, players))
    with open(a.salida, "w", encoding="utf-8") as f:
        json.dump(filas, f, ensure_ascii=False, indent=1)
    nombres = list(CODIGO) + list(TEXTO)
    print("| Quién | " + " | ".join(n.replace("_", " ") for n in nombres) + " |")
    print("|---" * (len(nombres) + 1) + "|")
    for r in filas:
        s = {x["senal"]: x for x in r["senales"]}
        celdas = [f"[sí]({s[n]['url']})" if n in s else ("sin leer" if not r["paginas"] else "no visto") for n in nombres]
        print(f"| {r['nombre']} | " + " | ".join(celdas) + " |")


if __name__ == "__main__":
    main()
