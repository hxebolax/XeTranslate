# Pruebas de XeTranslate

## Automáticas (ejecutadas el 2026-12-21, Windows 11 x64, i9-12900K, Python 3.13.13 x64)

```powershell
powershell -ExecutionPolicy Bypass -File scripts\Probar.ps1
```

| Batería | Archivo | Resultado |
|---|---|---|
| Cliente Python + DLL + modelos reales (30 pruebas) | `tests/python/test_cliente.py` | 30 correctas |
| Interceptor de voz con NVDA simulado + DLL real (35 pruebas) | `tests/python/test_interceptor.py` | 35 correctas |
| Frases a la vez y resultado parcial de la DLL (9 pruebas) | `tests/python/test_v116_dll.py` | 9 correctas |
| Conversor Marian nativo frente a `ct2-marian-converter` 4.6.0 | manual, ver abajo | `model.bin` idéntico (SHA-256 `551cefdb…48ca`) |
| Verificación del paquete .nvda-addon | `scripts/verificar_paquete.py` | correcto: único binario `XeTranslate.dll` AMD64; importa solo `kernel32`, `winhttp`, `bcrypt` |
| Estrés nativo (4 hilos, cancelaciones) | `build/xt_pruebas.exe <datos> estres en es 200` | ver sección de estrés |

Cubren: traducción real en→es y es→en (OPUS-MT) y en→es (Argos), negaciones, frases nuevas, mezcla de idiomas con aviso estructurado para el idioma sin modelo, conservación del destino, espacios y saltos, URL protegidas, vacío y números, Unicode y emojis, textos largos, mayúsculas, caché, errores diferenciados, detección por escritura y estadística, trabajos asíncronos, cancelación individual y por grupo, concurrencia, exportación e importación en otro perfil con rutas con espacios y «ñ», verificación, eliminación y paquete dañado. En el interceptor: aplazamiento sin bloqueo, orden de entrega, cancelación (nada cancelado reaparece), veinte flechas seguidas (solo se oye la última), caché inmediata, deletreo intacto, callbacks y prioridad conservados, mensajes propios sin traducir, vocabulario de NVDA, plazo vencido (original una sola vez), destino conservado y contexto excluido.

**Importante:** el arnés simula los módulos de NVDA; no sustituye la prueba con NVDA real.

### Comprobación del conversor

```powershell
adjuntos\herramientas\venv\Scripts\ct2-marian-converter --model_path <npz> --vocab_paths <vocab.yml> --output_dir ref --quantization int8
certutil -hashfile ref\model.bin SHA256
certutil -hashfile <datos>\modelos\opusmt_eng-spa_opus-2021-02-19\model\model.bin SHA256
```

### Red bloqueada

Con `network_enabled=false` se comprueba que catálogo y descargas devuelven `XT_E_NETWORK_DISABLED` (prueba `test_red_deshabilitada`). La traducción y la detección no contienen código de red: la única unidad que usa WinHTTP es `src/red.cpp`, llamada solo desde `actualizar_catalogo` y `tarea_descarga`. Pendiente: medir con un cortafuegos que bloquee el tráfico saliente de `python.exe` y comprobar cero intentos de conexión (por ejemplo con el Monitor de recursos de Windows).

## Con los módulos auténticos de NVDA (1.1.3)

`tests/nvda_real/` carga el código de un NVDA instalado (`library.zip`) en un Python 3.13 x64, con una carpeta de configuración temporal; no toca el NVDA que esté en marcha:

```powershell
py -3.13 -X utf8 tests\nvda_real\prueba_nvda.py
```

18 pruebas correctas el 2026-12-22 con NVDA 2026.3.2: carga del complemento, capa de órdenes, favoritos, dos sentidos, repaso, braille con el controlador de una línea braille virtual, panel de opciones, diálogos, correcciones, aviso de idioma que falta, portapapeles simulado, subtítulos, palabra y línea de un control de edición real, sustituir la selección (con el pegado simulado) y objeto vigilado. No cubre el sintetizador, el foco del sistema, el teclado real ni la ventana auténtica de los subtítulos en directo de Windows.

`tests/python/test_motores.py` prueba los modelos nuevos si `XT_DATOS_MOTORES` apunta a una carpeta de datos con ellos instalados, y `tests/python/test_v113.py` las funciones nuevas del complemento.

El detector preciso y el borrado de modelos (mezclados, repetidos y con archivos en uso) se prueban en `test_motores.py` con `XT_DATOS_ELD`, una carpeta de datos con el detector instalado. Las descargas reales (lotes con errores, repetidos, pausadas, canceladas y reanudadas) necesitan Internet y solo se ejecutan con `XT_RED=1`. Las marcas mezcladas del gestor están en `test_dialogos_wx.py`.

## Validación manual con NVDA (pendiente de realizar por una persona)

Requisitos: NVDA 2026.1 o 2027.1 de 64 bits. Instale `dist/xeTranslate-1.0.0.nvda-addon` y reinicie NVDA.

1. **Instalación de modelos.** NVDA+Control+Mayúsculas+X, M. Compruebe que el foco cae en la lista «Modelos», que NVDA anuncia «marcado / no marcado» al pulsar Espacio, que Control+A marca todos y que los botones tienen las letras indicadas. Marque «inglés → español» (OPUS-MT) y el detector; Descargar marcados. Cierre el gestor: al terminar, NVDA debe anunciar «Modelo instalado: …».
2. **Activación.** NVDA+Control+Mayúsculas+T: pitido agudo y «Traducción simultánea activada: Automático a español».
3. **Navegación.** Abra una aplicación o web en inglés. Muévase con Tab y flechas: se oye la traducción con poca demora. Pulse 20 veces Flecha abajo en un segundo en una lista: solo debe oírse el último elemento, sin mensajes antiguos.
4. **Control durante una traducción**: pulse Control justo tras mover el foco: la voz se calla y nada reaparece.
5. **Lectura continua** (NVDA+Flecha abajo) durante diez minutos en un texto inglés: lectura continua sin cortes, en orden, y el cursor avanza sincronizado.
6. **Mixto**: lea un documento con frases en inglés y en español: lo español se conserva.
7. **Contraseñas**: en un campo de contraseña no se traduce nada.
8. **Deletreo**: NVDA+Flecha arriba tres veces o leer por caracteres: sin traducir.
9. **Interfaz de NVDA**: menú de NVDA y diálogos de opciones en español: sin traducir.
10. **Perfiles**: en una aplicación, capa y P hasta «nunca traducir»; compruebe que allí no se traduce y en otras sí.
11. **Repetir original** (capa, R) y **traducción** (capa, U).
12. **Desactivar el complemento** desde la tienda con traducciones en curso y reiniciar NVDA: debe cerrarse sin bloqueos.
13. **Cierre de NVDA** con una descarga en curso: NVDA se cierra en pocos segundos; al volver a descargar se reanuda.
14. **Texto largo** (1.1.6): en una página en inglés, muévase por párrafos (Control+Flecha abajo): la voz empieza enseguida y dice el párrafo entero, sin repetir ni saltarse nada. Pulse Control a mitad: se calla y no vuelve.
15. **Adelanto** (1.1.6): baje línea a línea al ritmo de lectura: a partir de la segunda no hay espera.
16. **Sitios web** (1.1.6): en una página, capa y Mayús+P hasta «nunca traducir»: ese sitio no se traduce y otro sí. En Firefox y en Chrome o Edge.
17. **Motivo e informe** (1.1.6): capa y Mayús+Q tras un texto sin traducir; Mayús+R: revise que no hay datos personales.

Anote para cada punto: resultado, versión de NVDA, sintetizador y cualquier anomalía del registro (NVDA+F1).
