# -*- coding: utf-8 -*-
"""Nombre institucional de Formación Complementaria a partir de 1 o 2 prefijos de catálogo."""
import re

_CONECTOR_FINAL = re.compile(r"\s+(DE LA|DE LAS|DE LOS|DEL|DE)$", re.IGNORECASE)


def construir_nombre_formacion(prefijos, nombre_apoyo):
    """Respeta el prefijo original con una modalidad y el orden con dos.

    Se conserva la preposición de cierre del segundo prefijo (o del primero
    cuando el segundo no la trae), sin duplicarla entre ambas modalidades.
    """
    prefijos = [" ".join(str(p or "").split()) for p in prefijos]
    if len(prefijos) not in (1, 2) or not all(prefijos):
        raise ValueError("Se requiere una o dos modalidades con prefijo válido.")

    if len(prefijos) == 1:
        encabezado = prefijos[0]
    else:
        primero, segundo = prefijos
        coincidencia_primero = _CONECTOR_FINAL.search(primero)
        coincidencia_segundo = _CONECTOR_FINAL.search(segundo)
        raiz_primera = _CONECTOR_FINAL.sub("", primero) if coincidencia_primero else primero
        if coincidencia_segundo:
            segunda_parte = segundo
        elif coincidencia_primero:
            segunda_parte = f"{segundo} {coincidencia_primero.group(1)}"
        else:
            # Ambos prefijos sin preposición: unir y añadir "de" antes del apoyo.
            segunda_parte = f"{segundo} de"
        encabezado = f"{raiz_primera} y {segunda_parte}"

    apoyo = " ".join(str(nombre_apoyo or "").split())
    return f"{encabezado} {apoyo}. FORMACIÓN COMPLEMENTARIA".upper()
