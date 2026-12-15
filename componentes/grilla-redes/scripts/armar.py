#!/usr/bin/env python3
"""Arma la grilla de Instagram (y la portada de Facebook) de una marca, desde un JSON.

Uso:
    python3 armar.py <marca.json> --salida <carpeta>            (todo)
    python3 armar.py <marca.json> --salida <carpeta> --opcion sin-foto
    python3 armar.py <marca.json> --salida <carpeta> --sin-chequeo

Escribe en <carpeta>:
    con-foto/  perfil.jpg · 1.jpg … N.jpg · portada-facebook.jpg (si la marca tiene «portada»)
    sin-foto/  lo mismo, sin cara (monograma y tipografía)
    opciones.html   las dos opciones lado a lado, como se ven en un perfil real (recorte 3:4)
    textos.md       bio y textos de cada placa, para pegar al publicar

Si la marca no trae «foto», sale solo sin-foto.

Motor: cada pieza es una página HTML que renderiza el Chrome for Testing de Playwright (headless);
PIL la pasa a JPG. El texto sale del JSON, por código: nunca texto dentro de una imagen generada.
Antes de cada render, un chequeo abre la misma página y mide que ningún bloque de texto se pise con
otro ni se salga del margen. Si algo se pisa, igual renderiza y sale con código 1.

Placas 1080x1350 (4:5): la grilla de Instagram recorta a 3:4, ~34 px por lado; el margen default es 96.
Portada de Facebook 1702x630: el celular corta los lados; texto y cara entre el 16% y el 84% del ancho.

Tipos de placa: apertura · pasos-numerados · lista · pasos · quien · cierre · frase · pregunta.
Plantilla comentada del JSON: ../plantilla-marca.json. Detalle de cada tipo: ../SKILL.md.
"""
import argparse, base64, glob, html, io, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
from PIL import Image

PALETA_DEFAULT = {"linea_claro": "#E4DED6", "linea_oscuro": "#2A3D55", "fondo_foto": "#E9E8E4"}
ROLES = ["oscuro", "claro", "acento", "acento_fuerte", "acento_suave", "texto2_claro", "texto2_oscuro"]
W, H = 1080, 1350
PW, PH = 1702, 630


def buscar_chrome(forzado=None):
    if forzado:
        return forzado
    if os.environ.get("CHROME"):
        return os.environ["CHROME"]
    patrones = [
        "~/Library/Caches/ms-playwright/chromium-*/*/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing",
        "~/.cache/ms-playwright/chromium-*/chrome-linux*/chrome",
    ]
    for p in patrones:
        hallados = sorted(glob.glob(os.path.expanduser(p)))
        if hallados:
            return hallados[-1]
    for nombre in ("google-chrome", "chromium", "chromium-browser"):
        if shutil.which(nombre):
            return shutil.which(nombre)
    sys.exit("No encontré Chrome. Instalá el de Playwright (`npx playwright install chromium`) o pasá --chrome <ruta>.")


class Marca:
    def __init__(self, ruta):
        self.ruta = Path(ruta).resolve()
        d = json.loads(self.ruta.read_text(encoding="utf-8"))
        self.d = d
        for k in ("nombre", "bio", "paleta", "fuentes", "placas"):
            if k not in d:
                sys.exit(f"Falta «{k}» en {self.ruta.name}")
        self.recursos = (self.ruta.parent / d.get("recursos", ".")).resolve()
        self.c = dict(PALETA_DEFAULT, **d["paleta"])
        faltan = [r for r in ROLES if r not in self.c]
        if faltan:
            sys.exit(f"Faltan colores en «paleta»: {', '.join(faltan)}")
        self.nombre, self.url, self.bio = d["nombre"], d.get("url", ""), d["bio"]
        self.handle = d.get("handle", "")
        self.monograma = d.get("monograma", "".join(p[0] for p in d["nombre"].split()[:2]))
        self.margen = d.get("margen", 96)
        self.foto = d.get("foto")
        ft, fx = d["fuentes"]["titulo"], d["fuentes"]["texto"]
        self.ft, self.fx = ft["familia"], fx["familia"]
        self.peso_titulo = ft.get("peso", 400)
        self.css_fuentes = self._css_fuentes(ft, fx)
        if len(self.bio) > 150:
            sys.exit(f"La bio tiene {len(self.bio)} caracteres; Instagram acepta 150.")

    def archivo(self, sub, nombre):
        p = self.recursos / sub / nombre
        if not p.exists():
            sys.exit(f"No existe {p}")
        return p

    def _css_fuentes(self, ft, fx):
        def face(fam, arch, extra=""):
            return f"@font-face{{font-family:'{fam}';src:url('{self.archivo('fuentes', arch).as_uri()}');{extra}}}"
        s = face(fx["familia"], fx["archivo"], f"font-weight:{fx.get('rango_peso', '100 900')}")
        rango = f"font-weight:{ft['rango_peso']};" if ft.get("rango_peso") else ""
        s += "\n" + face(ft["familia"], ft["archivo"], rango + "font-style:normal")
        if ft.get("italica"):
            s += "\n" + face(ft["familia"], ft["italica"], rango + "font-style:italic")
        return s


# ---------- piezas comunes ----------
def base(m, bg, fg, w=W, h=H):
    M = m.margen
    return f"""<!doctype html><meta charset=utf-8><style>
{m.css_fuentes}
*{{margin:0;padding:0;box-sizing:border-box}}html,body{{width:{w}px;height:{h}px;overflow:hidden}}
body{{font-family:'{m.fx}';position:relative;background:{bg};color:{fg};-webkit-font-smoothing:antialiased}}
.abs{{position:absolute}}
.k{{font:600 30px '{m.fx}';letter-spacing:.14em;text-transform:uppercase}}
.h{{font-family:'{m.ft}';font-weight:{m.peso_titulo};letter-spacing:-.01em;line-height:1.04}}
.h i{{font-style:italic}}
.pie{{position:absolute;left:{M}px;bottom:84px;right:{M}px;display:flex;justify-content:space-between;font:500 28px '{m.fx}'}}
</style>"""


def ital(txt, color):
    """Los <i> del título van en cursiva y, si hay color, en el color del acento."""
    return txt.replace("<i>", f'<i style="color:{color}">') if color else txt


def pie(m, color):
    return f'<div class="pie t" style="color:{color}"><span>{m.nombre}</span><span>{m.url}</span></div>'


def kicker(m, txt, color, top=110):
    return f'<div class="abs k t" style="left:{m.margen}px;top:{top}px;color:{color}">{txt}</div>'


def img_foto(m, cfg):
    return (f'<img src="{m.archivo("fotos", m.foto["archivo"]).as_uri()}" '
            f'style="position:absolute;width:{cfg["ancho"]}px;left:{cfg["izq"]}px;top:{cfg["arriba"]}px">')


def lineas(txt):
    return txt if isinstance(txt, list) else [txt]


# ---------- tipos de placa ----------
def t_apertura(m, p, foto):
    c, M = m.c, m.margen
    if foto:
        tam, top, ctop = p.get("tam", 112), p.get("top", 200), p.get("cuerpo_top", 690)
        return base(m, c["oscuro"], c["claro"]) + kicker(m, m.nombre, c["acento_suave"]) + f"""
        <div class="abs h t" style="left:{M}px;right:{M}px;top:{top}px;font-size:{tam}px">{ital(p['titulo'], c['acento_suave'])}</div>
        <div class="abs t" style="left:{M}px;right:{M}px;top:{ctop}px;font:400 36px/1.35 '{m.fx}';color:{c['texto2_oscuro']}">{p['cuerpo']}</div>
        <div class="abs t" data-libre style="left:0;top:880px;width:{W}px;height:470px;overflow:hidden;background:{c['fondo_foto']}">
          {img_foto(m, m.foto['placa'])}</div>"""
    tam, top, ctop = p.get("tam_sin_foto", 132), p.get("top_sin_foto", 230), p.get("cuerpo_top_sin_foto", 830)
    para = m.d.get("para_quien", "")
    extra = (f'<div class="abs" style="left:{M}px;top:1120px;width:120px;height:6px;background:{c["acento"]}"></div>'
             f'<div class="abs t" style="left:{M}px;top:1160px;font:500 30px \'{m.fx}\';color:{c["acento_suave"]}">{para}</div>') if para else ""
    return base(m, c["oscuro"], c["claro"]) + kicker(m, m.nombre, c["acento_suave"]) + f"""
        <div class="abs h t" style="left:{M}px;right:{M}px;top:{top}px;font-size:{tam}px">{ital(p['titulo'], c['acento_suave'])}</div>
        <div class="abs t" style="left:{M}px;right:{M}px;top:{ctop}px;font:400 40px/1.38 '{m.fx}';color:{c['texto2_oscuro']}">{p['cuerpo']}</div>
        {extra}"""


def t_pasos_numerados(m, p, foto):
    c, M = m.c, m.margen
    filas = "".join(f"""<div style="display:flex;gap:36px;padding:34px 0;border-top:2px solid {c['linea_claro']}">
      <div class=h style="font-size:96px;color:{c['acento_fuerte']};width:70px;flex:none;line-height:.9;text-align:center">{n}</div>
      <div><div style="font:600 44px/1.15 '{m.fx}';color:{c['oscuro']}">{t}</div>
      <div style="font:400 32px/1.35 '{m.fx}';color:{c['texto2_claro']};margin-top:10px">{d}</div></div></div>"""
                    for n, (t, d) in enumerate(p["pasos"], 1))
    return base(m, c["claro"], c["oscuro"]) + kicker(m, p["etiqueta"], c["acento_fuerte"]) + f"""
        <div class="abs h t" style="left:{M}px;right:{M}px;top:{p.get('top', 190)}px;font-size:{p.get('tam', 104)}px">{ital(p['titulo'], c['acento_fuerte'])}</div>
        <div class="abs t" style="left:{M}px;right:{M}px;top:{p.get('lista_top', 520)}px">{filas}</div>""" + pie(m, c["acento_fuerte"])


def t_lista(m, p, foto):
    c, M = m.c, m.margen
    filas = "".join(f"""<div style="display:flex;gap:30px;padding:18px 0;border-top:1px solid {c['linea_oscuro']}">
      <div style="font:500 30px '{m.fx}';color:{c['acento']};width:56px;padding-top:8px">{n:02d}</div>
      <div><div style="font:600 40px/1.15 '{m.fx}';color:{c['claro']}">{t}</div>
      <div style="font:400 28px/1.3 '{m.fx}';color:{c['texto2_oscuro']};margin-top:6px">{d}</div></div></div>"""
                    for n, (t, d) in enumerate(p["items"], 1))
    return base(m, c["oscuro"], c["claro"]) + kicker(m, p["etiqueta"], c["acento_suave"]) + f"""
        <div class="abs h t" style="left:{M}px;right:{M}px;top:{p.get('top', 185)}px;font-size:{p.get('tam', 100)}px">{ital(p['titulo'], c['acento_suave'])}</div>
        <div class="abs t" style="left:{M}px;right:{M}px;top:{p.get('lista_top', 440)}px">{filas}</div>""" + pie(m, c["acento_suave"])


def t_pasos(m, p, foto):
    c, M = m.c, m.margen
    filas = "".join(f"""<div style="padding:36px 0;border-top:2px solid {c['linea_claro']}">
      <div class=h style="font-size:80px;color:{c['oscuro']}">{t}</div>
      <div style="font:400 36px/1.35 '{m.fx}';color:{c['texto2_claro']};margin-top:8px">{d}</div></div>"""
                    for t, d in p["items"])
    remate = (f'<div class="abs t" style="left:{M}px;right:{M}px;top:{p.get("remate_top", 1130)}px;font:500 36px \'{m.fx}\';'
              f'color:{c["acento_fuerte"]}">{p["remate"]}</div>') if p.get("remate") else ""
    return base(m, c["claro"], c["oscuro"]) + kicker(m, p["etiqueta"], c["acento_fuerte"]) + f"""
        <div class="abs h t" style="left:{M}px;right:{M}px;top:{p.get('top', 190)}px;font-size:{p.get('tam', 120)}px">{ital(p['titulo'], c['acento_fuerte'])}</div>
        <div class="abs t" style="left:{M}px;right:{M}px;top:{p.get('lista_top', 470)}px">{filas}</div>
        {remate}""" + pie(m, c["acento_fuerte"])


def t_quien(m, p, foto):
    c, M = m.c, m.margen
    if foto:
        cara = f"""<div class="abs t" style="left:290px;top:150px;width:500px;height:500px;border-radius:50%;overflow:hidden;border:6px solid {c['acento']};background:{c['fondo_foto']}">
          {img_foto(m, m.foto['circulo'])}</div>"""
    else:
        cara = f"""<div class="abs t" style="left:290px;top:150px;width:500px;height:500px;border-radius:50%;border:6px solid {c['acento']};display:flex;align-items:center;justify-content:center">
          <div class=h style="font-size:230px;color:{c['acento_suave']}">{m.monograma}</div></div>"""
    return base(m, c["oscuro"], c["claro"]) + cara + f"""
        <div class="abs k t" style="left:0;right:0;top:720px;text-align:center;color:{c['acento_suave']}">{p['etiqueta']}</div>
        <div class="abs h t" style="left:{M}px;right:{M}px;top:{p.get('top', 790)}px;text-align:center;font-size:{p.get('tam', 120)}px">{ital(p['titulo'], c['acento_suave'])}</div>
        <div class="abs t" style="left:120px;right:120px;top:{p.get('cuerpo_top', 960)}px;text-align:center;font:400 36px/1.38 '{m.fx}';color:{c['texto2_oscuro']}">{p['cuerpo']}</div>""" + pie(m, c["acento_suave"])


def t_cierre(m, p, foto):
    c, M = m.c, m.margen
    url = f'<div class="abs t" style="left:{M}px;top:1100px;font:500 34px \'{m.fx}\';color:{c["acento_suave"]}">{m.url}</div>' if m.url else ""
    return base(m, c["acento_fuerte"], c["claro"]) + kicker(m, m.nombre, c["acento_suave"]) + f"""
        <div class="abs h t" style="left:{M}px;right:{M}px;top:{p.get('top', 290)}px;font-size:{p.get('tam', 170)}px">{p['titulo']}</div>
        <div class="abs t" style="left:{M}px;right:{M}px;top:{p.get('cuerpo_top', 800)}px;font:400 42px/1.38 '{m.fx}';color:{c['claro']}">{p['cuerpo']}</div>
        <div class="abs t" style="left:{M}px;top:960px;background:{c['claro']};color:{c['oscuro']};font:600 38px '{m.fx}';padding:26px 48px;border-radius:60px">{p.get('boton', 'Link en la bio')}</div>
        {url}"""


def t_frase(m, p, foto):
    c, M = m.c, m.margen
    sello = (f'<div style="display:inline-block;background:{c["acento_suave"]};color:{c["oscuro"]};font:600 32px \'{m.fx}\';'
             f'padding:12px 28px;border-radius:40px;margin-bottom:40px">{p["sello"]}</div>') if p.get("sello") else ""
    return base(m, c["oscuro"], c["claro"]) + f"""
        <div class="abs t" style="left:{M}px;right:{M}px;top:0;height:1180px;display:flex;flex-direction:column;justify-content:center;align-items:flex-start">
          {sello}
          <div class=h style="font-size:{p.get('tam', 104)}px">{ital(p['titulo'], c['acento_suave'])}</div>
          <div style="font:500 44px/1.3 '{m.fx}';color:{c['texto2_oscuro']};margin-top:36px">{p.get('cuerpo', '')}</div>
        </div>""" + pie(m, c["acento_suave"])


def t_pregunta(m, p, foto):
    c, M = m.c, m.margen
    return base(m, c["claro"], c["oscuro"]) + f"""
        <div class="abs t" style="left:{M}px;right:{M}px;top:0;height:1180px;display:flex;flex-direction:column;justify-content:center">
          <div style="width:90px;height:8px;background:{c['acento_fuerte']};margin-bottom:48px"></div>
          <div class=h style="font-size:{p.get('tam', 88)}px;color:{c['oscuro']}">{ital(html.escape(p['titulo']), c['acento_fuerte'])}</div>
          <div style="font:400 46px/1.36 '{m.fx}';color:{c['texto2_claro']};margin-top:44px">{html.escape(p['cuerpo'])}</div>
        </div>""" + pie(m, c["acento_fuerte"])


TIPOS = {"apertura": t_apertura, "pasos-numerados": t_pasos_numerados, "lista": t_lista, "pasos": t_pasos,
         "quien": t_quien, "cierre": t_cierre, "frase": t_frase, "pregunta": t_pregunta}


# ---------- portada de Facebook y perfil ----------
def portada_facebook(m, foto):
    """1702x630. Texto a la izquierda desde el 16,5%; foto a la derecha con corte recto o monograma."""
    c, p = m.c, m.d["portada"]
    x0, ancho = int(PW * .165), 560
    if foto:
        f = m.foto["portada"]
        der = (f'<div class="abs t" data-libre style="left:868px;top:0;width:834px;height:630px;overflow:hidden;background:{c["fondo_foto"]}">'
               + img_foto(m, {"ancho": f["ancho"], "izq": f["izq"] - 868, "arriba": f["arriba"]}) + "</div>")
    else:
        der = (f'<div class="abs t" style="left:1000px;top:115px;width:400px;height:400px;border-radius:50%;border:6px solid {c["acento"]};'
               f'display:flex;align-items:center;justify-content:center"><div class=h style="font-size:190px;color:{c["acento_suave"]}">{m.monograma}</div></div>')
    firma = f'<div style="font:500 24px/1.3 \'{m.fx}\';color:{c["texto2_oscuro"]};margin-top:20px">{p["firma"]}</div>' if p.get("firma") else ""
    return base(m, c["oscuro"], c["claro"], PW, PH) + der + f"""
    <div class="abs t" data-zona style="left:{x0}px;top:0;height:600px;width:{ancho}px;display:flex;flex-direction:column;justify-content:center">
      <div style="font:600 30px '{m.fx}';color:{c['acento_suave']};margin-bottom:22px">{m.nombre}</div>
      <div class=h style="font-size:{p.get('tam', 72)}px;line-height:1.08">{ital(p['titulo'], c['acento_suave'])}</div>
      <div style="font:500 31px/1.28 '{m.fx}';color:{c['texto2_oscuro']};margin-top:22px">{p.get('linea', '')}</div>
      {firma}
    </div>"""


def perfil_sin_foto(m):
    c = m.c
    return base(m, c["oscuro"], c["claro"], 1080, 1080) + f"""<div class="abs h" style="left:0;right:0;top:0;height:1080px;display:flex;align-items:center;justify-content:center;font-size:520px;color:{c['acento_suave']};padding-bottom:30px">{m.monograma}</div>"""


# ---------- render y chequeo ----------
CHEQUEO_JS = """<script>
document.fonts.ready.then(function(){
  var W=%d,H=%d,M=%d,zona=%s,err=[];
  function caja(e){if(e.querySelector('img'))return e.getBoundingClientRect();var g=document.createRange();g.selectNodeContents(e);return g.getBoundingClientRect()}
  var els=[].slice.call(document.querySelectorAll('.t')), r=els.map(caja);
  function nombre(e){return (e.innerText||'').replace(/\\s+/g,' ').trim().slice(0,40)||'(foto)'}
  for(var i=0;i<els.length;i++){
    var a=r[i];
    if(!els[i].hasAttribute('data-libre')){
      if(a.left<M-1||a.right>W-M+1) err.push('se sale del margen: '+nombre(els[i]));
      if(a.bottom>H-40) err.push('se sale por abajo: '+nombre(els[i]));
    }
    if(zona&&els[i].hasAttribute('data-zona')&&(a.left<W*.16-1||a.right>W*.84+1)) err.push('fuera del 16-84%%: '+nombre(els[i]));
    if(!els[i].querySelector('img')&&els[i].scrollHeight>els[i].clientHeight+2&&getComputedStyle(els[i]).overflow!='visible') err.push('texto cortado: '+nombre(els[i]));
    for(var j=i+1;j<els.length;j++){
      var b=r[j];
      if(a.left<b.right-1&&b.left<a.right-1&&a.top<b.bottom-1&&b.top<a.bottom-1) err.push('se pisan: «'+nombre(els[i])+'» y «'+nombre(els[j])+'»');
    }
  }
  var pre=document.createElement('pre');pre.id='chequeo';pre.textContent=JSON.stringify(err);document.body.appendChild(pre);
});
</script>"""


def chequear(chrome, doc, w, h, margen, zona=False):
    with tempfile.TemporaryDirectory() as d:
        pag = Path(d) / "c.html"
        pag.write_text(doc + CHEQUEO_JS % (w, h, margen, "true" if zona else "false"), encoding="utf-8")
        out = subprocess.run([chrome, "--headless=new", "--disable-gpu", "--force-device-scale-factor=1", "--allow-file-access-from-files",
                              f"--window-size={w},{h}", "--virtual-time-budget=4000", "--dump-dom", pag.as_uri()],
                             capture_output=True, text=True, check=True).stdout
    hallado = re.search(r'<pre id="chequeo">(.*?)</pre>', out, re.S)
    if not hallado:
        return ["el chequeo no corrió (¿cargaron las fuentes?)"]
    return json.loads(html.unescape(hallado.group(1)))


def render(chrome, doc, salida, w=W, h=H, calidad=92):
    salida.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        pag, png = Path(d) / "p.html", Path(d) / "p.png"
        pag.write_text(doc, encoding="utf-8")
        subprocess.run([chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1",
                        "--allow-file-access-from-files", f"--window-size={w},{h}", "--virtual-time-budget=4000",
                        f"--screenshot={png}", pag.as_uri()], check=True, capture_output=True)
        Image.open(png).convert("RGB").save(salida, quality=calidad, subsampling=0, optimize=True)


# ---------- textos.md ----------
def sin_tags(s):
    return re.sub(r"<[^>]+>", "", s).replace("&quot;", '"')


def cuerpo_placa(p):
    if p["tipo"] == "pasos-numerados":
        return [f"{n}. {t}. {d}" for n, (t, d) in enumerate(p["pasos"], 1)]
    if p["tipo"] == "lista":
        return [f"{n:02d} {t}. {d}" for n, (t, d) in enumerate(p["items"], 1)]
    if p["tipo"] == "pasos":
        return [f"{n}. {t}. {d}" for n, (t, d) in enumerate(p["items"], 1)] + ([p["remate"]] if p.get("remate") else [])
    out = [p.get("cuerpo", "")]
    if p["tipo"] == "cierre":
        out.append(f"{p.get('boton', 'Link en la bio')}: {{url}}")
    return out


def textos_md(m, opciones):
    o = m.d.get("opciones", {})
    titulo = o.get("titulo_pagina", f"Instagram de {m.nombre}")
    verif = "" if m.d.get("handle_verificado") else " (no se verificó que esté libre)"
    s = [f"# {titulo}: bio y textos de las placas", "",
         f"Generado por `componentes/grilla-redes/scripts/armar.py` desde `{m.ruta.name}` (los textos viven ahí). Nada está publicado.", "",
         "## Perfil", "", f"- **Nombre:** {m.nombre}"]
    if m.handle:
        s.append(f"- **Usuario propuesto:** {m.handle}{verif}")
    s += [f"- **Bio ({len(m.bio)} caracteres):** {m.bio}"]
    if m.url:
        s.append(f"- **Link de la bio:** https://{m.url}")
    s.append("")
    for nota in m.d.get("textos", {}).get("notas", []):
        s += [nota, ""]
    s += [f"## Placas (1080x1350{', mismo texto en las dos opciones' if len(opciones) > 1 else ''})", ""]
    for i, p in enumerate(m.d["placas"], 1):
        s += [f"### {i}. {p.get('etiqueta', p['tipo'])}", "", f"**{sin_tags(p['titulo'])}**", ""]
        s += [f"> {sin_tags(l).replace('{url}', m.url)}" for l in cuerpo_placa(p) if l] + [""]
    if "portada" in m.d:
        pt = m.d["portada"]
        s += ["## Portada de Facebook (1702x630)", "", f"**{sin_tags(pt['titulo'])}**", "", f"> {sin_tags(pt.get('linea', ''))}", ""]
    n = len(m.d["placas"])
    s += ["## Orden de publicación", "",
          f"De abajo hacia arriba: {', '.join(str(i) for i in range(n, 1, -1))} y 1 (Instagram muestra lo último arriba a la izquierda). La placa 1 queda fijada.", ""]
    if m.d.get("textos", {}).get("que_no_dice"):
        s += ["## Qué no dice", "", m.d["textos"]["que_no_dice"], ""]
    return "\n".join(s)


# ---------- opciones.html ----------
def b64(path, ancho, calidad=80):
    im = Image.open(path).convert("RGB")
    im = im.resize((ancho, round(im.height * ancho / im.width)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=calidad, optimize=True)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def opciones_html(m, raiz, opciones):
    c, o = m.c, m.d.get("opciones", {})
    textos = {"con-foto": o.get("con_foto", ["Opción A: con foto", "La cara en la placa de apertura, en «quién» y de foto de perfil."]),
              "sin-foto": o.get("sin_foto", ["Opción B: sin foto, solo tipografía", "Monograma y color. Ninguna placa lleva cara."])}
    if len(opciones) == 1:
        textos["sin-foto"] = o.get("sin_foto", ["Sin foto: solo tipografía", "Monograma y color."])
    n = len(m.d["placas"])
    bloques = []
    for carpeta in opciones:
        titulo, sub = textos[carpeta]
        d = raiz / carpeta
        perfil_src = b64(d / "perfil.jpg", 220)
        tiles = "".join(f'<img src="{b64(d / f"{i}.jpg", 460)}" alt="Placa {i}">' for i in range(1, n + 1))
        usuario = (m.handle or m.nombre)[1:] if (m.handle or "").startswith("@") else (m.handle or m.nombre)
        fb = ""
        if (d / "portada-facebook.jpg").exists():
            src = b64(d / "portada-facebook.jpg", 920)
            fb = (f'<div class=fbw><p class=fbt>Portada de Facebook: computadora</p><img class=fb src="{src}" alt="Portada en computadora">'
                  f'<p class=fbt>En celular (corta los lados)</p><div class=fbm><img src="{src}" alt="Portada en celular"></div></div>')
        bloques.append(f"""<section><h2>{titulo}</h2><p class=sub>{sub}</p>
<div class=ig><div class=top><img class=av src="{perfil_src}" alt="Foto de perfil"><div><b>{usuario}</b><div class=nm>{m.nombre}</div></div></div>
<div class=bio>{html.escape(m.bio)}<br><span class=lk>{m.url}</span></div>
<div class=grid>{tiles}</div></div>{fb}</section>""")
    pagina = o.get("titulo_pagina", f"Instagram de {m.nombre}")
    cols = "minmax(0,1fr) minmax(0,1fr)" if len(opciones) > 1 else "minmax(0,1fr)"
    lead = o.get("lead", "Dos opciones de perfil y grilla. Así se ven en un perfil real, con el recorte 3:4 de la grilla. Nada está publicado.")
    nota = o.get("nota", "Usuario y bio propuestos. La primera placa de cada grilla es la que queda fijada.")
    fbcss = ("\n.fbw{{max-width:460px;margin:0 auto}}.fbt{{font-size:13px;color:{t2};margin:22px 0 8px}}.fb{{width:100%;border-radius:8px;display:block}}"
             "\n.fbm{{width:68%;aspect-ratio:1158/630;overflow:hidden;border-radius:8px}}.fbm img{{width:147%;margin-left:-23.5%;display:block}}"
             ).format(t2=c["texto2_claro"]) if any((raiz / x / "portada-facebook.jpg").exists() for x in opciones) else ""
    return f"""<!doctype html><html lang=es><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><meta name=robots content="noindex">
<title>{pagina}: {'dos opciones' if len(opciones) > 1 else 'grilla'}</title>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:-apple-system,"{m.fx}",system-ui,sans-serif;background:{c['claro']};color:{c['oscuro']};padding:24px 16px 48px}}
h1{{font:400 34px/1.1 "{m.ft}",Georgia,serif;text-align:center}}
.lead{{text-align:center;color:{c['texto2_claro']};font-size:14px;margin:8px auto 28px;max-width:560px}}
main{{display:grid;grid-template-columns:{cols};gap:32px;max-width:980px;margin:0 auto}}
@media(max-width:760px){{main{{grid-template-columns:minmax(0,1fr)}}}}
h2{{font:600 17px/1.2 system-ui;margin-bottom:4px}}
.sub{{font-size:13px;color:{c['texto2_claro']};margin-bottom:12px}}
.ig{{min-width:0;overflow:hidden;background:#fff;border:1px solid {c['linea_claro']};border-radius:14px;padding:14px;max-width:460px;margin:0 auto}}
.top{{display:flex;gap:14px;align-items:center}}
.av{{width:76px;height:76px;border-radius:50%;object-fit:cover;border:1px solid {c['linea_claro']}}}
.top b{{font-size:15px}}.nm{{font-size:13px;color:{c['texto2_claro']};margin-top:2px}}
.bio{{font-size:13.5px;line-height:1.4;margin:12px 0}}.lk{{color:#00376B;font-weight:600}}
.grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:2px;margin:0 -14px -14px;border-top:1px solid {c['linea_claro']}}}
.grid img{{width:100%;aspect-ratio:3/4;object-fit:cover;display:block}}
.nota{{text-align:center;font-size:12px;color:{c['texto2_claro']};margin-top:28px}}{fbcss}
</style>
<h1>{pagina}</h1>
<p class=lead>{lead}</p>
<main>{"".join(bloques)}</main>
<p class=nota>{nota}</p>
</html>"""


# ---------- main ----------
def main():
    ap = argparse.ArgumentParser(description="Grilla de Instagram y portada de Facebook de una marca, desde un JSON.")
    ap.add_argument("marca", help="JSON de la marca (ver plantilla-marca.json)")
    ap.add_argument("--salida", required=True, help="carpeta de salida (se crea)")
    ap.add_argument("--opcion", choices=["con-foto", "sin-foto"], help="solo una de las dos opciones")
    ap.add_argument("--sin-chequeo", action="store_true", help="no medir si el texto se pisa (más rápido)")
    ap.add_argument("--chrome", help="ruta al Chrome a usar")
    a = ap.parse_args()

    m, chrome, raiz = Marca(a.marca), buscar_chrome(a.chrome), Path(a.salida).resolve()
    for p in m.d["placas"]:
        if p["tipo"] not in TIPOS:
            sys.exit(f"Tipo de placa desconocido: {p['tipo']}. Tipos: {', '.join(TIPOS)}")
    opciones = (["con-foto"] if m.foto else []) + ["sin-foto"]
    if a.opcion:
        if a.opcion not in opciones:
            sys.exit("Esta marca no trae «foto»: solo hay sin-foto.")
        opciones = [a.opcion]
    problemas = []

    def pieza(doc, destino, w, h, calidad=92, zona=False):
        if not a.sin_chequeo:
            for e in chequear(chrome, doc, w, h, m.margen if w == W else 0, zona):
                problemas.append(f"{destino.relative_to(raiz)}: {e}")
        render(chrome, doc, destino, w, h, calidad)
        print(destino.relative_to(raiz), f"{destino.stat().st_size // 1024} KB")

    for op in opciones:
        foto, carpeta = op == "con-foto", raiz / op
        carpeta.mkdir(parents=True, exist_ok=True)
        if foto:
            im = Image.open(m.archivo("fotos", m.foto["archivo"])).convert("RGB")
            im.crop(tuple(m.foto["perfil"])).resize((1080, 1080), Image.LANCZOS).save(carpeta / "perfil.jpg", quality=93, subsampling=0)
            print((carpeta / "perfil.jpg").relative_to(raiz))
        else:
            pieza(perfil_sin_foto(m), carpeta / "perfil.jpg", 1080, 1080, 93)
        for i, p in enumerate(m.d["placas"], 1):
            pieza(TIPOS[p["tipo"]](m, p, foto), carpeta / f"{i}.jpg", W, H)
        if "portada" in m.d:
            if foto and "portada" not in m.foto:
                problemas.append("con-foto/portada-facebook.jpg: falta «foto.portada» (ancho, izq, arriba); salió sin foto")
            pieza(portada_facebook(m, foto and "portada" in m.foto), carpeta / "portada-facebook.jpg", PW, PH, 93, zona=True)

    if not a.opcion:
        (raiz / "textos.md").write_text(textos_md(m, opciones), encoding="utf-8")
        (raiz / "opciones.html").write_text(opciones_html(m, raiz, opciones), encoding="utf-8")
        print("opciones.html", (raiz / "opciones.html").stat().st_size // 1024, "KB; bio:", len(m.bio), "caracteres")
    if problemas:
        print("\nREVISAR (el texto se pisa o se sale):", *problemas, sep="\n  ")
        sys.exit(1)
    print("chequeo: ok" if not a.sin_chequeo else "chequeo: salteado")


if __name__ == "__main__":
    main()
