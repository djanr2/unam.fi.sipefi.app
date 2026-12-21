SELECT fc.ID_FORMACION,
       fc.ID_ESTATUS_FC,
       efc.DESC_ESTATUS,
       fc.CLAVE_ASIGNATURA,
       fc.NOMBRE_ASIGNATURA,
       fc.ID_AREA_CONOCIMIENTO,
       ac.AREA_CONOCIMIENTO,
       fc.SEMESTRE,
       fc.TIPO_IMPARTICION,
       COALESCE(
                           (SELECT LISTAGG(
                                       CASE
                                           WHEN rm.ORDEN_MODALIDAD = 1 THEN mf.MODALIDAD
                                           WHEN rm.ORDEN_MODALIDAD = 3 THEN ' o ' || LOWER(SUBSTR(mf.MODALIDAD, 1, 1)) || SUBSTR(mf.MODALIDAD, 2)
                                           WHEN rm3.ID_FORMACION IS NOT NULL THEN ', ' || LOWER(SUBSTR(mf.MODALIDAD, 1, 1)) || SUBSTR(mf.MODALIDAD, 2)
                                           ELSE ' y ' || LOWER(SUBSTR(mf.MODALIDAD, 1, 1)) || SUBSTR(mf.MODALIDAD, 2)
                                       END, ''
                                   ) WITHIN GROUP (ORDER BY rm.ORDEN_MODALIDAD)
                              FROM SIPEFI.TD_REL_FC_MODALIDAD rm
                              JOIN CATALOGO.TC_MODALIDAD_FC mf
                                ON mf.ID_MODALIDAD_FC = rm.ID_MODALIDAD_FC
                              LEFT JOIN SIPEFI.TD_REL_FC_MODALIDAD rm3
                                ON rm3.ID_FORMACION = rm.ID_FORMACION
                               AND rm3.ORDEN_MODALIDAD = 3
                             WHERE rm.ID_FORMACION = fc.ID_FORMACION),
           mfc.MODALIDAD
       ) AS MODALIDAD,
       tm.TIPO_MODALIDAD,
       ca.CARACTER_ASIGNATURA,
       fc.HORAS_PRACT_SEMANA,
       fc.HORAS_PRACT_SEMESTRE,
       fc.OBJETIVO_GENERAL,
       fc.JUSTIFICACION_ACADEMICA,
       fc.FECHA_CREACION,
       fc.FECHA_MODIFICACION,
       fc.FECHA_COMPLETADA
  FROM SIPEFI.TD_FORMACION_COMPLEMENTARIA fc
  INNER JOIN CATALOGO.TC_ESTATUS_FC efc
    ON efc.ID_ESTATUS_FC = fc.ID_ESTATUS_FC
  INNER JOIN CATALOGO.TC_AREA_CONOCIMIENTO ac
    ON ac.ID_AREA_CONOCIMIENTO = fc.ID_AREA_CONOCIMIENTO
  INNER JOIN CATALOGO.TC_MODALIDAD_FC mfc
    ON mfc.ID_MODALIDAD_FC = fc.ID_MODALIDAD_FC
  INNER JOIN CATALOGO.TC_TIPO_MODALIDAD tm
    ON tm.ID_TIPO_MODALIDAD = fc.ID_TIPO_MODALIDAD
  INNER JOIN CATALOGO.TC_CARACTER_ASIGNATURA ca
    ON ca.ID_CARACTER_ASIG = fc.ID_CARACTER_ASIG
 WHERE fc.ID_FORMACION = %(id_formacion)s
   AND fc.ID_USUARIO_CREACION = %(id_usuario)s
