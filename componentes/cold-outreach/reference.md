# Receta: cold outreach

> Antes de seguir, leé la advertencia y la tabla de proveedores del [SKILL.md](SKILL.md). Si todavía no decidiste por dónde mandar, no sigas.

La lista, en los dos modos, se arma con [`base-de-prospectos`](../base-de-prospectos/reference.md).

## Modo pocos por día (receta en prueba)

Todavía no hay resultados de respuestas para mostrar. `tanda.py` **no manda nada**: decide a quién toca, arma el texto y anota. Mandás vos (o tu asistente, desde tu casilla).

### Antes del primer mail

1. Una casilla en un dominio separado del principal.
2. SPF, DKIM y DMARC andando en ese dominio (ver `../lead-magnet-y-nurture/reference.md` §Email del dominio).
3. Copiá [`scripts/tanda.config.example.json`](scripts/tanda.config.example.json) como `tanda.config.json` en la carpeta de datos. Completá link, línea de baja, días, horario, zona horaria y 2 o 3 textos.
4. `python3 scripts/tanda.py --datos ~/datos-prospectos texto prueba` y mandátelo a vos. Mirá que no caiga en spam.
5. Abrí el link y confirmá que tu analítica registra el `?r=`.
6. Escribí el gate de cierre: cuántos contactos sin respuesta cierran la prueba (por ejemplo, 150).

En los textos se pueden usar `{nombre}`, `{zona}`, `{categoria}`, `{ref}`, `{link}` y `{linea_baja}`. Los dos últimos tienen que estar.

### Cada día

1. Mirá la casilla: respuestas, bajas y rebotes.
2. Anotalos: `tanda.py --datos ~/datos-prospectos marcar REF baja` (o `respuesta`, o `rebote`).
3. `tanda.py --datos ~/datos-prospectos proximos` dice a quién toca hoy.
4. Por cada uno: `texto REF`, mandalo, confirmá que figura en «Enviados» y recién ahí `enviado REF`.
5. `estado` es el reporte: enviados, respuestas, bajas, rebotes, cuántos quedan y si hay freno. Guardalo o mandátelo en tres líneas.

El script se niega si no es día u horario de envío, si ya salieron los del día, si hay 2 rebotes en los últimos 10, si esa persona ya recibió el mail o pidió la baja, o si al texto le falta el link, la línea de baja o le quedan llaves. No ve tu casilla: el freno sirve solo si anotás los rebotes.

### Trampas

- **Tus propias visitas y las de robots** (filtros de correo que abren links) ensucian los clics. Descartá las de `?r=prueba` y desconfiá de un clic a los segundos de mandar.
- **No cuentes aperturas** si tu casilla no las da.
- **Probá el link antes.** Un link roto quema contactos que no se recuperan.

## Modo volumen

El mismo diseño sirve con cualquier herramienta de envío que permita mail en frío.

### Piezas del pipeline

| Rol | Qué hace |
|---|---|
| Armador de lista | Scrape crudo → contactos limpios. Filtra ICP, cadenas y duplicados |
| Enriquecedor | Busca el email en la web del negocio cuando el scraper no lo trajo. Costo 0 |
| Enviador | Tanda diaria por el proveedor elegido, con ramp, espaciado aleatorio y stop-loss |
| Sincronizador de estado | Trae aperturas, clicks y bounces desde el proveedor de envío |
| Reportador | Arma y manda el reporte diario a quien opera la campaña |
| Orquestador del día | Corre los tres anteriores en orden (sync → enviar → reportar). Es lo que dispara el cron |
| Config | Ramp, caps, umbrales del stop-loss, remitente, dirección postal |
| Archivo centinela de pausa | Si existe, el enviador no manda nada. Crearlo frena, borrarlo prende |

## Paso a paso (volumen)

### 1 y 2. Armar y enriquecer la lista

Se hace con [`base-de-prospectos`](../base-de-prospectos/reference.md): filtro por categoría, cadenas, mails desde la web propia, MX, un contacto por negocio, exclusiones y bajas.

### 3. Enviar

Lee el estado de la campaña, calcula el cupo del día según el ramp configurado, manda con espaciado aleatorio, y se niega a enviar en varios escenarios:

- Existe el archivo centinela de pausa.
- La config tiene el estado en "pausado".
- La sincronización de métricas no corrió o corrió hace demasiado (umbral configurable, ej. 48h), salvo que se fuerce explícitamente sabiendo lo que se hace.
- El stop-loss se disparó (ver abajo): en ese caso el propio script **escribe el archivo de pausa** con el motivo, no espera a que alguien lo note.

Snippet ilustrativo del cálculo de cupo diario según el ramp:
```python
def cupo_de_hoy(cfg, filas):
    dia = dias_habiles_transcurridos(filas) + 1
    for tramo in cfg["ramp"]:
        if tramo["desde_dia_habil"] <= dia <= tramo["hasta_dia_habil"]:
            return min(tramo["por_dia"], cfg["cap_duro_diario"]), dia
    return 0, dia
```

Snippet ilustrativo del stop-loss:
```python
def chequear_stop_loss(cfg, filas):
    sl = cfg["stop_loss"]
    enviados = [f for f in filas if f["estado"] in ("sent", "bounced", "replied")]
    if len(enviados) < sl["minimo_enviados_para_evaluar"]:
        return None
    bounces = sum(1 for f in filas if f.get("bounce") == "1")
    complaints = sum(1 for f in filas if f.get("complaint") == "1")
    tasa = bounces / len(enviados) if enviados else 0
    if tasa > sl["bounce_rate_max"]:
        return f"bounce rate {tasa:.1%} supera el maximo {sl['bounce_rate_max']:.0%}"
    if complaints >= sl["complaints_max"]:
        return f"{complaints} spam complaints (maximo {sl['complaints_max']})"
    return None
```

Constantes de config de una corrida real: ramp de días hábiles 1-5 → 10/día, 6-10 → 20/día, 11+ → 35/día, con un cap duro diario de 60 (nunca se cruza aunque un tramo lo permita). Stop-loss: bounce rate máximo 3%, máximo 2 quejas de spam, evaluado recién desde un mínimo de 40 enviados (con muestra chica el % engaña). Espaciado entre mails: entre 90 y 240 segundos, elegido al azar en ese rango.

**Lock contra doble envío:** una tanda grande con espaciado puede durar más de 2 horas; si una corrida programada se solapa con una corrida manual, ambas leerían los mismos pendientes y mandarían doble. La solución es un lock de archivo (`flock` o equivalente) tomado antes de arrancar a enviar.

**Guarda de testing:** un flag de "forzar cantidad" sin un flag de "forzar destino" debería rechazarse explícitamente, porque sin destino forzado terminaría mandándole a prospectos reales pese a estar pensado como flag de prueba.

### 4. Sincronizar estado

Trae del proveedor de envío el estado real (abierto, click, rebote, queja) por cada mail mandado. **Suele necesitar una API key distinta a la de envío** (con permisos de lectura, no solo de envío), porque muchas keys de solo-envío no pueden leer nada (401). Sin esta sincronización corriendo, el stop-loss del punto 3 queda ciego: ve columnas de bounce/complaint siempre vacías, así que nunca se dispara aunque el bounce real sea alto.

### 5. Reportar y orquestar

Un script orquestador corre los tres pasos en orden (sync → enviar → reportar) y es lo que dispara el cron. El reporte sale siempre, aunque no se haya enviado nada en la tanda (para que el freno se note, no quede en silencio).

## Guardas encontradas por auditoría adversarial (aplicar siempre, no son opcionales)

1. **Stop-loss ciego sin la sync:** corregido negando el envío si la sync no corrió (ver punto 3).
2. **Doble envío sin lock:** corregido con un lock de archivo (ver punto 3).
3. **Un flag de "forzar cantidad" sin "forzar destino" mandaba a prospectos reales** pese a ser pensado como flag de prueba: corregido exigiendo el destino forzado o un modo explícito de simulación.
4. **Header de unsubscribe de un click inválido cuando solo hay `mailto:`.** El estándar (RFC 8058) exige que ese header vaya solo si hay una URL https que reciba el POST; con un `mailto:` como único unsubscribe, declarar ese header es inválido y se sacó.

## Anti-spam, resumido (el detalle está en el SKILL.md como invariantes)

Remitente separado del dominio que corre el nurture real. Un contacto por dominio. Texto plano, un link. Sin "free" ni palabras gatillo en el asunto. Lista verificada por sintaxis + MX antes de enviar. Dirección postal física en el cuerpo. Header List-Unsubscribe con `mailto:`. SPF/DKIM/DMARC del dominio de envío verificados ANTES del primer mail, y las respuestas cayendo en una casilla real que alguien mira (receta de email del dominio: `../lead-magnet-y-nurture/reference.md` §Email del dominio).

## Qué pasa con los que responden

Las respuestas caen en la casilla de correo real (por el remitente/reply-to configurado). Conviene un triage manual o semi-automático diario: quien pide baja se marca como dado de baja y no se le vuelve a escribir; quien muestra interés entra al CRM del funnel real con una fuente distinguible (para no mezclarlo con el tráfico pago/orgánico). Este componente **no responde solo**: la decisión de a quién y qué contestar la toma una persona.

## Gate de muerte

Definir de antemano un volumen total de envíos (ej. 1.000) que, si se llega sin respuestas positivas ni capturas, cierra el experimento y se documenta el aprendizaje. El stop-loss (punto 3) puede frenarlo antes por razones técnicas, independientemente del gate de resultado.

## Credenciales e infra a reusar

Ver [reference/infra-y-credenciales.md](../../reference/infra-y-credenciales.md) para dónde viven los tokens/credenciales de este componente en tu propio proyecto (nunca valores en texto plano en este documento).
