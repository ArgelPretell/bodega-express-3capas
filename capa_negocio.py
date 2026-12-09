"""
capa_negocio.py
===============
Capa de Lógica de Negocio y Reglas de Operación para 'Bodega Express'.
Especialidad: Ingeniería Industrial y Gestión de Inventarios / Retail.

REGLA ESTRICTA DE ARQUITECTURA:
- Prohibido importar sqlite3 o streamlit en este archivo.
- Toda la persistencia y lectura de base de datos se realiza a través de 'capa_datos as db'.
"""

import io
import json
import re
import urllib.parse
from datetime import datetime, date, timedelta
from typing import Any, Dict, List, Optional, Tuple, Union

import pandas as pd
import capa_datos as db

# Márgenes estándar comerciales por categoría (Retail Consumo Masivo)
MARGENES_ESTANDAR_CATEGORIA = {
    "abarrotes": 0.12,
    "aceites": 0.12,
    "lácteos": 0.20,
    "lacteos": 0.20,
    "bebidas": 0.20,
    "galletas y snacks": 0.20,
    "galletas": 0.20,
    "snacks": 0.20,
    "conservas": 0.20,
    "limpieza": 0.25,
}

# 12 columnas oficiales requeridas para la plantilla de inventario
COLUMNAS_INVENTARIO = [
    "codigo",
    "nombre",
    "categoria",
    "unidad_compra",
    "factor_conversion",
    "costo_paquete",
    "precio_venta_unit",
    "stock_actual",
    "stock_minimo",
    "fecha_vencimiento",
    "proveedor",
    "imagen_url",
]


# =====================================================================
# 1. INICIALIZACIÓN Y SEGURIDAD
# =====================================================================

def iniciar_sistema() -> None:
    """Llama a db.inicializar_bd() para garantizar la existencia de tablas y datos semilla."""
    db.inicializar_bd()


def autenticar_duena(usuario: str, password: str) -> bool:
    """Valida credenciales contra db.validar_usuario."""
    return db.validar_usuario(usuario, password)


# =====================================================================
# 2. GESTIÓN DE EXCEL SEMILLA E INVENTARIO MASIVO
# =====================================================================

def generar_excel_semilla() -> bytes:
    """
    Crea en memoria un archivo .xlsx (bytes) con la hoja 'Inventario' y las 12 columnas
    estándar como plantilla oficial limpia para carga o importación masiva.
    """
    df = pd.DataFrame(columns=COLUMNAS_INVENTARIO)
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name="Inventario", index=False)
    buffer.seek(0)
    return buffer.getvalue()


def _limpiar_numero(valor: Any, default: float = 0.0) -> Tuple[float, bool]:
    """
    Limpia símbolos de moneda ('S/', 'S/.', '$'), comas y espacios en valores numéricos.
    Devuelve (numero_float, fue_modificado).
    """
    if pd.isna(valor) or valor is None:
        return default, False

    val_str = str(valor).strip()
    if not val_str:
        return default, False

    original_str = val_str
    # Reemplazar símbolos comunes de moneda
    for sym in ["S/.", "s/.", "S/", "s/", "$"]:
        val_str = val_str.replace(sym, "")

    # Limpiar espacios
    val_str = val_str.strip()
    # Reemplazar comas decimales por puntos si no hay punto
    if "," in val_str and "." not in val_str:
        val_str = val_str.replace(",", ".")
    elif "," in val_str and "." in val_str:
        # Formato miles con comas: 1,200.50
        val_str = val_str.replace(",", "")

    try:
        num = float(val_str)
        fue_modificado = (str(valor).strip() != str(num) and str(valor).strip() != original_str.strip())
        return num, fue_modificado
    except ValueError:
        return default, True


def _normalizar_fecha_vencimiento(valor: Any) -> Tuple[str, bool]:
    """
    Valida fila por fila con pandas y datetime, convirtiendo la columna
    fecha_vencimiento desde DD/MM/YYYY o YYYY-MM-DD al formato estándar YYYY-MM-DD.
    Devuelve (fecha_formateada_str, fue_modificado).
    """
    if pd.isna(valor) or valor is None:
        return "", False

    if isinstance(valor, (datetime, pd.Timestamp)):
        return valor.strftime("%Y-%m-%d"), True

    if isinstance(valor, date):
        return valor.strftime("%Y-%m-%d"), True

    val_str = str(valor).strip()
    if not val_str or val_str.lower() in ("nan", "none", "null", "nat"):
        return "", False

    parte_fecha = val_str.split(" ")[0].strip()

    # Formatos soportados explícitamente: DD/MM/YYYY, YYYY-MM-DD, DD-MM-YYYY, YYYY/MM/DD
    formatos = ["%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%Y/%m/%d", "%d/%m/%y"]
    for fmt in formatos:
        try:
            dt = datetime.strptime(parte_fecha, fmt)
            res = dt.strftime("%Y-%m-%d")
            return res, (res != val_str)
        except ValueError:
            continue

    # Validación complementaria con pandas to_datetime
    try:
        ts = pd.to_datetime(parte_fecha, dayfirst=("/" in parte_fecha), errors="coerce")
        if pd.notna(ts):
            res = ts.strftime("%Y-%m-%d")
            return res, (res != val_str)
    except Exception:
        pass

    return "", False


def _calcular_dias_vencer(fecha_val: Any, hoy: date) -> int:
    """
    Calcula los días restantes hasta el vencimiento soportando tanto
    YYYY-MM-DD como DD/MM/YYYY, objetos date y Timestamp.
    Devuelve los días reales restantes (f_venc - hoy) en lugar de 9999.
    """
    if pd.isna(fecha_val) or fecha_val is None:
        return 9999

    if isinstance(fecha_val, (datetime, pd.Timestamp)):
        return (fecha_val.date() - hoy).days

    if isinstance(fecha_val, date):
        return (fecha_val - hoy).days

    val_str = str(fecha_val).strip()
    if not val_str or val_str.lower() in ("nan", "none", "null", "nat"):
        return 9999

    parte_fecha = val_str.split(" ")[0].strip()

    # Soportar explícitamente YYYY-MM-DD y DD/MM/YYYY
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d", "%d/%m/%y"):
        try:
            dt = datetime.strptime(parte_fecha, fmt).date()
            return (dt - hoy).days
        except ValueError:
            continue

    # Fallback con pandas to_datetime
    try:
        ts = pd.to_datetime(parte_fecha, dayfirst=("/" in parte_fecha), errors="coerce")
        if pd.notna(ts):
            return (ts.date() - hoy).days
    except Exception:
        pass

    return 9999


def procesar_excel_inventario(archivo: Union[str, bytes, io.BytesIO]) -> Dict[str, int]:
    """
    Lee el archivo Excel limpiando datos sucios:
    - Filas vacías o sin código de producto.
    - Espacios en blanco innecesarios.
    - Símbolos 'S/' y formatos de texto en columnas numéricas.
    - factor_conversion vacío o 0 -> corregido a 1.
    - Si costo_paquete está vacío o es 0, imputa el costo automáticamente según
      el margen estándar de su categoría:
        * 12% Abarrotes / Aceites
        * 20% Lácteos / Bebidas / Galletas y Snacks / Conservas
        * 25% Limpieza
    
    Guarda los productos en la base de datos mediante db.guardar_productos_upsert(df)
    y devuelve un diccionario: {"procesados": int, "corregidos": int, "costos_estimados": int}.
    """
    if isinstance(archivo, bytes):
        archivo = io.BytesIO(archivo)

    try:
        df_raw = pd.read_excel(archivo, sheet_name="Inventario")
    except Exception:
        # Fallback a la primera hoja si no existe 'Inventario'
        if isinstance(archivo, io.BytesIO):
            archivo.seek(0)
        df_raw = pd.read_excel(archivo)

    # Limpiar nombres de columnas
    df_raw.columns = [str(c).strip().lower() for c in df_raw.columns]

    # Eliminar filas completamente vacías
    df_raw = df_raw.dropna(how="all")

    registros_limpios = []
    total_corregidos = 0
    total_costos_estimados = 0

    for _, row in df_raw.iterrows():
        codigo_raw = row.get("codigo")
        if pd.isna(codigo_raw):
            continue
        codigo = str(codigo_raw).strip()
        if not codigo or codigo.lower() in ("nan", "none", "null"):
            continue

        fila_fue_corregida = False

        nombre = str(row.get("nombre", "")).strip() if pd.notna(row.get("nombre")) else ""
        categoria = str(row.get("categoria", "")).strip() if pd.notna(row.get("categoria")) else "Otros"
        unidad_compra = str(row.get("unidad_compra", "Unidad")).strip() if pd.notna(row.get("unidad_compra")) else "Unidad"
        proveedor = str(row.get("proveedor", "Distribuidor General")).strip() if pd.notna(row.get("proveedor")) else "Distribuidor General"
        
        # Fecha de vencimiento validada y convertida a YYYY-MM-DD
        fecha_venc_raw = row.get("fecha_vencimiento")
        fecha_venc, fv_mod = _normalizar_fecha_vencimiento(fecha_venc_raw)
        if fv_mod:
            fila_fue_corregida = True

        # Imagen URL
        raw_img = row.get("imagen_url")
        imagen_url = str(raw_img).strip() if pd.notna(raw_img) and str(raw_img).strip().lower() not in ("nan", "none", "") else ""

        # Factor de conversión (vacío o 0 -> 1)
        raw_factor = row.get("factor_conversion")
        factor_num, f_mod = _limpiar_numero(raw_factor, default=1.0)
        factor = int(round(factor_num))
        if factor <= 0:
            factor = 1
            fila_fue_corregida = True
        elif f_mod:
            fila_fue_corregida = True

        # Precios y stocks
        precio_venta_unit, p_mod = _limpiar_numero(row.get("precio_venta_unit"), default=0.0)
        stock_actual_num, sa_mod = _limpiar_numero(row.get("stock_actual"), default=0.0)
        stock_minimo_num, sm_mod = _limpiar_numero(row.get("stock_minimo"), default=0.0)
        costo_paquete, c_mod = _limpiar_numero(row.get("costo_paquete"), default=0.0)

        if p_mod or sa_mod or sm_mod or c_mod:
            fila_fue_corregida = True

        stock_actual = int(round(stock_actual_num))
        stock_minimo = int(round(stock_minimo_num))
        # Si stock_minimo viene en 0 o nulo al importar Excel, asignar por defecto max(2, round(factor_conversion * 0.20))
        if stock_minimo <= 0:
            stock_minimo = max(2, int(round(factor * 0.20)))
            fila_fue_corregida = True

        # Imputación de costo si está vacío o es 0
        if costo_paquete <= 0 and precio_venta_unit > 0:
            cat_norm = categoria.lower().strip()
            # Margen según categoría
            margen = MARGENES_ESTANDAR_CATEGORIA.get(cat_norm, 0.20)
            costo_unit_estimado = precio_venta_unit * (1.0 - margen)
            costo_paquete = round(costo_unit_estimado * factor, 2)
            total_costos_estimados += 1
            fila_fue_corregida = True

        if fila_fue_corregida:
            total_corregidos += 1

        registros_limpios.append({
            "codigo": codigo,
            "nombre": nombre,
            "categoria": categoria,
            "unidad_compra": unidad_compra,
            "factor_conversion": factor,
            "costo_paquete": costo_paquete,
            "precio_venta_unit": precio_venta_unit,
            "stock_actual": stock_actual,
            "stock_minimo": stock_minimo,
            "fecha_vencimiento": fecha_venc,
            "proveedor": proveedor,
            "imagen_url": imagen_url,
        })

    df_limpio = pd.DataFrame(registros_limpios, columns=COLUMNAS_INVENTARIO)
    if not df_limpio.empty:
        db.guardar_productos_upsert(df_limpio)

    return {
        "procesados": len(df_limpio),
        "corregidos": total_corregidos,
        "costos_estimados": total_costos_estimados,
    }


def sugerir_siguiente_codigo() -> str:
    """
    Consulta db.obtener_productos_df(), extrae los códigos con prefijo 'P'
    seguidos de dígitos (ej. P001..P053) y devuelve el siguiente correlativo
    formateado a 3 dígitos (ej. 'P054', o 'P001' si la tabla está vacía o no hay códigos con prefijo P).
    """
    df_prod = db.obtener_productos_df()
    if df_prod.empty or "codigo" not in df_prod.columns:
        return "P001"

    max_num = 0
    for cod in df_prod["codigo"].dropna():
        cod_str = str(cod).strip()
        m = re.match(r"^[pP](\d+)$", cod_str)
        if m:
            try:
                num = int(m.group(1))
                if num > max_num:
                    max_num = num
            except ValueError:
                continue

    if max_num == 0:
        return "P001"

    siguiente = max_num + 1
    return f"P{siguiente:03d}"


def _normalizar_fila_producto(row: pd.Series) -> Dict[str, Any]:
    """Convierte una fila de productos en un diccionario con tipos nativos de Python."""
    raw_img = row.get("imagen_url")
    if pd.isna(raw_img) or raw_img is None or str(raw_img).strip().lower() in ("", "nan", "none", "null"):
        img_val = None
    else:
        img_val = str(raw_img).strip()

    def _str_limpio(val: Any, default: str = "") -> str:
        if pd.isna(val) or val is None:
            return default
        s = str(val).strip()
        return default if s.lower() in ("nan", "none", "null") else s

    def _int_limpio(val: Any, default: int = 0) -> int:
        if pd.isna(val) or val is None:
            return default
        try:
            return int(val)
        except (ValueError, TypeError):
            return default

    def _float_limpio(val: Any, default: float = 0.0) -> float:
        if pd.isna(val) or val is None:
            return default
        try:
            return float(val)
        except (ValueError, TypeError):
            return default

    return {
        "codigo": _str_limpio(row.get("codigo")),
        "nombre": _str_limpio(row.get("nombre")),
        "categoria": _str_limpio(row.get("categoria")),
        "unidad_compra": _str_limpio(row.get("unidad_compra")),
        "factor_conversion": _int_limpio(row.get("factor_conversion"), 1),
        "costo_paquete": _float_limpio(row.get("costo_paquete"), 0.0),
        "precio_venta_unit": _float_limpio(row.get("precio_venta_unit"), 0.0),
        "stock_actual": _int_limpio(row.get("stock_actual"), 0),
        "stock_minimo": _int_limpio(row.get("stock_minimo"), 0),
        "fecha_vencimiento": _str_limpio(row.get("fecha_vencimiento")),
        "proveedor": _str_limpio(row.get("proveedor")),
        "imagen_url": img_val,
    }


def obtener_producto_por_codigo(codigo: str) -> Optional[Dict[str, Any]]:
    """Devuelve el diccionario completo del producto si existe por su código, o None."""
    cod = str(codigo).strip() if codigo is not None else ""
    if not cod:
        return None

    df_prod = db.obtener_productos_df()
    if df_prod.empty or "codigo" not in df_prod.columns:
        return None

    coincidencias = df_prod[df_prod["codigo"].fillna("").astype(str).str.strip() == cod]
    if coincidencias.empty:
        return None

    return _normalizar_fila_producto(coincidencias.iloc[0])


def buscar_productos_coincidencias(texto: str) -> pd.DataFrame:
    """
    Filtra productos cuyo nombre o codigo contenga texto (insensible a mayúsculas).
    """
    df_prod = db.obtener_productos_df()
    if df_prod.empty:
        return df_prod

    q = str(texto).strip().lower() if texto is not None else ""
    if not q:
        return df_prod.reset_index(drop=True)

    mask_nombre = df_prod["nombre"].fillna("").astype(str).str.lower().str.contains(q, regex=False, na=False)
    mask_codigo = df_prod["codigo"].fillna("").astype(str).str.lower().str.contains(q, regex=False, na=False)
    return df_prod[mask_nombre | mask_codigo].reset_index(drop=True)


def _validar_y_preparar_producto(
    codigo: str,
    nombre: str,
    categoria: str,
    unidad_compra: str,
    factor_conversion: int,
    costo_paquete: float,
    precio_venta_unit: float,
    stock_actual: int,
    stock_minimo: Optional[int],
    fecha_vencimiento: Any,
    proveedor: str = "Distribuidor General",
    imagen_url: str = "",
) -> Tuple[bool, Union[Dict[str, Any], str]]:
    """Valida reglas comerciales y normaliza los 12 campos de un producto."""
    cod = str(codigo).strip() if codigo is not None else ""
    if not cod:
        return False, "El código del producto no puede estar vacío."

    nom = str(nombre).strip() if nombre is not None else ""
    if not nom:
        return False, "El nombre del producto no puede estar vacío."

    try:
        factor = int(factor_conversion)
    except (ValueError, TypeError):
        return False, "El factor de conversión debe ser un número entero válido."
    if factor < 1:
        return False, "El factor de conversión debe ser mayor o igual a 1."

    try:
        costo_paq = float(costo_paquete)
    except (ValueError, TypeError):
        return False, "El costo por paquete debe ser un número válido."
    if costo_paq <= 0:
        return False, "El costo por paquete debe ser mayor a 0."

    try:
        precio_vta = float(precio_venta_unit)
    except (ValueError, TypeError):
        return False, "El precio de venta unitario debe ser un número válido."
    if precio_vta <= 0:
        return False, "El precio de venta unitario debe ser mayor a 0."

    costo_unit = costo_paq / factor
    if precio_vta <= costo_unit:
        return False, (
            f"El precio de venta unitario (S/ {precio_vta:.2f}) debe ser mayor al "
            f"costo unitario (S/ {costo_unit:.2f})."
        )

    try:
        stock_act = int(stock_actual) if stock_actual is not None and not pd.isna(stock_actual) else 0
    except (ValueError, TypeError):
        stock_act = 0
    if stock_act < 0:
        return False, "El stock actual no puede ser negativo."

    if stock_minimo is None or pd.isna(stock_minimo):
        stock_min = max(2, int(round(factor * 0.20)))
    else:
        try:
            stock_min_val = int(stock_minimo)
            stock_min = stock_min_val if stock_min_val > 0 else max(2, int(round(factor * 0.20)))
        except (ValueError, TypeError):
            stock_min = max(2, int(round(factor * 0.20)))

    fecha_venc_norm, _ = _normalizar_fecha_vencimiento(fecha_vencimiento)

    cat_str = str(categoria).strip() if categoria and str(categoria).strip() else "Otros"
    unid_str = str(unidad_compra).strip() if unidad_compra and str(unidad_compra).strip() else "Unidad"
    prov_str = str(proveedor).strip() if proveedor and str(proveedor).strip() else "Distribuidor General"
    img_str = str(imagen_url).strip() if imagen_url and str(imagen_url).strip().lower() not in ("nan", "none", "null") else ""

    return True, {
        "codigo": cod,
        "nombre": nom,
        "categoria": cat_str,
        "unidad_compra": unid_str,
        "factor_conversion": factor,
        "costo_paquete": round(costo_paq, 2),
        "precio_venta_unit": round(precio_vta, 2),
        "stock_actual": stock_act,
        "stock_minimo": stock_min,
        "fecha_vencimiento": fecha_venc_norm,
        "proveedor": prov_str,
        "imagen_url": img_str,
    }


def registrar_producto_manual(
    codigo: str,
    nombre: str,
    categoria: str,
    unidad_compra: str,
    factor_conversion: int,
    costo_paquete: float,
    precio_venta_unit: float,
    stock_actual: int,
    stock_minimo: Optional[int],
    fecha_vencimiento: Any,
    proveedor: str = "Distribuidor General",
    imagen_url: str = "",
) -> Tuple[bool, str]:
    """
    Registra o actualiza un producto individualmente desde el formulario web:
    - Valida que codigo y nombre no estén vacíos.
    - Valida que factor_conversion >= 1, costo_paquete > 0, precio_venta_unit > 0.
    - Valida que precio_venta_unit sea mayor al costo unitario (costo_paquete / factor_conversion).
    - Si stock_minimo es None o <= 0, asigna max(2, round(factor_conversion * 0.20)).
    - Convierte fecha_vencimiento (date, YYYY-MM-DD o DD/MM/YYYY) al formato estándar YYYY-MM-DD.
    - Construye un DataFrame de 1 fila con las 12 columnas exactas de productos y llama a db.guardar_productos_upsert(df).
    - Devuelve (True, f"Producto {codigo} - {nombre} guardado correctamente.") o (False, "Mensaje de error específico").
    """
    ok, resultado = _validar_y_preparar_producto(
        codigo=codigo,
        nombre=nombre,
        categoria=categoria,
        unidad_compra=unidad_compra,
        factor_conversion=factor_conversion,
        costo_paquete=costo_paquete,
        precio_venta_unit=precio_venta_unit,
        stock_actual=stock_actual,
        stock_minimo=stock_minimo,
        fecha_vencimiento=fecha_vencimiento,
        proveedor=proveedor,
        imagen_url=imagen_url,
    )
    if not ok:
        return False, str(resultado)

    datos = resultado  # type: ignore[assignment]
    df_nuevo = pd.DataFrame([datos], columns=COLUMNAS_INVENTARIO)

    try:
        db.guardar_productos_upsert(df_nuevo)
    except Exception as e:
        return False, f"Error al guardar en la base de datos: {e}"

    return True, f"Producto {datos['codigo']} - {datos['nombre']} guardado correctamente."


def crear_producto_nuevo(
    codigo: str,
    nombre: str,
    categoria: str,
    unidad_compra: str,
    factor_conversion: int,
    costo_paquete: float,
    precio_venta_unit: float,
    stock_actual: int,
    stock_minimo: Optional[int] = None,
    fecha_vencimiento: Any = "",
    proveedor: str = "Distribuidor General",
    imagen_url: str = "",
) -> Tuple[bool, str]:
    """
    Crea un producto nuevo validando que su código NO exista aún en 'productos',
    lo inserta y registra el alta en el historial de auditoría.
    """
    ok, resultado = _validar_y_preparar_producto(
        codigo=codigo,
        nombre=nombre,
        categoria=categoria,
        unidad_compra=unidad_compra,
        factor_conversion=factor_conversion,
        costo_paquete=costo_paquete,
        precio_venta_unit=precio_venta_unit,
        stock_actual=stock_actual,
        stock_minimo=stock_minimo,
        fecha_vencimiento=fecha_vencimiento,
        proveedor=proveedor,
        imagen_url=imagen_url,
    )
    if not ok:
        return False, str(resultado)

    datos = resultado  # type: ignore[assignment]
    if obtener_producto_por_codigo(datos["codigo"]) is not None:
        return False, f"El producto con código '{datos['codigo']}' ya existe en el inventario."

    df_nuevo = pd.DataFrame([datos], columns=COLUMNAS_INVENTARIO)
    try:
        db.guardar_productos_upsert(df_nuevo)
        db.registrar_cambio_inventario(
            codigo_producto=datos["codigo"],
            nombre_producto=datos["nombre"],
            accion="CREACION",
            resumen_cambio=f"Creación de nuevo producto {datos['codigo']} - {datos['nombre']}",
            estado_anterior_json="{}",
            estado_nuevo_json=datos,
        )
    except Exception as e:
        return False, f"Error al crear el producto: {e}"

    return True, f"Producto {datos['codigo']} - {datos['nombre']} creado correctamente."


def actualizar_producto_existente(
    codigo: str,
    nombre: str,
    categoria: str,
    unidad_compra: str,
    factor_conversion: int,
    costo_paquete: float,
    precio_venta_unit: float,
    stock_actual: int,
    stock_minimo: Optional[int] = None,
    fecha_vencimiento: Any = "",
    proveedor: str = "Distribuidor General",
    imagen_url: str = "",
) -> Tuple[bool, str]:
    """
    Actualiza un producto existente validando que su código SÍ exista en 'productos',
    guardando su estado previo y registrando la modificación en el historial de auditoría.
    """
    ok, resultado = _validar_y_preparar_producto(
        codigo=codigo,
        nombre=nombre,
        categoria=categoria,
        unidad_compra=unidad_compra,
        factor_conversion=factor_conversion,
        costo_paquete=costo_paquete,
        precio_venta_unit=precio_venta_unit,
        stock_actual=stock_actual,
        stock_minimo=stock_minimo,
        fecha_vencimiento=fecha_vencimiento,
        proveedor=proveedor,
        imagen_url=imagen_url,
    )
    if not ok:
        return False, str(resultado)

    datos = resultado  # type: ignore[assignment]
    estado_previo = obtener_producto_por_codigo(datos["codigo"])
    if estado_previo is None:
        return False, f"El producto con código '{datos['codigo']}' no existe. No se puede actualizar."

    estado_nuevo = dict(datos)
    if not estado_nuevo.get("imagen_url") and estado_previo.get("imagen_url"):
        estado_nuevo["imagen_url"] = estado_previo["imagen_url"]

    cambios = []
    for campo in COLUMNAS_INVENTARIO:
        if campo == "codigo":
            continue
        val_ant = estado_previo.get(campo)
        val_nvo = estado_nuevo.get(campo)
        if str(val_ant or "") != str(val_nvo or ""):
            cambios.append(f"{campo}: '{val_ant}' -> '{val_nvo}'")
    resumen = (
        "Campos modificados: " + "; ".join(cambios)
        if cambios
        else f"Actualización de producto {datos['codigo']} sin cambios de valores"
    )

    df_actualizado = pd.DataFrame([datos], columns=COLUMNAS_INVENTARIO)
    try:
        db.guardar_productos_upsert(df_actualizado)
        db.registrar_cambio_inventario(
            codigo_producto=datos["codigo"],
            nombre_producto=datos["nombre"],
            accion="ACTUALIZACION",
            resumen_cambio=resumen,
            estado_anterior_json=estado_previo,
            estado_nuevo_json=estado_nuevo,
        )
    except Exception as e:
        return False, f"Error al actualizar el producto: {e}"

    return True, f"Producto {datos['codigo']} - {datos['nombre']} actualizado correctamente."


def obtener_historial_cambios() -> pd.DataFrame:
    """Devuelve el historial de cambios de inventario mediante db.obtener_historial_cambios_df()."""
    return db.obtener_historial_cambios_df()


def revertir_cambio_inventario(cambio_id: int) -> Tuple[bool, str]:
    """
    Revierte un cambio de inventario registrado en 'historial_cambios_inventario'
    si aún no ha sido revertido (revertido == 0), restaurando el snapshot anterior.
    """
    df_hist = db.obtener_historial_cambios_df()
    if df_hist.empty or "id" not in df_hist.columns:
        return False, f"No se encontró el cambio de inventario #{cambio_id}."

    fila_df = df_hist[df_hist["id"] == int(cambio_id)]
    if fila_df.empty:
        return False, f"No se encontró el cambio de inventario #{cambio_id}."

    row = fila_df.iloc[0]
    if int(row.get("revertido", 0)) != 0:
        return False, f"El cambio #{cambio_id} ya fue revertido anteriormente."

    codigo_prod = str(row.get("codigo_producto", "")).strip()
    accion = str(row.get("accion", "")).strip().upper()
    raw_anterior = row.get("estado_anterior_json", "")

    if accion == "CREACION":
        snapshot: Dict[str, Any] = {"codigo": codigo_prod, "accion": "CREACION"}
    else:
        try:
            snapshot = json.loads(raw_anterior) if raw_anterior else {}
        except (json.JSONDecodeError, TypeError):
            snapshot = {}

        if not isinstance(snapshot, dict) or not snapshot:
            return False, f"El cambio #{cambio_id} no cuenta con un estado anterior válido para revertir."

        snapshot = dict(snapshot)
        if not snapshot.get("codigo"):
            snapshot["codigo"] = codigo_prod
        snapshot.pop("accion", None)

    try:
        db.restaurar_producto_snapshot(snapshot)
        db.marcar_cambio_revertido(int(cambio_id))
    except Exception as e:
        return False, f"No se pudo revertir el cambio #{cambio_id}: {e}"

    return True, f"Cambio #{cambio_id} ({accion}) del producto '{codigo_prod}' revertido correctamente."


# =====================================================================
# 3. REGLAS DE NEGOCIO Y OPERACIÓN DIARIA
# =====================================================================

def registrar_compra_mercaderia(
    codigo: str,
    cajas_compradas: int,
    nuevo_costo_paquete: float,
) -> Tuple[int, str]:
    """
    Calcula el Costo Promedio Ponderado (CPP) entre el inventario actual y las
    nuevas unidades que ingresan (cajas_compradas * factor_conversion).
    Actualiza el costo y stock en base de datos.
    
    Devuelve: (nuevo_stock, alerta_margen_str).
    """
    df_prod = db.obtener_productos_df()
    prod = df_prod[df_prod["codigo"] == str(codigo).strip()]
    if prod.empty:
        raise ValueError(f"Producto con código '{codigo}' no existe.")

    row = prod.iloc[0]
    stock_actual = int(row["stock_actual"])
    factor = int(row["factor_conversion"]) if int(row["factor_conversion"]) > 0 else 1
    costo_paquete_actual = float(row["costo_paquete"])
    precio_venta_unit = float(row["precio_venta_unit"])

    costo_unit_actual = costo_paquete_actual / factor
    unidades_nuevas = int(cajas_compradas) * factor
    nuevo_stock = stock_actual + unidades_nuevas

    valor_previo = stock_actual * costo_unit_actual
    valor_compra = float(cajas_compradas) * float(nuevo_costo_paquete)

    if nuevo_stock > 0:
        costo_unit_ponderado = (valor_previo + valor_compra) / nuevo_stock
    else:
        costo_unit_ponderado = float(nuevo_costo_paquete) / factor

    nuevo_costo_paquete_ponderado = round(costo_unit_ponderado * factor, 2)
    db.registrar_compra_reposicion(str(codigo).strip(), nuevo_costo_paquete_ponderado, nuevo_stock)

    # Evaluación de margen en lenguaje cotidiano para la dueña
    if precio_venta_unit <= 0:
        alerta_margen = (
            f"Ojo: Este producto todavía no tiene precio de venta. "
            f"Cada unidad le costó S/ {costo_unit_ponderado:.2f}; póngale un precio para empezar a ganar."
        )
    else:
        margen = (precio_venta_unit - costo_unit_ponderado) / precio_venta_unit
        margen_pct = margen * 100
        ganancia_unit = precio_venta_unit - costo_unit_ponderado
        if precio_venta_unit < costo_unit_ponderado:
            alerta_margen = (
                f"¡Cuidado, está perdiendo plata! Cada unidad le costó S/ {costo_unit_ponderado:.2f} "
                f"y la está vendiendo a S/ {precio_venta_unit:.2f} "
                f"(pierde S/ {abs(ganancia_unit):.2f} por unidad). Conviene subir el precio."
            )
        elif margen < 0.15:
            alerta_margen = (
                f"Ganancia bajita ({margen_pct:.1f}%): cada unidad le costó S/ {costo_unit_ponderado:.2f}, "
                f"la vende a S/ {precio_venta_unit:.2f} y gana S/ {ganancia_unit:.2f} por unidad. "
                f"Conviene subir un poquito el precio."
            )
        else:
            alerta_margen = (
                f"Buena ganancia ({margen_pct:.1f}%): cada unidad le costó S/ {costo_unit_ponderado:.2f}, "
                f"la vende a S/ {precio_venta_unit:.2f} y gana S/ {ganancia_unit:.2f} por unidad."
            )

    return nuevo_stock, alerta_margen


def cambiar_precio_publico(codigo: str, nuevo_precio: float) -> bool:
    """
    Valida que el nuevo precio sea estrictamente mayor al costo unitario del producto.
    Si cumple, actualiza el precio con db.actualizar_precio_venta(codigo, nuevo_precio).
    Si no cumple, levanta ValueError con el detalle del costo.
    """
    df_prod = db.obtener_productos_df()
    prod = df_prod[df_prod["codigo"] == str(codigo).strip()]
    if prod.empty:
        raise ValueError(f"Producto con código '{codigo}' no encontrado.")

    row = prod.iloc[0]
    factor = int(row["factor_conversion"]) if int(row["factor_conversion"]) > 0 else 1
    costo_unit = float(row["costo_paquete"]) / factor

    nuevo_precio = float(nuevo_precio)
    if nuevo_precio <= costo_unit:
        raise ValueError(
            f"El nuevo precio (S/ {nuevo_precio:.2f}) no cubre el costo unitario "
            f"(S/ {costo_unit:.2f}). La política comercial exige precio > costo."
        )

    db.actualizar_precio_venta(str(codigo).strip(), nuevo_precio)
    return True


def reportar_merma_producto(codigo: str, cantidad: int, motivo: str) -> float:
    """
    Descuenta del inventario las unidades dañadas/vencidas, calcula la pérdida económica
    a costo unitario y registra el evento en db.registrar_merma.
    Devuelve la pérdida total calculada en Soles.
    """
    df_prod = db.obtener_productos_df()
    prod = df_prod[df_prod["codigo"] == str(codigo).strip()]
    if prod.empty:
        raise ValueError(f"Producto con código '{codigo}' no existe.")

    row = prod.iloc[0]
    nombre = row["nombre"]
    stock_actual = int(row["stock_actual"])
    factor = int(row["factor_conversion"]) if int(row["factor_conversion"]) > 0 else 1
    costo_unit = float(row["costo_paquete"]) / factor
    cantidad = int(cantidad)

    if cantidad <= 0:
        raise ValueError("La cantidad de unidades perdidas debe ser mayor a 0.")
    if cantidad > stock_actual:
        raise ValueError(
            f"No puedes anotar {cantidad} unidad(es) perdidas de '{nombre}' "
            f"porque solo quedan {stock_actual} unidad(es) disponibles en tienda."
        )

    perdida_soles = round(costo_unit * cantidad, 2)

    db.descontar_stock(str(codigo).strip(), cantidad)
    db.registrar_merma(
        codigo=str(codigo).strip(),
        nombre=nombre,
        cantidad=cantidad,
        motivo=motivo,
        perdida_soles=perdida_soles,
    )
    return perdida_soles


def liberar_reservas_vencidas() -> int:
    """
    Revisa la tabla de pedidos.
    Para cada pedido en estado 'Reservado' sin código de confirmación Yape donde hayan
    transcurrido más de 40 minutos desde fecha_creacion:
    - Devuelve las unidades reservadas a stock_actual con db.devolver_stock.
    - Cambia el estado del pedido a 'Expirado' con db.actualizar_estado_pedido.
    
    Devuelve la cantidad de pedidos expirados liberados.
    """
    pedidos_df = db.obtener_pedidos_df()
    if pedidos_df.empty:
        return 0

    ahora = datetime.now()
    liberados = 0

    for _, row in pedidos_df.iterrows():
        estado = str(row.get("estado", "")).strip()
        if estado != "Reservado":
            continue

        codigo_yape = str(row.get("codigo_yape", "")).strip()
        # Se considera sin Yape si está vacío o 'nan'/'none'
        tiene_yape = bool(codigo_yape and codigo_yape.lower() not in ("nan", "none", ""))
        if tiene_yape:
            continue

        fecha_str = str(row.get("fecha_creacion", "")).strip()
        try:
            fecha_dt = datetime.strptime(fecha_str, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            try:
                fecha_dt = pd.to_datetime(fecha_str).to_pydatetime()
            except Exception:
                continue

        minutos_pasados = (ahora - fecha_dt).total_seconds() / 60.0
        if minutos_pasados > 40.0:
            pedido_id = int(row["id"])
            detalle_json = row.get("detalle_json", "[]")
            try:
                items = json.loads(detalle_json)
                for item in items:
                    cod = str(item.get("codigo", "")).strip()
                    cant = int(item.get("cantidad", 0))
                    if cod and cant > 0:
                        db.devolver_stock(cod, cant)
            except Exception:
                pass

            db.actualizar_estado_pedido(pedido_id, "Expirado")
            liberados += 1

    return liberados


# =====================================================================
# 4. PANELES DE CONTROL: INGENIERÍA INDUSTRIAL Y CATÁLOGO
# =====================================================================

def obtener_panel_dueno() -> pd.DataFrame:
    """
    Ejecuta primero liberar_reservas_vencidas().
    Calcula para cada producto:
    - costo_unitario: costo_paquete / factor_conversion.
    - valor_inventario: stock_actual * costo_unitario.
    - margen_pct: ((precio_venta_unit - costo_unitario) / precio_venta_unit) * 100.
    - precio_sugerido: precio de venta necesario para obtener un margen del 15% (costo_unitario / 0.85).
    - dias_vencer: días calendario hasta fecha_vencimiento.
    - estado_vencimiento: 'VENCIDO' (si < 0), 'Oferta FEFO (<=10d)' (si 0..10), 'Vigente' (si > 10).
    - rop híbrido y stock_seguridad:
        * Si tiene menos de 7 días distintos con ventas: usa stock_minimo como punto referencial.
        * Si tiene 7 o más días distintos con ventas:
            Stock_Seguridad = (D_max * L_max) - (D_prom * L_prom)
            ROP_dinamico = (D_prom * L_prom) + Stock_Seguridad
    - estado_stock: 'REPONER URGENTE' si stock_actual <= rop, sino 'Normal'.
    """
    liberar_reservas_vencidas()

    df = db.obtener_productos_df()
    if df.empty:
        columnas_panel = COLUMNAS_INVENTARIO + [
            "costo_unitario", "valor_inventario", "margen_pct", "precio_sugerido",
            "dias_vencer", "estado_vencimiento", "rop", "stock_seguridad", "estado_stock"
        ]
        return pd.DataFrame(columns=columnas_panel)

    hoy = datetime.now().date()

    # Pre-cargar proveedores para obtener lead time
    df_prov = db.obtener_proveedores_df()
    lead_times = {}
    if not df_prov.empty:
        lead_times = dict(zip(df_prov["nombre"], df_prov["lead_time_dias"]))

    # Pre-cargar ventas para cálculo de ROP histórico
    df_ventas = db.obtener_ventas_df()
    ventas_por_producto = {}
    if not df_ventas.empty and "codigo_producto" in df_ventas.columns:
        df_ventas["fecha_dt"] = pd.to_datetime(df_ventas["fecha"], errors="coerce")
        df_ventas["fecha_dia"] = df_ventas["fecha_dt"].dt.date
        for cod, group in df_ventas.groupby("codigo_producto"):
            ventas_por_producto[str(cod)] = group

    costos_unitarios = []
    valores_inventario = []
    margenes_pct = []
    precios_sugeridos = []
    dias_vencer_lista = []
    estados_vencimiento = []
    rops = []
    stocks_seguridad = []
    estados_stock = []

    for _, row in df.iterrows():
        cod = str(row["codigo"]).strip()
        factor = int(row["factor_conversion"]) if int(row["factor_conversion"]) > 0 else 1
        costo_paq = float(row["costo_paquete"])
        precio_vta = float(row["precio_venta_unit"])
        stock_act = int(row["stock_actual"])
        stock_min = int(row["stock_minimo"]) if pd.notna(row["stock_minimo"]) else 0
        prov = str(row.get("proveedor", ""))

        # 1. Costo unitario y valor inventario
        costo_unit = round(costo_paq / factor, 2)
        val_inv = round(stock_act * costo_unit, 2)
        costos_unitarios.append(costo_unit)
        valores_inventario.append(val_inv)

        # 2. Margen comercial y precio sugerido (15% de margen sobre venta)
        if precio_vta > 0:
            m_pct = round(((precio_vta - costo_unit) / precio_vta) * 100, 2)
        else:
            m_pct = 0.0
        margenes_pct.append(m_pct)

        p_sug = round(costo_unit / 0.85, 2) if costo_unit > 0 else precio_vta
        precios_sugeridos.append(p_sug)

        # 3. Vencimiento FEFO (soporta tanto YYYY-MM-DD como DD/MM/YYYY)
        dias = _calcular_dias_vencer(row.get("fecha_vencimiento"), hoy)
        dias_vencer_lista.append(dias)

        if dias < 0:
            est_venc = "VENCIDO"
        elif 0 <= dias <= 10:
            est_venc = "Oferta FEFO (<=10d)"
        else:
            est_venc = "Vigente"
        estados_vencimiento.append(est_venc)

        # 4. Cálculo Híbrido de ROP y Stock de Seguridad
        ventas_prod = ventas_por_producto.get(cod)
        stock_min_ref = stock_min if stock_min > 0 else max(2, int(round(factor * 0.20)))

        L_prom = float(lead_times.get(prov, 2))
        if L_prom <= 0:
            L_prom = 2.0
        L_max = L_prom + 1.0

        if ventas_prod is None or ventas_prod.empty:
            dias_distintos = 0
        else:
            ventas_diarias = ventas_prod.dropna(subset=["fecha_dia"]).groupby("fecha_dia")["cantidad"].sum()
            dias_distintos = len(ventas_diarias)

        if dias_distintos < 7:
            # Menos de 7 días distintos con ventas: punto de reposición referencial
            rop = stock_min_ref
            stock_seguridad = max(2, int(round(factor * 0.20)))
        else:
            # 7 o más días con ventas registradas: ROP dinámico y Stock de Seguridad
            D_prom = float(ventas_diarias.mean())
            D_max = float(ventas_diarias.max())
            stock_seguridad_calc = (D_max * L_max) - (D_prom * L_prom)
            stock_seguridad = max(0, int(round(stock_seguridad_calc)))
            rop_dinamico_calc = (D_prom * L_prom) + stock_seguridad_calc
            rop = max(1, int(round(rop_dinamico_calc)))

        rops.append(rop)
        stocks_seguridad.append(stock_seguridad)

        # 5. Estado de Stock (usando el ROP efectivo)
        if stock_act <= rop:
            est_stock = "REPONER URGENTE"
        else:
            est_stock = "Normal"
        estados_stock.append(est_stock)

    df["costo_unitario"] = costos_unitarios
    df["valor_inventario"] = valores_inventario
    df["margen_pct"] = margenes_pct
    df["precio_sugerido"] = precios_sugeridos
    df["dias_vencer"] = dias_vencer_lista
    df["estado_vencimiento"] = estados_vencimiento
    df["rop"] = rops
    df["stock_seguridad"] = stocks_seguridad
    df["estado_stock"] = estados_stock

    return df


def obtener_catalogo_cliente() -> pd.DataFrame:
    """
    Ejecuta primero liberar_reservas_vencidas().
    Filtra stock_actual > 0 y dias_vencer >= 0 (oculta productos vencidos y agotados).
    Oculta información de costos y márgenes.
    Si 0 <= dias_vencer <= 10, aplica descuento FEFO del 20%:
      precio_final = round(precio_venta_unit * 0.80, 2), en_oferta = True
    Sino:
      precio_final = precio_venta_unit, en_oferta = False
    """
    df_panel = obtener_panel_dueno()
    if df_panel.empty:
        return pd.DataFrame(columns=[
            "codigo", "nombre", "categoria", "unidad_compra", "precio_venta_unit",
            "precio_final", "en_oferta", "stock_actual", "imagen_url"
        ])

    # Filtrar productos disponibles y no vencidos
    disp = df_panel[(df_panel["stock_actual"] > 0) & (df_panel["dias_vencer"] >= 0)].copy()

    precios_finales = []
    en_ofertas = []

    for _, row in disp.iterrows():
        dias = row["dias_vencer"]
        p_base = float(row["precio_venta_unit"])

        if 0 <= dias <= 10:
            p_final = round(p_base * 0.80, 2)
            oferta = True
        else:
            p_final = round(p_base, 2)
            oferta = False

        precios_finales.append(p_final)
        en_ofertas.append(oferta)

    disp["precio_final"] = precios_finales
    disp["en_oferta"] = en_ofertas

    # Columnas cliente (oculta costos y márgenes)
    cols_cliente = [
        "codigo",
        "nombre",
        "categoria",
        "unidad_compra",
        "precio_venta_unit",
        "precio_final",
        "en_oferta",
        "stock_actual",
        "imagen_url",
    ]
    return disp[[c for c in cols_cliente if c in disp.columns]].reset_index(drop=True)


# =====================================================================
# 5. PEDIDOS WEB Y ATENCIÓN A CLIENTES
# =====================================================================

def crear_pedido_cliente(
    nombre: str,
    whatsapp: str,
    carrito: List[Dict[str, Any]],
    codigo_yape: str = "",
    telefono_bodega: str = "51959330961",
    metodo_pago: str = "Efectivo",
    billete_pago: float = 0.0,
) -> Tuple[bool, Union[Dict[str, Any], str]]:
    """
    Valida el stock de cada ítem en carrito ([{"codigo", "nombre", "cantidad", "precio_unit"}]).
    Si hay stock suficiente:
    - Descuenta las unidades reservadas con db.descontar_stock.
    - Registra el pedido en db.registrar_pedido con hora actual, límite de 40 min,
      metodo_pago y billete_pago.
    - Si metodo_pago == 'Efectivo' y billete_pago > total, calcula el vuelto.
    - Genera el enlace wa.me/{telefono_bodega}?text=... con el resumen formal.
    - Devuelve: (True, {"id", "hora_limite", "total", "metodo_pago", "billete_pago", "vuelto", "link_whatsapp"}).
    
    Si falla cualquier validación:
    - Devuelve: (False, mensaje_error).
    """
    if not carrito:
        return False, "El carrito de compras está vacío."

    df_prod = db.obtener_productos_df()
    prod_map = {str(row["codigo"]).strip(): row for _, row in df_prod.iterrows()}

    # Validación integral de stock
    for item in carrito:
        cod = str(item.get("codigo", "")).strip()
        cant = int(item.get("cantidad", 0))
        if cant <= 0:
            return False, f"La cantidad para el producto '{cod}' debe ser mayor a cero."
        if cod not in prod_map:
            return False, f"El producto con código '{cod}' no existe en el catálogo."

        stock_disp = int(prod_map[cod]["stock_actual"])
        if stock_disp < cant:
            nombre_item = item.get("nombre", prod_map[cod]["nombre"])
            return False, (
                f"Stock insuficiente para '{nombre_item}'. "
                f"Disponible: {stock_disp}, Solicitado: {cant}."
            )

    # Descontar stock reservado
    for item in carrito:
        cod = str(item.get("codigo", "")).strip()
        cant = int(item.get("cantidad", 0))
        db.descontar_stock(cod, cant)

    ahora = datetime.now()
    fecha_creacion_str = ahora.strftime("%Y-%m-%d %H:%M:%S")
    hora_limite_str = (ahora + timedelta(minutes=40)).strftime("%H:%M")

    total = sum(float(item.get("cantidad", 0)) * float(item.get("precio_unit", 0.0)) for item in carrito)
    total = round(total, 2)

    metodo_str = str(metodo_pago).strip() if metodo_pago and str(metodo_pago).strip() else "Efectivo"
    if metodo_str.lower() == "yape":
        metodo_str = "Yape"
    elif metodo_str.lower() == "efectivo":
        metodo_str = "Efectivo"

    try:
        billete_float = round(float(billete_pago), 2) if billete_pago is not None else 0.0
    except (ValueError, TypeError):
        billete_float = 0.0

    if billete_float <= 0:
        billete_float = 0.0
        vuelto = 0.0
    elif metodo_str == "Efectivo" and billete_float > total:
        vuelto = round(billete_float - total, 2)
    else:
        vuelto = 0.0

    resumen_items_str = ", ".join(
        f"{item.get('cantidad')}x {item.get('nombre', item.get('codigo'))}" for item in carrito
    )
    detalle_json_str = json.dumps(carrito, ensure_ascii=False)
    codigo_yape_limpio = str(codigo_yape).strip() if codigo_yape is not None else ""

    pedido_id = db.registrar_pedido(
        fecha_creacion=fecha_creacion_str,
        cliente=str(nombre).strip(),
        whatsapp=str(whatsapp).strip(),
        resumen_items=resumen_items_str,
        detalle_json=detalle_json_str,
        total=total,
        codigo_yape=codigo_yape_limpio,
        metodo_pago=metodo_str,
        billete_pago=billete_float,
    )

    # Armar mensaje para WhatsApp
    lineas_items = "\n".join(
        f"  • {item.get('cantidad')}x {item.get('nombre', item.get('codigo'))} (S/ {float(item.get('precio_unit', 0)):.2f})"
        for item in carrito
    )
    if metodo_str == "Yape":
        yape_detalle = (
            f"\n📲 *Código Yape:* {codigo_yape_limpio}"
            if codigo_yape_limpio
            else "\n⏳ *Pago:* Pendiente de confirmar (40 min de reserva)"
        )
        pago_info = f"\n💳 *Método de Pago:* {metodo_str}{yape_detalle}"
    else:
        pago_info = (
            f"\n💳 *Método de Pago:* {metodo_str}"
            f"\n💵 *Paga con:* S/ {billete_float:.2f}"
            f"\n🪙 *Vuelto:* S/ {vuelto:.2f}"
        )
        if codigo_yape_limpio:
            pago_info += f"\n📲 *Código Yape:* {codigo_yape_limpio}"
        else:
            pago_info += "\n⏳ *Reserva:* 40 minutos para recojo"

    mensaje_whatsapp = (
        f"🛒 *NUEVO PEDIDO WEB #{pedido_id} - BODEGA EXPRESS*\n\n"
        f"👤 *Cliente:* {nombre.strip()}\n"
        f"📱 *Teléfono:* {whatsapp.strip()}\n\n"
        f"📋 *Detalle del Pedido:*\n{lineas_items}\n\n"
        f"💰 *TOTAL A PAGAR: S/ {total:.2f}*{pago_info}\n"
        f"⏰ *Hora Límite de Reserva:* {hora_limite_str}\n\n"
        f"Por favor confirmar recepción del pedido. ¡Muchas gracias!"
    )

    link_wa = f"https://wa.me/{telefono_bodega}?text={urllib.parse.quote(mensaje_whatsapp)}"

    resultado = {
        "id": pedido_id,
        "hora_limite": hora_limite_str,
        "total": total,
        "metodo_pago": metodo_str,
        "billete_pago": billete_float,
        "vuelto": vuelto,
        "link_whatsapp": link_wa,
    }
    return True, resultado


def gestionar_pedido_duena(
    pedido_id: int,
    accion: str,
    metodo_pago_real: Optional[str] = None,
    dni_fiado: str = "",
    nombre_fiado: str = "",
) -> Union[bool, Dict[str, Any]]:
    """
    Gestiona el flujo de un pedido desde la perspectiva de la dueña:
    - Si accion == 'Entregado':
      Confirma o actualiza el método de pago definitivo ('Efectivo', 'Yape' o 'Fiado').
      Si es 'Fiado', exige DNI de 8 dígitos numéricos y registra la deuda.
      Registra cada ítem en db.registrar_venta con el método definitivo,
      cambia estado a 'Entregado', emite la boleta con origen='Pedido Web'
      y devuelve un diccionario con 'ok', 'pedido_id', 'estado', 'metodo_pago',
      'deuda_fiado_actual' y 'boleta'.
    - Si accion == 'Cancelado':
      Devuelve las unidades al inventario con db.devolver_stock y cambia estado a 'Cancelado'.
    """
    df_pedidos = db.obtener_pedidos_df()
    pedido = df_pedidos[df_pedidos["id"] == int(pedido_id)]
    if pedido.empty:
        raise ValueError(f"Pedido #{pedido_id} no encontrado.")

    row = pedido.iloc[0]
    estado_actual = row["estado"]
    if estado_actual in ("Entregado", "Cancelado"):
        raise ValueError(f"El pedido #{pedido_id} ya se encuentra en estado '{estado_actual}'.")

    detalle_json = row.get("detalle_json", "[]")
    try:
        items = json.loads(detalle_json) if detalle_json else []
    except (json.JSONDecodeError, TypeError):
        items = []

    accion_norm = str(accion).strip().capitalize()

    if accion_norm == "Entregado":
        metodos_permitidos = {"efectivo": "Efectivo", "yape": "Yape", "fiado": "Fiado"}
        metodo_real_str = str(metodo_pago_real).strip() if metodo_pago_real is not None else ""
        if metodo_real_str:
            clave_metodo = metodo_real_str.lower()
            if clave_metodo not in metodos_permitidos:
                raise ValueError(
                    f"Método de pago '{metodo_pago_real}' no permitido. "
                    "Utilice 'Efectivo', 'Yape' o 'Fiado'."
                )
            metodo_definitivo = metodos_permitidos[clave_metodo]
        else:
            raw_metodo = row.get("metodo_pago")
            metodo_guardado = (
                str(raw_metodo).strip()
                if raw_metodo is not None
                and pd.notna(raw_metodo)
                and str(raw_metodo).strip().lower() not in ("", "nan", "none", "null")
                else ""
            )
            if metodo_guardado:
                metodo_definitivo = metodos_permitidos.get(metodo_guardado.lower(), metodo_guardado)
            else:
                codigo_yape = str(row.get("codigo_yape", "")).strip()
                tiene_yape = bool(codigo_yape and codigo_yape.lower() not in ("nan", "none", ""))
                metodo_definitivo = "Yape" if tiene_yape else "Efectivo"

        items_norm: List[Tuple[str, str, int, float, float]] = []
        total_items = 0.0
        for item in items:
            cod = str(item.get("codigo", "")).strip()
            nom = str(item.get("nombre", "")).strip()
            cant = int(item.get("cantidad", 0))
            p_unit = float(item.get("precio_unit", 0.0))
            tot_item = round(cant * p_unit, 2)
            total_items += tot_item
            items_norm.append((cod, nom, cant, p_unit, tot_item))

        total_pedido = round(
            float(row.get("total", 0.0))
            if pd.notna(row.get("total"))
            else total_items,
            2,
        )

        cliente_nom = _valor_str_limpio(row.get("cliente")) or "Cliente General"
        whatsapp_pedido = _valor_str_limpio(row.get("whatsapp"))
        dni_limpio = str(dni_fiado or "").strip()
        nombre_final = str(nombre_fiado or "").strip() or cliente_nom

        if metodo_definitivo == "Fiado":
            if not (len(dni_limpio) == 8 and dni_limpio.isdigit()):
                raise ValueError("El DNI debe tener exactamente 8 dígitos numéricos.")
            if not str(nombre_fiado or "").strip() and cliente_nom == "Cliente General":
                info_f = db.consultar_fiado(dni_limpio)
                if info_f and str(info_f.get("dni", "")).strip() == dni_limpio and info_f.get("nombre"):
                    nombre_final = str(info_f["nombre"]).strip()

        fecha_entrega = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        for cod, nom, cant, p_unit, tot_item in items_norm:
            db.registrar_venta(
                codigo=cod,
                nombre=nom,
                cantidad=cant,
                precio_unit=p_unit,
                total=tot_item,
                metodo_pago=metodo_definitivo,
                fecha=fecha_entrega,
            )

        deuda_fiado_actual = None
        if metodo_definitivo == "Fiado":
            deuda_fiado_actual = db.registrar_movimiento_fiado(
                dni=dni_limpio,
                nombre=nombre_final,
                monto=total_pedido,
                telefono=whatsapp_pedido,
            )

        db.actualizar_estado_pedido(int(pedido_id), "Entregado")

        boleta = db.registrar_boleta(
            cliente_nombre=nombre_final if metodo_definitivo == "Fiado" else cliente_nom,
            cliente_dni=dni_limpio,
            metodo_pago=metodo_definitivo,
            origen="Pedido Web",
            items_json=items,
            total=total_pedido,
            fecha=fecha_entrega,
        )
        return {
            "ok": True,
            "pedido_id": int(pedido_id),
            "estado": "Entregado",
            "metodo_pago": metodo_definitivo,
            "deuda_fiado_actual": deuda_fiado_actual,
            "boleta": boleta,
        }

    elif accion_norm == "Cancelado":
        for item in items:
            cod = str(item.get("codigo", "")).strip()
            cant = int(item.get("cantidad", 0))
            if cod and cant > 0:
                db.devolver_stock(cod, cant)
        db.actualizar_estado_pedido(int(pedido_id), "Cancelado")
        return True

    else:
        raise ValueError(f"Acción '{accion}' no permitida. Utilice 'Entregado' o 'Cancelado'.")


# =====================================================================
# 6. VENTAS EN MOSTRADOR Y FIADOS
# =====================================================================

def registrar_venta_carrito_mostrador(
    items: List[Dict[str, Any]],
    metodo_pago: str,
    dni_fiado: str = "",
    nombre_fiado: str = "",
    cliente_nombre: str = "",
    cliente_dni: str = "",
) -> Dict[str, Any]:
    """
    Valida primero el stock disponible de todos los ítems del carrito y el DNI
    de 8 dígitos si es Fiado antes de modificar la base de datos.
    Ejecuta en una única transacción atómica mediante db.ejecutar_venta_mostrador_atomica():
    descuento de stock y kardex, registro de ventas con la misma marca de tiempo,
    actualización de deuda fiada si corresponde y emisión de una boleta consolidada.
    """
    if not items or not isinstance(items, (list, tuple)):
        raise ValueError("El carrito de venta está vacío.")

    metodo_limpio = str(metodo_pago or "").strip()
    es_fiado = metodo_limpio.lower() == "fiado"
    dni_limpio = str(dni_fiado or "").strip() or str(cliente_dni or "").strip()
    if es_fiado:
        if not dni_limpio:
            raise ValueError("Para ventas al Fiado es obligatorio indicar el DNI del cliente.")
        if not (len(dni_limpio) == 8 and dni_limpio.isdigit()):
            raise ValueError("El DNI del cliente debe tener exactamente 8 dígitos numéricos.")

    df_prod = db.obtener_productos_df()
    prod_map = (
        {
            str(r["codigo"]).strip(): r
            for _, r in df_prod.iterrows()
            if pd.notna(r.get("codigo")) and str(r["codigo"]).strip()
        }
        if not df_prod.empty and "codigo" in df_prod.columns
        else {}
    )

    stock_requerido_por_cod: Dict[str, int] = {}
    items_preparados: List[Dict[str, Any]] = []
    items_boleta: List[Dict[str, Any]] = []
    hoy = datetime.now().date()

    for item in items:
        if not isinstance(item, dict):
            raise ValueError("Formato de ítem inválido en el carrito.")

        cod_raw = item.get("codigo", "")
        cod_limpio = str(cod_raw).strip() if cod_raw is not None else ""
        if not cod_limpio or cod_limpio not in prod_map:
            raise ValueError(f"Producto con código '{cod_raw}' no existe.")

        try:
            cant = int(item.get("cantidad", 0))
        except (ValueError, TypeError):
            raise ValueError(f"La cantidad para el producto '{cod_limpio}' debe ser un número entero válido.")

        if cant <= 0:
            raise ValueError("La cantidad a vender debe ser mayor a 0.")

        row = prod_map[cod_limpio]
        stock_act = int(row["stock_actual"])
        acumulado = stock_requerido_por_cod.get(cod_limpio, 0) + cant
        if stock_act < acumulado:
            raise ValueError(
                f"Stock insuficiente para '{row['nombre']}'. "
                f"Disponible: {stock_act}, Solicitado: {acumulado}."
            )
        stock_requerido_por_cod[cod_limpio] = acumulado

        dias_vencer = _calcular_dias_vencer(row.get("fecha_vencimiento"), hoy)
        if 0 <= dias_vencer <= 10:
            precio_unit = round(float(row["precio_venta_unit"]) * 0.80, 2)
            en_oferta = True
        else:
            precio_unit = round(float(row["precio_venta_unit"]), 2)
            en_oferta = False

        subtotal = round(cant * precio_unit, 2)
        nombre = str(row["nombre"])

        items_preparados.append({
            "codigo": cod_limpio,
            "nombre": nombre,
            "cantidad": cant,
            "precio_unit": precio_unit,
            "en_oferta": en_oferta,
            "subtotal": subtotal,
            "stock_restante": stock_act - acumulado,
        })
        items_boleta.append({
            "codigo": cod_limpio,
            "nombre": nombre,
            "cantidad": cant,
            "precio_unit": precio_unit,
            "subtotal": subtotal,
        })

    total_general = round(sum(it["subtotal"] for it in items_preparados), 2)
    cantidad_total = sum(it["cantidad"] for it in items_preparados)

    dni_boleta = dni_limpio if es_fiado else (str(cliente_dni or "").strip() or str(dni_fiado or "").strip())
    nom_boleta = (
        (str(nombre_fiado or "").strip() or str(cliente_nombre or "").strip())
        if es_fiado
        else (str(cliente_nombre or "").strip() or str(nombre_fiado or "").strip())
    )
    if not nom_boleta and dni_boleta:
        info_fiado = db.consultar_fiado(dni_boleta)
        if info_fiado and str(info_fiado.get("dni", "")).strip() == dni_boleta and info_fiado.get("nombre"):
            nom_boleta = str(info_fiado["nombre"]).strip()
    if not nom_boleta:
        nom_boleta = "Cliente General"

    fecha_venta = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    res_atomico = db.ejecutar_venta_mostrador_atomica(
        items_preparados=items_preparados,
        metodo_pago=metodo_limpio,
        total_general=total_general,
        cliente_nombre=nom_boleta,
        cliente_dni=dni_boleta,
        es_fiado=es_fiado,
        items_boleta=items_boleta,
        fecha_venta=fecha_venta,
    )
    deuda_total_fiado = res_atomico["deuda_fiado_actual"]
    boleta = res_atomico["boleta"]

    return {
        "items": items_preparados,
        "cantidad_total": cantidad_total,
        "total": total_general,
        "metodo_pago": metodo_limpio,
        "deuda_fiado_actual": deuda_total_fiado,
        "boleta": boleta,
    }


def registrar_venta_mostrador(
    codigo: str,
    cantidad: int,
    metodo_pago: str,
    dni_fiado: str = "",
    nombre_fiado: str = "",
    cliente_nombre: str = "",
    cliente_dni: str = "",
) -> Dict[str, Any]:
    """
    Valida stock disponible, descuenta unidades con db.descontar_stock, registra
    la venta con db.registrar_venta, emite la boleta con db.registrar_boleta y,
    si metodo_pago == 'Fiado', suma la deuda en db.registrar_movimiento_fiado.
    """
    res_carrito = registrar_venta_carrito_mostrador(
        items=[{"codigo": codigo, "cantidad": cantidad}],
        metodo_pago=metodo_pago,
        dni_fiado=dni_fiado,
        nombre_fiado=nombre_fiado,
        cliente_nombre=cliente_nombre,
        cliente_dni=cliente_dni,
    )
    item = res_carrito["items"][0]
    return {
        "codigo": item["codigo"],
        "nombre": item["nombre"],
        "cantidad": item["cantidad"],
        "precio_unit": item["precio_unit"],
        "en_oferta": item["en_oferta"],
        "total": res_carrito["total"],
        "metodo_pago": res_carrito["metodo_pago"],
        "stock_restante": item["stock_restante"],
        "deuda_fiado_actual": res_carrito["deuda_fiado_actual"],
        "boleta": res_carrito["boleta"],
    }


def deshacer_ultima_venta_pos() -> Tuple[bool, str]:
    """
    Anula la última venta de mostrador registrada mediante db.anular_ultima_venta_pos(),
    devolviendo el stock al inventario y descontando deuda si fue Fiado.
    """
    res = db.anular_ultima_venta_pos()
    if res is None:
        return False, "No hay ventas recientes en mostrador para deshacer."
    return True, f"Se anuló la venta {res['numero_boleta']} por S/ {res['total']:.2f} y se devolvió el stock."


def consultar_fiado(dni: str) -> Optional[Dict[str, Any]]:
    """
    Consulta los datos de crédito y saldo fiado de un cliente por su DNI de
    exactamente 8 dígitos numéricos mediante db.consultar_fiado(dni), y adjunta
    'historial_compras' extraído de db.obtener_boletas_df() con metodo_pago == 'Fiado'.
    """
    dni_limpio = str(dni or "").strip()
    if not (len(dni_limpio) == 8 and dni_limpio.isdigit()):
        raise ValueError("El DNI debe tener exactamente 8 dígitos numéricos.")

    cliente = db.consultar_fiado(dni_limpio)
    if cliente is None or str(cliente.get("dni", "")).strip() != dni_limpio:
        return None

    dni_cliente = str(cliente.get("dni", "")).strip()
    nombre_cliente = str(cliente.get("nombre", "")).strip()

    historial_compras: List[Dict[str, Any]] = []
    df_boletas = db.obtener_boletas_df()

    if not df_boletas.empty and "metodo_pago" in df_boletas.columns:
        mask_fiado = df_boletas["metodo_pago"].fillna("").astype(str).str.strip().str.lower() == "fiado"
        df_fiado_bol = df_boletas[mask_fiado].copy()

        if not df_fiado_bol.empty:
            dnis_col = df_fiado_bol["cliente_dni"].fillna("").astype(str).str.strip()
            nombres_col = df_fiado_bol["cliente_nombre"].fillna("").astype(str).str.strip()

            mask_coincide = pd.Series(False, index=df_fiado_bol.index)
            if dni_cliente:
                mask_coincide = mask_coincide | (dnis_col == dni_cliente)
            if nombre_cliente and nombre_cliente.lower() != "cliente general":
                mask_coincide = mask_coincide | (
                    (dnis_col == "") & (nombres_col.str.lower() == nombre_cliente.lower())
                )

            df_match = df_fiado_bol[mask_coincide].copy()
            if not df_match.empty:
                sort_cols = [c for c in ("fecha", "id") if c in df_match.columns]
                if sort_cols:
                    df_match = df_match.sort_values(by=sort_cols, ascending=False)

                for _, b_row in df_match.iterrows():
                    raw_items = b_row.get("items_json", "[]")
                    if isinstance(raw_items, list):
                        items_parsed = raw_items
                    elif isinstance(raw_items, str) and raw_items.strip():
                        try:
                            items_parsed = json.loads(raw_items)
                        except (json.JSONDecodeError, TypeError):
                            items_parsed = []
                    else:
                        items_parsed = []

                    if not isinstance(items_parsed, list):
                        items_parsed = []

                    detalle_str = ", ".join(
                        f"{it.get('cantidad', 0)}x {it.get('nombre', it.get('codigo', ''))}"
                        for it in items_parsed
                        if isinstance(it, dict)
                    )
                    total_val = pd.to_numeric(b_row.get("total"), errors="coerce")
                    historial_compras.append({
                        "fecha": _valor_str_limpio(b_row.get("fecha")),
                        "numero_boleta": _valor_str_limpio(b_row.get("numero_boleta")),
                        "items": items_parsed,
                        "detalle": detalle_str,
                        "total": round(float(total_val) if pd.notna(total_val) else 0.0, 2),
                    })

    resultado = dict(cliente)
    resultado["historial_compras"] = historial_compras
    return resultado


def abonar_fiado(dni: str, nombre: str, monto_abono: float) -> float:
    """
    Registra un abono a la cuenta corriente del cliente (reduce la deuda).
    Devuelve la nueva deuda_actual.
    """
    dni_limpio = str(dni or "").strip()
    if not (len(dni_limpio) == 8 and dni_limpio.isdigit()):
        raise ValueError("El DNI del cliente debe tener exactamente 8 dígitos numéricos.")
    monto = float(monto_abono)
    if monto <= 0:
        raise ValueError("El monto del abono debe ser mayor a 0.")
    # El abono resta a la deuda (monto negativo)
    nueva_deuda = db.registrar_movimiento_fiado(
        dni=dni_limpio,
        nombre=str(nombre or "").strip(),
        monto=-abs(monto),
    )
    return nueva_deuda


# =====================================================================
# 7. OPTIMIZACIÓN INDUSTRIAL DE COMPRAS Y SIMULACIÓN
# =====================================================================

def calcular_compra_optima(
    presupuesto_soles: float,
) -> Tuple[pd.DataFrame, float, float, Dict[str, str]]:
    """
    Algoritmo de Optimización de Compras para Reposición:
    1. Prioriza productos con estado_stock == 'REPONER URGENTE' y mayor margen_pct.
    2. Selecciona cajas enteras (costo_paquete) dentro del presupuesto disponible.
    3. Si sobra presupuesto tras cubrir urgentes, evalúa otros productos de alta rentabilidad.
    4. Agrupa las compras por proveedor generando un texto formal listo para enviar por WhatsApp.
    
    Devuelve: (df_recomendado, total_gastado, vuelto, mensajes_proveedores_dict).
    """
    df_panel = obtener_panel_dueno()
    presupuesto = float(presupuesto_soles)

    if df_panel.empty or presupuesto <= 0:
        cols = [
            "codigo", "nombre", "categoria", "proveedor", "costo_paquete",
            "cajas_a_comprar", "factor_conversion", "unidades_totales", "subtotal", "margen_pct"
        ]
        return pd.DataFrame(columns=cols), 0.0, presupuesto, {}

    # Filtrar solo productos con costo_paquete > 0 y válidos
    df_candidatos = df_panel[df_panel["costo_paquete"] > 0].copy()

    # Priorización: 1° Urgentes, 2° Mayor margen_pct, 3° Menor costo paquete
    df_candidatos["es_urgente"] = df_candidatos["estado_stock"] == "REPONER URGENTE"
    df_candidatos = df_candidatos.sort_values(
        by=["es_urgente", "margen_pct", "costo_paquete"],
        ascending=[False, False, True],
    ).reset_index(drop=True)

    compras = []
    presupuesto_restante = presupuesto

    for _, row in df_candidatos.iterrows():
        costo_paq = float(row["costo_paquete"])
        if costo_paq <= 0 or costo_paq > presupuesto_restante:
            continue

        stock_act = int(row["stock_actual"])
        rop = int(row["rop"])
        factor = int(row["factor_conversion"]) if int(row["factor_conversion"]) > 0 else 1

        # Cuántas cajas se requieren para alcanzar el nivel deseado
        if row["es_urgente"]:
            deficit_unidades = max(1, rop - stock_act + 2)
            cajas_sugeridas = int(deficit_unidades // factor) + (1 if deficit_unidades % factor != 0 else 0)
        else:
            cajas_sugeridas = 1

        # Limitar por presupuesto restante
        cajas_max_posibles = int(presupuesto_restante // costo_paq)
        cajas_comprar = min(cajas_sugeridas, cajas_max_posibles)

        if cajas_comprar > 0:
            subtotal = round(cajas_comprar * costo_paq, 2)
            presupuesto_restante = round(presupuesto_restante - subtotal, 2)

            compras.append({
                "codigo": row["codigo"],
                "nombre": row["nombre"],
                "categoria": row["categoria"],
                "proveedor": row["proveedor"],
                "costo_paquete": costo_paq,
                "cajas_a_comprar": cajas_comprar,
                "factor_conversion": factor,
                "unidades_totales": cajas_comprar * factor,
                "subtotal": subtotal,
                "margen_pct": row["margen_pct"],
            })

    df_recomendado = pd.DataFrame(compras)
    total_gastado = round(presupuesto - presupuesto_restante, 2)
    vuelto = round(presupuesto_restante, 2)

    # Generación de mensajes por proveedor para WhatsApp
    mensajes_proveedores: Dict[str, str] = {}
    if not df_recomendado.empty:
        for prov, grupo in df_recomendado.groupby("proveedor"):
            lineas = []
            subtotal_prov = 0.0
            for _, item in grupo.iterrows():
                lineas.append(
                    f"  • {item['cajas_a_comprar']} caja(s)/paquete(s) x {item['nombre']} "
                    f"(Costo: S/ {item['subtotal']:.2f})"
                )
                subtotal_prov += item["subtotal"]

            msg = (
                f"📦 *PEDIDO DE REPOSICIÓN - BODEGA EXPRESS*\n"
                f"Estimado(a) *{prov}*,\n\n"
                f"Deseamos solicitar el siguiente pedido de mercadería:\n"
                + "\n".join(lineas) + "\n\n"
                f"💰 *Total Estimado: S/ {subtotal_prov:.2f}*\n\n"
                f"Por favor confirmar disponibilidad y fecha de entrega. ¡Muchas gracias!"
            )
            mensajes_proveedores[str(prov)] = msg

    return df_recomendado, total_gastado, vuelto, mensajes_proveedores


def simular_precio_producto(
    codigo: str,
    nuevo_precio: float,
    volumen_mensual: int,
) -> Dict[str, Any]:
    """
    Simulador de Sensibilidad de Precios y Rentabilidad Marginal:
    Calcula el impacto en márgenes y utilidades al modificar el precio de venta.
    
    Devuelve un diccionario con:
    - margen_unit: nuevo_precio - costo_unitario.
    - margen_pct: ((nuevo_precio - costo_unitario) / nuevo_precio) * 100.
    - utilidad_mensual: margen_unit * volumen_mensual.
    - diferencia_utilidad: utilidad_mensual_nueva - utilidad_mensual_actual.
    """
    df_prod = db.obtener_productos_df()
    prod = df_prod[df_prod["codigo"] == str(codigo).strip()]
    if prod.empty:
        raise ValueError(f"Producto con código '{codigo}' no encontrado.")

    row = prod.iloc[0]
    factor = int(row["factor_conversion"]) if int(row["factor_conversion"]) > 0 else 1
    costo_unit = float(row["costo_paquete"]) / factor
    precio_actual = float(row["precio_venta_unit"])

    nuevo_precio = float(nuevo_precio)
    volumen_mensual = int(volumen_mensual)

    margen_unit = round(nuevo_precio - costo_unit, 2)
    if nuevo_precio > 0:
        margen_pct = round((margen_unit / nuevo_precio) * 100, 2)
    else:
        margen_pct = 0.0

    utilidad_mensual = round(margen_unit * volumen_mensual, 2)

    margen_unit_actual = round(precio_actual - costo_unit, 2)
    utilidad_actual = round(margen_unit_actual * volumen_mensual, 2)
    diferencia_utilidad = round(utilidad_mensual - utilidad_actual, 2)

    return {
        "codigo": str(codigo).strip(),
        "nombre": row["nombre"],
        "costo_unitario": round(costo_unit, 2),
        "precio_actual": round(precio_actual, 2),
        "nuevo_precio": round(nuevo_precio, 2),
        "volumen_mensual": volumen_mensual,
        "margen_unit": margen_unit,
        "margen_pct": margen_pct,
        "utilidad_mensual": utilidad_mensual,
        "diferencia_utilidad": diferencia_utilidad,
    }


def calcular_clasificacion_abc() -> pd.DataFrame:
    """
    Calcula la clasificación ABC de inventarios cruzando obtener_panel_dueno()
    con db.obtener_ventas_df(). Ordena descendentemente por ingresos_totales
    y valor_inventario, calcula pct_acumulado y asigna clase_abc ('A', 'B', 'C').
    """
    columnas_abc = [
        "codigo",
        "nombre",
        "categoria",
        "ingresos_totales",
        "valor_inventario",
        "pct_acumulado",
        "clase_abc",
    ]
    df_panel = obtener_panel_dueno()
    if df_panel.empty:
        return pd.DataFrame(columns=columnas_abc)

    df_abc = df_panel[["codigo", "nombre", "categoria", "valor_inventario"]].copy()
    df_abc["codigo"] = df_abc["codigo"].fillna("").astype(str).str.strip()
    df_abc["nombre"] = df_abc["nombre"].fillna("").astype(str).str.strip()
    df_abc["categoria"] = df_abc["categoria"].fillna("").astype(str).str.strip()
    df_abc["valor_inventario"] = (
        pd.to_numeric(df_abc["valor_inventario"], errors="coerce").fillna(0.0).round(2)
    )

    df_ventas = db.obtener_ventas_df()
    if (
        not df_ventas.empty
        and "codigo_producto" in df_ventas.columns
        and "total" in df_ventas.columns
    ):
        df_v = df_ventas[["codigo_producto", "total"]].copy()
        df_v["codigo_producto"] = df_v["codigo_producto"].fillna("").astype(str).str.strip()
        df_v["total"] = pd.to_numeric(df_v["total"], errors="coerce").fillna(0.0)
        ingresos_por_cod = df_v.groupby("codigo_producto")["total"].sum()
        df_abc["ingresos_totales"] = (
            df_abc["codigo"].map(ingresos_por_cod).fillna(0.0).round(2)
        )
    else:
        df_abc["ingresos_totales"] = 0.0

    df_abc = df_abc.sort_values(
        by=["ingresos_totales", "valor_inventario"],
        ascending=[False, False],
    ).reset_index(drop=True)

    total_ingresos = float(df_abc["ingresos_totales"].clip(lower=0.0).sum())
    total_valor_inv = float(df_abc["valor_inventario"].clip(lower=0.0).sum())

    if total_ingresos > 0:
        serie_base = df_abc["ingresos_totales"].clip(lower=0.0)
        total_base = total_ingresos
    elif total_valor_inv > 0:
        serie_base = df_abc["valor_inventario"].clip(lower=0.0)
        total_base = total_valor_inv
    else:
        serie_base = None
        total_base = 0.0

    if total_base > 0 and serie_base is not None:
        pct_participacion = (serie_base / total_base) * 100.0
        df_abc["pct_acumulado"] = pct_participacion.cumsum().clip(upper=100.0).round(2)
        df_abc["clase_abc"] = [
            "A" if (idx == 0 or pct <= 80.0) else ("B" if pct <= 95.0 else "C")
            for idx, pct in enumerate(df_abc["pct_acumulado"])
        ]
    else:
        df_abc["pct_acumulado"] = 0.0
        df_abc["clase_abc"] = ["A" if idx == 0 else "C" for idx in range(len(df_abc))]

    return df_abc[columnas_abc]


def detectar_baja_rotacion(dias_sin_venta: int = 30) -> pd.DataFrame:
    """
    Detecta productos con stock_actual > 0 cuya última fecha de venta tenga más
    de dias_sin_venta días de antigüedad o que nunca se hayan vendido.
    Agrega 'dias_sin_vender' (int o None) y ordena por 'valor_inventario' descendente.
    """
    dias_limite = int(dias_sin_venta)
    df_panel = obtener_panel_dueno()
    if df_panel.empty:
        return df_panel.assign(dias_sin_vender=pd.Series(dtype="object"))

    stock_num = pd.to_numeric(df_panel["stock_actual"], errors="coerce").fillna(0)
    df_stock = df_panel[stock_num > 0].copy()
    if df_stock.empty:
        return df_stock.assign(dias_sin_vender=pd.Series(dtype="object")).reset_index(drop=True)

    df_ventas = db.obtener_ventas_df()
    ultima_venta_por_cod: Dict[str, date] = {}
    if (
        not df_ventas.empty
        and "codigo_producto" in df_ventas.columns
        and "fecha" in df_ventas.columns
    ):
        df_v = df_ventas[["codigo_producto", "fecha"]].copy()
        df_v["codigo_producto"] = df_v["codigo_producto"].fillna("").astype(str).str.strip()
        try:
            df_v["fecha_dt"] = pd.to_datetime(df_v["fecha"], format="mixed", errors="coerce")
        except (TypeError, ValueError):
            df_v["fecha_dt"] = pd.to_datetime(df_v["fecha"], errors="coerce")

        df_v = df_v[(df_v["codigo_producto"] != "") & (df_v["fecha_dt"].notna())]
        if not df_v.empty:
            ultimas = df_v.groupby("codigo_producto")["fecha_dt"].max()
            ultima_venta_por_cod = {str(cod): ts.date() for cod, ts in ultimas.items()}

    hoy = datetime.now().date()
    indices_estancados: List[Any] = []
    dias_estancados: List[Optional[int]] = []

    for idx, row in df_stock.iterrows():
        cod = str(row.get("codigo", "")).strip()
        ult_fecha = ultima_venta_por_cod.get(cod)
        if ult_fecha is None:
            indices_estancados.append(idx)
            dias_estancados.append(None)
        else:
            dias_transcurridos = int((hoy - ult_fecha).days)
            if dias_transcurridos > dias_limite:
                indices_estancados.append(idx)
                dias_estancados.append(dias_transcurridos)

    if not indices_estancados:
        return df_stock.iloc[0:0].assign(dias_sin_vender=pd.Series(dtype="object")).reset_index(drop=True)

    df_resultado = df_stock.loc[indices_estancados].copy()
    df_resultado["dias_sin_vender"] = pd.Series(
        dias_estancados,
        index=df_resultado.index,
        dtype="object",
    )
    df_resultado["valor_inventario"] = pd.to_numeric(
        df_resultado["valor_inventario"], errors="coerce"
    ).fillna(0.0)
    return df_resultado.sort_values(by="valor_inventario", ascending=False).reset_index(drop=True)


# =====================================================================
# 8. ASISTENTE INDUSTRIAL DE CONSULTAS EN LENGUAJE NATURAL
# =====================================================================

def _quitar_tildes(texto: str) -> str:
    """Reemplaza vocales acentuadas por su versión simple conservando la ñ."""
    return texto.translate(str.maketrans("áéíóúüÁÉÍÓÚÜ", "aeiouuAEIOUU"))


def responder_consulta(pregunta: str) -> Tuple[str, pd.DataFrame]:
    """
    Procesa preguntas en español cotidiano sobre la operación de la bodega:
    - Productos más importantes por ventas e ingresos (clasificación ABC).
    - Productos sin rotación o mercadería detenida / dinero estancado.
    - Productos por acabarse / falta de mercadería.
    - Productos vencidos o próximos a vencer.
    - Ganancia por unidad y productos que dejan poca o buena ganancia.
    - Dinero invertido en mercadería.
    - Búsqueda por nombre o categoría de producto.

    Devuelve: (texto_respuesta, df_filtrado).
    """
    df_panel = obtener_panel_dueno()
    preg = str(pregunta).lower().strip()
    preg_norm = _quitar_tildes(preg)

    if df_panel.empty:
        return "Todavía no tiene productos registrados en su tienda.", df_panel

    # A. Consulta sobre productos más importantes / clasificación ABC
    if any(k in preg_norm for k in ["abc", "pareto", "estrella", "mas importante"]):
        df_abc = calcular_clasificacion_abc()
        cant_a = int((df_abc["clase_abc"] == "A").sum())
        cant_b = int((df_abc["clase_abc"] == "B").sum())
        cant_c = int((df_abc["clase_abc"] == "C").sum())
        texto = (
            f"⭐ *Productos más importantes de su bodega:*\n"
            f"- *Clase A ({cant_a} producto(s)):* Son sus productos estrella, los que generan la mayor parte de los ingresos de la bodega. Procure que nunca falten en tienda.\n"
            f"- *Clase B ({cant_b} producto(s)):* Tienen un aporte intermedio y constante para el negocio.\n"
            f"- *Clase C ({cant_c} producto(s)):* Aportan una menor parte de los ingresos; conviene comprar solo lo justo para no inmovilizar dinero."
        )
        return texto, df_abc

    # B. Consulta sobre productos sin rotación / capital estancado
    if (
        any(k in preg_norm for k in ["sin rotacion", "baja rotacion", "estancad", "hueso", "no se vende"])
        or bool(re.search(r"\blent[oa]s?\b", preg_norm))
    ):
        df_estancados = detectar_baja_rotacion()
        if df_estancados.empty:
            texto = (
                "✅ *¡Buena noticia! No tiene mercadería detenida:*\n"
                "Todos los productos con unidades disponibles han tenido ventas recientes en los últimos 30 días."
            )
        else:
            cant_estancados = len(df_estancados)
            dinero_estancado = float(
                pd.to_numeric(df_estancados["valor_inventario"], errors="coerce").fillna(0.0).sum()
            )
            texto = (
                f"📦 *Mercadería detenida (sin ventas recientes):*\n"
                f"Tiene {cant_estancados} producto(s) con unidades guardadas que llevan más de 30 días sin venderse "
                f"o aún no registran ventas, lo que representa S/ {dinero_estancado:,.2f} en dinero detenido. "
                f"Le conviene armar combos con productos que salen rápido o hacer promociones para recuperar ese efectivo."
            )
        return texto, df_estancados

    # 1. Consulta sobre stock bajo o reposición urgente
    if any(k in preg for k in ["stock bajo", "reponer", "quiebre", "agot", "minimo", "urgente", "acaba", "pedir", "falta"]):
        urgentes = df_panel[df_panel["estado_stock"] == "REPONER URGENTE"].sort_values(
            by=["stock_actual", "margen_pct"], ascending=[True, False]
        )
        if urgentes.empty:
            texto = "✅ Todo bien por ahora: no hay ningún producto por acabarse. Tiene mercadería suficiente en todos sus productos."
        else:
            texto = (
                f"⚠️ *Productos por acabarse:* Hay {len(urgentes)} producto(s) con pocas unidades que conviene "
                f"pedir pronto al proveedor (se muestran primero los que menos stock tienen y los que le dejan más ganancia)."
            )
        return texto, urgentes

    # 2. Consulta sobre vencimientos
    if any(k in preg for k in ["venc", "caduc", "fefo", "dias"]):
        por_vencer_df = df_panel[df_panel["dias_vencer"] <= 10].sort_values(by="dias_vencer", ascending=True)
        vencidos = por_vencer_df[por_vencer_df["dias_vencer"] < 0]
        por_vencer = por_vencer_df[por_vencer_df["dias_vencer"] >= 0]

        texto = (
            f"📅 *Productos vencidos o por vencer:*\n"
            f"- Ya vencidos: {len(vencidos)} producto(s) (retírelos del estante y regístrelos como pérdida para no venderlos).\n"
            f"- Por vencer en los próximos 10 días: {len(por_vencer)} producto(s) (en la tienda web ya salen con 20% de descuento para que salgan rápido)."
        )
        return texto, por_vencer_df

    # 3. Consulta sobre ganancia por unidad
    if any(k in preg for k in ["margen", "rentab", "ganancia", "utilidad", "gana"]):
        if any(b in preg for b in ["bajo", "menor", "peor", "minimo", "poco", "poca"]):
            df_margen = df_panel.sort_values(by="margen_pct", ascending=True)
            bajos_15 = df_panel[df_panel["margen_pct"] < 15.0]
            fila_ej = df_margen.iloc[0]
            costo_ej = float(fila_ej["costo_unitario"])
            precio_ej = float(fila_ej["precio_venta_unit"])
            ganancia_ej = precio_ej - costo_ej
            nom_ej = str(fila_ej["nombre"])
            texto = (
                f"📊 *Productos que dejan poca ganancia:*\n"
                f"Hay {len(bajos_15)} producto(s) que le dejan menos del 15% de ganancia. "
                f"Por ejemplo, en '{nom_ej}' cada unidad le costó S/ {costo_ej:.2f}, la vende a S/ {precio_ej:.2f} "
                f"y gana S/ {ganancia_ej:.2f} por unidad. Puede revisar el precio sugerido para ganar un poco más."
            )
        else:
            df_margen = df_panel.sort_values(by="margen_pct", ascending=False)
            margen_prom = df_panel["margen_pct"].mean()
            fila_ej = df_margen.iloc[0]
            costo_ej = float(fila_ej["costo_unitario"])
            precio_ej = float(fila_ej["precio_venta_unit"])
            ganancia_ej = precio_ej - costo_ej
            nom_ej = str(fila_ej["nombre"])
            texto = (
                f"📈 *Ganancia de sus productos:*\n"
                f"En promedio sus productos le dejan {margen_prom:.1f}% de ganancia. "
                f"Por ejemplo, en '{nom_ej}' cada unidad le costó S/ {costo_ej:.2f}, la vende a S/ {precio_ej:.2f} "
                f"y gana S/ {ganancia_ej:.2f} por unidad. Abajo están ordenados del que más ganancia deja al que menos deja."
            )
        return texto, df_margen

    # 4. Consulta sobre dinero invertido en mercadería
    if any(k in preg for k in ["capital", "invertido", "inversion", "dinero", "valor", "cuanto", "plata"]):
        total_valor = df_panel["valor_inventario"].sum()
        total_items = df_panel["stock_actual"].sum()
        total_productos = len(df_panel)
        df_inv = df_panel.sort_values(by="valor_inventario", ascending=False)
        texto = (
            f"💰 *Dinero invertido en su mercadería:*\n"
            f"- Total invertido en tienda: S/ {total_valor:,.2f}\n"
            f"- Productos distintos que vende: {total_productos} productos\n"
            f"- Unidades totales en tienda: {total_items:,} unidades."
        )
        return texto, df_inv

    # 5. Búsqueda por nombre o categoría
    palabras = [p for p in preg.split() if len(p) >= 3 and p not in ["que", "donde", "tiene", "tienes", "para", "los", "las", "por", "con"]]
    filtro = pd.Series(False, index=df_panel.index)
    for p in palabras:
        filtro = filtro | df_panel["nombre"].str.lower().str.contains(p, na=False) | df_panel["categoria"].str.lower().str.contains(p, na=False)

    df_encontrados = df_panel[filtro]
    if not df_encontrados.empty:
        texto = f"🔍 Encontré {len(df_encontrados)} producto(s) parecidos a lo que busca:"
        return texto, df_encontrados

    # 6. Respuesta por defecto con resumen cotidiano
    texto = (
        f"ℹ️ *Resumen rápido de su bodega:*\n"
        f"- Productos distintos en tienda: {len(df_panel)}\n"
        f"- Productos por acabarse (pedir pronto): {len(df_panel[df_panel['estado_stock'] == 'REPONER URGENTE'])}\n"
        f"- Productos vencidos o por vencer en 10 días: {len(df_panel[df_panel['dias_vencer'] <= 10])}\n"
        f"- Dinero invertido en mercadería: S/ {df_panel['valor_inventario'].sum():,.2f}."
    )
    return texto, df_panel


# =====================================================================
# 9. CONSULTAS Y ACCESO SINCRONIZADO A REGISTROS (ARQUITECTURA 3 CAPAS)
# =====================================================================

def obtener_pedidos() -> pd.DataFrame:
    """
    Ejecuta primero liberar_reservas_vencidas() para mantener sincronizado
    el estado de reservas temporales y devuelve el DataFrame de pedidos
    mediante db.obtener_pedidos_df().
    """
    liberar_reservas_vencidas()
    return db.obtener_pedidos_df()


def obtener_pedidos_df() -> pd.DataFrame:
    """Alias compatible para obtener_pedidos()."""
    return obtener_pedidos()


def obtener_ventas() -> pd.DataFrame:
    """Devuelve el historial completo de ventas a través de db.obtener_ventas_df()."""
    return db.obtener_ventas_df()


def obtener_ventas_df() -> pd.DataFrame:
    """Alias compatible para obtener_ventas()."""
    return obtener_ventas()


def obtener_mermas() -> pd.DataFrame:
    """Devuelve el registro de mermas a través de db.obtener_mermas_df()."""
    return db.obtener_mermas_df()


def obtener_mermas_df() -> pd.DataFrame:
    """Alias compatible para obtener_mermas()."""
    return obtener_mermas()


def obtener_productos() -> pd.DataFrame:
    """Devuelve la tabla de productos a través de db.obtener_productos_df()."""
    return db.obtener_productos_df()


def obtener_proveedores() -> pd.DataFrame:
    """Devuelve el catálogo de proveedores a través de db.obtener_proveedores_df()."""
    return db.obtener_proveedores_df()


def obtener_proveedores_df() -> pd.DataFrame:
    """Alias compatible para obtener_proveedores()."""
    return obtener_proveedores()


def obtener_boletas() -> pd.DataFrame:
    """Devuelve todas las boletas emitidas a través de db.obtener_boletas_df()."""
    return db.obtener_boletas_df()


def obtener_boletas_df() -> pd.DataFrame:
    """Alias compatible para obtener_boletas()."""
    return obtener_boletas()


def _valor_str_limpio(val: Any) -> str:
    """Normaliza un valor de celda a string limpio, devolviendo '' para nulos."""
    if val is None or pd.isna(val):
        return ""
    s = str(val).strip()
    return "" if s.lower() in ("nan", "none", "null") else s


def obtener_historial_clientes() -> pd.DataFrame:
    """
    Consolida las compras por cliente (nombre, DNI y teléfono) a partir de las
    boletas emitidas y pedidos entregados, devolviendo cantidad de compras,
    monto total acumulado y última fecha de compra.
    """
    columnas = [
        "cliente_nombre",
        "cliente_dni",
        "telefono",
        "cantidad_compras",
        "monto_total",
        "ultima_fecha_compra",
    ]
    df_boletas = db.obtener_boletas_df()
    df_pedidos = db.obtener_pedidos_df()

    # Mapear teléfono WhatsApp conocido por nombre de cliente desde pedidos
    tel_por_nombre: Dict[str, str] = {}
    if not df_pedidos.empty:
        for _, p_row in df_pedidos.iterrows():
            cli = _valor_str_limpio(p_row.get("cliente"))
            wsp = _valor_str_limpio(p_row.get("whatsapp"))
            if cli and wsp and cli.lower() != "cliente general":
                tel_por_nombre[cli.lower()] = wsp

    # Detectar si un nombre no genérico tiene un único DNI asociado en boletas
    dnis_por_nombre: Dict[str, set] = {}
    if not df_boletas.empty:
        for _, b_row in df_boletas.iterrows():
            nom = _valor_str_limpio(b_row.get("cliente_nombre"))
            dni = _valor_str_limpio(b_row.get("cliente_dni"))
            if nom and dni and nom.lower() != "cliente general":
                dnis_por_nombre.setdefault(nom.lower(), set()).add(dni)
    dni_unico_por_nombre = {
        nom: next(iter(dnis))
        for nom, dnis in dnis_por_nombre.items()
        if len(dnis) == 1
    }

    registros_compra: List[Dict[str, Any]] = []
    conteo_boletas_web: Dict[Tuple[str, float], int] = {}

    if not df_boletas.empty:
        for _, b_row in df_boletas.iterrows():
            nom = _valor_str_limpio(b_row.get("cliente_nombre")) or "Cliente General"
            dni = _valor_str_limpio(b_row.get("cliente_dni"))
            if not dni and nom.lower() in dni_unico_por_nombre:
                dni = dni_unico_por_nombre[nom.lower()]
            tel = tel_por_nombre.get(nom.lower(), "") if nom.lower() != "cliente general" else ""
            fecha = _valor_str_limpio(b_row.get("fecha"))
            total_val = pd.to_numeric(b_row.get("total"), errors="coerce")
            total = float(total_val) if pd.notna(total_val) else 0.0
            origen = _valor_str_limpio(b_row.get("origen"))

            if origen.lower() == "pedido web":
                clave_web = (nom.lower(), round(total, 2))
                conteo_boletas_web[clave_web] = conteo_boletas_web.get(clave_web, 0) + 1

            registros_compra.append({
                "nombre": nom,
                "dni": dni,
                "telefono": tel,
                "fecha": fecha,
                "total": total,
            })

    # Incluir pedidos entregados heredados que no cuenten aún con boleta emitida
    if not df_pedidos.empty and "estado" in df_pedidos.columns:
        entregados = df_pedidos[df_pedidos["estado"].fillna("").astype(str).str.strip() == "Entregado"]
        for _, p_row in entregados.iterrows():
            nom = _valor_str_limpio(p_row.get("cliente")) or "Cliente General"
            tel = _valor_str_limpio(p_row.get("whatsapp"))
            total_val = pd.to_numeric(p_row.get("total"), errors="coerce")
            total = float(total_val) if pd.notna(total_val) else 0.0
            clave_web = (nom.lower(), round(total, 2))
            if conteo_boletas_web.get(clave_web, 0) > 0:
                conteo_boletas_web[clave_web] -= 1
                continue

            dni = dni_unico_por_nombre.get(nom.lower(), "")
            fecha = _valor_str_limpio(p_row.get("fecha_creacion"))
            registros_compra.append({
                "nombre": nom,
                "dni": dni,
                "telefono": tel,
                "fecha": fecha,
                "total": total,
            })

    if not registros_compra:
        return pd.DataFrame(columns=columnas)

    consolidado: Dict[str, Dict[str, Any]] = {}
    for reg in registros_compra:
        nom = reg["nombre"]
        dni = reg["dni"]
        tel = reg["telefono"]
        fecha = reg["fecha"]
        total = reg["total"]

        if dni:
            clave = f"DNI:{dni}"
        elif tel:
            clave = f"TEL:{tel}"
        else:
            clave = f"NOM:{nom.lower()}"

        fecha_dt = pd.to_datetime(fecha, errors="coerce") if fecha else pd.NaT

        if clave not in consolidado:
            consolidado[clave] = {
                "cliente_nombre": nom,
                "cliente_dni": dni,
                "telefono": tel,
                "cantidad_compras": 1,
                "monto_total": total,
                "ultima_fecha_compra": fecha,
                "_ultima_dt": fecha_dt,
            }
        else:
            entry = consolidado[clave]
            if entry["cliente_nombre"].lower() == "cliente general" and nom.lower() != "cliente general":
                entry["cliente_nombre"] = nom
            if not entry["cliente_dni"] and dni:
                entry["cliente_dni"] = dni
            if not entry["telefono"] and tel:
                entry["telefono"] = tel
            entry["cantidad_compras"] += 1
            entry["monto_total"] += total

            if pd.notna(fecha_dt) and (pd.isna(entry["_ultima_dt"]) or fecha_dt >= entry["_ultima_dt"]):
                entry["_ultima_dt"] = fecha_dt
                entry["ultima_fecha_compra"] = fecha
            elif pd.isna(entry["_ultima_dt"]) and fecha > entry["ultima_fecha_compra"]:
                entry["ultima_fecha_compra"] = fecha

    filas = []
    for entry in consolidado.values():
        filas.append({
            "cliente_nombre": entry["cliente_nombre"],
            "cliente_dni": entry["cliente_dni"],
            "telefono": entry["telefono"],
            "cantidad_compras": int(entry["cantidad_compras"]),
            "monto_total": round(float(entry["monto_total"]), 2),
            "ultima_fecha_compra": entry["ultima_fecha_compra"],
        })

    df_res = pd.DataFrame(filas, columns=columnas)
    return df_res.sort_values(
        by=["monto_total", "cantidad_compras"],
        ascending=[False, False],
    ).reset_index(drop=True)


# =====================================================================
# 10. ANALÍTICA PARA GRÁFICOS DEL PANEL ADMINISTRATIVO
# =====================================================================

def obtener_resumen_financiero_categorias() -> pd.DataFrame:
    """
    Agrupa el inventario por categoría calculando el Capital_Invertido
    (suma de valor_inventario) y la Venta_Potencial (suma de
    stock_actual * precio_venta_unit), redondeado a 2 decimales, ordenado
    descendentemente por Capital_Invertido e indexado por categoria.
    """
    df_panel = obtener_panel_dueno()
    if df_panel.empty:
        return pd.DataFrame(columns=["Capital_Invertido", "Venta_Potencial"])

    df_calc = df_panel[["categoria", "valor_inventario", "stock_actual", "precio_venta_unit"]].copy()
    df_calc["valor_inventario"] = pd.to_numeric(df_calc["valor_inventario"], errors="coerce").fillna(0.0)
    df_calc["stock_actual"] = pd.to_numeric(df_calc["stock_actual"], errors="coerce").fillna(0.0)
    df_calc["precio_venta_unit"] = pd.to_numeric(df_calc["precio_venta_unit"], errors="coerce").fillna(0.0)
    df_calc["Venta_Potencial"] = df_calc["stock_actual"] * df_calc["precio_venta_unit"]

    resumen = (
        df_calc.groupby("categoria", as_index=True)
        .agg(
            Capital_Invertido=("valor_inventario", "sum"),
            Venta_Potencial=("Venta_Potencial", "sum"),
        )
        .round(2)
        .sort_values(by="Capital_Invertido", ascending=False)
    )
    return resumen


def obtener_comparativa_stock_critico() -> pd.DataFrame:
    """
    Filtra los productos con estado_stock == 'REPONER URGENTE' y devuelve
    un DataFrame indexado por nombre con las columnas numéricas
    Stock_Actual y Punto_Reorden_ROP.
    """
    df_panel = obtener_panel_dueno()
    if df_panel.empty:
        return pd.DataFrame(columns=["Stock_Actual", "Punto_Reorden_ROP"])

    criticos = df_panel[df_panel["estado_stock"] == "REPONER URGENTE"].copy()
    resultado = criticos[["nombre", "stock_actual", "rop"]].rename(
        columns={
            "stock_actual": "Stock_Actual",
            "rop": "Punto_Reorden_ROP",
        }
    )
    resultado["Stock_Actual"] = pd.to_numeric(resultado["Stock_Actual"], errors="coerce").fillna(0)
    resultado["Punto_Reorden_ROP"] = pd.to_numeric(resultado["Punto_Reorden_ROP"], errors="coerce").fillna(0)
    return resultado.set_index("nombre")


def obtener_resumen_ventas_metodo() -> pd.DataFrame:
    """
    Agrupa el historial de ventas por metodo_pago sumando total
    (renombrado a Ingresos_Soles, redondeado a 2 decimales) e indexado
    por metodo_pago.
    """
    df_ventas = db.obtener_ventas_df()
    if df_ventas.empty:
        return pd.DataFrame(columns=["Ingresos_Soles"])

    df_calc = df_ventas[["metodo_pago", "total"]].copy()
    df_calc["total"] = pd.to_numeric(df_calc["total"], errors="coerce").fillna(0.0)

    resumen = (
        df_calc.groupby("metodo_pago", as_index=True)
        .agg(Ingresos_Soles=("total", "sum"))
        .round(2)
    )
    return resumen


def obtener_ventas_por_dia_semana() -> pd.DataFrame:
    """
    Agrupa las ventas por día de la semana en español (Lunes a Domingo,
    ordenado cronológicamente) sumando Ingresos_Soles.
    """
    dias_orden = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
    df_ventas = db.obtener_ventas_df()
    if df_ventas.empty:
        return pd.DataFrame(columns=["Ingresos_Soles"])

    df_calc = df_ventas[["fecha", "total"]].copy()
    df_calc["fecha_dt"] = pd.to_datetime(df_calc["fecha"], errors="coerce")
    df_calc = df_calc.dropna(subset=["fecha_dt"])
    if df_calc.empty:
        return pd.DataFrame(columns=["Ingresos_Soles"])

    df_calc["total"] = pd.to_numeric(df_calc["total"], errors="coerce").fillna(0.0)
    mapa_dias = {idx: nombre for idx, nombre in enumerate(dias_orden)}
    df_calc["dia_semana"] = df_calc["fecha_dt"].dt.dayofweek.map(mapa_dias)

    resumen = (
        df_calc.groupby("dia_semana", as_index=True)
        .agg(Ingresos_Soles=("total", "sum"))
        .reindex(dias_orden, fill_value=0.0)
        .round(2)
    )
    resumen.index.name = "dia_semana"
    return resumen


def obtener_ventas_por_mes() -> pd.DataFrame:
    """
    Agrupa las ventas por mes (formato YYYY-MM) ordenado cronológicamente
    sumando Ingresos_Soles.
    """
    df_ventas = db.obtener_ventas_df()
    if df_ventas.empty:
        return pd.DataFrame(columns=["Ingresos_Soles"])

    df_calc = df_ventas[["fecha", "total"]].copy()
    df_calc["fecha_dt"] = pd.to_datetime(df_calc["fecha"], errors="coerce")
    df_calc = df_calc.dropna(subset=["fecha_dt"])
    if df_calc.empty:
        return pd.DataFrame(columns=["Ingresos_Soles"])

    df_calc["mes"] = df_calc["fecha_dt"].dt.strftime("%Y-%m")
    df_calc["total"] = pd.to_numeric(df_calc["total"], errors="coerce").fillna(0.0)

    resumen = (
        df_calc.groupby("mes", as_index=True)
        .agg(Ingresos_Soles=("total", "sum"))
        .round(2)
        .sort_index(ascending=True)
    )
    resumen.index.name = "mes"
    return resumen


def obtener_top_productos_vendidos(top_n: int = 10) -> pd.DataFrame:
    """
    Agrupa las ventas por nombre_producto sumando Unidades_Vendidas e
    Ingresos_Soles, ordenado descendentemente y limitado a top_n productos.
    """
    df_ventas = db.obtener_ventas_df()
    if df_ventas.empty or int(top_n) <= 0:
        return pd.DataFrame(columns=["Unidades_Vendidas", "Ingresos_Soles"])

    df_calc = df_ventas[["nombre_producto", "cantidad", "total"]].copy()
    df_calc["nombre_producto"] = df_calc["nombre_producto"].fillna("Sin nombre").astype(str).str.strip()
    df_calc["cantidad"] = pd.to_numeric(df_calc["cantidad"], errors="coerce").fillna(0).astype(int)
    df_calc["total"] = pd.to_numeric(df_calc["total"], errors="coerce").fillna(0.0)

    resumen = (
        df_calc.groupby("nombre_producto", as_index=True)
        .agg(
            Unidades_Vendidas=("cantidad", "sum"),
            Ingresos_Soles=("total", "sum"),
        )
        .sort_values(by=["Unidades_Vendidas", "Ingresos_Soles"], ascending=[False, False])
        .head(int(top_n))
    )
    resumen["Ingresos_Soles"] = resumen["Ingresos_Soles"].round(2)
    return resumen


def obtener_resumen_duena() -> Dict[str, Any]:
    """
    Dashboard ejecutivo diario en lenguaje cotidiano para la dueña,
    calculado exclusivamente para la fecha de hoy (datetime.now().date())
    y el mes actual (YYYY-MM) para el top 5 mensual.
    """
    hoy = datetime.now().date()
    mes_actual = hoy.strftime("%Y-%m")

    df_panel = obtener_panel_dueno()
    if df_panel.empty:
        capital_mercaderia = 0.0
        lista_por_acabarse = df_panel.copy()
        lista_por_vencer = df_panel.copy()
        costos_map: Dict[str, float] = {}
    else:
        capital_mercaderia = round(
            float(pd.to_numeric(df_panel["valor_inventario"], errors="coerce").fillna(0.0).sum()),
            2,
        )
        lista_por_acabarse = (
            df_panel[df_panel["estado_stock"] == "REPONER URGENTE"].copy().reset_index(drop=True)
        )
        lista_por_vencer = (
            df_panel[(df_panel["dias_vencer"] >= 0) & (df_panel["dias_vencer"] <= 10)]
            .sort_values(by="dias_vencer", ascending=True)
            .copy()
            .reset_index(drop=True)
        )
        costos_map = {
            str(r["codigo"]).strip(): float(pd.to_numeric(r["costo_unitario"], errors="coerce") or 0.0)
            for _, r in df_panel.iterrows()
            if pd.notna(r.get("codigo")) and str(r["codigo"]).strip()
        }

    # Deuda total por cobrar de clientes_fiado
    por_cobrar_total = 0.0
    df_fiados = db.obtener_clientes_fiado_df()
    if not df_fiados.empty and "deuda_actual" in df_fiados.columns:
        por_cobrar_total = round(
            float(pd.to_numeric(df_fiados["deuda_actual"], errors="coerce").fillna(0.0).sum()),
            2,
        )

    # Ventas de hoy y Top 5 del mes actual
    vendido_hoy_total = 0.0
    vendido_hoy_efectivo = 0.0
    vendido_hoy_yape = 0.0
    vendido_hoy_fiado = 0.0
    ganancia_limpia_hoy = 0.0
    top_5_mes = pd.DataFrame(columns=["nombre_producto", "Unidades_Vendidas", "Ingresos_Soles"])

    df_ventas = db.obtener_ventas_df()
    if not df_ventas.empty and "fecha" in df_ventas.columns:
        df_v = df_ventas.copy()
        df_v["fecha_dt"] = pd.to_datetime(df_v["fecha"], errors="coerce")
        df_v = df_v.dropna(subset=["fecha_dt"])

        if not df_v.empty:
            df_v["total_num"] = pd.to_numeric(df_v["total"], errors="coerce").fillna(0.0)
            df_v["precio_num"] = pd.to_numeric(df_v["precio_unit"], errors="coerce").fillna(0.0)
            df_v["cant_num"] = pd.to_numeric(df_v["cantidad"], errors="coerce").fillna(0).astype(int)
            df_v["metodo_norm"] = df_v["metodo_pago"].fillna("").astype(str).str.strip().str.lower()

            df_hoy = df_v[df_v["fecha_dt"].dt.date == hoy]
            if not df_hoy.empty:
                vendido_hoy_total = round(float(df_hoy["total_num"].sum()), 2)
                vendido_hoy_efectivo = round(
                    float(df_hoy.loc[df_hoy["metodo_norm"] == "efectivo", "total_num"].sum()), 2
                )
                vendido_hoy_yape = round(
                    float(df_hoy.loc[df_hoy["metodo_norm"] == "yape", "total_num"].sum()), 2
                )
                vendido_hoy_fiado = round(
                    float(df_hoy.loc[df_hoy["metodo_norm"] == "fiado", "total_num"].sum()), 2
                )

                ganancia_acum = 0.0
                for _, v_row in df_hoy.iterrows():
                    cod_v = str(v_row.get("codigo_producto", "")).strip()
                    costo_u = costos_map.get(cod_v, 0.0)
                    ganancia_acum += (float(v_row["precio_num"]) - costo_u) * int(v_row["cant_num"])
                ganancia_limpia_hoy = round(ganancia_acum, 2)

            df_mes = df_v[df_v["fecha_dt"].dt.strftime("%Y-%m") == mes_actual].copy()
            if not df_mes.empty:
                df_mes["nombre_producto"] = df_mes["nombre_producto"].fillna("Sin nombre").astype(str).str.strip()
                top_5_mes = (
                    df_mes.groupby("nombre_producto", as_index=False)
                    .agg(
                        Unidades_Vendidas=("cant_num", "sum"),
                        Ingresos_Soles=("total_num", "sum"),
                    )
                    .sort_values(by=["Unidades_Vendidas", "Ingresos_Soles"], ascending=[False, False])
                    .head(5)
                    .reset_index(drop=True)
                )
                top_5_mes["Ingresos_Soles"] = top_5_mes["Ingresos_Soles"].round(2)

    # Restar a la ganancia de hoy el costo de los productos mermados (dañados/vencidos)
    df_mermas = db.obtener_mermas_df()
    if not df_mermas.empty and "fecha" in df_mermas.columns:
        df_m = df_mermas.copy()
        df_m["fecha_dt"] = pd.to_datetime(df_m["fecha"], errors="coerce")
        df_m = df_m.dropna(subset=["fecha_dt"])
        df_m_hoy = df_m[df_m["fecha_dt"].dt.date == hoy]
        if not df_m_hoy.empty:
            perdida_mermas = pd.to_numeric(df_m_hoy["perdida_soles"], errors="coerce").fillna(0.0).sum()
            ganancia_limpia_hoy = round(ganancia_limpia_hoy - float(perdida_mermas), 2)

    return {
        "vendido_hoy_total": vendido_hoy_total,
        "vendido_hoy_efectivo": vendido_hoy_efectivo,
        "vendido_hoy_yape": vendido_hoy_yape,
        "vendido_hoy_fiado": vendido_hoy_fiado,
        "ganancia_limpia_hoy": ganancia_limpia_hoy,
        "por_cobrar_total": por_cobrar_total,
        "capital_mercaderia": capital_mercaderia,
        "lista_por_acabarse": lista_por_acabarse,
        "lista_por_vencer": lista_por_vencer,
        "top_5_mes": top_5_mes,
    }


