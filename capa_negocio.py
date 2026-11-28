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
    Crea en memoria un archivo .xlsx (bytes) con la hoja 'Inventario' y 10 productos
    peruanos realistas usando exactamente las 12 columnas estándar.
    
    Cumple con los requerimientos industriales:
    - Productos por caja y por unidad.
    - Al menos 2 productos con stock bajo (stock_actual <= stock_minimo).
    - Al menos 2 productos que vencen en menos de 8 días desde hoy.
    - Al menos 1 producto con margen menor al 15%.
    """
    hoy = datetime.now().date()
    
    # 10 productos peruanos representativos de bodegas
    data = [
        {
            # Margen menor al 15% (Costo unit: S/ 4.20, Precio: S/ 4.80 -> Margen = 12.5%)
            "codigo": "AB-001",
            "nombre": "Arroz Extra Costeño 1kg",
            "categoria": "Abarrotes",
            "unidad_compra": "Fardo",
            "factor_conversion": 10,
            "costo_paquete": 42.00,
            "precio_venta_unit": 4.80,
            "stock_actual": 45,
            "stock_minimo": 15,
            "fecha_vencimiento": (hoy + timedelta(days=180)).strftime("%Y-%m-%d"),
            "proveedor": "Distribuidora Lima Norte",
            "imagen_url": "https://images.unsplash.com/photo-1586201375761-83865001e31c?w=400",
        },
        {
            # Stock bajo #1 (Stock: 3 <= Mínimo: 8)
            "codigo": "AC-002",
            "nombre": "Aceite Primor Premium 900ml",
            "categoria": "Aceites",
            "unidad_compra": "Caja",
            "factor_conversion": 12,
            "costo_paquete": 84.00,
            "precio_venta_unit": 8.50,
            "stock_actual": 3,
            "stock_minimo": 8,
            "fecha_vencimiento": (hoy + timedelta(days=150)).strftime("%Y-%m-%d"),
            "proveedor": "Distribuidora Lima Norte",
            "imagen_url": "https://images.unsplash.com/photo-1474979266404-7eaacbcd87c5?w=400",
        },
        {
            # Vence en < 8 días #1 (4 días) y Stock bajo #2 (Stock: 4 <= Mínimo: 12)
            "codigo": "LA-003",
            "nombre": "Leche Gloria Azul 400g",
            "categoria": "Lácteos",
            "unidad_compra": "Caja",
            "factor_conversion": 24,
            "costo_paquete": 81.60,
            "precio_venta_unit": 4.20,
            "stock_actual": 4,
            "stock_minimo": 12,
            "fecha_vencimiento": (hoy + timedelta(days=4)).strftime("%Y-%m-%d"),
            "proveedor": "Lácteos del Sur",
            "imagen_url": "https://images.unsplash.com/photo-1550583724-b2692b85b150?w=400",
        },
        {
            # Vence en < 8 días #2 (6 días)
            "codigo": "LA-004",
            "nombre": "Yogurt Gloria Fresa 1L",
            "categoria": "Lácteos",
            "unidad_compra": "Caja",
            "factor_conversion": 6,
            "costo_paquete": 33.60,
            "precio_venta_unit": 7.00,
            "stock_actual": 14,
            "stock_minimo": 6,
            "fecha_vencimiento": (hoy + timedelta(days=6)).strftime("%Y-%m-%d"),
            "proveedor": "Lácteos del Sur",
            "imagen_url": "https://images.unsplash.com/photo-1488477181946-6428a0291777?w=400",
        },
        {
            # Bebida por paquete
            "codigo": "BE-005",
            "nombre": "Gaseosa Inca Kola 500ml",
            "categoria": "Bebidas",
            "unidad_compra": "Paquete",
            "factor_conversion": 12,
            "costo_paquete": 27.60,
            "precio_venta_unit": 3.00,
            "stock_actual": 36,
            "stock_minimo": 12,
            "fecha_vencimiento": (hoy + timedelta(days=90)).strftime("%Y-%m-%d"),
            "proveedor": "Embotelladora Central",
            "imagen_url": "https://images.unsplash.com/photo-1622483767028-3f66f32aef97?w=400",
        },
        {
            # Galletas por paquete
            "codigo": "GA-006",
            "nombre": "Galletas Casino Menta 43g",
            "categoria": "Galletas y Snacks",
            "unidad_compra": "Paquete",
            "factor_conversion": 24,
            "costo_paquete": 16.80,
            "precio_venta_unit": 1.00,
            "stock_actual": 48,
            "stock_minimo": 18,
            "fecha_vencimiento": (hoy + timedelta(days=120)).strftime("%Y-%m-%d"),
            "proveedor": "Golosinas & Snacks Perú",
            "imagen_url": "https://images.unsplash.com/photo-1558961363-fa8fdf82db35?w=400",
        },
        {
            # Conservas por caja
            "codigo": "CO-007",
            "nombre": "Atún Primor Lomito 170g",
            "categoria": "Conservas",
            "unidad_compra": "Caja",
            "factor_conversion": 24,
            "costo_paquete": 108.00,
            "precio_venta_unit": 5.80,
            "stock_actual": 28,
            "stock_minimo": 10,
            "fecha_vencimiento": (hoy + timedelta(days=365)).strftime("%Y-%m-%d"),
            "proveedor": "Distribuidora Lima Norte",
            "imagen_url": "https://images.unsplash.com/photo-1534483509719-3feaee7c30da?w=400",
        },
        {
            # Limpieza por unidad (factor_conversion = 1)
            "codigo": "LI-008",
            "nombre": "Detergente Bolívar Flores 800g",
            "categoria": "Limpieza",
            "unidad_compra": "Unidad",
            "factor_conversion": 1,
            "costo_paquete": 4.80,
            "precio_venta_unit": 6.50,
            "stock_actual": 20,
            "stock_minimo": 6,
            "fecha_vencimiento": (hoy + timedelta(days=730)).strftime("%Y-%m-%d"),
            "proveedor": "Limpieza Industrial SAC",
            "imagen_url": "https://images.unsplash.com/photo-1583947215259-38e31be8751f?w=400",
        },
        {
            # Limpieza por unidad (factor_conversion = 1)
            "codigo": "LI-009",
            "nombre": "Jabón Bolívar Ropa 210g",
            "categoria": "Limpieza",
            "unidad_compra": "Unidad",
            "factor_conversion": 1,
            "costo_paquete": 2.20,
            "precio_venta_unit": 3.20,
            "stock_actual": 25,
            "stock_minimo": 8,
            "fecha_vencimiento": (hoy + timedelta(days=730)).strftime("%Y-%m-%d"),
            "proveedor": "Limpieza Industrial SAC",
            "imagen_url": "https://images.unsplash.com/photo-1607006314647-7977a11eb339?w=400",
        },
        {
            # Abarrotes por fardo
            "codigo": "AB-010",
            "nombre": "Fideos Don Vittorio Spaguetti 450g",
            "categoria": "Abarrotes",
            "unidad_compra": "Fardo",
            "factor_conversion": 20,
            "costo_paquete": 52.80,
            "precio_venta_unit": 3.20,
            "stock_actual": 30,
            "stock_minimo": 10,
            "fecha_vencimiento": (hoy + timedelta(days=240)).strftime("%Y-%m-%d"),
            "proveedor": "Distribuidora Lima Norte",
            "imagen_url": "https://images.unsplash.com/photo-1612927601601-6638404737ce?w=400",
        },
    ]

    df = pd.DataFrame(data, columns=COLUMNAS_INVENTARIO)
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

    # Normalización de fecha de vencimiento a YYYY-MM-DD
    fecha_venc_norm, _ = _normalizar_fecha_vencimiento(fecha_vencimiento)

    cat_str = str(categoria).strip() if categoria and str(categoria).strip() else "Otros"
    unid_str = str(unidad_compra).strip() if unidad_compra and str(unidad_compra).strip() else "Unidad"
    prov_str = str(proveedor).strip() if proveedor and str(proveedor).strip() else "Distribuidor General"
    img_str = str(imagen_url).strip() if imagen_url and str(imagen_url).strip().lower() not in ("nan", "none") else ""

    df_nuevo = pd.DataFrame([{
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
    }], columns=COLUMNAS_INVENTARIO)

    try:
        db.guardar_productos_upsert(df_nuevo)
    except Exception as e:
        return False, f"Error al guardar en la base de datos: {e}"

    return True, f"Producto {cod} - {nom} guardado correctamente."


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

    # Evaluación de margen
    if precio_venta_unit <= 0:
        alerta_margen = f"ALERTA: El producto no tiene precio de venta fijado (costo unitario: S/ {costo_unit_ponderado:.2f})."
    else:
        margen = (precio_venta_unit - costo_unit_ponderado) / precio_venta_unit
        margen_pct = margen * 100
        if precio_venta_unit < costo_unit_ponderado:
            alerta_margen = (
                f"¡ALERTA CRÍTICA! El nuevo costo unitario promedio (S/ {costo_unit_ponderado:.2f}) "
                f"supera el precio de venta (S/ {precio_venta_unit:.2f}). Margen negativo ({margen_pct:.1f}%)."
            )
        elif margen < 0.15:
            alerta_margen = (
                f"ADVERTENCIA: Margen bajo ({margen_pct:.1f}% < 15%). "
                f"Costo unitario: S/ {costo_unit_ponderado:.2f}, Precio: S/ {precio_venta_unit:.2f}. "
                f"Se recomienda subir el precio de venta."
            )
        else:
            alerta_margen = (
                f"Margen saludable ({margen_pct:.1f}%). "
                f"Costo unitario: S/ {costo_unit_ponderado:.2f}, Precio: S/ {precio_venta_unit:.2f}."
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
    factor = int(row["factor_conversion"]) if int(row["factor_conversion"]) > 0 else 1
    costo_unit = float(row["costo_paquete"]) / factor
    cantidad = int(cantidad)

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
    transcurrido más de 30 minutos desde fecha_creacion:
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
        if minutos_pasados > 30.0:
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
    telefono_bodega: str = "51999999999",
) -> Tuple[bool, Union[Dict[str, Any], str]]:
    """
    Valida el stock de cada ítem en carrito ([{"codigo", "nombre", "cantidad", "precio_unit"}]).
    Si hay stock suficiente:
    - Descuenta las unidades reservadas con db.descontar_stock.
    - Registra el pedido en db.registrar_pedido con hora actual y límite de 30 min.
    - Genera el enlace wa.me/{telefono_bodega}?text=... con el resumen formal.
    - Devuelve: (True, {"id": pedido_id, "hora_limite": str, "total": float, "link_whatsapp": str}).
    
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
    hora_limite_str = (ahora + timedelta(minutes=30)).strftime("%H:%M")

    total = sum(float(item.get("cantidad", 0)) * float(item.get("precio_unit", 0.0)) for item in carrito)
    total = round(total, 2)

    resumen_items_str = ", ".join(
        f"{item.get('cantidad')}x {item.get('nombre', item.get('codigo'))}" for item in carrito
    )
    detalle_json_str = json.dumps(carrito, ensure_ascii=False)

    pedido_id = db.registrar_pedido(
        fecha_creacion=fecha_creacion_str,
        cliente=str(nombre).strip(),
        whatsapp=str(whatsapp).strip(),
        resumen_items=resumen_items_str,
        detalle_json=detalle_json_str,
        total=total,
        codigo_yape=str(codigo_yape).strip(),
    )

    # Armar mensaje para WhatsApp
    lineas_items = "\n".join(
        f"  • {item.get('cantidad')}x {item.get('nombre', item.get('codigo'))} (S/ {float(item.get('precio_unit', 0)):.2f})"
        for item in carrito
    )
    yape_info = f"\n📲 *Código Yape:* {codigo_yape.strip()}" if codigo_yape.strip() else "\n⏳ *Pago:* Pendiente de confirmar (30 min de reserva)"

    mensaje_whatsapp = (
        f"🛒 *NUEVO PEDIDO WEB #{pedido_id} - BODEGA EXPRESS*\n\n"
        f"👤 *Cliente:* {nombre.strip()}\n"
        f"📱 *Teléfono:* {whatsapp.strip()}\n\n"
        f"📋 *Detalle del Pedido:*\n{lineas_items}\n\n"
        f"💰 *TOTAL A PAGAR: S/ {total:.2f}*{yape_info}\n"
        f"⏰ *Hora Límite de Reserva:* {hora_limite_str}\n\n"
        f"Por favor confirmar recepción del pedido. ¡Muchas gracias!"
    )

    link_wa = f"https://wa.me/{telefono_bodega}?text={urllib.parse.quote(mensaje_whatsapp)}"

    resultado = {
        "id": pedido_id,
        "hora_limite": hora_limite_str,
        "total": total,
        "link_whatsapp": link_wa,
    }
    return True, resultado


def gestionar_pedido_duena(pedido_id: int, accion: str) -> bool:
    """
    Gestiona el flujo de un pedido desde la perspectiva de la dueña:
    - Si accion == 'Entregado':
      Registra cada ítem en db.registrar_venta(..., metodo_pago='Pedido Web') y cambia estado a 'Entregado'.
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
    items = json.loads(detalle_json)

    accion_norm = str(accion).strip().capitalize()

    if accion_norm == "Entregado":
        for item in items:
            cod = str(item.get("codigo", "")).strip()
            nom = str(item.get("nombre", "")).strip()
            cant = int(item.get("cantidad", 0))
            p_unit = float(item.get("precio_unit", 0.0))
            tot_item = round(cant * p_unit, 2)

            db.registrar_venta(
                codigo=cod,
                nombre=nom,
                cantidad=cant,
                precio_unit=p_unit,
                total=tot_item,
                metodo_pago="Pedido Web",
            )
        db.actualizar_estado_pedido(int(pedido_id), "Entregado")
        return True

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

def registrar_venta_mostrador(
    codigo: str,
    cantidad: int,
    metodo_pago: str,
    dni_fiado: str = "",
    nombre_fiado: str = "",
) -> Dict[str, Any]:
    """
    Valida stock disponible, descuenta unidades con db.descontar_stock, registra
    la venta con db.registrar_venta y, si metodo_pago == 'Fiado', suma la deuda
    en db.registrar_movimiento_fiado.
    """
    df_prod = db.obtener_productos_df()
    prod = df_prod[df_prod["codigo"] == str(codigo).strip()]
    if prod.empty:
        raise ValueError(f"Producto con código '{codigo}' no existe.")

    row = prod.iloc[0]
    stock_act = int(row["stock_actual"])
    cantidad = int(cantidad)

    if cantidad <= 0:
        raise ValueError("La cantidad a vender debe ser mayor a 0.")

    if stock_act < cantidad:
        raise ValueError(
            f"Stock insuficiente para '{row['nombre']}'. "
            f"Disponible: {stock_act}, Solicitado: {cantidad}."
        )

    precio_unit = float(row["precio_venta_unit"])
    total = round(cantidad * precio_unit, 2)
    nombre = row["nombre"]

    db.descontar_stock(str(codigo).strip(), cantidad)
    db.registrar_venta(
        codigo=str(codigo).strip(),
        nombre=nombre,
        cantidad=cantidad,
        precio_unit=precio_unit,
        total=total,
        metodo_pago=metodo_pago,
    )

    deuda_total_fiado = None
    if str(metodo_pago).strip().lower() == "fiado":
        dni_limpio = str(dni_fiado).strip()
        if not dni_limpio:
            raise ValueError("Para ventas al Fiado es obligatorio indicar el DNI del cliente.")
        deuda_total_fiado = db.registrar_movimiento_fiado(
            dni=dni_limpio,
            nombre=str(nombre_fiado).strip(),
            monto=total,
        )

    return {
        "codigo": str(codigo).strip(),
        "nombre": nombre,
        "cantidad": cantidad,
        "precio_unit": precio_unit,
        "total": total,
        "metodo_pago": metodo_pago,
        "stock_restante": stock_act - cantidad,
        "deuda_fiado_actual": deuda_total_fiado,
    }


def consultar_fiado(dni: str) -> Optional[Dict[str, Any]]:
    """Consulta los datos de crédito y saldo fiado de un cliente por DNI."""
    return db.consultar_fiado(str(dni).strip())


def abonar_fiado(dni: str, nombre: str, monto_abono: float) -> float:
    """
    Registra un abono a la cuenta corriente del cliente (reduce la deuda).
    Devuelve la nueva deuda_actual.
    """
    monto = float(monto_abono)
    if monto <= 0:
        raise ValueError("El monto del abono debe ser mayor a 0.")
    # El abono resta a la deuda (monto negativo)
    nueva_deuda = db.registrar_movimiento_fiado(
        dni=str(dni).strip(),
        nombre=str(nombre).strip(),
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


# =====================================================================
# 8. ASISTENTE INDUSTRIAL DE CONSULTAS EN LENGUAJE NATURAL
# =====================================================================

def responder_consulta(pregunta: str) -> Tuple[str, pd.DataFrame]:
    """
    Procesa preguntas en español sobre la operación de la bodega:
    - Stock bajo / reposición urgente / quiebre de stock.
    - Vencimientos / productos por vencer / FEFO.
    - Márgenes / productos más o menos rentables.
    - Capital invertido / valor total del inventario.
    - Búsqueda por nombre o categoría de producto.
    
    Devuelve: (texto_respuesta, df_filtrado).
    """
    df_panel = obtener_panel_dueno()
    preg = str(pregunta).lower().strip()

    if df_panel.empty:
        return "El inventario de la bodega se encuentra actualmente vacío.", df_panel

    # 1. Consulta sobre stock bajo o reposición urgente
    if any(k in preg for k in ["stock bajo", "reponer", "quiebre", "agot", "minimo", "urgente"]):
        urgentes = df_panel[df_panel["estado_stock"] == "REPONER URGENTE"].sort_values(
            by=["stock_actual", "margen_pct"], ascending=[True, False]
        )
        if urgentes.empty:
            texto = "✅ Excelente noticia: Ningún producto requiere reposición urgente en este momento. Todos los stocks superan el punto de reorden (ROP)."
        else:
            texto = (
                f"⚠️ *Alerta de Reposición:* Se detectaron {len(urgentes)} producto(s) en estado 'REPONER URGENTE' "
                f"(stock actual menor o igual al ROP). Se recomienda emitir orden de compra priorizando los de mayor margen comercial."
            )
        return texto, urgentes

    # 2. Consulta sobre vencimientos o FEFO
    if any(k in preg for k in ["venc", "caduc", "fefo", "dias"]):
        fefo = df_panel[df_panel["dias_vencer"] <= 10].sort_values(by="dias_vencer", ascending=True)
        vencidos = fefo[fefo["dias_vencer"] < 0]
        por_vencer = fefo[fefo["dias_vencer"] >= 0]

        texto = (
            f"📅 *Análisis FEFO de Vencimientos:*\n"
            f"- Productos Vencidos: {len(vencidos)} (deben registrarse como merma de inmediato).\n"
            f"- Próximos a vencer (<= 10 días): {len(por_vencer)} (aplican automáticamente al 20% de descuento en el catálogo web)."
        )
        return texto, fefo

    # 3. Consulta sobre márgenes y rentabilidad
    if any(k in preg for k in ["margen", "rentab", "ganancia", "utilidad"]):
        if any(b in preg for b in ["bajo", "menor", "peor", "minimo"]):
            df_margen = df_panel.sort_values(by="margen_pct", ascending=True)
            bajos_15 = df_panel[df_panel["margen_pct"] < 15.0]
            texto = (
                f"📊 *Productos con Menor Margen Comercial:*\n"
                f"Hay {len(bajos_15)} producto(s) con margen inferior al 15%. "
                f"Se sugiere evaluar el 'precio_sugerido' para proteger la rentabilidad del negocio."
            )
        else:
            df_margen = df_panel.sort_values(by="margen_pct", ascending=False)
            margen_prom = df_panel["margen_pct"].mean()
            texto = (
                f"📈 *Rentabilidad del Negocio:*\n"
                f"El margen comercial promedio de la bodega es de {margen_prom:.1f}%. "
                f"Se muestran los productos ordenados de mayor a menor rentabilidad."
            )
        return texto, df_margen

    # 4. Consulta sobre capital invertido o valor del inventario
    if any(k in preg for k in ["capital", "invertido", "inversion", "dinero", "valor", "cuanto"]):
        total_valor = df_panel["valor_inventario"].sum()
        total_items = df_panel["stock_actual"].sum()
        total_skus = len(df_panel)
        df_inv = df_panel.sort_values(by="valor_inventario", ascending=False)
        texto = (
            f"💰 *Capital Invertido en Inventario:*\n"
            f"- Valorización Total: S/ {total_valor:,.2f}\n"
            f"- Variedad de SKUs: {total_skus} productos\n"
            f"- Unidades Totales en Tienda: {total_items:,} unidades."
        )
        return texto, df_inv

    # 5. Búsqueda por nombre o categoría
    palabras = [p for p in preg.split() if len(p) >= 3 and p not in ["que", "donde", "tiene", "tienes", "para", "los", "las", "por", "con"]]
    filtro = pd.Series(False, index=df_panel.index)
    for p in palabras:
        filtro = filtro | df_panel["nombre"].str.lower().str.contains(p, na=False) | df_panel["categoria"].str.lower().str.contains(p, na=False)

    df_encontrados = df_panel[filtro]
    if not df_encontrados.empty:
        texto = f"🔍 Se encontraron {len(df_encontrados)} producto(s) coincidentes con su búsqueda:"
        return texto, df_encontrados

    # 6. Respuesta por defecto con resumen ejecutivo
    texto = (
        f"ℹ️ *Resumen General del Inventario:*\n"
        f"- Total Productos: {len(df_panel)}\n"
        f"- Reposición Urgente: {len(df_panel[df_panel['estado_stock'] == 'REPONER URGENTE'])}\n"
        f"- Por vencer (<= 10 días): {len(df_panel[df_panel['dias_vencer'] <= 10])}\n"
        f"- Valorización de Inventario: S/ {df_panel['valor_inventario'].sum():,.2f}."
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

