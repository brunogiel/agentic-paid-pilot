#!/usr/bin/env python3
"""Pruebas de armar_documento.py. Correr: python3 scripts/test_armar_documento.py"""
import contextlib
import copy
import datetime
import io
import json
import os
import re
import tempfile
import unittest
from pathlib import Path

import armar_documento as ad

RAIZ = Path(__file__).resolve().parent.parent

BASE = {
    "piloto": "Prueba",
    "actualizado": "2027-03-01",
    "resumen": {"meta": {"cuanto": 10, "que": "clientes", "fecha": "2027-04-01"}},
}


def con(**cambios):
    datos = copy.deepcopy(BASE)
    datos.update(cambios)
    return datos


def errores(datos, **kw):
    return " | ".join(ad.validar(datos, **kw))


def incrustado(pagina):
    return json.loads(re.search(r'<script id="datos" type="application/json">(.*?)</script>', pagina, re.S).group(1))


class Validar(unittest.TestCase):
    def test_datos_minimos_pasan(self):
        self.assertEqual(ad.validar(BASE), [])

    def test_falta_meta_o_fecha(self):
        self.assertIn("meta", errores(con(resumen={})))
        self.assertIn("fecha", errores(con(resumen={"meta": {"cuanto": 1, "que": "charlas"}})))
        self.assertIn("meta", errores(con(resumen={"meta": {"cuanto": 0, "que": "charlas", "fecha": "2027-01-01"}})))

    def test_plantilla_vacia_no_pasa(self):
        datos = json.loads((RAIZ / "templates" / "documento-piloto.json").read_text(encoding="utf-8"))
        self.assertIn("meta", errores(datos))

    def test_estados(self):
        self.assertIn("estado desconocido", errores(con(contenido={"piezas": [{"estado": "casi"}]})))
        self.assertIn("espera_a", errores(con(contenido={"piezas": [{"estado": "espera"}]})))

    def test_placeholder(self):
        self.assertIn("sin completar", errores(con(bajada="{{NEGOCIO}}")))

    def test_contacto(self):
        mail = "alguien" + "@" + "example.com"
        for texto in (mail, "mailto:" + mail, "Llamar al 11 4000-0000", "+1 (555) 010-0199", "https://wa.me/15550100199"):
            self.assertTrue(errores(con(bajada=texto)), texto)
            self.assertEqual(errores(con(bajada=texto), permitir_contacto=True), "", texto)

    def test_numeros_que_no_son_telefonos(self):
        for texto in ("del 2027-03-01 al 2027-04-01", "1.300 a 2.400 búsquedas", "USD 15000000",
                      "$ 12.500.000", "temporada 2026-2027", "https://example.com/nota/123456789"):
            self.assertEqual(errores(con(bajada=texto)), "", texto)

    def test_token(self):
        falso = "sk-" + "a1" * 12
        salida = errores(con(bajada=falso), permitir_contacto=True)
        self.assertIn("token", salida)
        self.assertNotIn(falso, salida)

    def test_maximo_tres_pedidos(self):
        datos = con()
        datos["resumen"]["necesito"] = [{"que": "x"}] * 4
        self.assertIn("máximo es 3", errores(datos))


class Armar(unittest.TestCase):
    def setUp(self):
        self.plantilla = ad.PLANTILLA.read_text(encoding="utf-8")

    def test_un_texto_no_cierra_el_script(self):
        texto = "</script><script>alert(1)</script> & <!-- \u2028"
        pagina = ad.armar(con(bajada=texto, piloto="A </title> B"), self.plantilla)
        self.assertEqual(incrustado(pagina)["bajada"], texto)
        self.assertEqual(pagina.count("</script>"), self.plantilla.count("</script>"))
        self.assertEqual(pagina.count("</title>"), 1)

    def test_la_plantilla_no_trae_llaves_dobles(self):
        self.assertNotIn("{{", self.plantilla)

    def test_la_plantilla_no_carga_nada_de_afuera(self):
        self.assertIsNone(re.search(r"<(script|link|img|iframe)[^>]+(src|href)=|@import|url\(", self.plantilla))
        self.assertNotIn("innerHTML", self.plantilla)

    def test_el_ejemplo_esta_al_dia(self):
        datos = json.loads((RAIZ / "ejemplo" / "documento-piloto.json").read_text(encoding="utf-8"))
        self.assertEqual(ad.validar(datos), [])
        self.assertEqual((RAIZ / "ejemplo" / "documento-piloto.html").read_text(encoding="utf-8"),
                         ad.armar(datos, self.plantilla),
                         "volvé a generar: python3 scripts/armar_documento.py ejemplo/documento-piloto.json")


class Comando(unittest.TestCase):
    def correr(self, datos, preparar=None):
        with tempfile.TemporaryDirectory() as d:
            carpeta = Path(d)
            (carpeta / "p.json").write_text(json.dumps(datos), encoding="utf-8")
            if preparar:
                preparar(carpeta)
            salida, error = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(salida), contextlib.redirect_stderr(error):
                codigo = ad.main([str(carpeta / "p.json")])
            pagina = (carpeta / "p.html").read_text(encoding="utf-8") if (carpeta / "p.html").exists() else None
            return codigo, error.getvalue(), pagina

    def test_con_error_no_escribe(self):
        codigo, error, pagina = self.correr(con(resumen={}))
        self.assertEqual((codigo, pagina), (1, None))
        self.assertIn("No armé", error)

    def test_avisa_fuente_mas_nueva_y_numero_sin_fecha(self):
        datos = con()
        datos["resumen"]["fuente"] = ["0.plan.md § Etapas"]
        datos["resumen"]["meta"]["llevamos"] = 2

        def preparar(carpeta):
            md = carpeta / "0.plan.md"
            md.write_text("x", encoding="utf-8")
            despues = datetime.datetime(2027, 3, 5, 12).timestamp()
            os.utime(md, (despues, despues))

        codigo, error, pagina = self.correr(datos, preparar)
        self.assertEqual(codigo, 0)
        self.assertIn("0.plan.md cambió", error)
        self.assertIn("dato_al", error)
        self.assertIsNotNone(pagina)

    def test_imagen_local_queda_adentro(self):
        datos = con(contenido={"piezas": [{"imagen": "aviso.png", "estado": "hecho"}]})
        codigo, _, pagina = self.correr(datos, lambda c: (c / "aviso.png").write_bytes(b"\x89PNG\r\n"))
        self.assertEqual(codigo, 0)
        self.assertTrue(incrustado(pagina)["contenido"]["piezas"][0]["imagen"].startswith("data:image/png;base64,"))

    def test_imagen_fuera_de_la_carpeta(self):
        codigo, error, _ = self.correr(con(contenido={"piezas": [{"imagen": "../x.png", "estado": "hecho"}]}))
        self.assertEqual(codigo, 1)
        self.assertIn("imagen", error)


if __name__ == "__main__":
    unittest.main()
