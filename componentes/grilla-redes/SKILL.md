---
name: grilla-redes
description: >-
  Componente del kit de leadgen: el perfil de Instagram y la portada de Facebook de una marca nueva,
  listos antes del primer anuncio. Desde un JSON con textos, paleta, fuentes y foto opcional, arma la
  foto de perfil, de 3 a 9 placas 1080x1350 y la portada de Facebook 1702x630, en dos opciones (con
  cara y solo tipografía), más una página que las muestra lado a lado como un perfil real. Usar cuando
  el usuario diga "armame el Instagram de la marca", "las placas de la grilla", "la portada de Facebook",
  "la foto de perfil", "el perfil se ve vacío", "antes de prender los anuncios, que el perfil se vea armado".
  NO cubre los anuncios pagos (eso es `s3d-creativos-ads`) ni el calendario de posteos.
---

# Grilla de redes

## 1. First principles

### Qué problema resuelve

Quien ve tu anuncio en Instagram o Facebook toca el nombre de la cuenta antes de escribirte. Si cae en un
perfil vacío, con el logo pixelado o tres posteos sueltos, el anuncio pierde la confianza que acababa de
ganar. El perfil es la segunda página del funnel, y casi nadie la diseña.

Una marca nueva necesita tres cosas antes del primer peso de pauta:

1. **Una foto de perfil** que se lea en un círculo chico.
2. **Una bio** de 150 caracteres o menos que diga qué hacés, para quién y cómo escribirte.
3. **Una primera fila de placas** que explique qué es, cómo funciona y qué hacer ahora. Es lo único que
   se ve sin hacer scroll.

### Cuándo conviene y cuándo NO

- Conviene cuando la pauta va a Instagram o Facebook y la marca no tiene perfil armado, o lo tiene vacío.
- Conviene cuando hay dos o más marcas o verticales y querés que todas salgan con el mismo nivel.
- **NO** reemplaza fotos y videos reales: es el piso del perfil, no su contenido de todos los días.
- **NO** lo uses para piezas que dicen algo que la web todavía no dice. Si un texto no está publicado o
  aprobado en otro lado, primero se aprueba ahí.

### Invariantes (sí o sí, sin esto no funciona)

- **El texto va por código, nunca dentro de una imagen generada por IA.** Una imagen generada escribe mal,
  no se puede corregir una coma y no se puede regenerar igual.
- **Cada texto tiene fuente:** la web, un anuncio aprobado, la FAQ. Sin números, resultados ni
  testimonios que no estén aprobados.
- **Margen para el recorte.** Las placas son 4:5 y la grilla de Instagram las recorta a 3:4 (~34 px por
  lado): todo el texto va a 96 px del borde. En la portada de Facebook el celular corta los lados: texto
  y cara entre el 16% y el 84% del ancho.
- **Un chequeo que frena si el texto se pisa.** Cambiar un título por otro más largo es el error más
  común: baja a dos líneas y se monta sobre el párrafo. El script lo mide antes de cada render.
- **La foto de una persona real, retocada o generada con IA, lleva el OK escrito de esa persona.**
- **Se publica de abajo hacia arriba.** Instagram muestra lo último arriba a la izquierda: la placa 1 se
  sube última y se fija.

### Success metrics

- `armar.py` termina con «chequeo: ok».
- La bio entra en 150 caracteres (el script frena si se pasa).
- Quien decide elige una opción mirando `opciones.html`, sin pedir que se rehaga el diseño.
- Cero textos sin fuente publicada o aprobada.

## 2. Menú de stack

| Opción | Cuándo | Trade-off |
|---|---|---|
| **A. Este script** (recomendada) | una o varias marcas, textos que van a cambiar | gratis y local; el diseño se toca en el código, no arrastrando cajas |
| B. Plantilla en un editor visual (Canva, Figma) | una sola marca y alguien que la mantiene a mano | cómodo para retocar; cada cambio de texto se rehace pieza por pieza y nadie chequea el recorte |
| C. Imagen generada por IA con el texto adentro | nunca para texto | la letra sale con errores y no se puede corregir una coma; sirve solo para un fondo sin texto |

La receta de la opción A es la sección que sigue.

## 3. Cómo se usa

### Lo que necesitás

- Python 3 con Pillow (`pip install pillow`).
- Un Chrome headless. El script busca el de Playwright (`npx playwright install chromium`), o el
  `google-chrome` / `chromium` del sistema; si no, `--chrome <ruta>`.
- Las fuentes: `sh componentes/grilla-redes/fuentes/bajar-fuentes.sh` baja las de la plantilla (OFL).
  Para otra marca, poné sus fuentes en `fuentes/` y nombralas en el JSON.

### Pasos

1. **Juntá el texto** de lo que ya está publicado o aprobado. Anotá en `textos.que_no_dice` lo que
   quedó afuera a propósito: le sirve a quien revise.
2. **Copiá [`plantilla-marca.json`](plantilla-marca.json)** a tu proyecto y cambiá textos, paleta y
   fuentes. Las claves que empiezan con `_` son comentarios.
3. **Elegí las placas:** de 3 a 9, y 6 llenan dos filas. La 1 es `apertura` (queda fijada) y la
   última, `cierre`.
4. **Corré:**
   ```bash
   python3 componentes/grilla-redes/scripts/armar.py <tu-marca.json> --salida <carpeta>
   ```
5. **Si sale «REVISAR»,** bajá `tam`, mové `top` o acortá el texto, y volvé a correr.
6. **Mirá cada pieza.** Con foto: la cara entera en el círculo, en la banda de la placa 1 y, en la
   portada, dentro del 16–84%. Los números de `foto.*` se ajustan mirando el resultado.
7. **Mandá `opciones.html`** a quien decide. Es un solo archivo, con las imágenes adentro.
8. **Al publicar:** placas de abajo hacia arriba, la 1 fijada. La portada, mirá la vista previa de
   Facebook en computadora y en celular antes de guardar.

### Tipos de placa

| Tipo | Fondo | Para qué | Campos |
|---|---|---|---|
| `apertura` | oscuro | placa 1: qué es | `titulo`, `cuerpo`; con foto, banda de foto abajo |
| `pasos-numerados` | claro | cómo funciona, 3 pasos | `titulo`, `pasos` [[título, detalle]] |
| `lista` | oscuro | qué incluye, hasta 6 ítems | `titulo`, `items` [[título, detalle]] |
| `pasos` | claro | qué pone el cliente | `titulo`, `items`, `remate` |
| `quien` | oscuro | quién está detrás | `titulo`, `cuerpo`; foto en círculo o monograma |
| `cierre` | acento | llamado a la acción | `titulo`, `cuerpo`, `boton` |
| `frase` | oscuro | un titular ya aprobado | `titulo`, `cuerpo`, `sello` |
| `pregunta` | claro | una pregunta frecuente, literal de la web | `titulo` (la pregunta), `cuerpo` |

Toda placa acepta `tam` (tamaño del título) y `top` (dónde arranca). En los títulos, `<i>…</i>` sale en
cursiva y en el color del acento.

### Qué te deja

En `<carpeta>`:

- `con-foto/` y `sin-foto/`: `perfil.jpg` (1080x1080), `1.jpg` … `N.jpg` (1080x1350) y
  `portada-facebook.jpg` (1702x630) si el JSON trae `portada`. Sin foto, solo `sin-foto/`.
- `opciones.html`: las opciones lado a lado como un perfil real, con el recorte 3:4 y la portada en
  computadora y en celular.
- `textos.md`: nombre, usuario, bio con su cuenta de caracteres, texto de cada placa y orden de publicación.

### Cuando cambiás el script

Guardá la corrida de una grilla ya aprobada y, después del cambio, compará:

```bash
python3 componentes/grilla-redes/scripts/comparar.py <corrida-aprobada> <corrida-nueva>
```

Dice por imagen si quedó idéntica, igual a la vista (ruido de JPG) o distinta.

## 4. Troubleshooting

- **«el chequeo no corrió»:** una fuente no cargó. Revisá `recursos` y los nombres de archivo en `fuentes`.
- **«se pisan» en `quien`:** el título bajó a dos líneas. Bajá `tam` (96 entra en dos líneas cortas).
- **La foto sale corrida:** `ancho` es el ancho de la imagen y `izq`/`arriba` su corrimiento, en px.
- **Los bytes cambian entre máquinas:** otra versión de Chrome redondea distinto. `comparar.py` lo
  marca como «a la vista igual» y vale.
