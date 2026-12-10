#!/usr/bin/env python3
"""Genera un CAC-Tracker en blanco con formulas vivas.

Uso: python3 generar-cac-tracker.py <ruta-salida.xlsx> [NOMBRE_NEGOCIO]

Estructura:
  LEEME      - como se usa
  ESTIMADOS  - inputs + tasas por escenario + funnel + costos + LTV/CAC + lectura
  TRACKER    - seguimiento diario real, 30 dias, 4 campanias
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

# ---------------------------------------------------------------------------
# Por que hace falta el paso de recalculo
#
# openpyxl escribe la formula pero NO el valor cacheado, y no tipa la celda.
# Una celda cuya formula devuelve TEXTO queda serializada asi:
#     <c r="C62" s="29"><f>IF(...,"PASA","NO PASA")</f><v></v></c>
# sin t="str" y con <v> vacio. Excel lee la celda como numerica, ve que la
# formula da texto, y pide REPARAR el archivo. LibreOffice recalcula al abrir
# y lo tolera, asi que el bug no aparece si solo se prueba ahi.
#
# Pasarlo por LibreOffice headless reescribe cada formula con su tipo correcto
# y con el valor cacheado adentro. De paso arregla que las vistas previas
# (Gmail, Quick Look, Drive) muestren numeros en vez de celdas vacias.
# ---------------------------------------------------------------------------


def recalcular(path):
    """Pasa el xlsx por LibreOffice para que quede con tipos y valores cacheados.

    Devuelve True si recalculo, False si no habia LibreOffice.
    """
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        return False
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(
            [soffice, "--headless", "--convert-to", "xlsx", "--outdir", tmp, path],
            check=True, capture_output=True, timeout=180,
        )
        salida = os.path.join(tmp, os.path.basename(path))
        if not os.path.exists(salida):
            raise RuntimeError("LibreOffice no genero el archivo recalculado")
        shutil.copyfile(salida, path)
    return True


CELDA = re.compile(rb'<c\b[^>]*>.*?</c>|<c\b[^>]*/>', re.S)


def validar(path):
    """Falla si alguna celda con formula quedaria rota para Excel.

    Invariante: toda celda con <f> tiene que traer un <v> con contenido. Si el
    valor no es numerico, la celda ademas tiene que declarar t="str".
    """
    problemas = []
    with zipfile.ZipFile(path) as z:
        hojas = [n for n in z.namelist() if n.startswith("xl/worksheets/sheet")]
        for hoja in hojas:
            for m in CELDA.finditer(z.read(hoja)):
                celda = m.group(0)
                if b"<f" not in celda:
                    continue
                ref = re.search(rb'r="([A-Z]+\d+)"', celda)
                ref = ref.group(1).decode() if ref else "?"
                v = re.search(rb"<v[^>]*>(.*?)</v>", celda, re.S)
                if not v or not v.group(1).strip():
                    problemas.append(f"{hoja} {ref}: formula sin valor cacheado")
                    continue
                valor = v.group(1).decode(errors="replace").strip()
                try:
                    float(valor)
                except ValueError:
                    if b't="str"' not in celda:
                        problemas.append(
                            f'{hoja} {ref}: formula devuelve texto ({valor[:30]!r}) sin t="str"'
                        )
    if problemas:
        raise SystemExit(
            "VALIDACION FALLIDA — Excel pediria reparar el archivo:\n  "
            + "\n  ".join(problemas)
        )

NEGOCIO = sys.argv[2] if len(sys.argv) > 2 else "{NEGOCIO}"
OUT = sys.argv[1]

AZUL = Font(color="1F4E79", bold=True)          # inputs editables
NEGRO = Font(color="000000")                     # formulas
TITULO = Font(size=14, bold=True, color="FFFFFF")
SECCION = Font(size=11, bold=True, color="FFFFFF")
HEAD = Font(size=10, bold=True, color="FFFFFF")
NOTA = Font(size=9, italic=True, color="595959")
FILL_TIT = PatternFill("solid", fgColor="1F4E79")
FILL_SEC = PatternFill("solid", fgColor="2E75B6")
FILL_HEAD = PatternFill("solid", fgColor="595959")
FILL_IN = PatternFill("solid", fgColor="DDEBF7")
FILL_OUT = PatternFill("solid", fgColor="FFF2CC")
THIN = Border(*[Side(style="thin", color="BFBFBF")] * 4)
PCT = "0.0%"
USD = '"$"#,##0.00'
NUM = "#,##0.0"

wb = Workbook()

# ---------------------------------------------------------------- LEEME
ws = wb.active
ws.title = "LEEME"
ws.column_dimensions["A"].width = 3
ws.column_dimensions["B"].width = 110
ws["B1"] = f"CAC & FUNNEL TRACKER — {NEGOCIO}"
ws["B1"].font = Font(size=14, bold=True, color="1F4E79")
leeme = [
    "",
    "QUE ES",
    "Un modelo de dos partes. ESTIMADOS dice cuanto DEBERIA salir un cliente antes de gastar un peso.",
    "TRACKER dice cuanto esta saliendo de verdad, dia por dia. La gracia es comparar los dos.",
    "",
    "COMO SE USA",
    "1. Llenar los INPUTS de ESTIMADOS (celdas en azul). Todo lo demas se recalcula solo.",
    "2. Cargar las tasas de conversion por escenario en TABLA 1. Cada tasa necesita fuente.",
    "   Si no hay benchmark del rubro, poner el del rubro mas cercano y escribir 'estimacion interna'.",
    "3. Leer el bloque LECTURA DEL MODELO: CPL objetivo, CAC maximo y breakeven salen solos.",
    "4. Si LTV/CAC realista da menos de 1, el piloto no cierra. Cambiar ticket, canal o geo. O no hacerlo.",
    "5. Ya en campania, cargar TRACKER todos los dias y comparar la columna REAL contra el escenario realista.",
    "",
    "LAS TRES REGLAS QUE HACEN QUE SIRVA",
    "· Azul es input, negro es formula. Si pisas una formula con un numero pegado, el modelo deja de ser modelo.",
    "· Cada tasa lleva fuente. Un numero sin fuente es una opinion con formato de dato.",
    "· Los subtotales compuestos son el detector de mentiras. Una cadena de tasas optimistas etapa por",
    "  etapa da un absurdo al multiplicarse. Anclar el compuesto contra un benchmark de punta a punta.",
    "",
    "LOS CUATRO ESCENARIOS",
    "Pesimista = piso creible. Benchmark = la mediana publicada del rubro. Realista = lo que esperas de",
    "verdad. Optimista = techo creible. El gate se decide con el REALISTA, no con el optimista.",
    "",
    "QUE MIRAR PRIMERO SI EL PILOTO VIENE FLOJO",
    "La etapa mas sensible es la que mas mueve el CAC cuando la tocas un punto. Cambiar una tasa a la vez",
    "en TABLA 1 y mirar como se mueve el CAC: la que mas lo mueve es donde hay que trabajar.",
]
r = 2
for linea in leeme:
    ws.cell(row=r, column=2, value=linea)
    if linea and linea.isupper():
        ws.cell(row=r, column=2).font = Font(bold=True, color="2E75B6")
    ws.cell(row=r, column=2).alignment = Alignment(wrap_text=False, vertical="top")
    r += 1

# ------------------------------------------------------------ ESTIMADOS
es = wb.create_sheet("ESTIMADOS")
es.column_dimensions["A"].width = 4
es.column_dimensions["B"].width = 38
for c in "CDEFG":
    es.column_dimensions[c].width = 15
es.column_dimensions["H"].width = 60
es.column_dimensions["I"].width = 34

def seccion(ws, row, texto):
    ws.cell(row=row, column=2, value=texto).font = SECCION
    for col in range(2, 10):
        ws.cell(row=row, column=col).fill = FILL_SEC

def encabezado(ws, row, valores, ancho=9):
    for i, v in enumerate(valores):
        cel = ws.cell(row=row, column=2 + i, value=v)
        cel.font = HEAD
        cel.fill = FILL_HEAD
        cel.alignment = Alignment(horizontal="center", wrap_text=True)

es["B1"] = f"ESTIMACIONES DEL FUNNEL — {NEGOCIO}"
es["B1"].font = TITULO
for col in range(2, 10):
    es.cell(row=1, column=col).fill = FILL_TIT
es["B2"] = ("Azul = inputs editables · Negro = formulas · Completar antes de gastar. "
            "El gate de la etapa se decide con la columna REALISTA.")
es["B2"].font = NOTA

R_IN = 4
seccion(es, R_IN, "▸  INPUTS   (editar solo lo azul: mueve todo el modelo)")
inputs = [
    ("Spend del piloto ($)", None, "Presupuesto total que vas a gastar en el periodo"),
    ("CPC blended ($)", None, "Del keyword research real, no del benchmark generico"),
    ("Ticket promedio del cliente ($/mes)", None, "Lo que paga el cliente final por mes"),
    ("Retencion esperada (meses)", None, "Cuantos meses se queda, en promedio"),
    ("Meses de revenue que capturas vos", None, "1 si cobras un finder's fee de 1 mes; = retencion si es tuyo todo"),
]
r = R_IN + 1
for nombre, val, ayuda in inputs:
    es.cell(row=r, column=2, value=nombre).font = Font(bold=True)
    c = es.cell(row=r, column=3, value=val)
    c.font, c.fill, c.border = AZUL, FILL_IN, THIN
    es.cell(row=r, column=4, value=ayuda).font = NOTA
    r += 1
R_SPEND, R_CPC, R_TICKET, R_RET, R_MESES = R_IN + 1, R_IN + 2, R_IN + 3, R_IN + 4, R_IN + 5
es.cell(row=R_CPC, column=3).number_format = USD
es.cell(row=R_TICKET, column=3).number_format = USD
es.cell(row=R_SPEND, column=3).number_format = USD

R_LTV = r
es.cell(row=R_LTV, column=2, value="LTV del cliente ($)").font = Font(bold=True)
es.cell(row=R_LTV, column=3, value=f"=C{R_TICKET}*C{R_RET}").number_format = USD
es.cell(row=R_LTV, column=4, value="Lo que vale el cliente para quien lo recibe").font = NOTA
R_REV = r + 1
es.cell(row=R_REV, column=2, value="Revenue por cliente (vos) ($)").font = Font(bold=True)
es.cell(row=R_REV, column=3, value=f"=C{R_TICKET}*C{R_MESES}").number_format = USD
es.cell(row=R_REV, column=4, value="Lo que te queda a vos por cada cliente que entra").font = NOTA

# --- TABLA 1
R_T1 = R_REV + 2
seccion(es, R_T1, "▸  TABLA 1 — TASAS DE CONVERSION POR ESCENARIO   (editar las tasas en azul)")
R_H1 = R_T1 + 1
encabezado(es, R_H1, ["Etapa", "Pesimista", "Benchmark", "Realista", "Optimista",
                      "REAL", "Benchmark de mercado (referencia)", "Fuente"])
es.cell(row=R_H1, column=1, value="#").font = HEAD
es.cell(row=R_H1, column=1).fill = FILL_HEAD

etapas = [
    ("1", "Impresion → Click (CTR)",
     "CTR search por rubro: 2-8% segun vertical y posicion. Bottom-of-page ajusta a la baja", "WordStream / LocaliQ (anual)"),
    ("2", "Click → Ve la landing (no bounce)",
     "Bounce rate paid search ~50% mediana; hasta 80% engagement en LPs muy especificas", "Unbounce Conversion Benchmark"),
    ("3", "Ve landing → Click en el CTA",
     "CTR del CTA primario en LP paid: 20-50%. Trafico frio = piso del rango", "Unbounce CBR / HubSpot LP"),
    ("4", "Click CTA → Conversion completa",
     "Completion de form/calendario: 25-50% segun largo del form y slots disponibles", "Calendly / benchmarks de form"),
]
r = R_H1 + 1
R_E1 = r
for num, etapa, bench, fuente in etapas:
    es.cell(row=r, column=1, value=num)
    es.cell(row=r, column=2, value=etapa)
    for col in range(3, 8):
        c = es.cell(row=r, column=col)
        c.number_format, c.border = PCT, THIN
        if col < 7:
            c.font, c.fill = AZUL, FILL_IN
    es.cell(row=r, column=8, value=bench).font = NOTA
    es.cell(row=r, column=8).alignment = Alignment(wrap_text=True, vertical="top")
    es.cell(row=r, column=9, value=fuente).font = NOTA
    r += 1
R_E4 = r - 1

R_SUB1 = r
es.cell(row=R_SUB1, column=1, value="–")
es.cell(row=R_SUB1, column=2, value="Subtotal calculado: Click → Conversion").font = Font(bold=True, italic=True)
for i, col in enumerate("CDEF"):
    es[f"{col}{R_SUB1}"] = f"={col}{R_E1+1}*{col}{R_E1+2}*{col}{R_E1+3}"
    es[f"{col}{R_SUB1}"].number_format = PCT
    es[f"{col}{R_SUB1}"].fill = FILL_OUT
es.cell(row=R_SUB1, column=8,
        value="Ancla contra el benchmark de punta a punta del rubro, no contra la suma de las etapas").font = NOTA
r += 1

etapas2 = [
    ("5", "Conversion → Pasa el prefiltro",
     "Sin benchmark publico. Depende de que tan duro filtres (industria, facturacion, spam)", "Estimacion interna — validar"),
    ("6", "Pasa prefiltro → Asiste a la call 1",
     "Show-up: 67% outbound / 75-88% con recordatorio mail+SMS / 93% inbound", "Calendly / Chili Piper"),
    ("7", "Call 1 → Agenda la call 2",
     "Discovery → next meeting en servicios B2B SMB: 40-70% segun calidad del discovery", "Gradient Works / Bridge Group"),
    ("8", "Call 2 agendada → Asiste a la call 2",
     "Show-up de 2da reunion mayor que la 1ra por sunk cost: 75-95%", "Chili Piper / RevenueHero"),
    ("9", "Call 2 → Cliente cerrado",
     "Cierre post 2 calls en servicios SMB: 25-45%. Referidos calientes 40-70%", "Belkins / HubSpot"),
]
R_E5 = r
for num, etapa, bench, fuente in etapas2:
    es.cell(row=r, column=1, value=num)
    es.cell(row=r, column=2, value=etapa)
    for col in range(3, 8):
        c = es.cell(row=r, column=col)
        c.number_format, c.border = PCT, THIN
        if col < 7:
            c.font, c.fill = AZUL, FILL_IN
    es.cell(row=r, column=8, value=bench).font = NOTA
    es.cell(row=r, column=8).alignment = Alignment(wrap_text=True, vertical="top")
    es.cell(row=r, column=9, value=fuente).font = NOTA
    r += 1
R_PREF, R_SHOW1, R_AG2, R_SHOW2, R_CIERRE = R_E5, R_E5+1, R_E5+2, R_E5+3, R_E5+4

R_SUB2 = r
es.cell(row=R_SUB2, column=1, value="–")
es.cell(row=R_SUB2, column=2, value="Subtotal calculado: Call 1 atendida → Cierre").font = Font(bold=True, italic=True)
for col in "CDEF":
    es[f"{col}{R_SUB2}"] = f"={col}{R_AG2}*{col}{R_SHOW2}*{col}{R_CIERRE}"
    es[f"{col}{R_SUB2}"].number_format = PCT
    es[f"{col}{R_SUB2}"].fill = FILL_OUT
es.cell(row=R_SUB2, column=8,
        value="1,7% outbound puro / ~7% promedio agencia / 14% inbound son las anclas tipicas").font = NOTA
r += 2

# --- TABLA 2
R_T2 = r
seccion(es, R_T2, "▸  TABLA 2 — EL FUNNEL EN NUMEROS   (todo recalcula solo)")
R_H2 = R_T2 + 1
encabezado(es, R_H2, ["Etapa", "Pesimista", "Benchmark", "Realista", "Optimista", "REAL"])
r = R_H2 + 1
R_F_SPEND = r
filas2 = [
    ("Spend", f"=$C${R_SPEND}", USD),
    ("Clicks", None, NUM),
    ("Impresiones", None, NUM),
    ("Ve la landing", None, NUM),
    ("Click en el CTA", None, NUM),
    ("Conversion completa", None, NUM),
    ("Pasa el prefiltro", None, NUM),
    ("Asiste call 1", None, NUM),
    ("Agenda call 2", None, NUM),
    ("Asiste call 2", None, NUM),
    ("CLIENTE CERRADO", None, NUM),
]
for i, (nombre, _f, fmt) in enumerate(filas2):
    fila = R_F_SPEND + i
    es.cell(row=fila, column=2, value=nombre).font = Font(bold=(i == len(filas2) - 1))
    for col in "CDEF":
        es[f"{col}{fila}"].number_format = fmt
        es[f"{col}{fila}"].border = THIN
    es.cell(row=fila, column=7).number_format = fmt
    es.cell(row=fila, column=7).fill = FILL_IN
    es.cell(row=fila, column=7).font = AZUL
R_CLICKS, R_IMPR, R_LAND, R_CTA = R_F_SPEND+1, R_F_SPEND+2, R_F_SPEND+3, R_F_SPEND+4
R_CONV, R_QUAL, R_S1, R_A2, R_S2, R_FIRMA = (R_F_SPEND+5, R_F_SPEND+6, R_F_SPEND+7,
                                             R_F_SPEND+8, R_F_SPEND+9, R_F_SPEND+10)
for col in "CDEF":
    es[f"{col}{R_F_SPEND}"] = f"=$C${R_SPEND}"
    es[f"{col}{R_CLICKS}"] = f"=IFERROR({col}{R_F_SPEND}/$C${R_CPC},0)"
    es[f"{col}{R_IMPR}"]   = f"=IFERROR({col}{R_CLICKS}/{col}{R_E1},0)"
    es[f"{col}{R_LAND}"]   = f"={col}{R_CLICKS}*{col}{R_E1+1}"
    es[f"{col}{R_CTA}"]    = f"={col}{R_LAND}*{col}{R_E1+2}"
    es[f"{col}{R_CONV}"]   = f"={col}{R_CTA}*{col}{R_E1+3}"
    es[f"{col}{R_QUAL}"]   = f"={col}{R_CONV}*{col}{R_PREF}"
    es[f"{col}{R_S1}"]     = f"={col}{R_QUAL}*{col}{R_SHOW1}"
    es[f"{col}{R_A2}"]     = f"={col}{R_S1}*{col}{R_AG2}"
    es[f"{col}{R_S2}"]     = f"={col}{R_A2}*{col}{R_SHOW2}"
    es[f"{col}{R_FIRMA}"]  = f"={col}{R_S2}*{col}{R_CIERRE}"
    es[f"{col}{R_FIRMA}"].font = Font(bold=True)
    es[f"{col}{R_FIRMA}"].fill = FILL_OUT
r = R_FIRMA + 2

# --- TABLA 3
R_T3 = r
seccion(es, R_T3, "▸  TABLA 3 — COSTO POR ETAPA   ($ por unidad)")
R_H3 = R_T3 + 1
encabezado(es, R_H3, ["Metrica", "Pesimista", "Benchmark", "Realista", "Optimista", "REAL"])
costos = [
    ("Costo por click (CPC)", R_CLICKS),
    ("Costo por conversion", R_CONV),
    ("Costo por conversion calificada", R_QUAL),
    ("Costo por call 1 atendida", R_S1),
    ("Costo por call 2 atendida", R_S2),
    ("CAC (costo por cliente cerrado)", R_FIRMA),
]
r = R_H3 + 1
R_CPC_OUT = r
for i, (nombre, fila_ref) in enumerate(costos):
    fila = R_CPC_OUT + i
    es.cell(row=fila, column=2, value=nombre).font = Font(bold=(i == len(costos) - 1))
    for col in "CDEF":
        es[f"{col}{fila}"] = f"=IFERROR({col}{R_F_SPEND}/{col}{fila_ref},0)"
        es[f"{col}{fila}"].number_format = USD
        es[f"{col}{fila}"].border = THIN
    es.cell(row=fila, column=7).number_format = USD
R_CAC = R_CPC_OUT + len(costos) - 1
for col in "CDEF":
    es[f"{col}{R_CAC}"].font = Font(bold=True)
    es[f"{col}{R_CAC}"].fill = FILL_OUT
r = R_CAC + 2

# --- MARGEN
R_M = r
seccion(es, R_M, "▸  MARGEN Y LTV/CAC   (el cierre economico)")
R_HM = R_M + 1
encabezado(es, R_HM, ["Metrica", "Pesimista", "Benchmark", "Realista", "Optimista"])
R_REVC, R_CACC, R_MAR, R_RATIO = R_HM+1, R_HM+2, R_HM+3, R_HM+4
es.cell(row=R_REVC, column=2, value="Revenue por cliente (vos)")
es.cell(row=R_CACC, column=2, value="CAC")
es.cell(row=R_MAR, column=2, value="Margen bruto por cliente")
es.cell(row=R_RATIO, column=2, value="LTV/CAC   (= revenue tuyo / CAC)").font = Font(bold=True)
es.cell(row=R_RATIO, column=8,
        value="Ojo con el numerador: aca va lo que cobras VOS por cliente (C%d), no el LTV que el "
              "cliente vale para quien lo recibe (C%d). Si sos vos el que se queda toda la relacion, "
              "los dos numeros coinciden." % (R_REV, R_LTV)).font = NOTA
for col in "CDEF":
    es[f"{col}{R_REVC}"] = f"=$C${R_REV}"
    es[f"{col}{R_CACC}"] = f"={col}{R_CAC}"
    es[f"{col}{R_MAR}"]  = f"={col}{R_REVC}-{col}{R_CACC}"
    es[f"{col}{R_RATIO}"] = f"=IFERROR({col}{R_REVC}/{col}{R_CACC},0)"
    for fila, fmt in ((R_REVC, USD), (R_CACC, USD), (R_MAR, USD), (R_RATIO, "0.00")):
        es[f"{col}{fila}"].number_format = fmt
        es[f"{col}{fila}"].border = THIN
    es[f"{col}{R_RATIO}"].font = Font(bold=True)
    es[f"{col}{R_RATIO}"].fill = FILL_OUT
r = R_RATIO + 2

# --- LECTURA
R_L = r
seccion(es, R_L, "▸  LECTURA DEL MODELO   (los cuatro numeros que importan)")
lectura = [
    ("CAC maximo tolerable ($)", f"=$C${R_REV}", USD,
     "Donde LTV/CAC = 1. Arriba de esto, cada cliente nuevo te cuesta plata"),
    ("CPL objetivo por conversion ($)", f"=IFERROR($C${R_REV}*E{R_SUB2}*E{R_PREF}*E{R_SHOW1},0)", USD,
     "Que CPL hace cerrar el escenario realista. Es el numero que mira la campania todos los dias"),
    ("Clientes para pagar el piloto", f"=IFERROR($C${R_SPEND}/$C${R_REV},0)", NUM,
     "Breakeven: cuantos cierres hacen falta para que el piloto se pague solo"),
    ("Clientes proyectados (realista)", f"=E{R_FIRMA}", NUM,
     "Lo que el modelo dice que vas a cerrar con este spend"),
]
r = R_L + 1
for nombre, formula, fmt, ayuda in lectura:
    es.cell(row=r, column=2, value=nombre).font = Font(bold=True)
    c = es.cell(row=r, column=3, value=formula)
    c.number_format, c.fill, c.border = fmt, FILL_OUT, THIN
    c.font = Font(bold=True)
    es.cell(row=r, column=4, value=ayuda).font = NOTA
    r += 1
R_VER = r
es.cell(row=R_VER, column=2, value="VEREDICTO DEL GATE").font = Font(bold=True, size=11)
v = es.cell(row=R_VER, column=3,
            value=f'=IF($C${R_REV}=0,"Completá los inputs de arriba",'
                  f'IF(E{R_RATIO}>=1,"PASA — el realista cierra","NO PASA — LTV/CAC < 1 en realista"))')
v.font = Font(bold=True, size=11)
v.fill = FILL_OUT
v.border = THIN
es.cell(row=R_VER, column=4,
        value="Se decide con el REALISTA. Si no pasa: cambiar ticket, canal o geo. O no hacer el piloto.").font = NOTA
es.freeze_panes = "C5"

# -------------------------------------------------------------- TRACKER
tr = wb.create_sheet("TRACKER")
DIAS = 30
tr.column_dimensions["A"].width = 34
for i in range(DIAS):
    tr.column_dimensions[get_column_letter(2 + i)].width = 10
tr["A1"] = "METRICA"
tr["A1"].font = HEAD
tr["A1"].fill = FILL_HEAD
for i in range(DIAS):
    c = tr.cell(row=1, column=2 + i, value=f"Dia {i+1}")
    c.font, c.fill = HEAD, FILL_HEAD
    c.alignment = Alignment(horizontal="center")

BASE = ["Spend ($)", "Clicks", "Conversiones", "Calificados", "Calls hechas", "Clientes cerrados"]
N_CAMP = 4
R_CAMP0 = 22
bloques = [R_CAMP0 + i * 9 for i in range(N_CAMP)]

R_BL = 2
tr.cell(row=R_BL, column=1, value="▸  BOTTOM LINE — TODAS LAS CAMPANIAS").font = SECCION
for col in range(1, DIAS + 2):
    tr.cell(row=R_BL, column=col).fill = FILL_SEC
for i, nombre in enumerate(BASE):
    fila = R_BL + 1 + i
    tr.cell(row=fila, column=1, value=nombre).font = Font(bold=True)
    for d in range(DIAS):
        L = get_column_letter(2 + d)
        tr.cell(row=fila, column=2 + d,
                value="=" + "+".join(f"{L}{b + i}" for b in bloques))
        tr.cell(row=fila, column=2 + d).number_format = USD if i == 0 else "#,##0"
R_T_SPEND = R_BL + 1
R_T_CLICK, R_T_CONV, R_T_QUAL, R_T_CALL, R_T_CIERRE = (R_T_SPEND+1, R_T_SPEND+2,
                                                       R_T_SPEND+3, R_T_SPEND+4, R_T_SPEND+5)
R_RAT = R_T_CIERRE + 2
tr.cell(row=R_RAT, column=1, value="▸  RATIOS Y COSTOS   (se calculan solos)").font = SECCION
for col in range(1, DIAS + 2):
    tr.cell(row=R_RAT, column=col).fill = FILL_SEC
ratios = [
    ("CVR click → conversion (%)", "{L}%d/{L}%d" % (R_T_CONV, R_T_CLICK), PCT),
    ("% que pasa el prefiltro (%)", "{L}%d/{L}%d" % (R_T_QUAL, R_T_CONV), PCT),
    ("Show rate (%)", "{L}%d/{L}%d" % (R_T_CALL, R_T_QUAL), PCT),
    ("Close rate (%)", "{L}%d/{L}%d" % (R_T_CIERRE, R_T_CALL), PCT),
    ("CPL por conversion ($)", "{L}%d/{L}%d" % (R_T_SPEND, R_T_CONV), USD),
    ("CPL calificado ($)", "{L}%d/{L}%d" % (R_T_SPEND, R_T_QUAL), USD),
    ("CAC real ($)", "{L}%d/{L}%d" % (R_T_SPEND, R_T_CIERRE), USD),
]
for i, (nombre, expr, fmt) in enumerate(ratios):
    fila = R_RAT + 1 + i
    tr.cell(row=fila, column=1, value=nombre).font = Font(bold=(i == len(ratios) - 1))
    for d in range(DIAS):
        L = get_column_letter(2 + d)
        c = tr.cell(row=fila, column=2 + d, value=f"=IFERROR({expr.format(L=L)},0)")
        c.number_format = fmt
        if i == len(ratios) - 1:
            c.fill = FILL_OUT
R_CACR = R_RAT + len(ratios)
R_REVT = R_CACR + 1
tr.cell(row=R_REVT, column=1, value="Revenue estimado ($)").font = Font(bold=True)
tr.cell(row=R_REVT + 1, column=1, value="ROI estimado (%)").font = Font(bold=True)
for d in range(DIAS):
    L = get_column_letter(2 + d)
    tr.cell(row=R_REVT, column=2 + d, value=f"={L}{R_T_CIERRE}*ESTIMADOS!$C${R_REV}").number_format = USD
    tr.cell(row=R_REVT + 1, column=2 + d,
            value=f"=IFERROR(({L}{R_REVT}-{L}{R_T_SPEND})/{L}{R_T_SPEND},0)").number_format = PCT

for n, base in enumerate(bloques):
    tr.cell(row=base - 1, column=1,
            value=f"▸  CAMPANIA {n+1}   — renombrar").font = SECCION
    for col in range(1, DIAS + 2):
        tr.cell(row=base - 1, column=col).fill = FILL_SEC
    for i, nombre in enumerate(BASE):
        fila = base + i
        tr.cell(row=fila, column=1, value="   " + nombre)
        for d in range(DIAS):
            c = tr.cell(row=fila, column=2 + d)
            c.font, c.fill, c.border = AZUL, FILL_IN, THIN
            c.number_format = USD if i == 0 else "#,##0"
    fila_cac = base + len(BASE)
    tr.cell(row=fila_cac, column=1, value="   CAC de la campania ($)").font = Font(bold=True)
    for d in range(DIAS):
        L = get_column_letter(2 + d)
        c = tr.cell(row=fila_cac, column=2 + d,
                    value=f"=IFERROR({L}{base}/{L}{base + len(BASE) - 1},0)")
        c.number_format = USD
tr.freeze_panes = "B2"

# --------------------------------------------------------- guardar y blindar
HAY_LIBREOFFICE = bool(shutil.which("soffice") or shutil.which("libreoffice"))

if not HAY_LIBREOFFICE:
    # Sin recalculo no se puede cachear el resultado, y la unica formula que
    # devuelve texto (el veredicto) dejaria el archivo ilegible para Excel.
    # Se degrada a texto estatico: se pierde el automatismo, no el archivo.
    es.cell(row=R_VER, column=3,
            value=f"Mira el LTV/CAC realista (E{R_RATIO}): 1 o mas = pasa")

wb.save(OUT)

if HAY_LIBREOFFICE:
    recalcular(OUT)
    validar(OUT)
    print("OK (recalculado y validado) →", OUT)
else:
    print("AVISO: no encontre LibreOffice, asi que el archivo sale sin valores")
    print("       cacheados y el veredicto quedo como texto fijo. Las formulas")
    print("       recalculan igual al abrirlo, pero las vistas previas de Gmail")
    print("       y Quick Look van a mostrar las celdas vacias.")
    print("OK (sin recalcular) →", OUT)
