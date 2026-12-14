## Evals

La batería de evaluación usa solo DeepEval (`tests/evaluacion/`), con 5 casos de `docs/casos_de_prueba.md` y tres métricas con umbral 0.7: Contextual Recall, Faithfulness y un GEval propio ("Aplicación correcta de la política") que mira el JSON completo.

```
pytest -m evaluacion
pytest -m "not evaluacion and not integracion"
```

Las evals necesitan Upstash y la clave del proveedor porque el juez es un LLM. Los resultados se corrieron caso por caso y se guardaron en `docs/`.

## Modelos usados y dónde ver los resultados

Cada archivo guarda arriba el proveedor, el agente y el juez, después una lista `observaciones` con lo que se notó al correr, y al final las `corridas` con puntajes y motivos de cada métrica.

| Archivo | Agente (actúa) | Juez (evalúa) |
|---|---|---|
| [docs/resultados_evals_deepeval_gemini.json](docs/resultados_evals_deepeval_gemini.json) | `gemini-3.5-flash-lite` | `gemini-3.1-flash-lite` |
| [docs/resultados_evals_deepeval_ollama.json](docs/resultados_evals_deepeval_ollama.json) | `qwen2.5:7b` | `qwen2.5:3b` |

Agente y juez son siempre modelos distintos del mismo proveedor, y el juez es el más chico. Hay varias corridas de los casos 3 y 4 en Gemini porque cada una corresponde a un ajuste (k fijo, resultado esperado corregido); para comparar vale la última de cada caso.

Última corrida de cada caso (Recall / Faithfulness / GEval):

| Caso | Gemini | Ollama |
|---|---|---|
| 1. Devolución fuera de plazo con garantía vigente | 1.0 / 0.86 / 0.9 | fallback, no se evaluó |
| 2. Garantía de por vida inexistente | 1.0 / 0.83 / 1.0 | 0.86 / 0.62 / 0.0 |
| 3. Reclamo mixto de envío y facturación | 0.0 / 1.0 / 1.0 | 0.0 / 0.0 / 0.2 |
| 4. Producto defectuoso con riesgo de seguridad | 1.0 / 1.0 / 1.0 | 0.0 / 0.0 / 0.0 |
| 5. Consulta informativa de nota de crédito | 1.0 / 1.0 / 1.0 | 0.0 / 0.0 / 0.2 |

Para leer estos números hay que tener en cuenta lo que dicen las observaciones de cada archivo:
- **Gemini:** el agente resolvió los 5 casos al primer intento. El 0.0 de Recall del caso 3 es un error del juez: la Sección 1.1 sí estaba recuperada y el propio motivo lo reconoce. En el caso 3 se acordó que derivar a un operador humano alcanza, sin analizar la demora.
- **Ollama:** `qwen2.5:7b` no llamó a `buscar_politica` en los casos 3, 4 y 5, y todos los casos necesitaron 2 intentos de generación. El juez `qwen2.5:3b` da motivos contradictorios, así que sus puntajes solo sirven como referencia. Ollama no se volvió a correr.

## Qué nos hubiera gustado mejorar

- **Integrar LangSmith** para ver las trazas del grafo (qué buscó el agente, qué rechazó el validador y por qué).Las trazas ayudarían a depurar casos como el de Qwen repitiendo búsquedas.
- **Hacer el flujo más robusto:**
  - Quitar duplicados en `documentos_recuperados`. Hoy junta lo que devuelve cada búsqueda sin deduplicar, y un caso llegó a registrar 35 secciones siendo solo 8 distintas.
  - En el script de corridas, reintentar solo la métrica que falla por un 503 del juez, en vez de perder la corrida entera.
- **Ajustar el prompt** para que en reclamos con más de una categoría el JSON refleje todas, no solo la principal.
- **Medir la variación**: cada caso se corrió una vez por configuración; repetir cada uno varias veces mostraría cuánto cambia el resultado entre corridas.
