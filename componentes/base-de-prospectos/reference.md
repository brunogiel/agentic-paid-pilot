# Receta: armar la base de prospectos

Scripts en [`scripts/`](scripts/). Usan Python 3.9 o más nuevo, sin instalar paquetes. Para revisar el MX usan `dig` o `nslookup`, que suelen venir con la computadora.

Los comandos se corren desde esta carpeta. Si no usás la terminal, pedíselo a tu asistente.

## 0. Carpeta de datos, fuera del repo

```bash
mkdir ~/datos-prospectos
cp scripts/config.example.json ~/datos-prospectos/config.json
```

Editá `config.json`: rubros, zonas, categorías que sirven. Los scripts se niegan a escribir dentro de un repositorio.

En `exclusiones.txt`, dentro de esa carpeta, poné una línea por cliente, contacto o baja: un mail, un dominio, un teléfono o `ig:usuario`.

## 1. Conseguir los negocios (una zona)

**A mano:** pedile a tu asistente que busque y complete `lugares.csv` con estas columnas:

`nombre,categoria,zona,telefono,web,instagram,email,fuente_email`

Si anota un mail, `fuente_email` es la URL exacta donde lo vio. Sin URL, el mail no entra.

**Con scraper de mapas** (opcional, pago):

```bash
export APIFY_TOKEN=...   # nunca en un archivo del proyecto
python3 scripts/buscar_en_mapas.py --datos ~/datos-prospectos --zonas "Zona Centro, Ciudad Ejemplo" --seco
python3 scripts/buscar_en_mapas.py --datos ~/datos-prospectos --zonas "Zona Centro, Ciudad Ejemplo" --tope-usd 0.50
```

`--seco` muestra las búsquedas y el costo estimado sin correr nada. El actor, el país, el idioma y el precio están en `config.json`: revisá el precio vigente antes de correr. Si cambiás de actor, revisá que use los mismos nombres de campos.

**Con una base propia:** guardala como `lugares.csv` con las mismas columnas.

## 2. Sacar los mails de las webs

```bash
python3 scripts/sacar_mails.py --datos ~/datos-prospectos
```

Visita la portada y hasta 3 páginas de contacto, con pausa entre pedidos. Saltea redes y directorios. No desactiva la verificación de certificados: una web con el certificado roto queda sin mail.

### Señales (opcional)

Una señal es un dato que el negocio escribe en su web y que da un motivo para escribirle: tiene puntos de venta, suma gente, ofrece turnos. En `config.json`, `senales` lleva un nombre y las palabras a buscar, en orden de importancia. Borralo si no lo usás.

- `sacar_mails.py` guarda cada señal con la **frase textual** y la página. Sin frase no hay señal.
- `armar_base.py` suma las columnas `senal`, `frase_senal` y `fuente_senal`.
- **Leé las primeras 15 antes de usarlas:** `verificar_base.py --datos ~/datos-prospectos --senales`. Si varias no sostienen la señal, ajustá las palabras y volvé a correr con `webs.jsonl` borrado.
- **«No encontré» no es «no tienen».** Nunca escribas en un mail que al negocio le falta algo porque el script no lo vio.
- Una señal que aparece en casi todas las webs no sirve: no dice por qué escribirle a ese.

Medido en una prueba: con palabras amplias («nuestros clientes», «distribuidores») el script marcó más de la mitad de unas 100 webs, y al leer una muestra solo una de cada cuatro sostenía la señal. Con palabras precisas marcó menos del 10%, y leídas una por una estaban bien. Es un solo rubro: el tuyo pide sus propias palabras.

## 3. Armar la base

```bash
python3 scripts/armar_base.py --datos ~/datos-prospectos
```

- Filtra por categoría.
- Descarta cadenas (más de `max_sedes_por_dominio` direcciones con la misma web).
- Revisa el MX.
- Deja un contacto por negocio.
- Saca las exclusiones.
- Pone un código único por fila.

Cuando un negocio tiene varios mails, prefiere en este orden: casilla personal (tipo Gmail), nombre en el dominio propio, casilla genérica (`info@`). Los de un dominio ajeno quedan últimos y marcados en la columna `mail_otro_dominio`: revisalos, a veces es de quien hizo la web.

No anotes respuestas dentro de estos CSV: se vuelven a generar. Guardá el seguimiento aparte, por código.

## 4. Verificar antes de usar

```bash
python3 scripts/verificar_base.py --datos ~/datos-prospectos --n 20
```

Toma filas al azar y confirma que el mail está en la página de origen. Mirá a ojo, además, que el negocio sea del rubro y que el mail sea de quien querés.

## 5. Medir y recién ahí escalar

Con los números de la primera zona decidís: sumar zonas, cambiar de rubro, o pasar al mensaje uno a uno porque casi nadie publica mail.

## Qué esperar (medido, redondeado)

En un rubro de servicios profesionales:
- de unos 2.800 lugares del mapa salieron unos 270 con mail, cerca del 10%, contando equipos chicos y casos dudosos;
- el resto quedó con teléfono o Instagram;
- en la primera tanda, cerca del 30% tenía web propia y cerca del 55% de esas webs publicaba mail. Los filtros bajan ese número;
- en 20 filas al azar, las 20 tenían el mail en la fuente, pero en 2 el mail no llevaba el nombre del profesional.

En otro rubro entre empresas, buscando a mano por rubro, de unas 100 filas casi todas pasaron la verificación.

Son dos casos. Tu rubro puede dar otra cosa: por eso se prueba una zona.

## Trampas

- **Sin filtrar por categoría**, una búsqueda amplia trae rubros que no son.
- **Las plataformas compartidas** (directorios, redes, creadores de sitios) no son una cadena: muchos negocios distintos usan el mismo dominio.
- **La zona de la búsqueda no es la dirección real** del negocio. No la uses para decir «estás en tal barrio».
- **Hay rubros que solo tienen formulario o WhatsApp.** Ahí el mail rinde poco.
- **El MX no garantiza que la casilla exista.** Igual puede rebotar.
- **Buscar el mail en Instagram, Facebook o LinkedIn sin iniciar sesión no rinde:** en una prueba dio 0 de 15.

## Costo del scraper

Depende del actor que elijas. Uno que solo trae los negocios, más `sacar_mails.py` corriendo en tu computadora, suele salir mucho más barato que uno que además busca los contactos. A cambio tarda más.

**Orden sugerido:** primero OpenStreetMap, que es gratis; si no alcanza, el scraper de mapas. OpenStreetMap trae pocos contactos: en una consulta de un rubro minorista, cerca de 1 de cada 10 lugares tenía alguno y 1 de cada 100 tenía mail. El kit todavía no trae un script para consultarlo.

## Antes de escribirles

Cada país tiene su ley sobre datos y correo no pedido. Revisá la tuya. Esto no es asesoramiento legal.
