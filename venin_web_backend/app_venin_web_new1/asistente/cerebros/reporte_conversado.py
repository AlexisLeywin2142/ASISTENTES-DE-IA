"""Reporte conversacional: máquina de estados B0→B5 (creación de reporte por chat).

Se movió tal cual desde ``flujo_principal.py``; el orden de decisión no cambia.
"""
from __future__ import annotations

import logging
import time
from datetime import date, datetime

from django.db import connection

from ..audit_logger import (
    log_query, upsert_contexto, crear_conversacion, actualizar_conversacion,
)
from ..comun.calculos import calcular_totales_y_kpis
from ..comun.utilidades import _revalidar_y_ejecutar, _enriquecer_filas
from .comparaciones import _construir_serie_grafico
from .compras import (
    detectar_tipo_compras_b0, detectar_tipo_compras_b1, sql_reporte_compras,
)
from ..comun.diseno import diseno_por_defecto, construir_vista_previa
from .helpers import _OPCIONALES_TABLA
from .periodos import _MESES_NOMBRE, _parsear_periodo_libre, _qt
from .reportes import _aplicar_modelo_a_diseno

logger = logging.getLogger(__name__)


def procesar_reporte_conversado(context, pregunta, contexto_activo, conv,
                                max_rows, start_time):
    """Atiende los pasos B0–B5 del reporte conversado. Devuelve dict o None."""
    from ..services import _TIPOS_REPORTE, ReporteFinanciero  # import diferido

    # ── Máquina de estados: creación conversacional de reporte (B1→B5) ──────────
    _rc_tema_sm = (contexto_activo or {}).get("tema_activo") or {}
    _rc_conv_sm = _rc_tema_sm.get("reporte_conv") if isinstance(_rc_tema_sm, dict) else None
    if isinstance(_rc_conv_sm, dict):
        _rc_paso_sm = _rc_conv_sm.get("paso", "")
        _rc_norm_sm = _qt(pregunta.strip().lower())

        _RC_PRINC = {
            "ventas":    "Fecha, Tipo, Número, Cliente, Total",
            "compras":   "Fecha, Proveedor, Total",
            "clientes":  "Nombre, Apellidos",
            "inventario":"Producto, Unidad, Stock actual",
        }
        _RC_OPC_LABEL = {
            "ventas":    ["Vendedor", "RUC cliente", "Forma de pago", "IGV"],
            "compras":   ["IGV", "Serie y número"],
            "clientes":  ["RUC", "Dirección", "Teléfono"],
            "inventario":["Stock mínimo", "Último costo", "Fecha vencimiento"],
        }
        _RC_OPC_MAP = {
            "ventas": {
                "vendedor":    ["vendedor", "vende"],
                "ruc_cliente": ["ruc"],
                "forma_pago":  ["forma de pago", "forma pago", "pago"],
                "igv":         ["igv"],
            },
            "compras": {
                "igv_compra":   ["igv"],
                "serie_numero": ["serie", "numero"],
            },
            "clientes": {
                "ruc":       ["ruc"],
                "direccion": ["direccion"],
                "telefono":  ["telefono", "celular"],
            },
            "inventario": {
                "stockmin":          ["minimo", "stock minimo"],
                "ultcosto":          ["costo", "ultimo costo"],
                "fecha_vencimiento": ["vencimiento", "fecha vencimiento"],
            },
        }

        def _rc_log_sm():
            log_query(
                user_id=context["user_id"], username=context["username"],
                sucursal_id=context["sucursal_id"], pregunta=pregunta,
                sql_generado="", estado="OK", categoria="conversacion",
                tiempo_ejecucion_ms=round((time.time() - start_time) * 1000, 2),
            )

        _RC_OPC_DESC = _OPCIONALES_TABLA
        _B1_TABLA_OPC = {
            "columnas": ["Tipo", "Qué incluye"],
            "filas": [
                ["Ventas",    "Facturas y boletas emitidas"],
                ["Compras",   "Compras a proveedores"],
                ["Clientes",  "Directorio de clientes"],
                ["Inventario","Stock de productos"],
            ],
        }

        def _rc_resp_sm(texto, tabla_opciones=None, reporte_conv_vp=False):
            _rc_log_sm()
            r = {
                "success": True, "tipo_respuesta": "conversacion", "respuesta": texto,
                "puede_generar_reporte": False, "sugerencia": None,
                "plantilla_disponible": None, "columnas": [], "filas": [],
                "total_filas": 0, "totales": {}, "tiene_grafico": False, "log_id": None,
            }
            if tabla_opciones is not None:
                r["tabla_opciones"] = tabla_opciones
            if reporte_conv_vp:
                r["reporte_conv_vp"] = True
            return r

        # ── Cancelación desde cualquier paso de la máquina de estados ───────
        if any(_rc_norm_sm == w or _rc_norm_sm.startswith(w + " ")
               for w in ("cancela", "cancelar", "olvidalo", "olvídalo", "olvida")):
            _tema_sin_rc_cx = {k: v for k, v in _rc_tema_sm.items() if k != "reporte_conv"}
            upsert_contexto(context["user_id"], nuevo_turno=None,
                            tema_activo=_tema_sin_rc_cx, pregunta_pendiente=None)
            return _rc_resp_sm("Entendido, cancelé la creación del reporte. ¿En qué más puedo ayudarte?")

        # ── B0: confirmar reuso de tema activo ───────────────────────────────
        if _rc_paso_sm == "B0":
            _si_b0 = any(w in _rc_norm_sm for w in ("si", "sí", "dale", "ese", "eso", "ese mismo", "si quiero"))
            _tipo_b0 = None
            if any(w in _rc_norm_sm for w in ("venta", "ventas", "factura", "boleta")):
                _tipo_b0 = "ventas"
            elif detectar_tipo_compras_b0(_rc_norm_sm):
                _tipo_b0 = "compras"
            elif any(w in _rc_norm_sm for w in ("cliente", "clientes")):
                _tipo_b0 = "clientes"
            elif any(w in _rc_norm_sm for w in ("inventario", "stock", "producto", "articulo")):
                _tipo_b0 = "inventario"
            if _si_b0 and conv:
                # Generar vista_previa desde conv existente
                try:
                    _cols_b0, _rows_b0 = _revalidar_y_ejecutar(conv["sql_generado"], context, max_rows)
                except Exception as _e_b0:
                    logger.error("reporte_conv/B0: re-ejecución falló: %s", _e_b0)
                    return _rc_resp_sm("No pude recuperar los datos. Intenta de nuevo.")
                _cols_b0_enr, _rows_b0_enr, _opc_b0 = [], [], []
                if _cols_b0:
                    _cols_b0_enr, _rows_b0_enr, _opc_b0 = _enriquecer_filas(
                        conv.get("categoria") or "", _cols_b0, _rows_b0,
                        sucursal_id=context.get("sucursal_id"), is_admin=context.get("is_admin", False))
                _diseno_b0 = diseno_por_defecto(conv.get("categoria") or "", _cols_b0_enr, conv.get("explicacion") or "")
                _diseno_b0 = _aplicar_modelo_a_diseno(
                    _diseno_b0, _rc_tema_sm.get("modelo_reporte")
                )
                actualizar_conversacion(conv["id"], estado="vista_previa", diseno=_diseno_b0)
                _totales_b0  = calcular_totales_y_kpis(_cols_b0_enr, _rows_b0_enr)
                _cls_b0      = _TIPOS_REPORTE.get(conv.get("categoria") or "", ReporteFinanciero)
                _hall_b0     = _cls_b0().hallazgos(_cols_b0_enr, _rows_b0_enr) if _rows_b0_enr else ""
                _vista_b0    = construir_vista_previa(_diseno_b0, _cols_b0_enr, _rows_b0_enr, _totales_b0, _hall_b0)
                _vista_b0["tipo_grafico"] = _diseno_b0.get("tipo_grafico", "ninguno")
                _tema_sin_b0 = {k: v for k, v in _rc_tema_sm.items() if k != "reporte_conv"}
                upsert_contexto(context["user_id"], nuevo_turno=None,
                                tema_activo=_tema_sin_b0, pregunta_pendiente=None)
                _n_b0 = f"{len(_rows_b0_enr)} registros" if _rows_b0_enr else "sin resultados"
                _rc_log_sm()
                return {
                    "success": True, "tipo_respuesta": "vista_previa",
                    "reporte_conv_vp": True,
                    "respuesta": (f"Aquí tienes la vista previa ({_n_b0})."
                                  " Puedes descargarla en PDF o Excel desde la vista previa."),
                    "vista_previa": _vista_b0, "puede_generar_reporte": False,
                    "sugerencia": None, "plantilla_disponible": None,
                    "columnas": [], "filas": [], "total_filas": len(_rows_b0_enr),
                    "totales": {}, "tiene_grafico": False,
                    "log_id": conv["log_id"], "columnas_opcionales": _opc_b0,
                }
            elif _tipo_b0:
                # Usuario especificó tipo directamente → saltar a B2
                _opc_b0_desc = _RC_OPC_DESC.get(_tipo_b0, {})
                _resp_b2_b0 = (
                    f"Reporte de {_tipo_b0}. Columnas fijas: {_RC_PRINC[_tipo_b0]}.\n\n"
                    "Columnas opcionales:\n"
                    + "".join(f"• {k}\n" for k in _opc_b0_desc)
                    + "\n¿Cuáles quieres agregar? Escríbelas o di «ninguna»."
                )
                _opc_b0_tbl = {"columnas": ["Columna", "Para qué sirve"],
                               "filas": [[k, v] for k, v in _opc_b0_desc.items()]} if _opc_b0_desc else None
                _new_rc_b0t = {**_rc_conv_sm, "paso": "B2", "tipo_reporte": _tipo_b0}
                upsert_contexto(context["user_id"],
                                nuevo_turno={"pregunta": pregunta, "respuesta": _resp_b2_b0},
                                tema_activo={**_rc_tema_sm, "reporte_conv": _new_rc_b0t},
                                pregunta_pendiente=None)
                return _rc_resp_sm(_resp_b2_b0, tabla_opciones=_opc_b0_tbl)
            else:
                # "no" u otro → mostrar tabla B1
                _b0_b1_resp = (
                    "¿Qué tipo de reporte quieres?\n\n"
                    "• Ventas\n• Compras\n• Clientes\n• Inventario\n\n"
                    "Escribe el tipo que quieres."
                )
                upsert_contexto(context["user_id"],
                                nuevo_turno={"pregunta": pregunta, "respuesta": _b0_b1_resp},
                                tema_activo={**_rc_tema_sm, "reporte_conv": {"paso": "B1"}},
                                pregunta_pendiente=None)
                return _rc_resp_sm(_b0_b1_resp, tabla_opciones=_B1_TABLA_OPC)

        # ── B1: detectar tipo ─────────────────────────────────────────────────
        if _rc_paso_sm == "B1":
            _rc_tipo_det = None
            if any(w in _rc_norm_sm for w in ("venta", "ventas", "factura", "facturas", "boleta", "boletas")):
                _rc_tipo_det = "ventas"
            elif detectar_tipo_compras_b1(_rc_norm_sm):
                _rc_tipo_det = "compras"
            elif any(w in _rc_norm_sm for w in ("cliente", "clientes")):
                _rc_tipo_det = "clientes"
            elif any(w in _rc_norm_sm for w in ("inventario", "stock", "producto", "productos", "articulo", "articulos")):
                _rc_tipo_det = "inventario"
            if not _rc_tipo_det:
                return _rc_resp_sm("No reconocí el tipo. Escribe ventas, compras, clientes o inventario.")
            _opc_b1_desc = _RC_OPC_DESC.get(_rc_tipo_det, {})
            _resp_b2 = (
                f"Reporte de {_rc_tipo_det}. Columnas fijas: {_RC_PRINC[_rc_tipo_det]}.\n\n"
                "Columnas opcionales:\n"
                + "".join(f"• {k}\n" for k in _opc_b1_desc)
                + "\n¿Cuáles quieres agregar? Escríbelas o di «ninguna»."
            )
            _opc_b1_tbl = {"columnas": ["Columna", "Para qué sirve"],
                           "filas": [[k, v] for k, v in _opc_b1_desc.items()]} if _opc_b1_desc else None
            _new_rc_b1 = {**_rc_conv_sm, "paso": "B2", "tipo_reporte": _rc_tipo_det}
            upsert_contexto(context["user_id"],
                            nuevo_turno={"pregunta": pregunta, "respuesta": _resp_b2},
                            tema_activo={**_rc_tema_sm, "reporte_conv": _new_rc_b1},
                            pregunta_pendiente=None)
            return _rc_resp_sm(_resp_b2, tabla_opciones=_opc_b1_tbl)

        # ── B2: columnas opcionales ───────────────────────────────────────────
        elif _rc_paso_sm == "B2":
            _rc_tipo_b2 = _rc_conv_sm.get("tipo_reporte", "ventas")
            # Ayuda: re-mostrar opciones si el usuario pregunta cuáles hay
            if any(w in _rc_norm_sm for w in (
                "que columnas", "cuales columnas", "que hay", "que puedo", "cuales son",
                "opciones", "que tengo", "dime las", "cuales", "que columna",
            )):
                _opc_b2_desc = _RC_OPC_DESC.get(_rc_tipo_b2, {})
                _opc_b2_tbl = {"columnas": ["Columna", "Para qué sirve"],
                               "filas": [[k, v] for k, v in _opc_b2_desc.items()]} if _opc_b2_desc else None
                return _rc_resp_sm(
                    "Columnas opcionales:\n"
                    + "".join(f"• {k}\n" for k in _opc_b2_desc)
                    + "\n¿Cuáles quieres agregar? Escríbelas o di «ninguna».",
                    tabla_opciones=_opc_b2_tbl,
                )
            _ningun_b2 = any(w in _rc_norm_sm for w in (
                "ninguna", "ninguno", "no", "sin", "solo", "las de siempre", "asi esta bien", "asi bien"))
            _cols_add_b2 = []
            if not _ningun_b2:
                for _key_b2, _syns_b2 in (_RC_OPC_MAP.get(_rc_tipo_b2) or {}).items():
                    if any(s in _rc_norm_sm for s in _syns_b2):
                        _cols_add_b2.append(_key_b2)
            _key_label_b2 = {k: list(_RC_OPC_DESC.get(_rc_tipo_b2, {}).keys())[i]
                              for i, k in enumerate((_RC_OPC_MAP.get(_rc_tipo_b2) or {}).keys())}
            if _cols_add_b2:
                _readable_add = [_key_label_b2.get(c, c) for c in _cols_add_b2]
                _add_str = (", ".join(_readable_add[:-1]) + " y " + _readable_add[-1]
                            if len(_readable_add) > 1 else _readable_add[0])
                _cols_conf_b2 = f"Tu reporte tendrá: {_RC_PRINC[_rc_tipo_b2]}, {_add_str}.\n\n"
            else:
                _cols_conf_b2 = ""
            if _rc_tipo_b2 in ("clientes", "inventario"):
                _new_rc_b2 = {**_rc_conv_sm, "paso": "B5", "cols_adicionales": _cols_add_b2,
                               "fecha_inicio": None, "fecha_fin": None, "label_periodo": "sin filtro de fecha"}
                _resp_next = _cols_conf_b2 + "¿Quieres gráfico de barras, línea o sin gráfico?"
            else:
                _new_rc_b2 = {**_rc_conv_sm, "paso": "B4", "cols_adicionales": _cols_add_b2}
                _resp_next = _cols_conf_b2 + "¿De qué período? (ejemplo: noviembre, esta semana, del 1 al 15 de diciembre)"
            upsert_contexto(context["user_id"],
                            nuevo_turno={"pregunta": pregunta, "respuesta": _resp_next},
                            tema_activo={**_rc_tema_sm, "reporte_conv": _new_rc_b2},
                            pregunta_pendiente=None)
            return _rc_resp_sm(_resp_next)

        # ── B4: período ───────────────────────────────────────────────────────
        elif _rc_paso_sm == "B4":
            _per_b4 = _parsear_periodo_libre(pregunta)
            if not _per_b4:
                return _rc_resp_sm(
                    "No reconocí el período. Dímelo así: \"noviembre\", \"esta semana\" o \"del 1 al 20 de noviembre\"."
                )
            _new_rc_b4 = {
                **_rc_conv_sm, "paso": "B5",
                "fecha_inicio": _per_b4["inicio"], "fecha_fin": _per_b4["fin"],
                "label_periodo": _per_b4["label"],
            }
            _resp_b5 = f"Período: {_per_b4['label']}.\n¿Quieres gráfico de barras, línea, comparación o sin gráfico?"
            upsert_contexto(context["user_id"],
                            nuevo_turno={"pregunta": pregunta, "respuesta": _resp_b5},
                            tema_activo={**_rc_tema_sm, "reporte_conv": _new_rc_b4},
                            pregunta_pendiente=None)
            return _rc_resp_sm(_resp_b5)

        # ── B5: gráfico → SQL → vista_previa ──────────────────────────────────
        elif _rc_paso_sm == "B5":
            _grafico_b5 = None
            if any(w in _rc_norm_sm for w in ("barra", "barras")):
                _grafico_b5 = "barras"
            elif any(w in _rc_norm_sm for w in ("linea", "lineas", "lineal")):
                _grafico_b5 = "lineas"
            elif any(w in _rc_norm_sm for w in ("comparacion", "comparar", "compara")):
                _grafico_b5 = "comparacion"
            elif any(w in _rc_norm_sm for w in ("ninguno", "ninguna", "sin", "no")):
                _grafico_b5 = "ninguno"
            if _grafico_b5 is None:
                return _rc_resp_sm("¿Gráfico de barras, línea, comparación o sin gráfico?")

            _rc_tipo_b5 = _rc_conv_sm.get("tipo_reporte", "ventas")
            _rc_fi_b5   = _rc_conv_sm.get("fecha_inicio")
            _rc_ff_b5   = _rc_conv_sm.get("fecha_fin")
            _rc_lbl_b5  = _rc_conv_sm.get("label_periodo", "")
            _rc_add_b5  = _rc_conv_sm.get("cols_adicionales", [])
            _rc_is_adm  = context.get("is_admin", False)
            _rc_suc_id  = context.get("sucursal_id")
            _rc_par     = []
            _rc_opcionales_b5 = []

            if _rc_tipo_b5 == "ventas":
                _rc_sel = [
                    "DATE_FORMAT(f.fecha, '%%d/%%m/%%Y') AS fecha",
                    "f.documen AS tipo_comprobante",
                    "CONCAT(f.serie, '-', LPAD(f.numero, 8, '0')) AS numero_comprobante",
                    "CONCAT(c.nombre, ' ', COALESCE(c.apellidos,'')) AS cliente",
                    "f.total",
                ]
                _rc_frm = ["FROM factura f", "LEFT JOIN clientes c ON c.idcliente = f.idcliente"]
                _rc_whe = ["WHERE f.estado != 'ANU'", "  AND f.documen IN ('FAC', 'BOL')"]
                if "vendedor" in _rc_add_b5:
                    _rc_sel.append("p.nombre AS vendedor")
                    _rc_frm.append("LEFT JOIN personal p ON p.idpersonal = f.idvende")
                if "ruc_cliente" in _rc_add_b5:
                    _rc_sel.append("c.ruc AS ruc_cliente")
                if "forma_pago" in _rc_add_b5:
                    _rc_sel.append("CASE WHEN f.clasepago='CON' THEN 'Contado' ELSE 'Crédito' END AS forma_pago")
                if "igv" in _rc_add_b5:
                    _rc_sel.append("f.igvt AS igv")
                if _rc_fi_b5 and _rc_ff_b5:
                    _rc_whe.append("  AND f.fecha BETWEEN %s AND %s")
                    _rc_par += [_rc_fi_b5, _rc_ff_b5]
                if not _rc_is_adm and _rc_suc_id:
                    _rc_whe.append("  AND f.idsucursal = %s")
                    _rc_par.append(_rc_suc_id)
                _rc_sql_b5 = ("SELECT " + ",\n       ".join(_rc_sel) + "\n"
                               + "\n".join(_rc_frm) + "\n" + "\n".join(_rc_whe)
                               + "\nORDER BY f.fecha ASC LIMIT 500")
                _rc_cat_b5 = "financiero"

            elif _rc_tipo_b5 == "compras":
                # Se traen también las columnas opcionales para que el editor
                # pueda mostrarlas después sin volver a consultar la BD.
                _rc_sql_b5, _rc_par, _rc_opcionales_b5 = sql_reporte_compras(
                    _rc_fi_b5, _rc_ff_b5, _rc_add_b5, _rc_is_adm, _rc_suc_id)
                _rc_cat_b5 = "compras"

            elif _rc_tipo_b5 == "clientes":
                _rc_sel = ["c.nombre", "c.apellidos"]
                if "ruc" in _rc_add_b5:
                    _rc_sel.append("c.ruc")
                if "direccion" in _rc_add_b5:
                    _rc_sel.append("c.direccion")
                if "telefono" in _rc_add_b5:
                    _rc_sel.append("c.telefono")
                _rc_sql_b5 = "SELECT " + ", ".join(_rc_sel) + "\nFROM clientes c\nORDER BY c.nombre LIMIT 500"
                _rc_cat_b5 = "clientes"

            else:  # inventario
                _rc_sel = ["a.nombre AS producto", "a.unidad", "a.saldo AS stock_actual"]
                if "stockmin" in _rc_add_b5:
                    _rc_sel.append("a.stockmin AS stock_minimo")
                if "ultcosto" in _rc_add_b5:
                    _rc_sel.append("a.ultcosto AS ultimo_costo")
                if "fecha_vencimiento" in _rc_add_b5:
                    _rc_sel.append("a.fecha_vencimiento")
                _rc_sql_b5 = "SELECT " + ", ".join(_rc_sel) + "\nFROM articulos a\nORDER BY a.nombre LIMIT 500"
                _rc_cat_b5 = "inventario"

            try:
                with connection.cursor() as _cur_b5:
                    _cur_b5.execute(_rc_sql_b5, _rc_par)
                    _cols_b5 = [d[0] for d in _cur_b5.description]
                    _rows_b5 = [list(r) for r in _cur_b5.fetchall()]
            except Exception as _e_b5:
                logger.error("reporte_conv/B5 tipo=%s: %s", _rc_tipo_b5, _e_b5)
                return _rc_resp_sm("Hubo un problema al consultar los datos. Intenta de nuevo.")

            _rc_elapsed_b5 = round((time.time() - start_time) * 1000, 2)
            _rc_rc_b5 = len(_rows_b5)

            # Sustituir %s por valores literales y %% → % para que el SQL guardado
            # pueda ser re-validado y re-ejecutado sin params en editar_tabla.
            _rc_sql_b5_log = _rc_sql_b5
            for _pv_b5 in _rc_par:
                _repl_b5 = f"'{_pv_b5}'" if isinstance(_pv_b5, str) else str(_pv_b5)
                _rc_sql_b5_log = _rc_sql_b5_log.replace('%s', _repl_b5, 1)
            _rc_sql_b5_log = _rc_sql_b5_log.replace('%%', '%')

            _rc_log_id_b5 = log_query(
                user_id=context["user_id"], username=context["username"],
                sucursal_id=context["sucursal_id"], pregunta=pregunta,
                sql_generado=_rc_sql_b5_log, estado="OK", categoria=_rc_cat_b5,
                tiempo_ejecucion_ms=_rc_elapsed_b5,
                explicacion=f"Reporte de {_rc_tipo_b5} - {_rc_lbl_b5}",
                resumen=f"{_rc_rc_b5} registros",
            )
            _rc_conv_id_b5 = -1
            if _rc_rc_b5 > 0 and _rc_log_id_b5 and _rc_log_id_b5 > 0:
                _rc_conv_id_b5 = crear_conversacion(context["user_id"], _rc_log_id_b5)

            _titulo_b5 = (f"{_rc_tipo_b5.capitalize()} – {_rc_lbl_b5} – {context.get('sucursal_nombre', '')}"
                          if _rc_lbl_b5 else f"Reporte de {_rc_tipo_b5}")
            _diseno_b5 = diseno_por_defecto(_rc_cat_b5, _cols_b5, _titulo_b5)
            _diseno_b5["tipo_grafico"] = _grafico_b5 if _grafico_b5 != "ninguno" else "ninguno"
            _secs_b5 = dict(_diseno_b5.get("secciones") or {})
            _secs_b5["grafico"] = (_grafico_b5 != "ninguno")
            _diseno_b5["secciones"] = _secs_b5
            _diseno_b5["periodo"] = {
                "inicio": str(_rc_fi_b5) if _rc_fi_b5 else None,
                "fin": str(_rc_ff_b5) if _rc_ff_b5 else None,
                "label": _rc_lbl_b5,
            }
            _diseno_b5["sucursal"] = context.get("sucursal_nombre", "")
            # Se guarda el tipo real para que un cambio de gráfico por chat
            # sepa si debe reconstruir la comparación del periodo anterior.
            _diseno_b5["tipo_reporte"] = _rc_tipo_b5
            _diseno_b5 = _aplicar_modelo_a_diseno(
                _diseno_b5,
                _rc_tema_sm.get("modelo_reporte") or _rc_conv_sm.get("modelo_reporte"),
            )
            if _rc_conv_id_b5 > 0:
                actualizar_conversacion(_rc_conv_id_b5, estado="vista_previa", diseno=_diseno_b5)
            _totales_b5   = calcular_totales_y_kpis(_cols_b5, _rows_b5)
            _cls_b5       = _TIPOS_REPORTE.get(_rc_cat_b5, ReporteFinanciero)
            _hallazgos_b5 = _cls_b5().hallazgos(_cols_b5, _rows_b5) if _rows_b5 else ""
            _vista_b5     = construir_vista_previa(_diseno_b5, _cols_b5, _rows_b5, _totales_b5, _hallazgos_b5)
            _vista_b5["tipo_grafico"] = _diseno_b5.get("tipo_grafico", _grafico_b5)
            # Periodo para gráfico de comparación en frontend
            try:
                from datetime import date as _date_cls
                _days_b5 = (_date_cls.fromisoformat(str(_rc_ff_b5)) - _date_cls.fromisoformat(str(_rc_fi_b5))).days + 1
            except Exception:
                _days_b5 = 0
            _vista_b5["periodo_inicio"] = str(_rc_fi_b5) if _rc_fi_b5 else None
            _vista_b5["periodo_fin"]    = str(_rc_ff_b5) if _rc_ff_b5 else None
            _lbl_tipo_b5 = str(_rc_lbl_b5 or "").lower()
            _inicio_mes_b5 = bool(_rc_fi_b5 and str(_rc_fi_b5).endswith("-01"))
            if "mes" in _lbl_tipo_b5 or _inicio_mes_b5 or _days_b5 >= 28:
                _vista_b5["periodo_tipo"] = "mes"
            else:
                _vista_b5["periodo_tipo"] = "semana"

            # Serie completa del periodo (no solo las 5 filas de la tarjeta),
            # agrupada por día, para que el gráfico se dibuje en vista previa,
            # editor y después de "listo". El mismo helper se usa cuando el
            # usuario cambia el gráfico por chat ("ahora en barras", etc.).
            if _grafico_b5 != "ninguno":
                _serie_b5 = _construir_serie_grafico(
                    _cols_b5, _rows_b5, context, _rc_tipo_b5,
                    _rc_fi_b5, _rc_ff_b5, _vista_b5["periodo_tipo"],
                )
                if _serie_b5:
                    _vista_b5["serie_grafico"] = _serie_b5
                    _comp_b5 = _serie_b5.get("comparacion")
                    if _comp_b5:
                        # La vista previa consume esta comparación directamente;
                        # el frontend ya no debe inventar la del mes anterior.
                        if _vista_b5["periodo_tipo"] == "mes" and _rc_fi_b5 and _rc_ff_b5:
                            try:
                                from datetime import datetime as _dt_lbl
                                _ini_lbl = _dt_lbl.strptime(str(_rc_fi_b5), "%Y-%m-%d").date()
                                _fin_lbl = _dt_lbl.strptime(str(_rc_ff_b5), "%Y-%m-%d").date()
                                _fechas_ant_lbl = (_comp_b5.get("anterior") or {}).get("fechas") or []
                                _fin_ant_lbl = (
                                    _dt_lbl.strptime(_fechas_ant_lbl[-1], "%d/%m/%Y").date()
                                    if _fechas_ant_lbl else _ini_lbl
                                )
                                _comp_b5["label_actual"] = (
                                    f"{_MESES_NOMBRE[_ini_lbl.month - 1].capitalize()} "
                                    f"(al {_fin_lbl.day:02d}/{_fin_lbl.month:02d})"
                                )
                                _comp_b5["label_anterior"] = (
                                    f"{_MESES_NOMBRE[_fin_ant_lbl.month - 1]} "
                                    f"(al {_fin_ant_lbl.day:02d}/{_fin_ant_lbl.month:02d})"
                                )
                            except Exception:
                                pass
                        _vista_b5["comparacion"] = _comp_b5

            _tema_sin_rc = {k: v for k, v in _rc_tema_sm.items() if k != "reporte_conv"}
            upsert_contexto(context["user_id"], nuevo_turno=None,
                            tema_activo=_tema_sin_rc, pregunta_pendiente=None)

            _n_b5 = f"{_rc_rc_b5} registros" if _rc_rc_b5 else "sin resultados"
            return {
                "success": True,
                "tipo_respuesta": "vista_previa",
                "reporte_conv_vp": True,
                "respuesta": (f"Aquí tienes el reporte de {_rc_tipo_b5} ({_n_b5})."
                              " Puedes descargarlo en PDF o Excel desde la vista previa."),
                "vista_previa": _vista_b5,
                "puede_generar_reporte": False,
                "sugerencia": None, "plantilla_disponible": None,
                "columnas": [], "filas": [],
                "total_filas": _rc_rc_b5,
                "totales": {}, "tiene_grafico": _grafico_b5 != "ninguno",
                "log_id": _rc_log_id_b5, "columnas_opcionales": _rc_opcionales_b5,
            }

    return None
