---
name: modelar-funnel
description: >-
  Etapa 2 del playbook lanzar-piloto. Modela el funnel económico del piloto: tasas de conversión etapa por etapa con fuente, CAC por escenario (pesimista/benchmark/realista/optimista), CPL objetivo, CAC máximo tolerable y breakeven, en un Excel con fórmulas vivas. Usar cuando el usuario diga "modelá el funnel de X", "cuánto sale una venta en X", "CAC/LTV del piloto", "estimá el embudo", "a qué CPL cierra el modelo", "armá el CAC tracker de X". Consume el research de la Etapa 1 (CPC del kw research, benchmarks). Escribe workspace/research/estimaciones-funnel.md + CAC-Tracker xlsx. NO define hipótesis ni gates (eso es disenar-experimento).
---

# Etapa 2 · modelar-funnel — cuánto sale una firma

Convierte el research en números: dado el spend, cuántos clientes entran y a qué costo. Es el insumo duro del gate de la Etapa 2 (LTV/CAC ≥ 1 en realista o no hay piloto). (Reemplazá con tu propia corrida de referencia si ya modelaste un piloto antes.)

🔴 **El modelo contesta «cuánto hay que invertir para llegar a la meta», no «a cuánto llego con esta plata».** La meta (N clientes) es el dato de entrada y el presupuesto es el resultado, por escenario y por canal. Lo que da un presupuesto ya fijado va como dato secundario. Y las tasas salen de **venderle al mismo tipo de comprador**: las campañas con que tu cliente vende lo suyo no son fuente para venderle a él.

## Parámetros
- `NEGOCIO`, `BUDGET`, `MODELO` (cómo cobramos), `DEADLINE` (del kickoff).
- Insumos de Etapa 1: CPC realista del kw research, benchmarks de paid de `1.research.md`, ticket/retention del research de mercado (para el LTV).
- **Canal sin avisos** (mail en frío, uno a uno, red propia): la cadena arranca en contactos escritos en vez de clics, y el CAC suma tus horas, la herramienta y el dominio.

## Archivos / cosas que toca

| Qué | Acción |
|---|---|
| `{NEGOCIO}/workspace/research/estimaciones-funnel.md` | **Escribe** (embudo + tasas + escenarios + lectura) |
| `{NEGOCIO}/workspace/research/CAC-Tracker-{NEGOCIO}.xlsx` | **Escribe** (fórmulas vivas, no valores pegados) |
| `{NEGOCIO}/2.plan-piloto.md § KPIs` | **Actualiza** (umbrales que salen del modelo) |
| `1.research.md § Benchmarks` + `workspace/research/kw-research-google-ads.md` | **Lee** (tasas + CPC con fuente) |

## Flujo

**Paso 1 [LATENT] — Dibujar el embudo.** Definir las etapas concatenadas del funnel real del piloto (ej. impresión → click → landing → CTA → form completo → pasa prefiltro → show-up V1 → V2 → cierre). Cada negocio tiene su cadena; no copiar una plantilla ajena a ciegas (¿hay 1 call o 2 visitas? ¿form o Calendly?). Elegí la arquitectura en `reference/arquitecturas-funnel.md` antes de modelar: la cadena del funnel sale de ahí, no se inventa etapa por etapa a ojo.

**Paso 2 [LATENT] — Tasas por escenario.** Para cada etapa, 4 columnas: pesimista / benchmark de mercado / realista / optimista. **Cada tasa con fuente citada** (Unbounce, WordStream, Calendly, etc.) o marcada "estimación interna — validar en el piloto". El CPC sale del kw research (planner real), no del benchmark genérico.

**Paso 3 [DET] — Excel con fórmulas vivas.** Correr `generar-cac-tracker.py {ruta-salida.xlsx} {NEGOCIO}` (está en esta carpeta; necesita `openpyxl`), que deja el esqueleto en blanco con tres hojas (`LEEME`, `ESTIMADOS`, `TRACKER`): inputs arriba (spend, CPC, tasas por escenario), cadena multiplicativa con **fórmulas** (cambiar un supuesto recalcula todo), y abajo CAC, LTV, LTV/CAC, margen y la lectura (CPL objetivo, CAC máximo, breakeven, veredicto). Después se cargan las tasas del Paso 2. La hoja `TRACKER` queda para el seguimiento diario real una vez encendido el piloto.

⚠ **Un xlsx escrito con openpyxl y nada más está roto y no te vas a enterar.** La librería no guarda el valor cacheado de las fórmulas ni tipa las celdas: cualquier fórmula que devuelva texto sale sin `t="str"` y **Excel pide reparar el archivo**. LibreOffice lo tolera, porque recalcula al abrir, así que el bug no aparece si solo probás ahí. Y sin valores cacheados, las vistas previas de Gmail, Drive o el visor del sistema muestran todas las celdas vacías: el que lo recibe ve un archivo en blanco. El script ya resuelve las dos cosas: recalcula el archivo con LibreOffice en modo headless y **falla** si alguna fórmula queda sin valor o mal tipada. Sin LibreOffice instalado, avisa y degrada el veredicto a texto fijo: el archivo abre bien, pero las vistas previas salen vacías.

**Paso 4 [LATENT] — Lectura.** Derivar del modelo: **CPL objetivo** (qué CPL hace cerrar el realista), **CAC máximo** tolerable (donde LTV/CAC = 1), **breakeven** (cuántas firmas pagan el piloto), y cuál tasa es la más sensible (dónde mirar primero si el piloto viene flojo).

**Paso 5:** devolver al orquestador LTV/CAC por escenario + CPL objetivo + CAC máximo, para el checkpoint y para que `disenar-experimento` fije umbrales.

## Output esperado

`estimaciones-funnel.md` (embudo + tabla de tasas con fuente + escenarios + lectura accionable) y `CAC-Tracker-{NEGOCIO}.xlsx` con fórmulas vivas. `2.plan-piloto.md § KPIs` con los umbrales numéricos del modelo.

## Success metrics

- 4 escenarios completos, cada tasa con fuente o "estimación interna" explícita (0 números inventados como dato duro).
- LTV/CAC calculado por escenario + veredicto claro (¿cierra en realista?).
- CPL objetivo + CAC máximo + breakeven nombrados con número.
- El xlsx recalcula al cambiar un supuesto (fórmulas, no valores).
- El xlsx abre sin pedir reparación, y su vista previa muestra números, no celdas vacías. Si la validación del generador falla, el archivo no sale.

## Troubleshooting

- **No hay benchmark del rubro:** usar el rango del rubro más cercano y marcarlo; la tasa se valida en el piloto, no se presenta como dato.
- **LTV/CAC < 1 en realista:** parar y avisar antes de seguir a `disenar-experimento`; o se cambia el modelo (ticket, geo, canal) o se descarta.
- **Cambió el precio o la oferta después de modelar:** rehacer la cuenta antes de seguir. El modelo viejo ya no sirve, y con LTV/CAC < 1 se frena igual que la primera vez. Excepción: un piloto que busca aprender y no vender puede seguir con la cuenta en rojo, si eso queda dicho y aprobado.
- **Cadena demasiado optimista:** el subtotal compuesto delata tasas infladas; sanity-checkear el click→firma compuesto contra benchmarks de punta a punta, no solo etapa por etapa.
