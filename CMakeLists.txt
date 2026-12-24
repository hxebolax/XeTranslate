# XeTranslate: núcleo nativo de traducción offline (DLL única x64).
#
# Dependencias precompiladas como bibliotecas estáticas en adjuntos/dependencias
# (ver scripts/CompilarDependencias.ps1):
#   - CTranslate2 (motor de inferencia) con oneDNN (GEMM int8/float, despacho por CPU)
#   - SentencePiece (tokenización)
# Dependencias compiladas aquí desde adjuntos/repos:
#   - miniz (ZIP), fastText (detección de idioma), nlohmann/json (cabecera)

cmake_minimum_required(VERSION 3.21)
cmake_policy(SET CMP0091 NEW)
project(XeTranslate VERSION 1.1.5 LANGUAGES C CXX)

if(NOT CMAKE_SIZEOF_VOID_P EQUAL 8)
	message(FATAL_ERROR "XeTranslate solo admite compilación x64 (AMD64).")
endif()
if(NOT MSVC)
	message(FATAL_ERROR "XeTranslate se compila con MSVC.")
endif()

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
# Runtime de C/C++ estático: la DLL no depende de vcruntime140*.dll.
set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded")

set(XT_ADJUNTOS "${CMAKE_SOURCE_DIR}/adjuntos" CACHE PATH "Carpeta adjuntos con repos y dependencias")
set(XT_REPOS "${XT_ADJUNTOS}/repos")
set(XT_DEPS "${XT_ADJUNTOS}/dependencias")

# ---------------------------------------------------------------- terceros
add_library(xt_miniz STATIC
	${XT_REPOS}/miniz/miniz.c
	${XT_REPOS}/miniz/miniz_tdef.c
	${XT_REPOS}/miniz/miniz_tinfl.c
	${XT_REPOS}/miniz/miniz_zip.c
)
target_include_directories(xt_miniz PUBLIC ${XT_REPOS}/miniz ${CMAKE_SOURCE_DIR}/src/terceros)
target_compile_definitions(xt_miniz PUBLIC MINIZ_NO_ZLIB_COMPATIBLE_NAMES _CRT_SECURE_NO_WARNINGS)

# zstd: solo descompresión (adjuntos .zst de los modelos de Firefox).
file(GLOB XT_ZSTD_SRC ${XT_REPOS}/zstd/lib/common/*.c ${XT_REPOS}/zstd/lib/decompress/*.c)
add_library(xt_zstd STATIC ${XT_ZSTD_SRC})
target_include_directories(xt_zstd PUBLIC ${XT_REPOS}/zstd/lib)
target_compile_definitions(xt_zstd PRIVATE ZSTD_DISABLE_ASM=1 ZSTD_LEGACY_SUPPORT=0 XXH_NAMESPACE=XT_ZSTD_)
target_compile_options(xt_zstd PRIVATE /w)

file(GLOB XT_FASTTEXT_SRC ${XT_REPOS}/fasttext/src/*.cc)
list(FILTER XT_FASTTEXT_SRC EXCLUDE REGEX ".*/main\\.cc$")
add_library(xt_fasttext STATIC ${XT_FASTTEXT_SRC})
target_include_directories(xt_fasttext PUBLIC ${XT_REPOS}/fasttext/src)
target_compile_definitions(xt_fasttext PRIVATE _CRT_SECURE_NO_WARNINGS NOMINMAX)
target_compile_options(xt_fasttext PRIVATE /EHsc /w /utf-8)

# ---------------------------------------------------------------- DLL
set(XT_SOURCES
	src/api.cpp
	src/util.cpp
	src/idiomas.cpp
	src/red.cpp
	src/zipseguro.cpp
	src/conversor_marian.cpp
	src/catalogo.cpp
	src/motor.cpp
	src/motor_marian.cpp
	src/detector.cpp
	src/detector_eld.cpp
	src/segmentador.cpp
	src/moses.cpp
	src/tareas.cpp
	src/traductor.cpp
	src/instancia.cpp
	src/version.rc
)
add_library(XeTranslate SHARED ${XT_SOURCES})
target_include_directories(XeTranslate PRIVATE
	${CMAKE_SOURCE_DIR}/include
	${CMAKE_SOURCE_DIR}/src
	${XT_DEPS}/ct2/include
	${XT_DEPS}/onednn/include
	${XT_REPOS}/sentencepiece/src
	${XT_REPOS}/nlohmann_json/single_include
)
target_compile_definitions(XeTranslate PRIVATE
	XT_BUILDING_DLL
	UNICODE _UNICODE NOMINMAX WIN32_LEAN_AND_MEAN
	_CRT_SECURE_NO_WARNINGS
	XT_VERSION_STRING="${PROJECT_VERSION}"
)
target_compile_options(XeTranslate PRIVATE /W3 /EHsc /utf-8 /permissive- /Zc:__cplusplus /d2FH4- /guard:cf /GS)
target_link_options(XeTranslate PRIVATE /OPT:REF /OPT:ICF /GUARD:CF /DYNAMICBASE /NXCOMPAT /HIGHENTROPYVA)
target_link_libraries(XeTranslate PRIVATE
	${XT_DEPS}/ct2/lib/ctranslate2.lib
	${XT_DEPS}/build-ct2/third_party/cpu_features/cpu_features.lib
	${XT_DEPS}/onednn/lib/dnnl.lib
	${XT_DEPS}/spm/lib/sentencepiece.lib
	xt_miniz
	xt_fasttext
	xt_zstd
	winhttp bcrypt shlwapi
)
set_target_properties(XeTranslate PROPERTIES OUTPUT_NAME "XeTranslate" PREFIX "")

# Herramienta de pruebas nativa (solo desarrollo).
add_executable(xt_pruebas tests/nativas/xt_pruebas.cpp)
target_include_directories(xt_pruebas PRIVATE ${CMAKE_SOURCE_DIR}/include)
target_compile_options(xt_pruebas PRIVATE /W3 /EHsc /utf-8)
target_link_libraries(xt_pruebas PRIVATE XeTranslate)

# Comparación del tokenizador Moses+BPE con la referencia de Python (solo desarrollo).
add_executable(xt_prueba_moses tests/nativas/prueba_moses.cpp src/moses.cpp src/util.cpp)
target_include_directories(xt_prueba_moses PRIVATE ${CMAKE_SOURCE_DIR}/include ${CMAKE_SOURCE_DIR}/src)
target_compile_definitions(xt_prueba_moses PRIVATE UNICODE _UNICODE NOMINMAX WIN32_LEAN_AND_MEAN XT_BUILDING_DLL)
target_compile_options(xt_prueba_moses PRIVATE /W3 /EHsc /utf-8)
target_link_libraries(xt_prueba_moses PRIVATE bcrypt)

install(TARGETS XeTranslate RUNTIME DESTINATION bin ARCHIVE DESTINATION lib)
install(FILES include/XeTranslate.h DESTINATION include)
