"""
capa_datos.py
==============
Capa de Acceso a Datos para el sistema 'Bodega Express'.
Arquitectura de 3 capas en Python utilizando exclusivamente sqlite3 y pandas.
Responsabilidad única: Persistencia y consultas a la base de datos bodega.db.
"""

import sqlite3
from datetime import datetime
from typing import Any, Dict, Optional
import pandas as pd

DB_NAME = "bodega.db"


def obtener_conexion(db_name: str = DB_NAME) -> sqlite3.Connection:
    """Devuelve un objeto de conexión SQLite con claves foráneas habilitadas."""
    conn = sqlite3.connect(db_name)
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def inicializar_bd(db_name: str = DB_NAME) -> None:
    """
    Crea las tablas necesarias en la base de datos si no existen y registra
    por defecto el usuario administrador y el proveedor inicial.
    """
    with obtener_conexion(db_name) as conn:
        cursor = conn.cursor()

        # 1. Tabla productos
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS productos (
                codigo TEXT PRIMARY KEY,
                nombre TEXT,
                categoria TEXT,
                unidad_compra TEXT,
                factor_conversion INTEGER,
                costo_paquete REAL,
                precio_venta_unit REAL,
                stock_actual INTEGER,
                stock_minimo INTEGER,
                fecha_vencimiento TEXT,
                proveedor TEXT,
                imagen_url TEXT
            );
        """)

        # 2. Tabla proveedores
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS proveedores (
                nombre TEXT PRIMARY KEY,
                telefono_whatsapp TEXT,
                lead_time_dias INTEGER
            );
        """)

        # 3. Tabla ventas
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS ventas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fecha TEXT,
                codigo_producto TEXT,
                nombre_producto TEXT,
                cantidad INTEGER,
                precio_unit REAL,
                total REAL,
                metodo_pago TEXT
            );
        """)

        # 4. Tabla pedidos
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS pedidos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fecha_creacion TEXT,
                cliente TEXT,
                whatsapp TEXT,
                resumen_items TEXT,
                detalle_json TEXT,
                total REAL,
                codigo_yape TEXT,
                estado TEXT
            );
        """)

        # 5. Tabla clientes_fiado
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS clientes_fiado (
                dni TEXT PRIMARY KEY,
                nombre TEXT,
                deuda_actual REAL,
                limite_credito REAL
            );
        """)

        # 6. Tabla mermas
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS mermas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fecha TEXT,
                codigo_producto TEXT,
                nombre_producto TEXT,
                cantidad INTEGER,
                motivo TEXT,
                perdida_soles REAL
            );
        """)

        # 7. Tabla usuarios
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS usuarios (
                usuario TEXT PRIMARY KEY,
                password TEXT,
                rol TEXT
            );
        """)

        # Datos por defecto
        cursor.execute("""
            INSERT OR IGNORE INTO usuarios (usuario, password, rol)
            VALUES (?, ?, ?);
        """, ("admin", "bodega2026", "duena"))

        cursor.execute("""
            INSERT OR IGNORE INTO proveedores (nombre, telefono_whatsapp, lead_time_dias)
            VALUES (?, ?, ?);
        """, ("Distribuidor General", "", 2))

        conn.commit()


def guardar_productos_upsert(df: pd.DataFrame, db_name: str = DB_NAME) -> None:
    """
    Inserta o actualiza productos por codigo (ON CONFLICT(codigo) DO UPDATE).
    Si en el DataFrame entrante imagen_url viene vacío o nulo, conserva el
    imagen_url que ya existía en la base de datos.
    """
    if df is None or df.empty:
        return

    query = """
        INSERT INTO productos (
            codigo, nombre, categoria, unidad_compra, factor_conversion,
            costo_paquete, precio_venta_unit, stock_actual, stock_minimo,
            fecha_vencimiento, proveedor, imagen_url
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(codigo) DO UPDATE SET
            nombre = excluded.nombre,
            categoria = excluded.categoria,
            unidad_compra = excluded.unidad_compra,
            factor_conversion = excluded.factor_conversion,
            costo_paquete = excluded.costo_paquete,
            precio_venta_unit = excluded.precio_venta_unit,
            stock_actual = excluded.stock_actual,
            stock_minimo = excluded.stock_minimo,
            fecha_vencimiento = excluded.fecha_vencimiento,
            proveedor = excluded.proveedor,
            imagen_url = CASE
                WHEN excluded.imagen_url IS NOT NULL AND TRIM(excluded.imagen_url) != ''
                THEN excluded.imagen_url
                ELSE productos.imagen_url
            END;
    """

    registros = []
    for _, row in df.iterrows():
        codigo = str(row.get("codigo", "")).strip()
        if not codigo or codigo == "nan":
            continue

        nombre = str(row.get("nombre", "")).strip() if pd.notna(row.get("nombre")) else ""
        categoria = str(row.get("categoria", "")).strip() if pd.notna(row.get("categoria")) else ""
        unidad_compra = str(row.get("unidad_compra", "")).strip() if pd.notna(row.get("unidad_compra")) else ""

        factor_conversion = int(row.get("factor_conversion", 1)) if pd.notna(row.get("factor_conversion")) else 1
        costo_paquete = float(row.get("costo_paquete", 0.0)) if pd.notna(row.get("costo_paquete")) else 0.0
        precio_venta_unit = float(row.get("precio_venta_unit", 0.0)) if pd.notna(row.get("precio_venta_unit")) else 0.0
        stock_actual = int(row.get("stock_actual", 0)) if pd.notna(row.get("stock_actual")) else 0
        stock_minimo = int(row.get("stock_minimo", 0)) if pd.notna(row.get("stock_minimo")) else 0

        fecha_venc = str(row.get("fecha_vencimiento", "")).strip() if pd.notna(row.get("fecha_vencimiento")) else ""
        proveedor = str(row.get("proveedor", "")).strip() if pd.notna(row.get("proveedor")) else ""

        # Manejo de imagen_url: None si es NaN o cadena vacía para que el CASE de SQL conserve el existente
        raw_imagen = row.get("imagen_url")
        if pd.isna(raw_imagen) or raw_imagen is None:
            imagen_url = None
        else:
            val_str = str(raw_imagen).strip()
            imagen_url = val_str if val_str and val_str.lower() not in ("nan", "none", "null") else None

        registros.append((
            codigo,
            nombre,
            categoria,
            unidad_compra,
            factor_conversion,
            costo_paquete,
            precio_venta_unit,
            stock_actual,
            stock_minimo,
            fecha_venc,
            proveedor,
            imagen_url
        ))

    if registros:
        with obtener_conexion(db_name) as conn:
            conn.executemany(query, registros)
            conn.commit()


def obtener_productos_df(db_name: str = DB_NAME) -> pd.DataFrame:
    """Devuelve toda la tabla 'productos' en un DataFrame de pandas."""
    with obtener_conexion(db_name) as conn:
        return pd.read_sql_query("SELECT * FROM productos;", conn)


def registrar_compra_reposicion(
    codigo: str,
    nuevo_costo_paquete: float,
    nuevo_stock: int,
    db_name: str = DB_NAME
) -> None:
    """Actualiza costo_paquete y stock_actual del producto identificado por su codigo."""
    with obtener_conexion(db_name) as conn:
        conn.execute("""
            UPDATE productos
            SET costo_paquete = ?, stock_actual = ?
            WHERE codigo = ?;
        """, (float(nuevo_costo_paquete), int(nuevo_stock), str(codigo)))
        conn.commit()


def actualizar_precio_venta(
    codigo: str,
    nuevo_precio: float,
    db_name: str = DB_NAME
) -> None:
    """Actualiza únicamente el precio_venta_unit del producto identificado por su codigo."""
    with obtener_conexion(db_name) as conn:
        conn.execute("""
            UPDATE productos
            SET precio_venta_unit = ?
            WHERE codigo = ?;
        """, (float(nuevo_precio), str(codigo)))
        conn.commit()


def descontar_stock(
    codigo: str,
    cantidad: int,
    db_name: str = DB_NAME
) -> None:
    """Resta unidades a stock_actual sin permitir que el valor baje de 0."""
    with obtener_conexion(db_name) as conn:
        conn.execute("""
            UPDATE productos
            SET stock_actual = MAX(0, stock_actual - ?)
            WHERE codigo = ?;
        """, (int(cantidad), str(codigo)))
        conn.commit()


def devolver_stock(
    codigo: str,
    cantidad: int,
    db_name: str = DB_NAME
) -> None:
    """Suma unidades a stock_actual."""
    with obtener_conexion(db_name) as conn:
        conn.execute("""
            UPDATE productos
            SET stock_actual = stock_actual + ?
            WHERE codigo = ?;
        """, (int(cantidad), str(codigo)))
        conn.commit()


def registrar_venta(
    codigo: str,
    nombre: str,
    cantidad: int,
    precio_unit: float,
    total: float,
    metodo_pago: str,
    fecha: Optional[str] = None,
    db_name: str = DB_NAME
) -> None:
    """Inserta un registro de venta en la tabla 'ventas'."""
    if fecha is None:
        fecha = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with obtener_conexion(db_name) as conn:
        conn.execute("""
            INSERT INTO ventas (
                fecha, codigo_producto, nombre_producto,
                cantidad, precio_unit, total, metodo_pago
            ) VALUES (?, ?, ?, ?, ?, ?, ?);
        """, (
            str(fecha),
            str(codigo),
            str(nombre),
            int(cantidad),
            float(precio_unit),
            float(total),
            str(metodo_pago)
        ))
        conn.commit()


def obtener_ventas_df(db_name: str = DB_NAME) -> pd.DataFrame:
    """Devuelve toda la tabla 'ventas' en un DataFrame de pandas."""
    with obtener_conexion(db_name) as conn:
        return pd.read_sql_query("SELECT * FROM ventas;", conn)


def registrar_pedido(
    fecha_creacion: str,
    cliente: str,
    whatsapp: str,
    resumen_items: str,
    detalle_json: str,
    total: float,
    codigo_yape: str,
    db_name: str = DB_NAME
) -> int:
    """
    Inserta un nuevo pedido con estado inicial 'Reservado' y devuelve el id generado.
    """
    with obtener_conexion(db_name) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO pedidos (
                fecha_creacion, cliente, whatsapp, resumen_items,
                detalle_json, total, codigo_yape, estado
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
        """, (
            str(fecha_creacion),
            str(cliente),
            str(whatsapp),
            str(resumen_items),
            str(detalle_json),
            float(total),
            str(codigo_yape),
            "Reservado"
        ))
        pedido_id = cursor.lastrowid
        conn.commit()
        return pedido_id


def obtener_pedidos_df(db_name: str = DB_NAME) -> pd.DataFrame:
    """Devuelve toda la tabla 'pedidos' en un DataFrame de pandas."""
    with obtener_conexion(db_name) as conn:
        return pd.read_sql_query("SELECT * FROM pedidos;", conn)


def actualizar_estado_pedido(
    pedido_id: int,
    nuevo_estado: str,
    db_name: str = DB_NAME
) -> None:
    """Actualiza el estado de un pedido dado su id."""
    with obtener_conexion(db_name) as conn:
        conn.execute("""
            UPDATE pedidos
            SET estado = ?
            WHERE id = ?;
        """, (str(nuevo_estado), int(pedido_id)))
        conn.commit()


def registrar_merma(
    codigo: str,
    nombre: str,
    cantidad: int,
    motivo: str,
    perdida_soles: float,
    fecha: Optional[str] = None,
    db_name: str = DB_NAME
) -> None:
    """Inserta un registro de merma o pérdida de inventario en la tabla 'mermas'."""
    if fecha is None:
        fecha = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with obtener_conexion(db_name) as conn:
        conn.execute("""
            INSERT INTO mermas (
                fecha, codigo_producto, nombre_producto,
                cantidad, motivo, perdida_soles
            ) VALUES (?, ?, ?, ?, ?, ?);
        """, (
            str(fecha),
            str(codigo),
            str(nombre),
            int(cantidad),
            str(motivo),
            float(perdida_soles)
        ))
        conn.commit()


def obtener_mermas_df(db_name: str = DB_NAME) -> pd.DataFrame:
    """Devuelve toda la tabla 'mermas' en un DataFrame de pandas."""
    with obtener_conexion(db_name) as conn:
        return pd.read_sql_query("SELECT * FROM mermas;", conn)


def consultar_fiado(dni: str, db_name: str = DB_NAME) -> Optional[Dict[str, Any]]:
    """
    Consulta un cliente de fiado por su DNI.
    Devuelve un diccionario con sus datos o None si no existe.
    """
    with obtener_conexion(db_name) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT dni, nombre, deuda_actual, limite_credito
            FROM clientes_fiado
            WHERE dni = ?;
        """, (str(dni),))
        row = cursor.fetchone()
        if row:
            return {
                "dni": row[0],
                "nombre": row[1],
                "deuda_actual": float(row[2]),
                "limite_credito": float(row[3])
            }
        return None


def registrar_movimiento_fiado(
    dni: str,
    nombre: str,
    monto: float,
    limite_default: float = 100.0,
    db_name: str = DB_NAME
) -> float:
    """
    Registra un movimiento en la cuenta de fiado de un cliente:
    - Suma monto (positivo para fiar, negativo para abonar).
    - La deuda no puede bajar de 0.
    - Si el cliente no existe, lo crea con limite_credito = limite_default.
    Devuelve la deuda_actual resultante.
    """
    with obtener_conexion(db_name) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT deuda_actual, limite_credito, nombre
            FROM clientes_fiado
            WHERE dni = ?;
        """, (str(dni),))
        row = cursor.fetchone()

        if row:
            deuda_previa = float(row[0])
            nueva_deuda = max(0.0, round(deuda_previa + float(monto), 2))
            nombre_final = str(nombre).strip() if str(nombre).strip() else row[2]
            cursor.execute("""
                UPDATE clientes_fiado
                SET deuda_actual = ?, nombre = ?
                WHERE dni = ?;
            """, (nueva_deuda, nombre_final, str(dni)))
        else:
            nueva_deuda = max(0.0, round(float(monto), 2))
            nombre_final = str(nombre).strip()
            cursor.execute("""
                INSERT INTO clientes_fiado (dni, nombre, deuda_actual, limite_credito)
                VALUES (?, ?, ?, ?);
            """, (str(dni), nombre_final, nueva_deuda, float(limite_default)))

        conn.commit()
        return nueva_deuda


def guardar_proveedor(
    nombre: str,
    whatsapp: str,
    lead_time: int,
    db_name: str = DB_NAME
) -> None:
    """Inserta o actualiza un proveedor por su nombre."""
    with obtener_conexion(db_name) as conn:
        conn.execute("""
            INSERT INTO proveedores (nombre, telefono_whatsapp, lead_time_dias)
            VALUES (?, ?, ?)
            ON CONFLICT(nombre) DO UPDATE SET
                telefono_whatsapp = excluded.telefono_whatsapp,
                lead_time_dias = excluded.lead_time_dias;
        """, (str(nombre), str(whatsapp), int(lead_time)))
        conn.commit()


def obtener_proveedores_df(db_name: str = DB_NAME) -> pd.DataFrame:
    """Devuelve toda la tabla 'proveedores' en un DataFrame de pandas."""
    with obtener_conexion(db_name) as conn:
        return pd.read_sql_query("SELECT * FROM proveedores;", conn)


def validar_usuario(
    usuario: str,
    password: str,
    db_name: str = DB_NAME
) -> bool:
    """
    Verifica las credenciales en la tabla 'usuarios'.
    Devuelve True si coinciden exactamente, False en caso contrario.
    """
    with obtener_conexion(db_name) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT 1 FROM usuarios
            WHERE usuario = ? AND password = ?;
        """, (str(usuario), str(password)))
        return cursor.fetchone() is not None


if __name__ == "__main__":
    print("=" * 60)
    print("Inicializando Base de Datos 'bodega.db'...")
    inicializar_bd()
    print("Base de datos y tablas inicializadas con éxito.")

    # Verificación de tablas creadas
    tablas_esperadas = [
        "productos", "proveedores", "ventas", "pedidos",
        "clientes_fiado", "mermas", "usuarios"
    ]

    with obtener_conexion() as conexion:
        cur = conexion.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';")
        tablas_existentes = {fila[0] for fila in cur.fetchall()}

    print("\nVerificación de Tablas:")
    todas_existen = True
    for t in tablas_esperadas:
        existe = t in tablas_existentes
        print(f" - [{ 'OK' if existe else 'ERROR' }] Tabla '{t}'")
        if not existe:
            todas_existen = False

    # Verificación de datos por defecto
    df_usuarios = pd.read_sql_query("SELECT * FROM usuarios;", obtener_conexion())
    admin_ok = not df_usuarios[df_usuarios["usuario"] == "admin"].empty
    print(f"\nUsuario 'admin' por defecto: { 'OK' if admin_ok else 'ERROR' }")

    df_prov = obtener_proveedores_df()
    prov_ok = not df_prov[df_prov["nombre"] == "Distribuidor General"].empty
    print(f"Proveedor 'Distribuidor General' por defecto: { 'OK' if prov_ok else 'ERROR' }")

    if todas_existen and admin_ok and prov_ok:
        print("\n¡Verificación de capa_datos.py completada con éxito!")
    else:
        print("\nHubo inconsistencias en la verificación.")
    print("=" * 60)
