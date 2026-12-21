# XeTranslate: traductor simultáneo offline para NVDA

Autor: Héctor J. Benítez Corredera. Licencia: GPL versión 2 o posterior.
Página del proyecto y código fuente: <https://github.com/hxebolax/XeTranslate>

XeTranslate traduce en tiempo real, y sin conexión a Internet, todo lo que NVDA verbaliza: menús, diálogos, páginas web, documentos, mensajes de juegos o de cualquier aplicación. La traducción la hace un núcleo nativo de 64 bits (XeTranslate.dll) con modelos neuronales que se ejecutan en su propio equipo. **El texto nunca sale del ordenador.**

* Versiones de NVDA: 2026.1 y 2027.1 (solo 64 bits).
* Tres familias de modelos, que se pueden combinar:
  * **Firefox Translations** (Mozilla): unos 120 modelos, todos con el inglés. Son los más rápidos y ligeros, y los aconsejados para la traducción simultánea.
  * **OPUS-MT** (Universidad de Helsinki): más de 900 pares de idiomas.
  * **Argos Translate**: 100 pares, todos con el inglés.
* Si no hay un modelo directo, XeTranslate encadena dos a través del inglés (por ejemplo francés → inglés → español).
* Detección automática de idioma integrada, que mejora instalando el detector opcional fastText (176 idiomas, 1 MB).

## Primeros pasos

1. Abra el gestor de modelos: menú de NVDA, Herramientas, XeTranslate, Gestor de modelos (o NVDA+Control+Mayúsculas+X y después M).
2. En la lista **Modelos** verá los modelos recomendados para traducir a su idioma. Muévase con las flechas y marque con **Espacio** los que quiera, por ejemplo «inglés → español» de Firefox. Marque también «Detección de idioma (176 idiomas)».
3. Pulse **Descargar marcados** (Alt+G). Puede seguir trabajando: NVDA le avisará cuando cada modelo quede instalado.
4. Active la traducción con **NVDA+Control+Mayúsculas+T**. Oirá un pitido agudo y «Traducción simultánea activada». Vuelva a pulsarlo para desactivarla.

En cualquier ventana del complemento, **Control+H** explica para qué sirve el control enfocado, qué cambia si lo modifica y qué valor se aconseja.

## Teclas

Teclas directas (se pueden cambiar en Preferencias, Gestos de entrada, categoría «XeTranslate»):

* **NVDA+Control+Mayúsculas+T**: activar o desactivar la traducción simultánea.
* **NVDA+Control+Mayúsculas+X**: capa de órdenes. Tras el pitido corto, pulse una letra:
  * **T**: activar o desactivar la traducción.
  * **O**: siguiente idioma de origen instalado (incluye «Automático»).
  * **D**: siguiente idioma de destino instalado.
  * **I**: intercambiar origen y destino.
  * **R**: repetir el último texto original. **U**: repetir la última traducción.
  * **S**: traducir el texto seleccionado. **C**: traducir el portapapeles.
  * **M**: gestor de modelos. **A**: opciones.
  * **E**: estado, idiomas y modelo en uso.
  * **P**: modo de la aplicación actual (general, siempre traducir o nunca traducir).
  * **L**: detectar el idioma del último texto original.
  * **H**: lista de estas teclas.

Cualquier otra tecla sale de la capa con un pitido grave.

## Listas del complemento

Todas las listas (modelos, descargas y glosario) funcionan igual:

* **Flechas arriba y abajo**: cambiar de fila.
* **Flechas izquierda y derecha**: leer la columna anterior o la siguiente de la fila actual.
* **Control+1 a Control+9**: leer directamente esa columna.
* **Espacio**: marcar o desmarcar la casilla (en la lista de modelos). Espacio nunca abre nada.
* **Control+A** marca todo y **Control+Mayúsculas+A** desmarca todo.
* **Intro**: la acción principal (en Modelos, la información; en Descargas, el detalle del error).
* **Tecla Aplicaciones** (o Mayúsculas+F10) en Descargas: menú con las acciones posibles.

Qué se dice al moverse por columnas (número de fila, nombre de la columna, contenido) se elige en Opciones, **Configurar listas y columnas**. Ahí también se eligen las columnas visibles del gestor de modelos y su orden.

## Gestor de modelos

El gestor es una ventana no modal: puede cerrarla y las descargas continúan.

* **Origen**, **Destino**, **Proveedor**, **Mostrar** y **Buscar** filtran la lista. «Recomendados e instalados» muestra, por cada par y proveedor, la mejor opción para empezar.
* Columnas de **Modelos**: par de idiomas, proveedor, versión, tamaño de la descarga, estado y calidad chrF (solo OPUS-MT la publica).
* Estados: «Instalado», «Disponible», «En cola», «Descargando 45 %», «Convirtiendo», «No compatible» (con el motivo). La **Zona de resumen** indica cuántos hay y marcados, y si el par filtrado «requiere dos modelos».
* **Descargar marcados** (Alt+G) y **Quitar marcados** (Alt+Q) trabajan por lotes; sin marcas, actúan sobre el modelo enfocado. Quitar pide confirmación.
* **Cancelar descargas** (Alt+C), **Actualizar catálogo** (Alt+U), **Información** (Alt+I o Intro), **Usar como preferido** (Alt+F), **Verificar** (Alt+V), **Exportar** (Alt+X) e **Importar** (Alt+T, paquetes «.xtmodel» para equipos sin Internet).

### Descargas y tareas

La lista **Descargas y tareas** (Alt+Y) muestra todas las descargas: en curso, en cola, en pausa, con error y completadas, con su progreso, velocidad y tiempo restante. Los botones solo se activan cuando tienen sentido para la descarga enfocada:

* **Pausar** (Alt+S): detiene la descarga conservando lo ya descargado.
* **Reanudar** (Alt+N): continúa desde donde se quedó una descarga en pausa, cancelada o con error. Si el servidor no permite continuar, empieza de nuevo automáticamente. En los modelos de Firefox, los archivos ya completos y verificados no se vuelven a descargar.
* **Detalle del error** (Alt+D o Intro): explica qué falló y qué hacer (sin conexión, falta de espacio, archivo dañado, recurso retirado...).
* **Limpiar historial** (Alt+H): quita de la lista las completadas, las que tienen error o están canceladas, las que están en pausa o todas las terminadas. No borra modelos instalados.

Los modelos se guardan en la carpeta de configuración de NVDA (subcarpeta «xeTranslate»), así que no se pierden al actualizar el complemento.

## Opciones

Menú de NVDA, Preferencias, Opciones, categoría «XeTranslate (traductor)». Cada opción tiene su ayuda con Control+H.

* **Idioma de origen**: «Automático (detectar)» o un idioma fijo. Con un idioma fijo, lo que ya esté claramente en el idioma destino se conserva.
* **Idioma de destino**: por defecto, el de la interfaz de NVDA.
* **Si no se detecta el idioma, suponer**: para textos muy cortos o ambiguos. Por defecto se conserva el original.
* **Activar la traducción al iniciar NVDA**, **Detectar idiomas mezclados frase a frase**, **Conservar lo que ya está en el idioma destino**, **No traducir roles y estados que NVDA ya dice en su idioma**, **Cambiar la voz al idioma destino**, **Traducir la lectura continua**, **Mostrar la traducción en braille** (desactivado: el braille queda intacto), **Pitidos al activar y desactivar** y **Permitir conexión a Internet para descargar modelos** (si se desactiva, XeTranslate no usa la red).
* **Umbral de confianza de la detección**, **Letras mínimas para traducir un texto**, **Tiempo máximo de espera** (si una traducción tarda más, se lee el original) y **Espera síncrona** (0 por defecto: NVDA nunca se bloquea esperando).
* Botones: **Gestor de modelos**, **Opciones avanzadas** (haz de búsqueda, hilos, traducciones simultáneas, modelos en memoria, caché, rutas con pivote, familia preferida, descargas simultáneas y avisos), **Perfiles por aplicación**, **Términos fijos (glosario)** y **Configurar listas y columnas**.

## Cómo funciona la traducción simultánea

Cuando NVDA va a hablar, XeTranslate recibe el texto antes que el sintetizador. Si la traducción ya está en la memoria, se dice al instante. Si no, la voz original se aplaza unas milésimas mientras la DLL traduce en segundo plano, y después se dice la traducción en el mismo orden y con todas las pausas, cambios de tono e índices de lectura continua. Pulsar Control, cambiar de foco o cualquier otra cancelación de la voz descarta lo pendiente: nunca reaparece un mensaje cancelado. Si algo falla o tarda demasiado, se lee el original una sola vez.

Nunca se traducen los campos de contraseña, el deletreo letra a letra, la propia interfaz de NVDA y sus complementos, ni nada en el escritorio seguro.

## Privacidad

* La traducción y la detección son completamente locales.
* Solo «Actualizar catálogo» y las descargas conectan con los servidores oficiales de los proveedores (Mozilla, Universidad de Helsinki, Argos, GitHub y Facebook para fastText), siempre por HTTPS y nunca con su texto. Los archivos de Firefox se comprueban con las sumas SHA-256 que publica Mozilla.
* No se guardan registros de lo traducido. La caché de traducciones vive solo en memoria.

## Licencias

XeTranslate es software libre: Copyright (C) 2026 Héctor J. Benítez Corredera, bajo la GNU GPL versión 2 o posterior (la misma familia de licencias que NVDA). Los componentes de terceros y sus licencias están en AVISOS_TERCEROS.txt, y en el menú Herramientas, XeTranslate, «Acerca de XeTranslate».

Los modelos no se incluyen; se descargan desde sus autores:

* Firefox Translations (Mozilla): MPL 2.0.
* OPUS-MT (Helsinki-NLP, Tatoeba Challenge): CC-BY 4.0. Cite: Tiedemann y Thottingal, «OPUS-MT — Building open translation services for the World», EAMT 2020.
* Argos Translate: licencia y atribución en el README de cada paquete (botón Información).
* fastText lid.176: CC BY-SA 3.0 (Facebook AI Research).

## Solución de problemas

* **No se traduce nada**: con la capa y la letra E compruebe que la traducción está activada y que hay un modelo para sus idiomas. Con origen automático y textos muy cortos, instale el detector fastText o elija un idioma en «Si no se detecta el idioma, suponer».
* **Un modelo aparece como «No compatible»**: los OPUS-MT «tiny» usan un decodificador que aún no se admite en esa familia. Elija otro modelo para el par (normalmente hay uno de Firefox u OPUS-MT).
* **Una descarga falla**: sitúese en ella, pulse Detalle del error y siga la indicación; casi siempre basta con Reanudar.
* **NVDA va lento**: use modelos de Firefox, reduzca «Modelos cargados a la vez» o evite las variantes «big».
* **Si NVDA dejase de responder**: reinícielo sin complementos (menú Salir, «Reiniciar con complementos desactivados», o mantenga pulsada Mayúsculas al iniciar NVDA) y desactive XeTranslate en la tienda de complementos.
