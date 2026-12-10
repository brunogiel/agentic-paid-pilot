#!/usr/bin/env python3
"""
Prueba que cada contacto de la landing dispare UN solo lead, sin mandar nada real.

Lo usa s3f-pre-launch-validation, Paso 2. Abre cada pagina en celular y compu,
clickea cada link de WhatsApp y de telefono, envia cada form con datos de prueba,
y cuenta los leads que salen. Intercepta todo: ni GA4, ni Meta, ni Google Ads, ni
el webhook del form reciben nada, asi que no ensucia estadisticas ni el CRM.

Uso:
    uv run -q --no-project --with playwright==1.62.0 python -I probar_eventos.py https://midominio.com
    uv run -q --no-project --with playwright==1.62.0 python -I probar_eventos.py https://midominio.com/ https://midominio.com/servicios
    # rubro sensible: a Meta solo le puede llegar lo de la lista cerrada
    uv run ... probar_eventos.py https://midominio.com --sensible rutas-meta.txt

Con una sola URL de raiz, lee las paginas de /sitemap.xml (si no hay, prueba la raiz).
La primera vez: `uv run --with playwright==1.62.0 playwright install chromium` (versión fijada: un npx/pip sin versión cambia solo).

Que cuenta como lead:
    - un push al dataLayer con un evento que matchea --evento, o
    - si el sitio no empuja nada (la logica vive en GTM), los hits de red: GA4
      (`en=`), Meta (`ev=`) y la conversion de Google Ads.
    OK = exactamente 1 por plataforma que disparo, y al menos una disparo.
    Cero = el contacto no mide. Dos o mas = doble conteo (envenena el bidding).

--sensible rutas.txt (una ruta por linea, ej. `/`, `/sobre-mi`, `/privacidad`):
    FALLA si a Meta le llega un hit desde una pagina fuera de la lista, un evento
    que no sea PageView/Lead/Contact, un parametro custom (`cd[...]`), una URL con
    query que no sea utm_*/gclid/fbclid, o un referer con path (falta
    `Referrer-Policy: strict-origin`). Ver s3e § rubro sensible.

Codigos de salida:
    0  todo OK
    1  alguna FALLA
    2  error de uso (sin playwright, URL ilegible)
"""

import argparse
import re
import sys
import xml.etree.ElementTree as ET
from urllib.parse import parse_qs, urlparse
from urllib.request import urlopen

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    print("falta playwright: correlo con `uv run --with playwright==1.62.0 python -I probar_eventos.py ...`", file=sys.stderr)
    sys.exit(2)

VIEWPORTS = {"celu": {"width": 390, "height": 844}, "compu": {"width": 1280, "height": 800}}
TELEFONO_PRUEBA = "11111111111"  # el de siempre para leads de prueba
QUERY_OK = re.compile(r"^(utm_\w+|gclid|fbclid|gbraid|wbraid)$")
META_EVENTOS_OK = {"PageView", "Lead", "Contact"}

# Contactos a probar: (tipo, selector)
CONTACTOS = [
    ("whatsapp", 'a[href*="wa.me"], a[href*="api.whatsapp.com"], a[href*="chat.whatsapp.com"]'),
    ("telefono", 'a[href^="tel:"]'),
    ("form", "form"),
]

# El hook cuenta cada push al dataLayer, aunque GTM despues envuelva el push.
HOOK = """
window.__pushes = [];
window.dataLayer = window.dataLayer || [];
(function (dl) {
  const orig = dl.push.bind(dl);
  dl.push = function (...args) {
    for (const a of args) { try { window.__pushes.push(a && a.event ? String(a.event) : ''); } catch (e) {} }
    return orig(...args);
  };
})(window.dataLayer);
"""


def paginas(urls):
    if len(urls) > 1 or urlparse(urls[0]).path not in ("", "/"):
        return urls
    raiz = urls[0].rstrip("/")
    try:
        xml = urlopen(raiz + "/sitemap.xml", timeout=15).read()
        locs = [e.text.strip() for e in ET.fromstring(xml).iter() if e.tag.endswith("loc") and e.text]
        return locs or [raiz + "/"]
    except Exception:
        return [raiz + "/"]


def clasificar_hit(url):
    """Devuelve (plataforma, evento, params) si es un hit de medicion, o None."""
    u = urlparse(url)
    q = parse_qs(u.query)
    if "facebook.com" in u.netloc and u.path.startswith("/tr"):
        return "meta", (q.get("ev") or [""])[0], q
    if ("google-analytics.com" in u.netloc or "analytics.google.com" in u.netloc) and "collect" in u.path:
        return "ga4", (q.get("en") or [""])[0], q
    if "googleadservices.com" in u.netloc or ("google.com" in u.netloc and "/pagead/" in u.path) \
            or ("doubleclick.net" in u.netloc and "conversion" in u.path):
        return "gads", "conversion", q
    return None


class Registro:
    def __init__(self):
        self.hits = []      # (plataforma, evento, params, url)
        self.envios = []    # POST del form interceptados

    def limpiar(self):
        self.hits.clear()
        self.envios.clear()


def interceptar(ctx, reg):
    def handler(route, request):
        url = request.url
        hit = clasificar_hit(url)
        if hit:
            reg.hits.append((*hit, url))
            return route.fulfill(status=204, body="")
        host = urlparse(url).netloc
        if any(h in host for h in ("wa.me", "whatsapp.com")):
            return route.fulfill(status=204, body="")
        if request.method == "POST" and request.resource_type in ("fetch", "xhr", "document"):
            reg.envios.append(url)
            return route.fulfill(status=200, content_type="application/json", body='{"ok":true}')
        return route.continue_()
    ctx.route("**/*", handler)


def llenar_form(form):
    for campo in form.locator("input:visible, textarea:visible, select:visible").all():
        tipo = (campo.get_attribute("type") or campo.evaluate("e => e.tagName")).lower()
        nombre = (campo.get_attribute("name") or "").lower()
        try:
            if tipo in ("hidden", "submit", "button"):
                continue
            if tipo == "select":
                valores = [o for o in campo.locator("option").evaluate_all("os => os.map(o => o.value)") if o]
                if valores:
                    campo.select_option(valores[0])
            elif tipo in ("checkbox", "radio"):
                campo.check()
            elif tipo == "email" or "mail" in nombre:
                campo.fill("qa@example.com")
            elif tipo == "tel" or "tel" in nombre or "phone" in nombre or "whats" in nombre:
                campo.fill(TELEFONO_PRUEBA)
            elif tipo == "number":
                campo.fill("1")
            else:
                campo.fill("Prueba QA")
        except Exception:
            pass  # un campo raro no frena la prueba; si no envia, sale FALLA


def contar_leads(page, reg, patron):
    pushes = [e for e in page.evaluate("window.__pushes || []") if patron.search(e)]
    por_plataforma = {}
    for plat, ev, _q, _u in reg.hits:
        if plat == "gads" or patron.search(ev):
            por_plataforma[plat] = por_plataforma.get(plat, 0) + 1
    return len(pushes), por_plataforma


def veredicto(n_push, plataformas):
    if n_push == 1 and all(v == 1 for v in plataformas.values()):
        return True
    if n_push == 0 and plataformas and all(v == 1 for v in plataformas.values()):
        return True
    return False


def chequear_sensible(reg, rutas):
    fallas = []
    for plat, ev, q, url in reg.hits:
        if plat != "meta":
            continue
        dl = urlparse((q.get("dl") or [""])[0])
        rl = urlparse((q.get("rl") or [""])[0])
        if (dl.path or "/") not in rutas:
            fallas.append(f"Meta midió fuera de la lista: {dl.path or '/'}")
        if ev not in META_EVENTOS_OK:
            fallas.append(f"evento no estándar a Meta: {ev}")
        custom = sorted(k for k in q if k.startswith("cd["))
        if custom:
            fallas.append(f"parámetros a Meta: {', '.join(custom)}")
        raros = [k for k in parse_qs(dl.query) if not QUERY_OK.match(k)]
        if raros:
            fallas.append(f"URL con datos en la query: {', '.join(raros)}")
        if rl.path not in ("", "/"):
            fallas.append(f"referer con path ({rl.path}): falta Referrer-Policy strict-origin")
    return sorted(set(fallas))


def main():
    ap = argparse.ArgumentParser(description="Cada contacto dispara un solo lead.")
    ap.add_argument("urls", nargs="+")
    ap.add_argument("--evento", default=r"^(lead|generate_lead|lead_submit|Lead|Contact)$",
                    help="regex del nombre del evento de lead")
    ap.add_argument("--sensible", help="archivo con la lista cerrada de rutas donde Meta puede medir")
    ap.add_argument("--espera", type=float, default=2.0,
                    help="segundos después de cargar (GTM diferido: subilo a 6)")
    args = ap.parse_args()

    patron = re.compile(args.evento)
    rutas = None
    if args.sensible:
        rutas = {l.strip() for l in open(args.sensible, encoding="utf-8") if l.strip() and not l.startswith("#")}

    fallas = 0
    reg = Registro()
    with sync_playwright() as p:
        navegador = p.chromium.launch()
        for nombre_vp, vp in VIEWPORTS.items():
            ctx = navegador.new_context(viewport=vp)
            ctx.add_init_script(HOOK)
            interceptar(ctx, reg)
            page = ctx.new_page()
            ctx.on("page", lambda nueva: nueva.close())  # target=_blank: no abrir pestañas
            for url in paginas(args.urls):
                ruta = urlparse(url).path or "/"
                reg.limpiar()
                page.goto(url, wait_until="networkidle")
                page.wait_for_timeout(args.espera * 1000)
                carga_sensible = chequear_sensible(reg, rutas) if rutas is not None else []
                for f in carga_sensible:
                    print(f"FALLA  {ruta}  [{nombre_vp}] carga: {f}")
                    fallas += 1
                for tipo, selector in CONTACTOS:
                    total = page.locator(selector).count()
                    for i in range(total):
                        page.goto(url, wait_until="networkidle")
                        page.wait_for_timeout(args.espera * 1000)
                        el = page.locator(selector).nth(i)
                        if not el.is_visible():
                            continue
                        reg.limpiar()
                        try:
                            if tipo == "form":
                                llenar_form(el)
                                boton = el.locator('button[type="submit"], input[type="submit"], button:not([type])').first
                                if boton.count():
                                    boton.click(timeout=5000)
                                else:
                                    el.evaluate("f => f.requestSubmit()")
                            else:
                                el.click(timeout=5000, no_wait_after=True)
                        except Exception as e:
                            print(f"FALLA  {ruta}  [{nombre_vp}] {tipo}#{i + 1}: no se pudo accionar ({e.__class__.__name__})")
                            fallas += 1
                            continue
                        page.wait_for_timeout(1500)
                        n_push, plats = contar_leads(page, reg, patron)
                        ok = veredicto(n_push, plats)
                        detalle = f"dataLayer={n_push} " + " ".join(f"{k}={v}" for k, v in sorted(plats.items()))
                        if tipo == "form" and not reg.envios:
                            detalle += " (el form no envió nada: ¿multi-paso o validación? revisalo a mano)"
                        extra = chequear_sensible(reg, rutas) if rutas is not None else []
                        if extra:
                            ok = False
                            detalle += " · " + "; ".join(extra)
                        print(f"{'OK   ' if ok else 'FALLA'}  {ruta}  [{nombre_vp}] {tipo}#{i + 1}  {detalle.strip()}")
                        fallas += 0 if ok else 1
            ctx.close()
        navegador.close()

    print(f"\n{'Todo OK' if not fallas else f'{fallas} FALLA(S)'}")
    sys.exit(1 if fallas else 0)


if __name__ == "__main__":
    main()
