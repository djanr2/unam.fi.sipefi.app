# -*- coding: utf-8 -*-
"""Nombre institucional de Formación Complementaria con hasta tres modalidades."""
import re

_CONECTOR_FINAL = re.compile(r"\s+(DE LA|DE LAS|DE LOS|DEL|DE)$", re.IGNORECASE)


def construir_nombre_formacion(prefijos, nombre_apoyo):
    """Construye el nombre respetando el orden de selección y los prefijos del catálogo.

    Una modalidad:  PREFIJO + ASIGNATURA
    Dos modalidades: RAÍZ1 y PREFIJO2 + ASIGNATURA
    Tres modalidades: RAÍZ1, RAÍZ2 o PREFIJO3 + ASIGNATURA

    Se conserva una sola preposición al final de las modalidades.
    """
    prefijos = [" ".join(str(p or "").split()) for p in prefijos]
    if not 1 <= len(prefijos) <= 3 or not all(prefijos):
        raise ValueError("Se requieren de una a tres modalidades con prefijos válidos.")

    if len(prefijos) == 1:
        encabezado = prefijos[0]
    else:
        raices = [_CONECTOR_FINAL.sub("", p) for p in prefijos[:-1]]
        ultima = prefijos[-1]
        if not _CONECTOR_FINAL.search(ultima):
            # Si el último no tiene preposición, usar la última disponible.
            conector = next(
                (m.group(1) for p in reversed(prefijos[:-1])
                 if (m := _CONECTOR_FINAL.search(p))),
                "de",
            )
            ultima = f"{ultima} {conector}"
        encabezado = (f"{raices[0]} y {ultima}" if len(prefijos) == 2
                      else f"{raices[0]}, {raices[1]} o {ultima}")

    apoyo = " ".join(str(nombre_apoyo or "").split())
    return f"{encabezado} {apoyo}. FORMACIÓN COMPLEMENTARIA".upper()
