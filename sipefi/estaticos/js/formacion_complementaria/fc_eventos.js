/* global bootstrap, Cookies */
"use strict";

(() => {
    const FC = window.FormacionComplementaria;
    const {
        estado, nueva, abrir, mostrarListado, recargarListado, guardar, descargarPdf,
        construirPayload, validarMinimoBorrador, validarParaCompletar, modalConfirmar,
        actualizarNombreClave, mostrarEspera, cargarBibliografias, mensajeError,
        ocultarEspera, recalcular, marcarCampoHoraEntera, actualizarHorasRestantes,
        agregarOActualizarTema, limpiarTemaEditor, renderTemas, renderBibliografias,
        renderListado, inicializarReloj, inicializarTablas, post, ejecutar, pintarCatalogos,
        agregarOActualizarBibliografiaNueva, editarBibliografiaNueva, eliminarBibliografiaNueva,
        actualizarCamposBibliografiaNueva, limpiarBibliografiaNuevaEditor,
        actualizarModoImparticion, tipoImparticionActual, TIPO_IMPARTICION_INTERSEMESTRAL,
        establecerModalidadesSeleccionadas, modalidadesSeleccionadas
    } = FC;

    const registrarEventos = () => {
        $("#fcBtnNuevo").on("click", nueva);
        $("#fcBtnRegresar").on("click", mostrarListado);
        $("#fcBtnActualizar").on("click", () => recargarListado(true));
        $("#fcBtnGuardar").on("click", () => guardar(false));
        $("#fcBtnPdf").on("click", () => descargarPdf());
        $("#fcBtnCompletar").prop("disabled", true).attr("title", "Temporalmente no disponible");
        $("#fcAsignaturaApoyo").on("change", async function () {
            actualizarNombreClave();
            if (!estado.cargaCompleta || estado.soloLectura) return;
            try {
                mostrarEspera();
                await cargarBibliografias($(this).val(), false);
            } catch (error) {
                mensajeError(error);
            } finally {
                ocultarEspera();
            }
        });
        $("#fcSubprograma").on("change", actualizarNombreClave);
        $("#fcModalidad")
            .on("select2:select", event => {
                const id = String(event.params?.data?.id || "");
                if (!id) return;
                // Se mueve al final incluso si un change nativo se disparó antes.
                estado.modalidadesSeleccionadas = modalidadesSeleccionadas().filter(actual => actual !== id);
                estado.modalidadesSeleccionadas.push(id);
                if (estado.modalidadesSeleccionadas.length > 2) {
                    establecerModalidadesSeleccionadas(estado.modalidadesSeleccionadas.slice(0, 2));
                }
                actualizarNombreClave();
            })
            .on("select2:unselect", event => {
                const id = String(event.params?.data?.id || "");
                estado.modalidadesSeleccionadas = estado.modalidadesSeleccionadas.filter(actual => String(actual) !== id);
                actualizarNombreClave();
            })
            .on("change", () => {
                // Contempla cambios ajenos a select2:select; también elimina IDs retirados.
                estado.modalidadesSeleccionadas = modalidadesSeleccionadas();
                if (estado.modalidadesSeleccionadas.length > 2) {
                    establecerModalidadesSeleccionadas(estado.modalidadesSeleccionadas.slice(0, 2));
                }
                actualizarNombreClave();
            });
        const camposEnteros = "#fcHorasPraSemana, #fcHorasPraSemestre, #fcTemaHoras, #fcAnioBibliografiaNueva";

        $(camposEnteros).on("keydown", event => {
            if ([".", ",", "e", "E", "+", "-"].includes(event.key)) {
                event.preventDefault();
            }
        });

        $("#fcTipoImparticion").on("change", () => actualizarModoImparticion({limpiar: true}));

        $("#fcHorasPraSemana").on("input", recalcular);
        $("#fcHorasPraSemestre").on("input", () => {
            if (tipoImparticionActual() === TIPO_IMPARTICION_INTERSEMESTRAL) {
                marcarCampoHoraEntera("#fcHorasPraSemestre", {permitirVacio: true, permitirCero: false});
                actualizarHorasRestantes();
            }
        });

        $("#fcTemaHoras").on("input", () => {
            marcarCampoHoraEntera("#fcTemaHoras", {permitirVacio: true, permitirCero: false});
            actualizarHorasRestantes();
        });

        $("#fcBtnAgregarTema").on("click", agregarOActualizarTema);

        $("#fcTablaListado tbody").on("click", ".fc-abrir", function () { abrir(Number($(this).data("id"))); });
        $("#fcTablaListado tbody").on("click", ".fc-pdf", function () { descargarPdf(Number($(this).data("id"))); });
        $("#fcTablaTemas tbody").on("click", ".fc-editar-tema", function () {
            const id = Number($(this).data("id"));
            const tema = estado.temas.find(item => item.id === id);
            if (!tema) return;
            estado.temaEditandoId = id;
            $("#fcTemaNombre").val(tema.tema);
            $("#fcTemaHoras").val(tema.horas);
            $("#fcBtnAgregarTema").html('<i class="fa-solid fa-floppy-disk"></i>').attr("title", "Guardar cambios del tema");
            actualizarHorasRestantes();
        });
        $("#fcTablaTemas tbody").on("click", ".fc-eliminar-tema", function () {
            const id = Number($(this).data("id"));
            estado.temas = estado.temas.filter(item => item.id !== id);
            limpiarTemaEditor();
            renderTemas();
        });
        $("#fcTablaBibliografia tbody").on("change", ".fc-biblio-check", function () {
            const indice = Number($(this).data("index"));
            if (estado.bibliografias[indice]) estado.bibliografias[indice].seleccionada = this.checked;
        });
        $("#fcBtnSeleccionarTodas").on("click", () => {
            estado.bibliografias.forEach(item => { item.seleccionada = true; });
            renderBibliografias();
        });
        $("#fcBtnLimpiarBibliografia").on("click", () => {
            estado.bibliografias.forEach(item => { item.seleccionada = false; });
            renderBibliografias();
        });
        $("#fcTipoBibliografiaNueva").on("change", actualizarCamposBibliografiaNueva);
        $("#fcBtnAgregarBibliografiaNueva").on("click", agregarOActualizarBibliografiaNueva);
        $("#fcBtnCancelarBibliografiaNueva").on("click", limpiarBibliografiaNuevaEditor);
        $("#fcTablaBibliografiaNueva tbody").on("click", ".fc-editar-biblio-nueva", function () {
            editarBibliografiaNueva(Number($(this).data("id")));
        });
        $("#fcTablaBibliografiaNueva tbody").on("click", ".fc-eliminar-biblio-nueva", function () {
            eliminarBibliografiaNueva(Number($(this).data("id")));
        });
        $("#fcJustificacion").on("input", function () {
            $("#fcJustificacionContador").text(String($(this).val() || "").length);
        });
    };

    const inicio = async () => {
        inicializarReloj();
        inicializarTablas();
        registrarEventos();
        $(document).ajaxComplete((_event, xhr) => {
            if (xhr.getResponseHeader("AccesoSistema") === "NOK") {
                window.location.href = "/SIPEFI/login/";
            }
        });
        $.ajaxSetup({
            beforeSend: (xhr, settings) => {
                if (!/^(GET|HEAD|OPTIONS|TRACE)$/.test(settings.type)) {
                    xhr.setRequestHeader("X-CSRFToken", Cookies.get("csrftoken") || "");
                }
            },
        });
        await ejecutar(async () => {
            const respuesta = await post("datos-iniciales/", {});
            estado.catalogos = respuesta.datos.catalogos || {};
            estado.asignaturas = respuesta.datos.asignaturas || [];
            estado.solicitudes = respuesta.datos.solicitudes || [];
            pintarCatalogos();
            renderListado();
            renderTemas();
            renderBibliografias();
        });
    };

    Object.assign(FC, {registrarEventos, inicio});
})();

$(document).ready(() => window.FormacionComplementaria.inicio());
