SELECT COUNT(ID_PERFIL) from CATALOGO.TC_PERFIL
where ID_PERFIL = %(id_perfil)s
and (NOMBRE_PERFIL like %(str_validador)s
    OR NOMBRE_PERFIL like %(str_administrador)s
    OR NOMBRE_PERFIL LIKE %(str_coordinador)s)