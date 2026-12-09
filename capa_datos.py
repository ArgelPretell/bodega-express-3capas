"""
capa_datos.py
==============
Capa de Acceso a Datos para el sistema 'Bodega Express'.
Arquitectura de 3 capas en Python utilizando exclusivamente sqlite3 y pandas.
Responsabilidad única: Persistencia y consultas a la base de datos bodega.db.
"""

from contextlib import closing
from datetime import datetime
import json
import os
import sqlite3
import tempfile
from typing import Any, Dict, List, Optional, Union
import pandas as pd

DB_NAME = "bodega.db"


def obtener_conexion(db_name: str = DB_NAME) -> sqlite3.Connection:
    """Devuelve un objeto de conexión SQLite con claves foráneas habilitadas."""
    conn = sqlite3.connect(db_name)
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def _serializar_json(valor: Any, default: str = "") -> str:
    """Convierte dicts/listas en JSON string o devuelve una cadena normalizada."""
    if valor is None:
        return default
    if isinstance(valor, (dict, list)):
        return json.dumps(valor, ensure_ascii=False)
    return str(valor)


def _registrar_kardex(
    cursor: sqlite3.Cursor,
    codigo_producto: str,
    tipo_movimiento: str,
    cantidad: int,
    stock_resultante: int,
    referencia: str,
    fecha: Optional[str] = None,
) -> None:
    """Inserta un movimiento en kardex_movimientos usando el cursor activo."""
    fecha_mov = fecha or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("""
        INSERT INTO kardex_movimientos (
            fecha, codigo_producto, tipo_movimiento,
            cantidad, stock_resultante, referencia
        ) VALUES (?, ?, ?, ?, ?, ?);
    """, (
        str(fecha_mov),
        str(codigo_producto),
        str(tipo_movimiento),
        int(cantidad),
        int(stock_resultante),
        str(referencia),
    ))


def crear_respaldo_bd(
    db_name: str = DB_NAME,
    carpeta_backups: str = "backups",
) -> Optional[str]:
    """
    Crea una copia de respaldo diaria fechada (bodega_YYYY-MM-DD.db) usando
    la API nativa conn.backup() de SQLite, solo si aún no existe el respaldo
    del día actual. Devuelve la ruta generada o None si no se creó.
    """
    if not db_name or not os.path.exists(db_name):
        return None

    fecha_hoy = datetime.now().strftime("%Y-%m-%d")
    ruta_backup = os.path.join(carpeta_backups, f"bodega_{fecha_hoy}.db")
    if os.path.exists(ruta_backup):
        return None

    os.makedirs(carpeta_backups, exist_ok=True)
    with closing(obtener_conexion(db_name)) as src_conn, closing(sqlite3.connect(ruta_backup)) as dst_conn:
        src_conn.backup(dst_conn)

    return ruta_backup


def inicializar_bd(db_name: str = DB_NAME) -> None:
    """
    Crea las tablas necesarias en la base de datos si no existen y registra
    por defecto el usuario administrador y el proveedor inicial.
    """
    with closing(obtener_conexion(db_name)) as conn, conn:
        cursor = conn.cursor()

        # 1. Tabla categorias
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS categorias (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT UNIQUE NOT NULL
            );
        """)

        # 2. Tabla productos
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS productos (
                codigo TEXT PRIMARY KEY,
                nombre TEXT,
                categoria TEXT,
                unidad_compra TEXT,
                factor_conversion INTEGER,
                costo_paquete REAL,
                precio_venta_unit REAL CHECK (precio_venta_unit >= 0),
                stock_actual INTEGER CHECK (stock_actual >= 0),
                stock_minimo INTEGER,
                fecha_vencimiento TEXT,
                proveedor TEXT,
                imagen_url TEXT
            );
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_productos_vencimiento
            ON productos(fecha_vencimiento);
        """)

        # 3. Tabla proveedores
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS proveedores (
                nombre TEXT PRIMARY KEY,
                telefono_whatsapp TEXT,
                lead_time_dias INTEGER
            );
        """)

        # 4. Tabla ventas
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

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_ventas_fecha
            ON ventas(fecha);
        """)

        # 5. Tabla detalle_ventas
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS detalle_ventas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                venta_id INTEGER,
                codigo_producto TEXT,
                cantidad INTEGER,
                precio_unit REAL,
                subtotal REAL,
                FOREIGN KEY(venta_id) REFERENCES ventas(id),
                FOREIGN KEY(codigo_producto) REFERENCES productos(codigo)
            );
        """)

        # 6. Tabla pedidos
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

        # 7. Tabla detalle_pedidos
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS detalle_pedidos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pedido_id INTEGER,
                codigo_producto TEXT,
                cantidad INTEGER,
                precio_unit REAL,
                FOREIGN KEY(pedido_id) REFERENCES pedidos(id),
                FOREIGN KEY(codigo_producto) REFERENCES productos(codigo)
            );
        """)

        # 8. Tabla kardex_movimientos
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS kardex_movimientos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fecha TEXT,
                codigo_producto TEXT,
                tipo_movimiento TEXT,
                cantidad INTEGER,
                stock_resultante INTEGER,
                referencia TEXT,
                FOREIGN KEY(codigo_producto) REFERENCES productos(codigo)
            );
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_kardex_codigo_producto
            ON kardex_movimientos(codigo_producto);
        """)

        # 9. Tabla boletas
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS boletas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                numero_boleta TEXT UNIQUE,
                fecha TEXT,
                cliente_nombre TEXT,
                cliente_dni TEXT,
                metodo_pago TEXT,
                origen TEXT,
                items_json TEXT,
                total REAL
            );
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_boletas_cliente_dni
            ON boletas(cliente_dni);
        """)

        # 10. Tabla historial_cambios_inventario
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS historial_cambios_inventario (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fecha TEXT,
                codigo_producto TEXT,
                nombre_producto TEXT,
                accion TEXT,
                resumen_cambio TEXT,
                estado_anterior_json TEXT,
                estado_nuevo_json TEXT,
                revertido INTEGER DEFAULT 0
            );
        """)

        # 11. Tabla clientes_fiado
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS clientes_fiado (
                dni TEXT PRIMARY KEY,
                nombre TEXT,
                deuda_actual REAL,
                limite_credito REAL
            );
        """)

        # 12. Tabla mermas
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

        # 13. Tabla usuarios
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS usuarios (
                usuario TEXT PRIMARY KEY,
                password TEXT,
                rol TEXT
            );
        """)

        # Migraciones seguras para bases de datos existentes
        migraciones = [
            "ALTER TABLE pedidos ADD COLUMN metodo_pago TEXT DEFAULT 'Efectivo';",
            "ALTER TABLE pedidos ADD COLUMN billete_pago REAL DEFAULT 0.0;",
            "ALTER TABLE clientes_fiado ADD COLUMN telefono TEXT DEFAULT '';",
        ]
        for sql_migracion in migraciones:
            try:
                cursor.execute(sql_migracion)
            except sqlite3.OperationalError:
                pass

        # Sincronizar categorías existentes si la BD ya contenía productos
        cursor.execute("""
            INSERT OR IGNORE INTO categorias (nombre)
            SELECT DISTINCT TRIM(categoria)
            FROM productos
            WHERE categoria IS NOT NULL AND TRIM(categoria) != '';
        """)

        # Datos por defecto
        cursor.execute("""
            INSERT OR IGNORE INTO usuarios (usuario, password, rol)
            VALUES (?, ?, ?);
        """, ("admin", "2026", "duena"))
        cursor.execute("""
            UPDATE usuarios
            SET password = '2026'
            WHERE usuario = 'admin';
        """)

        cursor.execute("""
            INSERT OR IGNORE INTO proveedores (nombre, telefono_whatsapp, lead_time_dias)
            VALUES (?, ?, ?);
        """, ("Distribuidor General", "", 2))

    if db_name == DB_NAME:
        crear_respaldo_bd(db_name=db_name)


def guardar_productos_upsert(df: pd.DataFrame, db_name: str = DB_NAME) -> None:
    """
    Inserta o actualiza productos por codigo (ON CONFLICT(codigo) DO UPDATE).
    Si en el DataFrame entrante imagen_url viene vacío o nulo, conserva el
    imagen_url que ya existía en la base de datos.
    Sincroniza las categorías registradas en la tabla 'categorias'.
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
    categorias_unicas = set()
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

        if categoria:
            categorias_unicas.add(categoria)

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
        with closing(obtener_conexion(db_name)) as conn, conn:
            if categorias_unicas:
                conn.executemany(
                    "INSERT OR IGNORE INTO categorias (nombre) VALUES (?);",
                    [(cat,) for cat in sorted(categorias_unicas)],
                )
            conn.executemany(query, registros)


def obtener_productos_df(db_name: str = DB_NAME) -> pd.DataFrame:
    """Devuelve toda la tabla 'productos' en un DataFrame de pandas."""
    with closing(obtener_conexion(db_name)) as conn:
        return pd.read_sql_query("SELECT * FROM productos;", conn)


def registrar_compra_reposicion(
    codigo: str,
    nuevo_costo_paquete: float,
    nuevo_stock: int,
    db_name: str = DB_NAME
) -> None:
    """Actualiza costo_paquete y stock_actual del producto y registra el ingreso en el kardex."""
    codigo_str = str(codigo)
    nuevo_costo = float(nuevo_costo_paquete)
    stock_final = int(nuevo_stock)

    with closing(obtener_conexion(db_name)) as conn, conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT stock_actual FROM productos WHERE codigo = ?;",
            (codigo_str,),
        )
        fila = cursor.fetchone()
        if not fila:
            return

        stock_previo = int(fila[0])
        cursor.execute("""
            UPDATE productos
            SET costo_paquete = ?, stock_actual = ?
            WHERE codigo = ?;
        """, (nuevo_costo, stock_final, codigo_str))

        _registrar_kardex(
            cursor=cursor,
            codigo_producto=codigo_str,
            tipo_movimiento="REPOSICION",
            cantidad=stock_final - stock_previo,
            stock_resultante=stock_final,
            referencia=f"Compra reposición (costo paq: {nuevo_costo:.2f})",
        )


def actualizar_precio_venta(
    codigo: str,
    nuevo_precio: float,
    db_name: str = DB_NAME
) -> None:
    """Actualiza únicamente el precio_venta_unit del producto identificado por su codigo."""
    with closing(obtener_conexion(db_name)) as conn, conn:
        conn.execute("""
            UPDATE productos
            SET precio_venta_unit = ?
            WHERE codigo = ?;
        """, (float(nuevo_precio), str(codigo)))


def descontar_stock(
    codigo: str,
    cantidad: int,
    db_name: str = DB_NAME
) -> None:
    """Resta unidades a stock_actual sin permitir que baje de 0 y registra la salida en el kardex."""
    codigo_str = str(codigo)
    cantidad_int = int(cantidad)

    with closing(obtener_conexion(db_name)) as conn, conn:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE productos
            SET stock_actual = MAX(0, stock_actual - ?)
            WHERE codigo = ?;
        """, (cantidad_int, codigo_str))

        if cursor.rowcount > 0:
            cursor.execute(
                "SELECT stock_actual FROM productos WHERE codigo = ?;",
                (codigo_str,),
            )
            fila = cursor.fetchone()
            if fila:
                _registrar_kardex(
                    cursor=cursor,
                    codigo_producto=codigo_str,
                    tipo_movimiento="SALIDA",
                    cantidad=cantidad_int,
                    stock_resultante=int(fila[0]),
                    referencia="Descuento de stock",
                )


def devolver_stock(
    codigo: str,
    cantidad: int,
    db_name: str = DB_NAME
) -> None:
    """Suma unidades a stock_actual y registra la entrada en el kardex."""
    codigo_str = str(codigo)
    cantidad_int = int(cantidad)

    with closing(obtener_conexion(db_name)) as conn, conn:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE productos
            SET stock_actual = stock_actual + ?
            WHERE codigo = ?;
        """, (cantidad_int, codigo_str))

        if cursor.rowcount > 0:
            cursor.execute(
                "SELECT stock_actual FROM productos WHERE codigo = ?;",
                (codigo_str,),
            )
            fila = cursor.fetchone()
            if fila:
                _registrar_kardex(
                    cursor=cursor,
                    codigo_producto=codigo_str,
                    tipo_movimiento="ENTRADA",
                    cantidad=cantidad_int,
                    stock_resultante=int(fila[0]),
                    referencia="Devolución de stock",
                )


def _insertar_venta_cursor(
    cursor: sqlite3.Cursor,
    fecha: str,
    codigo: str,
    nombre: str,
    cantidad: int,
    precio_unit: float,
    total: float,
    metodo_pago: str,
) -> int:
    """Inserta un registro en 'ventas' y su desglose en 'detalle_ventas'."""
    codigo_str = str(codigo)
    cantidad_int = int(cantidad)
    precio_float = float(precio_unit)
    total_float = float(total)

    cursor.execute("""
        INSERT INTO ventas (
            fecha, codigo_producto, nombre_producto,
            cantidad, precio_unit, total, metodo_pago
        ) VALUES (?, ?, ?, ?, ?, ?, ?);
    """, (
        str(fecha),
        codigo_str,
        str(nombre),
        cantidad_int,
        precio_float,
        total_float,
        str(metodo_pago),
    ))
    venta_id = cursor.lastrowid

    cursor.execute("""
        INSERT INTO detalle_ventas (
            venta_id, codigo_producto, cantidad, precio_unit, subtotal
        ) VALUES (?, ?, ?, ?, ?);
    """, (
        venta_id,
        codigo_str,
        cantidad_int,
        precio_float,
        total_float,
    ))
    return venta_id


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
    """Inserta un registro de venta en 'ventas' y su desglose en 'detalle_ventas'."""
    if fecha is None:
        fecha = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with closing(obtener_conexion(db_name)) as conn, conn:
        _insertar_venta_cursor(
            cursor=conn.cursor(),
            fecha=fecha,
            codigo=codigo,
            nombre=nombre,
            cantidad=cantidad,
            precio_unit=precio_unit,
            total=total,
            metodo_pago=metodo_pago,
        )


def obtener_ventas_df(db_name: str = DB_NAME) -> pd.DataFrame:
    """Devuelve toda la tabla 'ventas' en un DataFrame de pandas."""
    with closing(obtener_conexion(db_name)) as conn:
        return pd.read_sql_query("SELECT * FROM ventas;", conn)


def registrar_pedido(
    fecha_creacion: str,
    cliente: str,
    whatsapp: str,
    resumen_items: str,
    detalle_json: str,
    total: float,
    codigo_yape: str,
    metodo_pago: str = "Efectivo",
    billete_pago: float = 0.0,
    db_name: str = DB_NAME
) -> int:
    """
    Inserta un nuevo pedido con estado inicial 'Reservado', registra el desglose
    en 'detalle_pedidos' y devuelve el id generado.
    """
    with closing(obtener_conexion(db_name)) as conn, conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO pedidos (
                fecha_creacion, cliente, whatsapp, resumen_items,
                detalle_json, total, codigo_yape, estado,
                metodo_pago, billete_pago
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """, (
            str(fecha_creacion),
            str(cliente),
            str(whatsapp),
            str(resumen_items),
            str(detalle_json),
            float(total),
            str(codigo_yape),
            "Reservado",
            str(metodo_pago).strip() if metodo_pago else "Efectivo",
            float(billete_pago) if billete_pago is not None else 0.0,
        ))
        pedido_id = cursor.lastrowid

        try:
            items = json.loads(detalle_json) if detalle_json else []
        except (json.JSONDecodeError, TypeError):
            items = []

        if isinstance(items, list):
            detalles = []
            for item in items:
                if not isinstance(item, dict):
                    continue
                cod = str(item.get("codigo", "")).strip()
                if not cod:
                    continue
                cant = int(item.get("cantidad", 0))
                p_unit = float(item.get("precio_unit", 0.0))
                detalles.append((pedido_id, cod, cant, p_unit))

            if detalles:
                cursor.executemany("""
                    INSERT INTO detalle_pedidos (
                        pedido_id, codigo_producto, cantidad, precio_unit
                    ) VALUES (?, ?, ?, ?);
                """, detalles)

        return pedido_id


def obtener_pedidos_df(db_name: str = DB_NAME) -> pd.DataFrame:
    """Devuelve toda la tabla 'pedidos' en un DataFrame de pandas."""
    with closing(obtener_conexion(db_name)) as conn:
        return pd.read_sql_query("SELECT * FROM pedidos;", conn)


def actualizar_estado_pedido(
    pedido_id: int,
    nuevo_estado: str,
    db_name: str = DB_NAME
) -> None:
    """Actualiza el estado de un pedido dado su id."""
    with closing(obtener_conexion(db_name)) as conn, conn:
        conn.execute("""
            UPDATE pedidos
            SET estado = ?
            WHERE id = ?;
        """, (str(nuevo_estado), int(pedido_id)))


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

    with closing(obtener_conexion(db_name)) as conn, conn:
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


def obtener_mermas_df(db_name: str = DB_NAME) -> pd.DataFrame:
    """Devuelve toda la tabla 'mermas' en un DataFrame de pandas."""
    with closing(obtener_conexion(db_name)) as conn:
        return pd.read_sql_query("SELECT * FROM mermas;", conn)


def consultar_fiado(identificador: str, db_name: str = DB_NAME) -> Optional[Dict[str, Any]]:
    """
    Consulta un cliente de fiado por su DNI o teléfono.
    Devuelve un diccionario con sus datos o None si no existe.
    """
    ident_limpio = str(identificador).strip() if identificador is not None else ""
    if not ident_limpio:
        return None

    with closing(obtener_conexion(db_name)) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT dni, nombre, deuda_actual, limite_credito, COALESCE(telefono, '')
            FROM clientes_fiado
            WHERE dni = ? OR telefono = ?
            ORDER BY CASE WHEN dni = ? THEN 0 ELSE 1 END
            LIMIT 1;
        """, (ident_limpio, ident_limpio, ident_limpio))
        row = cursor.fetchone()
        if row:
            return {
                "dni": row[0],
                "nombre": row[1],
                "deuda_actual": float(row[2]),
                "limite_credito": float(row[3]),
                "telefono": str(row[4]) if row[4] is not None else "",
            }
        return None


def _registrar_movimiento_fiado_cursor(
    cursor: sqlite3.Cursor,
    dni: str,
    nombre: str,
    monto: float,
    limite_default: float = 100.0,
    telefono: str = "",
) -> float:
    """Actualiza o inserta un cliente de fiado usando el cursor activo."""
    dni_limpio = str(dni).strip()
    tel_limpio = str(telefono).strip() if telefono is not None else ""

    cursor.execute("""
        SELECT deuda_actual, limite_credito, nombre, COALESCE(telefono, '')
        FROM clientes_fiado
        WHERE dni = ?;
    """, (dni_limpio,))
    row = cursor.fetchone()

    if row:
        deuda_previa = float(row[0])
        nueva_deuda = max(0.0, round(deuda_previa + float(monto), 2))
        nombre_final = str(nombre).strip() if str(nombre).strip() else row[2]
        tel_final = tel_limpio if tel_limpio else (str(row[3]) if row[3] is not None else "")
        cursor.execute("""
            UPDATE clientes_fiado
            SET deuda_actual = ?, nombre = ?, telefono = ?
            WHERE dni = ?;
        """, (nueva_deuda, nombre_final, tel_final, dni_limpio))
    else:
        nueva_deuda = max(0.0, round(float(monto), 2))
        nombre_final = str(nombre).strip()
        cursor.execute("""
            INSERT INTO clientes_fiado (dni, nombre, deuda_actual, limite_credito, telefono)
            VALUES (?, ?, ?, ?, ?);
        """, (dni_limpio, nombre_final, nueva_deuda, float(limite_default), tel_limpio))

    return nueva_deuda


def registrar_movimiento_fiado(
    dni: str,
    nombre: str,
    monto: float,
    limite_default: float = 100.0,
    telefono: str = "",
    db_name: str = DB_NAME
) -> float:
    """
    Registra un movimiento en la cuenta de fiado de un cliente:
    - Suma monto (positivo para fiar, negativo para abonar).
    - La deuda no puede bajar de 0.
    - Si el cliente no existe, lo crea con limite_credito = limite_default.
    - Si se proporciona telefono, lo guarda o actualiza.
    Devuelve la deuda_actual resultante.
    """
    with closing(obtener_conexion(db_name)) as conn, conn:
        return _registrar_movimiento_fiado_cursor(
            cursor=conn.cursor(),
            dni=dni,
            nombre=nombre,
            monto=monto,
            limite_default=limite_default,
            telefono=telefono,
        )


def obtener_clientes_fiado_df(db_name: str = DB_NAME) -> pd.DataFrame:
    """Devuelve toda la tabla 'clientes_fiado' en un DataFrame de pandas."""
    with closing(obtener_conexion(db_name)) as conn:
        return pd.read_sql_query("SELECT * FROM clientes_fiado;", conn)


def guardar_proveedor(
    nombre: str,
    whatsapp: str,
    lead_time: int,
    db_name: str = DB_NAME
) -> None:
    """Inserta o actualiza un proveedor por su nombre."""
    with closing(obtener_conexion(db_name)) as conn, conn:
        conn.execute("""
            INSERT INTO proveedores (nombre, telefono_whatsapp, lead_time_dias)
            VALUES (?, ?, ?)
            ON CONFLICT(nombre) DO UPDATE SET
                telefono_whatsapp = excluded.telefono_whatsapp,
                lead_time_dias = excluded.lead_time_dias;
        """, (str(nombre), str(whatsapp), int(lead_time)))


def obtener_proveedores_df(db_name: str = DB_NAME) -> pd.DataFrame:
    """Devuelve toda la tabla 'proveedores' en un DataFrame de pandas."""
    with closing(obtener_conexion(db_name)) as conn:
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
    with closing(obtener_conexion(db_name)) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT 1 FROM usuarios
            WHERE usuario = ? AND password = ?;
        """, (str(usuario), str(password)))
        return cursor.fetchone() is not None


def _siguiente_numero_boleta(cursor: sqlite3.Cursor) -> str:
    """Genera el siguiente correlativo B001-XXXXX usando el cursor activo."""
    cursor.execute("""
        SELECT numero_boleta FROM boletas
        WHERE numero_boleta LIKE 'B001-%'
        ORDER BY id DESC LIMIT 1;
    """)
    ultima = cursor.fetchone()
    siguiente_num = 1
    if ultima and ultima[0]:
        partes = str(ultima[0]).split("-")
        if len(partes) == 2 and partes[1].isdigit():
            siguiente_num = int(partes[1]) + 1
        else:
            cursor.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM boletas;")
            siguiente_num = int(cursor.fetchone()[0])
    return f"B001-{siguiente_num:05d}"


def _insertar_boleta_cursor(
    cursor: sqlite3.Cursor,
    fecha: str,
    cliente_nombre: str,
    cliente_dni: str,
    metodo_pago: str,
    origen: str,
    items_json: Union[str, List[Dict[str, Any]]],
    total: float,
) -> Dict[str, Any]:
    """Genera el correlativo B001-XXXXX e inserta la boleta usando el cursor activo."""
    items_str = _serializar_json(items_json, default="[]")
    cliente_nom_str = str(cliente_nombre).strip()
    cliente_dni_str = str(cliente_dni).strip()
    metodo_str = str(metodo_pago).strip()
    origen_str = str(origen).strip()
    total_float = float(total)
    numero_boleta = _siguiente_numero_boleta(cursor)

    cursor.execute("""
        INSERT INTO boletas (
            numero_boleta, fecha, cliente_nombre, cliente_dni,
            metodo_pago, origen, items_json, total
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
    """, (
        numero_boleta,
        str(fecha),
        cliente_nom_str,
        cliente_dni_str,
        metodo_str,
        origen_str,
        items_str,
        total_float,
    ))
    boleta_id = cursor.lastrowid

    return {
        "id": boleta_id,
        "numero_boleta": numero_boleta,
        "fecha": str(fecha),
        "cliente_nombre": cliente_nom_str,
        "cliente_dni": cliente_dni_str,
        "metodo_pago": metodo_str,
        "origen": origen_str,
        "items_json": items_str,
        "total": total_float,
    }


def registrar_boleta(
    cliente_nombre: str = "Cliente General",
    cliente_dni: str = "",
    metodo_pago: str = "Efectivo",
    origen: str = "Mostrador",
    items_json: Union[str, List[Dict[str, Any]]] = "[]",
    total: float = 0.0,
    fecha: Optional[str] = None,
    db_name: str = DB_NAME,
) -> Dict[str, Any]:
    """
    Emite y persiste una boleta generando automáticamente el correlativo
    B001-00001, B001-00002, etc. Devuelve el diccionario con los datos creados.
    """
    fecha_final = fecha or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with closing(obtener_conexion(db_name)) as conn, conn:
        return _insertar_boleta_cursor(
            cursor=conn.cursor(),
            fecha=fecha_final,
            cliente_nombre=cliente_nombre,
            cliente_dni=cliente_dni,
            metodo_pago=metodo_pago,
            origen=origen,
            items_json=items_json,
            total=total,
        )


def ejecutar_venta_mostrador_atomica(
    items_preparados: List[Dict[str, Any]],
    metodo_pago: str,
    total_general: float,
    cliente_nombre: str = "Cliente General",
    cliente_dni: str = "",
    es_fiado: bool = False,
    items_boleta: Optional[List[Dict[str, Any]]] = None,
    fecha_venta: Optional[str] = None,
    db_name: str = DB_NAME,
) -> Dict[str, Any]:
    """
    Ejecuta en una única transacción atómica SQLite una venta de mostrador:
    valida stock, descuenta inventario, registra kardex ('SALIDA'), inserta
    ventas y detalle_ventas, actualiza clientes_fiado si es fiado, y emite
    la boleta consolidada con origen 'Mostrador'.
    Ante cualquier error (p. ej. stock insuficiente), lanza ValueError y
    SQLite revierte toda la operación mediante ROLLBACK automático.
    """
    if not items_preparados:
        raise ValueError("El carrito de venta no puede estar vacío.")

    fecha_final = str(fecha_venta) if fecha_venta else datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    metodo_str = str(metodo_pago).strip() if metodo_pago is not None else ""
    cliente_nom_str = str(cliente_nombre).strip() if cliente_nombre is not None else ""
    if not cliente_nom_str:
        cliente_nom_str = "Cliente General"
    cliente_dni_str = str(cliente_dni).strip() if cliente_dni is not None else ""
    total_float = float(total_general)

    with closing(obtener_conexion(db_name)) as conn, conn:
        cursor = conn.cursor()
        items_boleta_calc: List[Dict[str, Any]] = []

        for item in items_preparados:
            if not isinstance(item, dict):
                raise ValueError("Formato de ítem inválido en items_preparados.")

            cod_str = str(item.get("codigo", "")).strip()
            if not cod_str:
                raise ValueError("El código del producto es obligatorio.")

            try:
                cantidad_int = int(item.get("cantidad", 0))
            except (TypeError, ValueError) as exc:
                raise ValueError(f"Cantidad inválida para el producto '{cod_str}'.") from exc

            if cantidad_int <= 0:
                raise ValueError(f"La cantidad para '{cod_str}' debe ser mayor a 0.")

            cursor.execute("""
                SELECT nombre, precio_venta_unit, stock_actual
                FROM productos
                WHERE codigo = ?;
            """, (cod_str,))
            fila = cursor.fetchone()
            if not fila:
                raise ValueError(f"Producto con código '{cod_str}' no existe.")

            nombre_bd = str(fila[0] or "").strip()
            precio_bd = float(fila[1])
            stock_actual = int(fila[2])

            if stock_actual < cantidad_int:
                raise ValueError(
                    f"Stock insuficiente para '{nombre_bd or cod_str}'. "
                    f"Disponible: {stock_actual}, Solicitado: {cantidad_int}."
                )

            nuevo_stock = stock_actual - cantidad_int
            cursor.execute("""
                UPDATE productos
                SET stock_actual = ?
                WHERE codigo = ?;
            """, (nuevo_stock, cod_str))

            _registrar_kardex(
                cursor=cursor,
                codigo_producto=cod_str,
                tipo_movimiento="SALIDA",
                cantidad=cantidad_int,
                stock_resultante=nuevo_stock,
                referencia="Venta mostrador",
                fecha=fecha_final,
            )

            nombre_item = str(item.get("nombre") or nombre_bd).strip()
            precio_float = (
                float(item["precio_unit"])
                if item.get("precio_unit") is not None
                else precio_bd
            )
            subtotal_float = (
                float(item["subtotal"])
                if item.get("subtotal") is not None
                else round(cantidad_int * precio_float, 2)
            )

            _insertar_venta_cursor(
                cursor=cursor,
                fecha=fecha_final,
                codigo=cod_str,
                nombre=nombre_item,
                cantidad=cantidad_int,
                precio_unit=precio_float,
                total=subtotal_float,
                metodo_pago=metodo_str,
            )

            items_boleta_calc.append({
                "codigo": cod_str,
                "nombre": nombre_item,
                "cantidad": cantidad_int,
                "precio_unit": precio_float,
                "subtotal": subtotal_float,
            })

        deuda_actual: Optional[float] = None
        if es_fiado:
            if not cliente_dni_str:
                raise ValueError("El DNI del cliente es obligatorio para ventas al fiado.")
            deuda_actual = _registrar_movimiento_fiado_cursor(
                cursor=cursor,
                dni=cliente_dni_str,
                nombre=cliente_nom_str,
                monto=total_float,
                limite_default=100.0,
            )

        items_para_boleta = items_boleta if items_boleta is not None else items_boleta_calc
        dict_boleta = _insertar_boleta_cursor(
            cursor=cursor,
            fecha=fecha_final,
            cliente_nombre=cliente_nom_str,
            cliente_dni=cliente_dni_str,
            metodo_pago=metodo_str,
            origen="Mostrador",
            items_json=items_para_boleta,
            total=total_float,
        )

        return {
            "deuda_fiado_actual": deuda_actual,
            "boleta": dict_boleta,
        }


def obtener_boletas_df(db_name: str = DB_NAME) -> pd.DataFrame:
    """Devuelve toda la tabla 'boletas' en un DataFrame de pandas."""
    with closing(obtener_conexion(db_name)) as conn:
        return pd.read_sql_query("SELECT * FROM boletas;", conn)


def anular_ultima_venta_pos(db_name: str = DB_NAME) -> Optional[Dict[str, Any]]:
    """
    Anula la última boleta emitida con origen = 'Mostrador' en una misma transacción:
    - Devuelve el stock y registra 'ANULACION' en kardex_movimientos.
    - Resta el total de clientes_fiado si fue Fiado.
    - Elimina las ventas asociadas por exactitud de tiempo y código.
    """
    with closing(obtener_conexion(db_name)) as conn, conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, numero_boleta, cliente_dni, metodo_pago, items_json, total, fecha
            FROM boletas
            WHERE origen = 'Mostrador'
            ORDER BY id DESC
            LIMIT 1;
        """)
        boleta = cursor.fetchone()
        if not boleta:
            return None

        boleta_id, numero_boleta, cliente_dni, metodo_pago, items_json, total, fecha_bol = boleta

        try:
            items = json.loads(items_json) if items_json else []
        except (json.JSONDecodeError, TypeError):
            items = []
        if not isinstance(items, list):
            items = []

        metodo_str = str(metodo_pago).strip() if metodo_pago is not None else ""
        total_float = float(total or 0.0)
        dni_limpio = str(cliente_dni).strip() if cliente_dni is not None else ""

        for item in items:
            if not isinstance(item, dict):
                continue
            cod = str(item.get("codigo", "")).strip()
            cant = int(item.get("cantidad", 0))
            if not cod or cant <= 0:
                continue

            # 1. Devolver stock
            cursor.execute("""
                UPDATE productos
                SET stock_actual = stock_actual + ?
                WHERE codigo = ?;
            """, (cant, cod))

            if cursor.rowcount > 0:
                cursor.execute("SELECT stock_actual FROM productos WHERE codigo = ?;", (cod,))
                fila_stock = cursor.fetchone()
                if fila_stock:
                    _registrar_kardex(
                        cursor=cursor, codigo_producto=cod, tipo_movimiento="ANULACION",
                        cantidad=cant, stock_resultante=int(fila_stock[0]),
                        referencia=f"Anulación boleta {numero_boleta}"
                    )

            # 2. Borrar la venta exacta cruzando fecha, código y cantidad
            cursor.execute("""
                SELECT id FROM ventas
                WHERE codigo_producto = ? AND cantidad = ? AND fecha = ?
                ORDER BY id DESC LIMIT 1;
            """, (cod, cant, fecha_bol))
            fila_venta = cursor.fetchone()

            if not fila_venta:
                cursor.execute("""
                    SELECT id FROM ventas
                    WHERE codigo_producto = ? AND cantidad = ? AND metodo_pago = ?
                    ORDER BY id DESC LIMIT 1;
                """, (cod, cant, metodo_str))
                fila_venta = cursor.fetchone()

            if fila_venta:
                venta_id = int(fila_venta[0])
                cursor.execute("DELETE FROM detalle_ventas WHERE venta_id = ?;", (venta_id,))
                cursor.execute("DELETE FROM ventas WHERE id = ?;", (venta_id,))

        if metodo_str.lower() == "fiado" and dni_limpio:
            cursor.execute("""
                UPDATE clientes_fiado
                SET deuda_actual = MAX(0.0, ROUND(deuda_actual - ?, 2))
                WHERE dni = ?;
            """, (total_float, dni_limpio))

        cursor.execute("DELETE FROM boletas WHERE id = ?;", (boleta_id,))

        return {
            "numero_boleta": numero_boleta,
            "total": total_float,
            "metodo_pago": metodo_str,
            "items": items,
        }


def registrar_cambio_inventario(
    codigo_producto: str,
    nombre_producto: str,
    accion: str,
    resumen_cambio: str,
    estado_anterior_json: Union[str, Dict[str, Any], None] = "",
    estado_nuevo_json: Union[str, Dict[str, Any], None] = "",
    fecha: Optional[str] = None,
    db_name: str = DB_NAME,
) -> int:
    """
    Registra un evento de auditoría en 'historial_cambios_inventario'
    y devuelve el id generado.
    """
    fecha_final = fecha or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    anterior_str = _serializar_json(estado_anterior_json, default="")
    nuevo_str = _serializar_json(estado_nuevo_json, default="")

    with closing(obtener_conexion(db_name)) as conn, conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO historial_cambios_inventario (
                fecha, codigo_producto, nombre_producto, accion,
                resumen_cambio, estado_anterior_json, estado_nuevo_json, revertido
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 0);
        """, (
            str(fecha_final),
            str(codigo_producto).strip(),
            str(nombre_producto).strip(),
            str(accion).strip(),
            str(resumen_cambio).strip(),
            anterior_str,
            nuevo_str,
        ))
        return cursor.lastrowid


def obtener_historial_cambios_df(db_name: str = DB_NAME) -> pd.DataFrame:
    """Devuelve toda la tabla 'historial_cambios_inventario' en un DataFrame de pandas."""
    with closing(obtener_conexion(db_name)) as conn:
        return pd.read_sql_query("SELECT * FROM historial_cambios_inventario;", conn)


def marcar_cambio_revertido(cambio_id: int, db_name: str = DB_NAME) -> None:
    """Marca como revertido (revertido = 1) un cambio de inventario dado su id."""
    with closing(obtener_conexion(db_name)) as conn, conn:
        conn.execute("""
            UPDATE historial_cambios_inventario
            SET revertido = 1
            WHERE id = ?;
        """, (int(cambio_id),))


def restaurar_producto_snapshot(datos: Dict[str, Any], db_name: str = DB_NAME) -> None:
    """
    Restaura todos los campos de un producto en 'productos' a partir de un snapshot,
    o lo elimina de 'productos' si la acción original fue 'CREACION'.
    """
    if not datos:
        return

    codigo = str(datos.get("codigo") or datos.get("codigo_producto") or "").strip()
    if not codigo:
        return

    accion = str(datos.get("accion", "")).strip().upper()
    with closing(obtener_conexion(db_name)) as conn, conn:
        cursor = conn.cursor()

        if accion == "CREACION":
            cursor.execute("DELETE FROM productos WHERE codigo = ?;", (codigo,))
            return

        categoria = str(datos.get("categoria", "")).strip()
        if categoria:
            cursor.execute(
                "INSERT OR IGNORE INTO categorias (nombre) VALUES (?);",
                (categoria,),
            )

        raw_img = datos.get("imagen_url")
        imagen_url = (
            None
            if raw_img is None or str(raw_img).strip().lower() in ("", "nan", "none", "null")
            else str(raw_img).strip()
        )

        cursor.execute("""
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
                imagen_url = excluded.imagen_url;
        """, (
            codigo,
            str(datos.get("nombre", "")).strip(),
            categoria,
            str(datos.get("unidad_compra", "")).strip(),
            int(datos.get("factor_conversion", 1)),
            float(datos.get("costo_paquete", 0.0)),
            float(datos.get("precio_venta_unit", 0.0)),
            int(datos.get("stock_actual", 0)),
            int(datos.get("stock_minimo", 0)),
            str(datos.get("fecha_vencimiento", "")).strip(),
            str(datos.get("proveedor", "")).strip(),
            imagen_url,
        ))


if __name__ == "__main__":
    print("=" * 60)
    print("Verificando capa_datos.py en base de datos temporal...")

    with tempfile.TemporaryDirectory() as tmpdir:
        test_db = os.path.join(tmpdir, "test_bodega.db")
        inicializar_bd(test_db)

        tablas_esperadas = [
            "productos", "proveedores", "ventas", "pedidos",
            "clientes_fiado", "mermas", "usuarios",
            "categorias", "detalle_ventas", "detalle_pedidos",
            "kardex_movimientos", "boletas", "historial_cambios_inventario",
        ]

        with closing(obtener_conexion(test_db)) as conexion:
            cur = conexion.cursor()
            cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';")
            tablas_existentes = {fila[0] for fila in cur.fetchall()}

            cur.execute("SELECT name FROM sqlite_master WHERE type='index';")
            indices_existentes = {fila[0] for fila in cur.fetchall()}

            df_usuarios = pd.read_sql_query("SELECT * FROM usuarios;", conexion)

        print("\nVerificación de Tablas:")
        for t in tablas_esperadas:
            existe = t in tablas_existentes
            print(f" - [{'OK' if existe else 'ERROR'}] Tabla '{t}'")
            assert existe, f"Falta tabla {t}"

        indices_esperados = [
            "idx_productos_vencimiento",
            "idx_ventas_fecha",
            "idx_kardex_codigo_producto",
            "idx_boletas_cliente_dni",
        ]
        for idx_nombre in indices_esperados:
            indice_ok = idx_nombre in indices_existentes
            print(f" - [{'OK' if indice_ok else 'ERROR'}] Índice '{idx_nombre}'")
            assert indice_ok, f"Falta índice {idx_nombre}"

        admin_ok = not df_usuarios[df_usuarios["usuario"] == "admin"].empty
        df_prov = obtener_proveedores_df(test_db)
        prov_ok = not df_prov[df_prov["nombre"] == "Distribuidor General"].empty
        assert admin_ok and prov_ok

        # 1. Prueba CHECK constraints en productos
        try:
            df_invalido = pd.DataFrame([{
                "codigo": "BAD1", "nombre": "Test", "categoria": "Abarrotes",
                "unidad_compra": "Unidad", "factor_conversion": 1,
                "costo_paquete": 1.0, "precio_venta_unit": 2.0,
                "stock_actual": -5, "stock_minimo": 1,
                "fecha_vencimiento": "2027-01-01", "proveedor": "Distribuidor General",
                "imagen_url": None,
            }])
            guardar_productos_upsert(df_invalido, db_name=test_db)
            raise AssertionError("Debió fallar CHECK (stock_actual >= 0)")
        except sqlite3.IntegrityError:
            print(" - [OK] Restricción CHECK (stock_actual >= 0)")

        try:
            df_invalido_precio = pd.DataFrame([{
                "codigo": "BAD2", "nombre": "Test", "categoria": "Abarrotes",
                "unidad_compra": "Unidad", "factor_conversion": 1,
                "costo_paquete": 1.0, "precio_venta_unit": -1.0,
                "stock_actual": 5, "stock_minimo": 1,
                "fecha_vencimiento": "2027-01-01", "proveedor": "Distribuidor General",
                "imagen_url": None,
            }])
            guardar_productos_upsert(df_invalido_precio, db_name=test_db)
            raise AssertionError("Debió fallar CHECK (precio_venta_unit >= 0)")
        except sqlite3.IntegrityError:
            print(" - [OK] Restricción CHECK (precio_venta_unit >= 0)")

        # 2. Prueba upsert + sincronización de categorías
        df_prod = pd.DataFrame([{
            "codigo": "P001", "nombre": "Arroz Costeño", "categoria": "Abarrotes",
            "unidad_compra": "Saco", "factor_conversion": 10,
            "costo_paquete": 35.0, "precio_venta_unit": 4.5,
            "stock_actual": 20, "stock_minimo": 5,
            "fecha_vencimiento": "2027-06-01", "proveedor": "Distribuidor General",
            "imagen_url": "http://img/arroz.png",
        }])
        guardar_productos_upsert(df_prod, db_name=test_db)

        with closing(obtener_conexion(test_db)) as conexion:
            cats = pd.read_sql_query("SELECT * FROM categorias;", conexion)
        assert "Abarrotes" in cats["nombre"].tolist()
        print(" - [OK] Sincronización de 'categorias' en guardar_productos_upsert()")

        # 3. Prueba kardex_movimientos en descontar, devolver y reposición
        descontar_stock("P001", 3, db_name=test_db)
        devolver_stock("P001", 2, db_name=test_db)
        registrar_compra_reposicion("P001", 36.0, 29, db_name=test_db)

        with closing(obtener_conexion(test_db)) as conexion:
            kardex = pd.read_sql_query("SELECT * FROM kardex_movimientos ORDER BY id;", conexion)
        assert kardex["tipo_movimiento"].tolist() == ["SALIDA", "ENTRADA", "REPOSICION"]
        assert kardex["stock_resultante"].tolist() == [17, 19, 29]
        print(" - [OK] Sincronización de 'kardex_movimientos'")

        # 4. Prueba detalle_ventas y detalle_pedidos
        registrar_venta("P001", "Arroz Costeño", 2, 4.5, 9.0, "Efectivo", db_name=test_db)
        items_pedido = [{"codigo": "P001", "nombre": "Arroz Costeño", "cantidad": 3, "precio_unit": 4.5}]
        pedido_id = registrar_pedido(
            "2026-12-02 10:00:00", "Ana", "999888777",
            "3x Arroz Costeño", json.dumps(items_pedido), 13.5, "", db_name=test_db
        )
        with closing(obtener_conexion(test_db)) as conexion:
            det_v = pd.read_sql_query("SELECT * FROM detalle_ventas;", conexion)
            det_p = pd.read_sql_query("SELECT * FROM detalle_pedidos;", conexion)
        assert len(det_v) == 1 and det_v.iloc[0]["codigo_producto"] == "P001"
        assert len(det_p) == 1 and det_p.iloc[0]["pedido_id"] == pedido_id
        print(" - [OK] Sincronización de 'detalle_ventas' y 'detalle_pedidos'")

        # 5. Prueba CRUD boletas
        b1 = registrar_boleta("Juan Pérez", "12345678", "Efectivo", "Mostrador", items_pedido, 13.5, db_name=test_db)
        b2 = registrar_boleta("María López", "87654321", "Yape", "Pedido Web", items_pedido, 13.5, db_name=test_db)
        df_boletas = obtener_boletas_df(db_name=test_db)
        assert b1["numero_boleta"] == "B001-00001"
        assert b2["numero_boleta"] == "B001-00002"
        assert len(df_boletas) == 2
        print(" - [OK] CRUD de 'boletas' con correlativo B001-00001 / B001-00002")

        # 6. Prueba CRUD historial_cambios_inventario y restaurar_producto_snapshot
        snapshot_antes = obtener_productos_df(test_db).iloc[0].to_dict()
        cambio_id = registrar_cambio_inventario(
            "P001", "Arroz Costeño", "EDICION", "Cambio de precio",
            snapshot_antes, {"precio_venta_unit": 5.0}, db_name=test_db
        )
        actualizar_precio_venta("P001", 5.0, db_name=test_db)
        restaurar_producto_snapshot(snapshot_antes, db_name=test_db)
        marcar_cambio_revertido(cambio_id, db_name=test_db)

        df_prod_rest = obtener_productos_df(test_db)
        df_hist = obtener_historial_cambios_df(db_name=test_db)
        assert float(df_prod_rest.iloc[0]["precio_venta_unit"]) == 4.5
        assert int(df_hist.iloc[0]["revertido"]) == 1

        # Prueba restauración por CREACION (elimina producto)
        df_prod2 = pd.DataFrame([{
            "codigo": "P002", "nombre": "Temporal", "categoria": "Otros",
            "unidad_compra": "Unidad", "factor_conversion": 1,
            "costo_paquete": 1.0, "precio_venta_unit": 2.0,
            "stock_actual": 5, "stock_minimo": 1,
            "fecha_vencimiento": "", "proveedor": "Distribuidor General",
            "imagen_url": None,
        }])
        guardar_productos_upsert(df_prod2, db_name=test_db)
        restaurar_producto_snapshot({"codigo": "P002", "accion": "CREACION"}, db_name=test_db)
        df_prod_post_del = obtener_productos_df(test_db)
        assert "P002" not in df_prod_post_del["codigo"].tolist()
        print(" - [OK] CRUD de 'historial_cambios_inventario' y 'restaurar_producto_snapshot'")

        # 7. Prueba de respaldo diario con conn.backup() en carpeta temporal
        dir_backups_tmp = os.path.join(tmpdir, "backups")
        ruta_bk1 = crear_respaldo_bd(db_name=test_db, carpeta_backups=dir_backups_tmp)
        assert ruta_bk1 is not None and os.path.exists(ruta_bk1)
        ruta_bk2 = crear_respaldo_bd(db_name=test_db, carpeta_backups=dir_backups_tmp)
        assert ruta_bk2 is None
        with closing(obtener_conexion(ruta_bk1)) as conn_bk:
            df_bk_prod = pd.read_sql_query("SELECT codigo FROM productos;", conn_bk)
        assert "P001" in df_bk_prod["codigo"].tolist()
        print(" - [OK] Respaldo diario con sqlite3.Connection.backup() (único por día)")

        # 8. Prueba transacción atómica de venta de mostrador (éxito y rollback)
        df_prod_atomic = pd.DataFrame([{
            "codigo": "P003", "nombre": "Aceite Primor", "categoria": "Abarrotes",
            "unidad_compra": "Botella", "factor_conversion": 1,
            "costo_paquete": 7.0, "precio_venta_unit": 9.5,
            "stock_actual": 2, "stock_minimo": 1,
            "fecha_vencimiento": "2027-08-01", "proveedor": "Distribuidor General",
            "imagen_url": None,
        }])
        guardar_productos_upsert(df_prod_atomic, db_name=test_db)

        items_exito = [
            {"codigo": "P001", "nombre": "Arroz Costeño", "cantidad": 2, "precio_unit": 4.5, "subtotal": 9.0},
            {"codigo": "P003", "nombre": "Aceite Primor", "cantidad": 1, "precio_unit": 9.5, "subtotal": 9.5},
        ]
        res_atomico = ejecutar_venta_mostrador_atomica(
            items_preparados=items_exito,
            metodo_pago="Fiado",
            total_general=18.5,
            cliente_nombre="Carlos Ruiz",
            cliente_dni="44556677",
            es_fiado=True,
            items_boleta=items_exito,
            fecha_venta="2026-12-09 11:00:00",
            db_name=test_db,
        )
        assert res_atomico["deuda_fiado_actual"] == 18.5
        assert res_atomico["boleta"]["numero_boleta"] == "B001-00003"
        assert res_atomico["boleta"]["origen"] == "Mostrador"

        df_prods_post = obtener_productos_df(test_db).set_index("codigo")
        assert int(df_prods_post.loc["P001", "stock_actual"]) == 27
        assert int(df_prods_post.loc["P003", "stock_actual"]) == 1
        info_fiado_post = consultar_fiado("44556677", db_name=test_db)
        assert info_fiado_post is not None
        assert info_fiado_post["deuda_actual"] == 18.5
        assert info_fiado_post["limite_credito"] == 100.0
        print(" - [OK] Venta mostrador atómica exitosa (stock, kardex, ventas, fiado y boleta)")

        # Prueba ROLLBACK completo cuando el segundo ítem no tiene stock suficiente
        with closing(obtener_conexion(test_db)) as conexion:
            cnt_ventas_antes = int(pd.read_sql_query("SELECT COUNT(*) AS c FROM ventas;", conexion).iloc[0]["c"])
            cnt_det_antes = int(pd.read_sql_query("SELECT COUNT(*) AS c FROM detalle_ventas;", conexion).iloc[0]["c"])
            cnt_kardex_antes = int(pd.read_sql_query("SELECT COUNT(*) AS c FROM kardex_movimientos;", conexion).iloc[0]["c"])
            cnt_boletas_antes = int(pd.read_sql_query("SELECT COUNT(*) AS c FROM boletas;", conexion).iloc[0]["c"])

        items_fallo = [
            {"codigo": "P001", "nombre": "Arroz Costeño", "cantidad": 5, "precio_unit": 4.5, "subtotal": 22.5},
            {"codigo": "P003", "nombre": "Aceite Primor", "cantidad": 10, "precio_unit": 9.5, "subtotal": 95.0},
        ]
        try:
            ejecutar_venta_mostrador_atomica(
                items_preparados=items_fallo,
                metodo_pago="Fiado",
                total_general=117.5,
                cliente_nombre="Carlos Ruiz",
                cliente_dni="44556677",
                es_fiado=True,
                db_name=test_db,
            )
            raise AssertionError("Debió lanzar ValueError por stock insuficiente en el segundo ítem")
        except ValueError:
            pass

        df_prods_rb = obtener_productos_df(test_db).set_index("codigo")
        assert int(df_prods_rb.loc["P001", "stock_actual"]) == 27, "El stock de P001 debió revertirse"
        assert int(df_prods_rb.loc["P003", "stock_actual"]) == 1, "El stock de P003 debió permanecer intacto"
        assert consultar_fiado("44556677", db_name=test_db)["deuda_actual"] == 18.5, "La deuda fiado debió revertirse"

        with closing(obtener_conexion(test_db)) as conexion:
            assert int(pd.read_sql_query("SELECT COUNT(*) AS c FROM ventas;", conexion).iloc[0]["c"]) == cnt_ventas_antes
            assert int(pd.read_sql_query("SELECT COUNT(*) AS c FROM detalle_ventas;", conexion).iloc[0]["c"]) == cnt_det_antes
            assert int(pd.read_sql_query("SELECT COUNT(*) AS c FROM kardex_movimientos;", conexion).iloc[0]["c"]) == cnt_kardex_antes
            assert int(pd.read_sql_query("SELECT COUNT(*) AS c FROM boletas;", conexion).iloc[0]["c"]) == cnt_boletas_antes
        print(" - [OK] ROLLBACK completo en ejecutar_venta_mostrador_atomica() ante stock insuficiente")

    print("\n¡Verificación de capa_datos.py completada con éxito (bodega.db intacta)!")
    print("=" * 60)
