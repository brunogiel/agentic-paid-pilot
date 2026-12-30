---
name: base-de-prospectos
description: >-
  Componente del kit: arma la lista de negocios a quienes escribirles, con el mail que ellos mismos publican, o con teléfono o Instagram si no publican mail. Usar cuando el usuario diga "armame la base de prospectos", "juntá los mails de [rubro] en [zona]", "a quién le escribimos", "scrapeá los negocios de tal rubro", "necesito una lista para el mail en frío" o "para escribirles uno por uno". Lo usan el mail en frío y el mensaje uno a uno. NO manda nada.
---

# Base de prospectos

## Nivel 1 · First principles

**Qué problema resuelve:** saber a quién escribirle, con un dato de contacto real y la prueba de dónde salió.

**Cuándo conviene:** le vendés a negocios que se pueden encontrar por rubro y zona, y vas a escribirles (por mail o a mano).

**Cuándo NO conviene:**
- Le vendés a personas particulares. Juntar sus datos para escribirles trae un problema legal y de confianza.
- No sabés quién va a contestar las respuestas.
- Ya tenés clientes o contactos sin trabajar: empezá por ahí.

**Invariantes (sin esto no sirve):**
1. **El mail está escrito en una página pública del negocio** y se guarda la URL de donde salió.
2. **Nunca se inventa ni se adivina un mail.** Ni `info@` «porque seguro existe», ni el formato de otra persona.
3. **El dominio del mail recibe correo** (tiene registro MX).
4. **Un contacto por negocio.**
5. **Afuera quien ya es cliente o contacto, y quien pidió la baja.**
6. **Un código único por fila**, para que el link de cada mensaje diga quién entró.
7. **Quien no tiene mail queda igual**, con teléfono o Instagram, para escribirle a mano.
8. **La base vive fuera del repo.** Son datos de terceros: no se suben a ningún lado.
9. **Primero UNA zona.** Medís qué porcentaje tiene mail y recién ahí agrandás.

**Success metrics:**
- % de negocios encontrados que terminan con mail, medido en la primera zona antes de seguir.
- En una muestra de 20 filas, el mail está en la página de origen en las 20.
- 0 repetidos y 0 clientes o bajas dentro de la lista.

## Nivel 2 · Menú de stack sugerido

| Opción | Cómo funciona | Cuándo tiene sentido |
|---|---|---|
| **A mano con tu asistente** (gratis) | Busca por rubro y zona, abre cada web y anota el mail con su URL | Hasta unas 100 filas, o rubros que no están bien en el mapa |
| **Scraper de mapas** (tipo Apify, pago por uso) | Trae los negocios de Google Maps; un script visita las webs y saca los mails | Cientos o miles de negocios en muchas zonas |
| **Una base que ya tenés** (ferias, asociaciones que te dieron permiso, consultas viejas) | La cargás como planilla y el script la filtra | Siempre que exista: suele ser la mejor |

**Comprar bases: no.** No sabés de dónde salieron, rebotan mucho y dañan tu dominio.

Son sugerencias, no obligaciones. Antes de elegir, vale buscar si apareció una opción mejor.

## Nivel 3 · Receta

Seguí [reference.md](reference.md). Sirve para las tres opciones: cambia solo de dónde sale la lista inicial.

## Output esperado

En una carpeta fuera del repo: `base-con-mail.csv` (con código, URL de origen y, si se configuró, una señal con su frase textual), `base-sin-mail.csv` (teléfono o Instagram), y el resumen de cuántas filas se descartaron y por qué.

## Success metrics

Las del Nivel 1.
