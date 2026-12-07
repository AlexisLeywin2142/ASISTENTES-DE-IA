import logging
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.authentication import SessionAuthentication, BasicAuthentication

from .services import procesar_consulta_asistente, generar_alertas_proactivas, get_user_context, serialize_cell_value
from .audit_logger import (get_user_history, save_feedback, delete_user_history, purge_old_logs,
                            get_log_by_id, update_log_files,
                            guardar_o_actualizar_plantilla, listar_plantillas, eliminar_plantilla,
                            get_user_reports, quitar_archivos_de_log)
from .config_loader import load_assistant_config

logger = logging.getLogger(__name__)


class CsrfExemptSessionAuthentication(SessionAuthentication):
    """
    SessionAuthentication sin chequeo CSRF, SOLO para el módulo Asistente.

    Motivo: el frontend Angular (origen distinto, p.ej. localhost:4201) llama
    con withCredentials para enviar la cookie de sesión, pero no implementa
    el flujo de token CSRF (X-CSRFToken). Sin este bypass, POST /consultar/
    y /feedback/ fallan con 403. No aplicar esta clase fuera de este módulo.
    """

    def enforce_csrf(self, request):
        return


class ConsultarAsistenteView(APIView):
    """
    Endpoint principal del Asistente:
    POST /api/asistente/consultar/
    Body: {"pregunta": "¿Cuáles fueron las ventas del día?"}
    """
    authentication_classes = [CsrfExemptSessionAuthentication, BasicAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        pregunta = request.data.get("pregunta", "").strip()
        columnas_config = request.data.get("columnas_config") or None

        if not pregunta:
            return Response(
                {"success": False, "error": "Debes ingresar una pregunta."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if len(pregunta) > 500:
            return Response(
                {"success": False, "error": "La pregunta no puede exceder los 500 caracteres."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Validate columnas_config structure if provided
        if columnas_config is not None:
            if not isinstance(columnas_config, list) or not all(
                isinstance(item, dict) and "key" in item and "etiqueta" in item
                for item in columnas_config
            ):
                columnas_config = None

        diseno_config = request.data.get("diseno_config") or None
        if diseno_config is not None and not isinstance(diseno_config, dict):
            diseno_config = None
        guardar_plantilla = request.data.get("guardar_plantilla", True)
        if not isinstance(guardar_plantilla, bool):
            guardar_plantilla = str(guardar_plantilla).lower() not in ("false", "0", "no")
        accion = request.data.get("accion") or None

        try:
            resultado = procesar_consulta_asistente(
                request.user, pregunta,
                columnas_config=columnas_config,
                diseno_config=diseno_config,
                guardar_plantilla=guardar_plantilla,
                accion=accion,
            )
        except Exception:
            logger.exception("Error inesperado en procesar_consulta_asistente (user=%s, pregunta=%r)",
                             request.user.id, pregunta[:80])
            return Response(
                {"success": False, "error": "No pude completar la consulta. Inténtalo de nuevo."},
                status=status.HTTP_200_OK,
            )

        if not resultado.get("success", False):
            http_status = resultado.get("status_code", status.HTTP_400_BAD_REQUEST)
            return Response(resultado, status=http_status)

        # Limpieza final de texto (cubre también las respuestas de los atajos Python-first).
        if isinstance(resultado.get("respuesta"), str):
            import re as _re_resp
            _txt = _re_resp.sub(r"[ \t]{2,}", " ", resultado["respuesta"]).strip()
            _txt = _re_resp.sub(r"\.{2,}", ".", _txt)
            _txt = _re_resp.sub(r"\b1\s+registros\b", "1 registro", _txt, flags=_re_resp.I)
            # Misma normalización que el orquestador: porcentajes con 1 decimal.
            _txt = _re_resp.sub(
                r"(?<![\w])([+-]?\d+(?:\.\d+)?)\s*%",
                lambda m: f"{round(float(m.group(1)), 1)} %", _txt,
            )
            resultado["respuesta"] = _txt

        # La vista previa llega siempre en solo lectura; los controles aparecen
        # solo cuando el usuario escribe «editar» (el frontend usa modoEditor).
        if resultado.get("tipo_respuesta") == "vista_previa":
            resultado.setdefault("modo_editor", False)
            resultado.setdefault("solo_lectura", True)

        return Response(resultado, status=status.HTTP_200_OK)


class HistorialAsistenteView(APIView):
    """
    Endpoint para obtener el historial de preguntas del usuario:
    GET /api/asistente/historial/
    """
    authentication_classes = [CsrfExemptSessionAuthentication, BasicAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        limit = int(request.query_params.get("limit", 20))
        historial = get_user_history(request.user.id, limit=limit)
        return Response({
            "success": True,
            "historial": historial
        }, status=status.HTTP_200_OK)


class VaciarHistorialAsistenteView(APIView):
    """
    Endpoint para eliminar todo el historial del usuario autenticado:
    DELETE /api/asistente/historial/vaciar/
    """
    authentication_classes = [CsrfExemptSessionAuthentication, BasicAuthentication]
    permission_classes = [IsAuthenticated]

    def delete(self, request):
        ok = delete_user_history(request.user.id)
        if ok:
            return Response({"success": True, "message": "Historial eliminado."}, status=status.HTTP_200_OK)
        return Response(
            {"success": False, "error": "No se pudo eliminar el historial."},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


class FeedbackAsistenteView(APIView):
    """
    Endpoint para enviar calificación (👍/👎) de una respuesta:
    POST /api/asistente/feedback/
    Body: {"log_id": 12, "rating": 1, "comentario": "Respuesta muy útil"}
    """
    authentication_classes = [CsrfExemptSessionAuthentication, BasicAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        log_id = request.data.get("log_id")
        rating = request.data.get("rating")
        comentario = request.data.get("comentario", "").strip()

        if rating not in (1, -1):
            return Response(
                {"success": False, "error": "El campo rating debe ser 1 (positivo) o -1 (negativo)."},
                status=status.HTTP_400_BAD_REQUEST
            )

        exito = save_feedback(
            log_id=log_id,
            user_id=request.user.id,
            username=request.user.username,
            rating=rating,
            comentario=comentario
        )

        if exito:
            return Response({
                "success": True,
                "message": "Feedback registrado con éxito."
            }, status=status.HTTP_200_OK)
        else:
            return Response({
                "success": False,
                "error": "No fue posible registrar el feedback."
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class EstadoConfigAsistenteView(APIView):
    """
    Endpoint informativo del estado de configuración de la IA (para diagnóstico seguro):
    GET /api/asistente/estado/
    """
    authentication_classes = [CsrfExemptSessionAuthentication, BasicAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        config = load_assistant_config()
        return Response({
            "success": True,
            "is_configured": config["is_configured"],
            "model": config["model"],
            "provider": config["provider"],
            "masked_key": config["masked_key"],
            "max_rows_limit": config["max_rows_limit"]
        }, status=status.HTTP_200_OK)


class DescargarExcelAsistenteView(APIView):
    """
    Descarga segura de archivo Excel generado por el Asistente:
    GET /api/asistente/descargar/<filename>/
    """
    authentication_classes = [CsrfExemptSessionAuthentication, BasicAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request, filename):
        import os
        from django.http import FileResponse
        from .excel_generator import get_exports_dir

        safe_filename = os.path.basename(filename)
        if not safe_filename.endswith(".xlsx"):
            return Response(
                {"success": False, "error": "Tipo de archivo no permitido."},
                status=status.HTTP_400_BAD_REQUEST
            )

        exports_dir = get_exports_dir().resolve()
        file_path = (exports_dir / safe_filename).resolve()

        # Validación estricta anti-Path Traversal
        if not str(file_path).startswith(str(exports_dir)) or not file_path.is_file():
            return Response(
                {"success": False, "error": "El archivo solicitado no existe o ha expirado."},
                status=status.HTTP_404_NOT_FOUND
            )

        try:
            return FileResponse(
                open(file_path, "rb"),
                as_attachment=True,
                filename=safe_filename,
                content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )
        except Exception as e:
            logger.error("Error al abrir archivo para descarga: %s", e)
            return Response(
                {"success": False, "error": "Error interno al procesar la descarga."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class AlertasAsistenteView(APIView):
    """
    Endpoint de alertas proactivas al cargar el chat:
    GET /api/asistente/alertas/
    """
    authentication_classes = [CsrfExemptSessionAuthentication, BasicAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        alertas = generar_alertas_proactivas(request.user)
        return Response({
            "success": True,
            "alertas": alertas
        }, status=status.HTTP_200_OK)


class DescargarPdfAsistenteView(APIView):
    """
    Descarga segura de archivo PDF generado por el Asistente:
    GET /api/asistente/descargar_pdf/<filename>/
    """
    authentication_classes = [CsrfExemptSessionAuthentication, BasicAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request, filename):
        import os
        from django.http import FileResponse
        from .excel_generator import get_exports_dir

        safe_filename = os.path.basename(filename)
        if not safe_filename.endswith(".pdf"):
            return Response(
                {"success": False, "error": "Tipo de archivo no permitido."},
                status=status.HTTP_400_BAD_REQUEST
            )

        exports_dir = get_exports_dir().resolve()
        file_path = (exports_dir / safe_filename).resolve()

        if not str(file_path).startswith(str(exports_dir)) or not file_path.is_file():
            return Response(
                {"success": False, "error": "El archivo solicitado no existe o ha expirado."},
                status=status.HTTP_404_NOT_FOUND
            )

        try:
            return FileResponse(
                open(file_path, "rb"),
                as_attachment=True,
                filename=safe_filename,
                content_type="application/pdf"
            )
        except Exception as e:
            logger.error("Error al abrir archivo PDF para descarga: %s", e)
            return Response(
                {"success": False, "error": "Error interno al procesar la descarga."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class VistaPreviaExcelAsistenteView(APIView):
    """
    Vista previa de solo lectura de un Excel generado por el Asistente.
    GET /api/asistente/vista_previa_excel/<filename>/

    Devuelve hasta 50 filas de la hoja de datos (Ventas si existe) para mostrar
    una tabla en el panel lateral. No modifica el archivo ni consulta la base.
    """
    authentication_classes = [CsrfExemptSessionAuthentication, BasicAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request, filename):
        import os
        from datetime import date, datetime, time
        from openpyxl import load_workbook
        from .excel_generator import get_exports_dir

        safe_filename = os.path.basename(filename)
        if not safe_filename.endswith(".xlsx"):
            return Response(
                {"success": False, "error": "Tipo de archivo no permitido."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        exports_dir = get_exports_dir().resolve()
        file_path = (exports_dir / safe_filename).resolve()
        if not str(file_path).startswith(str(exports_dir)) or not file_path.is_file():
            return Response(
                {"success": False, "error": "El archivo solicitado no existe o ha expirado."},
                status=status.HTTP_404_NOT_FOUND,
            )

        def _celda(valor):
            if isinstance(valor, (datetime, date)):
                return valor.strftime("%d/%m/%Y")
            if isinstance(valor, time):
                return valor.strftime("%H:%M")
            if valor is None:
                return ""
            if hasattr(valor, "item"):
                try:
                    return valor.item()
                except Exception:
                    pass
            return valor if isinstance(valor, (str, int, float, bool)) else str(valor)

        try:
            wb = load_workbook(file_path, read_only=True, data_only=True)
            try:
                hojas = list(wb.sheetnames)
                sheet_req = str(request.GET.get("sheet") or "").strip()
                if sheet_req and sheet_req in hojas:
                    nombre_hoja = sheet_req
                else:
                    nombre_hoja = "Ventas" if "Ventas" in hojas else (hojas[0] if hojas else "")
                ws = wb[nombre_hoja] if nombre_hoja else None
                filas_iter = ws.iter_rows(values_only=True) if ws is not None else iter([])
                cabecera = None
                for fila in filas_iter:
                    valores = [_celda(v) for v in fila]
                    if any(str(v or "").strip() for v in valores):
                        cabecera = [str(v or "").strip() for v in valores]
                        break
                if cabecera is None:
                    cabecera = []
                # Las cabeceras de datos reales están en la fila 7 de Ventas;
                # las primeras filas son título/meta. Buscar la fila Fecha/Tipo.
                columnas = cabecera
                if "fecha" not in [str(c).lower() for c in cabecera]:
                    for fila in filas_iter:
                        valores = [_celda(v) for v in fila]
                        if any(str(v or "").lower() == "fecha" for v in valores):
                            columnas = [str(v or "").strip() for v in valores]
                            break
                        if all(str(v or "").strip() for v in valores[:2]):
                            columnas = [str(v or "").strip() for v in valores]
                            break
                # Acepta todas las columnas de la cabecera de datos; si ninguna
                # parece cabecera, cae al conjunto conocido para compatibilidad.
                _cols_ok = {"fecha", "tipo", "comprobante", "serie", "número", "numero",
                            "total", "proveedor", "cliente", "ruc/dni", "ruc", "dni",
                            "forma de pago", "igv", "subtotal", "estado"}
                tiene_fecha = any(str(c).strip().lower() == "fecha" for c in columnas)
                if tiene_fecha:
                    indice = [i for i, c in enumerate(columnas) if str(c).strip()]
                else:
                    indice = [i for i, c in enumerate(columnas)
                              if str(c).strip().lower() in _cols_ok]
                if not indice:
                    indice = list(range(len(columnas)))
                columnas = [columnas[i] for i in indice]
                filas = []
                for fila in filas_iter:
                    valores = [_celda(v) for v in fila]
                    recortada = [valores[i] if i < len(valores) else "" for i in indice]
                    if not any(str(v or "").strip() for v in recortada):
                        continue
                    if str(recortada[0] if recortada else "").strip().lower() == "total":
                        continue
                    filas.append(recortada)
                    if len(filas) >= 50:
                        break
                money_cols = [i for i, c in enumerate(columnas)
                              if any(p in str(c).lower() for p in
                                     ("total", "monto", "saldo", "precio", "s/"))]
            finally:
                wb.close()
            return Response({
                "success": True,
                "hoja": nombre_hoja,
                "hojas": hojas,
                "columnas": columnas,
                "filas": filas,
                "columnas_monto": money_cols,
                "total_filas": len(filas),
                "truncado": len(filas) >= 50,
            }, status=status.HTTP_200_OK)
        except Exception as exc:
            logger.exception("vista previa Excel falló: %s", exc)
            return Response(
                {"success": False, "error": "No pude leer el archivo Excel."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class GenerarReporteAsistenteView(APIView):
    """
    Genera archivos PDF y Excel para una consulta previa ya registrada en auditoría.
    POST /api/asistente/generar_reporte/
    Body: {"log_id": <int>}
    """
    authentication_classes = [CsrfExemptSessionAuthentication, BasicAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        from django.db import connection as db_conn
        from .generador import generar_reporte as _generar_archivos
        from .sql_guard import validate_and_sanitize_sql, SQLValidationError
        from .config_loader import load_assistant_config

        log_id = request.data.get("log_id")
        if not log_id:
            return Response(
                {"success": False, "error": "El campo log_id es requerido."},
                status=status.HTTP_400_BAD_REQUEST
            )

        log = get_log_by_id(int(log_id))
        if not log:
            return Response(
                {"success": False, "error": "No se encontró el registro solicitado."},
                status=status.HTTP_404_NOT_FOUND
            )

        if log["user_id"] != request.user.id:
            return Response(
                {"success": False, "error": "No tienes permiso para acceder a este registro."},
                status=status.HTTP_403_FORBIDDEN
            )

        if log["estado"] != "OK":
            return Response(
                {"success": False, "error": "Solo se puede generar reporte de consultas exitosas."},
                status=status.HTTP_400_BAD_REQUEST
            )

        context = get_user_context(request.user)
        config = load_assistant_config()
        max_rows = config["max_rows_limit"]

        # Re-validar SQL con permisos actuales del usuario
        try:
            validated_sql = validate_and_sanitize_sql(
                log["sql_generado"],
                sucursal_id=context["sucursal_id"],
                is_admin=context["is_admin"],
                max_rows_limit=max_rows,
            )
        except (SQLValidationError, Exception) as e:
            logger.warning("Re-validación fallida para log_id=%s: %s", log_id, e)
            return Response(
                {"success": False, "error": "La consulta ya no puede ejecutarse por razones de seguridad."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Re-ejecutar SQL para obtener datos actualizados
        columns = []
        rows = []
        try:
            with db_conn.cursor() as cursor:
                cursor.execute(validated_sql)
                if cursor.description:
                    columns = [col[0] for col in cursor.description]
                    for r in cursor.fetchall():
                        rows.append([serialize_cell_value(val) for val in r])
        except Exception as db_err:
            logger.error("Error al re-ejecutar SQL para generar reporte (log_id=%s): %s", log_id, db_err)
            return Response(
                {"success": False, "error": "No se pudo recuperar los datos actualizados."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        if not rows:
            return Response(
                {"success": False, "error": "La consulta actualizada no devolvió resultados."},
                status=status.HTTP_400_BAD_REQUEST
            )

        row_count = len(rows)
        categoria   = log.get("categoria")   or ""
        explicacion = log.get("explicacion") or ""
        resumen     = log.get("resumen")     or ""

        base_kwargs = dict(
            pregunta=log["pregunta"],
            explicacion=explicacion,
            columnas=columns,
            filas=rows,
            username=context["username"],
            sucursal=context["sucursal_nombre"],
            max_rows_alcanzado=(row_count >= max_rows),
            resumen_ejecutivo=resumen,
        )

        excel_url = excel_nombre = pdf_url = pdf_nombre = None
        excel_grafico_url = excel_grafico_nombre = pdf_grafico_url = pdf_grafico_nombre = None

        try:
            d = _generar_archivos(categoria, "excel", **base_kwargs)
            excel_url = d.get("url")
            excel_nombre = d.get("filename")
        except Exception as e:
            logger.error("Error generando Excel (log_id=%s): %s", log_id, e)

        try:
            d = _generar_archivos(categoria, "pdf", **base_kwargs)
            pdf_url = d.get("url")
            pdf_nombre = d.get("filename")
        except Exception as e:
            logger.exception("Error generando PDF (log_id=%s): %s", log_id, e)

        try:
            d = _generar_archivos(categoria, "excel", incluir_grafico=True, **base_kwargs)
            excel_grafico_url = d.get("url")
            excel_grafico_nombre = d.get("filename")
        except Exception as e:
            logger.error("Error generando Excel con gráfico (log_id=%s): %s", log_id, e)

        try:
            d = _generar_archivos(categoria, "pdf", incluir_grafico=True, **base_kwargs)
            pdf_grafico_url = d.get("url")
            pdf_grafico_nombre = d.get("filename")
        except Exception as e:
            logger.exception("Error generando PDF con gráfico (log_id=%s): %s", log_id, e)

        update_log_files(
            log_id=int(log_id),
            excel_filename=excel_nombre,
            pdf_filename=pdf_nombre,
            excel_grafico_filename=excel_grafico_nombre,
            pdf_grafico_filename=pdf_grafico_nombre,
        )

        tiene_grafico = bool(excel_grafico_nombre or pdf_grafico_nombre)

        # Etapa 4: guardar plantilla con el diseño por defecto SOLO si no existe ya una
        try:
            from .comun.diseno import diseno_por_defecto as _diseno_def
            from .audit_logger import buscar_plantilla as _buscar_pt
            _firma_gr = "|".join(sorted(columns))
            if not _buscar_pt(request.user.id, categoria, _firma_gr):
                _diseno_gr = _diseno_def(categoria, columns, explicacion)
                _nombre_gr = _diseno_gr.get("titulo") or explicacion or "Reporte"
                guardar_o_actualizar_plantilla(
                    user_id=request.user.id,
                    categoria=categoria,
                    firma=_firma_gr,
                    nombre=_nombre_gr,
                    diseno=_diseno_gr,
                    pregunta=log.get("pregunta") or "",
                )
        except Exception as _e_gr:
            logger.warning("GenerarReporte: no se pudo guardar plantilla: %s", _e_gr)

        return Response({
            "success": True,
            "excel_url": excel_url,
            "excel_nombre": excel_nombre,
            "pdf_url": pdf_url,
            "pdf_nombre": pdf_nombre,
            "excel_grafico_url": excel_grafico_url,
            "excel_grafico_nombre": excel_grafico_nombre,
            "pdf_grafico_url": pdf_grafico_url,
            "pdf_grafico_nombre": pdf_grafico_nombre,
            "tiene_grafico": tiene_grafico,
        }, status=status.HTTP_200_OK)


class PlantillasAsistenteView(APIView):
    """
    GET /api/asistente/plantillas/ — lista las plantillas guardadas del usuario.
    """
    authentication_classes = [CsrfExemptSessionAuthentication, BasicAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        from datetime import datetime as _dt
        from .comun.diseno import resumen_diseno
        plantillas = listar_plantillas(request.user.id)
        items = []
        for pt in plantillas:
            cols = pt["firma_columnas"].split("|")
            resumen = resumen_diseno(pt["diseno"], cols)
            fecha = pt["ultima_vez"][:10]
            try:
                fecha = _dt.fromisoformat(fecha).strftime("%d/%m/%Y")
            except Exception:
                pass
            items.append({
                "id": pt["id"],
                "nombre": pt["nombre"],
                "categoria": pt["categoria"],
                "resumen": resumen,
                "ultima_vez": fecha,
                "veces_usada": pt["veces_usada"],
                "pregunta_ejemplo": pt.get("pregunta_ejemplo") or "",
            })
        return Response({"success": True, "plantillas": items}, status=status.HTTP_200_OK)


class EliminarPlantillaAsistenteView(APIView):
    """
    DELETE /api/asistente/plantillas/<pk>/ — elimina una plantilla del usuario.
    """
    authentication_classes = [CsrfExemptSessionAuthentication, BasicAuthentication]
    permission_classes = [IsAuthenticated]

    def delete(self, request, pk):
        ok = eliminar_plantilla(request.user.id, int(pk))
        if ok:
            return Response({"success": True}, status=status.HTTP_200_OK)
        return Response(
            {"success": False, "error": "No se encontró la plantilla o no tienes permiso."},
            status=status.HTTP_404_NOT_FOUND,
        )


class ReportesAsistenteView(APIView):
    """
    GET /api/asistente/reportes/?dias=30&tipo=pdf|excel&buscar=texto
    Lista los reportes (logs con archivos) del usuario autenticado.
    Incluye 'pdf_existe' y 'excel_existe' para indicar si el archivo físico existe.
    """
    authentication_classes = [CsrfExemptSessionAuthentication, BasicAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        import os
        from .comun.archivos import get_exports_dir

        try:
            dias = int(request.query_params.get('dias', 30))
        except (ValueError, TypeError):
            dias = 30
        tipo = request.query_params.get('tipo') or None
        buscar = request.query_params.get('buscar') or None

        reportes = get_user_reports(request.user.id, dias=dias, tipo=tipo, buscar=buscar)
        exports_dir = get_exports_dir().resolve()

        for r in reportes:
            pdf_fn = r.get('pdf_filename')
            excel_fn = r.get('excel_filename')
            pdf_existe = False
            excel_existe = False
            if pdf_fn:
                safe = os.path.basename(pdf_fn)
                fp = (exports_dir / safe).resolve()
                pdf_existe = str(fp).startswith(str(exports_dir)) and fp.is_file()
            if excel_fn:
                safe = os.path.basename(excel_fn)
                fp = (exports_dir / safe).resolve()
                excel_existe = str(fp).startswith(str(exports_dir)) and fp.is_file()
            r['pdf_existe'] = pdf_existe
            r['excel_existe'] = excel_existe

        return Response({'success': True, 'reportes': reportes}, status=status.HTTP_200_OK)


class EliminarReporteAsistenteView(APIView):
    """
    DELETE /api/asistente/reportes/<log_id>/
    Borra los archivos físicos y pone en NULL los campos de archivo del log
    (sin borrar la fila de auditoría).
    """
    authentication_classes = [CsrfExemptSessionAuthentication, BasicAuthentication]
    permission_classes = [IsAuthenticated]

    def delete(self, request, log_id):
        import os
        from .comun.archivos import get_exports_dir

        log = get_log_by_id(log_id)
        if not log:
            return Response({'success': False, 'error': 'Registro no encontrado.'},
                            status=status.HTTP_404_NOT_FOUND)
        if log['user_id'] != request.user.id:
            return Response({'success': False, 'error': 'Sin permiso.'},
                            status=status.HTTP_403_FORBIDDEN)

        exports_dir = get_exports_dir().resolve()
        for fname in [log.get('pdf_filename'), log.get('excel_filename'),
                      log.get('excel_grafico_filename'), log.get('pdf_grafico_filename')]:
            if not fname:
                continue
            safe = os.path.basename(fname)
            fp = (exports_dir / safe).resolve()
            if str(fp).startswith(str(exports_dir)) and fp.is_file():
                try:
                    fp.unlink()
                except Exception as exc:
                    logger.warning("No se pudo borrar %s: %s", safe, exc)

        quitar_archivos_de_log(log_id, request.user.id)
        return Response({'success': True}, status=status.HTTP_200_OK)


class VerificarArchivoView(APIView):
    """
    POST /api/asistente/verificar/
    Recibe un archivo PDF o Excel (multipart) y verifica sus datos contra el sistema.
    Body form-data:
      archivo  — el archivo (PDF o XLSX)
      log_id   — (opcional) ID del reporte propio para Case A
    """
    authentication_classes = [CsrfExemptSessionAuthentication, BasicAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        archivo = request.FILES.get("archivo")

        log_id = None
        raw_log_id = request.data.get("log_id")
        if raw_log_id:
            try:
                log_id = int(raw_log_id)
            except (ValueError, TypeError):
                return Response(
                    {"success": False, "error": "log_id inválido."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        # Case A: log_id provided, no file needed (fetched from disk inside verificar_archivo)
        # Case B: file required
        if not archivo and not log_id:
            return Response(
                {"success": False, "error": "Debes adjuntar un archivo o seleccionar un reporte propio."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        file_bytes = None
        nombre = ""
        if archivo:
            MAX_BYTES = 10 * 1024 * 1024  # 10 MB
            if archivo.size > MAX_BYTES:
                return Response(
                    {"success": False, "error": "El archivo excede el límite de 10 MB."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            nombre = archivo.name or ""
            ext = nombre.rsplit(".", 1)[-1].lower() if "." in nombre else ""
            if ext not in ("pdf", "xlsx", "xls"):
                return Response(
                    {"success": False, "error": "Solo se aceptan archivos PDF o Excel (.xlsx)."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            file_bytes = archivo.read()
        else:
            # Case A — nombre will be filled by verificar_archivo from the log
            nombre = ""

        from .verificacion import verificar_archivo
        resultado = verificar_archivo(
            user=request.user,
            file_bytes=file_bytes,
            nombre_archivo=nombre,
            log_id=log_id,
        )

        if not resultado.get("success"):
            http_status = resultado.pop("status_code", status.HTTP_400_BAD_REQUEST)
            return Response(resultado, status=http_status)

        resultado.pop("status_code", None)
        return Response(resultado, status=status.HTTP_200_OK)


class GenerarReporteVerificacionView(APIView):
    """
    POST /api/asistente/verificar/<ver_id>/reporte/
    Genera archivos Excel/PDF con los datos del sistema obtenidos en la verificación.
    Body JSON: {"columnas": [...], "filas": [[...]], "titulo": "..."}
    """
    authentication_classes = [CsrfExemptSessionAuthentication, BasicAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request, ver_id):
        from .generador import generar_reporte as _generar
        from .services import get_user_context

        context = get_user_context(request.user)
        if not context["is_authorized"]:
            return Response(
                {"success": False, "error": "Sin permisos."},
                status=status.HTTP_403_FORBIDDEN,
            )

        columnas = request.data.get("columnas", [])
        filas    = request.data.get("filas", [])
        titulo   = request.data.get("titulo", "Verificación de archivo")

        if not columnas or not filas:
            return Response(
                {"success": False, "error": "Datos insuficientes para generar el reporte."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        base_kwargs = dict(
            pregunta=titulo,
            explicacion=titulo,
            columnas=columnas,
            filas=filas,
            username=context["username"],
            sucursal=context["sucursal_nombre"],
            max_rows_alcanzado=False,
            resumen_ejecutivo="",
        )

        excel_url = excel_nombre = pdf_url = pdf_nombre = None
        excel_error = pdf_error = False

        try:
            d = _generar("conteo", "excel", incluir_grafico=False, **base_kwargs)
            excel_url    = d.get("url")
            excel_nombre = d.get("filename")
        except Exception:
            logger.exception("GenerarReporteVerificacion: Excel falló ver_id=%s", ver_id)
            excel_error = True

        try:
            d = _generar("conteo", "pdf", incluir_grafico=False, **base_kwargs)
            pdf_url    = d.get("url")
            pdf_nombre = d.get("filename")
        except Exception:
            logger.exception("GenerarReporteVerificacion: PDF falló ver_id=%s", ver_id)
            pdf_error = True

        if excel_error and pdf_error:
            return Response(
                {"success": False, "error": "No se pudo generar ningún archivo. Revisa los logs del servidor."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        aviso = None
        if excel_error:
            aviso = "No se pudo generar el Excel."
        elif pdf_error:
            aviso = "No se pudo generar el PDF."

        return Response({
            "success":      True,
            "excel_url":    excel_url,
            "excel_nombre": excel_nombre,
            "pdf_url":      pdf_url,
            "pdf_nombre":   pdf_nombre,
            "aviso":        aviso,
        }, status=status.HTTP_200_OK)


class GuardarPlantillaConvView(APIView):
    """
    Guarda una plantilla de diseño elegida por el usuario en el flujo del asistente.
    POST /api/asistente/plantillas/guardar/
    Body: {"firma": "...", "nombre": "...", "categoria": "...", "pregunta": "...", "diseno": {...}}
    """
    authentication_classes = [CsrfExemptSessionAuthentication, BasicAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        firma = (request.data.get("firma") or "").strip()
        nombre = (request.data.get("nombre") or "").strip()[:120]
        categoria = (request.data.get("categoria") or "").strip()
        pregunta = (request.data.get("pregunta") or "").strip()
        diseno = request.data.get("diseno")

        if not firma or not nombre or not categoria:
            return Response(
                {"success": False, "error": "Faltan campos requeridos: firma, nombre, categoria."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not isinstance(diseno, dict):
            return Response(
                {"success": False, "error": "El campo diseno debe ser un objeto JSON."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            guardar_o_actualizar_plantilla(
                user_id=request.user.id,
                categoria=categoria,
                firma=firma,
                nombre=nombre,
                diseno=diseno,
                pregunta=pregunta,
            )
        except Exception as e:
            logger.error("GuardarPlantillaConvView: %s", e)
            return Response(
                {"success": False, "error": "No se pudo guardar la plantilla."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        return Response({"success": True}, status=status.HTTP_200_OK)
