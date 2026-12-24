#!/usr/bin/env python3
"""Pocos mails por día. NO manda nada: decide a quién toca hoy, arma el texto y anota.

  tanda.py --datos CARPETA estado               enviados, respuestas, bajas, rebotes y cuántos quedan
  tanda.py --datos CARPETA proximos             a quién escribirle hoy
  tanda.py --datos CARPETA texto REF            el mail armado (REF «prueba»: para mandártelo a vos)
  tanda.py --datos CARPETA enviado REF          anotalo recién cuando figura como enviado
  tanda.py --datos CARPETA marcar REF baja|respuesta|rebote

Lee tanda.config.json y la base de la carpeta de datos. Anota en envios.jsonl.
"""

import argparse
import csv
import json
import os
import re
import shutil
import sys
import tempfile
from datetime import datetime

DIAS = ["lun", "mar", "mie", "jue", "vie", "sab", "dom"]


class Tanda:
    def __init__(self, datos, ruta_config=None):
        self.datos = os.path.realpath(os.path.expanduser(datos))
        ruta_config = ruta_config or os.path.join(self.datos, "tanda.config.json")
        if not os.path.exists(ruta_config):
            sys.exit(f"Falta {ruta_config}. Copiá tanda.config.example.json ahí y editalo.")
        with open(ruta_config, encoding="utf-8") as f:
            self.cfg = json.load(f)
        try:
            from zoneinfo import ZoneInfo
            self.ahora = datetime.now(ZoneInfo(self.cfg["zona_horaria"]))
        except Exception as e:
            sys.exit(f"FRENO: no puedo usar la zona horaria {self.cfg.get('zona_horaria')!r} ({type(e).__name__})")
        base = os.path.join(self.datos, self.cfg["base"])
        if not os.path.exists(base):
            sys.exit(f"Falta la base: {base}")
        with open(base, newline="", encoding="utf-8-sig") as f:
            self.base = [r for r in csv.DictReader(f) if r.get("ref") and r.get("email")]
        for r in self.base:
            r["email"] = r["email"].strip().lower()
        self.ruta = os.path.join(self.datos, "envios.jsonl")
        self.envios = []
        if os.path.exists(self.ruta):
            with open(self.ruta, encoding="utf-8") as f:
                self.envios = [json.loads(l) for l in f if l.strip()]

    def guardar(self):
        """Escritura atómica, con copia de la versión anterior."""
        fd, temporal = tempfile.mkstemp(dir=self.datos)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.writelines(json.dumps(x, ensure_ascii=False) + "\n" for x in self.envios)
        if os.path.exists(self.ruta):
            shutil.copy2(self.ruta, self.ruta + ".bak")
        os.replace(temporal, self.ruta)

    def persona(self, ref):
        for r in self.base:
            if r["ref"] == ref:
                return r
        for x in self.envios:  # la base se pudo regenerar
            if x["ref"] == ref:
                return {"ref": ref, "email": x["email"], "nombre": x.get("nombre", "")}
        sys.exit(f"FRENO: el código {ref} no existe")

    def historia(self, r):
        """Lo anotado para este código o para esta dirección."""
        return [x for x in self.envios if x["ref"] == r["ref"] or x["email"] == r["email"]]

    def anotacion(self, r):
        for x in self.envios:
            if x["ref"] == r["ref"] and x["email"] == r["email"]:
                return x
        x = {"ref": r["ref"], "email": r["email"], "nombre": r.get("nombre", "")}
        self.envios.append(x)
        return x

    def cola(self):
        vistos, cola = set(), []
        for r in self.base:
            if r["email"] in vistos:
                continue
            vistos.add(r["email"])
            if not any(x.get(k) for x in self.historia(r) for k in ("enviado", "baja", "rebote", "respuesta")):
                cola.append(r)
        return cola

    def hoy(self):
        dia = self.ahora.strftime("%Y-%m-%d")
        return [x for x in self.envios if (x.get("enviado") or "").startswith(dia)]

    def freno(self):
        """Motivo para no mandar ahora, o None."""
        c = self.cfg
        if DIAS[self.ahora.weekday()] not in c["dias"]:
            return "NADA: hoy no es día de envío"
        if not c["hora_desde"] <= self.ahora.hour < c["hora_hasta"]:
            return f"NADA: fuera del horario de {c['hora_desde']} a {c['hora_hasta']} h"
        f = c["freno_rebotes"]
        enviados = sorted((x for x in self.envios if x.get("enviado")),
                          key=lambda x: datetime.fromisoformat(x["enviado"]))
        rebotes = sum(1 for x in enviados[-f["en_ultimos"]:] if x.get("rebote"))
        if rebotes >= f["cuantos"]:
            return (f"FRENO: {rebotes} rebotes en los últimos {f['en_ultimos']}. "
                    "Revisá la lista y el dominio antes de seguir.")
        if len(self.hoy()) >= c["tope_diario"]:
            return f"NADA: ya salieron los {c['tope_diario']} de hoy"
        return None

    def variante(self, anotacion):
        """Reparte parejo y deja fija la elegida."""
        ids = [v["id"] for v in self.cfg["variantes"]]
        if anotacion.get("variante") not in ids:
            # una reserva que se dio de baja antes de enviarse no cuenta
            usos = [sum(1 for x in self.envios
                        if x.get("variante") == i and (x.get("enviado") or not x.get("baja")))
                    for i in ids]
            anotacion["variante"] = ids[usos.index(min(usos))]
        return next(v for v in self.cfg["variantes"] if v["id"] == anotacion["variante"])

    def armar(self, r, variante, ref=None):
        ref = ref or r["ref"]
        plantilla = self.cfg.get("link", "")
        baja = self.cfg.get("linea_baja", "").strip()
        link = plantilla.replace("{ref}", ref)
        dominio = re.sub(r"^https?://", "", link).split("/")[0].split("?")[0]
        if "{ref}" not in plantilla or not re.match(r"https?://", plantilla) or dominio.endswith(".example"):
            sys.exit("FRENO: falta tu link propio en la config (con https:// y {ref})")
        if not baja:
            sys.exit("FRENO: falta la línea de baja en la config")
        valores = {"nombre": r.get("nombre", ""), "zona": r.get("zona", ""),
                   "categoria": r.get("categoria", ""), "ref": ref, "link": link, "linea_baja": baja}

        def completar(texto):
            for k, v in valores.items():
                if "{" + k + "}" in texto:
                    if not v:
                        sys.exit(f"FRENO {ref}: la plantilla usa {{{k}}} y está vacío")
                    texto = texto.replace("{" + k + "}", v)
            return texto

        asunto, cuerpo = completar(variante["asunto"]), completar(variante["cuerpo"])
        if link not in cuerpo:
            sys.exit(f"FRENO {ref}: el mail no lleva el link propio")
        if baja not in cuerpo:
            sys.exit(f"FRENO {ref}: el mail no lleva la línea de baja")
        if re.search(r"[{}]", asunto + cuerpo):
            sys.exit(f"FRENO {ref}: quedan llaves sin completar")
        return asunto, cuerpo

    def revisar(self, r):
        h = self.historia(r)
        for clave, motivo in (("baja", "pidió la baja"), ("enviado", "ya se le escribió"),
                              ("rebote", "el mail rebotó"), ("respuesta", "ya contestó")):
            if any(x.get(clave) for x in h):
                sys.exit(f"FRENO {r['ref']}: {motivo}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--datos", required=True)
    ap.add_argument("--config")
    ap.add_argument("orden", choices=["estado", "proximos", "texto", "enviado", "marcar"])
    ap.add_argument("ref", nargs="?")
    ap.add_argument("marca", nargs="?", choices=["baja", "respuesta", "rebote"])
    a = ap.parse_args()
    t = Tanda(a.datos, a.config)
    if a.orden in ("texto", "enviado", "marcar") and not a.ref:
        sys.exit("Falta el código (REF)")

    if a.orden == "estado":
        con = lambda k: [x["ref"] for x in t.envios if x.get(k)]
        por_variante = {v["id"]: sum(1 for x in t.envios if x.get("enviado") and x.get("variante") == v["id"])
                        for v in t.cfg["variantes"]}
        print(json.dumps({"base": len(t.base), "enviados": len(con("enviado")), "hoy": len(t.hoy()),
                          "por_variante": por_variante, "respuestas": con("respuesta"), "bajas": con("baja"),
                          "rebotes": con("rebote"), "quedan": len(t.cola()), "freno": t.freno()},
                         ensure_ascii=False, indent=1))

    elif a.orden == "proximos":
        motivo = t.freno()
        if motivo:
            return print(motivo)
        cola = t.cola()[:t.cfg["tope_diario"] - len(t.hoy())]
        if not cola:
            return print("NADA: se terminó la lista")
        filas = []
        for r in cola:
            v = t.variante(t.anotacion(r))
            asunto, _ = t.armar(r, v)
            filas.append({"ref": r["ref"], "variante": v["id"], "para": r["email"], "asunto": asunto})
        t.guardar()
        for f in filas:
            print(json.dumps(f, ensure_ascii=False))

    elif a.orden == "texto" and a.ref == "prueba":
        cola = t.cola()
        if not cola:
            sys.exit("NADA: se terminó la lista")
        for v in t.cfg["variantes"]:
            asunto, cuerpo = t.armar(cola[0], v, ref="prueba")
            print(f"Para: TU PROPIA CASILLA (variante {v['id']})\nAsunto: {asunto}\n\n{cuerpo}\n")

    elif a.orden == "texto":
        r = t.persona(a.ref)
        t.revisar(r)
        motivo = t.freno()
        if motivo:
            sys.exit(motivo)
        asunto, cuerpo = t.armar(r, t.variante(t.anotacion(r)))
        t.guardar()
        print(f"Para: {r['email']}\nAsunto: {asunto}\n\n{cuerpo}")

    elif a.orden == "enviado":
        if a.ref == "prueba":
            return print("prueba: no se anota")
        r = t.persona(a.ref)
        t.revisar(r)
        x = t.anotacion(r)
        t.variante(x)
        x["enviado"] = t.ahora.isoformat(timespec="seconds")
        t.guardar()
        print(f"anotado {a.ref} {x['enviado']}")
        if len(t.hoy()) > t.cfg["tope_diario"]:
            print(f"OJO: hoy van {len(t.hoy())}, el tope es {t.cfg['tope_diario']}")

    else:
        if not a.marca:
            sys.exit("Falta qué marcar: baja, respuesta o rebote")
        x = t.anotacion(t.persona(a.ref))
        x[a.marca] = t.ahora.strftime("%Y-%m-%d")
        t.guardar()
        print(f"anotado {a.ref} {a.marca}")


if __name__ == "__main__":
    main()
