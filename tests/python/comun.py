# -*- coding: utf-8 -*-
# Copyright (C) 2026 Héctor J. Benítez Corredera <xebolax@gmail.com>. Licencia GPL-2.0-or-later (ver COPYING.txt).
"""Rutas comunes de las pruebas Python (solo biblioteca estándar)."""

import os
import sys

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DLL = os.environ.get("XT_DLL", os.path.join(RAIZ, "build", "XeTranslate.dll"))
# Carpeta de datos con modelos reales instalados (en->es y es->en de OPUS-MT, Argos en->es, fastText).
DATOS = os.environ.get("XT_DATOS", os.path.join(RAIZ, "adjuntos", "pruebas", "datos1"))

sys.path.insert(0, os.path.join(RAIZ, "python"))
