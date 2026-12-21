# XeTranslate: traductor simultáneo offline para NVDA

Autor: Héctor J. Benítez Corredera. Licencia: GPL versión 2 o posterior.
Página del proyecto y código fuente: <https://github.com/hxebolax/XeTranslate>

XeTranslate traduce en tiempo real, y sin conexión a Internet, todo lo que NVDA verbaliza: menús, diálogos, páginas web, documentos, mensajes de juegos o de cualquier aplicación. La traducción la hace un núcleo nativo de 64 bits (XeTranslate.dll) con modelos neuronales que se ejecutan en su propio equipo. **El texto nunca sale del ordenador.**

## Requisitos

* Windows 10 u 11 de 64 bits.
* NVDA 2026.1 o 2027.1 de 64 bits.
* Espacio en disco para los modelos: entre 22 y 300 MB por modelo según la familia (los de Firefox ocupan unos 35 MB).
* Memoria: unos 40 MB por cada modelo de Firefox cargado; unos 100 MB por cada modelo de OPUS-MT o Argos.
* Conexión a Internet solo para descargar los modelos.

## Qué incluye

* Traducción simultánea de la voz de NVDA, sin bloquear NVDA.
* Tres familias de modelos que se pueden combinar:
  * **Firefox Translations** (Mozilla): unos 120 modelos, todos con el inglés. Los más rápidos y ligeros; aconsejados para la traducción simultánea.
  * **OPUS-MT** (Universidad de Helsinki): más de 900 pares de idiomas.
  * **Argos Translate**: 100 pares, todos con el inglés.
* Rutas encadenadas: si no hay un modelo directo, se traduce a través del inglés (por ejemplo francés → inglés → español).
* Detección automática del idioma, también frase a frase en textos mixtos, con un detector opcional de 176 idiomas.
* Gestor de modelos con casillas, filtros, descargas por lotes que se pueden pausar, reanudar y cancelar, verificación, exportación e importación.
* Traducción de la selección y del portapapeles, con la opción de verla en un diálogo junto al original y de copiarla.
* «Escribir traducido»: escriba en su idioma, elija el idioma de destino y la traducción se pega en el campo donde estaba (un chat, un correo, un formulario).
* **Traducción de archivos completos** con progreso y cancelación, conservando el formato: libros EPUB y FB2, Word, OpenDocument, RTF, PowerPoint, Excel, páginas web, subtítulos, archivos de localización y más (más de 60 extensiones), sin programas externos.
* **Traducir un texto largo**: escriba, pegue o abra un texto, tradúzcalo con progreso y guarde la traducción con formato (Word, OpenDocument, RTF, HTML, EPUB, Markdown o texto).
* Sonidos al activar y desactivar, y un aviso sonoro mientras se traduce un texto largo.
* Perfiles por aplicación, glosario de términos fijos y configuración de las listas.
* Ayuda con **Control+H** en todas las opciones.
* Interfaz en español e inglés, traducible a otros idiomas.

## Primeros pasos

1. **Asigne sus teclas.** XeTranslate no trae ninguna tecla asignada, para no chocar con NVDA ni con otros complementos. Vaya a menú de NVDA, Herramientas, XeTranslate, «Asignar teclas (gestos de entrada)» y asigne al menos «Activa o desactiva la traducción simultánea» y «Capa de órdenes de XeTranslate». El apartado «Asignar teclas» explica cómo. Mientras tanto, todo se puede hacer desde el menú.
2. **Descargue un modelo.** Menú de NVDA, Herramientas, XeTranslate, Gestor de modelos. Marque con **Espacio** «inglés → español» de Firefox (o el par que necesite) y «Detección de idioma (176 idiomas)», y pulse **Descargar marcados** (Alt+G). Puede seguir trabajando: NVDA avisará cuando termine.
3. **Active la traducción** con la tecla que haya asignado, o desde el menú Herramientas, XeTranslate, «Activar o desactivar la traducción simultánea». Oirá el sonido de activación y «Traducción simultánea activada».

## Menú del complemento

Menú de NVDA (NVDA+N), Herramientas, XeTranslate:

* **Activar o desactivar la traducción simultánea.**
* **Escribir traducido...**: abre el diálogo para escribir un texto y pegarlo traducido en el campo que tenía el foco (apartado «Escribir traducido»).
* **Traducir un archivo...**: traduce un archivo completo a otro idioma (apartado «Traducir un archivo»).
* **Traducir un texto largo...**: escribir, pegar o abrir un texto, traducirlo y guardarlo con formato (apartado «Traducir un texto largo»).
* **Gestor de modelos...**
* **Opciones...**: abre la categoría de XeTranslate en las opciones de NVDA.
* **Asignar teclas (gestos de entrada)...**: abre el diálogo Gestos de entrada de NVDA.
* **Buscar actualizaciones...**: comprueba si hay una versión nueva del complemento y si hay traducciones o manuales nuevos (apartado «Actualizaciones»).
* **Documentación**: este manual.
* **Invítame a un café si te gusta mi trabajo**: abre en el navegador la página de donaciones del autor.
* **Acerca de XeTranslate...**: versión, autor, licencia, componentes y licencias de los modelos.

## Asignar teclas

1. Abra Herramientas, XeTranslate, «Asignar teclas (gestos de entrada)», o menú de NVDA, Preferencias, Gestos de entrada.
2. En el campo **Filtrar por**, escriba «XeTranslate». Aparece la categoría «XeTranslate (traductor simultáneo)».
3. Elija una orden, pulse **Añadir** y pulse la combinación de teclas que quiera. Confirme el tipo de distribución si NVDA lo pregunta.
4. Pulse **Aceptar** para guardar.

Combinaciones sugeridas, libres en NVDA de serie (compruebe que no las usa otro complemento):

* NVDA+Control+Mayúsculas+T para activar o desactivar la traducción.
* NVDA+Control+Mayúsculas+X para la capa de órdenes.

Órdenes disponibles (todas sin tecla de fábrica):

* **Activa o desactiva la traducción simultánea.**
* **Capa de órdenes de XeTranslate**: tras pulsarla oirá el sonido de apertura; después pulse una letra (lista más abajo).
* **Cambia al siguiente idioma de origen instalado** (incluye «Automático»).
* **Cambia al siguiente idioma de destino instalado.**
* **Intercambia los idiomas de origen y destino.**
* **Repite el último texto original antes de traducirlo.**
* **Repite la última traducción.**
* **Traduce el texto seleccionado.**
* **Traduce el texto del portapapeles.**
* **Abre el gestor de modelos.**
* **Abre las opciones.**
* **Anuncia el estado de la traducción**, los idiomas y el modelo en uso.
* **Cambia el modo de traducción para la aplicación actual**: según la configuración general, siempre o nunca.
* **Detecta el idioma del último texto original.**
* **Escribe un texto en su idioma y lo pega traducido en el campo enfocado.**
* **Traduce un archivo completo (libros, documentos, subtítulos...) a otro idioma.**
* **Abre el diálogo para escribir o pegar un texto largo, traducirlo y guardarlo con formato.**
* **Muestra las teclas de la capa de órdenes.**

### Capa de órdenes

Si asigna una tecla a la capa, no necesita una tecla para cada orden. Pulse la tecla de la capa y después:

* **T**: activar o desactivar la traducción.
* **O**: siguiente idioma de origen instalado. **D**: siguiente idioma de destino instalado.
* **I**: intercambiar origen y destino.
* **R**: repetir el último texto original. **U**: repetir la última traducción.
* **S**: traducir la selección. **C**: traducir el portapapeles.
* **M**: gestor de modelos. **A**: opciones.
* **E**: estado, idiomas y modelo en uso.
* **P**: modo de la aplicación actual (general, siempre traducir o nunca traducir).
* **L**: detectar el idioma del último texto original.
* **W**: escribir traducido.
* **F**: traducir un archivo.
* **X**: traducir un texto largo.
* **H**: ayuda de la capa: una ventana con una tecla por línea, que se recorre con las flechas o por elementos de lista.

Cualquier otra tecla sale de la capa con el sonido de cierre; pulsar otra vez la tecla de la capa también la cierra.

## Traducir la selección y el portapapeles

Con las órdenes «Traduce el texto seleccionado» (letra S de la capa) y «Traduce el texto del portapapeles» (letra C), XeTranslate dice «Traduciendo...» y después la traducción. Si el texto es largo y tarda, suena un aviso suave que se repite hasta que termina (se puede desactivar en las opciones). Estas traducciones usan los idiomas de origen y destino de las opciones.

En Opciones, «Herramientas de texto», puede elegir además:

* **Mostrar en un diálogo la traducción de la selección** y **del portapapeles**: en lugar de solo decirla, se abre un diálogo con el **texto original** y la **traducción** en campos de solo lectura, que puede recorrer con las flechas. Tiene también **Idioma de destino** y **Volver a traducir** para traducir el original a otro idioma, **Copiar traducción**, **Copiar original** y **Cerrar** (o Escape).
* **Copiar también la traducción al portapapeles**: deja la traducción en el portapapeles, lista para pegarla donde quiera.

## Escribir traducido

Para escribir en un idioma que no domina, por ejemplo en un chat en inglés:

1. Sitúese en el campo donde quiere escribir (el cuadro de mensaje del chat, un correo, un formulario).
2. Pulse la tecla que haya asignado a «Escribe un texto en su idioma y lo pega traducido en el campo enfocado», la letra W de la capa, o use Herramientas, XeTranslate, «Escribir traducido...».
3. En **Texto que quiere escribir**, escriba en su idioma. Intro añade una línea nueva.
4. Compruebe el **Idioma de origen** (Automático lo detecta) y elija el **Idioma de destino**. Se recuerda para la próxima vez; la primera vez se propone el inglés si está instalado.
5. Si quiere revisar la traducción antes de enviarla, pulse **Ver traducción**: aparece en **Vista previa de la traducción** y NVDA la lee.
6. Pulse **Aceptar (traducir y pegar)** o Control+Intro. El diálogo se cierra, el foco vuelve al campo y la traducción se pega en él. Después solo tiene que enviarla.

Detalles:

* Para pegar, XeTranslate usa el portapapeles y Control+V, como haría usted. Con la opción «Restaurar el portapapeles después de pegar un texto escrito» (activada por defecto), después vuelve a dejar lo que tenía antes en el portapapeles, si era texto.
* Si el foco no estaba en un campo de texto, o no se puede volver a él, no se pega nada: la traducción queda en el portapapeles y NVDA lo avisa.
* Esta traducción traduce siempre lo escrito, aunque crea que ya está en el idioma de destino.
* Necesita un modelo del idioma en que escribe al idioma de destino, directo o a través del inglés (por ejemplo, español → inglés).

## Traducir un archivo

Traduce un archivo completo a otro idioma y crea un archivo nuevo del mismo formato, con su estructura y su formato: estilos, títulos, tablas, imágenes, tiempos de los subtítulos, claves de los archivos de localización... El original nunca se modifica.

1. Abra Herramientas, XeTranslate, «Traducir un archivo...», o use la letra F de la capa o la tecla que haya asignado.
2. En **Archivo que quiere traducir**, escriba la ruta o pulse **Examinar** (Alt+X).
3. Elija el **Idioma de origen** («Automático» lo detecta con una muestra de todo el documento) y el **Idioma de destino**. Se recuerdan para la próxima vez.
4. **Guardar la traducción como** propone el mismo nombre con el idioma entre paréntesis, junto al original, por ejemplo «novela (en).epub». Puede cambiarlo con **Cambiar destino** (Alt+M).
5. Pulse **Traducir** (Alt+T).

Durante la traducción:

* La barra **Progreso** y el campo **Estado** dicen el porcentaje, cuántos fragmentos lleva y cuánto falta aproximadamente.
* **Cancelar la traducción** (Alt+C) la detiene al momento. No se guarda ningún archivo a medias.
* Puede cerrar el diálogo y seguir trabajando, incluso con la traducción simultánea en otra ventana: NVDA avisará al terminar. Al volver a abrir el diálogo verá el progreso. La orden de estado (letra E) también lo dice.
* Al terminar, **Abrir el archivo traducido** (Alt+B) y **Abrir la carpeta** (Alt+L) llevan al resultado.

Los fragmentos repetidos (muy frecuentes en subtítulos y hojas de cálculo) se traducen una sola vez. Como referencia, en un procesador i9-12900K un libro de unas 250 páginas tarda unos 5 minutos, y un relato de 60.000 caracteres, unos 14 segundos.

### Formatos admitidos

Todos sin programas externos (el botón **Formatos admitidos** del diálogo los enumera):

* Libros: EPUB (.epub) y FictionBook (.fb2).
* Documentos: Word (.docx, .docm, .dotx, .dotm), OpenDocument (.odt, .ott y los planos .fodt, .fods, .fodp), RTF (.rtf), texto (.txt, .text, .nfo) y Markdown (.md, .markdown).
* Presentaciones y hojas: PowerPoint (.pptx, .pptm, .ppsx, .potx), Excel (.xlsx, .xlsm, .xltx), OpenDocument (.ods, .odp), CSV (.csv) y TSV (.tsv, .tab).
* Web: HTML (.html, .htm, .xhtml, .xht, .shtml), SVG (.svg) y XML (.xml, por ejemplo los strings.xml de Android).
* Subtítulos y letras: SubRip (.srt), WebVTT (.vtt), YouTube (.sbv), ASS/SSA (.ass, .ssa), MicroDVD (.sub) y LRC (.lrc).
* Localización: gettext (.po, .pot), XLIFF (.xliff, .xlf), Qt Linguist (.ts), .NET (.resx), Java (.properties), Apple (.strings), JSON (.json) y YAML (.yaml, .yml).

Qué se traduce en cada caso:

* EPUB: todos los capítulos, el índice y el título del libro; el idioma del libro pasa a ser el de destino. Las imágenes, estilos y fuentes no se tocan.
* Word, PowerPoint, OpenDocument y RTF: cada párrafo entero (aunque tenga partes en negrita o enlaces), los encabezados, pies, notas y comentarios. Se conservan los estilos del párrafo; si un párrafo mezclaba formatos, la traducción toma el formato del principio del párrafo.
* Excel y hojas OpenDocument: las celdas de texto; los números y las fórmulas no se tocan.
* HTML: el texto visible, el título y los textos alternativos de las imágenes; los scripts, estilos y bloques de código no se tocan.
* Subtítulos: el texto de cada subtítulo entero, repartido en el mismo número de líneas; los tiempos y estilos no se tocan.
* Localización: los textos para personas (msgstr de PO, target de XLIFF, valores de JSON o YAML...), nunca las claves ni los identificadores.

No se admiten PDF ni documentos antiguos de Word (.doc): conviértalos antes a DOCX, ODT, RTF o texto con su procesador de textos.

## Traducir un texto largo

Para traducir un texto de cualquier longitud y guardarlo como documento:

1. Abra Herramientas, XeTranslate, «Traducir un texto largo...», o use la letra X de la capa.
2. Escriba o pegue el texto en **Texto original**, o cárguelo de un archivo con **Abrir archivo** (Alt+B), que admite todos los formatos anteriores.
3. Elija **Idioma de origen** e **Idioma de destino** y pulse **Traducir** (Alt+T). La barra de progreso y el estado dicen cuánto lleva; si tarda, suena el aviso sonoro. **Cancelar la traducción** (Alt+C) la detiene.
4. La traducción aparece en **Texto traducido**, donde puede revisarla y corregirla.
5. **Guardar la traducción** (Alt+G) crea un documento nuevo. En el tipo de archivo del diálogo de guardar elija el formato: texto, Word, OpenDocument, RTF, HTML, EPUB o Markdown.

También tiene **Copiar traducción** (Alt+A) e **Intercambiar idiomas** (Alt+I), que además intercambia los dos textos.

Cada línea se traduce por separado y se conservan las líneas en blanco. Al guardar con formato, las líneas que empiezan por «#», «##» o «###» se convierten en títulos de ese nivel y las que empiezan por «- » o «* », en elementos de lista.

## Una traducción larga cada vez

Las traducciones que usted pide (archivo, texto largo, selección, portapapeles, escribir traducido y volver a traducir) se hacen de una en una. Si pide otra mientras dura una, NVDA dice «Espere: ya hay una traducción en curso» y cuál es; cuando termine, puede pedir la siguiente.

Así siempre queda libre una parte del traductor para la traducción simultánea de la voz, que sigue funcionando con normalidad en cualquier ventana mientras se traduce un archivo. Medido con un documento de 468.000 caracteres: durante toda su traducción, la voz simultánea tardó de media 51 milésimas por frase y como mucho 86. Si en Opciones avanzadas reduce «Traducciones simultáneas» a 1, la voz puede retrasarse mientras se traduce un archivo; se aconseja 2.

## Actualizaciones

XeTranslate se mantiene al día de dos formas, las dos configurables en Opciones, «Opciones avanzadas».

### Versiones nuevas del complemento

* Con **Buscar actualizaciones del complemento automáticamente** activado (lo está por defecto), XeTranslate comprueba en GitHub, unos segundos después de arrancar NVDA y luego una vez al día, si hay una versión nueva. Si no hay conexión o no hay novedades, no dice nada.
* También puede comprobarlo cuando quiera con Herramientas, XeTranslate, **Buscar actualizaciones...**, que siempre informa del resultado.
* Si hay una versión nueva, se abre una ventana con la **versión** nueva y la instalada, el tamaño de la descarga y las **novedades** de esa versión en su idioma, que puede leer con las flechas. Sus botones:
  * **Descargar e instalar** (Alt+D): descarga la versión, comprueba que es auténtica y está completa, la instala y le ofrece reiniciar NVDA. Se conservan los modelos y la configuración.
  * **Recordar más tarde** (Alt+R o Escape): no instala ahora; se volverá a avisar en la próxima comprobación.
  * **Omitir esta versión** (Alt+O): no vuelve a avisar de esa versión (puede instalarla después con Buscar actualizaciones).
* Seguridad: cada versión publicada lleva un manifiesto firmado digitalmente por el autor (RSA de 3072 bits). XeTranslate solo instala un paquete si la firma es válida y su tamaño y su SHA-256 coinciden con los firmados, y si es de verdad XeTranslate en la versión anunciada. Un paquete alterado o sustituido no se instala. Todo va por HTTPS.

### Traducciones y manuales

Con **Actualizar idiomas y documentación automáticamente** activado (lo está por defecto), XeTranslate descarga, como mucho una vez al día, las traducciones de la interfaz y los manuales nuevos o corregidos en cuanto se publican en el repositorio, sin esperar a una versión nueva del complemento. Por ejemplo, si alguien traduce XeTranslate a otro idioma, lo recibirá sin reinstalar nada. Cuando se actualizan, NVDA lo avisa y los cambios se ven al reiniciar NVDA.

Usa el sistema Actualizador-Recursos-NVDA del autor: <https://github.com/hxebolax/Actualizador-Recursos-NVDA>. Para traducir XeTranslate a otro idioma, consulte el apartado «Idioma de la interfaz».

Si desactiva **Permitir conexión a Internet para descargar modelos**, XeTranslate tampoco busca actualizaciones.

## Ayuda con Control+H

En cualquier ventana del complemento (gestor, opciones, opciones avanzadas, perfiles, glosario, configuración de listas), **Control+H** dice el nombre del control enfocado, para qué sirve, qué cambia si lo modifica y qué valor se aconseja.

## Listas del complemento

Todas las listas (modelos, descargas, glosario) funcionan igual:

* **Flechas arriba y abajo**: cambiar de fila.
* **Flechas izquierda y derecha**: leer la columna anterior o la siguiente de la fila actual.
* **Control+1 a Control+9**: leer directamente esa columna.
* **Espacio**: marcar o desmarcar la casilla (en la lista de modelos). Espacio nunca abre nada.
* **Control+A** marca todo y **Control+Mayúsculas+A** lo desmarca.
* **Intro**: acción principal (en Modelos, la información; en Descargas, la explicación del error).
* **Tecla Aplicaciones** o Mayúsculas+F10 en Descargas: menú con las acciones posibles.

Qué se dice al moverse por columnas, y qué columnas se ven en el gestor y en qué orden, se elige en Opciones, «Configurar listas y columnas».

## Gestor de modelos

Ventana no modal: puede cerrarla y las descargas continúan.

### Filtros

* **Origen** (Alt+O) y **Destino** (Alt+E): idiomas del modelo. Al abrir, el destino es el configurado.
* **Proveedor** (Alt+P): Todos, Firefox, OPUS-MT, Argos o el detector de idioma.
* **Mostrar** (Alt+M): «Recomendados e instalados» (la mejor opción por par y proveedor), solo instalados, solo disponibles o todos los compatibles (incluye variantes grandes, más lentas).
* **Buscar** (Alt+B): filtra mientras escribe por nombre de idioma o identificador.

### Lista de modelos

* **Modelos** (Alt+L), con columnas configurables: par de idiomas, proveedor, versión, tamaño de la descarga, estado y calidad chrF (solo OPUS-MT la publica).
* Estados: «Instalado», «Disponible», «En cola», «Descargando 45 %», «Verificando», «Extrayendo», «Convirtiendo», «Probando», «Activando» y «No compatible», con el motivo.
* **Zona de resumen** (Alt+Z): cuántos modelos hay y cuántos ha marcado; si el par filtrado necesita dos modelos encadenados; fecha del catálogo.

### Botones

* **Descargar marcados** (Alt+G): descarga e instala los marcados, o el enfocado si no hay marcas. Antes indica el tamaño total.
* **Quitar marcados** (Alt+Q): borra del disco los instalados marcados, con confirmación.
* **Cancelar descargas** (Alt+C): detiene todas las descargas en curso (se pueden reanudar después).
* **Actualizar catálogo** (Alt+U): consulta qué ofrecen Firefox, OPUS-MT y Argos.
* **Información** (Alt+I o Intro): detalles, licencia y atribución del modelo.
* **Usar como preferido** (Alt+F): fija el modelo para su par cuando hay varios.
* **Verificar** (Alt+V): comprueba los archivos con sumas SHA-256.
* **Exportar** (Alt+X) e **Importar** (Alt+T): paquetes «.xtmodel» para instalar en equipos sin Internet.
* **Cerrar** (Alt+R o Escape).

### Descargas y tareas

La lista **Descargas y tareas** (Alt+Y) muestra todas las descargas e instalaciones: en curso, en cola, en pausa, con error y completadas, con su progreso, velocidad y tiempo restante. Solo se activan las acciones válidas para la descarga enfocada:

* **Pausar** (Alt+S): detiene la descarga conservando lo descargado.
* **Reanudar** (Alt+N): continúa una descarga en pausa, cancelada o con error desde donde se quedó; si el servidor no lo permite, empieza de nuevo. En los modelos de Firefox no se vuelven a descargar los archivos ya completos y verificados.
* **Detalle del error** (Alt+D o Intro): explica qué falló (sin conexión, Internet desactivado, falta de espacio, archivo dañado, recurso retirado...) y qué hacer.
* **Limpiar historial** (Alt+H): quita las completadas, las que tienen error o están canceladas, las que están en pausa o todas las terminadas. No borra modelos instalados.

Debajo se indica el espacio libre en disco y lo que ocupan los modelos. NVDA anuncia el final de cada descarga aunque el gestor esté cerrado (se puede cambiar en Opciones avanzadas).

## Opciones

Menú de NVDA, Preferencias, Opciones, categoría «XeTranslate (traductor)». Cada opción tiene su ayuda con Control+H.

* **Idioma de origen**: «Automático (detectar)» o un idioma fijo. Con un idioma fijo, lo que ya esté claramente en el idioma destino se conserva.
* **Idioma de destino**: por defecto, el de la interfaz de NVDA.
* **Si no se detecta el idioma, suponer**: para textos muy cortos o ambiguos. Por defecto se conserva el original.
* **Activar la traducción al iniciar NVDA.**
* **Detectar idiomas mezclados frase a frase.**
* **Conservar lo que ya está en el idioma destino.**
* **No traducir roles y estados que NVDA ya dice en su idioma** («botón», «marcado»...).
* **Cambiar la voz al idioma destino.**
* **Traducir la lectura continua.**
* **Mostrar la traducción en braille** (desactivado: el braille queda con el original).
* **Sonidos al activar y desactivar**: también al entrar y salir de la capa de órdenes.
* **Reproducir un sonido mientras se traduce un texto largo**: al traducir la selección, el portapapeles o un texto escrito, si tarda, suena un aviso suave hasta que termina. La traducción simultánea de la voz nunca lo usa.
* **Permitir conexión a Internet para descargar modelos**: si se desactiva, XeTranslate no usa la red en absoluto.
* **Umbral de confianza de la detección** (45 aconsejado).
* **Letras mínimas para traducir un texto** (2 aconsejado).
* **Tiempo máximo de espera de una traducción**: si se supera, se lee el original (2500 ms aconsejado).
* **Espera síncrona**: 0 (aconsejado) significa que NVDA nunca se detiene esperando una traducción.

Botones del panel: **Gestor de modelos**, **Opciones avanzadas**, **Perfiles por aplicación**, **Términos fijos (glosario)**, **Configurar listas y columnas** y **Herramientas de texto**.

### Herramientas de texto

* **Mostrar en un diálogo la traducción de la selección** (desactivado por defecto).
* **Mostrar en un diálogo la traducción del portapapeles** (desactivado por defecto).
* **Copiar también la traducción al portapapeles** (desactivado por defecto).
* **Restaurar el portapapeles después de pegar un texto escrito** (activado, aconsejado).

El apartado «Traducir la selección y el portapapeles» y el apartado «Escribir traducido» explican cómo funcionan.

### Opciones avanzadas

* **Haz de búsqueda** (1 aconsejado: lo más rápido y permite cancelar al instante).
* **Hilos por modelo** (1) y **Traducciones simultáneas** (2).
* **Modelos cargados a la vez** (2): más modelos cambian de idioma sin esperas pero usan más memoria.
* **Entradas de la caché de traducciones** (4000; 0 la desactiva).
* **Permitir rutas con idioma pivote**: encadenar dos modelos si no hay uno directo.
* **Familia preferida si hay varias**: Firefox (aconsejada), OPUS-MT o Argos.
* **Descargas simultáneas** (2).
* **Buscar actualizaciones del complemento automáticamente** y **Actualizar idiomas y documentación automáticamente**: ver el apartado «Actualizaciones».
* **Avisos de las descargas**: ninguno, al terminar o fallar, o también cada 25 %.

### Perfiles por aplicación

Para cada aplicación (por el nombre de su módulo de NVDA, por ejemplo «firefox» o «winword»): traducir según la configuración general, siempre o nunca, con idioma de origen y destino propios. **Añadir aplicación** propone la última aplicación usada. También se cambia al vuelo con la orden «Cambia el modo de traducción para la aplicación actual» (letra P de la capa).

### Términos fijos (glosario)

Traducciones que tienen prioridad:

* **Sustituir el texto completo antes de traducir**: si todo el fragmento coincide (por ejemplo, el botón «Home» se dirá «Inicio»).
* **Corregir palabras en la traducción**: cambia una palabra dentro de cualquier traducción.

Cada entrada indica el idioma de origen (o «Cualquiera»), el de destino y si distingue mayúsculas. **Importar** admite JSON o texto tabulado (origen, destino, original, traducción).

### Configurar listas y columnas

* Qué se dice al leer una celda: número de fila, nombre de la columna y contenido (si se desactivan los tres, se dice el contenido).
* Columnas del gestor de modelos: márquelas para mostrarlas y ordénelas con **Subir** y **Bajar**. **Restablecer** vuelve a los valores de fábrica.

## Cómo funciona la traducción simultánea

Cuando NVDA va a hablar, XeTranslate recibe el texto antes que el sintetizador. Si la traducción ya está en la memoria, se dice al instante. Si no, la voz original se aplaza unas milésimas mientras la DLL traduce en segundo plano, y después se dice la traducción en el mismo orden, con todas las pausas, cambios de tono e índices de lectura continua. Pulsar Control, cambiar de foco o cualquier otra cancelación de la voz descarta lo pendiente: nunca reaparece un mensaje cancelado. Si algo falla o tarda demasiado, se lee el original una sola vez.

Nunca se traducen los campos de contraseña, el deletreo letra a letra, la propia interfaz de NVDA y sus complementos, ni nada en el escritorio seguro.

## Dónde se guardan los datos

Los modelos, el catálogo y el glosario se guardan en la carpeta de configuración de NVDA, subcarpeta «xeTranslate» (en una copia portátil, dentro de su carpeta de configuración). No se pierden al actualizar el complemento. Al desinstalarlo, esa carpeta se conserva; bórrela a mano si quiere recuperar el espacio.

## Idioma de la interfaz

El complemento usa el idioma de NVDA: español o inglés de momento. Para traducirlo a otro idioma, use la plantilla `xeTranslate.pot` del repositorio con Poedit (ver docs/Traducciones.md en el proyecto).

## Privacidad

* La traducción y la detección son completamente locales.
* Solo «Actualizar catálogo» y las descargas conectan con los servidores oficiales de los proveedores (Mozilla, Universidad de Helsinki, Argos, GitHub y Facebook para fastText), siempre por HTTPS y nunca con su texto. Los archivos de Firefox se comprueban con las sumas SHA-256 que publica Mozilla.
* No se guardan registros de lo traducido. La caché de traducciones vive solo en memoria.

## Licencias

XeTranslate es software libre: Copyright (C) 2026 Héctor J. Benítez Corredera, bajo la GNU GPL versión 2 o posterior (la misma familia de licencias que NVDA). Los componentes de terceros y sus licencias están en AVISOS_TERCEROS.txt y en «Acerca de XeTranslate».

Los modelos no se incluyen; se descargan desde sus autores:

* Firefox Translations (Mozilla): MPL 2.0.
* OPUS-MT (Helsinki-NLP, Tatoeba Challenge): CC-BY 4.0. Cite: Tiedemann y Thottingal, «OPUS-MT — Building open translation services for the World», EAMT 2020.
* Argos Translate: licencia y atribución en el README de cada paquete (botón Información).
* fastText lid.176: CC BY-SA 3.0 (Facebook AI Research).

## Solución de problemas

* **No pasa nada al pulsar una tecla**: el complemento no trae teclas; asígnelas en Gestos de entrada (apartado «Asignar teclas») o use el menú.
* **No se traduce nada**: con la orden de estado (letra E de la capa) compruebe que la traducción está activada y que hay un modelo para sus idiomas. Con origen automático y textos muy cortos, instale el detector o elija un idioma en «Si no se detecta el idioma, suponer».
* **Al traducir dice «Espere: ya hay una traducción en curso»**: termine o cancele la traducción anterior (en Traducir un archivo o en Traducir un texto largo) y vuelva a intentarlo.
* **Un archivo no se puede traducir**: compruebe que su formato está en la lista de formatos admitidos y que el archivo no está dañado ni abierto en exclusiva por otro programa. Para PDF o .doc, conviértalo antes.
* **Escribir traducido no pega nada**: compruebe que el foco estaba en un campo de texto antes de abrir el diálogo. Si no lo estaba, la traducción queda en el portapapeles y puede pegarla con Control+V.
* **Un modelo aparece como «No compatible»**: los OPUS-MT «tiny» aún no se admiten en esa familia. Elija otro modelo para el par (normalmente hay uno de Firefox u OPUS-MT).
* **Una descarga falla**: sitúese en ella, pulse Detalle del error y siga la indicación; casi siempre basta con Reanudar.
* **NVDA va lento o usa mucha memoria**: use modelos de Firefox, reduzca «Modelos cargados a la vez» o evite las variantes «big».
* **Si NVDA dejase de responder**: reinícielo sin complementos (menú Salir, «Reiniciar con complementos desactivados», o mantenga pulsada Mayúsculas al iniciar NVDA) y desactive XeTranslate en la tienda de complementos.
