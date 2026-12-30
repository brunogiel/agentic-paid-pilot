---
name: research-mercado
description: >-
  Etapa 1 del playbook lanzar-piloto. Evalúa si un vertical/negocio merece un piloto: checklist de mercado de 9 criterios + scoring, análisis competitivo (lenses + posiciones sin ocupar + mapa de players) y síntesis "3 movimientos". Usar cuando el usuario diga "research de mercado de X", "¿vale la pena este vertical?", "scoreá el negocio X", "competitive de X", "qué slot está vacante en X", "los 3 movimientos para X". Consume tu checklist de criterios de negocio + tu caja de frameworks. Toma como insumo los outputs de las otras 3 skills de research (kw, swipe, sizing). Escribe 1.research.md. NO arma campañas ni landings.
---

# Etapa 1 · research-mercado — ¿avanza o no?

Decide si el vertical merece un piloto y deja las bases para construirlo. Es el corazón del veredicto: si el checklist no da AVANZAR, no se gasta en las etapas 2-3. Es el `1.research.md` + `competitive-brief.md` del proyecto (reemplazá con tu propia corrida de referencia).

## Parámetros
- `NEGOCIO`, `MERCADO/GEO`, `IDIOMA(S)` (del kickoff).
- Insumos de las skills hermanas (si ya corrieron): swipe de ads, sizing de audiencias, kw research. Si no, esta skill los puede pedir o correr inline.

## Archivos / cosas que toca

| Qué | Acción |
|---|---|
| `{NEGOCIO}/1.research.md` | **Escribe** (secciones checklist, competitive, síntesis, audiencias, benchmarks) |
| `{NEGOCIO}/workspace/research/competitive-brief.md` | **Escribe** (perfiles por player) |
| tu checklist de criterios de negocio | **Lee** (los 9 criterios del checklist + método 0→1) |
| tu caja de frameworks | **Lee** (framework por capa, si hace falta) |
| `workspace/research/competitor-ads-swipe.md` + `*-audiences.md` + `*-kw-*.md` | **Lee** (insumos de las skills hermanas) |

## Flujo

**Paso 0 [LATENT] — ¿El negocio ya existe?** Preguntale al operador si el negocio ya tiene web, ficha de Google, redes o reseñas. Si no tiene, salteá este paso. Si tiene, relevá: qué aparece al buscar el nombre (y nombre + ciudad), homónimos, la ficha de Google (reclamada o no, reseñas, puntaje), las redes (seguidores, última publicación) y la web actual (si anda en el celular, qué CTA tiene, si está indexada). Va a `1.research.md § Huella propia`, con URLs. El piloto parte de lo que ya hay: una cuenta con seguidores o reseñas juega a favor; una ficha que tiene un homónimo o un competidor, en contra.

**Paso 1 [LATENT] — Checklist de mercado (9 criterios).** Correr los 9 criterios de tu checklist de criterios de negocio (canal digital · fragmentación · slot · unit economics · compound/asimetría · mercado estable · no-VCs · escalabilidad · AI). Para cada uno: ✅/⚠️/❌ + nota + next step. Cerrar con "**X/9 → AVANZAR / NO**". Los ⚠️/❌ no bloquean: se validan en el piloto, pero se nombran.

**Paso 2 [LATENT][FANOUT] — Competitive.** Identificar los players del mercado (web search + el swipe de ads como insumo). Si hay >5 players relevantes, spawnear un `Agent` por player (o por grupo) con prompt autocontenido y retorno JSON `{player, tipo, pricing, diferenciador, threat}`; el padre arma el mapa. Producir: lenses de análisis (2-3 ejes que importan en este mercado), **posiciones sin ocupar**, posiciones gastadas (clichés a evitar), mapa de players. Detalle a `competitive-brief.md`, resumen a `1.research.md`.

⚠ **El `threat` que devuelve cada subagente no es comparable entre players.** Cada uno puntúa sin
ver a los otros, así que cada uno calibra su propia escala y el ranking no se sostiene. Dos formas
de arreglarlo, en orden:
- **Default:** los subagentes devuelven `{player, tipo, pricing, diferenciador, evidencia}` **sin**
  `threat`, y el padre puntúa los N players de una sola vez, con todos los perfiles a la vista. Una
  sola escala, un solo juez.
- *[opcional]* Con una key de typesafe, `python3 ../scripts/clasificar.py --items players.jsonl
  --pack ../scripts/preguntas/players.json --var SERVICIO="…" --var CLIENTE="…" --salida
  clasif-players.csv`: un `score` por player contra una rúbrica fija, comparable porque cada llamada
  se mide contra el mismo texto. El perfil en prosa lo sigue escribiendo el subagente.
  Ver [`reference/clasificar-con-jev.md`](../reference/clasificar-con-jev.md).

Lo que nunca va: que cada subagente traiga su propio número de amenaza y el padre los ordene como
si fueran la misma escala.

**Paso 2b [DET] — Señales de la web de cada player.** Con la lista en un JSON (`[{"nombre", "links"}]`), correr `python3 scripts/senales_players.py competidores.json --salida senales.json`. Lee portada y página de precios, sin costo, y anota si mide avisos en Meta o Google, si muestra precio, casos, prueba gratis y si busca gente. Cada señal lleva su frase y su URL.
- **Leer las frases del JSON antes de pasarlas al mapa.** «Precio» puede ser el de un producto o una cifra de un caso. El precio del mapa lo sigue poniendo quien lee.
- **Tener el código de avisos no prueba que hoy pauten:** es una pista para volver a mirar la Biblioteca de Meta. Sirve sobre todo con los que figuran «no visto».
- **Vacío es «no visto», nunca «no tiene».**

**Paso 3 [LATENT] — Síntesis "3 movimientos".** Destilar todo en los 3 movimientos que nadie está haciendo bien hoy y que el piloto va a explotar. Es el output más accionable de la etapa.

**Paso 4 [LATENT] — Audiencias + benchmarks.** Volcar a `1.research.md` el targeting pagado (Google signals + Meta targeting, alimentado por la skill de sizing) y los benchmarks de paid del rubro (CPL, CR, close rate, CAC/LTV estimados con fuente).

**Paso 4.5 [LATENT] — Canal.** Contestar las preguntas de [`reference/elegir-canal.md`](../reference/elegir-canal.md) con lo que dio el research y escribir en `1.research.md § Canal recomendado` un canal principal y uno de respaldo, con el porqué. Es una recomendación: decide el usuario.

**Paso 5:** devolver el veredicto (AVANZAR/no + los 3 movimientos + el canal recomendado) al orquestador para el checkpoint.

## Output esperado

`1.research.md` poblado: checklist con veredicto, competitive (lenses + posiciones sin ocupar + mapa), 3 movimientos, audiencias, benchmarks. `competitive-brief.md` con perfiles por player.

## Success metrics

- Los 9 criterios evaluados con ✅/⚠️/❌ + veredicto explícito AVANZAR/NO (no "parece bien").
- ≥3 movimientos accionables + ≥1 posición sin ocupar identificada.
- Competitive con ≥5 players mapeados y el threat más alto nombrado.
- Benchmarks de paid con fuente citada (no inventados).

## Troubleshooting

- **No delegar conteo/scoring masivo al LLM:** el juicio por player es [LATENT], pero si hay que rankear N players por una métrica, que el padre lo ordene determinístico sobre los JSON de los sub-agentes (principio: nunca combinatoria al LLM).
- **Benchmarks sin fuente = no van.** Si no hay dato del rubro, marcar "estimación interna — validar en el piloto", no presentarlo como dato duro.
- **Si el checklist da NO o muy flojo:** parar y avisar al usuario antes de seguir a Etapa 2; el playbook no empuja un vertical que no pasa el filtro.
