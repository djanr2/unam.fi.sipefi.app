"""
Motor de base de datos de SIPEFI: PostgreSQL de Django con una compatibilidad con Oracle.

En Oracle una cadena vacía ('') es NULL. En PostgreSQL es un texto vacío y no se puede guardar
en una columna numérica o de fecha ("la sintaxis de entrada no es válida para tipo numeric: «»").
El código de SIPEFI se escribió para Oracle y manda "" cuando un campo viene vacío; este motor
convierte esos "" en NULL en todos los parámetros de todas las consultas, igual que Oracle.
Solo afecta a los parámetros (%(x)s), no a los literales escritos dentro del SQL.
"""
from django.db.backends.postgresql import base


def _vacio_a_null(valor):
    return None if isinstance(valor, str) and valor == "" else valor


def _convertir(params):
    if params is None:
        return params
    if isinstance(params, dict):
        return {k: _vacio_a_null(v) for k, v in params.items()}
    if isinstance(params, (list, tuple)):
        return type(params)(_vacio_a_null(v) for v in params)
    return params


def _compatibilidad_oracle(execute, sql, params, many, context):
    if many and params is not None:
        params = [_convertir(p) for p in params]
    else:
        params = _convertir(params)
    return execute(sql, params, many, context)


class DatabaseWrapper(base.DatabaseWrapper):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.execute_wrappers.append(_compatibilidad_oracle)
