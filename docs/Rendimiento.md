# Rendimiento medido

Fecha: 2026-12-21. Equipo: Intel Core i9-12900K (AVX2, sin AVX-512), Windows 11 Pro x64, Python 3.13.13 x64. Modelo: `opusmt:eng-spa/opus-2021-02-19` (transformer 6-6, int8). Script: `scripts/benchmark.py` (reloj monotónico `perf_counter`). Datos completos: `docs/benchmark.json`.

## Una réplica (configuración por defecto)

| Medida | Resultado | Objetivo |
|---|---|---|
| Carga en frío del modelo | 119 ms | — |
| RAM privada del proceso Python con el modelo cargado | 114 MB (128 MB tras las pruebas) | < 250 MB |
| Controles cortos sin caché (p50 / p95 / p99) | — / 21,8 ms / — | p95 < 50 ms |
| Frases de diez palabras sin caché (p95) | 93,7 ms | p95 < 120 ms |
| Caché llena (p95) | 0,54 ms | p95 < 2 ms |
| Coste de una llamada ctypes trivial | 0,33 µs | — |
| Espera en cola del modo asíncrono (p95) | 0,04 ms | — |
| Rendimiento con 1, 2 y 4 clientes | 10,1 frases/s (la réplica única serializa) | — |

## Dos réplicas (`inter_threads = 2`)

| Medida | Resultado |
|---|---|
| RAM privada con el modelo cargado | 130 MB |
| Controles sin caché p95 | 42,6 ms |
| Frases de diez palabras p95 | 120,6 ms |
| Rendimiento con 2 y 4 clientes | 21,4 frases/s |

## Comparación de familias (una réplica, en→es, mismas frases)

| Familia y modelo | Carga en frío | RAM privada con el modelo | Controles p95 | Frases de 10 palabras p95 | Caché p95 | Frases/s con 4 clientes |
|---|---|---|---|---|---|---|
| Firefox `en-es@3.0-base-memory` (motor Marian propio, int8) | 121 ms | 75 MB | 31,3 ms | 74,2 ms | 0,39 ms | 75,5 |
| OPUS-MT `eng-spa/opus-2021-02-19` (CTranslate2 int8) | 120 ms | 118 MB | 21,9 ms | 102,5 ms | 0,55 ms | 10,8 |
| Argos `en-es@1.0` (CTranslate2 int8) | 195 ms | 140 MB | 33,6 ms | 86,7 ms | 0,24 ms | 13,5 |

El motor de Firefox atiende varios hilos a la vez sobre los mismos pesos, por eso escala con los clientes; CTranslate2 serializa por réplica.

### Medianas de la versión 1.1.3 (2026-12-22, mismo equipo)

Frases como las que dice NVDA, sin caché. Los márgenes son los de varios pares de idiomas o repeticiones.

| Familia o modelo | Mediana |
|---|---|
| OPUS-MT «tiny» (CTranslate2) en→es, es→ca | 7 ms |
| Firefox | 17 ms |
| Argos | 31 ms |
| OPUS-MT «tiny» con SSRU (motor Marian) | 37 a 56 ms |
| HPLT | 38 ms |
| Softcatalà | 40 a 52 ms |
| OPUS-MT | 47 ms |
| SMaLL-100 | 140 a 250 ms |
| M2M-100 | 360 a 430 ms |
| NLLB-200 | 590 a 640 ms |

El complemento mide lo mismo en cada equipo con «Medir la velocidad de los modelos».

## Estrés

`xt_pruebas estres en es 200`: 4 hilos × 200 trabajos asíncronos, un tercio cancelados: 532 traducciones, 268 cancelaciones, 0 errores, 0 trabajos retenidos al terminar, 119 MB de RAM privada, latencia p95 104 ms.

## Tamaños

| Elemento | Tamaño |
|---|---|
| XeTranslate.dll | 17,3 MiB (18 169 344 bytes) |
| Complemento .nvda-addon comprimido | 4,7 MiB |
| Descarga OPUS-MT en-es (Marian original) | 276 MiB |
| Instalado OPUS-MT en-es (int8) | 81,7 MiB |
| Descarga / instalado Argos en-es 1.0 | 83 MiB / 91 MiB |
| fastText lid.176 | 0,9 MiB |
| Detector preciso (ELD + fastText): descarga / instalado | 14,9 MiB / 23 MiB |
| Descarga / instalado Firefox en-es base-memory (zstd) | 23 MiB / 35 MiB |
| Descarga / instalado Firefox az-en tiny | 15 MiB / 22 MiB |
| XeTranslate.dll con las tres familias | 17,7 MiB |

## Detección de idioma (1.1.5)

Aciertos con textos que no se usaron para ajustar los pesos (57 946; noruegos, bosnio y croata, e indonesio y malayo cuentan como uno):

| Textos | 1.1.4 con fastText pequeño | 1.1.5 con detector preciso |
|---|---|---|
| Interfaz de NVDA, hasta 22 caracteres (32 idiomas) | 64,8 % | 79,3 % |
| Interfaz de NVDA, de 23 a 60 | 87,7 % | 93,3 % |
| Interfaz de NVDA, de 61 a 300 | 95,9 % | 98,4 % |
| Palabras sueltas | 61,2 % | 81,4 % |
| Pares de palabras | 77,7 % | 93,4 % |
| Frases cortas (Tatoeba, 50 idiomas) | 88,5 % | 97,6 % |
| Frases (Lingua) | 96,2 % | 98,1 % |

Tiempo por texto desde Python, con una sola medida a la vez: 37 µs con la 1.1.4 y 47 µs con el preciso. Memoria: unos 23 MiB más.

Las listas de frases y palabras son las que publica el autor de ELD; la interfaz de NVDA es independiente de todos los modelos.
La ventaja de partida del gallego sí se eligió mirando estos textos, de modo que su cifra es algo optimista.
Punto débil: el gallego muy corto se sigue confundiendo con el español y el portugués (en textos de hasta 60 caracteres, ninguno de los probados pasa del 41 %).

## Párrafos: frases a la vez y voz por frases (1.1.6)

Párrafo de diez frases (510 caracteres), Firefox en→es, sin caché, i9-12900K con otras tareas en marcha; mediana de 8 medidas:

| Frases a la vez (`sentence_threads`) | Primera frase lista | Párrafo entero |
|---|---|---|
| 1 (como la 1.1.5) | 53 ms | 436 ms |
| 2 | 62 ms | 308 ms |
| 4 (automático en este equipo) | 58 ms | 181 ms |
| 6 | 66 ms | 130 ms |

Hasta la 1.1.5 el silencio era el del párrafo entero; con la voz por frases es el de la primera. Un texto de una sola frase tarda lo mismo que antes. Las traducciones y sus puntuaciones son idénticas con cualquier número de hilos (`tests/python/test_v116_dll.py`).

## Notas

* Las medidas son de traducción hasta el texto devuelto; no incluyen el tiempo del sintetizador (no se midió el inicio acústico).
* Cuello de botella de las frases largas: decodificación secuencial en un solo hilo por frase (sin OpenMP); desde la 1.1.6 un texto de varias frases sí se reparte entre hilos. Mejoras posibles: haz 1 (ya por defecto), modelos más pequeños o una compilación con un *threadpool* propio para oneDNN.
* El reposo no consume CPU: los hilos esperan en variables de condición y el temporizador del complemento solo corre con traducciones pendientes.
