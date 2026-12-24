---
name: cold-outreach
description: Arma y opera una campaña de mail en frío a negocios que publican su mail, de a pocos por día o por volumen. Usar cuando querés "mandar cold email", "armar el outreach", "el envío frío", "pocos mails por día", "prender/frenar el outreach", "cuántos mails mandamos hoy", o cuando buscás un canal barato para tocar un vertical sin ads.
---

# Cold outreach

> **⚠ Antes de mandar un solo mail:** varios proveedores de correo prohíben en sus reglas el mail que nadie pidió, aunque la ley de tu país lo permita. La cuenta se puede cerrar sin aviso. Mirá la tabla del Nivel 2, elegí a sabiendas y anotá la decisión.

## Dos modos

| Modo | Cómo es | Cuándo |
|---|---|---|
| **Pocos por día** (receta en prueba) | Unos 5 por día, desde una casilla propia en un dominio aparte, mandados de a uno | El que se sugiere para empezar. Todavía no hay resultados de respuestas para mostrar |
| **Volumen** | Rampa de 10 a 20 a 35 por día, con envío automático y freno | Cuando ya sabés que el mensaje trae respuestas y la lista alcanza |

En los dos, la lista sale de [`base-de-prospectos`](../base-de-prospectos/SKILL.md).

## Nivel 1 · First principles

**Qué problema resuelve:** genera leads fríos por email a una lista scrapeada (mapas, directorios, la propia web del negocio) cuando no hay presupuesto de paid ni una base propia de contactos, y el ICP se puede identificar por categoría + geografía.

**Cuándo conviene:**
- El ICP es identificable por categoría de negocio + zona geográfica en fuentes scrapeables (Google Maps, OpenStreetMap, directorios).
- Hay tiempo para operarlo varias semanas (esto no es un canal de resultado instantáneo).
- El costo objetivo es bajo/cero y el volumen que se busca es de a cientos, no de a miles por día.

**Cuándo NO conviene:**
- No hay definido quién atiende la respuesta o el agendamiento del que contesta: sin comprador para el lead, el canal no importa aunque funcione.
- Se necesita volumen alto desde el día uno (el tope diario no se negocia, ver invariantes).
- El dominio de envío es el mismo que corre infra crítica (el funnel real, el nurture de clientes) sin un plan de contingencia si la reputación se daña.

**Invariantes (esto tiene que estar sí o sí):**
1. **Decisión de proveedor anotada**, después de leer sus reglas. Nunca «el que ya tenía» sin mirar.
2. **Dominio separado del principal**, con SPF, DKIM y DMARC andando y un mail de prueba antes del primero real.
3. **Tope diario que no se cruza.** Pocos por día: unos 5, y lo que no salió no se recupera al día siguiente. Volumen: rampa 10, 20, 35 con un máximo duro.
4. **Freno por rebotes.** Pocos por día: 2 rebotes en los últimos 10. Volumen: freno automático por porcentaje de rebote o quejas, que recién se mide desde 40 envíos. A 5 por día serían 8 días a ciegas, por eso el otro criterio.
5. **Mirar antes de mandar:** respuestas, bajas y rebotes. En volumen, si los datos del proveedor no se actualizaron, no se manda.
6. **Un contacto por negocio**, y nunca dos veces a la misma dirección.
7. **Texto plano, un solo link, sin píxel de seguimiento.** El link lleva un código por persona.
8. **Línea de baja en cada mail**, y la baja se respeta. En volumen, además, el encabezado List-Unsubscribe.
9. **La ley que te toque.** Cada país tiene la suya (en Estados Unidos, CAN-SPAM pide entre otras cosas dirección postal; en Argentina rige la 25.326; en la Unión Europea suele hacer falta consentimiento). Verificá la propia. Esto no es asesoramiento legal.

**Success metrics:**
- Tasa de enriquecimiento: % de contactos scrapeados que terminan con un email válido y enviable.
- Rebotes por debajo del freno (mide la salud de la lista, no solo del texto).
- Respuestas con interés real (no aperturas).
- Gate de muerte explícito: tantos contactos escritos sin ninguna respuesta útil cierran el experimento. Se escribe antes de empezar.

## Nivel 2 · Menú de stack sugerido

El proveedor lo elegís vos; acá no se recomienda una marca. Qué dice cada uno (leído en diciembre de 2026: **volvé a leerlo antes de mandar**):

| Proveedor | Qué dice | Dónde |
|---|---|---|
| Resend | Prohíbe cualquier mail no solicitado, incluido el mail en frío, sin importar la cantidad | [reglas](https://resend.com/legal/acceptable-use) |
| Zoho Mail | Pide no mandar mails no solicitados y no permite el envío masivo de promociones, marketing, boletines ni correos automatizados | [reglas](https://www.zoho.com/mail/help/usage-policy.html) |
| Gmail | Prohíbe el correo comercial no solicitado | [reglas](https://support.google.com/mail/answer/16734397) |
| Instantly | Admite venta entre empresas, con baja visible y otras condiciones | [reglas](https://instantly.ai/instantly-sending-policy) |
| Otros (Smartlead, lemlist, QuickMail, Microsoft 365, Amazon SES) | Leé su política | |

**«Pocos por día» baja el daño, pero no cambia lo que dicen las reglas: la cuenta se puede cerrar.**

Para el modo volumen hace falta una herramienta cuyas reglas lo permitan. Suelen ser pagas y algunas traen calentamiento de la casilla.

Son sugerencias, no obligaciones. Antes de elegir, vale buscar si apareció una opción nueva o mejor.

## Nivel 3 · Receta

Las dos están en [reference.md](reference.md): pocos por día, con [`scripts/tanda.py`](scripts/tanda.py), y el pipeline de volumen.

## Output esperado

- Lista armada con [`base-de-prospectos`](../base-de-prospectos/SKILL.md).
- 2 o 3 textos cortos, con link por persona y línea de baja.
- Tope diario y freno por rebotes funcionando.
- Reporte diario corto: enviados, respuestas, bajas y rebotes.

## Success metrics

Las del Nivel 1: rebotes bajo el freno, respuestas con interés real y el gate de cierre escrito de antemano.
