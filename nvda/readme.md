# XeTranslate: traductor simultáneo offline para NVDA

Autor: Héctor J. Benítez Corredera. Licencia: GPL versión 2 o posterior.
Página del proyecto y código fuente: <https://github.com/hxebolax/XeTranslate>

XeTranslate traduce en tiempo real, y sin conexión a Internet, todo lo que NVDA verbaliza: menús, diálogos, páginas web, documentos, mensajes de juegos o de cualquier aplicación. La traducción la hace un núcleo nativo de 64 bits (XeTranslate.dll) con modelos neuronales de ocho familias que se ejecutan en su propio equipo, para más de 200 idiomas. **El texto nunca sale del ordenador.**

Además de la voz, traduce la selección, el portapapeles, lo que usted escribe, archivos y carpetas completos (también PDF e imágenes), páginas web enteras y el texto de la pantalla que NVDA no puede leer (con el reconocimiento de texto de Windows), y consulta diccionarios sin conexión.

## Requisitos

* Windows 10 u 11 de 64 bits.
* NVDA 2026.1 o 2027.1 de 64 bits.
* Espacio en disco para los modelos, según la familia: Firefox, de 10 a 45 MB por modelo; Argos, unos 80 a 100 MB; OPUS-MT y HPLT, unos 260 a 300 MB; los multilingües NLLB-200, unos 600 MB, SMaLL-100, unos 345 MB, y M2M-100, unos 470 MB; los «tiny» de OPUS-MT y los de Softcatalà, unos 70 MB. Los diccionarios de FreeDict se descargan comprimidos (la mayoría, menos de 1 MB; el mayor, unos 35 MB) y ocupan bastante más una vez instalados (el de inglés a español, unos 20 MB).
* Memoria: unos 40 MB por cada modelo de Firefox cargado; unos 100 MB por cada modelo de OPUS-MT, Argos o HPLT; unos 650 MB por NLLB-200, 500 MB por M2M-100 y 350 MB por SMaLL-100. Los modelos sin uso se descargan solos de la memoria pasados 15 minutos (configurable).
* Conexión a Internet solo para descargar los modelos y los diccionarios.
* Para el reconocimiento de texto (OCR): un idioma de OCR de Windows instalado (Configuración de Windows, Hora e idioma, Idioma).

## Qué incluye

* Traducción simultánea de la voz de NVDA, sin bloquear NVDA.
* Ocho familias de modelos que se pueden combinar:
  * **Firefox Translations** (Mozilla): unos 120 modelos (115 pares de 59 idiomas), todos con el inglés. Los más rápidos y ligeros; aconsejados para la traducción simultánea. Los idiomas nuevos que publique Mozilla aparecen solos al actualizar el catálogo.
  * **OPUS-MT** (Universidad de Helsinki): unos 1000 modelos bilingües (más de 600 pares de 104 idiomas, 81 de ellos «tiny», mucho más rápidos y pequeños; muchos sin pasar por el inglés), y además unos 550 **modelos de grupo** que traducen de un idioma a toda una familia (por ejemplo inglés → lenguas romances) o de una familia al inglés.
  * **Argos Translate**: 100 pares de 50 idiomas, todos con el inglés.
  * **HPLT** (proyecto europeo High Performance Language Technologies): unos 260 modelos (101 pares de 52 idiomas), muchos de idiomas con pocos recursos (gaélico, vasco, maltés...).
  * **NLLB-200** (Meta): un solo modelo para 200 idiomas, con traducción directa entre cualquier par, sin pasar por el inglés. Licencia no comercial.
  * **M2M-100** (Meta): un solo modelo para 100 idiomas, también con traducción directa entre ellos. Licencia MIT.
  * **Softcatalà**: 20 modelos entre el catalán y otros diez idiomas (alemán, español, euskera, francés, gallego, inglés, italiano, japonés, neerlandés y occitano). Licencia MIT.
  * **SMaLL-100**: un solo modelo para 100 idiomas, destilado de M2M-100: ocupa menos (unos 345 MB) y tarda menos de la mitad. Es algo menos preciso con palabras sueltas. Licencia MIT.

  En total, el catálogo tiene más de 2000 modelos. Las cifras son las del catálogo de diciembre de 2026 y cambian cuando los proveedores publican modelos nuevos.
* Rutas encadenadas: si no hay un modelo directo, se traduce a través del inglés (por ejemplo francés → inglés → español). Si hay un modelo multilingüe instalado, se prefiere la traducción directa con él antes que encadenar dos modelos.
* Detección automática del idioma, también frase a frase en textos mixtos, con dos detectores opcionales de 176 idiomas: uno preciso y otro muy pequeño.
* Gestor de modelos con casillas, filtros, descargas por lotes que se pueden pausar, reanudar y cancelar, verificación, exportación e importación.
* Traducción de la selección y del portapapeles, con la opción de verla en un diálogo junto al original y de copiarla.
* **Traducción a petición** de lo último que dijo NVDA, del objeto del navegador y de la palabra, línea o párrafo de revisión, también en los dos sentidos.
* **Subtítulos** de vídeos y subtítulos en directo de Windows, **vigilancia del portapapeles** y de un objeto.
* **Traducciones corregidas** por usted, por aplicación, que se comparten en paquetes.
* **Asistente de idiomas** y medida de la velocidad de los modelos.
* **Modo bilingüe**: dice el original y después la traducción, para aprender un idioma o comprobar la traducción.
* **Alternativas** de la última traducción y **volver a traducir con más calidad**, y un aviso sonoro opcional cuando una traducción parece dudosa.
* **Reconocimiento de texto (OCR) y traducción** del objeto del navegador, de la ventana o de toda la pantalla, y un **modo juego** que traduce el texto nuevo que aparece en la ventana.
* **Diccionarios bilingües sin conexión** (FreeDict) para consultar palabras sueltas.
* **Traducir la página completa** del modo exploración, conservando títulos y listas.
* **Historial** de las últimas traducciones, con búsqueda, y orden para copiar la última traducción.
* Filtro de idiomas (no traducir nunca algunos, o traducir solo algunos) y opción para traducir solo los mensajes y notificaciones.
* «Escribir traducido»: escriba en su idioma, elija el idioma de destino y la traducción se pega en el campo donde estaba (un chat, un correo, un formulario).
* **Traducción de archivos completos** con progreso y cancelación, conservando el formato: libros EPUB y FB2, Word, OpenDocument, RTF, PowerPoint, Excel, páginas web, subtítulos, archivos de localización (respetando las variables de programación) y más (67 extensiones), sin programas externos. También **PDF** (con texto o escaneados), **imágenes** con texto, **carpetas completas** y una **comparación** del original y la traducción.
* **Traducir un texto largo**: escriba, pegue o abra un texto, tradúzcalo con progreso y guarde la traducción con formato (Word, OpenDocument, RTF, HTML, EPUB, Markdown o texto).
* Sonidos para cada momento (activar, capa de órdenes, descargas, errores, traducción larga, captura de OCR...), todos libres de derechos (CC0).
* Perfiles por aplicación y por sitio web, glosario de términos fijos (también términos que se respetan dentro de las frases), configuración de las listas, y exportar e importar la configuración.
* Memoria de traducciones por aplicación que se conserva entre sesiones, y descarga automática de la memoria de los modelos que no se usan.
* Ayuda con **Control+H** en todas las opciones.
* Interfaz y manual en español, inglés y turco, traducible a otros idiomas.

## Novedades de la versión 1.1.8

* **Corregido**: si fallaba la búsqueda automática de versiones nuevas, se repetía cada minuto sin fin y podía agotar las consultas que GitHub permite a su conexión, que comparten todos los equipos de la casa. Ahora se espera entre una hora y un día según el error, también después de reiniciar NVDA, y se respeta el tiempo que pida GitHub. Las traducciones y los manuales siguen la misma regla.
* Al buscar a mano, se explica si GitHub ha limitado las consultas, en lugar de hablar de un problema de conexión.

## Novedades de la versión 1.1.7

* **Instalación a mano, una sola vez**: esta versión se instala a mano, una sola vez: cambia la clave que firma las actualizaciones y las versiones anteriores no la reconocen. Las siguientes volverán a llegar desde el actualizador. Se instala encima de la anterior y conserva los modelos y la configuración.

## Novedades de la versión 1.1.6

* **Los textos largos empiezan a sonar mucho antes**: NVDA dice la primera frase de un párrafo en cuanto está traducida y sigue con las demás. Además, las frases se traducen a la vez en varios núcleos del procesador: un párrafo de diez frases tarda menos de la mitad.
* **Sin espera al bajar por una página**: mientras NVDA dice una línea o un párrafo en modo exploración, se traduce el siguiente.
* **Perfiles por sitio web**: traducir siempre, nunca o con otros idiomas en un sitio concreto, sin afectar al resto de páginas (Mayús+P en la capa de órdenes).
* **¿Por qué no se ha traducido?** (Mayús+Q): explica qué pasó con el último texto: ya estaba en su idioma, falta un modelo, lo impide un perfil...
* **Informe para pedir ayuda** (Mayús+R o el menú): versiones, equipo, modelos, opciones cambiadas y últimos errores, sin textos ni datos personales.
* **El texto reconocido (OCR) también en los dos sentidos.** Al activar los dos sentidos, NVDA avisa si falta el modelo de vuelta, y si pide traducir algo que ya está en su idioma, le recuerda que existe esa opción.
* **Corregido**: un texto ya conocido podía decirse antes que otro anterior que aún se estaba traduciendo.

## Novedades de la versión 1.1.5

* **Detector de idioma preciso**: acierta mucho más con palabras sueltas, botones y textos cortos, donde más se equivocaba el anterior. Se descarga en el gestor de modelos (16 MB; en Proveedor elija «Detector de idioma») y desde ese momento se usa solo; no hay que configurar nada. Combina ELD (60 idiomas) con fastText (176 idiomas). El detector pequeño sigue disponible, y si elimina el preciso se vuelve a usar.
* **Descargar y quitar varios modelos a la vez**: puede marcar juntos modelos instalados y sin instalar. Cada acción se aplica solo a los que la admiten y la ventana de confirmación dice cuáles se omiten y por qué.

## Novedades de la versión 1.1.4

* **Usar como preferido** funciona con cualquier modelo: antes, con los multilingües (NLLB-200, SMaLL-100 y M2M-100) y los modelos de grupo de OPUS-MT salía el error «[2] Idioma desconocido». Ahora pregunta para qué idiomas quiere usarlo, y manda siempre el último preferido que elija.
* El resumen del gestor indica que, si un par no tiene modelo directo, también sirve un multilingüe.

## Novedades de la versión 1.1.3

* **Traducir a petición sin activar nada**: lo último que dijo NVDA, el objeto del navegador y la palabra, la línea o el párrafo del cursor de revisión (apartado «Traducir a petición»).
* **Traducción en los dos sentidos** y **sustituir la selección**: una sola orden traduce a su idioma lo que recibe y al otro lo que usted escribe, y puede cambiar en el propio campo el texto seleccionado por su traducción.
* **Idiomas favoritos**: hasta nueve pares de idiomas que se ponen con un número.
* **Subtítulos**: traduce los de los vídeos de la web (YouTube, Netflix, Prime Video, Vimeo...) y los subtítulos en directo de Windows 11, con voz, braille o los dos.
* **Vigilar el portapapeles** o **un objeto**: traduce solo lo que copie, o el texto nuevo que aparezca en un chat, un registro o un juego.
* **Traducciones corregidas**: corrija una traducción para siempre, en todas las aplicaciones o solo en una, y compártalas en paquetes. El glosario también admite términos para una sola aplicación.
* **Asistente de idiomas**: elija de qué idiomas quiere traducir y descargue lo necesario sin conocer los modelos. Además, NVDA puede avisar cuando falta el modelo de un idioma.
* **Modelos nuevos**: SMaLL-100 (100 idiomas, más ligero y rápido que M2M-100, que se mantiene), Softcatalà (catalán con diez idiomas) y los «tiny» de OPUS-MT, varias veces más rápidos que los normales.
* **Medir la velocidad** de los modelos en su equipo.
* **Braille**: la traducción puede quedarse fija en la línea braille.
* **Repasar las últimas traducciones** con las cifras y copiarlas.
* Las traducciones que solo cambian en los números se reutilizan al instante, las palabras unidas con guiones bajos se separan antes de traducir, y el aviso «Traduciendo...» puede ser un sonido o nada.
* La interfaz sale en inglés, en lugar de en español, si no hay traducción al idioma de NVDA.

## Novedades de la versión 1.1.2

* **Turco**: interfaz y manual en turco, gracias a Umut KORKMAZ.
* **Pantalla de bloqueo**: con Windows bloqueado no se traduce ni se guarda nada (ni en el historial ni en la memoria de traducciones). Aporte de AAyoubelbakhti.
* **Modos de voz de NVDA**: con la voz desactivada o en pitidos ya no se traduce para nada (y el pitido suena en su momento); en el modo «a petición», las órdenes que hablan dicen la traducción en lugar de quedarse mudas.
* **Memoria de traducciones**: al cambiar las opciones que afectan al resultado (conservar el idioma destino, idiomas mezclados, umbral, filtro de idiomas o idioma supuesto) se borra también la copia guardada en disco.
* La versión 1.1.1 corrigió que en las listas de idiomas apareciera un idioma «*» y que el gestor no mostrara NLLB-200 y M2M-100 como variantes.

## Novedades de la versión 1.1

* **Tres familias de modelos nuevas**: HPLT, NLLB-200 y M2M-100, y los modelos de grupo de OPUS-MT. Con NLLB-200 o M2M-100 se traduce directamente entre cualquier par de sus idiomas, sin pasar por el inglés.
* **Opciones en pestañas**: General, Traducción simultánea, Detección y tiempos, Sonidos, Herramientas, Motor y memoria, Descargas y actualizaciones, y Perfiles y copias.
* **Modo bilingüe**, **alternativas**, **volver a traducir con más calidad** y **aviso de traducción dudosa**.
* **Reconocimiento de texto (OCR) y traducción** del objeto del navegador, la ventana o la pantalla, y **modo juego**.
* **Diccionarios sin conexión** de FreeDict.
* **Traducción de la página completa** del modo exploración.
* **Historial** de traducciones y orden para **copiar la última traducción**.
* **Filtro de idiomas** y **traducir solo los mensajes y notificaciones**.
* **Traducción de archivos**: PDF (con texto o escaneados), imágenes, carpetas completas y comparación del original y la traducción. En los archivos de traducción de programas (.po y otros) se respetan los marcadores, las letras de acceso y las formas plurales.
* **Memoria de traducciones por aplicación** entre sesiones, y **descarga de la memoria de los modelos sin uso**.
* **Glosario**: términos que se respetan dentro de las frases.
* **Exportar e importar la configuración**, y opción para **borrar todo rastro al desinstalar**.
* **Sonidos nuevos** libres de derechos para cada momento; ahora también suena al salir de la capa de órdenes después de una orden.
* Núcleo actualizado a CTranslate2 4.9.4, 78 idiomas más en la tabla de idiomas, y protección de los marcadores de programación al traducir cualquier texto.

## Primeros pasos

1. **Asigne sus teclas.** XeTranslate no trae ninguna tecla asignada, para no chocar con NVDA ni con otros complementos. Vaya a menú de NVDA, Herramientas, XeTranslate, «Asignar teclas (gestos de entrada)» y asigne al menos «Activa o desactiva la traducción simultánea» y «Capa de órdenes de XeTranslate». El apartado «Asignar teclas» explica cómo. Mientras tanto, todo se puede hacer desde el menú.
2. **Descargue sus idiomas.** La primera vez que inicia NVDA con XeTranslate se abre el **asistente de idiomas** (después está en Herramientas, XeTranslate). Marque con **Espacio** los idiomas de los que quiere traducir y pulse **Descargar** (Alt+D). Puede seguir trabajando: NVDA avisará cuando termine. Si prefiere elegir usted los modelos, use el Gestor de modelos; allí conviene instalar también «Detección de idioma (176 idiomas)».
3. **Active la traducción** con la tecla que haya asignado, o desde el menú Herramientas, XeTranslate, «Activar o desactivar la traducción simultánea». Oirá el sonido de activación y «Traducción simultánea activada».

## Menú del complemento

Menú de NVDA (NVDA+N), Herramientas, XeTranslate:

* **Activar o desactivar la traducción simultánea.**
* **Escribir traducido...**: abre el diálogo para escribir un texto y pegarlo traducido en el campo que tenía el foco (apartado «Escribir traducido»).
* **Traducir un archivo...**: traduce un archivo completo a otro idioma (apartado «Traducir un archivo»).
* **Traducir un texto largo...**: escribir, pegar o abrir un texto, traducirlo y guardarlo con formato (apartado «Traducir un texto largo»).
* **Historial de traducciones...** (apartado «Historial»).
* **Asistente de idiomas...**: elegir idiomas y descargar lo necesario (apartado «Asistente de idiomas»).
* **Gestor de modelos...**
* **Diccionarios sin conexión...** (apartado «Diccionarios sin conexión»).
* **Traducciones corregidas...** (apartado «Traducciones corregidas y paquetes»).
* **Medir la velocidad de los modelos...** (apartado «Medir la velocidad»).
* **Opciones...**: abre la categoría de XeTranslate en las opciones de NVDA.
* **Asignar teclas (gestos de entrada)...**: abre el diálogo Gestos de entrada de NVDA.
* **Buscar actualizaciones...**: comprueba si hay una versión nueva del complemento y si hay traducciones o manuales nuevos (apartado «Actualizaciones»).
* **Informe para pedir ayuda...** (apartado «Solución de problemas»).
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
* **Capa de órdenes de XeTranslate**: tras pulsarla oirá el sonido de apertura; después pulse una tecla (lista más abajo).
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
* **Activa o desactiva el modo bilingüe.**
* **Copia la última traducción al portapapeles.**
* **Muestra el historial de traducciones.**
* **Muestra otras traducciones posibles del último texto.**
* **Vuelve a traducir el último texto con más calidad.**
* **Reconoce el texto del objeto del navegador (OCR) y lo traduce**, y lo mismo **de la ventana actual** y **de toda la pantalla**.
* **Activa o desactiva el modo juego.**
* **Busca en el diccionario sin conexión la palabra seleccionada o la del cursor de revisión.**
* **Traduce la página completa del modo exploración.**
* **Abre el gestor de diccionarios sin conexión.**
* **Traduce lo último que dijo NVDA**, aunque la traducción simultánea esté desactivada.
* **Traduce el objeto del navegador**, **la palabra**, **la línea** y **el párrafo del cursor de revisión** (cuatro órdenes).
* **Sustituye el texto seleccionado en un campo de edición por su traducción.**
* **Elige un par de idiomas favorito** por su número y **Cambia al siguiente par de idiomas favorito.**
* **Activa o desactiva la traducción en los dos sentidos.**
* **Activa o desactiva la traducción automática de lo que se copia al portapapeles.**
* **Activa o desactiva la traducción de subtítulos.**
* **Activa o desactiva la vigilancia del objeto del navegador.**
* **Repasa las últimas traducciones con las cifras.**
* **Corrige la última traducción.**
* **Descarga el idioma que falta.**
* **Abre el asistente de idiomas.**
* **Activa o desactiva la traducción fija en la línea braille.**
* **Mide la velocidad de los modelos instalados.**
* **Cambia el modo de traducción para el sitio web actual.**
* **Explica por qué no se ha traducido el último texto.**
* **Muestra un informe para pedir ayuda.**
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
* **B**: modo bilingüe. **K**: copiar la última traducción. **Y**: historial.
* **N**: alternativas de la última traducción. **Q**: volver a traducirla con más calidad.
* **G**: OCR y traducción del objeto del navegador. **V**: de la ventana. **Z**: de toda la pantalla. **J**: modo juego.
* **1**: buscar la palabra en el diccionario. **2**: traducir la página completa. **3**: gestor de diccionarios.
* **4**: traducir lo último que dijo NVDA. **5**: el objeto del navegador. **6**, **7** y **8**: la palabra, la línea y el párrafo del cursor de revisión.
* **9**: siguiente par de idiomas favorito. **0**: elegir un favorito; después, su número.
* **Mayús+S**: sustituir la selección por su traducción. **Mayús+I**: traducción en los dos sentidos.
* **Mayús+C**: traducir lo que se copie al portapapeles. **Mayús+V**: traducir los subtítulos. **Mayús+O**: vigilar el objeto del navegador.
* **Mayús+U**: repasar las últimas traducciones con las cifras. **Mayús+E**: corregir la última traducción.
* **Mayús+A**: asistente de idiomas. **Mayús+D**: descargar el idioma que falta. **Mayús+M**: medir la velocidad de los modelos.
* **Mayús+P**: modo para el sitio web actual. **Mayús+Q**: explicar por qué no se ha traducido el último texto. **Mayús+R**: informe para pedir ayuda.
* **Mayús+B**: traducción fija en la línea braille.
* **H**: ayuda de la capa: una ventana con una tecla por línea, que se recorre con las flechas o por elementos de lista.

Cualquier otra tecla sale de la capa con el sonido de cierre; pulsar otra vez la tecla de la capa también la cierra.

## Asistente de idiomas

La forma más sencilla de tener los modelos que necesita. Se abre solo la primera vez, si no hay ningún modelo, y después desde Herramientas, XeTranslate, «Asistente de idiomas...», con Mayús+A en la capa de órdenes o con el botón de la pestaña General.

1. **Traducir al** (Alt+T): su idioma.
2. **¿De qué idiomas quiere traducir?** (Alt+I): marque con Espacio uno o varios. Los que ya tiene dicen «(instalado)».
3. **Prefiero modelos** (Alt+P): ligeros y rápidos (aconsejado) o de más calidad.
4. **Se descargará** (Alt+S) dice qué modelos son y cuánto ocupan. Nada se descarga hasta que pulse **Descargar** (Alt+D).

Si no hay un modelo directo de un idioma al suyo, el asistente elige los dos que hacen falta para pasar por el inglés.

**Cuando falta un idioma.** Si aparece un texto en un idioma que no puede traducir, NVDA lo dice una vez por idioma en cada sesión, con el tamaño de lo que falta; con Mayús+D en la capa de órdenes (o la orden «Descarga el idioma que falta») se pregunta y se descarga. En la pestaña «Descargas y actualizaciones» puede elegir que se pregunte directamente o que no se avise. Con textos muy cortos o de idioma dudoso no se avisa.

## Traducir a petición

No hace falta activar la traducción simultánea para usar estas órdenes (entre paréntesis, su tecla en la capa):

* **Lo último que dijo NVDA** (4): sirve para cualquier cosa que NVDA lea, también los mensajes que no se pueden enfocar y las descripciones de imágenes.
* **El objeto del navegador** (5): su nombre, valor y descripción o, si no tiene, el texto que contiene.
* **La palabra (6), la línea (7) o el párrafo (8)** donde está el cursor de revisión, sin seleccionar nada.
* **Sustituir la selección** (Mayús+S): en un campo de edición, cambia el texto seleccionado por su traducción. Escriba en su idioma, seleccione y envíe. Se puede deshacer con Control+Z. Si mientras se traduce cambia la selección, no se toca nada y la traducción queda en el portapapeles.

### En los dos sentidos

Con **Traducir en los dos sentidos** (Mayús+I, o la casilla de la pestaña General), lo que pida traducir y ya esté en su idioma se traduce al **segundo idioma**. Por ejemplo, con destino español y segundo idioma inglés, la misma orden traduce al español un mensaje en inglés y al inglés lo que usted haya escrito. No cambia la traducción simultánea. La orden de sustituir la selección trabaja siempre así.

Necesita un modelo de su idioma al segundo (en el ejemplo, de español a inglés), además del que ya usa para leer. Si falta, NVDA lo dice al activar la opción y puede descargarlo con Mayús+D en la capa de órdenes. Y si pide traducir un texto que ya está en su idioma con la opción desactivada, NVDA le recuerda, una vez por sesión, que puede activarla.

### Idiomas favoritos

En Opciones, pestaña «Perfiles y copias», botón **Idiomas favoritos**, guarde hasta nueve pares. Después, **0** y su número ponen ese par, y **9** pasa al siguiente. Al pulsar 0, NVDA dice la lista.

### Repasar las últimas traducciones

**Mayús+U** abre el repaso: **1** dice la última traducción, **2** la anterior, y así hasta **0**, la décima. Pulsar dos veces la misma cifra copia esa traducción. Puede pulsar varias cifras seguidas; Escape u otra tecla termina.

## Subtítulos, portapapeles y objetos vigilados

Se activan y desactivan con su orden y duran hasta que las desactive o cierre NVDA. La orden de estado (E) dice cuáles están activas. Las frases se dicen por orden; si se acumulan demasiadas, se saltan las más antiguas.

### Subtítulos

1. Active los subtítulos en el reproductor de la página (en YouTube, la tecla C) y vuelva al documento.
2. Pulse la tecla de la capa y **Mayús+V**.

NVDA traduce cada frase cuando termina, también con los subtítulos automáticos que aparecen palabra a palabra. Funciona en Chrome, Edge y Firefox mientras la página tiene el foco, con los reproductores de YouTube, Netflix, Prime Video, Disney+, Vimeo y los basados en video.js, JW Player, Shaka, Plyr y otros habituales.

Para **cualquier otro sonido** (un reproductor de vídeo, una videollamada, la radio) use los **subtítulos en directo de Windows 11**: ábralos con Windows+Control+L. La primera vez, Windows pide permiso y descarga el idioma del audio. Con ellos abiertos, Mayús+V traduce lo que transcriben, en cualquier ventana. Si la página muestra subtítulos, tienen prioridad para no decir todo dos veces.

En la pestaña «Subtítulos y portapapeles» puede elegir la fuente, si se dicen con voz, en braille o las dos cosas, cuánto se espera a que una frase termine y cada cuánto se leen. Con «Solo braille» se puede oír el vídeo y leer la traducción en la línea braille.

### Portapapeles

**Mayús+C** traduce solo todo lo que copie, sin más órdenes. Por defecto, solo en la aplicación donde lo activó. Lo que copian los gestores de contraseñas marcado como privado no se lee, ni lo que copia el propio XeTranslate.

### Un objeto

Lleve el navegador de objetos a un chat, un registro o la zona de texto de un juego y pulse **Mayús+O**. A partir de entonces se traduce cada línea nueva que aparezca en él, aunque esté en otra ventana. Mayús+O otra vez termina.

## Traducciones corregidas y paquetes

Cuando una traducción no le guste, pulse **Mayús+E** en la capa de órdenes: se abre el diálogo con el último texto y su traducción. Escriba la correcta y pulse **Guardar corrección** (Alt+G). Desde ese momento se dirá siempre así.

* La corrección vale solo en la aplicación escrita en **Solo en la aplicación**; déjelo vacío para que valga en todas.
* Si el texto tiene números, vale también con otros: al corregir «Quedan 3 vidas», queda corregido «Quedan 7 vidas». Los números 0 y 1 no se generalizan, porque cambian el plural.
* Las correcciones se guardan aparte de la memoria de traducciones: no se pierden al cambiar de modelo ni de opciones.
* En **Mostrar** (Alt+M) puede elegir las traducciones recordadas de cada aplicación, para repasarlas y corregir las que quiera.
* **Suprimir** en la lista quita una corrección.

**Exportar paquete** guarda en un archivo sus correcciones y términos fijos, los de una aplicación o todos, para dárselos a otra persona: por ejemplo, la traducción cuidada de un juego. **Importar paquete** los añade a los suyos; si coinciden, manda lo importado.

## Medir la velocidad

Herramientas, XeTranslate, «Medir la velocidad de los modelos...» (o Mayús+M) mide cuánto tarda cada modelo instalado en frases como las que dice NVDA, y dice si es ideal, bueno o lento para la voz simultánea. No use el equipo mientras mide. El resultado se puede copiar.

## Traducir la selección y el portapapeles

Con las órdenes «Traduce el texto seleccionado» (letra S de la capa) y «Traduce el texto del portapapeles» (letra C), XeTranslate dice «Traduciendo...» y después la traducción. Si el texto es largo y tarda, suena un aviso suave que se repite hasta que termina (se puede desactivar en las opciones). Estas traducciones usan los idiomas de origen y destino de las opciones.

En Opciones, pestaña «Herramientas», puede elegir además:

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
* Necesita un modelo del idioma en que escribe al idioma de destino: directo (por ejemplo, español → inglés), a través del inglés, o un modelo multilingüe (NLLB-200, SMaLL-100 o M2M-100) que tenga los dos idiomas.

## Traducir un archivo

Traduce un archivo completo a otro idioma y crea un archivo nuevo del mismo formato, con su estructura y su formato: estilos, títulos, tablas, imágenes, tiempos de los subtítulos, claves de los archivos de localización... El original nunca se modifica.

1. Abra Herramientas, XeTranslate, «Traducir un archivo...», o use la letra F de la capa o la tecla que haya asignado.
2. En **Qué traducir** (Alt+Q) elija «Un archivo» o «Todos los archivos de una carpeta».
3. En **Archivo o carpeta que quiere traducir**, escriba la ruta o pulse **Examinar** (Alt+X).
4. Elija el **Idioma de origen** («Automático» lo detecta con una muestra de todo el documento) y el **Idioma de destino**. Se recuerdan para la próxima vez.
5. **Guardar la traducción en** propone el mismo nombre con el idioma entre paréntesis, junto al original, por ejemplo «novela (en).epub» (con una carpeta, «Carpeta (en)»). Puede cambiarlo con **Cambiar destino** (Alt+M).
6. Si quiere revisar la traducción frase a frase, marque **Crear también una comparación del original y la traducción** (Alt+P): se guarda además «novela (en) (comparación).html», una tabla con cada fragmento original junto a su traducción, que se recorre con las órdenes de tabla de NVDA (Control+Alt+flechas).
7. Pulse **Traducir** (Alt+T).

Durante la traducción:

* La barra **Progreso** y el campo **Estado** dicen el porcentaje, cuántos fragmentos lleva y cuánto falta aproximadamente.
* **Cancelar la traducción** (Alt+C) la detiene al momento. No se guarda ningún archivo a medias.
* Puede cerrar el diálogo y seguir trabajando, incluso con la traducción simultánea en otra ventana: NVDA avisará al terminar. Al volver a abrir el diálogo verá el progreso. La orden de estado (letra E) también lo dice.
* Al terminar, **Abrir el archivo traducido** (Alt+B; con una carpeta, **Abrir la carpeta traducida**) y **Abrir la carpeta** (Alt+L) llevan al resultado.

Con una carpeta se traducen uno tras otro todos los archivos admitidos de la carpeta y sus subcarpetas, con la misma estructura en la carpeta de destino; el estado dice qué archivo va («Archivo 3 de 12») y al final, cuántos se tradujeron y cuáles dieron error.

Los fragmentos repetidos (muy frecuentes en subtítulos y hojas de cálculo) se traducen una sola vez. Como referencia, en un procesador i9-12900K un libro de unas 250 páginas tarda unos 5 minutos, y un relato de 60.000 caracteres, unos 14 segundos.

### Formatos admitidos

Todos sin programas externos (el botón **Formatos admitidos** del diálogo los enumera):

* Libros: EPUB (.epub) y FictionBook (.fb2).
* Documentos: Word (.docx, .docm, .dotx, .dotm), OpenDocument (.odt, .ott y los planos .fodt, .fods, .fodp), RTF (.rtf), texto (.txt, .text, .nfo), Markdown (.md, .markdown) y PDF (.pdf).
* Imágenes con texto (.png, .jpg, .jpeg, .bmp, .gif, .tif, .tiff), con el reconocimiento de texto de Windows.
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
* PDF: el texto de cada página, unido en párrafos. Un PDF no se puede reescribir conservando su diseño, así que la traducción se guarda como documento nuevo, una sección por página: HTML por defecto, o Word, OpenDocument, RTF, EPUB, Markdown o texto si cambia la extensión en «Guardar la traducción en». Los PDF escaneados (sin texto, con las páginas como imágenes JPEG) se leen con el reconocimiento de texto de Windows; los PDF protegidos con contraseña no se pueden leer.
* Imágenes: se reconoce su texto con el OCR de Windows y la traducción se guarda como documento nuevo, igual que los PDF.

No se admiten documentos antiguos de Word (.doc): conviértalos antes a DOCX, ODT, RTF o texto con su procesador de textos.

### Archivos de traducción de programas (.po y otros)

Al traducir archivos de localización se respeta todo lo que viene de la programación y no debe traducirse:

* Marcadores de formato: `%s`, `%d`, `%1$s`, `%(nombre)s` (también con espacios, como `%(number of participants)s`), `{0}`, `{nombre}`, `{0:.2f}`, `${variable}`, etiquetas como `<b>`, entidades como `&amp;`, direcciones web y rutas. El núcleo los aparta antes de traducir y los vuelve a poner después en su sitio; si el modelo perdiese alguno, se traduce por trozos para que ninguno se pierda.
* Letras de acceso: la «&» de Windows, wx y Qt (también en medio de una palabra, como «con&tenido») y la «_» de GTK al principio de una palabra. Se quitan antes de traducir y se vuelven a poner en la traducción, con la misma letra si aparece (para no repetir letras en un diálogo) o, si no, en la primera letra.
* Atajos de teclado tras un tabulador («&Abrir...\tCtrl+O»), los saltos de línea del principio y del final, «msgctxt», los comentarios, las marcas («#, c-format») y las entradas obsoletas («#~») no se tocan.
* Las formas plurales se adaptan al idioma de destino: la cabecera «Plural-Forms» y el número de «msgstr[n]» (tres en ruso o polaco, uno en japonés o chino...). La cabecera pasa a indicar el idioma nuevo y «charset=UTF-8».

Se ha comprobado con archivos reales (NVDA, GNOME Calculator, Gajim y el propio XeTranslate, más de 7000 mensajes): todos pasan la comprobación `msgfmt --check` de gettext sin errores y sin perder ningún marcador ni letra de acceso. La calidad de la traducción depende del modelo: revísela antes de publicarla, y use el glosario para los términos que deban traducirse siempre igual.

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

Las traducciones que usted pide (archivo, carpeta, texto largo, selección, portapapeles, escribir traducido, volver a traducir, alternativas, OCR y página completa) se hacen de una en una. Si pide otra mientras dura una, NVDA dice «Espere: ya hay una traducción en curso» y cuál es; cuando termine, puede pedir la siguiente.

Así siempre queda libre una parte del traductor para la traducción simultánea de la voz, que sigue funcionando con normalidad en cualquier ventana mientras se traduce un archivo. Medido con un documento de 468.000 caracteres: durante toda su traducción, la voz simultánea tardó de media 51 milésimas por frase y como mucho 86. Si en la pestaña «Motor y memoria» reduce «Traducciones simultáneas» a 1, la voz puede retrasarse mientras se traduce un archivo; se aconseja 2.

## Actualizaciones

XeTranslate se mantiene al día de dos formas, las dos configurables en Opciones, pestaña «Descargas y actualizaciones».

### Versiones nuevas del complemento

* Con **Buscar actualizaciones del complemento automáticamente** activado (lo está por defecto), XeTranslate comprueba en GitHub, unos segundos después de arrancar NVDA y luego una vez al día, si hay una versión nueva. Si no hay conexión o no hay novedades, no dice nada.
* Si la búsqueda automática falla, se repite al cabo de una hora, y cada vez más tarde si sigue fallando, hasta un máximo de un día. Si GitHub limita las consultas de su conexión, se espera el tiempo que indique, y si la versión publicada no supera la comprobación de la firma, un día. La búsqueda a mano funciona siempre, sin esperas.
* También puede comprobarlo cuando quiera con Herramientas, XeTranslate, **Buscar actualizaciones...**, que siempre informa del resultado.
* Si hay una versión nueva, se abre una ventana con la **versión** nueva y la instalada, el tamaño de la descarga y las **novedades** de esa versión en su idioma, que puede leer con las flechas. Sus botones:
  * **Descargar e instalar** (Alt+D): descarga la versión, comprueba que es auténtica y está completa, la instala y le ofrece reiniciar NVDA. Se conservan los modelos y la configuración.
  * **Recordar más tarde** (Alt+R o Escape): no instala ahora; se volverá a avisar en la próxima comprobación.
  * **Omitir esta versión** (Alt+O): no vuelve a avisar de esa versión (puede instalarla después con Buscar actualizaciones).
* Seguridad: cada versión publicada lleva un manifiesto firmado digitalmente por el autor (RSA de 3072 bits). XeTranslate solo instala un paquete si la firma es válida y su tamaño y su SHA-256 coinciden con los firmados, y si es de verdad XeTranslate en la versión anunciada. Un paquete alterado o sustituido no se instala. Todo va por HTTPS.

### Traducciones y manuales

Con **Actualizar idiomas y documentación automáticamente** activado (lo está por defecto), XeTranslate descarga, como mucho una vez al día, las traducciones de la interfaz y los manuales nuevos o corregidos en cuanto se publican en el repositorio, sin esperar a una versión nueva del complemento. Por ejemplo, si alguien traduce XeTranslate a otro idioma, lo recibirá sin reinstalar nada. Cuando se actualizan, NVDA lo avisa y los cambios se ven al reiniciar NVDA.

Usa el sistema Actualizador-Recursos-NVDA del autor: <https://github.com/hxebolax/Actualizador-Recursos-NVDA>. Para traducir XeTranslate a otro idioma, consulte el apartado «Idioma de la interfaz».

Si desactiva **Permitir la conexión a Internet para descargar modelos y diccionarios**, XeTranslate tampoco busca actualizaciones.

## Modo bilingüe, alternativas y traducciones dudosas

* **Modo bilingüe** (letra B de la capa, o la casilla en la pestaña «Traducción simultánea»): NVDA dice primero el texto original y después su traducción. Si el idioma de origen es fijo, cada parte se dice con la voz de su idioma.
* **Alternativas** (letra N): abre una ventana con varias traducciones posibles del último texto traducido, de la más a la menos probable, con su confianza (la mejor, alta, media, baja). **Intro** o **Copiar la elegida** la copia al portapapeles.
* **Volver a traducir con más calidad** (letra Q): traduce otra vez el último texto explorando más posibilidades (más lento) y dice el resultado.
* **Aviso de traducción dudosa** (pestaña «Sonidos», desactivado por defecto): suena un aviso corto cuando el modelo tiene poca confianza en su traducción, por ejemplo con texto sin sentido o con un idioma mal detectado. El umbral está ajustado para cada familia de modelos midiendo frases correctas y frases sin sentido, para que no suene con traducciones normales.

## Reconocimiento de texto (OCR) y modo juego

Para traducir lo que NVDA no puede leer como texto (imágenes, juegos, programas inaccesibles, vídeos con texto):

* **G**: reconoce y traduce el objeto del navegador. **V**: la ventana actual. **Z**: toda la pantalla. Suena un sonido de captura y después NVDA dice la traducción (o la muestra en un diálogo si activó «Mostrar en un diálogo la traducción de la selección y del texto reconocido»). Funciona también con la cortina de pantalla activada.
* **J**: **modo juego**. Lee la ventana cada poco tiempo (1,5 segundos por defecto, configurable) y traduce solo el texto nuevo que aparezca, por ejemplo los diálogos de un juego. Vuelva a pulsar J para desactivarlo.

Con **Traducir en los dos sentidos** activado, G, V y Z traducen al segundo idioma el texto que ya está en el de destino. El modo juego no: solo traduce a su idioma.

Se usa el reconocimiento de texto de Windows, sin conexión. En la pestaña «Herramientas», **Idioma del reconocimiento de texto** permite elegir el idioma; por defecto, el del idioma de origen si está instalado en Windows y, si no, el configurado en NVDA.

## Diccionarios sin conexión

Para consultar una palabra suelta con sus acepciones, sin conexión:

1. Abra Herramientas, XeTranslate, «Diccionarios sin conexión...» (o la letra 3 de la capa).
2. Pulse **Actualizar el catálogo** (Alt+C) la primera vez: descarga de freedict.org la lista de diccionarios (unos 350).
3. En **Mostrar** (Alt+M) elija «De mis idiomas», «Instalados» o «Todos», y en **Buscar idioma** (Alt+B) filtre por nombre o código.
4. Elija un diccionario y pulse **Descargar** (Alt+R) o Intro. Se comprueba su suma SHA-512 antes de instalarlo. **Eliminar** (Alt+L) lo quita.

Después, seleccione una palabra o sitúe el cursor de revisión sobre ella y pulse la letra **1** de la capa: se abre una ventana con sus traducciones y acepciones. Se usa el diccionario del idioma de origen al de destino de las opciones (con origen automático, se detecta el idioma de la palabra). Los diccionarios de FreeDict tienen sus propias licencias libres, normalmente GPL; la de cada uno se guarda en su carpeta.

## Traducir la página completa

En un navegador web o en un documento en modo exploración, la letra **2** de la capa traduce toda la página y la muestra en una ventana de NVDA, conservando los títulos (con su nivel) y las listas, para leerla con las teclas de navegación rápida de siempre (H para títulos, L para listas...). Si la página es enorme, guárdela y use «Traducir un archivo».

## Historial

La letra **Y** de la capa (o Herramientas, XeTranslate, «Historial de traducciones...») muestra las últimas traducciones, simultáneas y pedidas, de la más reciente a la más antigua, con el original, la aplicación, la hora y si fue dudosa. **Buscar en el historial** (Alt+B) filtra mientras escribe; **Intro** o **Copiar traducción** (Alt+C) copia la traducción; también **Copiar original**, **Copiar todo** y **Vaciar historial**. El historial solo se guarda en memoria (cuántas entradas, en la pestaña «Herramientas»; 0 lo desactiva). La letra **K** copia directamente la última traducción.

## Ayuda con Control+H

En cualquier ventana del complemento (opciones y sus pestañas, gestor de modelos, perfiles, glosario, configuración de listas, traducir un archivo, texto largo, escribir traducido, resultado de una traducción, historial, alternativas, diccionarios, asistente de idiomas, traducciones corregidas, idiomas favoritos, velocidad de los modelos y la ventana de nueva versión), **Control+H** dice el nombre del control enfocado, para qué sirve, qué cambia si lo modifica y qué valor se aconseja.

## Listas del complemento

Todas las listas (modelos, descargas, glosario, historial, alternativas, diccionarios) funcionan igual:

* **Flechas arriba y abajo**: cambiar de fila.
* **Flechas izquierda y derecha**: leer la columna anterior o la siguiente de la fila actual.
* **Control+1 a Control+9**: leer directamente esa columna.
* **Espacio**: marcar o desmarcar la casilla (en la lista de modelos). Espacio nunca abre nada.
* **Control+A** marca todo y **Control+Mayúsculas+A** lo desmarca.
* **Intro**: acción principal (en Modelos, la información; en Descargas, la explicación del error; en el historial y en las alternativas, copiar; en Diccionarios, descargar o eliminar).
* **Tecla Aplicaciones** o Mayúsculas+F10 en Descargas: menú con las acciones posibles.

Qué se dice al moverse por columnas, y qué columnas se ven en el gestor y en qué orden, se elige en Opciones, «Configurar listas y columnas».

## Gestor de modelos

Ventana no modal: puede cerrarla y las descargas continúan.

### Filtros

* **Origen** (Alt+O) y **Destino** (Alt+E): idiomas del modelo. Al abrir, el destino es el configurado.
* **Proveedor** (Alt+P): Todos, Firefox, OPUS-MT, Softcatalà, Argos, HPLT, NLLB-200, SMaLL-100, M2M-100 o el detector de idioma. Los multilingües (NLLB-200, SMaLL-100, M2M-100 y los modelos de grupo de OPUS-MT) aparecen con todos sus idiomas en los filtros de origen y destino.
* **Mostrar** (Alt+M): «Recomendados e instalados» (la mejor opción por par y proveedor; los modelos de grupo de OPUS-MT no se recomiendan), solo instalados, solo disponibles o todos los compatibles (incluye variantes grandes, más lentas, y los modelos de grupo).
* **Buscar** (Alt+B): filtra mientras escribe por nombre de idioma o identificador.

### Lista de modelos

* **Modelos** (Alt+L), con columnas configurables: par de idiomas, proveedor, versión, tamaño de la descarga, estado y calidad chrF (solo OPUS-MT la publica).
* Estados: «Instalado», «Disponible», «En cola», «Descargando 45 %», «Verificando», «Extrayendo», «Convirtiendo», «Probando», «Activando» y «No compatible», con el motivo.
* **Zona de resumen** (Alt+Z): cuántos modelos hay y cuántos ha marcado; si el par filtrado necesita dos modelos encadenados; fecha del catálogo.

### Botones

* **Descargar marcados** (Alt+G): descarga e instala los marcados, o el enfocado si no hay marcas. Antes indica el tamaño total y avisa si puede faltar espacio en el disco. Omite, y lo dice, los que ya están instalados, los que se están descargando y los no compatibles.
* **Quitar marcados** (Alt+Q): borra del disco los instalados marcados, o el enfocado si no hay marcas, con confirmación. Los marcados que no estén instalados se omiten y siguen marcados. Si otro programa tiene abierto algún archivo, el modelo deja de usarse y se termina de borrar al reiniciar NVDA.
* **Cancelar descargas** (Alt+C): detiene todas las descargas en curso (se pueden reanudar después).
* **Actualizar catálogo** (Alt+U): consulta qué ofrecen Firefox, OPUS-MT, Argos, HPLT y Softcatalà (NLLB-200, SMaLL-100 y M2M-100 van incluidos en el complemento, con sus archivos fijados por suma SHA-256).
* **Información** (Alt+I o Intro): detalles, licencia y atribución del modelo.
* **Usar como preferido** (Alt+F): fija el modelo para su par cuando hay varios. En un multilingüe pregunta cuándo usarlo: solo para el par elegido en los filtros, de cualquier idioma al de destino, para todos los idiomas, o solo cuando no haya otro modelo directo, que es lo normal. Si hay varios preferidos, manda el último que eligió. Para traducir directamente un par sin modelo propio (por ejemplo, chino → español) basta con tenerlo instalado.
* **Verificar** (Alt+V): comprueba los archivos con sumas SHA-256.
* **Exportar** (Alt+X) e **Importar** (Alt+T): paquetes «.xtmodel» para instalar en equipos sin Internet.
* **Cerrar** (Alt+R o Escape).

### Descargas y tareas

La lista **Descargas y tareas** (Alt+Y) muestra todas las descargas e instalaciones: en curso, en cola, en pausa, con error y completadas, con su progreso, velocidad y tiempo restante. Solo se activan las acciones válidas para la descarga enfocada:

* **Pausar** (Alt+S): detiene la descarga conservando lo descargado.
* **Reanudar** (Alt+N): continúa una descarga en pausa, cancelada o con error desde donde se quedó; si el servidor no lo permite, empieza de nuevo. En los modelos de Firefox no se vuelven a descargar los archivos ya completos y verificados.
* **Detalle del error** (Alt+D o Intro): explica qué falló (sin conexión, Internet desactivado, falta de espacio, archivo dañado, recurso retirado...) y qué hacer.
* **Limpiar historial** (Alt+H): quita las completadas, las que tienen error o están canceladas, las que están en pausa o todas las terminadas. No borra modelos instalados.

Debajo se indica el espacio libre en disco y lo que ocupan los modelos. NVDA anuncia el final de cada descarga aunque el gestor esté cerrado (se puede cambiar en la pestaña «Descargas y actualizaciones»).

## Opciones

Menú de NVDA, Preferencias, Opciones, categoría «XeTranslate (traductor)». Las opciones están ordenadas en pestañas: desde la lista de pestañas, las flechas izquierda y derecha cambian de pestaña, y desde cualquier control del panel, **Control+AvPág** y **Control+RePág** (Control+Tab sigue cambiando de categoría, como en todo NVDA). Cada opción tiene su ayuda con Control+H.

### Pestaña General

* **Idioma de origen**: «Automático (detectar)» o un idioma fijo. Con un idioma fijo, lo que ya esté claramente en el idioma destino se conserva.
* **Idioma de destino**: por defecto, el de la interfaz de NVDA.
* **Si no se detecta el idioma, suponer**: para textos muy cortos o ambiguos. Por defecto se conserva el original.
* **Activar la traducción al iniciar NVDA.**
* **Permitir la conexión a Internet para descargar modelos y diccionarios**: si se desactiva, XeTranslate no usa la red en absoluto.
* **Traducir en los dos sentidos los textos que se piden** y **Segundo idioma**: ver «En los dos sentidos».
* Botones **Asistente de idiomas**, **Gestor de modelos** y **Diccionarios sin conexión**.

### Pestaña Traducción simultánea

* **Detectar idiomas mezclados frase a frase.**
* **Conservar lo que ya está en el idioma destino.**
* **No traducir roles y estados que NVDA ya dice en su idioma** («botón», «marcado»...).
* **Cambiar la voz al idioma destino.**
* **Traducir la lectura continua.**
* **Empezar a hablar con la primera frase de los textos largos** (activado): no espera a tener todo el párrafo. No se aplica con el modo bilingüe ni con el filtro de idiomas.
* **Traducir por adelantado la línea siguiente en modo exploración** (activado): al moverse con las flechas por líneas o párrafos.
* **Mostrar la traducción en braille** (desactivado: el braille queda con el original).
* **Dejar fija la traducción en braille hasta cambiar de sitio** (desactivado): la traducción se queda en la línea braille en lugar de desaparecer a los pocos segundos. Necesita la opción anterior y que los mensajes en braille estén activados en las opciones de braille de NVDA. También funciona con la voz apagada.
* **Separar las palabras unidas con guiones bajos antes de traducir** (activado): «guardar_archivo» se traduce como «guardar archivo». Rutas, direcciones y correos no se tocan.
* **Modo bilingüe**: decir el original y después la traducción.
* **Traducir solo los mensajes y notificaciones**: traduce los avisos de NVDA y de las aplicaciones y las notificaciones de Windows, y deja en su idioma la navegación por menús, botones y documentos.
* **Filtro de idiomas** e **Idiomas del filtro**: traducir todos, no traducir nunca los idiomas marcados (por ejemplo, uno que usted entiende) o traducir solo los marcados. Se aplica a la voz simultánea y a la página completa.

### Pestaña Detección y tiempos

* **Umbral de confianza de la detección** (45 aconsejado).
* **Letras mínimas para traducir un texto** (2 aconsejado).
* **Tiempo máximo de espera de una traducción**: si se supera, se lee el original (2500 ms aconsejado).
* **Espera síncrona**: 0 (aconsejado) significa que NVDA nunca se detiene esperando una traducción.

### Pestaña Sonidos

* **Sonidos al activar y desactivar y en la capa de órdenes**: también al terminar descargas y traducciones largas, en los errores y al capturar la pantalla para el OCR.
* **Reproducir un sonido mientras se traduce un texto largo**: si tarda, suena un aviso suave hasta que termina. La traducción simultánea de la voz nunca lo usa.
* **Aviso sonoro cuando una traducción parece dudosa** (desactivado por defecto).
* **Al empezar una traducción pedida**: decir «Traduciendo...», solo un sonido o nada.

### Pestaña Herramientas

* **Mostrar en un diálogo la traducción de la selección y del texto reconocido** y **del portapapeles** (desactivados por defecto).
* **Copiar también la traducción al portapapeles** (desactivado por defecto).
* **Restaurar el portapapeles después de pegar un texto escrito** (activado, aconsejado).
* **Número de alternativas de traducción** (4).
* **Traducciones que guarda el historial** (100; 0 lo desactiva).
* **Idioma del reconocimiento de texto (OCR)** e **Intervalo del modo juego** (1500 milisegundos).

### Pestaña Subtítulos y portapapeles

* **Subtítulos que se traducen**: los del vídeo de la página o, si no hay, los subtítulos en directo de Windows; solo los primeros o solo los segundos.
* **Decir los subtítulos con**: voz y braille, solo voz o solo braille.
* **Decir también los que ya están en el idioma de destino** (desactivado).
* **Esperar a que el subtítulo deje de cambiar** (900 milisegundos) y **Leer los subtítulos cada** (400 milisegundos).
* **Traducir lo que se copie al portapapeles en**: la aplicación donde se activa o todas.

### Pestaña Motor y memoria

* **Haz de búsqueda** (1 aconsejado: lo más rápido y permite cancelar al instante).
* **Hilos por modelo** (1) y **Traducciones simultáneas** (2).
* **Frases de un texto a la vez** (0 = según el equipo): cuántas frases de un párrafo se traducen al mismo tiempo. 1 las traduce de una en una. Se nota con los modelos de Firefox.
* **Modelos cargados a la vez** (2): más modelos cambian de idioma sin esperas pero usan más memoria.
* **Entradas de la caché de traducciones** (4000; 0 la desactiva).
* **Guardar las traducciones de cada aplicación entre sesiones** (activado): los menús y botones que ya se tradujeron se dicen traducidos al instante también después de reiniciar NVDA. Se borra sola al cambiar de modelo, de familia o de glosario.
* **Reutilizar las traducciones que solo cambian en los números** (activado): después de traducir «3 mensajes nuevos», «7 mensajes nuevos» se dice al instante. No se aplica en idiomas cuyo plural depende de la cifra, como el ruso o el polaco.
* **Descargar de la memoria los modelos sin uso tras** (15 minutos; 0 = nunca): libera la memoria de los modelos que no se usan; se vuelven a cargar solos al necesitarlos.
* **Permitir rutas con idioma pivote**: encadenar dos modelos si no hay uno directo.
* **Familia preferida si hay varias**: Firefox (aconsejada), OPUS-MT, Softcatalà, Argos o HPLT. Los multilingües se usan solo si no hay otro modelo; entre ellos, primero NLLB-200, después SMaLL-100 y después M2M-100.
* Botón **Medir la velocidad de los modelos**.

### Pestaña Descargas y actualizaciones

* **Descargas simultáneas** (2).
* **Avisos de las descargas**: ninguno, al terminar o fallar, o también cada 25 %.
* **Cuando falte el modelo de un idioma**: no avisar, avisar con la voz una vez por idioma (de fábrica) o preguntar si se descarga.
* **Buscar actualizaciones del complemento automáticamente** y **Actualizar idiomas y documentación automáticamente**: ver el apartado «Actualizaciones».

### Pestaña Perfiles y copias

* Botones **Perfiles por aplicación y sitio web**, **Términos fijos (glosario)**, **Configurar listas y columnas**, **Exportar la configuración** e **Importar la configuración**. Exportar guarda en un archivo JSON todas las opciones, los perfiles, los modelos preferidos, el glosario y las traducciones corregidas (no los modelos), para tener una copia o llevarlos a otro equipo; al importar, las opciones que no existan o no sean válidas se ignoran.
* Botones **Traducciones corregidas y paquetes** e **Idiomas favoritos**.
* **Borrar todo rastro de XeTranslate al desinstalarlo** (desactivada por defecto): si está marcada cuando quite el complemento en la tienda de complementos, al reiniciar NVDA no queda nada de XeTranslate: su sección de la configuración de NVDA (nvda.ini y los perfiles de configuración), las teclas que le asignó en Gestos de entrada y la carpeta «xeTranslate» de la configuración de usuario con los modelos, diccionarios, memoria de traducciones y glosario. Al actualizar el complemento nunca se borra nada. Si está desmarcada, todo se conserva y una reinstalación lo encuentra como estaba.

### Perfiles por aplicación y por sitio web

Para cada aplicación (por el nombre de su módulo de NVDA, por ejemplo «firefox» o «winword»): traducir según la configuración general, siempre o nunca, con idioma de origen y destino propios. **Añadir aplicación** propone la última aplicación usada. También se cambia al vuelo con la orden «Cambia el modo de traducción para la aplicación actual» (letra P de la capa).

Para un **sitio web**, use **Añadir sitio web** y escriba su dirección, por ejemplo «bbc.com» (se propone el de la página en la que estaba), o la orden «Cambia el modo de traducción para el sitio web actual» (Mayús+P) dentro de la página. Vale también para sus subdominios («news.bbc.com»), salvo que tengan su propio perfil. El perfil del sitio manda sobre el del navegador. Solo se guarda el nombre del sitio, nunca la página.

### Términos fijos (glosario)

Traducciones que tienen prioridad:

* **Sustituir el texto completo antes de traducir**: si todo el fragmento coincide (por ejemplo, el botón «Home» se dirá «Inicio»).
* **Corregir palabras en la traducción**: cambia una palabra dentro de cualquier traducción.
* **Respetar el término dentro de las frases**: protege una palabra o nombre al traducir (por ejemplo, el nombre de un programa o de una marca) y lo pone como usted indique, sin estropear el resto de la frase.

Cada entrada indica el idioma de origen (o «Cualquiera»), el de destino y si distingue mayúsculas. **Importar** admite JSON o texto tabulado (origen, destino, original, traducción). Con **Solo en la aplicación**, el término vale únicamente en ella; vacío, en todas.

### Configurar listas y columnas

* Qué se dice al leer una celda: número de fila, nombre de la columna y contenido (si se desactivan los tres, se dice el contenido).
* Columnas del gestor de modelos: márquelas para mostrarlas y ordénelas con **Subir** y **Bajar**. **Restablecer** vuelve a los valores de fábrica.

## Cómo funciona la traducción simultánea

Cuando NVDA va a hablar, XeTranslate recibe el texto antes que el sintetizador. Si la traducción ya está en la memoria, se dice al instante. Si no, la voz original se aplaza unas milésimas mientras la DLL traduce en segundo plano, y después se dice la traducción en el mismo orden, con todas las pausas, cambios de tono e índices de lectura continua. Un párrafo largo se empieza a decir con la primera frase que está lista. Pulsar Control, cambiar de foco o cualquier otra cancelación de la voz descarta lo pendiente: nunca reaparece un mensaje cancelado. Si algo falla o tarda demasiado, se lee el original una sola vez.

Nunca se traducen los campos de contraseña, el deletreo letra a letra, la propia interfaz de NVDA y sus complementos, nada en el escritorio seguro ni nada mientras Windows está bloqueado (pantalla de bloqueo).

Con la voz de NVDA desactivada o en modo pitidos no se traduce nada, porque NVDA no lo diría, salvo que tenga activado «Mostrar la traducción en braille»: entonces la traducción se muestra en la línea braille. En el modo de voz «a petición», NVDA solo habla con las órdenes que lo piden (por ejemplo, decir el título); entonces XeTranslate espera la traducción como mucho un segundo y medio y, si no llega a tiempo, se dice el original. Las órdenes de XeTranslate que solo sirven para decir algo (estado, repetir el original o la traducción, detectar el idioma y copiar la última traducción) hablan también en ese modo.

## Dónde se guardan los datos

Los modelos, el catálogo, el glosario, las traducciones corregidas («correcciones.json»), los diccionarios y la memoria de traducciones por aplicación (subcarpeta «cache») se guardan en la carpeta de configuración de NVDA, subcarpeta «xeTranslate» (en una copia portátil, dentro de su carpeta de configuración). No se pierden al actualizar el complemento. Al desinstalarlo, esa carpeta se conserva, salvo que haya marcado «Borrar todo rastro de XeTranslate al desinstalarlo» en la pestaña «Perfiles y copias»: entonces se borran también la carpeta, la configuración y los gestos del complemento.

## Idioma de la interfaz

El complemento usa el idioma de NVDA: español, inglés o turco (traducción de Umut KORKMAZ). Si no hay traducción al idioma de NVDA, sale en inglés (en español si NVDA está en catalán, gallego, euskera, aragonés o asturiano). Para traducirlo a otro idioma, use la plantilla `xeTranslate.pot` del repositorio con Poedit (ver docs/Traducciones.md en el proyecto).

## Privacidad

* La traducción y la detección son completamente locales.
* Solo «Actualizar catálogo», las descargas y las actualizaciones conectan con los servidores oficiales de los proveedores (Mozilla, Universidad de Helsinki, Argos, Hugging Face para HPLT, Softcatalà, NLLB-200, SMaLL-100, M2M-100 y los OPUS-MT «tiny», FreeDict, GitHub, Facebook para fastText y PyPI, files.pythonhosted.org, para el detector preciso), siempre por HTTPS y nunca con su texto. Los archivos se comprueban con sumas SHA-256 (SHA-512 en FreeDict).
* El reconocimiento de texto usa el OCR de Windows, también sin conexión.
* El historial vive solo en memoria. La memoria de traducciones por aplicación se guarda en su equipo (se puede desactivar en «Motor y memoria»); nunca sale de él.

## Licencias

XeTranslate es software libre: Copyright (C) 2026 Héctor J. Benítez Corredera, bajo la GNU GPL versión 2 o posterior (la misma familia de licencias que NVDA). Los componentes de terceros y sus licencias están en AVISOS_TERCEROS.txt y en «Acerca de XeTranslate».

Los modelos no se incluyen; se descargan desde sus autores:

* Firefox Translations (Mozilla): MPL 2.0.
* OPUS-MT (Helsinki-NLP, Tatoeba Challenge): CC-BY 4.0. Cite: Tiedemann y Thottingal, «OPUS-MT — Building open translation services for the World», EAMT 2020.
* Argos Translate: licencia y atribución en el README de cada paquete (botón Información).
* HPLT: CC-BY 4.0 (proyecto HPLT, financiado por la Unión Europea).
* NLLB-200 (Meta): CC-BY-NC 4.0, solo para uso no comercial.
* M2M-100 (Meta): MIT.
* OPUS-MT «tiny» de Hugging Face: CC-BY 4.0 o Apache-2.0, según el modelo.
* Softcatalà: MIT (los datos con los que se entrenaron tienen sus propias licencias, citadas en su proyecto).
* SMaLL-100 (Alireza Mohammadshahi y otros, a partir de M2M-100 de Meta): MIT.
* Diccionarios FreeDict: cada uno con su licencia libre (normalmente GPL), guardada en su carpeta.
* fastText lid.176: CC BY-SA 3.0 (Facebook AI Research).
* Detector ELD: Apache 2.0 (Nito T.M.).

Los sonidos nuevos son de OpenGameArt con licencia CC0 (dominio público); el detalle está en la carpeta «sonidos», archivo CREDITOS.txt.

## Solución de problemas

* **No pasa nada al pulsar una tecla**: el complemento no trae teclas; asígnelas en Gestos de entrada (apartado «Asignar teclas») o use el menú.
* **No se traduce nada**: con la orden de estado (letra E de la capa) compruebe que la traducción está activada y que hay un modelo para sus idiomas. Con origen automático y textos muy cortos, instale el detector preciso o elija un idioma en «Si no se detecta el idioma, suponer».
* **Un texto concreto no se traduce**: justo después de oírlo, pulse **Mayús+Q** en la capa de órdenes. NVDA dice el motivo o, si sí se traduce, los idiomas y el modelo.
* **Necesita pedir ayuda**: **Mayús+R** en la capa, o «Informe para pedir ayuda» en el menú, muestra un texto con las versiones, el equipo, los modelos instalados, las opciones cambiadas y los últimos errores. No lleva lo que ha leído o traducido, ni direcciones web, ni nombres de sitios o carpetas. Léalo y use **Copiar al portapapeles**; XeTranslate no lo envía a ninguna parte.
* **Al traducir dice «Espere: ya hay una traducción en curso»**: termine o cancele la traducción anterior (en Traducir un archivo o en Traducir un texto largo) y vuelva a intentarlo. La orden de estado (letra E) dice cuál está en curso.
* **Un archivo no se puede traducir**: compruebe que su formato está en la lista de formatos admitidos y que el archivo no está dañado ni abierto en exclusiva por otro programa. Para .doc, conviértalo antes. Un PDF protegido con contraseña no se puede leer.
* **El OCR dice que no está disponible**: instale un idioma con reconocimiento de texto en Windows (Configuración, Hora e idioma, Idioma, opciones del idioma).
* **La letra 1 dice que no hay diccionario**: instale el de sus idiomas en «Diccionarios sin conexión». Con origen automático, la palabra puede detectarse en otro idioma: elija un idioma de origen fijo o seleccione más texto.
* **Escribir traducido no pega nada**: compruebe que el foco estaba en un campo de texto antes de abrir el diálogo. Si no lo estaba, la traducción queda en el portapapeles y puede pegarla con Control+V.
* **Un modelo aparece como «No compatible»**: usa una arquitectura que el núcleo no admite. Elija otro modelo para el par o un modelo multilingüe. Los OPUS-MT «tiny», que antes salían así, funcionan desde la versión 1.1.3.
* **Los subtítulos no se traducen**: compruebe que están activados en el reproductor, que el foco está en la página y que hay un modelo de su idioma. En aplicaciones que no son un navegador use los subtítulos en directo de Windows (Windows+Control+L).
* **La traducción no sale en la línea braille**: active «Mostrar la traducción en braille» y, en las opciones de braille de NVDA, «Mostrar mensajes».
* **Una traducción se dice mal siempre**: corríjala con Mayús+E en la capa de órdenes.
* **Una descarga falla**: sitúese en ella, pulse Detalle del error y siga la indicación; casi siempre basta con Reanudar.
* **NVDA va lento o usa mucha memoria**: use modelos de Firefox, reduzca «Modelos cargados a la vez», evite las variantes «big» y deje NLLB-200, SMaLL-100 y M2M-100 para los pares que no tengan otro modelo (cada uno ocupa entre 350 y 650 MB de memoria). La opción «Descargar de la memoria los modelos sin uso» libera la memoria cuando no se usan.
* **La primera frase tarda tras un rato sin traducir**: el modelo se había descargado de la memoria por no usarse; se vuelve a cargar solo. Puede ponerlo a 0 en «Motor y memoria» para mantenerlo siempre cargado.
* **Si NVDA dejase de responder**: reinícielo sin complementos (menú Salir, «Reiniciar con complementos desactivados», o mantenga pulsada Mayúsculas al iniciar NVDA) y desactive XeTranslate en la tienda de complementos.
