# -*- coding: utf-8 -*-
import logging
import re

from django.db import IntegrityError

from sipefi_apps.formacion_complementaria.modelo.ConsultasBD import ConsultasBD
from sipefi_apps.formacion_complementaria.modelo.excepciones import FormacionComplementariaError
from sipefi_apps.formacion_complementaria.servicio.nombres import construir_nombre_formacion
from sipefi_apps.formacion_complementaria.validadores.validaciones import (
    decimal_opcional,
    entero_opcional,
    entero_requerido,
    lista,
    texto,
    validar_payload_base,
)


logger = logging.getLogger(__name__)


class FormacionComplementariaService:
    ESTATUS_BORRADOR = 1
    ESTATUS_COMPLETADA = 2
    SEMANAS_SEMESTRE = 16
    TIPO_IMPARTICION_SEMESTRAL = "SEMESTRAL"
    TIPO_IMPARTICION_INTERSEMESTRAL = "INTERSEMESTRAL"
    TIPOS_IMPARTICION = {TIPO_IMPARTICION_SEMESTRAL, TIPO_IMPARTICION_INTERSEMESTRAL}
    TIPO_PRACTICO = 2
    CARACTER_OPTATIVO = 2
    MAX_JUSTIFICACION = 12000

    def __init__(self):
        self.db = ConsultasBD()

    def datos_iniciales(self, id_usuario):
        return {
            "catalogos": self.db.catalogos(),
            "asignaturas": self.db.asignaturas_disponibles(id_usuario),
            "solicitudes": self.db.listar_propias(id_usuario),
        }

    def listar(self, id_usuario):
        return self.db.listar_propias(id_usuario)

    def asignaturas(self, id_formacion=None, id_usuario=None):
        if id_formacion is not None:
            if id_usuario is None or not self.db.obtener_cabecera(id_formacion, id_usuario):
                raise FormacionComplementariaError(404, "No se encontró la formación complementaria solicitada.")
        return self.db.asignaturas_disponibles(id_usuario, id_formacion)

    @staticmethod
    def _normalizar_entero_respuesta(valor):
        """
        Convierte a int únicamente valores numéricos sin parte decimal.

        Ejemplos:
        Decimal("20.00") -> 20
        Decimal("30.00") -> 30
        Decimal("20.50") -> se conserva, no se trunca.
        """
        if valor is None:
            return None

        try:
            if valor == valor.to_integral_value():
                return int(valor)
            return valor
        except AttributeError:
            pass

        try:
            numero = float(valor)
        except (TypeError, ValueError):
            return valor

        return int(numero) if numero.is_integer() else valor

    def detalle(self, id_formacion, id_usuario):
        detalle = self.db.obtener_detalle(id_formacion, id_usuario)
        if not detalle:
            raise FormacionComplementariaError(404, "No se encontró la formación complementaria solicitada.")

        detalle["tipo_imparticion"] = str(
            detalle.get("tipo_imparticion") or self.TIPO_IMPARTICION_SEMESTRAL
        ).upper()

        for campo in (
            "horas_pract_semana",
            "horas_pract_semestre",
        ):
            detalle[campo] = self._normalizar_entero_respuesta(detalle.get(campo))

        for tema in detalle.get("temas", []):
            tema["horas_tema"] = self._normalizar_entero_respuesta(
                tema.get("horas_tema")
            )

        detalle["bibliografias_disponibles"] = self.db.bibliografias_origen(
            detalle["id_solicitud_apoyo"], id_usuario, id_formacion
        )
        detalle["bibliografias_nuevas"] = self.db.bibliografias_manuales(id_formacion)
        detalle["solo_lectura"] = int(detalle["id_estatus_fc"]) == self.ESTATUS_COMPLETADA
        return detalle

    def bibliografias(self, id_solicitud, id_formacion=None, id_usuario=None):
        if id_formacion is not None:
            cabecera = self.db.obtener_cabecera(id_formacion, id_usuario)
            if not cabecera:
                raise FormacionComplementariaError(404, "No se encontró la formación complementaria solicitada.")
            if int(cabecera["id_solicitud_apoyo"]) != int(id_solicitud):
                # Al cambiar la asignatura en un borrador no se deben recuperar copias del apoyo anterior.
                id_formacion = None
        apoyo = self.db.asignatura_apoyo_activa(id_solicitud, id_usuario)
        if not apoyo and id_formacion is None:
            raise FormacionComplementariaError(
                404,
                "La asignatura de apoyo debe pertenecer a la misma división del usuario, estar concluida, ser obligatoria y tener una clave válida de cuatro dígitos.",
            )
        return self.db.bibliografias_origen(id_solicitud, id_usuario, id_formacion)

    @staticmethod
    def _normalizar_nombre(prefijos, nombre_apoyo):
        return construir_nombre_formacion(prefijos, nombre_apoyo)

    @staticmethod
    def _clave_formacion(clave_subprograma, clave_apoyo):
        clave_apoyo = str(clave_apoyo or "").strip()
        if not re.fullmatch(r"\d{4}", clave_apoyo):
            raise FormacionComplementariaError(
                409,
                "La asignatura de apoyo debe contar con una clave numérica válida de exactamente cuatro dígitos.",
            )

        clave_subprograma = str(clave_subprograma or "").strip()
        if not re.fullmatch(r"\d{2}", clave_subprograma):
            raise FormacionComplementariaError(
                409,
                "La clave del subprograma no es válida.",
            )

        return f"21{clave_subprograma}{clave_apoyo}"

    @staticmethod
    def _hora_entera_opcional(valor, nombre):
        numero = decimal_opcional(valor, nombre)
        if numero is None:
            return None

        if numero != numero.to_integral_value():
            raise FormacionComplementariaError(
                400,
                f"El campo {nombre} debe ser un número entero; no se permiten decimales.",
            )

        return int(numero)

    def _preparar_temas(self, valor):
        temas_entrada = lista(valor, "Temario")
        temas = []
        numeros = set()
        for indice, item in enumerate(temas_entrada, start=1):
            if not isinstance(item, dict):
                raise FormacionComplementariaError(400, "Uno de los temas no tiene el formato esperado.")
            numero = entero_opcional(item.get("numTema"), "número de tema", minimo=1) or indice
            if numero in numeros:
                raise FormacionComplementariaError(400, "Existen números de tema duplicados.")
            numeros.add(numero)
            temas.append(
                {
                    "num_tema": numero,
                    "tema": texto(item.get("tema"), max_length=250),
                    "horas_tema": self._hora_entera_opcional(item.get("horas"), "horas del tema"),
                }
            )
        temas.sort(key=lambda item: item["num_tema"])
        for indice, tema in enumerate(temas, start=1):
            tema["num_tema"] = indice
        return temas

    def _preparar_ids_catalogo(self, valores, nombre, tabla, columna):
        resultado = []
        vistos = set()
        for valor in lista(valores, nombre):
            id_catalogo = entero_requerido(valor, nombre, minimo=1)
            if id_catalogo in vistos:
                continue
            if not self.db.existe_catalogo(tabla, columna, id_catalogo):
                raise FormacionComplementariaError(400, f"Una opción de {nombre} ya no es válida.")
            vistos.add(id_catalogo)
            resultado.append(id_catalogo)
        return resultado

    def _preparar_bibliografias(self, valores, id_formacion, id_solicitud_apoyo, id_estatus_apoyo):
        resultado = []
        vistos = set()
        for item in lista(valores, "Bibliografía"):
            if not isinstance(item, dict):
                raise FormacionComplementariaError(400, "Una bibliografía no tiene el formato esperado.")

            origen = str(item.get("origen") or "apoyo").strip().lower()
            if origen == "manual":
                id_tipo = entero_requerido(item.get("idTipo"), "tipo de bibliografía", minimo=1)
                if not self.db.existe_catalogo(
                    "CATALOGO.TC_TIPO_BIBLIOGRAFIA",
                    "ID_TIPO_BIBLIOGRAFIA",
                    id_tipo,
                ):
                    raise FormacionComplementariaError(400, "El tipo de bibliografía seleccionado ya no es válido.")

                es_complementaria = entero_opcional(
                    item.get("clasifBiblio"), "clasificación de bibliografía", minimo=0, maximo=1
                )
                if es_complementaria is None:
                    es_complementaria = 0

                autor = texto(item.get("autor"), max_length=500)
                publicacion = entero_opcional(item.get("anio"), "año de publicación", minimo=1000, maximo=2100)
                titulo = texto(item.get("titulo"), max_length=200)
                campos = [texto(item.get(f"extra{i}"), max_length=200) for i in range(1, 5)]
                temas_recomienda = None

                if id_tipo == 11:
                    autor = ""
                    publicacion = None
                    titulo = ""
                elif not autor or publicacion is None or not titulo:
                    raise FormacionComplementariaError(
                        400,
                        "La bibliografía adicional debe incluir autor, año de publicación y título.",
                    )

                resultado.append(
                    {
                        "id_solicitud_origen": None,
                        "id_estatus_origen": None,
                        "id_bibliografia_origen": None,
                        "es_complementaria": es_complementaria,
                        "id_tipo_bibliografia": id_tipo,
                        "autor": autor,
                        "publicacion": publicacion,
                        "titulo": titulo,
                        "campo_1": campos[0],
                        "campo_2": campos[1],
                        "campo_3": campos[2],
                        "campo_4": campos[3],
                        "temas_recomienda": temas_recomienda,
                    }
                )
                continue

            if origen != "apoyo":
                raise FormacionComplementariaError(400, "El origen de una bibliografía no es válido.")

            id_solicitud = entero_requerido(item.get("idSolicitudOrigen"), "asignatura origen", minimo=1)
            id_estatus = entero_requerido(item.get("idEstatusOrigen"), "estatus origen", minimo=1)
            id_bibliografia = entero_requerido(item.get("idBibliografiaOrigen"), "bibliografía origen", minimo=1)
            if id_solicitud != id_solicitud_apoyo or id_estatus != id_estatus_apoyo:
                raise FormacionComplementariaError(
                    400,
                    "Solo se puede seleccionar bibliografía de la versión vigente y concluida de la asignatura de apoyo elegida.",
                )
            clave = (id_solicitud, id_estatus, id_bibliografia)
            if clave in vistos:
                continue
            vistos.add(clave)
            bibliografia = self.db.obtener_bibliografia_exacta(*clave)
            if not bibliografia and id_formacion is not None:
                bibliografia = self.db.obtener_bibliografia_guardada(id_formacion, *clave)
            if not bibliografia:
                raise FormacionComplementariaError(
                    409,
                    "Una bibliografía seleccionada ya no está disponible. Actualiza la pantalla.",
                )
            resultado.append(dict(bibliografia))
        return resultado

    def _validar_completada(self, datos, temas, bibliografias, estrategias, id_usuario):
        obligatorios = {
            "id_area_conocimiento": "área del conocimiento",
            "semestre": "semestre",
            "tipo_imparticion": "tipo de impartición",
        }
        for campo, etiqueta in obligatorios.items():
            if datos.get(campo) is None:
                raise FormacionComplementariaError(
                    400,
                    f"El campo {etiqueta} es obligatorio para completar.",
                )

        tipo_imparticion = datos.get("tipo_imparticion")
        if tipo_imparticion == self.TIPO_IMPARTICION_INTERSEMESTRAL:
            if datos.get("horas_pract_semestre") is None or datos["horas_pract_semestre"] <= 0:
                raise FormacionComplementariaError(
                    400,
                    "Las horas totales son obligatorias y deben ser mayores a cero para una impartición intersemestral.",
                )
        else:
            if datos.get("horas_pract_semana") is None or datos["horas_pract_semana"] <= 0:
                raise FormacionComplementariaError(
                    400,
                    "Las horas semana son obligatorias y deben ser mayores a cero para una impartición semestral.",
                )

        if not datos.get("objetivo_general"):
            raise FormacionComplementariaError(
                400,
                "El objetivo general es obligatorio para completar.",
            )

        if not temas:
            raise FormacionComplementariaError(
                400,
                "Debe registrar al menos un tema para completar.",
            )

        for tema in temas:
            if (
                not tema["tema"]
                or tema["horas_tema"] is None
                or tema["horas_tema"] <= 0
            ):
                raise FormacionComplementariaError(
                    400,
                    "Todos los temas deben tener nombre y horas enteras mayores a cero.",
                )

        horas_temas = sum((tema["horas_tema"] for tema in temas), 0)
        horas_semestre = datos["horas_pract_semestre"] or 0

        if horas_temas != horas_semestre:
            restantes = horas_semestre - horas_temas
            detalle = (
                f"Faltan {restantes} horas por asignar."
                if restantes > 0
                else f"El temario excede el total por {abs(restantes)} horas."
            )
            raise FormacionComplementariaError(
                400,
                f"Debe utilizar todas las horas totales ({horas_semestre}) en el temario. {detalle}",
            )

        if not bibliografias:
            raise FormacionComplementariaError(
                400,
                "Seleccione una bibliografía de la asignatura de apoyo o agregue al menos una bibliografía adicional.",
            )

        if not estrategias:
            raise FormacionComplementariaError(
                400,
                "Seleccione al menos una estrategia didáctica sugerida.",
            )

        if not datos.get("justificacion_academica"):
            raise FormacionComplementariaError(
                400,
                "La justificación académica es obligatoria para completar.",
            )

    def guardar(self, payload, id_usuario, usuario, completar=False):
        if completar:
            raise FormacionComplementariaError(
                409,
                "La opción para marcar Formación complementaria como completada está temporalmente deshabilitada.",
            )
        validar_payload_base(payload)
        generales = payload["datosGenerales"]
        if not isinstance(generales, dict):
            raise FormacionComplementariaError(400, "Los datos generales no tienen el formato esperado.")

        id_formacion = entero_opcional(payload.get("idFormacion"), "folio", minimo=1)
        existente = None
        estatus_origen = None
        if id_formacion is not None:
            existente = self.db.obtener_cabecera(id_formacion, id_usuario, for_update=True)
            if not existente:
                raise FormacionComplementariaError(404, "No se encontró la formación complementaria solicitada.")
            estatus_origen = int(existente["id_estatus_fc"])
            if estatus_origen == self.ESTATUS_COMPLETADA:
                raise FormacionComplementariaError(
                    409,
                    "La formación complementaria está completada y ya no puede modificarse.",
                )

        id_solicitud_apoyo = entero_requerido(
            generales.get("idSolicitudApoyo"), "asignatura de apoyo", minimo=1
        )
        id_subprograma = entero_requerido(generales.get("idSubprograma"), "subprograma", minimo=1)
        id_area_conocimiento = entero_requerido(
            generales.get("idAreaConocimiento"), "área del conocimiento", minimo=1
        )
        ids_modalidades = [
            entero_requerido(valor, "modalidad", minimo=1)
            for valor in lista(generales.get("idModalidades"), "modalidades")
        ]
        if not 1 <= len(ids_modalidades) <= 3 or len(set(ids_modalidades)) != len(ids_modalidades):
            raise FormacionComplementariaError(400, "Debes seleccionar de una a tres modalidades diferentes.")

        apoyo = self.db.asignatura_apoyo_activa(id_solicitud_apoyo, id_usuario, for_update=True)
        if not apoyo:
            raise FormacionComplementariaError(
                409,
                "La asignatura de apoyo debe pertenecer a la misma división del usuario, estar concluida, ser obligatoria y tener una clave válida de cuatro dígitos.",
            )
        subprograma = self.db.subprograma(id_subprograma)
        area_conocimiento = self.db.area_conocimiento(id_area_conocimiento)
        modalidades = [self.db.modalidad(id_modalidad) for id_modalidad in ids_modalidades]
        if not subprograma or not area_conocimiento or any(m is None for m in modalidades):
            raise FormacionComplementariaError(
                400,
                "El subprograma, el área del conocimiento o la modalidad seleccionada ya no es válida.",
            )

        # Reglas institucionales de Formación complementaria:
        # Tipo = Práctico y carácter = Optativo. Se fijan en servidor para impedir
        # que un POST manipulado cambie los valores mostrados como solo lectura.
        id_tipo = self.TIPO_PRACTICO
        id_caracter = self.CARACTER_OPTATIVO

        semestre = entero_opcional(generales.get("semestre"), "semestre", minimo=1, maximo=10)
        tipo_imparticion = str(
            generales.get("tipoImparticion") or self.TIPO_IMPARTICION_SEMESTRAL
        ).strip().upper()
        if tipo_imparticion not in self.TIPOS_IMPARTICION:
            raise FormacionComplementariaError(400, "El periodo seleccionado no es válido.")

        if tipo_imparticion == self.TIPO_IMPARTICION_INTERSEMESTRAL:
            h_pra = None
            h_pra_semestre = self._hora_entera_opcional(
                generales.get("horasPracticasSemestre"),
                "horas totales",
            )
            if h_pra_semestre is not None and h_pra_semestre <= 0:
                raise FormacionComplementariaError(400, "Las horas totales deben ser mayores a cero.")
        else:
            h_pra = self._hora_entera_opcional(generales.get("horasPracticasSemana"), "horas semana")
            if h_pra is not None and h_pra <= 0:
                raise FormacionComplementariaError(400, "Las horas semana deben ser mayores a cero.")
            h_pra_semestre = None if h_pra is None else h_pra * self.SEMANAS_SEMESTRE

        nombre = self._normalizar_nombre(
            [modalidad["prefijo_nombre"] for modalidad in modalidades], apoyo["asignatura"]
        )
        clave = self._clave_formacion(subprograma["clave_subprograma"], apoyo["clave_asignatura"])

        temas = self._preparar_temas(payload["temas"])
        estrategias = self._preparar_ids_catalogo(
            payload["estrategias"],
            "estrategias didácticas",
            "CATALOGO.TC_ESTRATEGIAS_DIDACTICAS",
            "ID_ESTRATEGIA_DIDACT",
        )
        bibliografias = self._preparar_bibliografias(
            payload["bibliografias"],
            id_formacion,
            id_solicitud_apoyo,
            int(apoyo["id_estatus_solicitud"]),
        )

        estatus_destino = self.ESTATUS_COMPLETADA if completar else self.ESTATUS_BORRADOR
        datos = {
            "id_formacion": id_formacion,
            "id_estatus_fc": estatus_destino,
            "id_solicitud_apoyo": id_solicitud_apoyo,
            "id_estatus_apoyo": int(apoyo["id_estatus_solicitud"]),
            "nombre_asignatura_apoyo": str(apoyo["asignatura"]),
            "clave_asignatura_apoyo": str(apoyo["clave_asignatura"]).strip(),
            "id_subprograma": id_subprograma,
            "id_area_conocimiento": id_area_conocimiento,
            "id_modalidad_fc": ids_modalidades[0],  # compatibilidad con la cabecera actual
            "id_tipo_modalidad": id_tipo,
            "id_caracter_asig": id_caracter,
            "nombre_asignatura": nombre,
            "clave_asignatura": clave,
            "semestre": semestre,
            "tipo_imparticion": tipo_imparticion,
            "horas_pract_semana": h_pra,
            "horas_pract_semestre": h_pra_semestre,
            "objetivo_general": texto(generales.get("objetivoGeneral"), max_length=4000),
            "justificacion_academica": texto(generales.get("justificacionAcademica"), max_length=self.MAX_JUSTIFICACION),
            "id_usuario": int(id_usuario),
            "usuario": usuario,
            "fecha_completada": None,
        }
        datos["id_formacion"] = id_formacion

        if completar:
            datos["id_formacion"] = id_formacion
            self._validar_completada(datos, temas, bibliografias, estrategias, id_usuario)
            datos["fecha_completada"] = "__SYSDATE__"

        # El repositorio usa un bind para fecha_completada. Para completada obtenemos SYSDATE
        # con una expresión controlada reemplazando el marcador por una fecha consultada por Oracle.
        if datos["fecha_completada"] == "__SYSDATE__":
            # Django/oracledb acepta datetime; se usa la hora del servidor de aplicación únicamente
            # para el bind. FECHA_MODIFICACION y BFECHA continúan usando SYSDATE Oracle.
            from django.utils import timezone
            datos["fecha_completada"] = timezone.now()

        try:
            if existente is None:
                id_formacion = self.db.siguiente_id()
                datos["id_formacion"] = id_formacion
                self.db.insertar_principal(datos)
                accion = "Creada y completada" if completar else "Creada"
                origen_historia = None
            else:
                datos["id_formacion"] = id_formacion
                self.db.actualizar_principal(datos)
                accion = "Completada" if completar else "Modificada"
                origen_historia = estatus_origen

            # Misma transacción atómica que la cabecera y las demás relaciones.
            self.db.reemplazar_modalidades(id_formacion, ids_modalidades, usuario)
            self.db.reemplazar_hijas(
                id_formacion,
                temas,
                bibliografias,
                estrategias,
                usuario,
            )
            self.db.registrar_historia(
                id_formacion,
                origen_historia,
                estatus_destino,
                accion,
                texto(payload.get("comentario"), max_length=1000),
                usuario,
            )
        except IntegrityError as exc:
            mensaje_original = str(exc)
            mensaje = mensaje_original.upper()

            bibliografias_apoyo = sum(
                1 for item in bibliografias
                if item.get("id_bibliografia_origen") is not None
            )
            bibliografias_manuales = sum(
                1 for item in bibliografias
                if item.get("id_bibliografia_origen") is None
            )

            # IMPORTANTE: no ocultar el ORA-* real en los logs. El mensaje que se
            # devuelve al navegador sigue siendo funcional y no expone detalles de BD.
            logger.exception(
                "IntegrityError al guardar Formación complementaria. "
                "id_formacion=%s, id_solicitud_apoyo=%s, bibliografias_total=%s, "
                "bibliografias_apoyo=%s, bibliografias_manuales=%s, detalle_bd=%s",
                id_formacion,
                id_solicitud_apoyo,
                len(bibliografias),
                bibliografias_apoyo,
                bibliografias_manuales,
                mensaje_original,
            )

            if "FC_APOYO_UK" in mensaje:
                detalle = "La asignatura de apoyo ya fue utilizada en otra formación complementaria."
            elif "FC_NOMBRE_UK" in mensaje:
                detalle = "Ya existe una formación complementaria con el mismo nombre."
            elif "FC_CLAVE_UK" in mensaje:
                detalle = "Ya existe una formación complementaria con la misma clave."
            else:
                detalle = "No fue posible guardar porque existe información duplicada."
            raise FormacionComplementariaError(409, detalle) from exc

        return {
            "idFormacion": id_formacion,
            "estatus": estatus_destino,
            "nombre": nombre,
            "clave": clave,
            "mensaje": (
                "La formación complementaria se completó correctamente."
                if completar
                else "El borrador se guardó correctamente."
            ),
        }
