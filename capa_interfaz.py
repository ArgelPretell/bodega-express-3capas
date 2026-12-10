import base64
import html
import io
import json
import os
import re
import time
import unicodedata
import urllib.request
from datetime import date, datetime, timedelta

import altair as alt
from PIL import Image, ImageChops
import streamlit as st
import capa_negocio as negocio

negocio.iniciar_sistema()

st.set_page_config(
    page_title="MINIMARKET MARTHITA",
    page_icon="🏪",
    layout="wide",
)

DIRECCION_OFICIAL = "Jesús Nazareno Mz. F Lte. 4"
GOOGLE_MAPS_URL = "https://maps.app.goo.gl/5qUmrp5BfyxJqPDu5"

CATEGORIAS_OFICIALES = [
    "Abarrotes",
    "Aceites",
    "Carnes y Huevos",
    "Cuidado Personal",
    "Frescos",
    "Galletas y Snacks",
    "Limpieza",
    "Lácteos",
    "Mascotas",
]

# Diccionario de imágenes/emojis representativos por categoría
IMAGENES_CATEGORIAS = {
    "Todas": "🏪",
    "Ofertas -20%": "⚡",
    "Abarrotes": "🌾",
    "Aceites": "🌻",
    "Carnes y Huevos": "🥩",
    "Cuidado Personal": "🧴",
    "Frescos": "🍓",
    "Galletas y Snacks": "🍪",
    "Limpieza": "✨",
    "Lácteos": "🥛",
    "Mascotas": "🐶",
}

# Inicialización de variables de sesión
if "autenticado" not in st.session_state:
    st.session_state.autenticado = False

if "carrito" not in st.session_state:
    st.session_state.carrito = []

if "ultimo_pedido" not in st.session_state:
    st.session_state.ultimo_pedido = None

if "consulta_consola_pregunta" not in st.session_state:
    st.session_state.consulta_consola_pregunta = None

if "cat_activa" not in st.session_state:
    st.session_state.cat_activa = "Todas"

if "filtro_nombre_cliente" not in st.session_state:
    st.session_state.filtro_nombre_cliente = ""

if "ver_carrito" not in st.session_state:
    st.session_state.ver_carrito = False

if "ultima_venta_pos" not in st.session_state:
    st.session_state.ultima_venta_pos = None

if "ultima_entrega_web" not in st.session_state:
    st.session_state.ultima_entrega_web = None

if "msg_inv_auditoria" not in st.session_state:
    st.session_state.msg_inv_auditoria = None

if "msg_fiado_admin" not in st.session_state:
    st.session_state.msg_fiado_admin = None

if "msg_pos_undo" not in st.session_state:
    st.session_state.msg_pos_undo = None

if "edit_form_ver" not in st.session_state:
    st.session_state.edit_form_ver = 0

if "new_form_ver" not in st.session_state:
    st.session_state.new_form_ver = 0


# =====================================================================
# HELPERS DE FORMATO Y DIÁLOGOS MODALES
# =====================================================================
def _parsear_fecha_segura(valor) -> date:
    """Convierte cadenas YYYY-MM-DD o DD/MM/YYYY a datetime.date; fallback hoy."""
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    texto = str(valor or "").strip().split(" ")[0]
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(texto, fmt).date()
        except ValueError:
            continue
    return date.today()


def _generar_comprobante_pedido(p_info: dict) -> str:
    """Genera un comprobante de texto formateado para la reserva del cliente."""
    items = p_info.get("items") or []
    lineas_detalle = []
    for it in items:
        cant = int(it.get("cantidad", 1))
        nom = str(it.get("nombre", it.get("codigo", "Producto")))
        p_unit = float(it.get("precio_unit", 0.0))
        sub = cant * p_unit
        lineas_detalle.append(f"  - {cant}x {nom} (S/ {p_unit:.2f}) = S/ {sub:.2f}")

    detalle_txt = "\n".join(lineas_detalle) if lineas_detalle else "  (Detalle registrado en tienda)"
    metodo_pago = str(p_info.get("metodo_pago", "Efectivo") or "Efectivo").strip()
    codigo_yape = str(p_info.get("codigo_yape", "") or "").strip()
    billete_pago = float(p_info.get("billete_pago") or 0.0)
    vuelto = float(p_info.get("vuelto") or 0.0)
    total_val = float(p_info.get("total", 0.0))

    pago_extra = ""
    if metodo_pago.lower() == "yape":
        pago_extra += "\nYape Tienda  : 959 330 961 — Minimarket Marthita"
        if codigo_yape:
            pago_extra += f"\nOp. Yape     : {codigo_yape}"
    elif billete_pago > 0:
        pago_extra += f"\nPaga con     : S/ {billete_pago:.2f}\nVuelto       : S/ {vuelto:.2f}"

    return (
        f"================================================\n"
        f"MINIMARKET MARTHITA — {DIRECCION_OFICIAL}\n"
        f"COMPROBANTE DE RESERVA WEB\n"
        f"================================================\n"
        f"Reserva N°   : #{p_info.get('id', '')}\n"
        f"Cliente      : {p_info.get('cliente', 'Cliente')}\n"
        f"WhatsApp     : {p_info.get('whatsapp', '-')}\n"
        f"Método Pago  : {metodo_pago}{pago_extra}\n"
        f"Hora Límite  : {p_info.get('hora_limite', '')}\n"
        f"------------------------------------------------\n"
        f"DETALLE DE PRODUCTOS:\n"
        f"{detalle_txt}\n"
        f"------------------------------------------------\n"
        f"TOTAL A PAGAR: S/ {total_val:.2f}\n"
        f"================================================\n"
        f"Modalidad: Solo recojo en tienda • Reserva válida por 40 minutos\n"
        f"¡Gracias por tu preferencia!\n"
    )


def _slug_categoria(nombre_categoria: str) -> str:
    """Normaliza el nombre de categoría a slug en minúsculas sin tildes."""
    txt = str(nombre_categoria or "").strip().lower()
    if "oferta" in txt:
        return "ofertas"
    txt = unicodedata.normalize("NFKD", txt).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "_", txt).strip("_")


def _recortar_imagen_bytes(raw_bytes: bytes):
    """Recorta bordes transparentes (alpha > 15) y blancos (RGB > 18) y devuelve Base64 PNG."""
    try:
        with Image.open(io.BytesIO(raw_bytes)) as img_src:
            img = img_src.convert("RGBA")

        # 1. Recorte de bordes transparentes (alpha > 15)
        alpha = img.getchannel("A")
        mask_alpha = alpha.point(lambda a: 255 if a > 15 else 0)
        bbox_alpha = mask_alpha.getbbox()
        if bbox_alpha:
            img = img.crop(bbox_alpha)

        # 2. Recorte de bordes blancos / casi blancos (tolerancia RGB > 18)
        white_bg = Image.new("RGBA", img.size, (255, 255, 255, 255))
        comp_rgb = Image.alpha_composite(white_bg, img).convert("RGB")
        diff = ImageChops.difference(comp_rgb, Image.new("RGB", img.size, (255, 255, 255)))
        r_ch, g_ch, b_ch = diff.split()
        mask_rgb = ImageChops.lighter(ImageChops.lighter(r_ch, g_ch), b_ch).point(
            lambda p: 255 if p > 18 else 0
        )
        bbox_rgb = mask_rgb.getbbox()
        if bbox_rgb:
            img = img.crop(bbox_rgb)

        out = io.BytesIO()
        img.save(out, format="PNG", optimize=True)
        b64 = base64.b64encode(out.getvalue()).decode("ascii")
        return f"data:image/png;base64,{b64}"
    except Exception:
        return None


@st.cache_resource(show_spinner=False)
def obtener_imagen_recortada_b64(origen: str):
    """Carga una imagen local o URL (timeout=3), recorta bordes vacíos y retorna Base64."""
    src = str(origen or "").strip()
    if not src:
        return None

    raw_bytes = None
    try:
        if os.path.isfile(src):
            with open(src, "rb") as f:
                raw_bytes = f.read()
        elif src.startswith(("http://", "https://")):
            try:
                req = urllib.request.Request(src, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=3) as resp:
                    raw_bytes = resp.read()
            except Exception:
                # Fallback local si la URL apunta a assets/productos/ o assets/categorias/
                for marker in ("assets/productos/", "assets/categorias/"):
                    if marker in src:
                        rel_local = marker + src.split(marker, 1)[1].split("?")[0]
                        if os.path.isfile(rel_local):
                            with open(rel_local, "rb") as f:
                                raw_bytes = f.read()
                        break
    except Exception:
        return None

    if not raw_bytes:
        return None
    return _recortar_imagen_bytes(raw_bytes)


@st.cache_resource(show_spinner=False)
def obtener_imagen_categoria_b64(nombre_categoria: str):
    """Busca imagen de categoría en assets/categorias/ o GitHub, recorta y retorna Base64."""
    slug = _slug_categoria(nombre_categoria)
    if not slug:
        return None

    slug_compacto = slug.replace("_", "")
    ext_validas = (".png", ".webp", ".jpg", ".jpeg")
    dir_cats = os.path.join("assets", "categorias")

    try:
        if os.path.isdir(dir_cats):
            for fname in sorted(os.listdir(dir_cats)):
                stem, ext = os.path.splitext(fname)
                if ext.lower() not in ext_validas:
                    continue
                stem_norm = unicodedata.normalize("NFKD", stem).encode("ascii", "ignore").decode("ascii").lower()
                stem_compacto = re.sub(r"[^a-z0-9]", "", stem_norm)
                if stem_norm == slug or stem_compacto == slug_compacto:
                    res = obtener_imagen_recortada_b64(os.path.join(dir_cats, fname))
                    if res:
                        return res
    except Exception:
        pass

    url_remota = f"https://raw.githubusercontent.com/ArgelPretell/bodega-express-3capas/main/assets/categorias/{slug}.png"
    return obtener_imagen_recortada_b64(url_remota)


@st.cache_resource(show_spinner=False)
def obtener_imagen_banner_b64(nombre_base: str):
    """Carga banner_1 / banner_2 desde assets/banners/ o GitHub y retorna Base64."""
    ext_validas = (".jpg", ".jpeg", ".png", ".webp")
    dir_banners = os.path.join("assets", "banners")
    raw_bytes = None

    try:
        if os.path.isdir(dir_banners):
            for fname in sorted(os.listdir(dir_banners)):
                stem, ext = os.path.splitext(fname)
                if ext.lower() in ext_validas and stem.lower() == nombre_base.lower():
                    with open(os.path.join(dir_banners, fname), "rb") as f:
                        raw_bytes = f.read()
                    break
    except Exception:
        raw_bytes = None

    if raw_bytes is None:
        for ext in (".jpg", ".png", ".webp"):
            url = f"https://raw.githubusercontent.com/ArgelPretell/bodega-express-3capas/main/assets/banners/{nombre_base}{ext}"
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=3) as resp:
                    raw_bytes = resp.read()
                if raw_bytes:
                    break
            except Exception:
                continue

    if not raw_bytes:
        return None

    try:
        with Image.open(io.BytesIO(raw_bytes)) as img_src:
            img = img_src.convert("RGB")
            img.thumbnail((1280, 600), Image.Resampling.LANCZOS)
            out = io.BytesIO()
            img.save(out, format="JPEG", quality=82, optimize=True)
            b64 = base64.b64encode(out.getvalue()).decode("ascii")
            return f"data:image/jpeg;base64,{b64}"
    except Exception:
        return None


@st.cache_resource(show_spinner=False)
def obtener_canasta_banner_movil_b64():
    """Recorta la zona de la canasta de banner_1 para centrarla nítidamente en móvil."""
    ext_validas = (".jpg", ".jpeg", ".png", ".webp")
    dir_banners = os.path.join("assets", "banners")
    raw_bytes = None

    try:
        if os.path.isdir(dir_banners):
            for fname in sorted(os.listdir(dir_banners)):
                stem, ext = os.path.splitext(fname)
                if ext.lower() in ext_validas and stem.lower() == "banner_1":
                    with open(os.path.join(dir_banners, fname), "rb") as f:
                        raw_bytes = f.read()
                    break
    except Exception:
        raw_bytes = None

    if raw_bytes is None:
        for ext in (".jpg", ".png", ".webp"):
            url = f"https://raw.githubusercontent.com/ArgelPretell/bodega-express-3capas/main/assets/banners/banner_1{ext}"
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=3) as resp:
                    raw_bytes = resp.read()
                if raw_bytes:
                    break
            except Exception:
                continue

    if not raw_bytes:
        return None

    try:
        with Image.open(io.BytesIO(raw_bytes)) as img_src:
            img = img_src.convert("RGB")
            w, h = img.size
            if w > h * 1.8:
                img = img.crop((int(w * 0.50), 0, w, h))
            img.thumbnail((640, 440), Image.Resampling.LANCZOS)
            out = io.BytesIO()
            img.save(out, format="JPEG", quality=86, optimize=True)
            b64 = base64.b64encode(out.getvalue()).decode("ascii")
            return f"data:image/jpeg;base64,{b64}"
    except Exception:
        return None


@st.cache_resource(show_spinner=False)
def obtener_ilustracion_banner_der_b64():
    """Carga banner_promo_der, recorta su margen vacío exterior (RGB > 15) y retorna Base64."""
    ext_validas = (".jpg", ".jpeg", ".png", ".webp")
    dir_banners = os.path.join("assets", "banners")
    raw_bytes = None

    try:
        if os.path.isdir(dir_banners):
            for fname in sorted(os.listdir(dir_banners)):
                stem, ext = os.path.splitext(fname)
                if ext.lower() in ext_validas and stem.lower() == "banner_promo_der":
                    with open(os.path.join(dir_banners, fname), "rb") as f:
                        raw_bytes = f.read()
                    break
    except Exception:
        raw_bytes = None

    if raw_bytes is None:
        for ext in ext_validas:
            url = f"https://raw.githubusercontent.com/ArgelPretell/bodega-express-3capas/main/assets/banners/banner_promo_der{ext}"
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=3) as resp:
                    raw_bytes = resp.read()
                if raw_bytes:
                    break
            except Exception:
                continue

    if not raw_bytes:
        return None

    try:
        with Image.open(io.BytesIO(raw_bytes)) as img_src:
            img_rgba = img_src.convert("RGBA")

        # 1. Recorte de bordes transparentes si existieran
        alpha = img_rgba.getchannel("A")
        bbox_alpha = alpha.point(lambda a: 255 if a > 15 else 0).getbbox()
        if bbox_alpha:
            img_rgba = img_rgba.crop(bbox_alpha)

        # 2. Recorte del margen vacío exterior (tolerancia RGB > 15 respecto al fondo de la esquina)
        base_bg = Image.new("RGBA", img_rgba.size, (242, 245, 240, 255))
        comp_rgb = Image.alpha_composite(base_bg, img_rgba).convert("RGB")
        color_fondo = comp_rgb.getpixel((0, 0))
        diff = ImageChops.difference(comp_rgb, Image.new("RGB", comp_rgb.size, color_fondo))
        r_ch, g_ch, b_ch = diff.split()
        mask_rgb = ImageChops.lighter(ImageChops.lighter(r_ch, g_ch), b_ch).point(
            lambda p: 255 if p > 15 else 0
        )
        bbox_rgb = mask_rgb.getbbox()
        if bbox_rgb:
            comp_rgb = comp_rgb.crop(bbox_rgb)

        comp_rgb.thumbnail((720, 720), Image.Resampling.LANCZOS)
        out = io.BytesIO()
        comp_rgb.save(out, format="JPEG", quality=88, optimize=True)
        b64 = base64.b64encode(out.getvalue()).decode("ascii")
        return f"data:image/jpeg;base64,{b64}"
    except Exception:
        return None


@st.cache_data(show_spinner=False, ttl=60)
def _cargar_catalogo_cliente():
    return negocio.obtener_catalogo_cliente()


@st.cache_data(show_spinner=False, ttl=60)
def _cargar_panel_dueno():
    return negocio.obtener_panel_dueno()


@st.cache_data(show_spinner=False, ttl=60)
def _obtener_producto_por_codigo_cache(codigo: str):
    return negocio.obtener_producto_por_codigo(codigo)


@st.cache_data(show_spinner=False, ttl=60)
def _buscar_productos_coincidencias_cache(texto: str):
    return negocio.buscar_productos_coincidencias(texto)


def _parsear_items_boleta(items_raw) -> list:
    """Normaliza items_json desde lista o cadena JSON."""
    if isinstance(items_raw, list):
        return items_raw
    if isinstance(items_raw, str) and items_raw.strip():
        try:
            data = json.loads(items_raw)
            return data if isinstance(data, list) else []
        except (ValueError, TypeError):
            return []
    return []


def _generar_texto_boleta(boleta: dict) -> str:
    """Formatea una boleta B001-... en texto plano descargable."""
    items = _parsear_items_boleta(boleta.get("items_json"))
    lineas = []
    for it in items:
        if not isinstance(it, dict):
            continue
        cant = int(it.get("cantidad", 1))
        nom = str(it.get("nombre", it.get("codigo", "Producto")))
        p_unit = float(it.get("precio_unit", 0.0))
        sub = float(it.get("subtotal", cant * p_unit))
        lineas.append(f"  - {cant}x {nom} (S/ {p_unit:.2f}) = S/ {sub:.2f}")

    detalle_txt = "\n".join(lineas) if lineas else "  (Sin detalle de ítems)"
    dni_txt = str(boleta.get("cliente_dni", "") or "").strip() or "-"

    return (
        f"================================================\n"
        f"MINIMARKET MARTHITA — {DIRECCION_OFICIAL}\n"
        f"BOLETA DE VENTA\n"
        f"================================================\n"
        f"Boleta N°    : {boleta.get('numero_boleta', '')}\n"
        f"Fecha        : {boleta.get('fecha', '')}\n"
        f"Origen       : {boleta.get('origen', '')}\n"
        f"Cliente      : {boleta.get('cliente_nombre', 'Cliente General')}\n"
        f"DNI          : {dni_txt}\n"
        f"Método Pago  : {boleta.get('metodo_pago', '')}\n"
        f"------------------------------------------------\n"
        f"DETALLE:\n"
        f"{detalle_txt}\n"
        f"------------------------------------------------\n"
        f"TOTAL        : S/ {float(boleta.get('total', 0.0)):.2f}\n"
        f"================================================\n"
        f"¡Gracias por su compra!\n"
    )


@st.dialog("Confirmar Creación de Producto")
def _dialog_confirmar_creacion(datos_nuevo: dict):
    st.markdown("Verifica los datos antes de registrar el nuevo producto:")
    st.markdown(
        f"- **Código:** `{datos_nuevo['codigo']}`\n"
        f"- **Nombre:** {datos_nuevo['nombre']}\n"
        f"- **Categoría:** {datos_nuevo['categoria']}\n"
        f"- **Proveedor:** {datos_nuevo['proveedor']}\n"
        f"- **Unidad / Factor:** {datos_nuevo['unidad_compra']} (x{datos_nuevo['factor_conversion']})\n"
        f"- **Costo Paquete:** S/ {datos_nuevo['costo_paquete']:.2f}\n"
        f"- **Precio Venta Unit.:** S/ {datos_nuevo['precio_venta_unit']:.2f}\n"
        f"- **Stock Actual / Mínimo:** {datos_nuevo['stock_actual']} / {datos_nuevo['stock_minimo'] or 'Auto'}\n"
        f"- **Vencimiento:** {datos_nuevo['fecha_vencimiento']}"
    )
    c_ok, c_cancel = st.columns(2)
    with c_ok:
        if st.button("Confirmar", type="primary", use_container_width=True, key="dlg_crear_confirm"):
            exito, mensaje = negocio.crear_producto_nuevo(**datos_nuevo)
            if exito:
                st.cache_data.clear()
                st.session_state.msg_inv_auditoria = ("success", f"✅ {mensaje}")
                st.session_state.new_form_ver += 1
                st.rerun()
            else:
                st.error(f"❌ {mensaje}")
    with c_cancel:
        if st.button("Cancelar", use_container_width=True, key="dlg_crear_cancel"):
            st.rerun()


@st.dialog("Confirmar Actualización")
def _dialog_confirmar_actualizacion(estado_previo: dict, datos_edit: dict):
    st.markdown(f"Vas a actualizar el producto **`{datos_edit['codigo']}` — {datos_edit['nombre']}**:")
    campos_label = [
        ("nombre", "Nombre"),
        ("categoria", "Categoría"),
        ("proveedor", "Proveedor"),
        ("unidad_compra", "Unidad de Compra"),
        ("factor_conversion", "Factor Conversión"),
        ("costo_paquete", "Costo Paquete"),
        ("precio_venta_unit", "Precio Venta Unit."),
        ("stock_actual", "Stock Actual"),
        ("stock_minimo", "Stock Mínimo"),
        ("fecha_vencimiento", "Fecha Vencimiento"),
        ("imagen_url", "Imagen URL"),
    ]
    cambios_vis = []
    for clave, etiqueta in campos_label:
        v_ant = estado_previo.get(clave, "")
        v_nvo = datos_edit.get(clave, "")
        if clave == "fecha_vencimiento":
            v_nvo_cmp = str(v_nvo)
        else:
            v_nvo_cmp = v_nvo
        if str(v_ant or "") != str(v_nvo_cmp or ""):
            cambios_vis.append(f"- **{etiqueta}:** `{v_ant or '-'}` → `{v_nvo_cmp or '-'}`")

    if cambios_vis:
        st.markdown("\n".join(cambios_vis))
    else:
        st.info("No se detectaron cambios respecto a los valores actuales.")

    c_ok, c_cancel = st.columns(2)
    with c_ok:
        if st.button("Confirmar", type="primary", use_container_width=True, key="dlg_edit_confirm"):
            exito, mensaje = negocio.actualizar_producto_existente(**datos_edit)
            if exito:
                st.cache_data.clear()
                detalle_txt = f" ({len(cambios_vis)} campo(s) modificado(s))" if cambios_vis else ""
                st.session_state.msg_inv_auditoria = ("success", f"✅ {mensaje}{detalle_txt}")
                st.session_state.edit_form_ver += 1
                st.rerun()
            else:
                st.error(f"❌ {mensaje}")
    with c_cancel:
        if st.button("Cancelar", use_container_width=True, key="dlg_edit_cancel"):
            st.rerun()


@st.dialog("Confirmar Reversión")
def _dialog_confirmar_reversion(cambio_row: dict):
    cambio_id = int(cambio_row["id"])
    st.markdown(
        f"¿Deseas revertir el cambio **#{cambio_id}**?\n\n"
        f"- **Acción:** {cambio_row.get('accion', '')}\n"
        f"- **Producto:** `{cambio_row.get('codigo_producto', '')}` — {cambio_row.get('nombre_producto', '')}\n"
        f"- **Detalle:** {cambio_row.get('resumen_cambio', '')}"
    )
    c_ok, c_cancel = st.columns(2)
    with c_ok:
        if st.button("Confirmar", type="primary", use_container_width=True, key=f"dlg_rev_ok_{cambio_id}"):
            exito, mensaje = negocio.revertir_cambio_inventario(cambio_id)
            if exito:
                st.cache_data.clear()
                st.session_state.msg_inv_auditoria = ("success", f"↩️ {mensaje}")
                st.session_state.edit_form_ver += 1
                st.session_state.new_form_ver += 1
                st.rerun()
            else:
                st.error(f"❌ {mensaje}")
    with c_cancel:
        if st.button("Cancelar", use_container_width=True, key=f"dlg_rev_cancel_{cambio_id}"):
            st.rerun()


# Inyección de estilos CSS base globales (compartidos por tienda y panel admin)
st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@600;700;800;900&family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

/* Ocultar menús, instrucciones de input y pie nativos de Streamlit */
#MainMenu, footer, .stDeployButton, div[data-testid="stDecoration"],
[data-testid="InputInstructions"] {
display: none !important;
height: 0px !important;
min-height: 0px !important;
visibility: hidden !important;
}

html, body, .stApp, div[data-testid="stAppViewContainer"], button, input, select, textarea {
font-family: 'Plus Jakarta Sans', -apple-system, sans-serif;
}

html, body, .stApp, div[data-testid="stAppViewContainer"], section[data-testid="stMain"] {
overflow-x: clip !important;
max-width: 100vw !important;
box-sizing: border-box !important;
}

h1, h2, h3, .brand-title, .prod-price {
font-family: 'Outfit', sans-serif;
}

/* Blindaje general en celular (<=767px) para ambas vistas */
@media (max-width: 767px) {
html, body, .stApp, div[data-testid="stAppViewContainer"],
section.main, section[data-testid="stMain"],
.main .block-container, .block-container, div[data-testid="stMainBlockContainer"] {
overflow-x: clip !important;
max-width: 100% !important;
box-sizing: border-box !important;
}
.block-container, div[data-testid="stMainBlockContainer"] {
padding-left: 0.75rem !important;
padding-right: 0.75rem !important;
}
}
</style>""", unsafe_allow_html=True)


# =====================================================================
# MODO 1: VISTA PÚBLICA PARA CLIENTES
# =====================================================================
def _es_oferta_fila(row_dict: dict) -> bool:
    v = row_dict.get("en_oferta", False)
    if (
        (v is True)
        or (v is not None and isinstance(v, (int, float)) and v == v and v == 1)
        or (str(v).strip().lower() in ("true", "1", "si", "sí"))
    ):
        return True
    try:
        pf_val = row_dict.get("precio_final")
        pr_val = row_dict.get("precio_venta_unit")
        if pf_val is not None and pr_val is not None:
            pf_f = float(pf_val)
            pr_f = float(pr_val)
            if pf_f == pf_f and pr_f == pr_f and pf_f < pr_f:
                return True
    except (TypeError, ValueError):
        pass
    return False


def _cb_toggle_carrito_tienda():
    st.session_state.ver_carrito = not st.session_state.ver_carrito


def _cb_cerrar_carrito_tienda():
    st.session_state.ver_carrito = False


def _cb_add_carrito_tienda(p_id, p_nombre: str, p_fin: float, p_reg: float, p_stock: int, p_oferta: bool):
    item_existente = next((it for it in st.session_state.carrito if it["id"] == p_id), None)
    cant_en_carrito = item_existente["cantidad"] if item_existente else 0

    if cant_en_carrito + 1 <= p_stock:
        if item_existente:
            item_existente["cantidad"] += 1
        else:
            st.session_state.carrito.append({
                "id": p_id,
                "nombre": p_nombre,
                "precio_final": p_fin,
                "precio_regular": p_reg,
                "cantidad": 1,
                "stock_max": p_stock,
                "en_oferta": p_oferta,
            })
        st.session_state.ver_carrito = True
    else:
        st.toast(f"No hay más stock disponible de {p_nombre}", icon="⚠️")


def _cb_dec_carrito_tienda(idx_c: int):
    if 0 <= idx_c < len(st.session_state.carrito):
        if st.session_state.carrito[idx_c]["cantidad"] > 1:
            st.session_state.carrito[idx_c]["cantidad"] -= 1
        else:
            st.session_state.carrito.pop(idx_c)


def _cb_inc_carrito_tienda(idx_c: int):
    if 0 <= idx_c < len(st.session_state.carrito):
        it = st.session_state.carrito[idx_c]
        c_max = it["stock_max"]
        if it["cantidad"] + 1 <= c_max:
            it["cantidad"] += 1
        else:
            st.toast(f"Stock máximo: {c_max} unid.", icon="⚠️")


def _cb_rm_carrito_tienda(idx_c: int):
    if 0 <= idx_c < len(st.session_state.carrito):
        st.session_state.carrito.pop(idx_c)


@st.fragment
def _fragmento_catalogo_carrito_tienda():
    df_cat_completo = _cargar_catalogo_cliente()
    filtro_nombre = str(st.session_state.get("filtro_nombre_cliente", "") or "")
    total_items_carrito = sum(item.get("cantidad", 1) for item in st.session_state.carrito)

    # -------------------------------------------------------------
    # 5. FILTRADO DEL CATÁLOGO
    # -------------------------------------------------------------
    df_catalogo = df_cat_completo.copy() if not df_cat_completo.empty else df_cat_completo

    if not df_catalogo.empty:
        if st.session_state.cat_activa == "Ofertas -20%":
            mask_of = df_catalogo.apply(lambda r: _es_oferta_fila(r.to_dict()), axis=1)
            df_catalogo = df_catalogo[mask_of]
        elif st.session_state.cat_activa != "Todas":
            if "categoria" in df_catalogo.columns:
                df_catalogo = df_catalogo[df_catalogo["categoria"] == st.session_state.cat_activa]

        if filtro_nombre.strip() and "nombre" in df_catalogo.columns:
            query = filtro_nombre.strip().lower()
            df_filtrado_busq = df_catalogo[
                df_catalogo["nombre"].astype(str).str.lower().str.contains(query, regex=False, na=False)
            ]
            if not df_filtrado_busq.empty:
                df_catalogo = df_filtrado_busq

    # -------------------------------------------------------------
    # 6. DISTRIBUCIÓN DINÁMICA: 5 COLUMNAS O 3 COLUMNAS + CARRITO
    # -------------------------------------------------------------
    if st.session_state.ver_carrito:
        col_grid, col_cart = st.columns([3.2, 1.3], gap="medium")
    else:
        col_grid = st.container()
        col_cart = None

    with col_grid:
        st.markdown('<div class="martita-grid-anchor" style="display:none;"></div>', unsafe_allow_html=True)
        cant_prods = len(df_catalogo) if not df_catalogo.empty else 0
        titulo_seccion = (
            "Todos los productos"
            if st.session_state.cat_activa == "Todas"
            else f"Categoría: {st.session_state.cat_activa}"
        )

        st.markdown(
            f'<div style="display:flex; justify-content:space-between; align-items:baseline; flex-wrap:wrap; gap:0.35rem 0.6rem; margin-bottom: 0.8rem;">'
            f'<div style="display:flex; align-items:baseline; gap: 0.6rem; flex-wrap:wrap;">'
            f'<h3 style="margin:0; font-size:1.3rem; font-weight:800; color:#054204;">{html.escape(titulo_seccion)}</h3>'
            f'<span style="font-size:0.85rem; color:#6B7280; font-weight:600;">{cant_prods} productos</span>'
            f'</div>'
            f'<div style="font-size:0.75rem; color:#9CA3AF;">Precios incluyen IGV • Stock en tienda actualizado al instante</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

        if df_catalogo.empty:
            st.info("No se encontraron productos disponibles con los filtros seleccionados.")
        else:
            num_cols = 3 if st.session_state.ver_carrito else 5
            prods = df_catalogo.to_dict(orient="records")

            with st.container(key="tienda_prod_grid_box"):
                for row_start in range(0, len(prods), num_cols):
                    row_slice = prods[row_start : row_start + num_cols]
                    grid_cols = st.columns(num_cols)

                    for c_idx, p in enumerate(row_slice):
                        p_id = p.get("codigo") or p.get("id")
                        p_nombre = str(p.get("nombre", "Producto"))
                        p_cat = str(p.get("categoria", ""))
                        p_reg = float(p.get("precio_venta_unit", 0.0) or 0.0)
                        p_fin = float(p.get("precio_final", p_reg) or p_reg)
                        p_stock = int(p.get("stock_actual", 0) or 0)
                        p_of_raw = p.get("en_oferta", False)
                        p_oferta = (
                            (p_of_raw is True)
                            or (p_of_raw is not None and isinstance(p_of_raw, (int, float)) and p_of_raw == p_of_raw and p_of_raw == 1)
                            or (str(p_of_raw).strip().lower() in ("true", "1", "si", "sí"))
                            or (p_fin < p_reg)
                        )
                        if p_oferta and p_fin >= p_reg and p_reg > 0:
                            p_fin = round(p_reg * 0.80, 2)
                        p_img = str(p.get("imagen_url", "")).strip() if p.get("imagen_url") is not None else ""

                        with grid_cols[c_idx]:
                            b64_img = obtener_imagen_recortada_b64(p_img) if p_img else None
                            icon_tag = f'<span style="font-size: 3.5rem;">{IMAGENES_CATEGORIAS.get(p_cat, "📦")}</span>'
                            img_visual = (
                                f'<img src="{b64_img}" alt="{html.escape(p_nombre)}">'
                                if b64_img
                                else icon_tag
                            )

                            oferta_html = '<div class="badge-oferta">⚡ -20%</div>' if p_oferta else '<div style="height:22px;"></div>'

                            if p_oferta and p_fin < p_reg:
                                precio_html = f'<span class="prod-price">S/ {p_fin:.2f}</span><span class="prod-price-old">S/ {p_reg:.2f}</span>'
                            else:
                                precio_html = f'<span class="prod-price">S/ {p_fin:.2f}</span>'

                            card_content = (
                                '<div class="prod-card">'
                                '<div>'
                                f'{oferta_html}'
                                f'<div class="prod-img-box">{img_visual}</div>'
                                f'<div class="prod-title">{html.escape(p_nombre)}</div>'
                                f'<div class="prod-stock">Disp: {p_stock} unid.</div>'
                                '</div>'
                                f'<div style="margin-top: 0.35rem; margin-bottom: 0.25rem;">{precio_html}</div>'
                                '</div>'
                            )
                            st.markdown(card_content, unsafe_allow_html=True)

                            if p_stock > 0:
                                st.button(
                                    "+ Agregar",
                                    key=f"btn_add_{p_id}_{row_start}_{c_idx}",
                                    use_container_width=True,
                                    on_click=_cb_add_carrito_tienda,
                                    args=(p_id, p_nombre, p_fin, p_reg, p_stock, p_oferta),
                                )
                            else:
                                st.button("Agotado", disabled=True, key=f"btn_dis_{p_id}_{row_start}_{c_idx}", use_container_width=True)

    # -------------------------------------------------------------
    # 7. CARRITO LATERAL (DRAWER DERECHO)
    # -------------------------------------------------------------
    if st.session_state.ver_carrito and col_cart is not None:
        with col_cart:
            st.markdown('<div class="martita-cart-anchor" style="display:none;"></div>', unsafe_allow_html=True)
            c_cart_tit, c_cart_close = st.columns([4, 1], vertical_alignment="center")
            with c_cart_tit:
                st.markdown(
                    '<div style="display:flex; align-items:baseline; gap:0.4rem;">'
                    '<h3 style="margin:0; font-size:1.25rem; font-weight:800; color:#054204;">Tu Carrito</h3>'
                    f'<span style="background-color:#79B425; color:#FFFFFF; font-size:0.75rem; font-weight:700; padding:0.15rem 0.5rem; border-radius:9999px;">{total_items_carrito} items</span>'
                    '</div>',
                    unsafe_allow_html=True,
                )
            with c_cart_close:
                st.button(
                    "✕",
                    key="btn_cerrar_carrito",
                    help="Ocultar carrito",
                    on_click=_cb_cerrar_carrito_tienda,
                )

            st.markdown(
                '<div style="background-color:#FFFBEB; border:1px solid #FEF3C7; border-radius:10px; padding:0.5rem 0.8rem; font-size:0.78rem; color:#92400E; margin-top:0.4rem; margin-bottom:0.8rem;">'
                f'🏠 <strong>{DIRECCION_OFICIAL}:</strong> Solo recojo en tienda • Reserva válida por 40 minutos'
                '</div>',
                unsafe_allow_html=True,
            )

            if not st.session_state.carrito:
                st.info("Tu carrito está vacío. Agrega productos desde el catálogo.")
            else:
                subtotal_general = 0.0
                ahorro_descuentos_total = 0.0

                for idx_c, it in enumerate(st.session_state.carrito):
                    c_id = it["id"]
                    c_nom = it["nombre"]
                    c_cant = it["cantidad"]
                    c_pfin = it["precio_final"]
                    c_preg = it["precio_regular"]

                    sub_item = c_cant * c_pfin
                    subtotal_general += sub_item
                    if it.get("en_oferta", False) and c_preg > c_pfin:
                        ahorro_descuentos_total += c_cant * (c_preg - c_pfin)

                    st.markdown(
                        '<div style="background:#FFFFFF; border:1px solid #E5E7EB; border-radius:10px; padding:0.55rem; margin-bottom:0.4rem;">'
                        f'<div style="font-size:0.85rem; font-weight:700; color:#054204; line-height:1.2;">{html.escape(c_nom)}</div>'
                        f'<div style="font-size:0.85rem; font-weight:800; color:#1D6517; margin-top:0.15rem;">S/ {sub_item:.2f} <span style="font-size:0.72rem; color:#6B7280; font-weight:normal;">(S/ {c_pfin:.2f} c/u)</span></div>'
                        '</div>',
                        unsafe_allow_html=True,
                    )

                    c_btn_m, c_btn_q, c_btn_p, c_btn_del = st.columns([1, 1, 1, 1])
                    with c_btn_m:
                        st.button(
                            r"\-",
                            key=f"cart_dec_{c_id}_{idx_c}",
                            on_click=_cb_dec_carrito_tienda,
                            args=(idx_c,),
                        )
                    with c_btn_q:
                        st.markdown(
                            f"<div style='text-align:center; font-size:0.85rem; font-weight:700; padding-top:0.3rem;'>{c_cant}</div>",
                            unsafe_allow_html=True,
                        )
                    with c_btn_p:
                        st.button(
                            r"\+",
                            key=f"cart_inc_{c_id}_{idx_c}",
                            on_click=_cb_inc_carrito_tienda,
                            args=(idx_c,),
                        )
                    with c_btn_del:
                        st.button(
                            "🗑️",
                            key=f"cart_rm_{c_id}_{idx_c}",
                            on_click=_cb_rm_carrito_tienda,
                            args=(idx_c,),
                        )

                # Resumen de totales sin ninguna sangría inicial en las cadenas HTML
                st.markdown("<hr style='margin: 0.8rem 0; border: none; border-top: 1px solid #E5E7EB;'>", unsafe_allow_html=True)

                ahorro_html = (
                    '<div style="display:flex; justify-content:space-between; font-size:0.82rem; color:#79B425; font-weight:700; margin-bottom:0.25rem;">'
                    '<span>Ahorro por descuentos (-20%)</span>'
                    f'<span>- S/ {ahorro_descuentos_total:.2f}</span>'
                    '</div>'
                    if ahorro_descuentos_total > 0
                    else ""
                )

                resumen_totales_html = (
                    '<div style="background:#F8F9FA; border:1px solid #E5E7EB; border-radius:10px; padding:0.7rem; margin-bottom:0.8rem;">'
                    '<div style="display:flex; justify-content:space-between; font-size:0.85rem; color:#4B5563; margin-bottom:0.25rem;">'
                    '<span>Subtotal productos</span>'
                    f'<span>S/ {subtotal_general + ahorro_descuentos_total:.2f}</span>'
                    '</div>'
                    f'{ahorro_html}'
                    '<div style="display:flex; justify-content:space-between; font-size:1.1rem; font-weight:800; color:#054204; margin-top:0.4rem; padding-top:0.4rem; border-top:1px dashed #E5E7EB;">'
                    '<span>Total a pagar</span>'
                    f'<span style="color:#1D6517;">S/ {subtotal_general:.2f}</span>'
                    '</div>'
                    '</div>'
                )
                st.markdown(resumen_totales_html, unsafe_allow_html=True)

                # Formulario ágil de reserva
                st.markdown(
                    "<div style='font-size:0.82rem; font-weight:800; color:#054204; margin-bottom:0.4rem; text-transform:uppercase; letter-spacing:0.5px;'>Solo recojo en tienda • Reserva válida por 40 minutos</div>",
                    unsafe_allow_html=True,
                )

                with st.container(border=True):
                    f_metodo = st.radio(
                        "Método de pago en tienda",
                        ["Efectivo", "Yape"],
                        horizontal=True,
                        key="cli_metodo_pago_radio",
                    )

                    with st.form("form_reserva_cliente", clear_on_submit=False, border=False):
                        f_nombre = st.text_input("Tu Nombre Completo *", placeholder="Ej: Camila Luna")
                        f_fono = st.text_input("Tu WhatsApp *", placeholder="Ej: 987654321")

                        f_operacion = ""

                        if f_metodo == "Yape":
                            st.markdown(
                                '<div style="background:#F5F3FF; border:1px solid #DDD6FE; border-radius:10px; padding:0.65rem 0.8rem; margin:0.3rem 0 0.5rem 0;">'
                                '<div style="font-size:0.8rem; font-weight:800; color:#5B21B6;">📲 Yape de la tienda:</div>'
                                '<div style="font-size:1.02rem; font-weight:900; color:#4C1D95; margin-top:0.12rem;">959 330 961 — Minimarket Marthita</div>'
                                '<div style="font-size:0.74rem; color:#6D28D9; margin-top:0.12rem;">Si pagas ahora por Yape, ingresa abajo tu código de operación (opcional).</div>'
                                '</div>',
                                unsafe_allow_html=True,
                            )
                            f_operacion = st.text_input(
                                "Código de operación Yape (opcional)",
                                placeholder="Si ya pagaste por Yape, ingresa el código de operación",
                            )

                        btn_confirmar = st.form_submit_button(
                            "✅ Confirmar Reserva (40 min)",
                            key="btn_confirmar_reserva_cli",
                            type="primary",
                            use_container_width=True,
                        )

                        if btn_confirmar:
                            if not f_nombre.strip() or not f_fono.strip():
                                st.error("Por favor ingresa tu Nombre y WhatsApp para procesar la reserva.")
                            else:
                                carrito = [
                                    {
                                        "codigo": it["id"],
                                        "nombre": it["nombre"],
                                        "cantidad": it["cantidad"],
                                        "precio_unit": it["precio_final"],
                                    }
                                    for it in st.session_state.carrito
                                ]
                                exito, resultado = negocio.crear_pedido_cliente(
                                    nombre=f_nombre.strip(),
                                    whatsapp=f_fono.strip(),
                                    carrito=carrito,
                                    codigo_yape=f_operacion.strip() if f_metodo == "Yape" else "",
                                    metodo_pago=f_metodo,
                                    billete_pago=0.0,
                                )

                                if exito:
                                    st.cache_data.clear()
                                    pedido_guardado = dict(resultado)
                                    pedido_guardado["cliente"] = f_nombre.strip()
                                    pedido_guardado["whatsapp"] = f_fono.strip()
                                    pedido_guardado["metodo_pago"] = f_metodo
                                    pedido_guardado["billete_pago"] = 0.0
                                    pedido_guardado["codigo_yape"] = f_operacion.strip() if f_metodo == "Yape" else ""
                                    pedido_guardado["items"] = carrito
                                    st.session_state.ultimo_pedido = pedido_guardado
                                    st.session_state.carrito = []
                                    st.success("¡Tu pedido fue reservado con éxito!")
                                    st.rerun()
                                else:
                                    st.error(resultado)

            # Mostrar confirmación si hay un pedido recién emitido
            if st.session_state.ultimo_pedido is not None:
                p_info = st.session_state.ultimo_pedido
                p_metodo_conf = str(p_info.get("metodo_pago", "Efectivo") or "Efectivo").strip()
                p_yape_conf = str(p_info.get("codigo_yape", "") or "").strip()
                if p_metodo_conf.lower() == "yape":
                    pago_conf_html = (
                        '<br><strong>Pago:</strong> Yape (959 330 961 — Minimarket Marthita)'
                        + (f' • Op: {html.escape(p_yape_conf)}' if p_yape_conf else '')
                    )
                else:
                    pago_conf_html = '<br><strong>Pago:</strong> Efectivo en tienda'

                st.markdown("<hr style='margin: 0.8rem 0; border: none; border-top: 1px solid #E5E7EB;'>", unsafe_allow_html=True)
                st.markdown(
                    '<div style="background:#ECFDF5; border:1px solid #A7F3D0; border-radius:12px; padding:0.8rem; margin-bottom:0.6rem;">'
                    f'<div style="font-size:0.9rem; font-weight:800; color:#065F46;">✅ ¡Reserva #{p_info.get("id")} Confirmada!</div>'
                    '<div style="font-size:0.82rem; color:#047857; margin-top:0.25rem;">'
                    '<strong>Modalidad:</strong> Solo recojo en tienda • Reserva válida por 40 minutos<br>'
                    f'<strong>Hora límite de recojo:</strong> {p_info.get("hora_limite", "")}<br>'
                    f'<strong>Total:</strong> S/ {float(p_info.get("total", 0.0)):.2f}'
                    f'{pago_conf_html}'
                    '</div>'
                    '</div>',
                    unsafe_allow_html=True,
                )

                comprobante_txt = _generar_comprobante_pedido(p_info)
                st.download_button(
                    "🧾 Descargar Comprobante / Boleta",
                    data=comprobante_txt,
                    file_name=f"comprobante_reserva_{p_info.get('id', 'pedido')}.txt",
                    mime="text/plain",
                    use_container_width=True,
                    key="btn_descargar_comprobante_tienda",
                )

                if p_info.get("link_whatsapp"):
                    st.link_button("📲 Avisar a la Bodega por WhatsApp", p_info["link_whatsapp"], use_container_width=True)

                if st.button("❌ Cancelar mi pedido", key="btn_cancelar_pedido_reciente", use_container_width=True):
                    try:
                        negocio.gestionar_pedido_duena(p_info["id"], "Cancelado")
                        st.cache_data.clear()
                        st.session_state.ultimo_pedido = None
                        st.info("Pedido cancelado.")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Error al cancelar el pedido: {e}")


def pagina_tienda():
    st.markdown(
        "<style>"
        'header[data-testid="stHeader"], div[data-testid="stToolbar"] { display: none !important; height: 0px !important; min-height: 0px !important; visibility: hidden !important; }'
        '.stApp, .main, .main .block-container, div[data-testid="stAppViewContainer"], div[data-testid="stMainBlockContainer"], .block-container { padding-top: 0 !important; margin-top: 0 !important; }'
        '.block-container, div[data-testid="stMainBlockContainer"] { padding-bottom: 2rem !important; }'
        '@media (min-width: 1025px) { .block-container, div[data-testid="stMainBlockContainer"] { max-width: 94% !important; margin: 0 auto !important; padding-left: 1.25rem !important; padding-right: 1.25rem !important; } }'
        '@media (min-width: 768px) and (max-width: 1024px) { .block-container, div[data-testid="stMainBlockContainer"] { max-width: 96% !important; margin: 0 auto !important; padding-left: 1rem !important; padding-right: 1rem !important; } }'
        '/* Franja verde superior */'
        '.top-green-bar { width: 100vw; margin-left: calc(50% - 50vw); min-height: 38px; height: auto; background-color: #2E6B24; color: #FFFFFF; display: flex; align-items: center; justify-content: center; text-align: center; font-size: 0.9rem !important; font-weight: 700 !important; padding: 0.35rem 1rem; margin-bottom: 0.85rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; box-sizing: border-box; }'
        '/* Header y buscador flotante fijo sin saltos */'
        'div[data-testid="stElementContainer"]:has(.brand-title), div[data-testid="stLayoutWrapper"]:has(.brand-title) { position: relative !important; z-index: 900 !important; overflow: visible !important; }'
        'div[data-testid="stHorizontalBlock"]:has(.brand-title) { align-items: flex-start !important; gap: 0.75rem !important; overflow: visible !important; position: relative !important; z-index: 900 !important; }'
        'div[data-testid="stHorizontalBlock"]:has(.brand-title) > div[data-testid="stColumn"] { display: flex !important; flex-direction: column !important; justify-content: flex-start !important; padding-top: 0 !important; padding-bottom: 0 !important; margin: 0 !important; overflow: visible !important; position: relative !important; }'
        'div[data-testid="stHorizontalBlock"]:has(.brand-title) > div[data-testid="stColumn"] > div[data-testid="stVerticalBlock"], div[data-testid="stColumn"]:has(.st-key-filtro_nombre_cliente) > div[data-testid="stVerticalBlock"] { gap: 0 !important; position: relative !important; overflow: visible !important; }'
        'div[data-testid="stHorizontalBlock"]:has(.brand-title) > div[data-testid="stColumn"]:nth-child(3), div[data-testid="stHorizontalBlock"]:has(.brand-title) > div[data-testid="stColumn"]:nth-child(3) > div[data-testid="stVerticalBlock"], div[data-testid="stColumn"]:has(.st-key-filtro_nombre_cliente), div[data-testid="stColumn"]:has(.st-key-filtro_nombre_cliente) > div[data-testid="stVerticalBlock"] { position: relative !important; overflow: visible !important; z-index: 999 !important; }'
        'div[data-testid="stColumn"]:has(.st-key-filtro_nombre_cliente) div.st-key-filtro_nombre_cliente { height: 42px !important; min-height: 42px !important; max-height: 42px !important; margin: 0 !important; padding: 0 !important; }'
        'div[data-testid="stColumn"]:has(.st-key-filtro_nombre_cliente) div[data-testid="stLayoutWrapper"]:has(.st-key-tienda_search_dropdown), div[data-testid="stColumn"]:has(.st-key-filtro_nombre_cliente) div[data-testid="stElementContainer"]:has(.st-key-tienda_search_dropdown), div[data-testid="stColumn"]:has(.st-key-filtro_nombre_cliente) div[data-testid="stVerticalBlockBorderWrapper"]:has(.st-key-tienda_search_dropdown) { height: 0 !important; min-height: 0 !important; max-height: 0 !important; flex: 0 0 0px !important; margin: 0 !important; padding: 0 !important; border: none !important; overflow: visible !important; position: relative !important; z-index: 9999 !important; }'
        'div.st-key-tienda_search_dropdown { position: absolute !important; top: 4px !important; left: 0 !important; right: 0 !important; width: 100% !important; max-width: 100% !important; box-sizing: border-box !important; background: #FFFFFF !important; border: 1px solid #DCE5D8 !important; border-radius: 12px !important; box-shadow: 0 12px 28px rgba(5, 66, 4, 0.14) !important; padding: 0.4rem !important; z-index: 9999 !important; max-height: 360px !important; overflow-y: auto !important; gap: 0.2rem !important; }'
        'div[class*="st-key-tienda_sug_row_"] { position: relative !important; min-height: 44px !important; padding: 0 !important; margin: 0 !important; gap: 0 !important; border-radius: 8px !important; overflow: hidden !important; }'
        'div[class*="st-key-tienda_sug_row_"] div[data-testid="stElementContainer"], div[class*="st-key-tienda_sug_row_"] div[data-testid="stMarkdownContainer"] { margin: 0 !important; padding: 0 !important; width: 100% !important; }'
        'div[class*="st-key-tienda_sug_row_"]:hover .tienda-sug-item { background-color: #F1F8EC !important; }'
        '.tienda-sug-item { display: flex; align-items: center; justify-content: space-between; gap: 0.55rem; padding: 0.42rem 0.6rem; border-radius: 8px; min-height: 44px; background: #FFFFFF; transition: background-color 0.14s ease; box-sizing: border-box; width: 100%; max-width: 100%; overflow: hidden; }'
        '.tienda-sug-left { display: flex; align-items: center; gap: 0.5rem; min-width: 0; flex: 1 1 auto; }'
        '.tienda-sug-thumb { width: 30px; height: 30px; flex-shrink: 0; display: inline-flex; align-items: center; justify-content: center; background: #F8FAF7; border: 1px solid #E5E7EB; border-radius: 7px; overflow: hidden; }'
        '.tienda-sug-thumb img { max-width: 26px; max-height: 26px; object-fit: contain; }'
        '.tienda-sug-name { font-size: 0.88rem; font-weight: 600; color: #054204; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; min-width: 0; }'
        '.tienda-sug-price { font-family: "Outfit", sans-serif; font-size: 0.9rem; font-weight: 800; color: #1D6517; white-space: nowrap; flex-shrink: 0; }'
        '.tienda-sug-empty { padding: 0.75rem 0.8rem; font-size: 0.88rem; color: #4B5E4A; text-align: center; line-height: 1.35; }'
        'div[class*="st-key-btn_sug_"] { position: absolute !important; inset: 0 !important; width: 100% !important; height: 100% !important; z-index: 3 !important; margin: 0 !important; padding: 0 !important; }'
        'div[class*="st-key-btn_sug_"] div.stButton { width: 100% !important; height: 100% !important; margin: 0 !important; padding: 0 !important; }'
        'div[class*="st-key-btn_sug_"] div.stButton > button { width: 100% !important; height: 100% !important; min-height: 44px !important; opacity: 0 !important; background: transparent !important; border: none !important; padding: 0 !important; margin: 0 !important; cursor: pointer !important; }'
        'div[data-testid="stHorizontalBlock"]:has(.brand-title) div[data-testid="stPopover"] button { background-color: #2E6B24 !important; border: 1px solid #2E6B24 !important; color: #FFFFFF !important; font-weight: 700 !important; border-radius: 10px !important; height: 42px !important; min-height: 42px !important; margin: 0 !important; }'
        'div[data-testid="stHorizontalBlock"]:has(.brand-title) div[data-testid="stPopover"] button:hover { background-color: #23531B !important; border-color: #23531B !important; color: #FFFFFF !important; }'
        'div[data-testid="stHorizontalBlock"]:has(.brand-title) div[data-testid="stPopover"] button svg { fill: #FFFFFF !important; color: #FFFFFF !important; }'
        'div[data-testid="stHorizontalBlock"]:has(.brand-title) div[data-testid="stTextInput"] label { display: none !important; margin: 0 !important; }'
        'div[data-testid="stHorizontalBlock"]:has(.brand-title) div[data-testid="stTextInput"] > div > div { height: 42px !important; min-height: 42px !important; }'
        '.brand-logo-wrap { display: inline-flex; align-items: center; gap: 0.65rem; flex: 0 0 auto; width: fit-content; min-height: 42px; white-space: nowrap; }'
        '.brand-logo-icon { width: 42px !important; height: 42px !important; max-width: 42px !important; object-fit: contain !important; flex-shrink: 0 !important; display: inline-flex; align-items: center; justify-content: center; background: #EAF3E5; border: 1px solid #DCE5D8; border-radius: 11px; font-size: 1.35rem; line-height: 1; }'
        '.brand-title { font-size: 1.5rem; font-weight: 800; color: #054204; margin: 0; line-height: 1.1; letter-spacing: -0.5px; }'
        '.brand-sub { font-size: 0.78rem; color: #6B7280; margin: 0; font-weight: 500; }'
        'div.st-key-btn_toggle_carrito button { background-color: #FFFFFF !important; border: 1px solid #E5E7EB !important; color: #054204 !important; font-weight: 700 !important; border-radius: 10px !important; height: 42px !important; min-height: 42px !important; margin: 0 !important; }'
        '/* Banner Hero principal */'
        '.martita-hero-wrap { background-color: #EEF1EC; border: 1px solid #DCE5D8; border-radius: 20px; position: relative; z-index: 1; overflow: hidden; width: 100%; min-height: 395px; height: auto; margin-bottom: 14px; box-shadow: 0 4px 16px rgba(5, 66, 4, 0.05); display: flex; align-items: center; box-sizing: border-box; }'
        '.martita-brand-bg { position: absolute !important; top: 0 !important; right: 0 !important; bottom: 0 !important; left: auto !important; height: 100% !important; width: auto !important; max-width: 64% !important; object-fit: contain !important; object-position: right center !important; display: block !important; margin: 0 !important; z-index: 1; -webkit-mask-image: linear-gradient(90deg, transparent 0%, #000 18%, #000 100%); mask-image: linear-gradient(90deg, transparent 0%, #000 18%, #000 100%); }'
        '.martita-brand-bg-mobile { display: none !important; }'
        '.martita-hero-left { position: relative; z-index: 2; max-width: 58%; padding: 2rem 2.5rem; display: flex; flex-direction: column; justify-content: center; gap: 0.72rem; box-sizing: border-box; }'
        '.martita-hero-tag { display: inline-block; align-self: flex-start; background: #1D6517; color: #FFFFFF; font-size: 1.02rem; font-weight: 700; letter-spacing: 0.45px; padding: 0.46rem 1.25rem; border-radius: 9999px; text-transform: uppercase; }'
        '.martita-hero-title { font-family: "Outfit", sans-serif; font-size: clamp(2.45rem, 3.6vw, 3.3rem); font-weight: 800; color: #054204; line-height: 1.1; letter-spacing: -0.45px; margin: 0; }'
        '.martita-hero-sub { font-size: clamp(1.26rem, 1.6vw, 1.48rem); color: #374151; font-weight: 500; line-height: 1.35; margin: 0.42rem 0 0 0; }'
        '.martita-hero-note { font-size: 1.14rem; color: #134B0F; font-weight: 700; background: rgba(231, 239, 227, 0.95); border: 1px solid #DCE5D8; border-radius: 10px; padding: 0.68rem 1.3rem; align-self: flex-start; margin-top: 0.2rem; }'
        '/* Franja de recojo + mapa */'
        'div[data-testid="stHorizontalBlock"]:has(.martita-strip-anchor) div[data-testid="stPopover"] button, div[data-testid="stHorizontalBlock"]:has(.martita-strip-anchor) div[data-testid="stPopover"] button p { font-size: 0.96rem !important; font-weight: 600 !important; }'
        '/* Botones de categoría */'
        'div[class*="st-key-btn_cat_sel_"] button { min-width: 126px !important; min-height: 146px !important; height: auto !important; border-radius: 14px !important; padding: 0.45rem 0.25rem !important; display: flex !important; flex-direction: column !important; align-items: center !important; justify-content: center !important; text-align: center !important; transition: all 0.18s ease !important; box-sizing: border-box !important; }'
        'div[class*="st-key-btn_cat_sel_"] button::before { width: 94px; height: 94px; padding: 2px; box-sizing: border-box; margin: 0 auto 0.3rem auto; }'
        'div[class*="st-key-btn_cat_sel_"] button[kind="primary"], div[class*="st-key-btn_cat_sel_"] button[data-testid="stBaseButton-primary"] { background-color: #1D6517 !important; border: 1px solid #1D6517 !important; color: #FFFFFF !important; }'
        'div[class*="st-key-btn_cat_sel_"] button[kind="secondary"], div[class*="st-key-btn_cat_sel_"] button[data-testid="stBaseButton-secondary"] { background-color: #F5F6F5 !important; border: 1px solid #E5E7EB !important; color: #054204 !important; }'
        'div[class*="st-key-btn_cat_sel_"] button[kind="secondary"]:hover, div[class*="st-key-btn_cat_sel_"] button[data-testid="stBaseButton-secondary"]:hover { background-color: #E8F3E8 !important; border-color: #C7DEC7 !important; }'
        'div[class*="st-key-btn_cat_sel_"] button div[data-testid="stMarkdownContainer"] { display: flex !important; flex-direction: column !important; align-items: center !important; justify-content: center !important; gap: 0.3rem !important; width: 100% !important; }'
        'div[class*="st-key-btn_cat_sel_"] button div[data-testid="stMarkdownContainer"] p { margin: 0 !important; line-height: 1.15 !important; text-align: center !important; }'
        'div[class*="st-key-btn_cat_sel_"] button div[data-testid="stMarkdownContainer"] p:not(:last-child) { font-size: 2.8rem !important; line-height: 1 !important; height: 94px !important; display: flex !important; align-items: center !important; justify-content: center !important; }'
        'div[class*="st-key-btn_cat_sel_"] button div[data-testid="stMarkdownContainer"] p:last-child { font-size: 0.74rem !important; font-weight: 700 !important; white-space: normal !important; overflow-wrap: break-word !important; }'
        '/* Dos banners inferiores (FEFO -20% + Recojo 40 min) */'
        '.martita-duo-left-box { background: #F3F8F0; border: 1px solid #DCE5D8; border-radius: 18px; overflow: hidden; position: relative; min-height: 270px; height: 270px; margin-bottom: 0.55rem; box-shadow: 0 4px 16px rgba(5, 66, 4, 0.07); box-sizing: border-box; }'
        '.martita-duo-wave-bg { position: absolute; inset: 0; width: 100%; height: 100%; z-index: 0; pointer-events: none; display: block; }'
        '.martita-duo-left-static { background: #054204; display: flex; align-items: center; }'
        '.martita-duo-slide { position: absolute; inset: 0; display: flex; align-items: center; justify-content: space-between; padding: 1.15rem 1.15rem 1.15rem 1.5rem; gap: 0.45rem; opacity: 0; z-index: 1; overflow: hidden; }'
        '.martita-duo-left-box:hover .martita-duo-slide { animation-play-state: paused !important; }'
        '.martita-duo-slide-left { width: 53%; max-width: 53%; flex: 0 0 53%; padding-right: 0.65rem; box-sizing: border-box; overflow-wrap: break-word; white-space: normal; display: flex; flex-direction: column; justify-content: center; gap: 0.3rem; }'
        '.martita-duo-tag { color: #79B425; font-size: 0.9rem; font-weight: 700; letter-spacing: 0.45px; text-transform: uppercase; line-height: 1.2; }'
        '.martita-duo-title { font-family: "Outfit", sans-serif; color: #FFFFFF; font-size: clamp(1.24rem, 1.65vw, 1.52rem); font-weight: 800; line-height: 1.15; margin: 0; display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; overflow-wrap: break-word; }'
        '.martita-duo-prices { display: flex; align-items: baseline; gap: 0.55rem; flex-wrap: wrap; margin-top: 0.08rem; }'
        '.martita-duo-price-now { font-family: "Outfit", sans-serif; color: #79B425; font-size: clamp(1.62rem, 2.2vw, 2.02rem); font-weight: 800; line-height: 1; }'
        '.martita-duo-price-old { color: #CBD5E1; font-size: 1.04rem; text-decoration: line-through; font-weight: 600; }'
        '.martita-duo-meta { color: #E2E8F0; font-size: 0.96rem; font-weight: 500; line-height: 1.25; }'
        '.martita-duo-slide-right { flex: 1; min-width: 0; display: flex; align-items: center; justify-content: center; padding-left: 0.55rem; position: relative; }'
        '.martita-duo-halo { position: relative; width: 158px; height: 158px; border-radius: 50%; background: #FFFFFF; border: 2px solid #DCE5D8; box-shadow: 0 10px 22px rgba(5, 66, 4, 0.12); display: flex; align-items: center; justify-content: center; padding: 12px; box-sizing: border-box; }'
        '.martita-duo-halo img { max-width: 100%; max-height: 126px; width: auto; height: auto; object-fit: contain; }'
        '.martita-duo-seal { position: absolute; left: -10px; top: 4px; width: 60px; height: 60px; border-radius: 50%; background: #79B425; color: #054204; display: flex; flex-direction: column; align-items: center; justify-content: center; text-align: center; font-weight: 900; line-height: 1.05; box-shadow: 0 4px 12px rgba(5, 66, 4, 0.22); border: 2px solid #FFFFFF; z-index: 4; }'
        '.martita-duo-seal-top { font-size: 0.54rem; letter-spacing: 0.4px; text-transform: uppercase; }'
        '.martita-duo-seal-val { font-family: "Outfit", sans-serif; font-size: 0.98rem; }'
        '.martita-duo-right-box { background: #F2F5F0; border: 1px solid #DCE5D8; border-radius: 18px; overflow: hidden; position: relative; min-height: 270px; height: 270px; margin-bottom: 0.55rem; display: flex; align-items: center; justify-content: space-between; box-shadow: 0 4px 16px rgba(5, 66, 4, 0.05); box-sizing: border-box; }'
        '.martita-duo-right-content { flex: 1.15; min-width: 0; padding: 1.15rem 0.5rem 1.15rem 1.25rem; display: flex; flex-direction: column; justify-content: center; gap: 0.38rem; }'
        '.martita-duo-right-tag { color: #1D6517; font-size: 0.96rem; font-weight: 700; letter-spacing: 0.45px; text-transform: uppercase; line-height: 1.2; }'
        '.martita-duo-right-title { font-family: "Outfit", sans-serif; color: #054204; font-size: clamp(1.46rem, 1.95vw, 1.82rem); font-weight: 800; line-height: 1.14; margin: 0; }'
        '.martita-duo-right-sub { color: #4B5563; font-size: clamp(1.06rem, 1.32vw, 1.22rem); font-weight: 500; line-height: 1.38; margin: 0; }'
        '.martita-duo-right-media { flex: 0 0 45%; display: flex; align-items: center; justify-content: center; padding: 0.4rem 0.65rem 0.4rem 0; }'
        '.martita-duo-right-media img { max-height: 210px; max-width: 100%; width: auto; height: auto; object-fit: contain; border-radius: 12px; }'
        'div.st-key-btn_duo_ver_ofertas button, div.st-key-btn_duo_ver_todas button { background-color: #79B425 !important; border: 1px solid #79B425 !important; color: #054204 !important; font-weight: 800 !important; border-radius: 10px !important; height: 42px !important; min-height: 42px !important; margin: 0 !important; }'
        'div.st-key-btn_duo_ver_ofertas button p, div.st-key-btn_duo_ver_todas button p { color: #054204 !important; font-weight: 800 !important; }'
        'div.st-key-btn_duo_ver_ofertas button:hover, div.st-key-btn_duo_ver_todas button:hover { background-color: #88C530 !important; border-color: #88C530 !important; color: #054204 !important; }'
        'div[data-testid="stHorizontalBlock"]:has(.martita-duo-anchor) div[data-testid="stLinkButton"] a { width: 100% !important; background-color: #1D6517 !important; border: 1px solid #1D6517 !important; color: #FFFFFF !important; font-weight: 700 !important; border-radius: 10px !important; height: 42px !important; min-height: 42px !important; display: flex !important; align-items: center !important; justify-content: center !important; text-decoration: none !important; margin: 0 !important; }'
        'div[data-testid="stHorizontalBlock"]:has(.martita-duo-anchor) div[data-testid="stLinkButton"] a p { color: #FFFFFF !important; font-weight: 700 !important; }'
        'div[data-testid="stHorizontalBlock"]:has(.martita-duo-anchor) div[data-testid="stLinkButton"] a:hover { background-color: #165011 !important; border-color: #165011 !important; color: #FFFFFF !important; }'
        '/* Tarjetas uniformes del catálogo y botón Agregar alineado al fondo */'
        'div.st-key-tienda_prod_grid_box div[data-testid="stHorizontalBlock"]:has(.prod-card) { align-items: stretch !important; }'
        'div.st-key-tienda_prod_grid_box div[data-testid="stColumn"]:has(.prod-card) { display: flex !important; flex-direction: column !important; min-width: 0 !important; }'
        'div.st-key-tienda_prod_grid_box div[data-testid="stColumn"]:has(.prod-card) > div[data-testid="stVerticalBlock"] { height: 100% !important; flex: 1 1 auto !important; display: flex !important; flex-direction: column !important; justify-content: space-between !important; background: #FFFFFF !important; border: 1px solid #E5E7EB !important; border-radius: 16px !important; padding: 0.75rem !important; gap: 0.45rem !important; box-sizing: border-box !important; transition: transform 0.15s ease, box-shadow 0.15s ease; }'
        'div.st-key-tienda_prod_grid_box div[data-testid="stColumn"]:has(.prod-card) > div[data-testid="stVerticalBlock"]:hover { transform: translateY(-2px); box-shadow: 0 4px 12px rgba(0,0,0,0.05); }'
        'div.st-key-tienda_prod_grid_box div[data-testid="stColumn"]:has(.prod-card) > div[data-testid="stVerticalBlock"] > div[data-testid="stElementContainer"]:first-child, div.st-key-tienda_prod_grid_box div[data-testid="stColumn"]:has(.prod-card) > div[data-testid="stVerticalBlock"] > div[data-testid="stElementContainer"]:first-child > div[data-testid="stMarkdownContainer"] { flex: 1 1 auto !important; display: flex !important; flex-direction: column !important; width: 100% !important; }'
        '.prod-card { background: transparent; border: none; border-radius: 0; padding: 0; display: flex; flex-direction: column; justify-content: space-between; flex: 1 1 auto; height: 100%; position: relative; }'
        '.badge-oferta { background-color: #79B425; color: #FFFFFF; font-size: 0.72rem; font-weight: 700; padding: 0.2rem 0.55rem; border-radius: 9999px; display: inline-block; margin-bottom: 0.4rem; text-transform: uppercase; letter-spacing: 0.3px; white-space: nowrap !important; }'
        '.prod-img-box { height: 168px; padding: 4px; display: flex; align-items: center; justify-content: center; margin-bottom: 0.45rem; }'
        '.prod-img-box img { max-height: 100%; max-width: 100%; width: auto; height: auto; object-fit: contain; border-radius: 8px; }'
        '.prod-title { font-size: 0.9rem; font-weight: 700; color: #054204; line-height: 1.25; min-height: 2.5em; margin-bottom: 0.25rem; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }'
        '.prod-stock { font-size: 0.75rem; font-weight: 600; color: #55A6C3; margin-bottom: 0.35rem; }'
        '.prod-price { font-size: 1.15rem; font-weight: 800; color: #1D6517; }'
        '.prod-price-old { font-size: 0.8rem; color: #9CA3AF; text-decoration: line-through; margin-left: 0.35rem; font-weight: normal; }'
        'div[class*="st-key-btn_add_"], div[class*="st-key-btn_dis_"], div[class*="st-key-btn_add_"] div.stButton, div[class*="st-key-btn_dis_"] div.stButton { flex: 0 0 auto !important; height: auto !important; min-height: 0 !important; margin: 0 !important; }'
        'div[class*="st-key-btn_add_"] button, div[class*="st-key-btn_dis_"] button { min-height: 36px !important; height: 36px !important; max-height: 36px !important; padding: 0.25rem 0.75rem !important; font-size: 0.88rem !important; line-height: 1.1 !important; border-radius: 9px !important; font-weight: 700 !important; display: inline-flex !important; align-items: center !important; justify-content: center !important; }'
        'div[class*="st-key-btn_add_"] button p, div[class*="st-key-btn_dis_"] button p { font-size: 0.88rem !important; line-height: 1.1 !important; margin: 0 !important; }'
        'div[class*="st-key-btn_add_"] button { background-color: #F1F8EC !important; border: 1px solid #8BBF58 !important; color: #1D6517 !important; }'
        'div[class*="st-key-btn_add_"] button p { color: #1D6517 !important; font-weight: 700 !important; }'
        'div[class*="st-key-btn_add_"] button:hover { background-color: #1D6517 !important; border-color: #1D6517 !important; color: #FFFFFF !important; }'
        'div[class*="st-key-btn_add_"] button:hover p { color: #FFFFFF !important; }'
        '/* Carrito y botones primarios */'
        'div[data-testid="stColumn"]:has(.martita-cart-anchor) div[data-testid="stHorizontalBlock"]:has([class*="st-key-cart_dec_"]) { display: flex !important; flex-direction: row !important; flex-wrap: nowrap !important; align-items: center !important; gap: 0.3rem !important; }'
        'div[class*="st-key-cart_dec_"] button, div[class*="st-key-cart_dec_"] div.stButton > button, div[class*="st-key-cart_dec_"] div.stButton > button[kind="secondary"], div[class*="st-key-cart_dec_"] div.stButton > button[data-testid="stBaseButton-secondary"], div[class*="st-key-cart_inc_"] button, div[class*="st-key-cart_inc_"] div.stButton > button, div[class*="st-key-cart_inc_"] div.stButton > button[kind="secondary"], div[class*="st-key-cart_inc_"] div.stButton > button[data-testid="stBaseButton-secondary"] { color: #1D6517 !important; background-color: #F1F8EC !important; border: 1px solid #8BBF58 !important; font-weight: 800 !important; font-size: 1.05rem !important; line-height: 1 !important; min-height: 36px !important; height: 36px !important; max-height: 36px !important; width: 38px !important; min-width: 34px !important; padding: 0 !important; border-radius: 8px !important; display: inline-flex !important; align-items: center !important; justify-content: center !important; white-space: nowrap !important; overflow: visible !important; box-shadow: none !important; opacity: 1 !important; visibility: visible !important; }'
        'div[class*="st-key-cart_dec_"] button:hover, div[class*="st-key-cart_dec_"] button:focus, div[class*="st-key-cart_dec_"] button:active, div[class*="st-key-cart_inc_"] button:hover, div[class*="st-key-cart_inc_"] button:focus, div[class*="st-key-cart_inc_"] button:active { background-color: #E2F2D6 !important; border-color: #1D6517 !important; color: #1D6517 !important; }'
        'div[class*="st-key-cart_dec_"] button *, div[class*="st-key-cart_dec_"] button p, div[class*="st-key-cart_dec_"] button div, div[class*="st-key-cart_dec_"] button span, div[class*="st-key-cart_inc_"] button *, div[class*="st-key-cart_inc_"] button p, div[class*="st-key-cart_inc_"] button div, div[class*="st-key-cart_inc_"] button span { color: #1D6517 !important; fill: #1D6517 !important; background-color: transparent !important; border: none !important; font-weight: 800 !important; font-size: 1.05rem !important; line-height: 1 !important; margin: 0 !important; padding: 0 !important; display: inline-flex !important; align-items: center !important; justify-content: center !important; opacity: 1 !important; visibility: visible !important; }'
        'div[class*="st-key-cart_rm_"] button, div[class*="st-key-cart_rm_"] div.stButton > button { background-color: transparent !important; border: 1px solid #E5E7EB !important; color: #64748B !important; min-height: 36px !important; height: 36px !important; max-height: 36px !important; width: 38px !important; min-width: 34px !important; padding: 0 !important; border-radius: 8px !important; display: inline-flex !important; align-items: center !important; justify-content: center !important; }'
        'div[class*="st-key-cart_rm_"] button:hover { background-color: #FFF1F2 !important; border-color: #FECDD3 !important; color: #BE123C !important; }'
        'div[data-testid="stColumn"]:has(.martita-cart-anchor) button[kind="primary"], div[data-testid="stColumn"]:has(.martita-cart-anchor) button[kind="primaryFormSubmit"], div[data-testid="stColumn"]:has(.martita-cart-anchor) button[data-testid*="primary"], div.st-key-btn_confirmar_reserva_cli button, div[data-testid="stDialog"] button[kind="primary"], section[data-testid="stSidebar"] button[kind="primary"] { background-color: #1D6517 !important; color: #FFFFFF !important; border: 1px solid #1D6517 !important; border-radius: 12px !important; font-family: "Plus Jakarta Sans", sans-serif !important; font-weight: 700 !important; font-size: 1rem !important; padding: 0.65rem 1.2rem !important; box-shadow: none !important; }'
        'div[data-testid="stColumn"]:has(.martita-cart-anchor) button[kind="primary"] p, div[data-testid="stColumn"]:has(.martita-cart-anchor) button[kind="primaryFormSubmit"] p, div[data-testid="stColumn"]:has(.martita-cart-anchor) button[data-testid*="primary"] p, div.st-key-btn_confirmar_reserva_cli button p, div[data-testid="stDialog"] button[kind="primary"] p, section[data-testid="stSidebar"] button[kind="primary"] p { color: #FFFFFF !important; font-family: "Plus Jakarta Sans", sans-serif !important; font-weight: 700 !important; font-size: 1rem !important; }'
        'div[data-testid="stColumn"]:has(.martita-cart-anchor) button[kind="primary"]:hover, div[data-testid="stColumn"]:has(.martita-cart-anchor) button[kind="primaryFormSubmit"]:hover, div[data-testid="stColumn"]:has(.martita-cart-anchor) button[data-testid*="primary"]:hover, div.st-key-btn_confirmar_reserva_cli button:hover, div[data-testid="stDialog"] button[kind="primary"]:hover, section[data-testid="stSidebar"] button[kind="primary"]:hover { background-color: #134B0F !important; border-color: #134B0F !important; color: #FFFFFF !important; }'
        '/* Tablet (>=768px y <=1024px) */'
        '@media (min-width: 768px) {'
        ' div[data-testid="stHorizontalBlock"]:has(.martita-duo-anchor) { flex-direction: row !important; flex-wrap: nowrap !important; align-items: stretch !important; gap: 1rem !important; }'
        ' div[data-testid="stHorizontalBlock"]:has(.martita-duo-anchor) > div[data-testid="stColumn"]:nth-child(1) { flex: 1.35 1 0% !important; width: auto !important; min-width: 0 !important; }'
        ' div[data-testid="stHorizontalBlock"]:has(.martita-duo-anchor) > div[data-testid="stColumn"]:nth-child(2) { flex: 1 1 0% !important; width: auto !important; min-width: 0 !important; }'
        '}'
        '@media (min-width: 768px) and (max-width: 1024px) {'
        ' .martita-hero-wrap { min-height: 340px; height: auto; }'
        ' .martita-hero-left { max-width: 60%; padding: 1.45rem 1.85rem; gap: 0.54rem; }'
        ' .martita-hero-tag { font-size: 0.92rem; padding: 0.38rem 1.02rem; }'
        ' .martita-hero-title { font-size: clamp(2.0rem, 3.15vw, 2.65rem); line-height: 1.12; }'
        ' .martita-hero-sub { font-size: 1.18rem; margin-top: 0.28rem; }'
        ' .martita-hero-note { font-size: 1.04rem; padding: 0.54rem 1.05rem; }'
        ' div[data-testid="stHorizontalBlock"]:has(div[class*="st-key-btn_cat_sel_"]) { flex-wrap: nowrap !important; overflow-x: auto !important; -webkit-overflow-scrolling: touch !important; gap: 0.5rem !important; padding-bottom: 0.35rem !important; }'
        ' div[data-testid="stHorizontalBlock"]:has(div[class*="st-key-btn_cat_sel_"]) > div[data-testid="stColumn"] { flex: 0 0 118px !important; min-width: 118px !important; width: 118px !important; }'
        ' .martita-duo-left-box, .martita-duo-right-box { min-height: 235px; height: 235px; }'
        ' .martita-duo-slide { padding: 0.95rem 0.9rem 0.95rem 1.15rem; gap: 0.35rem; }'
        ' .martita-duo-tag { font-size: 0.72rem; }'
        ' .martita-duo-title { font-size: clamp(1.02rem, 1.6vw, 1.18rem); line-height: 1.18; }'
        ' .martita-duo-price-now { font-size: 1.48rem; }'
        ' .martita-duo-price-old { font-size: 0.88rem; }'
        ' .martita-duo-meta { font-size: 0.78rem; }'
        ' .martita-duo-halo { width: 132px; height: 132px; padding: 10px; }'
        ' .martita-duo-halo img { max-height: 102px; }'
        ' .martita-duo-seal { width: 50px; height: 50px; left: -8px; top: 2px; }'
        ' .martita-duo-seal-top { font-size: 0.45rem; }'
        ' .martita-duo-seal-val { font-size: 0.84rem; }'
        ' .martita-duo-right-content { padding: 0.9rem 0.35rem 0.9rem 0.95rem; gap: 0.28rem; }'
        ' .martita-duo-right-tag { font-size: 0.7rem; }'
        ' .martita-duo-right-title { font-size: clamp(1.04rem, 1.65vw, 1.2rem); }'
        ' .martita-duo-right-sub { font-size: 0.8rem; line-height: 1.3; }'
        ' .martita-duo-right-media { padding: 0.35rem 0.45rem 0.35rem 0; }'
        ' .martita-duo-right-media img { max-height: 192px; }'
        ' div[data-testid="stHorizontalBlock"]:has(.martita-cart-anchor) { flex-direction: row !important; flex-wrap: nowrap !important; align-items: flex-start !important; }'
        ' div[data-testid="stColumn"]:has(.martita-grid-anchor) { flex: 0 0 66% !important; width: 66% !important; max-width: 66% !important; min-width: 0 !important; }'
        ' div[data-testid="stColumn"]:has(.martita-cart-anchor) { flex: 0 0 34% !important; width: 34% !important; max-width: 34% !important; min-width: 0 !important; position: sticky !important; top: 42px !important; align-self: flex-start !important; }'
        ' div[data-testid="stColumn"]:has(.martita-grid-anchor) div.st-key-tienda_prod_grid_box { display: flex !important; flex-direction: row !important; flex-wrap: wrap !important; gap: 0.65rem !important; align-items: stretch !important; }'
        ' div[data-testid="stColumn"]:has(.martita-grid-anchor) div.st-key-tienda_prod_grid_box > div[data-testid="stLayoutWrapper"], div[data-testid="stColumn"]:has(.martita-grid-anchor) div.st-key-tienda_prod_grid_box > div[data-testid="stElementContainer"], div[data-testid="stColumn"]:has(.martita-grid-anchor) div.st-key-tienda_prod_grid_box div[data-testid="stHorizontalBlock"]:has(.prod-card) { display: contents !important; }'
        ' div[data-testid="stColumn"]:has(.martita-grid-anchor) div.st-key-tienda_prod_grid_box div[data-testid="stColumn"]:has(.prod-card) { flex: 0 0 calc(50% - 0.325rem) !important; width: calc(50% - 0.325rem) !important; max-width: calc(50% - 0.325rem) !important; min-width: 0 !important; }'
        ' div[data-testid="stColumn"]:has(.martita-grid-anchor) div.st-key-tienda_prod_grid_box div[data-testid="stColumn"]:not(:has(.prod-card)) { display: none !important; }'
        '}'
        '/* Celular (<=767px) — Referencia visual móvil tienda */'
        '@media (max-width: 767px) {'
        ' html, body, .stApp, div[data-testid="stAppViewContainer"], section.main, section[data-testid="stMain"], .main .block-container, .block-container, div[data-testid="stMainBlockContainer"] { width: 100% !important; max-width: 100% !important; margin-left: 0 !important; margin-right: 0 !important; overflow-x: clip !important; box-sizing: border-box !important; }'
        ' .block-container, div[data-testid="stMainBlockContainer"] { padding-top: 0 !important; padding-left: 0.65rem !important; padding-right: 0.65rem !important; }'
        ' section[data-testid="stMain"] div[data-testid="stVerticalBlock"], section[data-testid="stMain"] div[data-testid="stElementContainer"], section[data-testid="stMain"] div[data-testid="stLayoutWrapper"], section[data-testid="stMain"] div[data-testid="stMarkdownContainer"] { max-width: 100% !important; min-width: 0 !important; box-sizing: border-box !important; }'
        ' [data-testid="stHorizontalBlock"] { flex-direction: column !important; width: 100% !important; max-width: 100% !important; gap: 0.65rem !important; box-sizing: border-box !important; margin-left: 0 !important; margin-right: 0 !important; }'
        ' [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] { width: 100% !important; flex: 0 0 auto !important; height: auto !important; max-width: 100% !important; min-width: 0 !important; box-sizing: border-box !important; }'
        ' .top-green-bar { width: 100% !important; max-width: 100% !important; margin-left: 0 !important; margin-right: 0 !important; box-sizing: border-box !important; overflow-x: clip !important; border-radius: 10px !important; margin-top: 0.35rem !important; margin-bottom: 0.6rem !important; font-size: 0.74rem !important; height: auto !important; min-height: 34px !important; padding: 0.4rem 0.65rem !important; white-space: normal !important; line-height: 1.25 !important; overflow-wrap: break-word !important; }'
        ' div[data-testid="stHorizontalBlock"]:has(.brand-title) { display: flex !important; flex-direction: row !important; flex-wrap: wrap !important; align-items: stretch !important; justify-content: space-between !important; row-gap: 0 !important; column-gap: 0.5rem !important; width: 100% !important; max-width: 100% !important; margin-bottom: 0 !important; overflow: visible !important; position: relative !important; z-index: 900 !important; }'
        ' div[data-testid="stHorizontalBlock"]:has(.brand-title) > div[data-testid="stColumn"]:nth-child(1) { order: 1 !important; flex: 0 0 100% !important; width: 100% !important; max-width: 100% !important; min-width: 0 !important; margin-bottom: 0.65rem !important; }'
        ' div[data-testid="stHorizontalBlock"]:has(.brand-title) > div[data-testid="stColumn"]:nth-child(2) { order: 2 !important; flex: 1 1 calc(50% - 0.25rem) !important; width: calc(50% - 0.25rem) !important; max-width: calc(50% - 0.25rem) !important; min-width: 0 !important; margin-bottom: 0.75rem !important; display: flex !important; align-items: stretch !important; }'
        ' div[data-testid="stHorizontalBlock"]:has(.brand-title) > div[data-testid="stColumn"]:nth-child(4) { order: 3 !important; flex: 1 1 calc(50% - 0.25rem) !important; width: calc(50% - 0.25rem) !important; max-width: calc(50% - 0.25rem) !important; min-width: 0 !important; margin-bottom: 0.75rem !important; display: flex !important; align-items: stretch !important; }'
        ' div[data-testid="stHorizontalBlock"]:has(.brand-title) > div[data-testid="stColumn"]:nth-child(3) { order: 4 !important; flex: 0 0 100% !important; width: 100% !important; max-width: 100% !important; min-width: 0 !important; margin-top: 0 !important; margin-bottom: 0.85rem !important; overflow: visible !important; position: relative !important; z-index: 999 !important; }'
        ' .brand-logo-wrap { display: flex !important; align-items: center !important; gap: 0.55rem !important; width: 100% !important; max-width: 100% !important; white-space: normal !important; min-width: 0 !important; margin-bottom: 0 !important; box-sizing: border-box !important; }'
        ' .brand-text-col { min-width: 0 !important; flex: 1 1 auto !important; }'
        ' .brand-logo-icon { width: 38px !important; height: 38px !important; max-width: 38px !important; font-size: 1.2rem !important; border-radius: 10px !important; }'
        ' .brand-title { font-size: 1.08rem !important; line-height: 1.12 !important; white-space: normal !important; }'
        ' .brand-sub { font-size: 0.72rem !important; line-height: 1.2 !important; white-space: normal !important; max-width: 100% !important; }'
        ' div[data-testid="stHorizontalBlock"]:has(.brand-title) div[data-testid="stPopover"], div.st-key-btn_toggle_carrito, div.st-key-btn_toggle_carrito div.stButton, div.st-key-btn_toggle_carrito div[data-testid="stButton"] { width: 100% !important; max-width: 100% !important; margin: 0 !important; }'
        ' div[data-testid="stHorizontalBlock"]:has(.brand-title) div[data-testid="stPopover"] button, div.st-key-btn_toggle_carrito button { height: 42px !important; min-height: 42px !important; padding: 0 0.65rem !important; font-size: 0.84rem !important; white-space: nowrap !important; width: 100% !important; max-width: 100% !important; border-radius: 10px !important; display: flex !important; align-items: center !important; justify-content: center !important; margin: 0 !important; box-sizing: border-box !important; }'
        ' div[data-testid="stHorizontalBlock"]:has(.brand-title) div[data-testid="stPopover"] button p, div.st-key-btn_toggle_carrito button p { font-size: 0.84rem !important; white-space: nowrap !important; margin: 0 !important; }'
        ' div[data-testid="stColumn"]:has(.st-key-filtro_nombre_cliente) div.st-key-filtro_nombre_cliente { height: 42px !important; min-height: 42px !important; max-height: 42px !important; width: 100% !important; max-width: 100% !important; margin: 0 !important; padding: 0 !important; }'
        ' div[data-testid="stColumn"]:has(.st-key-filtro_nombre_cliente) div[data-testid="stTextInput"], div[data-testid="stColumn"]:has(.st-key-filtro_nombre_cliente) div[data-baseweb="input"], div[data-testid="stColumn"]:has(.st-key-filtro_nombre_cliente) div[data-baseweb="base-input"], div[data-testid="stColumn"]:has(.st-key-filtro_nombre_cliente) input { width: 100% !important; max-width: 100% !important; min-width: 0 !important; box-sizing: border-box !important; }'
        ' div[data-testid="stColumn"]:has(.st-key-filtro_nombre_cliente) input { font-size: 0.85rem !important; padding-left: 0.75rem !important; padding-right: 0.75rem !important; }'
        ' div[data-testid="stColumn"]:has(.st-key-filtro_nombre_cliente) div[data-testid="stLayoutWrapper"]:has(.st-key-tienda_search_dropdown), div[data-testid="stColumn"]:has(.st-key-filtro_nombre_cliente) div[data-testid="stElementContainer"]:has(.st-key-tienda_search_dropdown), div[data-testid="stColumn"]:has(.st-key-filtro_nombre_cliente) div[data-testid="stVerticalBlockBorderWrapper"]:has(.st-key-tienda_search_dropdown) { height: 0 !important; min-height: 0 !important; max-height: 0 !important; flex: 0 0 0px !important; margin: 0 !important; padding: 0 !important; border: none !important; overflow: visible !important; position: relative !important; z-index: 9999 !important; }'
        ' div.st-key-tienda_search_dropdown { position: absolute !important; top: 4px !important; left: 0 !important; right: 0 !important; width: 100% !important; max-width: 100% !important; z-index: 9999 !important; }'
        ' div[data-testid="stElementContainer"]:has(.martita-hero-wrap) { width: 100% !important; max-width: 100% !important; overflow-x: clip !important; box-sizing: border-box !important; margin-bottom: 0 !important; }'
        ' .martita-hero-wrap { display: flex !important; flex-direction: column !important; align-items: stretch !important; justify-content: flex-start !important; width: 100% !important; max-width: 100% !important; margin-left: 0 !important; margin-right: 0 !important; margin-top: 0 !important; margin-bottom: 0.85rem !important; padding: 0.95rem 0.9rem 0.75rem 0.9rem !important; border-radius: 16px !important; border: 1px solid #DCE5D8 !important; min-height: auto !important; height: auto !important; gap: 0.15rem !important; box-sizing: border-box !important; overflow-x: clip !important; overflow-y: hidden !important; }'
        ' .martita-hero-left { order: 1 !important; max-width: 100% !important; width: 100% !important; min-width: 0 !important; padding: 0 !important; gap: 0.38rem !important; box-sizing: border-box !important; }'
        ' .martita-hero-tag { font-size: 0.62rem !important; padding: 0.25rem 0.62rem !important; max-width: 100% !important; white-space: normal !important; box-sizing: border-box !important; }'
        ' .martita-hero-title { font-size: clamp(1.22rem, 5vw, 1.54rem) !important; line-height: 1.14 !important; overflow-wrap: break-word !important; }'
        ' .martita-hero-sub { font-size: 0.82rem !important; line-height: 1.3 !important; margin-top: 0.1rem !important; overflow-wrap: break-word !important; }'
        ' .martita-hero-note { font-size: 0.72rem !important; padding: 0.38rem 0.68rem !important; line-height: 1.25 !important; max-width: 100% !important; margin-top: 0.22rem !important; margin-bottom: 0.75rem !important; box-sizing: border-box !important; }'
        ' .martita-brand-bg { display: none !important; }'
        ' .martita-brand-bg-mobile { order: 2 !important; position: relative !important; top: auto !important; right: auto !important; bottom: auto !important; left: auto !important; height: auto !important; width: auto !important; max-width: 155px !important; max-height: 115px !important; flex-shrink: 0 !important; object-fit: contain !important; object-position: center !important; margin: 0.2rem auto 0.15rem auto !important; -webkit-mask-image: linear-gradient(90deg, transparent 0%, #000 8%, #000 92%, transparent 100%) !important; mask-image: linear-gradient(90deg, transparent 0%, #000 8%, #000 92%, transparent 100%) !important; display: block !important; }'
        ' div[data-testid="stHorizontalBlock"]:has(.martita-strip-anchor) { flex-direction: column !important; width: 100% !important; max-width: 100% !important; overflow-x: clip !important; gap: 0 !important; margin-top: 0 !important; margin-left: 0 !important; margin-right: 0 !important; margin-bottom: 0.85rem !important; background-color: #F8F9FA !important; border: 1px solid #E5E7EB !important; border-radius: 14px !important; padding: 0.9rem !important; box-sizing: border-box !important; }'
        ' div[data-testid="stHorizontalBlock"]:has(.martita-strip-anchor) > div[data-testid="stColumn"] { width: 100% !important; flex: 0 0 auto !important; height: auto !important; max-width: 100% !important; min-width: 0 !important; margin-bottom: 0 !important; box-sizing: border-box !important; }'
        ' div[data-testid="stHorizontalBlock"]:has(.martita-strip-anchor) > div[data-testid="stColumn"]:nth-child(1) { margin-bottom: 0.75rem !important; }'
        ' .martita-strip-card { width: 100% !important; max-width: 100% !important; overflow-x: clip !important; box-sizing: border-box !important; background-color: transparent !important; border: none !important; border-radius: 0 !important; padding: 0 !important; margin: 0 !important; font-size: 0.84rem !important; line-height: 1.4 !important; align-items: flex-start !important; gap: 0.28rem 0.45rem !important; }'
        ' .martita-strip-card > span:nth-child(2) { flex: 1 1 calc(100% - 2rem) !important; min-width: 0 !important; }'
        ' .martita-strip-sep { display: none !important; }'
        ' .martita-strip-address { display: block !important; width: 100% !important; flex: 0 0 100% !important; margin-bottom: 0 !important; }'
        ' div[data-testid="stHorizontalBlock"]:has(.martita-strip-anchor) div[data-testid="stPopover"], div[data-testid="stHorizontalBlock"]:has(.martita-strip-anchor) div[data-testid="stPopover"] button { width: 100% !important; max-width: 100% !important; min-height: 44px !important; box-sizing: border-box !important; overflow-x: clip !important; }'
        ' div[data-testid="stHorizontalBlock"]:has(div[class*="st-key-btn_cat_sel_"]) { display: flex !important; flex-direction: row !important; flex-wrap: nowrap !important; overflow-x: auto !important; overflow-y: hidden !important; -webkit-overflow-scrolling: touch !important; gap: 0.45rem !important; padding: 0.15rem 0.1rem 0.45rem 0.1rem !important; width: 100% !important; max-width: 100% !important; box-sizing: border-box !important; }'
        ' div[data-testid="stHorizontalBlock"]:has(div[class*="st-key-btn_cat_sel_"]) > div[data-testid="stColumn"] { flex: 0 0 94px !important; min-width: 94px !important; width: 94px !important; max-width: 94px !important; }'
        ' div[class*="st-key-btn_cat_sel_"] button { min-width: 0 !important; width: 100% !important; min-height: 106px !important; padding: 0.42rem 0.25rem !important; }'
        ' div[class*="st-key-btn_cat_sel_"] button::before { width: 56px !important; height: 56px !important; border-radius: 10px !important; margin: 0 auto 0.2rem auto !important; }'
        ' div[class*="st-key-btn_cat_sel_"] button div[data-testid="stMarkdownContainer"] p:not(:last-child) { height: 56px !important; font-size: 1.9rem !important; }'
        ' div[class*="st-key-btn_cat_sel_"] button div[data-testid="stMarkdownContainer"] p:last-child { font-size: 0.72rem !important; white-space: normal !important; overflow-wrap: break-word !important; line-height: 1.15 !important; }'
        ' div[data-testid="stHorizontalBlock"]:has(.martita-duo-anchor) { flex-direction: column !important; flex-wrap: nowrap !important; width: 100% !important; max-width: 100% !important; gap: 0.8rem !important; }'
        ' div[data-testid="stHorizontalBlock"]:has(.martita-duo-anchor) > div[data-testid="stColumn"] { flex: 0 0 auto !important; height: auto !important; width: 100% !important; max-width: 100% !important; min-width: 0 !important; }'
        ' .martita-duo-left-box { min-height: 192px; height: 192px; width: 100% !important; max-width: 100% !important; overflow-x: clip !important; box-sizing: border-box !important; }'
        ' .martita-duo-right-box { min-height: 148px; height: auto; width: 100% !important; max-width: 100% !important; overflow-x: clip !important; box-sizing: border-box !important; }'
        ' .martita-duo-slide { padding: 0.85rem 0.7rem 0.85rem 0.9rem; gap: 0.35rem; }'
        ' .martita-duo-slide-left { width: 55%; max-width: 55%; flex: 0 0 55%; padding-right: 0.35rem; gap: 0.2rem; }'
        ' .martita-duo-tag { font-size: 0.64rem; }'
        ' .martita-duo-title { font-size: 0.98rem; line-height: 1.16; -webkit-line-clamp: 2; }'
        ' .martita-duo-price-now { font-size: 1.38rem; }'
        ' .martita-duo-price-old { font-size: 0.82rem; }'
        ' .martita-duo-meta { font-size: 0.72rem; }'
        ' .martita-duo-slide-right { padding-left: 0.25rem; }'
        ' .martita-duo-halo { width: 104px; height: 104px; padding: 8px; }'
        ' .martita-duo-halo img { max-height: 82px; }'
        ' .martita-duo-seal { width: 42px; height: 42px; left: -6px; top: 2px; }'
        ' .martita-duo-seal-top { font-size: 0.42rem; }'
        ' .martita-duo-seal-val { font-size: 0.76rem; }'
        ' .martita-duo-right-content { padding: 0.85rem 0.4rem 0.85rem 0.9rem; gap: 0.26rem; }'
        ' .martita-duo-right-tag { font-size: 0.68rem; }'
        ' .martita-duo-right-title { font-size: 1.06rem; }'
        ' .martita-duo-right-sub { font-size: 0.78rem; line-height: 1.28; }'
        ' .martita-duo-right-media { flex: 0 0 38%; padding: 0.35rem 0.45rem 0.35rem 0; }'
        ' .martita-duo-right-media img { max-height: 120px; }'
        ' div.st-key-btn_duo_ver_ofertas button, div.st-key-btn_duo_ver_todas button, div[data-testid="stHorizontalBlock"]:has(.martita-duo-anchor) div[data-testid="stLinkButton"] a { min-height: 44px !important; height: auto !important; padding: 0.45rem 0.75rem !important; width: 100% !important; box-sizing: border-box !important; }'
        ' div.st-key-tienda_prod_grid_box { display: flex !important; flex-direction: row !important; flex-wrap: wrap !important; gap: 0.55rem !important; align-items: stretch !important; width: 100% !important; max-width: 100% !important; overflow-x: clip !important; box-sizing: border-box !important; }'
        ' div.st-key-tienda_prod_grid_box > div[data-testid="stLayoutWrapper"], div.st-key-tienda_prod_grid_box > div[data-testid="stElementContainer"], div.st-key-tienda_prod_grid_box div[data-testid="stHorizontalBlock"]:has(.prod-card) { display: contents !important; }'
        ' div.st-key-tienda_prod_grid_box div[data-testid="stColumn"]:has(.prod-card) { flex: 0 0 calc(50% - 0.275rem) !important; width: calc(50% - 0.275rem) !important; max-width: calc(50% - 0.275rem) !important; min-width: 0 !important; display: flex !important; flex-direction: column !important; overflow-x: clip !important; box-sizing: border-box !important; }'
        ' div.st-key-tienda_prod_grid_box div[data-testid="stColumn"]:not(:has(.prod-card)) { display: none !important; }'
        ' div.st-key-tienda_prod_grid_box div[data-testid="stColumn"]:has(.prod-card) > div[data-testid="stVerticalBlock"] { padding: 0.58rem !important; border-radius: 14px !important; gap: 0.35rem !important; }'
        ' .prod-img-box { height: 108px !important; margin-bottom: 0.3rem !important; }'
        ' .prod-title { font-size: 0.84rem !important; min-height: 2.5em !important; }'
        ' .prod-stock { font-size: 0.72rem !important; margin-bottom: 0.25rem !important; }'
        ' .prod-price { font-size: 1.04rem !important; }'
        ' div[class*="st-key-btn_add_"], div[class*="st-key-btn_dis_"], div[class*="st-key-btn_add_"] div.stButton, div[class*="st-key-btn_dis_"] div.stButton, div[class*="st-key-btn_add_"] div[data-testid="stButton"], div[class*="st-key-btn_dis_"] div[data-testid="stButton"] { flex: 0 0 auto !important; height: auto !important; min-height: 0 !important; margin: 0 !important; width: auto !important; max-width: 100% !important; display: flex !important; justify-content: flex-start !important; align-items: center !important; }'
        ' div[class*="st-key-btn_add_"] button, div[class*="st-key-btn_dis_"] button, div[class*="st-key-btn_add_"] div[data-testid="stButton"] > button, div[class*="st-key-btn_dis_"] div[data-testid="stButton"] > button { min-height: 30px !important; height: 30px !important; max-height: 30px !important; padding: 0.2rem 0.65rem !important; font-size: 0.82rem !important; line-height: 1.05 !important; border-radius: 8px !important; width: auto !important; min-width: 84px !important; max-width: 100% !important; box-sizing: border-box !important; display: inline-flex !important; align-items: center !important; justify-content: center !important; white-space: nowrap !important; }'
        ' div[class*="st-key-btn_add_"] button p, div[class*="st-key-btn_dis_"] button p, div[class*="st-key-btn_add_"] div[data-testid="stButton"] > button p, div[class*="st-key-btn_dis_"] div[data-testid="stButton"] > button p { font-size: 0.82rem !important; line-height: 1.05 !important; margin: 0 !important; white-space: nowrap !important; }'
        ' div.st-key-btn_confirmar_reserva_cli button, div.st-key-btn_cons_fiado_cli button, div.stFormSubmitButton > button { min-height: 44px !important; }'
        ' div[data-testid="stColumn"]:has(.martita-cart-anchor) { position: fixed !important; top: 0 !important; right: 0 !important; flex: none !important; width: min(90vw, 350px) !important; max-width: min(90vw, 350px) !important; height: 100vh !important; z-index: 9999 !important; overflow-y: auto !important; background: #FFFFFF !important; padding: 1rem !important; border-left: 1px solid #E5E7EB !important; box-shadow: none !important; box-sizing: border-box !important; }'
        ' div[data-testid="stColumn"]:has(.martita-cart-anchor) div[data-testid="stHorizontalBlock"]:has(.st-key-btn_cerrar_carrito), div[data-testid="stColumn"]:has(.martita-cart-anchor) div[data-testid="stHorizontalBlock"]:has([class*="st-key-cart_dec_"]) { display: flex !important; flex-direction: row !important; flex-wrap: nowrap !important; align-items: center !important; gap: 0.3rem !important; width: 100% !important; max-width: 100% !important; }'
        ' div[data-testid="stColumn"]:has(.martita-cart-anchor) div[data-testid="stHorizontalBlock"]:has(.st-key-btn_cerrar_carrito) > div[data-testid="stColumn"]:nth-child(1) { flex: 1 1 auto !important; width: auto !important; max-width: none !important; min-width: 0 !important; }'
        ' div[data-testid="stColumn"]:has(.martita-cart-anchor) div[data-testid="stHorizontalBlock"]:has(.st-key-btn_cerrar_carrito) > div[data-testid="stColumn"]:nth-child(2) { flex: 0 0 42px !important; width: 42px !important; max-width: 42px !important; min-width: 42px !important; }'
        ' div[data-testid="stColumn"]:has(.martita-cart-anchor) div[data-testid="stHorizontalBlock"]:has([class*="st-key-cart_dec_"]) > div[data-testid="stColumn"]:nth-child(1), div[data-testid="stColumn"]:has(.martita-cart-anchor) div[data-testid="stHorizontalBlock"]:has([class*="st-key-cart_dec_"]) > div[data-testid="stColumn"]:nth-child(3), div[data-testid="stColumn"]:has(.martita-cart-anchor) div[data-testid="stHorizontalBlock"]:has([class*="st-key-cart_dec_"]) > div[data-testid="stColumn"]:nth-child(4) { flex: 0 0 40px !important; width: 40px !important; max-width: 40px !important; min-width: 40px !important; }'
        ' div[data-testid="stColumn"]:has(.martita-cart-anchor) div[data-testid="stHorizontalBlock"]:has([class*="st-key-cart_dec_"]) > div[data-testid="stColumn"]:nth-child(2) { flex: 0 0 32px !important; width: 32px !important; max-width: 32px !important; min-width: 32px !important; }'
        ' div[class*="st-key-cart_dec_"] button, div[class*="st-key-cart_inc_"] button { color: #1D6517 !important; background-color: #F1F8EC !important; border: 1px solid #8BBF58 !important; }'
        ' div[class*="st-key-cart_dec_"] button p, div[class*="st-key-cart_inc_"] button p { color: #1D6517 !important; }'
        ' div.st-key-cli_metodo_pago_radio div[role="radiogroup"] > label { min-height: 44px !important; display: inline-flex !important; align-items: center !important; }'
        '}'
        '/* Bloque CSS final de ajustes responsivos tienda (no pisado) */'
        'div[data-testid="stHorizontalBlock"]:has(.brand-title) { display: flex !important; flex-wrap: wrap !important; align-items: center !important; gap: 0.65rem !important; margin-bottom: 0.75rem !important; min-width: 0 !important; max-width: 100% !important; box-sizing: border-box !important; }'
        'div[data-testid="stHorizontalBlock"]:has(.brand-title) > div[data-testid="stColumn"], div[data-testid="stHorizontalBlock"]:has(.brand-title) div[data-testid="stPopover"], div.st-key-btn_toggle_carrito { min-width: 0 !important; max-width: 100% !important; box-sizing: border-box !important; }'
        '.brand-logo-wrap { display: flex !important; flex-wrap: wrap !important; align-items: center !important; gap: 0.65rem !important; min-width: 0 !important; max-width: 100% !important; width: 100% !important; box-sizing: border-box !important; white-space: normal !important; }'
        '.brand-text-col { min-width: 0 !important; max-width: 100% !important; flex: 1 1 160px !important; box-sizing: border-box !important; }'
        '.brand-title, .brand-sub { min-width: 0 !important; max-width: 100% !important; white-space: normal !important; overflow-wrap: break-word !important; }'
        'div[data-testid="stHorizontalBlock"]:has(.martita-strip-anchor) { max-width: 100% !important; width: 100% !important; box-sizing: border-box !important; overflow-x: clip !important; position: relative !important; z-index: 25 !important; margin-top: 0.55rem !important; margin-bottom: 0.85rem !important; }'
        'div[data-testid="stHorizontalBlock"]:has(.martita-strip-anchor) div[data-testid="stPopover"] { max-width: 100% !important; width: 100% !important; box-sizing: border-box !important; overflow-x: clip !important; position: relative !important; z-index: 25 !important; }'
        'div[data-baseweb="popover"]:has(.martita-map-card) { max-width: calc(100vw - 1.5rem) !important; width: auto !important; box-sizing: border-box !important; z-index: 9999 !important; }'
        'div[data-testid="stPopoverBody"]:has(.martita-map-card) { max-width: 100% !important; width: 100% !important; min-width: 0 !important; box-sizing: border-box !important; overflow-x: clip !important; position: relative !important; z-index: 25 !important; padding: 0.65rem !important; }'
        '.martita-map-card { max-width: 100% !important; width: 100% !important; box-sizing: border-box !important; overflow-x: clip !important; position: relative !important; z-index: 25 !important; margin-top: 0.55rem !important; margin-bottom: 0.85rem !important; }'
        '.martita-map-btn { display: inline-flex !important; align-items: center !important; justify-content: center !important; max-width: 100% !important; width: 100% !important; box-sizing: border-box !important; white-space: normal !important; word-break: break-word !important; text-align: center !important; }'
        'div.st-key-tienda_prod_grid_box div[class*="st-key-btn_add_"], div.st-key-tienda_prod_grid_box div[class*="st-key-btn_dis_"], div.st-key-tienda_prod_grid_box div[class*="st-key-btn_add_"] div.stButton, div.st-key-tienda_prod_grid_box div[class*="st-key-btn_dis_"] div.stButton, div.st-key-tienda_prod_grid_box div[class*="st-key-btn_add_"] div[data-testid="stButton"], div.st-key-tienda_prod_grid_box div[class*="st-key-btn_dis_"] div[data-testid="stButton"] { width: auto !important; max-width: 100% !important; flex: 0 0 auto !important; height: auto !important; min-height: 0 !important; margin: 0 !important; display: flex !important; justify-content: flex-start !important; align-items: center !important; }'
        'div.st-key-tienda_prod_grid_box div[class*="st-key-btn_add_"] button, div.st-key-tienda_prod_grid_box div[class*="st-key-btn_dis_"] button, div.st-key-tienda_prod_grid_box div[class*="st-key-btn_add_"] div[data-testid="stButton"] > button, div.st-key-tienda_prod_grid_box div[class*="st-key-btn_dis_"] div[data-testid="stButton"] > button { min-height: 30px !important; height: 30px !important; max-height: 30px !important; padding: 0.2rem 0.65rem !important; font-size: 0.82rem !important; line-height: 1.05 !important; border-radius: 8px !important; width: auto !important; min-width: 84px !important; max-width: 100% !important; box-sizing: border-box !important; display: inline-flex !important; align-items: center !important; justify-content: center !important; white-space: nowrap !important; }'
        'div.st-key-tienda_prod_grid_box div[class*="st-key-btn_add_"] button p, div.st-key-tienda_prod_grid_box div[class*="st-key-btn_dis_"] button p, div.st-key-tienda_prod_grid_box div[class*="st-key-btn_add_"] div[data-testid="stButton"] > button p, div.st-key-tienda_prod_grid_box div[class*="st-key-btn_dis_"] div[data-testid="stButton"] > button p { font-size: 0.82rem !important; line-height: 1.05 !important; margin: 0 !important; white-space: nowrap !important; }'
        '@media (min-width: 768px) and (max-width: 1024px) {'
        ' div[data-testid="stHorizontalBlock"]:has(.brand-title) { display: flex !important; flex-wrap: wrap !important; align-items: center !important; gap: 0.65rem !important; margin-bottom: 0.75rem !important; min-width: 0 !important; max-width: 100% !important; box-sizing: border-box !important; }'
        ' div[data-testid="stHorizontalBlock"]:has(.brand-title) > div[data-testid="stColumn"]:nth-child(1) { order: 1 !important; flex: 1 1 260px !important; width: auto !important; min-width: 0 !important; max-width: 100% !important; box-sizing: border-box !important; }'
        ' div[data-testid="stHorizontalBlock"]:has(.brand-title) > div[data-testid="stColumn"]:nth-child(2) { order: 2 !important; flex: 0 1 auto !important; width: auto !important; min-width: 138px !important; max-width: 100% !important; box-sizing: border-box !important; }'
        ' div[data-testid="stHorizontalBlock"]:has(.brand-title) > div[data-testid="stColumn"]:nth-child(4) { order: 3 !important; flex: 0 1 auto !important; width: auto !important; min-width: 144px !important; max-width: 100% !important; box-sizing: border-box !important; }'
        ' div[data-testid="stHorizontalBlock"]:has(.brand-title) > div[data-testid="stColumn"]:nth-child(3) { order: 4 !important; flex: 1 1 100% !important; width: 100% !important; min-width: 0 !important; max-width: 100% !important; box-sizing: border-box !important; }'
        ' div[data-testid="stHorizontalBlock"]:has(.brand-title) div[data-testid="stPopover"], div.st-key-btn_toggle_carrito { display: flex !important; flex-wrap: wrap !important; align-items: center !important; gap: 0.65rem !important; min-width: 0 !important; max-width: 100% !important; width: 100% !important; box-sizing: border-box !important; }'
        ' div[data-testid="stHorizontalBlock"]:has(.brand-title) div[data-testid="stPopover"] button, div.st-key-btn_toggle_carrito button { min-width: 0 !important; max-width: 100% !important; width: 100% !important; box-sizing: border-box !important; white-space: nowrap !important; padding: 0 0.75rem !important; }'
        ' div[data-testid="stHorizontalBlock"]:has(.martita-strip-anchor) { flex-wrap: wrap !important; align-items: center !important; gap: 0.65rem !important; }'
        ' div[data-testid="stHorizontalBlock"]:has(.martita-strip-anchor) > div[data-testid="stColumn"]:nth-child(1) { flex: 1 1 340px !important; min-width: 0 !important; max-width: 100% !important; box-sizing: border-box !important; }'
        ' div[data-testid="stHorizontalBlock"]:has(.martita-strip-anchor) > div[data-testid="stColumn"]:nth-child(2) { flex: 1 1 220px !important; min-width: 0 !important; max-width: 100% !important; box-sizing: border-box !important; overflow-x: clip !important; position: relative !important; z-index: 25 !important; }'
        '}'
        '@media (max-width: 1024px) {'
        ' div.st-key-tienda_prod_grid_box div[class*="st-key-btn_add_"] button, div.st-key-tienda_prod_grid_box div[class*="st-key-btn_dis_"] button, div.st-key-tienda_prod_grid_box div[class*="st-key-btn_add_"] div[data-testid="stButton"] > button, div.st-key-tienda_prod_grid_box div[class*="st-key-btn_dis_"] div[data-testid="stButton"] > button { min-height: 30px !important; height: 30px !important; max-height: 30px !important; padding: 0.2rem 0.65rem !important; font-size: 0.82rem !important; line-height: 1.05 !important; border-radius: 8px !important; width: auto !important; min-width: 84px !important; max-width: 100% !important; box-sizing: border-box !important; }'
        '}'
        '@media (max-width: 767px) {'
        ' div[data-testid="stHorizontalBlock"]:has(.brand-title) { display: flex !important; flex-direction: row !important; flex-wrap: wrap !important; align-items: center !important; justify-content: space-between !important; gap: 0.65rem !important; margin-bottom: 0.75rem !important; min-width: 0 !important; max-width: 100% !important; box-sizing: border-box !important; }'
        ' div[data-testid="stHorizontalBlock"]:has(.brand-title) > div[data-testid="stColumn"]:nth-child(1) { order: 1 !important; flex: 0 0 100% !important; width: 100% !important; max-width: 100% !important; min-width: 0 !important; margin-bottom: 0 !important; box-sizing: border-box !important; }'
        ' div[data-testid="stHorizontalBlock"]:has(.brand-title) > div[data-testid="stColumn"]:nth-child(2) { order: 2 !important; flex: 1 1 calc(50% - 0.35rem) !important; width: calc(50% - 0.35rem) !important; max-width: calc(50% - 0.35rem) !important; min-width: 0 !important; margin-bottom: 0 !important; box-sizing: border-box !important; }'
        ' div[data-testid="stHorizontalBlock"]:has(.brand-title) > div[data-testid="stColumn"]:nth-child(4) { order: 3 !important; flex: 1 1 calc(50% - 0.35rem) !important; width: calc(50% - 0.35rem) !important; max-width: calc(50% - 0.35rem) !important; min-width: 0 !important; margin-bottom: 0 !important; box-sizing: border-box !important; }'
        ' div[data-testid="stHorizontalBlock"]:has(.brand-title) > div[data-testid="stColumn"]:nth-child(3) { order: 4 !important; flex: 0 0 100% !important; width: 100% !important; max-width: 100% !important; min-width: 0 !important; margin-top: 0 !important; margin-bottom: 0 !important; box-sizing: border-box !important; }'
        ' .brand-logo-wrap { display: flex !important; flex-wrap: wrap !important; align-items: center !important; gap: 0.65rem !important; margin-bottom: 0.75rem !important; min-width: 0 !important; max-width: 100% !important; width: 100% !important; box-sizing: border-box !important; }'
        ' div[data-testid="stHorizontalBlock"]:has(.brand-title) div[data-testid="stPopover"], div.st-key-btn_toggle_carrito { display: flex !important; flex-wrap: wrap !important; align-items: center !important; gap: 0.65rem !important; margin-bottom: 0.75rem !important; min-width: 0 !important; max-width: 100% !important; width: 100% !important; box-sizing: border-box !important; }'
        ' .top-green-bar, .martita-hero-sub, .martita-hero-note, .martita-strip-card, .martita-strip-card > span, .martita-strip-card > span:nth-child(2), .martita-strip-address, .martita-duo-right-sub { margin-bottom: 0.55rem !important; line-height: 1.45 !important; }'
        ' div[data-testid="stHorizontalBlock"]:has(.martita-strip-anchor) > div[data-testid="stColumn"]:nth-child(2), div[data-testid="stHorizontalBlock"]:has(.martita-strip-anchor) div[data-testid="stPopover"] { max-width: 100% !important; width: 100% !important; box-sizing: border-box !important; overflow-x: clip !important; position: relative !important; z-index: 25 !important; margin-top: 0.55rem !important; margin-bottom: 0.85rem !important; }'
        '}'
        "</style>",
        unsafe_allow_html=True,
    )
    if st.session_state.cat_activa not in IMAGENES_CATEGORIAS:
        st.session_state.cat_activa = "Todas"

    # Aplicar sugerencia seleccionada antes de instanciar st.text_input
    if "_filtro_nombre_pendiente" in st.session_state:
        st.session_state.filtro_nombre_cliente = st.session_state.pop("_filtro_nombre_pendiente")

    df_cat_completo = _cargar_catalogo_cliente()

    # -------------------------------------------------------------
    # 0. FRANJA VERDE SUPERIOR DE ANCHO COMPLETO
    # -------------------------------------------------------------
    st.markdown(
        f'<div class="top-green-bar">📍 {DIRECCION_OFICIAL} • Solo recojo en tienda • Reserva válida por 40 minutos</div>',
        unsafe_allow_html=True,
    )

    # -------------------------------------------------------------
    # 1. ENCABEZADO (HEADER) EN UNA SOLA FILA LIMPIA
    # -------------------------------------------------------------
    c_brand, c_cats, c_search, c_cart = st.columns([3.0, 1.4, 4.2, 1.8], vertical_alignment="top")

    with c_brand:
        st.markdown(
            '<div class="brand-logo-wrap">'
            '<span class="brand-logo-icon" aria-hidden="true">🏪</span>'
            '<div class="brand-text-col" style="line-height: 1.1; margin: 0; padding: 0; min-width: 0; flex: 1 1 auto;">'
            '<div class="brand-title">MINIMARKET MARTHITA</div>'
            '<div class="brand-sub">Fresco, rápido y cerca de ti</div>'
            '</div>'
            '</div>',
            unsafe_allow_html=True,
        )

    with c_cats:
        popover_cats = st.popover("☰ Categorías", use_container_width=True)
        with popover_cats:
            st.markdown(
                "<p style='font-size:0.85rem; font-weight:700; color:#054204; margin-bottom:0.4rem;'>Filtrar por categoría</p>",
                unsafe_allow_html=True,
            )
            for c_nom, c_icon in IMAGENES_CATEGORIAS.items():
                es_activa = st.session_state.cat_activa == c_nom
                prefix = "✓ " if es_activa else ""
                if st.button(f"{prefix}{c_icon} {c_nom}", key=f"pop_cat_{c_nom}", use_container_width=True):
                    st.session_state.cat_activa = c_nom
                    st.rerun()

    with c_search:
        filtro_nombre = st.text_input(
            "Buscar productos",
            placeholder="¿Qué estás buscando hoy? Ej: Leche, arroz, galletas...",
            label_visibility="collapsed",
            key="filtro_nombre_cliente",
        )
        texto_busqueda = filtro_nombre.strip().lower()
        if texto_busqueda:
            sugerencias = (
                [
                    row
                    for row in df_cat_completo.to_dict(orient="records")
                    if texto_busqueda in str(row.get("nombre", "")).lower()
                ][:6]
                if not df_cat_completo.empty
                else []
            )
            coincidencia_unica_exacta = (
                len(sugerencias) == 1
                and str(sugerencias[0].get("nombre", "")).strip().lower() == texto_busqueda
            )
            if not coincidencia_unica_exacta:
                with st.container(border=True, key="tienda_search_dropdown"):
                    if sugerencias:
                        for idx_sug, sug in enumerate(sugerencias):
                            sug_nombre = str(sug.get("nombre", ""))
                            sug_precio = float(sug.get("precio_final", 0.0) or 0.0)
                            sug_cat = str(sug.get("categoria", "") or "")
                            sug_img = str(sug.get("imagen_url") or "").strip()
                            sug_b64 = obtener_imagen_recortada_b64(sug_img) if sug_img else None
                            sug_icon = IMAGENES_CATEGORIAS.get(sug_cat, "📦")
                            sug_thumb_html = (
                                f'<img src="{sug_b64}" alt="{html.escape(sug_nombre)}">'
                                if sug_b64
                                else f'<span style="font-size:1.05rem;">{sug_icon}</span>'
                            )
                            with st.container(key=f"tienda_sug_row_{idx_sug}"):
                                st.markdown(
                                    f'<div class="tienda-sug-item">'
                                    f'<div class="tienda-sug-left">'
                                    f'<span class="tienda-sug-thumb">{sug_thumb_html}</span>'
                                    f'<span class="tienda-sug-name" title="{html.escape(sug_nombre)}">{html.escape(sug_nombre)}</span>'
                                    f'</div>'
                                    f'<span class="tienda-sug-price">S/ {sug_precio:.2f}</span>'
                                    f'</div>',
                                    unsafe_allow_html=True,
                                )
                                if st.button(
                                    sug_nombre,
                                    key=f"btn_sug_{idx_sug}_{sug.get('codigo', idx_sug)}",
                                    use_container_width=True,
                                ):
                                    st.session_state._filtro_nombre_pendiente = sug_nombre
                                    st.rerun()
                    else:
                        st.markdown(
                            f'<div class="tienda-sug-empty">'
                            f'🔍 No se encontró ningún producto con el nombre "<strong>{html.escape(filtro_nombre.strip())}</strong>".'
                            f'</div>',
                            unsafe_allow_html=True,
                        )

    with c_cart:
        total_items_carrito = sum(item.get("cantidad", 1) for item in st.session_state.carrito)
        btn_cart_label = f"🛒 Carrito ({total_items_carrito})"
        st.button(
            btn_cart_label,
            key="btn_toggle_carrito",
            use_container_width=True,
            on_click=_cb_toggle_carrito_tienda,
        )

    # -------------------------------------------------------------
    # 2. BANNER SUPERIOR FIJO ÚNICO (SOLO BANNER_1)
    # -------------------------------------------------------------
    banner_1_b64 = obtener_imagen_banner_b64("banner_1")
    banner_1_movil_b64 = obtener_canasta_banner_movil_b64() or banner_1_b64
    hero_bg_html = (
        (f'<img class="martita-brand-bg" src="{banner_1_b64}" alt="FRESCURA Y RAPIDEZ EN TU BARRIO">' if banner_1_b64 else "")
        + (f'<img class="martita-brand-bg-mobile" src="{banner_1_movil_b64}" alt="FRESCURA Y RAPIDEZ EN TU BARRIO">' if banner_1_movil_b64 else "")
    )
    hero_sub_txt = html.escape(f"Separa online y recoge en {DIRECCION_OFICIAL}")
    hero_html = (
        '<div class="martita-hero-wrap">'
        f'{hero_bg_html}'
        '<div class="martita-hero-left">'
        '<div class="martita-hero-tag">FRESCURA Y RAPIDEZ EN TU BARRIO</div>'
        '<div class="martita-hero-title">Tu compra diaria, <span style="color:#1D6517">lista para recoger</span></div>'
        f'<div class="martita-hero-sub">{hero_sub_txt}</div>'
        '<div class="martita-hero-note">Solo recojo en tienda • Reserva válida por 40 minutos</div>'
        '</div>'
        '</div>'
    )
    st.markdown(hero_html, unsafe_allow_html=True)

    # -------------------------------------------------------------
    # 3. FRANJA DE RECOJO CON BOTÓN POPOVER DEL MAPA
    # -------------------------------------------------------------
    col_strip_txt, col_strip_map = st.columns([7.5, 2.5], vertical_alignment="center")
    with col_strip_txt:
        st.markdown(
            '<div class="martita-strip-anchor" style="display:none;"></div>'
            '<div class="martita-strip-card" style="background-color: #F8F9FA; border: 1px solid #E5E7EB; border-radius: 12px; padding: 0.72rem 1.15rem; display: flex; align-items: center; flex-wrap: wrap; gap: 0.6rem; font-size: 1.06rem; line-height: 1.4; color: #1F2937;">'
            '<span>🏪</span>'
            '<span><strong style="font-weight: 700; color: #054204;">Modalidad:</strong> Solo recojo en tienda • Reserva válida por 40 minutos</span>'
            '<span class="martita-strip-sep" style="color:#D1D5DB;">•</span>'
            f'<span class="martita-strip-address" style="color:#4B5563;">{DIRECCION_OFICIAL}</span>'
            '</div>',
            unsafe_allow_html=True,
        )

    with col_strip_map:
        popover_mapa = st.popover("📍 Ver ubicación en el mapa", use_container_width=True)
        with popover_mapa:
            st.markdown(
                f'<div class="martita-map-card" style="text-align: center; padding: 0.65rem 0.75rem;">'
                f'<p style="font-weight: 700; color: #054204; margin-bottom: 0.35rem; line-height: 1.35;">Minimarket Marthita</p>'
                f'<p style="font-size: 0.85rem; color: #4B5563; margin-bottom: 0.65rem; line-height: 1.45;">{DIRECCION_OFICIAL}<br>'
                f'<span style="color:#1D6517; font-weight:600;">Atención: Lun a Dom 7:00 am - 10:00 pm</span></p>'
                f'<a class="martita-map-btn" href="{GOOGLE_MAPS_URL}" target="_blank" style="display:inline-flex; align-items:center; justify-content:center; width:100%; max-width:100%; box-sizing:border-box; background-color:#55A6C3; color:#FFFFFF; padding:0.5rem 0.85rem; border-radius:8px; text-decoration:none; font-size:0.85rem; font-weight:700; line-height:1.3; white-space:normal; text-align:center;">Abrir en Google Maps ↗</a>'
                f'</div>',
                unsafe_allow_html=True,
            )

    # -------------------------------------------------------------
    # 4. SELECTOR HORIZONTAL DE CATEGORÍAS EN 1 SOLO CLIC
    # -------------------------------------------------------------
    lista_categorias = list(IMAGENES_CATEGORIAS.keys())
    cat_imgs_b64 = {cat: obtener_imagen_categoria_b64(cat) for cat in lista_categorias}
    cat_css_rules = []
    for i, cat_name in enumerate(lista_categorias):
        b64_cat = cat_imgs_b64.get(cat_name)
        if b64_cat:
            cat_css_rules.append(
                f'div[class*="st-key-btn_cat_sel_{i}"] button::before {{ '
                f'content: ""; display: block; background-image: url("{b64_cat}"); '
                f'background-origin: content-box; background-size: contain; background-repeat: no-repeat; background-position: center; }}'
            )
    if cat_css_rules:
        st.markdown(f"<style>{' '.join(cat_css_rules)}</style>", unsafe_allow_html=True)

    cat_cols = st.columns(len(lista_categorias))

    for i, cat_name in enumerate(lista_categorias):
        cat_icon = IMAGENES_CATEGORIAS.get(cat_name, "📦")
        es_seleccionada = st.session_state.cat_activa == cat_name
        btn_label = cat_name if cat_imgs_b64.get(cat_name) else f"{cat_icon}\n\n{cat_name}"
        with cat_cols[i]:
            if st.button(
                btn_label,
                key=f"btn_cat_sel_{i}",
                type="primary" if es_seleccionada else "secondary",
                use_container_width=True,
            ):
                st.session_state.cat_activa = cat_name
                st.rerun()

    st.markdown("<div style='height: 1.0rem;'></div>", unsafe_allow_html=True)

    # -------------------------------------------------------------
    # 4B. DOS BANNERS INFERIORES (OFERTAS FEFO -20% + RECOJO 40 MIN)
    # -------------------------------------------------------------
    if not df_cat_completo.empty and "stock_actual" in df_cat_completo.columns:
        ofertas_fefo_list = []
        for row_of_c in df_cat_completo.to_dict(orient="records"):
            try:
                stk_cli_val = float(row_of_c.get("stock_actual") or 0)
            except (TypeError, ValueError):
                stk_cli_val = 0.0
            if stk_cli_val > 0 and _es_oferta_fila(row_of_c):
                ofertas_fefo_list.append(row_of_c)
    else:
        ofertas_fefo_list = []
    n_ofertas_duo = len(ofertas_fefo_list)
    duracion_slide_duo = 4.0
    duracion_total_duo = n_ofertas_duo * duracion_slide_duo

    if n_ofertas_duo >= 2:
        slot_pct_duo = 100.0 / n_ofertas_duo
        fade_pct_duo = min(4.0, slot_pct_duo * 0.15)
        fade_seg_duo = (fade_pct_duo / 100.0) * duracion_total_duo
        keyframes_duo_css = (
            "@keyframes martitaDuoOfertaFade {"
            "0% { opacity: 0; z-index: 1; }"
            f"{fade_pct_duo:.3f}% {{ opacity: 1; z-index: 2; }}"
            f"{slot_pct_duo:.3f}% {{ opacity: 1; z-index: 2; }}"
            f"{slot_pct_duo + fade_pct_duo:.3f}% {{ opacity: 0; z-index: 1; }}"
            "100% { opacity: 0; z-index: 1; }"
            "}"
        )
    else:
        fade_seg_duo = 0.0
        keyframes_duo_css = ""

    duo_wave_svg = (
        '<svg class="martita-duo-wave-bg" viewBox="0 0 800 240" preserveAspectRatio="none" aria-hidden="true">'
        '<defs>'
        '<linearGradient id="martitaForestGrad" x1="0%" y1="0%" x2="100%" y2="100%">'
        '<stop offset="0%" stop-color="#054204"/>'
        '<stop offset="100%" stop-color="#134B0F"/>'
        '</linearGradient>'
        '</defs>'
        '<circle cx="725" cy="40" r="95" fill="rgba(121, 180, 37, 0.11)"/>'
        '<circle cx="640" cy="215" r="78" fill="rgba(29, 101, 23, 0.08)"/>'
        '<path d="M 0 0 L 458 0 C 436 78, 474 162, 444 240 L 0 240 Z" fill="url(#martitaForestGrad)"/>'
        '<path d="M 458 0 C 436 78, 474 162, 444 240" stroke="#79B425" stroke-width="5" vector-effect="non-scaling-stroke" fill="none"/>'
        '</svg>'
    )

    if keyframes_duo_css:
        st.markdown(f"<style>{keyframes_duo_css}</style>", unsafe_allow_html=True)

    col_duo_izq, col_duo_der = st.columns([1.35, 1], gap="medium")

    with col_duo_izq:
        if n_ofertas_duo >= 1:
            duo_slides_html = []
            for idx_of, row_of in enumerate(ofertas_fefo_list):
                if n_ofertas_duo == 1:
                    anim_duo = "opacity: 1; z-index: 2;"
                else:
                    delay_duo = -(((n_ofertas_duo - idx_of) % n_ofertas_duo) * duracion_slide_duo + fade_seg_duo)
                    anim_duo = f"animation: martitaDuoOfertaFade {duracion_total_duo:.2f}s infinite {delay_duo:.3f}s;"

                of_nombre = html.escape(str(row_of.get("nombre", "Producto")))
                of_cat = str(row_of.get("categoria", ""))
                of_p_fin = float(row_of.get("precio_final", 0.0))
                of_p_reg = float(row_of.get("precio_venta_unit", of_p_fin))
                of_stock = int(row_of.get("stock_actual", 0))
                of_img_src = str(row_of.get("imagen_url") or "").strip()
                of_b64 = obtener_imagen_recortada_b64(of_img_src) if of_img_src else None
                of_icon = IMAGENES_CATEGORIAS.get(of_cat, "📦")

                of_media_html = (
                    f'<img src="{of_b64}" alt="{of_nombre}">'
                    if of_b64
                    else f'<span style="font-size:3.5rem;line-height:1;">{of_icon}</span>'
                )
                duo_slides_html.append(
                    f'<div class="martita-duo-slide" style="{anim_duo}">'
                    '<div class="martita-duo-slide-left">'
                    '<div class="martita-duo-tag">OFERTA POR TIEMPO LIMITADO • -20%</div>'
                    f'<div class="martita-duo-title">{of_nombre}</div>'
                    '<div class="martita-duo-prices">'
                    f'<span class="martita-duo-price-now">S/ {of_p_fin:.2f}</span>'
                    f'<span class="martita-duo-price-old">S/ {of_p_reg:.2f}</span>'
                    '</div>'
                    f'<div class="martita-duo-meta">Quedan {of_stock} unid. • Recojo en tienda</div>'
                    '</div>'
                    '<div class="martita-duo-slide-right">'
                    '<div class="martita-duo-halo">'
                    '<div class="martita-duo-seal"><span class="martita-duo-seal-top">AHORRA</span><span class="martita-duo-seal-val">-20%</span></div>'
                    f'{of_media_html}'
                    '</div>'
                    '</div>'
                    '</div>'
                )

            st.markdown(
                '<div class="martita-duo-anchor" style="display:none;"></div>'
                f'<div class="martita-duo-left-box">{duo_wave_svg}{"".join(duo_slides_html)}</div>',
                unsafe_allow_html=True,
            )
            if st.button("⚡ Ver todas las Ofertas (-20%)", key="btn_duo_ver_ofertas", use_container_width=True):
                st.session_state.cat_activa = "Ofertas -20%"
                st.rerun()
        else:
            st.markdown(
                '<div class="martita-duo-anchor" style="display:none;"></div>'
                '<div class="martita-duo-left-box martita-duo-left-static">'
                '<div class="martita-duo-slide" style="opacity:1;z-index:2;position:relative;width:100%;">'
                '<div class="martita-duo-slide-left" style="width:100%;max-width:100%;flex:1;">'
                '<div class="martita-duo-tag">MINIMARKET MARTHITA</div>'
                '<div class="martita-duo-title">Productos Frescos Todos los Días</div>'
                '<div class="martita-duo-meta">Revisa nuestro catálogo actualizado con precios justos para tu hogar</div>'
                '</div>'
                '</div>'
                '</div>',
                unsafe_allow_html=True,
            )
            if st.button("🛒 Ver todas las categorías", key="btn_duo_ver_todas", use_container_width=True):
                st.session_state.cat_activa = "Todas"
                st.rerun()

    with col_duo_der:
        ilust_der_b64 = obtener_ilustracion_banner_der_b64()
        ilust_der_html = (
            '<div class="martita-duo-right-media">'
            f'<img src="{ilust_der_b64}" alt="Recojo en máximo 40 minutos">'
            '</div>'
            if ilust_der_b64
            else ""
        )
        banner_der_sub = html.escape(f"Separa desde tu celular y recoge en {DIRECCION_OFICIAL} sin colas.")
        st.markdown(
            '<div class="martita-duo-right-box">'
            '<div class="martita-duo-right-content">'
            '<div class="martita-duo-right-tag">RECOJO EN TIENDA</div>'
            '<div class="martita-duo-right-title">Recoge tu pedido en máximo <span style="color:#1D6517">40 minutos</span></div>'
            f'<div class="martita-duo-right-sub">{banner_der_sub}</div>'
            '</div>'
            f'{ilust_der_html}'
            '</div>',
            unsafe_allow_html=True,
        )
        st.link_button("📍 Ver ubicación en Google Maps", GOOGLE_MAPS_URL, use_container_width=True)

    st.markdown("<div style='height: 1.2rem;'></div>", unsafe_allow_html=True)

    _fragmento_catalogo_carrito_tienda()

    # -------------------------------------------------------------
    # 8. PIE DE PÁGINA (CONSULTA FIADO)
    # -------------------------------------------------------------
    st.markdown("<div style='height: 2.5rem;'></div>", unsafe_allow_html=True)
    st.markdown("<hr style='border: none; border-top: 1px solid #E5E7EB; margin-bottom: 1.2rem;'>", unsafe_allow_html=True)

    with st.expander("💳 Consultar mi Cuenta / Fiado", expanded=False):
        st.markdown(
            "<p style='font-size:0.88rem; color:#4B5563;'>Ingresa tu DNI de 8 dígitos para ver tu saldo pendiente, crédito disponible y el detalle de tus compras fiadas.</p>",
            unsafe_allow_html=True,
        )
        col_dni, col_btn_dni = st.columns([3, 1], vertical_alignment="bottom")
        with col_dni:
            dni_input = st.text_input(
                "DNI del cliente (8 dígitos)",
                max_chars=8,
                placeholder="Ej: 12345678",
                key="txt_dni_fiado",
            )
        with col_btn_dni:
            btn_cons_dni = st.button("Consultar Saldo", use_container_width=True, key="btn_cons_fiado_cli")

        if btn_cons_dni:
            dni_cli_limpio = dni_input.strip()
            if not (len(dni_cli_limpio) == 8 and dni_cli_limpio.isdigit()):
                st.warning("Por favor ingresa un DNI válido de exactamente 8 dígitos numéricos.")
            else:
                res_fiado = negocio.consultar_fiado(dni_cli_limpio)
                if res_fiado is not None:
                    deuda_actual = float(res_fiado["deuda_actual"])
                    limite_credito = float(res_fiado["limite_credito"])
                    saldo_disponible = max(0.0, limite_credito - deuda_actual)
                    nombre_raw = str(res_fiado.get("nombre", "")).strip()
                    nombre_oculto = " ".join(p[0] + "*" * (len(p) - 1) if len(p) > 1 else p for p in nombre_raw.split())
                    st.markdown(
                        '<div style="background:#F8F9FA; border:1px solid #E5E7EB; border-radius:10px; padding:0.8rem; margin-top:0.6rem;">'
                        f'<div style="font-weight:700; color:#054204;">Cliente: {html.escape(nombre_oculto)}</div>'
                        f'<div style="font-size:0.9rem; margin-top:0.3rem;">Deuda pendiente: <strong style="color:#DC2626;">S/ {deuda_actual:.2f}</strong></div>'
                        f'<div style="font-size:0.9rem;">Límite de crédito: <strong>S/ {limite_credito:.2f}</strong></div>'
                        f'<div style="font-size:0.9rem;">Saldo disponible para fiar: <strong style="color:#1D6517;">S/ {saldo_disponible:.2f}</strong></div>'
                        '</div>',
                        unsafe_allow_html=True,
                    )

                    historial_compras = res_fiado.get("historial_compras") or []
                    st.markdown(
                        "<div style='font-size:0.88rem; font-weight:800; color:#054204; margin-top:0.85rem; margin-bottom:0.4rem;'>🧾 Detalle de tus compras fiadas</div>",
                        unsafe_allow_html=True,
                    )
                    if not historial_compras:
                        st.info("No hay boletas de compras fiadas registradas todavía.")
                    else:
                        for compra in historial_compras:
                            c_fecha = html.escape(str(compra.get("fecha", "-") or "-"))
                            c_boleta = html.escape(str(compra.get("numero_boleta", "-") or "-"))
                            c_detalle = html.escape(str(compra.get("detalle", "") or "(Sin detalle de productos)"))
                            c_total = float(compra.get("total", 0.0) or 0.0)
                            st.markdown(
                                '<div style="background:#FFFFFF; border:1px solid #E5E7EB; border-radius:10px; padding:0.65rem 0.85rem; margin-bottom:0.45rem;">'
                                '<div style="display:flex; justify-content:space-between; align-items:center; gap:0.5rem; flex-wrap:wrap;">'
                                f'<span style="font-size:0.84rem; font-weight:700; color:#054204;">🧾 Boleta {c_boleta}</span>'
                                f'<span style="font-size:0.78rem; color:#6B7280;">📅 {c_fecha}</span>'
                                '</div>'
                                f'<div style="font-size:0.84rem; color:#374151; margin-top:0.25rem;">🛒 {c_detalle}</div>'
                                f'<div style="font-size:0.84rem; font-weight:700; color:#DC2626; margin-top:0.2rem;">Total fiado: S/ {c_total:.2f}</div>'
                                '</div>',
                                unsafe_allow_html=True,
                            )
                else:
                    st.info("No se encontró registro de cliente con ese DNI.")

    st.markdown(
        f"<div style='font-size:0.75rem; color:#9CA3AF; margin-top: 0.8rem;'>© 2026 MINIMARKET MARTHITA • Sistema de Bodega Inteligente • {DIRECCION_OFICIAL}</div>",
        unsafe_allow_html=True,
    )


# =====================================================================
# MODO 2: PANEL PRIVADO DE LA DUEÑA
# =====================================================================
def pagina_admin():
    # CSS exclusivo del Panel Privado /admin (Identidad verde MINIMARKET MARTHITA)
    st.markdown(
        """<style>
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@600;700;800;900&family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

html, body, .stApp, div[data-testid="stAppViewContainer"], section.main {
background-color: #F8FAF7 !important;
color: #054204;
font-family: 'Plus Jakarta Sans', -apple-system, sans-serif !important;
}
button, input, select, textarea, div[data-testid="stDataFrame"], div[data-testid="stTable"] {
font-family: 'Plus Jakarta Sans', -apple-system, sans-serif !important;
}
h1, h2, h3, h4, .adm-header-title h2, .dash-kpi-val, .adm-kpi-value, .pos-prod-price, .pos-cart-total, .dash-meta-amount, .adm-outfit {
font-family: 'Outfit', sans-serif !important;
}

/* Ocultar solo botones técnicos derechos de Streamlit sin ocultar stToolbar ni el botón de abrir/cerrar sidebar */
#MainMenu, footer, .stDeployButton, div[data-testid="stDecoration"],
[data-testid="stMainMenu"],
header[data-testid="stHeader"] [data-testid="stToolbarActions"],
header[data-testid="stHeader"] [data-testid="stAppDeployButton"],
header[data-testid="stHeader"] div[data-testid="stStatusWidget"] {
display: none !important;
visibility: hidden !important;
height: 0 !important;
min-height: 0 !important;
}
header[data-testid="stHeader"],
header[data-testid="stHeader"] div[data-testid="stToolbar"] {
display: flex !important;
visibility: visible !important;
height: 2.75rem !important;
min-height: 2.75rem !important;
width: 100% !important;
background: transparent !important;
border: none !important;
pointer-events: none !important;
z-index: 999990 !important;
}
header[data-testid="stHeader"] button,
div[data-testid="collapsedControl"],
div[data-testid="collapsedControl"] button,
div[data-testid="stSidebarCollapsedControl"],
div[data-testid="stSidebarCollapsedControl"] button,
button[data-testid="stExpandSidebarButton"] {
display: inline-flex !important;
align-items: center !important;
justify-content: center !important;
pointer-events: auto !important;
visibility: visible !important;
opacity: 1 !important;
color: #054204 !important;
background: #FFFFFF !important;
border: 1px solid #DCE5D8 !important;
border-radius: 8px !important;
box-shadow: 0 2px 6px rgba(5, 66, 4, 0.12) !important;
min-width: 36px !important;
min-height: 36px !important;
cursor: pointer !important;
}
button[data-testid="stExpandSidebarButton"] svg,
button[data-testid="stExpandSidebarButton"] span,
div[data-testid="collapsedControl"] svg {
color: #054204 !important;
fill: #054204 !important;
}
.block-container, div[data-testid="stMainBlockContainer"] {
padding-top: 2.35rem !important;
padding-bottom: 2.5rem !important;
padding-left: 1.5rem !important;
padding-right: 1.5rem !important;
max-width: 1460px !important;
}

/* Sidebar Verde Bosque (#054204) */
[data-testid="stSidebar"],
section[data-testid="stSidebar"] {
background-color: #054204 !important;
border-right: 1px solid #043303 !important;
visibility: visible !important;
z-index: 999991 !important;
}
section[data-testid="stSidebar"] div[data-testid="stSidebarContent"] {
padding-top: 1.1rem !important;
}
div[data-testid="stSidebarCollapseButton"],
button[data-testid="stSidebarCollapseButton"],
section[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"],
section[data-testid="stSidebar"] button[data-testid="stBaseButton-headerNoPadding"] {
display: inline-flex !important;
align-items: center !important;
justify-content: center !important;
visibility: visible !important;
opacity: 1 !important;
pointer-events: auto !important;
color: #F8FAF7 !important;
cursor: pointer !important;
}
section[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] svg,
section[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] span,
section[data-testid="stSidebar"] button[data-testid="stBaseButton-headerNoPadding"] svg,
section[data-testid="stSidebar"] button[data-testid="stBaseButton-headerNoPadding"] span {
color: #F8FAF7 !important;
fill: #F8FAF7 !important;
}
section[data-testid="stSidebar"] p,
section[data-testid="stSidebar"] span,
section[data-testid="stSidebar"] label {
color: #F8FAF7 !important;
}
section[data-testid="stSidebar"] hr {
border-color: rgba(248, 250, 247, 0.14) !important;
margin: 0.85rem 0 !important;
}
section[data-testid="stSidebar"] div[role="radiogroup"] {
gap: 0.38rem !important;
}
section[data-testid="stSidebar"] div[role="radiogroup"] > label {
position: relative !important;
background: transparent !important;
border: 1px solid rgba(255, 255, 255, 0.08) !important;
border-radius: 10px !important;
padding: 0.62rem 0.85rem !important;
margin: 0 !important;
width: 100% !important;
cursor: pointer !important;
transition: all 0.16s ease !important;
}
section[data-testid="stSidebar"] div[role="radiogroup"] > label > div:first-child {
position: absolute !important;
width: 0 !important;
height: 0 !important;
opacity: 0 !important;
margin: 0 !important;
padding: 0 !important;
overflow: hidden !important;
pointer-events: none !important;
}
section[data-testid="stSidebar"] div[role="radiogroup"] > label p {
color: #E2E8F0 !important;
font-weight: 600 !important;
font-size: 0.92rem !important;
}
section[data-testid="stSidebar"] div[role="radiogroup"] > label:hover {
background: rgba(121, 180, 37, 0.16) !important;
border-color: rgba(121, 180, 37, 0.38) !important;
}
section[data-testid="stSidebar"] div[role="radiogroup"] > label:hover p {
color: #F8FAF7 !important;
}
section[data-testid="stSidebar"] div[role="radiogroup"] > label:has(input:checked) {
background: #79B425 !important;
border-color: #79B425 !important;
box-shadow: 0 4px 12px rgba(0, 0, 0, 0.22) !important;
}
section[data-testid="stSidebar"] div[role="radiogroup"] > label:has(input:checked) p,
section[data-testid="stSidebar"] div[role="radiogroup"] > label:has(input:checked) span {
font-weight: 800 !important;
color: #054204 !important;
}
div.st-key-btn_sidebar_salir button {
background: rgba(255, 255, 255, 0.05) !important;
border: 1px solid rgba(255, 255, 255, 0.28) !important;
color: #F8FAF7 !important;
border-radius: 10px !important;
min-height: 42px !important;
}
div.st-key-btn_sidebar_salir button p {
color: #F8FAF7 !important;
font-weight: 600 !important;
}
div.st-key-btn_sidebar_salir button:hover {
background: rgba(255, 255, 255, 0.14) !important;
border-color: rgba(255, 255, 255, 0.55) !important;
color: #FFFFFF !important;
}

/* Tarjetas blancas, expanders, inputs y botones globales */
div[data-testid="stVerticalBlockBorderWrapper"] {
background: #FFFFFF !important;
border: 1px solid #DCE5D8 !important;
border-radius: 14px !important;
box-shadow: 0 2px 8px rgba(5, 66, 4, 0.03) !important;
}
div[data-testid="stExpander"] {
background: #FFFFFF !important;
border: 1px solid #DCE5D8 !important;
border-radius: 14px !important;
overflow: hidden !important;
box-shadow: 0 2px 6px rgba(5, 66, 4, 0.03) !important;
}
div[data-testid="stExpander"] summary {
color: #054204 !important;
font-weight: 700 !important;
}
div[data-baseweb="input"] > div,
div[data-baseweb="select"] > div,
textarea {
background-color: #FFFFFF !important;
border-color: #DCE5D8 !important;
border-radius: 10px !important;
color: #054204 !important;
}
div[data-baseweb="input"] > div:focus-within,
div[data-baseweb="select"] > div:focus-within {
border-color: #1D6517 !important;
box-shadow: 0 0 0 1px rgba(29, 101, 23, 0.2) !important;
}

div.st-key-pos_quick_outer_box {
background: #F1F8EC !important;
border: 1px solid #C5DEC0 !important;
border-radius: 14px !important;
padding: 0.7rem 0.85rem !important;
gap: 0.45rem !important;
}
div.st-key-btn_ocultar_rapidos_pos button {
min-height: 28px !important;
height: 28px !important;
padding: 0 0.45rem !important;
font-size: 0.82rem !important;
border-radius: 8px !important;
}
div.st-key-pos_web_orders_box {
background: #F1F8EC !important;
border: 2px solid #79B425 !important;
border-radius: 14px !important;
box-shadow: 0 4px 14px rgba(121, 180, 37, 0.14) !important;
}
div[data-testid="stVerticalBlockBorderWrapper"]:has(div[data-testid="stHorizontalBlock"] .st-key-pos_cart_outer_box),
div[data-testid="stLayoutWrapper"]:has(> div[data-testid="stVerticalBlock"] > div[data-testid="stHorizontalBlock"] .st-key-pos_cart_outer_box) > div[data-testid="stVerticalBlock"],
section[data-testid="stMain"] div[data-testid="stFragment"]:has(.st-key-pos_cart_outer_box) {
background: transparent !important;
border: none !important;
box-shadow: none !important;
padding: 0 !important;
}

div.stButton > button,
div.stFormSubmitButton > button,
div.stDownloadButton > button {
min-height: 44px !important;
border-radius: 10px !important;
font-size: 0.92rem !important;
font-weight: 700 !important;
transition: all 0.15s ease !important;
}
div[class*="st-key-btn_pos_add_"],
div[class*="st-key-btn_pos_add_"] div.stButton {
flex: 0 0 auto !important;
height: auto !important;
min-height: 0 !important;
margin: 0 !important;
}
div[class*="st-key-btn_pos_add_"] button {
min-height: 36px !important;
height: 36px !important;
max-height: 36px !important;
padding: 0.25rem 0.75rem !important;
font-size: 0.88rem !important;
line-height: 1.1 !important;
border-radius: 9px !important;
display: inline-flex !important;
align-items: center !important;
justify-content: center !important;
}
div[class*="st-key-btn_pos_add_"] button p {
font-size: 0.88rem !important;
line-height: 1.1 !important;
margin: 0 !important;
}
button[kind="primary"],
button[data-testid="stBaseButton-primary"],
div[class*="st-key-btn_pos_add_"] button:not(:disabled) {
background-color: #1D6517 !important;
border: 1px solid #1D6517 !important;
color: #FFFFFF !important;
}
button[kind="primary"] p,
button[data-testid="stBaseButton-primary"] p,
div[class*="st-key-btn_pos_add_"] button:not(:disabled) p {
color: #FFFFFF !important;
font-weight: 700 !important;
}
button[kind="primary"]:hover,
button[data-testid="stBaseButton-primary"]:hover,
div[class*="st-key-btn_pos_add_"] button:not(:disabled):hover {
background-color: #144A10 !important;
border-color: #144A10 !important;
color: #FFFFFF !important;
}
div[class*="st-key-btn_pos_add_"] button:disabled {
background-color: #F8FAF7 !important;
border: 1px solid #DCE5D8 !important;
color: #94A3B8 !important;
opacity: 1 !important;
cursor: not-allowed !important;
}
div[class*="st-key-btn_pos_add_"] button:disabled p {
color: #94A3B8 !important;
font-weight: 600 !important;
}
button[kind="secondary"],
button[data-testid="stBaseButton-secondary"] {
background-color: #FFFFFF !important;
border: 1px solid #DCE5D8 !important;
color: #054204 !important;
}
button[kind="secondary"] p,
button[data-testid="stBaseButton-secondary"] p {
color: #054204 !important;
}
button[kind="secondary"]:hover,
button[data-testid="stBaseButton-secondary"]:hover {
background-color: #F1F8EC !important;
border-color: #1D6517 !important;
color: #1D6517 !important;
}

/* Botones superiores del encabezado (/admin) */
div.st-key-btn_top_nueva_venta button {
background-color: #1D6517 !important;
border: 1px solid #1D6517 !important;
color: #FFFFFF !important;
white-space: nowrap !important;
}
div.st-key-btn_top_nueva_venta button p {
color: #FFFFFF !important;
white-space: nowrap !important;
font-weight: 700 !important;
}
div.st-key-btn_top_nueva_venta button:hover {
background-color: #144A10 !important;
border-color: #144A10 !important;
}
div.st-key-btn_top_carga_masiva button {
background-color: #FFFFFF !important;
border: 1.5px solid #1D6517 !important;
color: #1D6517 !important;
white-space: nowrap !important;
}
div.st-key-btn_top_carga_masiva button p {
color: #1D6517 !important;
white-space: nowrap !important;
font-weight: 700 !important;
}
div.st-key-btn_top_carga_masiva button:hover {
background-color: #F1F8EC !important;
border-color: #054204 !important;
}
div.st-key-btn_top_actualizar_pedidos button {
background-color: #F8FAF7 !important;
border: 1px solid #DCE5D8 !important;
color: #4B5E4A !important;
white-space: nowrap !important;
font-size: 0.85rem !important;
}
div.st-key-btn_top_actualizar_pedidos button p {
color: #4B5E4A !important;
white-space: nowrap !important;
font-weight: 600 !important;
font-size: 0.85rem !important;
}
div.st-key-btn_top_actualizar_pedidos button:hover {
background-color: #F1F8EC !important;
border-color: #1D6517 !important;
color: #1D6517 !important;
}

/* Botones de método de pago en POS, Pedidos Web y Abono de Fiado (una sola fila, sin partir texto) */
div.st-key-pos_metodo_pago div[role="radiogroup"],
div[class*="st-key-web_met_entrega_"] div[role="radiogroup"],
div.st-key-abono_metodo_turno div[role="radiogroup"] {
display: flex !important;
flex-wrap: nowrap !important;
gap: 0.28rem !important;
width: 100% !important;
}
div.st-key-pos_metodo_pago div[role="radiogroup"] > label,
div[class*="st-key-web_met_entrega_"] div[role="radiogroup"] > label,
div.st-key-abono_metodo_turno div[role="radiogroup"] > label {
position: relative !important;
flex: 1 1 0% !important;
min-width: 0 !important;
justify-content: center !important;
align-items: center !important;
background: #FFFFFF !important;
border: 1px solid #DCE5D8 !important;
border-radius: 10px !important;
padding: 0.38rem 0.45rem !important;
min-height: 38px !important;
margin: 0 !important;
white-space: nowrap !important;
font-size: 0.8rem !important;
cursor: pointer !important;
transition: all 0.15s ease !important;
}
div.st-key-pos_metodo_pago div[role="radiogroup"] > label > div:first-child,
div[class*="st-key-web_met_entrega_"] div[role="radiogroup"] > label > div:first-child,
div.st-key-abono_metodo_turno div[role="radiogroup"] > label > div:first-child {
position: absolute !important;
width: 0 !important;
height: 0 !important;
opacity: 0 !important;
margin: 0 !important;
padding: 0 !important;
overflow: hidden !important;
pointer-events: none !important;
}
div.st-key-pos_metodo_pago div[role="radiogroup"] > label p,
div[class*="st-key-web_met_entrega_"] div[role="radiogroup"] > label p,
div.st-key-abono_metodo_turno div[role="radiogroup"] > label p {
white-space: nowrap !important;
font-size: 0.78rem !important;
font-weight: 700 !important;
color: #054204 !important;
margin: 0 !important;
line-height: 1.2 !important;
}
div.st-key-pos_metodo_pago div[role="radiogroup"] > label:hover,
div[class*="st-key-web_met_entrega_"] div[role="radiogroup"] > label:hover,
div.st-key-abono_metodo_turno div[role="radiogroup"] > label:hover {
background: #F1F8EC !important;
border-color: #79B425 !important;
}
div.st-key-pos_metodo_pago div[role="radiogroup"] > label:has(input:checked),
div[class*="st-key-web_met_entrega_"] div[role="radiogroup"] > label:has(input:checked),
div.st-key-abono_metodo_turno div[role="radiogroup"] > label:has(input:checked) {
background: #1D6517 !important;
border-color: #1D6517 !important;
}
div.st-key-pos_metodo_pago div[role="radiogroup"] > label:has(input:checked) p,
div[class*="st-key-web_met_entrega_"] div[role="radiogroup"] > label:has(input:checked) p,
div.st-key-abono_metodo_turno div[role="radiogroup"] > label:has(input:checked) p {
color: #FFFFFF !important;
font-weight: 800 !important;
}

/* Encabezado superior y pastillas */
.adm-header-title {
display: flex;
align-items: center;
flex-wrap: wrap;
gap: 0.7rem;
margin: 0;
}
.adm-header-title h2 {
margin: 0 !important;
font-size: 1.6rem !important;
font-weight: 800 !important;
color: #054204 !important;
line-height: 1.15 !important;
letter-spacing: -0.3px !important;
}
.adm-caja-pill {
display: inline-flex;
align-items: center;
background: #E7EFE3;
border: 1px solid #C5DEC0;
color: #1D6517;
font-size: 0.84rem;
font-weight: 700;
padding: 0.28rem 0.78rem;
border-radius: 9999px;
white-space: nowrap;
}
.adm-header-sub {
font-size: 0.88rem;
color: #4B5E4A;
margin-top: 0.2rem;
}

/* Barra única de Meta de Venta */
.dash-meta-track {
display: block;
width: 100%;
height: 11px;
background-color: #E7EFE3;
border-radius: 999px;
overflow: hidden;
margin: 0;
padding: 0;
font-size: 0;
line-height: 0;
}
.dash-meta-fill {
display: block;
height: 100%;
background: linear-gradient(90deg, #1D6517 0%, #79B425 100%);
border-radius: 999px;
transition: width 0.25s ease;
}

/* Tarjetas KPI Dashboard con altura igualada */
div[data-testid="stHorizontalBlock"]:has(.dash-kpi-marker) {
align-items: stretch !important;
}
div[data-testid="stHorizontalBlock"]:has(.dash-kpi-marker) > div[data-testid="stColumn"] {
display: flex !important;
flex-direction: column !important;
min-width: 0 !important;
}
div[data-testid="stHorizontalBlock"]:has(.dash-kpi-marker) > div[data-testid="stColumn"] > div[data-testid="stVerticalBlock"],
div[data-testid="stHorizontalBlock"]:has(.dash-kpi-marker) > div[data-testid="stColumn"] > div[data-testid="stVerticalBlock"] > div[data-testid="stElementContainer"],
div[data-testid="stHorizontalBlock"]:has(.dash-kpi-marker) div[data-testid="stLayoutWrapper"]:has(> div[class*="st-key-dash_kpi_card_"]),
div[data-testid="stHorizontalBlock"]:has(.dash-kpi-marker) div[data-testid="stVerticalBlockBorderWrapper"]:has(.dash-kpi-marker) {
height: 100% !important;
flex: 1 1 auto !important;
display: flex !important;
flex-direction: column !important;
min-width: 0 !important;
}
div[class*="st-key-dash_kpi_card_"],
div[data-testid="stVerticalBlockBorderWrapper"]:has(.dash-kpi-marker) {
display: flex !important;
flex-direction: column !important;
justify-content: space-between !important;
min-height: 170px !important;
height: 100% !important;
padding: 0.95rem 1.05rem !important;
gap: 0.28rem !important;
background: #FFFFFF !important;
border: 1px solid #DCE5D8 !important;
border-radius: 14px !important;
box-shadow: 0 2px 8px rgba(5, 66, 4, 0.03) !important;
box-sizing: border-box !important;
overflow: hidden !important;
}
div[class*="st-key-dash_kpi_card_"] div[data-testid="stElementContainer"],
div[class*="st-key-dash_kpi_card_"] div[data-testid="stMarkdownContainer"] {
margin: 0 !important;
padding: 0 !important;
width: 100% !important;
min-width: 0 !important;
}
div.st-key-btn_dash_ir_fiados,
div.st-key-btn_dash_ir_fiados div.stButton {
width: fit-content !important;
margin: 0 !important;
padding: 0 !important;
}
div.st-key-btn_dash_ir_fiados button {
min-height: 26px !important;
height: 26px !important;
padding: 0.2rem 0.55rem !important;
font-size: 0.78rem !important;
font-weight: 700 !important;
width: fit-content !important;
line-height: 1.1 !important;
background: #F1F8EC !important;
border: 1px solid #C5DEC0 !important;
color: #1D6517 !important;
border-radius: 9999px !important;
justify-content: center !important;
align-items: center !important;
display: inline-flex !important;
white-space: nowrap !important;
}
div.st-key-btn_dash_ir_fiados button p {
color: #1D6517 !important;
font-size: 0.78rem !important;
font-weight: 700 !important;
line-height: 1.1 !important;
margin: 0 !important;
white-space: nowrap !important;
}
div.st-key-btn_dash_ir_fiados button:hover {
background: #1D6517 !important;
border-color: #1D6517 !important;
color: #FFFFFF !important;
}
div.st-key-btn_dash_ir_fiados button:hover p {
color: #FFFFFF !important;
}

.dash-kpi-head {
display: flex;
justify-content: space-between;
align-items: center;
gap: 0.4rem;
margin-bottom: 0.2rem;
}
.dash-kpi-title {
font-size: 0.85rem;
font-weight: 700;
color: #4B5E4A;
white-space: nowrap;
overflow: hidden;
text-overflow: ellipsis;
}
.dash-kpi-pill {
font-size: 0.72rem;
font-weight: 700;
padding: 0.14rem 0.52rem;
border-radius: 9999px;
white-space: nowrap;
flex-shrink: 0;
}
.dash-kpi-val {
font-family: 'Outfit', sans-serif !important;
font-size: clamp(2.2rem, 3.1vw, 2.85rem) !important;
font-weight: 700 !important;
color: #054204;
line-height: 1.08 !important;
letter-spacing: -0.02em;
margin: 0.14rem 0;
white-space: nowrap;
}
.dash-kpi-sub {
display: block;
height: 26px;
line-height: 26px;
font-size: 0.78rem;
color: #5C6F5B;
margin: 0;
white-space: nowrap;
overflow: hidden;
text-overflow: ellipsis;
}

/* Tarjetas POS: Productos Más Comprados (1 toque) unificadas */
div.st-key-pos_quick_outer_box div[data-testid="stHorizontalBlock"]:has(.pos-quick-row-marker) {
display: flex !important;
flex-direction: row !important;
align-items: stretch !important;
gap: 0.5rem !important;
}
div.st-key-pos_quick_outer_box div[data-testid="stHorizontalBlock"]:has(.pos-quick-row-marker) > div[data-testid="stColumn"] {
flex: 1 1 0 !important;
min-width: 0 !important;
display: flex !important;
flex-direction: column !important;
}
div.st-key-pos_quick_outer_box div[data-testid="stHorizontalBlock"]:has(.pos-quick-row-marker) > div[data-testid="stColumn"] > div[data-testid="stVerticalBlock"],
div.st-key-pos_quick_outer_box div[data-testid="stHorizontalBlock"]:has(.pos-quick-row-marker) > div[data-testid="stColumn"] > div[data-testid="stVerticalBlock"] > div[data-testid="stElementContainer"],
div.st-key-pos_quick_outer_box div[data-testid="stHorizontalBlock"]:has(.pos-quick-row-marker) div[data-testid="stLayoutWrapper"]:has(> div[class*="st-key-pos_quick_wrap_"]) {
width: 100% !important;
min-width: 0 !important;
max-width: 100% !important;
}
div[class*="st-key-pos_quick_wrap_"] {
position: relative !important;
background: #FFFFFF !important;
border: 1px solid #DCE5D8 !important;
border-radius: 12px !important;
padding: 0.48rem 0.42rem 0.38rem 0.42rem !important;
gap: 0.18rem !important;
height: 118px !important;
min-height: 118px !important;
max-height: 118px !important;
width: 100% !important;
min-width: 0 !important;
display: flex !important;
flex-direction: column !important;
justify-content: space-between !important;
align-items: center !important;
box-sizing: border-box !important;
overflow: hidden !important;
box-shadow: 0 1px 4px rgba(5, 66, 4, 0.04) !important;
transition: background-color 0.15s ease, border-color 0.15s ease, transform 0.12s ease !important;
cursor: pointer !important;
}
div[class*="st-key-pos_quick_wrap_"]:hover {
background: #F1F8EC !important;
border-color: #1D6517 !important;
transform: translateY(-1px) !important;
}
div[class*="st-key-pos_quick_wrap_"] div[data-testid="stElementContainer"],
div[class*="st-key-pos_quick_wrap_"] div[data-testid="stMarkdownContainer"],
div[class*="st-key-pos_quick_wrap_"] div.stButton {
position: static !important;
width: 100% !important;
min-width: 0 !important;
max-width: 100% !important;
margin: 0 !important;
padding: 0 !important;
}
.pos-quick-top {
width: 100%;
min-width: 0;
max-width: 100%;
display: flex;
flex-direction: column;
align-items: center;
gap: 0.22rem;
}
.pos-quick-img {
height: 52px;
width: 100%;
display: flex;
align-items: center;
justify-content: center;
margin: 0;
flex-shrink: 0;
}
.pos-quick-img img {
max-height: 50px;
max-width: 100%;
object-fit: contain;
}
.pos-quick-name {
display: block;
width: 100%;
max-width: 100%;
font-size: 0.78rem;
font-weight: 700;
color: #054204;
line-height: 1.25;
text-align: center;
white-space: nowrap;
overflow: hidden;
text-overflow: ellipsis;
}
div[class*="st-key-btn_pos_quick_"] div.stButton > button,
div[class*="st-key-btn_pos_quick_"] div.stButton > button[kind="secondary"],
div[class*="st-key-btn_pos_quick_"] div.stButton > button[data-testid="stBaseButton-secondary"] {
position: static !important;
background: transparent !important;
background-color: transparent !important;
border: none !important;
box-shadow: none !important;
border-radius: 0 !important;
min-height: 22px !important;
height: 22px !important;
padding: 0 !important;
margin: 0 !important;
width: 100% !important;
display: flex !important;
align-items: center !important;
justify-content: center !important;
}
div[class*="st-key-btn_pos_quick_"] div.stButton > button::after {
content: "" !important;
position: absolute !important;
inset: 0 !important;
z-index: 2 !important;
background: transparent !important;
}
div[class*="st-key-btn_pos_quick_"] div.stButton > button:hover,
div[class*="st-key-btn_pos_quick_"] div.stButton > button:focus,
div[class*="st-key-btn_pos_quick_"] div.stButton > button:active {
background: transparent !important;
background-color: transparent !important;
border: none !important;
box-shadow: none !important;
}
div[class*="st-key-btn_pos_quick_"] div.stButton > button p {
font-family: 'Outfit', sans-serif !important;
font-size: 0.9rem !important;
font-weight: 800 !important;
color: #1D6517 !important;
line-height: 1.1 !important;
margin: 0 !important;
white-space: nowrap !important;
}

/* Distribución principal POS en escritorio (>1024px): proporción equilibrada 2.0:1 sin aplastar ni recortar */
@media (min-width: 1025px) {
div[data-testid="stHorizontalBlock"]:has(> div[data-testid="stColumn"] .st-key-pos_cart_outer_box) {
align-items: flex-start !important;
}
div[data-testid="stHorizontalBlock"]:has(> div[data-testid="stColumn"] .st-key-pos_cart_outer_box) > div[data-testid="stColumn"] {
min-width: 0 !important;
}
}
@media (min-width: 768px) {
.pos-cart-backdrop,
div[data-testid="stElementContainer"]:has(.pos-cart-backdrop),
div[data-testid="stLayoutWrapper"]:has(.pos-cart-backdrop),
div.st-key-pos_cart_outer_box div[data-testid="stColumn"]:has(.st-key-btn_pos_cerrar_carrito_movil),
div.st-key-btn_pos_cerrar_carrito_movil {
display: none !important;
}
div.st-key-pos_cart_outer_box div[data-testid="stHorizontalBlock"]:has(.st-key-btn_pos_limpiar) {
display: flex !important;
flex-direction: row !important;
flex-wrap: nowrap !important;
align-items: center !important;
gap: 0.45rem !important;
}
div.st-key-pos_cart_outer_box div[data-testid="stHorizontalBlock"]:has(.st-key-btn_pos_limpiar) > div[data-testid="stColumn"]:nth-child(1) {
flex: 1 1 auto !important;
width: auto !important;
min-width: 0 !important;
}
div.st-key-pos_cart_outer_box div[data-testid="stHorizontalBlock"]:has(.st-key-btn_pos_limpiar) > div[data-testid="stColumn"]:nth-child(2) {
flex: 0 0 auto !important;
width: auto !important;
min-width: 76px !important;
}
}
@media (min-width: 768px) and (max-width: 1024px) {
div[data-testid="stHorizontalBlock"]:has(> div[data-testid="stColumn"] .st-key-pos_cart_outer_box) {
display: flex !important;
flex-direction: row !important;
flex-wrap: nowrap !important;
align-items: flex-start !important;
gap: 0.65rem !important;
}
div[data-testid="stHorizontalBlock"]:has(> div[data-testid="stColumn"] .st-key-pos_cart_outer_box) > div[data-testid="stColumn"]:nth-child(1) {
flex: 1 1 60% !important;
width: 60% !important;
max-width: 60% !important;
min-width: 0 !important;
}
div[data-testid="stHorizontalBlock"]:has(> div[data-testid="stColumn"] .st-key-pos_cart_outer_box) > div[data-testid="stColumn"]:nth-child(2) {
flex: 1 1 40% !important;
width: 40% !important;
max-width: 40% !important;
min-width: 245px !important;
}
}

/* Carrito de Venta POS equilibrado (- 1 + 🗑️) */
div.st-key-pos_cart_outer_box {
padding: 0.85rem 1rem !important;
}
div.st-key-btn_pos_limpiar div.stButton > button {
white-space: nowrap !important;
padding: 0 0.55rem !important;
min-height: 30px !important;
height: 30px !important;
font-size: 0.78rem !important;
}
div.st-key-pos_cart_items_list {
gap: 0 !important;
}
div[data-testid="stLayoutWrapper"]:has(> div[class*="st-key-pos_cart_row_"]) {
margin-bottom: 0.16rem !important;
}
div[class*="st-key-pos_cart_row_"] {
background: transparent !important;
border: none !important;
border-bottom: 1px solid #E7EFE3 !important;
border-radius: 0 !important;
padding: 0.38rem 0.05rem !important;
margin-bottom: 0 !important;
gap: 0.28rem !important;
}
div[class*="st-key-pos_cart_row_"]:last-child {
border-bottom: none !important;
}
div[class*="st-key-pos_cart_row_"] div[data-testid="stHorizontalBlock"] {
display: flex !important;
flex-direction: row !important;
flex-wrap: nowrap !important;
gap: 0.25rem !important;
align-items: center !important;
width: 100% !important;
}
div[class*="st-key-pos_cart_row_"] div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]:nth-child(1),
div[class*="st-key-pos_cart_row_"] div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]:nth-child(3) {
flex: 0 0 38px !important;
width: 38px !important;
min-width: 38px !important;
max-width: 38px !important;
}
div[class*="st-key-pos_cart_row_"] div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]:nth-child(2) {
flex: 0 0 30px !important;
width: 30px !important;
min-width: 30px !important;
max-width: 30px !important;
}
div[class*="st-key-pos_cart_row_"] div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]:nth-child(4) {
flex: 0 0 38px !important;
width: 38px !important;
min-width: 38px !important;
max-width: 38px !important;
margin-left: auto !important;
}
div[class*="st-key-pos_cart_row_"] div[data-testid="stElementContainer"],
div[class*="st-key-pos_cart_row_"] div[data-testid="stMarkdownContainer"],
div[class*="st-key-pos_cart_row_"] div.stButton {
margin: 0 !important;
padding: 0 !important;
}
.pos-cart-info {
width: 100%;
min-width: 0;
}
.pos-cart-info-top {
display: flex;
justify-content: space-between;
align-items: flex-start;
gap: 0.45rem;
min-width: 0;
}
.pos-cart-name {
font-size: 0.98rem !important;
font-weight: 700 !important;
color: #054204;
line-height: 1.24;
display: -webkit-box;
-webkit-line-clamp: 2;
-webkit-box-orient: vertical;
overflow: hidden;
text-overflow: ellipsis;
min-width: 0;
flex: 1 1 auto;
}
.pos-cart-meta {
font-size: 0.88rem !important;
font-weight: 500;
color: #5C6F5B;
line-height: 1.25;
margin-top: 0.12rem;
white-space: nowrap;
overflow: hidden;
text-overflow: ellipsis;
}
.pos-cart-sub {
font-size: 0.98rem !important;
font-weight: 800;
color: #054204;
line-height: 1.24;
white-space: nowrap;
flex-shrink: 0;
}
.pos-cart-total {
font-size: 1.35rem !important;
font-weight: 800 !important;
}
.pos-cart-qty {
height: 34px !important;
min-height: 34px !important;
line-height: 34px !important;
display: flex !important;
align-items: center !important;
justify-content: center !important;
text-align: center !important;
font-weight: 800 !important;
font-size: 0.96rem !important;
color: #054204 !important;
background: transparent !important;
border: none !important;
padding: 0 !important;
box-sizing: border-box !important;
}
div[class*="st-key-pos_cart_dec_"] button,
div[class*="st-key-pos_cart_dec_"] div.stButton > button,
div[class*="st-key-pos_cart_dec_"] div.stButton > button[kind="secondary"],
div[class*="st-key-pos_cart_dec_"] div.stButton > button[data-testid="stBaseButton-secondary"],
div[class*="st-key-pos_cart_inc_"] button,
div[class*="st-key-pos_cart_inc_"] div.stButton > button,
div[class*="st-key-pos_cart_inc_"] div.stButton > button[kind="secondary"],
div[class*="st-key-pos_cart_inc_"] div.stButton > button[data-testid="stBaseButton-secondary"] {
color: #1D6517 !important;
background-color: #F1F8EC !important;
border: 1px solid #8BBF58 !important;
font-weight: 800 !important;
font-size: 1.05rem !important;
line-height: 1 !important;
min-height: 34px !important;
height: 34px !important;
max-height: 34px !important;
width: 36px !important;
min-width: 34px !important;
padding: 0 !important;
border-radius: 7px !important;
display: inline-flex !important;
align-items: center !important;
justify-content: center !important;
white-space: nowrap !important;
overflow: visible !important;
box-shadow: none !important;
opacity: 1 !important;
visibility: visible !important;
}
div[class*="st-key-pos_cart_dec_"] button:hover,
div[class*="st-key-pos_cart_dec_"] button:focus,
div[class*="st-key-pos_cart_dec_"] button:active,
div[class*="st-key-pos_cart_inc_"] button:hover,
div[class*="st-key-pos_cart_inc_"] button:focus,
div[class*="st-key-pos_cart_inc_"] button:active {
background-color: #E2F2D6 !important;
border-color: #1D6517 !important;
color: #1D6517 !important;
}
div[class*="st-key-pos_cart_dec_"] button *,
div[class*="st-key-pos_cart_dec_"] button p,
div[class*="st-key-pos_cart_dec_"] button div,
div[class*="st-key-pos_cart_dec_"] button span,
div[class*="st-key-pos_cart_inc_"] button *,
div[class*="st-key-pos_cart_inc_"] button p,
div[class*="st-key-pos_cart_inc_"] button div,
div[class*="st-key-pos_cart_inc_"] button span {
color: #1D6517 !important;
fill: #1D6517 !important;
background-color: transparent !important;
border: none !important;
font-weight: 800 !important;
font-size: 1.05rem !important;
line-height: 1 !important;
margin: 0 !important;
padding: 0 !important;
display: inline-flex !important;
align-items: center !important;
justify-content: center !important;
width: auto !important;
opacity: 1 !important;
visibility: visible !important;
}
div[class*="st-key-pos_cart_rm_"] button,
div[class*="st-key-pos_cart_rm_"] div.stButton > button,
div[class*="st-key-pos_cart_rm_"] div.stButton > button[kind="secondary"],
div[class*="st-key-pos_cart_rm_"] div.stButton > button[data-testid="stBaseButton-secondary"] {
background-color: transparent !important;
color: #64748B !important;
border: 1px solid transparent !important;
height: 34px !important;
min-height: 34px !important;
max-height: 34px !important;
width: 36px !important;
min-width: 34px !important;
padding: 0 0.25rem !important;
font-size: 0.92rem !important;
line-height: 1 !important;
border-radius: 7px !important;
display: inline-flex !important;
align-items: center !important;
justify-content: center !important;
white-space: nowrap !important;
overflow: visible !important;
box-shadow: none !important;
opacity: 1 !important;
visibility: visible !important;
}
div[class*="st-key-pos_cart_rm_"] button:hover {
background-color: #FFF1F2 !important;
border-color: #FECDD3 !important;
color: #BE123C !important;
}
div[class*="st-key-pos_cart_rm_"] button *,
div[class*="st-key-pos_cart_rm_"] button p,
div[class*="st-key-pos_cart_rm_"] button div,
div[class*="st-key-pos_cart_rm_"] button span {
font-size: 0.88rem !important;
line-height: 1 !important;
margin: 0 !important;
padding: 0 !important;
opacity: 1 !important;
visibility: visible !important;
}

/* Tarjetas del catálogo POS: altura uniforme y botón anclado al fondo */
div.st-key-pos_catalogo_grid_box div[data-testid="stHorizontalBlock"]:has(.pos-grid-row-marker) {
align-items: stretch !important;
}
div.st-key-pos_catalogo_grid_box div[data-testid="stHorizontalBlock"]:has(.pos-grid-row-marker) > div[data-testid="stColumn"] {
display: flex !important;
flex-direction: column !important;
min-width: 0 !important;
}
div.st-key-pos_catalogo_grid_box div[data-testid="stHorizontalBlock"]:has(.pos-grid-row-marker) > div[data-testid="stColumn"] > div[data-testid="stVerticalBlock"],
div.st-key-pos_catalogo_grid_box div[data-testid="stHorizontalBlock"]:has(.pos-grid-row-marker) > div[data-testid="stColumn"] > div[data-testid="stVerticalBlock"] > div[data-testid="stElementContainer"],
div.st-key-pos_catalogo_grid_box div[data-testid="stHorizontalBlock"]:has(.pos-grid-row-marker) div[data-testid="stLayoutWrapper"]:has(> div[class*="st-key-pos_prod_card_"]) {
height: 100% !important;
flex: 1 1 auto !important;
display: flex !important;
flex-direction: column !important;
min-width: 0 !important;
}
div[class*="st-key-pos_prod_card_"] {
background: #FFFFFF !important;
border: 1px solid #DCE5D8 !important;
border-radius: 14px !important;
padding: 0.65rem !important;
box-shadow: 0 1px 4px rgba(5, 66, 4, 0.03) !important;
min-height: 264px !important;
height: 100% !important;
display: flex !important;
flex-direction: column !important;
justify-content: space-between !important;
gap: 0.45rem !important;
box-sizing: border-box !important;
overflow: hidden !important;
}
div[class*="st-key-pos_prod_card_"] > div[data-testid="stElementContainer"]:first-child,
div[class*="st-key-pos_prod_card_"] > div[data-testid="stElementContainer"]:first-child > div[data-testid="stMarkdownContainer"] {
flex: 1 1 auto !important;
display: flex !important;
flex-direction: column !important;
}
div[class*="st-key-pos_prod_card_"] div[data-testid="stElementContainer"],
div[class*="st-key-pos_prod_card_"] div[data-testid="stMarkdownContainer"] {
margin: 0 !important;
padding: 0 !important;
width: 100% !important;
min-width: 0 !important;
}
.pos-prod-body {
display: flex;
flex-direction: column;
justify-content: space-between;
flex: 1 1 auto;
min-width: 0;
}
.pos-prod-top {
display: flex;
justify-content: space-between;
align-items: center;
gap: 0.22rem;
row-gap: 0.2rem;
margin-bottom: 0.4rem;
min-width: 0;
flex-wrap: wrap;
}
.pos-prod-top-left {
display: inline-flex;
align-items: center;
gap: 0.22rem;
min-width: 0;
flex-shrink: 0;
}
.pos-code {
font-size: 0.66rem;
font-weight: 700;
color: #5C6F5B;
background: #F4F7F3;
border-radius: 9999px;
padding: 0.1rem 0.38rem;
white-space: nowrap !important;
flex-shrink: 0 !important;
}
.pos-offer-badge {
background: #79B425;
color: #054204;
font-size: 0.66rem;
font-weight: 800;
padding: 0.1rem 0.4rem;
border-radius: 9999px;
white-space: nowrap !important;
flex-shrink: 0 !important;
}
.pos-stock-pill {
font-size: 0.66rem;
font-weight: 700;
padding: 0.1rem 0.4rem;
border-radius: 9999px;
white-space: nowrap !important;
flex-shrink: 0 !important;
}
.pos-img-wrap {
height: 86px;
display: flex;
align-items: center;
justify-content: center;
margin-bottom: 0.42rem;
flex-shrink: 0;
}
.pos-img-wrap img {
max-height: 82px;
max-width: 100%;
object-fit: contain;
}
.pos-prod-name {
font-size: 1.02rem !important;
font-weight: 700 !important;
color: #054204;
line-height: 1.25 !important;
height: 2.5em !important;
min-height: 2.5em !important;
max-height: 2.5em !important;
margin-bottom: 0.35rem;
overflow: hidden;
display: -webkit-box;
-webkit-line-clamp: 2;
-webkit-box-orient: vertical;
text-overflow: ellipsis;
}
.pos-prod-foot {
display: flex;
flex-direction: column;
align-items: flex-start;
gap: 0.24rem;
min-width: 0;
}
.pos-prod-price {
font-size: 1.1rem !important;
font-weight: 800 !important;
color: #1D6517;
white-space: nowrap;
}
.pos-prod-price-old {
font-size: 0.74rem;
color: #94A3B8;
text-decoration: line-through;
margin-left: 0.28rem;
white-space: nowrap;
}
.pos-prod-cat {
font-size: 0.7rem;
font-weight: 600;
color: #5C6F5B;
background: #F4F7F3;
border-radius: 6px;
padding: 0.1rem 0.42rem;
white-space: nowrap;
overflow: hidden;
text-overflow: ellipsis;
max-width: 100%;
}

/* Cajas informativas y badges */
.adm-efectivo-box {
background: #F1F8EC;
border: 1px solid #C5DEC0;
border-radius: 10px;
padding: 0.6rem 0.8rem;
color: #1D6517;
font-size: 0.85rem;
font-weight: 700;
margin: 0.3rem 0 0.55rem 0;
}
.adm-yape-box {
background: #E7EFE3;
border: 1px solid #C5DEC0;
border-radius: 10px;
padding: 0.6rem 0.8rem;
color: #054204;
font-size: 0.85rem;
font-weight: 700;
margin: 0.3rem 0 0.55rem 0;
}
.adm-badge-urg {
background: #FFF1F2;
color: #BE123C;
border: 1px solid #FECDD3;
font-size: 0.74rem;
font-weight: 800;
padding: 0.2rem 0.6rem;
border-radius: 9999px;
}
.adm-badge-fefo {
background: #FFFBEB;
color: #B45309;
border: 1px solid #FDE68A;
font-size: 0.74rem;
font-weight: 800;
padding: 0.2rem 0.6rem;
border-radius: 9999px;
}
.admin-pin-wrap input[type="password"] {
font-size: 1.6rem !important;
font-weight: 800 !important;
letter-spacing: 0.45rem !important;
text-align: center !important;
min-height: 54px !important;
}

/* Selector temporal, barra degradada y tarjetas del Dashboard */
div.st-key-dash_periodo_sel div[role="radiogroup"] {
background: #F1F5EF !important;
border: 1px solid #DCE5D8 !important;
border-radius: 12px !important;
padding: 0.25rem !important;
gap: 0.25rem !important;
display: inline-flex !important;
flex-wrap: nowrap !important;
}
div.st-key-dash_periodo_sel div[role="radiogroup"] > label {
position: relative !important;
background: transparent !important;
border: none !important;
border-radius: 9px !important;
padding: 0.36rem 0.82rem !important;
margin: 0 !important;
cursor: pointer !important;
white-space: nowrap !important;
transition: all 0.15s ease !important;
}
div.st-key-dash_periodo_sel div[role="radiogroup"] > label > div:first-child {
position: absolute !important;
width: 0 !important;
height: 0 !important;
opacity: 0 !important;
margin: 0 !important;
padding: 0 !important;
overflow: hidden !important;
pointer-events: none !important;
}
div.st-key-dash_periodo_sel div[role="radiogroup"] > label p {
font-size: 0.84rem !important;
font-weight: 600 !important;
color: #4B5E4A !important;
white-space: nowrap !important;
margin: 0 !important;
}
div.st-key-dash_periodo_sel div[role="radiogroup"] > label:hover {
background: rgba(29, 101, 23, 0.08) !important;
}
div.st-key-dash_periodo_sel div[role="radiogroup"] > label:has(input:checked) {
background: #1D6517 !important;
box-shadow: 0 2px 8px rgba(29, 101, 23, 0.25) !important;
}
div.st-key-dash_periodo_sel div[role="radiogroup"] > label:has(input:checked) p {
color: #FFFFFF !important;
font-weight: 800 !important;
}
.dash-alert-row {
padding: 0.22rem 0.45rem;
border-radius: 8px;
background: #F8FAF7;
border: 1px solid #EEF2EC;
margin-bottom: 0.18rem;
}
.dash-alert-row:last-child {
margin-bottom: 0;
}
.dash-alert-top {
display: flex;
justify-content: space-between;
align-items: center;
gap: 0.45rem;
margin-bottom: 0.14rem;
min-width: 0;
}
.dash-alert-name {
font-size: 0.8rem;
font-weight: 700;
color: #054204;
white-space: nowrap;
overflow: hidden;
text-overflow: ellipsis;
min-width: 0;
flex: 1 1 auto;
}
.dash-alert-val {
font-size: 0.76rem;
font-weight: 800;
white-space: nowrap;
flex-shrink: 0;
}
.dash-alert-track {
width: 100%;
height: 4px;
background: #E7EFE3;
border-radius: 999px;
overflow: hidden;
}
.dash-alert-fill {
height: 100%;
border-radius: 999px;
}
div.st-key-btn_dash_urg_toggle div.stButton > button,
div.st-key-btn_dash_fefo_toggle div.stButton > button {
min-height: 30px !important;
height: 30px !important;
padding: 0.15rem 0.75rem !important;
font-size: 0.78rem !important;
font-weight: 700 !important;
border-radius: 8px !important;
background: #F8FAF7 !important;
border: 1px solid #DCE5D8 !important;
color: #1D6517 !important;
margin-top: 0.28rem !important;
}
div.st-key-btn_dash_urg_toggle div.stButton > button:hover,
div.st-key-btn_dash_fefo_toggle div.stButton > button:hover {
background: #F1F8EC !important;
border-color: #1D6517 !important;
}
.dash-donut-wrap {
display: flex;
align-items: center;
gap: 1.15rem;
flex-wrap: wrap;
margin-top: 0.35rem;
}
.dash-liq-list {
flex: 1 1 210px;
display: flex;
flex-direction: column;
gap: 0.5rem;
min-width: 195px;
}
.dash-liq-item {
display: flex;
justify-content: space-between;
align-items: center;
border-radius: 9999px;
padding: 0.48rem 0.88rem;
font-size: 0.86rem;
font-weight: 700;
}
.dash-top-row {
display: flex;
justify-content: space-between;
align-items: center;
padding: 0.42rem 0;
border-bottom: 1px solid #EEF2EC;
font-size: 0.86rem;
gap: 0.5rem;
}

/* Barra superior móvil exclusiva de admin (oculta en >=768px) */
.adm-mobile-topbar,
div.st-key-adm_mobile_topbar_box,
div[data-testid="stElementContainer"]:has(.st-key-adm_mobile_topbar_box),
div[data-testid="stLayoutWrapper"]:has(> .st-key-adm_mobile_topbar_box) {
display: none !important;
}

/* Responsivo Tablet (768px - 1024px) */
@media (max-width: 1024px) {
.block-container, div[data-testid="stMainBlockContainer"] {
padding-top: 3.1rem !important;
padding-left: 0.9rem !important;
padding-right: 0.9rem !important;
max-width: 100% !important;
}
div.st-key-pos_catalogo_grid_box div[data-testid="stHorizontalBlock"]:has(.pos-grid-row-marker) {
display: flex !important;
flex-direction: row !important;
flex-wrap: wrap !important;
gap: 0.55rem !important;
align-items: stretch !important;
}
div.st-key-pos_catalogo_grid_box div[data-testid="stHorizontalBlock"]:has(.pos-grid-row-marker) > div[data-testid="stColumn"] {
flex: 0 0 calc(50% - 0.275rem) !important;
width: calc(50% - 0.275rem) !important;
max-width: calc(50% - 0.275rem) !important;
min-width: 0 !important;
}
div.st-key-pos_catalogo_grid_box div[data-testid="stHorizontalBlock"]:has(.pos-grid-row-marker) > div[data-testid="stColumn"]:not(:has([class*="st-key-pos_prod_card_"])) {
display: none !important;
}
div[data-testid="stVegaLiteChart"], div.stVegaLiteChart {
max-width: 100% !important;
overflow-x: auto !important;
}
}
@media (min-width: 768px) and (max-width: 1024px) {
div.st-key-pos_quick_outer_box div[data-testid="stHorizontalBlock"]:has(.pos-quick-row-marker) {
display: flex !important;
flex-direction: row !important;
flex-wrap: wrap !important;
gap: 0.45rem !important;
}
div.st-key-pos_quick_outer_box div[data-testid="stHorizontalBlock"]:has(.pos-quick-row-marker) > div[data-testid="stColumn"] {
flex: 0 0 calc(33.33% - 0.35rem) !important;
width: calc(33.33% - 0.35rem) !important;
max-width: calc(33.33% - 0.35rem) !important;
min-width: 0 !important;
}
.dash-kpi-val {
font-size: clamp(1.75rem, 2.5vw, 2.25rem) !important;
}
}

/* Responsivo Celular (<=767px): 100% ancho, 2 cols catálogo, scroll horizontal rápidos, carrito lateral izquierdo, botones cart y >=44px */
@media (max-width: 767px) {
html, body, .stApp, div[data-testid="stAppViewContainer"],
section.main, section[data-testid="stMain"],
.main .block-container, .block-container, div[data-testid="stMainBlockContainer"] {
width: 100% !important;
max-width: 100% !important;
margin-left: 0 !important;
margin-right: 0 !important;
overflow-x: hidden !important;
box-sizing: border-box !important;
}
.block-container, div[data-testid="stMainBlockContainer"] {
padding-top: 2.85rem !important;
padding-left: 0.65rem !important;
padding-right: 0.65rem !important;
}
section[data-testid="stMain"] div[data-testid="stVerticalBlock"],
section[data-testid="stMain"] div[data-testid="stElementContainer"],
section[data-testid="stMain"] div[data-testid="stLayoutWrapper"],
section[data-testid="stMain"] div[data-testid="stMarkdownContainer"],
div[data-testid="stVerticalBlockBorderWrapper"],
div.st-key-pos_quick_outer_box {
width: 100% !important;
max-width: 100% !important;
min-width: 0 !important;
box-sizing: border-box !important;
}
header[data-testid="stHeader"],
header[data-testid="stHeader"] div[data-testid="stToolbar"] {
display: flex !important;
visibility: visible !important;
pointer-events: none !important;
}
div[data-testid="collapsedControl"],
div[data-testid="stSidebarCollapsedControl"],
button[data-testid="stExpandSidebarButton"],
div[data-testid="stSidebarCollapseButton"],
button[data-testid="stSidebarCollapseButton"],
[data-testid="stSidebar"],
section[data-testid="stSidebar"] {
visibility: visible !important;
opacity: 1 !important;
}
header[data-testid="stHeader"] button,
div[data-testid="collapsedControl"] button,
div[data-testid="stSidebarCollapsedControl"] button,
button[data-testid="stExpandSidebarButton"] {
display: inline-flex !important;
align-items: center !important;
justify-content: center !important;
visibility: visible !important;
opacity: 1 !important;
pointer-events: auto !important;
background: #FFFFFF !important;
border: 1px solid #DCE5D8 !important;
border-radius: 8px !important;
color: #054204 !important;
min-width: 36px !important;
min-height: 36px !important;
}
section[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"],
section[data-testid="stSidebar"] button[data-testid="stBaseButton-headerNoPadding"] {
display: inline-flex !important;
visibility: visible !important;
opacity: 1 !important;
pointer-events: auto !important;
color: #F8FAF7 !important;
}
[data-testid="stHorizontalBlock"] {
flex-direction: column !important;
width: 100% !important;
max-width: 100% !important;
min-width: 0 !important;
gap: 0.65rem !important;
box-sizing: border-box !important;
}
[data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
width: 100% !important;
flex: 0 0 auto !important;
height: auto !important;
max-width: 100% !important;
min-width: 0 !important;
box-sizing: border-box !important;
}
div[data-testid="stHorizontalBlock"]:has(.admin-pin-wrap) > div[data-testid="stColumn"]:not(:has(.admin-pin-wrap)) {
display: none !important;
}
div[data-testid="stElementContainer"]:has(.st-key-adm_mobile_topbar_box),
div[data-testid="stLayoutWrapper"]:has(> .st-key-adm_mobile_topbar_box) {
display: block !important;
width: 100% !important;
max-width: 100% !important;
min-width: 0 !important;
box-sizing: border-box !important;
}
div.st-key-adm_mobile_topbar_box {
display: flex !important;
flex-direction: column !important;
background: #054204 !important;
color: #FFFFFF !important;
border-radius: 12px !important;
padding: 0.52rem 0.72rem !important;
margin-bottom: 0.55rem !important;
width: 100% !important;
max-width: 100% !important;
min-width: 0 !important;
box-sizing: border-box !important;
}
div.st-key-adm_mobile_topbar_box div[data-testid="stHorizontalBlock"] {
display: flex !important;
flex-direction: row !important;
flex-wrap: nowrap !important;
align-items: center !important;
justify-content: space-between !important;
gap: 0.5rem !important;
width: 100% !important;
max-width: 100% !important;
min-width: 0 !important;
box-sizing: border-box !important;
}
div.st-key-adm_mobile_topbar_box div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]:nth-child(1) {
flex: 1 1 auto !important;
width: auto !important;
max-width: none !important;
min-width: 0 !important;
}
div.st-key-adm_mobile_topbar_box div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]:nth-child(2) {
flex: 0 0 auto !important;
width: auto !important;
max-width: none !important;
min-width: 82px !important;
}
div.st-key-adm_mobile_topbar_box div[data-testid="stElementContainer"],
div.st-key-adm_mobile_topbar_box div[data-testid="stMarkdownContainer"] {
margin: 0 !important;
padding: 0 !important;
min-width: 0 !important;
}
div.st-key-btn_adm_mobile_cart,
div.st-key-btn_adm_mobile_cart div.stButton {
width: auto !important;
min-width: 0 !important;
margin: 0 !important;
}
div.st-key-btn_adm_mobile_cart button {
background: rgba(255, 255, 255, 0.14) !important;
border: 1px solid rgba(255, 255, 255, 0.28) !important;
color: #FFFFFF !important;
font-size: 0.82rem !important;
font-weight: 700 !important;
padding: 0 0.72rem !important;
min-height: 36px !important;
height: 36px !important;
border-radius: 9999px !important;
white-space: nowrap !important;
width: auto !important;
min-width: 78px !important;
display: inline-flex !important;
align-items: center !important;
justify-content: center !important;
box-shadow: none !important;
}
div.st-key-btn_adm_mobile_cart button:hover,
div.st-key-btn_adm_mobile_cart button:active {
background: rgba(121, 180, 37, 0.28) !important;
border-color: #79B425 !important;
color: #FFFFFF !important;
}
div.st-key-btn_adm_mobile_cart button *,
div.st-key-btn_adm_mobile_cart button p {
color: #FFFFFF !important;
font-size: 0.82rem !important;
font-weight: 700 !important;
margin: 0 !important;
white-space: nowrap !important;
width: auto !important;
}
.adm-mobile-brand {
display: flex !important;
align-items: center !important;
gap: 0.5rem !important;
min-width: 0 !important;
flex: 1 1 auto !important;
}
.adm-mobile-icon {
font-size: 1.25rem !important;
line-height: 1 !important;
flex-shrink: 0 !important;
}
.adm-mobile-title {
font-family: 'Outfit', sans-serif !important;
font-size: 0.94rem !important;
font-weight: 800 !important;
color: #FFFFFF !important;
line-height: 1.15 !important;
white-space: nowrap !important;
overflow: hidden !important;
text-overflow: ellipsis !important;
}
.adm-mobile-status {
font-size: 0.72rem !important;
font-weight: 700 !important;
color: #79B425 !important;
line-height: 1.15 !important;
}
.adm-header-title {
gap: 0.45rem !important;
width: 100% !important;
max-width: 100% !important;
min-width: 0 !important;
box-sizing: border-box !important;
}
.adm-header-title h2 {
font-size: 1.32rem !important;
max-width: 100% !important;
overflow-wrap: break-word !important;
}
div.st-key-adm_top_actions_box,
div.st-key-adm_top_actions_box div[data-testid="stHorizontalBlock"] {
display: flex !important;
flex-direction: row !important;
flex-wrap: nowrap !important;
gap: 0.45rem !important;
width: 100% !important;
max-width: 100% !important;
min-width: 0 !important;
box-sizing: border-box !important;
}
div.st-key-adm_top_actions_box div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"] {
flex: 1 1 0% !important;
width: auto !important;
min-width: 0 !important;
max-width: 50% !important;
box-sizing: border-box !important;
}
div.st-key-btn_top_actualizar_pedidos,
div.st-key-btn_top_nueva_venta,
div.st-key-btn_top_carga_masiva,
div.st-key-btn_top_actualizar_pedidos div.stButton,
div.st-key-btn_top_nueva_venta div.stButton,
div.st-key-btn_top_carga_masiva div.stButton,
div.st-key-btn_top_actualizar_pedidos button,
div.st-key-btn_top_nueva_venta button,
div.st-key-btn_top_carga_masiva button {
width: 100% !important;
max-width: 100% !important;
min-width: 0 !important;
box-sizing: border-box !important;
}
div.st-key-btn_top_actualizar_pedidos button,
div.st-key-btn_top_nueva_venta button,
div.st-key-btn_top_carga_masiva button {
padding: 0 0.45rem !important;
font-size: 0.84rem !important;
overflow: hidden !important;
}
div.st-key-btn_top_actualizar_pedidos button p,
div.st-key-btn_top_nueva_venta button p,
div.st-key-btn_top_carga_masiva button p {
overflow: hidden !important;
text-overflow: ellipsis !important;
white-space: nowrap !important;
max-width: 100% !important;
}
div.st-key-pos_busqueda_txt,
div.st-key-pos_busqueda_txt > div,
div.st-key-pos_busqueda_txt div[data-testid="stTextInput"],
div.st-key-pos_busqueda_txt div[data-baseweb="input"],
div.st-key-pos_busqueda_txt div[data-baseweb="input"] > div,
div.st-key-pos_busqueda_txt div[data-baseweb="base-input"],
div.st-key-pos_busqueda_txt input {
width: 100% !important;
max-width: 100% !important;
min-width: 0 !important;
box-sizing: border-box !important;
}
div.st-key-pos_busqueda_txt input {
font-size: 0.85rem !important;
}
div.st-key-pos_quick_outer_box div[data-testid="stHorizontalBlock"]:has(.st-key-btn_ocultar_rapidos_pos),
div.st-key-pos_cart_outer_box div[data-testid="stHorizontalBlock"]:has(.st-key-btn_pos_limpiar) {
display: flex !important;
flex-direction: row !important;
flex-wrap: nowrap !important;
align-items: center !important;
gap: 0.35rem !important;
width: 100% !important;
max-width: 100% !important;
min-width: 0 !important;
box-sizing: border-box !important;
}
div.st-key-pos_quick_outer_box div[data-testid="stHorizontalBlock"]:has(.st-key-btn_ocultar_rapidos_pos) > div[data-testid="stColumn"]:nth-child(1),
div.st-key-pos_cart_outer_box div[data-testid="stHorizontalBlock"]:has(.st-key-btn_pos_limpiar) > div[data-testid="stColumn"]:nth-child(1) {
flex: 1 1 auto !important;
width: auto !important;
max-width: none !important;
min-width: 0 !important;
}
div.st-key-pos_quick_outer_box div[data-testid="stHorizontalBlock"]:has(.st-key-btn_ocultar_rapidos_pos) > div[data-testid="stColumn"]:nth-child(2) {
flex: 0 0 38px !important;
width: 38px !important;
max-width: 38px !important;
min-width: 38px !important;
}
div.st-key-pos_cart_outer_box div[data-testid="stHorizontalBlock"]:has(.st-key-btn_pos_limpiar) > div[data-testid="stColumn"]:nth-child(2) {
flex: 0 0 auto !important;
width: auto !important;
max-width: none !important;
min-width: 68px !important;
}
div.st-key-pos_cart_outer_box div[data-testid="stHorizontalBlock"]:has(.st-key-btn_pos_limpiar) > div[data-testid="stColumn"]:nth-child(3) {
flex: 0 0 38px !important;
width: 38px !important;
max-width: 38px !important;
min-width: 38px !important;
}
div.st-key-btn_pos_limpiar div.stButton > button {
min-height: 36px !important;
height: 36px !important;
padding: 0 0.62rem !important;
font-size: 0.8rem !important;
}
section[data-testid="stMain"] div.st-key-btn_pos_cerrar_carrito_movil,
section[data-testid="stMain"] div.st-key-btn_pos_cerrar_carrito_movil div.stButton {
width: 38px !important;
min-width: 38px !important;
max-width: 38px !important;
margin: 0 !important;
}
section[data-testid="stMain"] div.st-key-btn_pos_cerrar_carrito_movil button {
min-height: 36px !important;
height: 36px !important;
width: 38px !important;
min-width: 38px !important;
max-width: 38px !important;
padding: 0 !important;
border-radius: 8px !important;
background-color: #F8FAF7 !important;
border: 1px solid #DCE5D8 !important;
color: #054204 !important;
font-weight: 800 !important;
font-size: 0.95rem !important;
display: inline-flex !important;
align-items: center !important;
justify-content: center !important;
}
section[data-testid="stMain"] div.st-key-btn_pos_cerrar_carrito_movil button *,
section[data-testid="stMain"] div.st-key-btn_pos_cerrar_carrito_movil button p {
color: #054204 !important;
-webkit-text-fill-color: #054204 !important;
margin: 0 !important;
padding: 0 !important;
width: auto !important;
}
section[data-testid="stMain"] div[data-testid="stElementContainer"]:has(.pos-cart-backdrop),
section[data-testid="stMain"] div[data-testid="stLayoutWrapper"]:has(.pos-cart-backdrop) {
height: 0 !important;
min-height: 0 !important;
margin: 0 !important;
padding: 0 !important;
overflow: visible !important;
}
.pos-cart-backdrop {
display: block !important;
position: fixed !important;
inset: 0 !important;
background: rgba(15, 23, 42, 0.38) !important;
z-index: 998 !important;
}
section[data-testid="stMain"] div.st-key-pos_cart_outer_box:has(.pos-cart-drawer-closed),
section[data-testid="stMain"] div[data-testid="stLayoutWrapper"]:has(> div.st-key-pos_cart_outer_box:has(.pos-cart-drawer-closed)),
section[data-testid="stMain"] div[data-testid="stElementContainer"]:has(> div.st-key-pos_cart_outer_box:has(.pos-cart-drawer-closed)) {
display: none !important;
}
section[data-testid="stMain"] div[data-testid="stLayoutWrapper"]:has(> div.st-key-pos_cart_outer_box:has(.pos-cart-drawer-open)),
section[data-testid="stMain"] div[data-testid="stElementContainer"]:has(> div.st-key-pos_cart_outer_box:has(.pos-cart-drawer-open)) {
height: 0 !important;
min-height: 0 !important;
margin: 0 !important;
padding: 0 !important;
overflow: visible !important;
}
section[data-testid="stMain"] div.st-key-pos_cart_outer_box:has(.pos-cart-drawer-open) {
position: fixed !important;
top: 0 !important;
right: 0 !important;
left: auto !important;
bottom: 0 !important;
height: 100vh !important;
max-height: 100vh !important;
width: min(86vw, 340px) !important;
max-width: 86vw !important;
min-width: 0 !important;
z-index: 999 !important;
overflow-y: auto !important;
overflow-x: hidden !important;
background: #FFFFFF !important;
box-shadow: none !important;
border: none !important;
border-left: 1px solid #DCE5D8 !important;
border-radius: 14px 0 0 14px !important;
padding: 1.1rem 0.9rem 1.25rem 0.9rem !important;
box-sizing: border-box !important;
}
div.st-key-pos_quick_outer_box,
div.st-key-pos_quick_outer_box div[data-testid="stLayoutWrapper"]:has(.pos-quick-row-marker),
div.st-key-pos_quick_outer_box div[data-testid="stElementContainer"]:has(.pos-quick-row-marker) {
width: 100% !important;
max-width: 100% !important;
min-width: 0 !important;
overflow: hidden !important;
box-sizing: border-box !important;
}
div.st-key-pos_quick_outer_box div[data-testid="stHorizontalBlock"]:has(.pos-quick-row-marker) {
display: flex !important;
flex-direction: row !important;
flex-wrap: nowrap !important;
overflow-x: auto !important;
overflow-y: hidden !important;
-webkit-overflow-scrolling: touch !important;
scroll-snap-type: x proximity !important;
gap: 0.48rem !important;
padding-bottom: 0.35rem !important;
width: 100% !important;
max-width: 100% !important;
min-width: 0 !important;
box-sizing: border-box !important;
}
div.st-key-pos_quick_outer_box div[data-testid="stHorizontalBlock"]:has(.pos-quick-row-marker) > div[data-testid="stColumn"] {
flex: 0 0 132px !important;
width: 132px !important;
min-width: 132px !important;
max-width: 132px !important;
scroll-snap-align: start !important;
box-sizing: border-box !important;
}
div[class*="st-key-pos_quick_wrap_"] {
width: 100% !important;
max-width: 100% !important;
min-width: 0 !important;
overflow: hidden !important;
box-sizing: border-box !important;
}
.pos-quick-name {
white-space: nowrap !important;
overflow: hidden !important;
text-overflow: ellipsis !important;
word-break: normal !important;
overflow-wrap: normal !important;
max-width: 100% !important;
}
div.st-key-pos_catalogo_grid_box div[data-testid="stHorizontalBlock"]:has(.pos-grid-row-marker) {
display: flex !important;
flex-direction: row !important;
flex-wrap: wrap !important;
gap: 0.55rem !important;
align-items: stretch !important;
width: 100% !important;
max-width: 100% !important;
box-sizing: border-box !important;
}
div.st-key-pos_catalogo_grid_box div[data-testid="stHorizontalBlock"]:has(.pos-grid-row-marker) > div[data-testid="stColumn"] {
flex: 0 0 calc(50% - 0.275rem) !important;
width: calc(50% - 0.275rem) !important;
max-width: calc(50% - 0.275rem) !important;
min-width: 0 !important;
box-sizing: border-box !important;
}
div.st-key-pos_catalogo_grid_box div[data-testid="stHorizontalBlock"]:has(.pos-grid-row-marker) > div[data-testid="stColumn"]:not(:has([class*="st-key-pos_prod_card_"])) {
display: none !important;
}
div[class*="st-key-pos_cart_row_"] div[data-testid="stHorizontalBlock"] {
display: flex !important;
flex-direction: row !important;
flex-wrap: nowrap !important;
gap: 0.25rem !important;
align-items: center !important;
width: 100% !important;
max-width: 100% !important;
}
div[class*="st-key-pos_cart_row_"] div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]:nth-child(1),
div[class*="st-key-pos_cart_row_"] div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]:nth-child(3) {
flex: 0 0 38px !important;
width: 38px !important;
min-width: 38px !important;
max-width: 38px !important;
}
div[class*="st-key-pos_cart_row_"] div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]:nth-child(2) {
flex: 0 0 30px !important;
width: 30px !important;
min-width: 30px !important;
max-width: 30px !important;
}
div[class*="st-key-pos_cart_row_"] div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]:nth-child(4) {
flex: 0 0 38px !important;
width: 38px !important;
min-width: 38px !important;
max-width: 38px !important;
margin-left: auto !important;
}
section[data-testid="stMain"] div[class*="st-key-pos_cart_dec_"],
section[data-testid="stMain"] div[class*="st-key-pos_cart_inc_"],
section[data-testid="stMain"] div[class*="st-key-pos_cart_dec_"] div.stButton,
section[data-testid="stMain"] div[class*="st-key-pos_cart_inc_"] div.stButton {
width: 38px !important;
min-width: 36px !important;
max-width: 38px !important;
margin: 0 !important;
padding: 0 !important;
display: inline-flex !important;
align-items: center !important;
justify-content: center !important;
}
section[data-testid="stMain"] div[class*="st-key-pos_cart_dec_"] button,
section[data-testid="stMain"] div[class*="st-key-pos_cart_dec_"] div.stButton > button,
section[data-testid="stMain"] div[class*="st-key-pos_cart_dec_"] div.stButton > button[kind="secondary"],
section[data-testid="stMain"] div[class*="st-key-pos_cart_dec_"] div.stButton > button[data-testid="stBaseButton-secondary"],
section[data-testid="stMain"] div[class*="st-key-pos_cart_inc_"] button,
section[data-testid="stMain"] div[class*="st-key-pos_cart_inc_"] div.stButton > button,
section[data-testid="stMain"] div[class*="st-key-pos_cart_inc_"] div.stButton > button[kind="secondary"],
section[data-testid="stMain"] div[class*="st-key-pos_cart_inc_"] div.stButton > button[data-testid="stBaseButton-secondary"] {
color: #1D6517 !important;
background-color: #F1F8EC !important;
border: 1px solid #8BBF58 !important;
width: 38px !important;
min-width: 36px !important;
max-width: 38px !important;
height: 36px !important;
min-height: 36px !important;
max-height: 36px !important;
padding: 0 !important;
border-radius: 8px !important;
display: inline-flex !important;
align-items: center !important;
justify-content: center !important;
overflow: visible !important;
opacity: 1 !important;
visibility: visible !important;
}
section[data-testid="stMain"] div[class*="st-key-pos_cart_dec_"] button *,
section[data-testid="stMain"] div[class*="st-key-pos_cart_dec_"] button p,
section[data-testid="stMain"] div[class*="st-key-pos_cart_dec_"] button div,
section[data-testid="stMain"] div[class*="st-key-pos_cart_dec_"] button span,
section[data-testid="stMain"] div[class*="st-key-pos_cart_dec_"] div[data-testid="stMarkdownContainer"],
section[data-testid="stMain"] div[class*="st-key-pos_cart_inc_"] button *,
section[data-testid="stMain"] div[class*="st-key-pos_cart_inc_"] button p,
section[data-testid="stMain"] div[class*="st-key-pos_cart_inc_"] button div,
section[data-testid="stMain"] div[class*="st-key-pos_cart_inc_"] button span,
section[data-testid="stMain"] div[class*="st-key-pos_cart_inc_"] div[data-testid="stMarkdownContainer"] {
color: #1D6517 !important;
-webkit-text-fill-color: #1D6517 !important;
fill: #1D6517 !important;
background-color: transparent !important;
border: none !important;
font-size: 1.08rem !important;
font-weight: 800 !important;
line-height: 1 !important;
margin: 0 !important;
padding: 0 !important;
width: auto !important;
min-width: 0 !important;
height: auto !important;
display: inline-flex !important;
align-items: center !important;
justify-content: center !important;
overflow: visible !important;
opacity: 1 !important;
visibility: visible !important;
}
div.st-key-pos_metodo_pago div[role="radiogroup"] > label,
div[class*="st-key-web_met_entrega_"] div[role="radiogroup"] > label,
div.st-key-abono_metodo_turno div[role="radiogroup"] > label {
min-height: 44px !important;
padding: 0.35rem 0.25rem !important;
}
div.st-key-btn_pos_cobrar button,
div.st-key-btn_pos_deshacer button,
div.st-key-btn_abono_submit button {
min-height: 44px !important;
}
div[class*="st-key-btn_pos_add_"],
div[class*="st-key-btn_pos_add_"] div.stButton {
flex: 0 0 auto !important;
height: auto !important;
min-height: 0 !important;
margin: 0 !important;
}
div[class*="st-key-btn_pos_add_"] button {
min-height: 34px !important;
height: 34px !important;
max-height: 34px !important;
padding: 0.25rem 0.75rem !important;
font-size: 0.88rem !important;
line-height: 1.1 !important;
border-radius: 9px !important;
display: inline-flex !important;
align-items: center !important;
justify-content: center !important;
}
div[class*="st-key-btn_pos_add_"] button p {
font-size: 0.88rem !important;
line-height: 1.1 !important;
margin: 0 !important;
}
div[class*="st-key-pos_prod_card_"] {
padding: 0.52rem !important;
min-height: 224px !important;
}
.pos-img-wrap {
height: 68px !important;
margin-bottom: 0.32rem !important;
}
.pos-img-wrap img {
max-height: 64px !important;
}
.pos-prod-name {
font-size: 0.88rem !important;
line-height: 1.24 !important;
height: 2.48em !important;
min-height: 2.48em !important;
max-height: 2.48em !important;
}
.pos-prod-price {
font-size: 1.04rem !important;
}
.pos-code, .pos-offer-badge, .pos-stock-pill {
font-size: 0.64rem !important;
padding: 0.1rem 0.36rem !important;
}
.dash-kpi-val {
font-size: clamp(1.65rem, 6.2vw, 2.2rem) !important;
}
.dash-liq-list {
min-width: 0 !important;
width: 100% !important;
}
div.st-key-dash_periodo_sel div[role="radiogroup"] {
display: flex !important;
flex-wrap: wrap !important;
width: 100% !important;
max-width: 100% !important;
box-sizing: border-box !important;
}
div[data-testid="stVegaLiteChart"], div.stVegaLiteChart, div[data-testid="stArrowVegaLiteChart"],
div[data-testid="stDataFrame"], div[data-testid="stTable"] {
width: 100% !important;
max-width: 100% !important;
overflow-x: auto !important;
box-sizing: border-box !important;
}
}

/* Bloque CSS final: corrección desbordamiento _render_vista_pos() y Productos Más Comprados en celular (<=767px) */
@media (max-width: 767px) {
div[data-testid="stHorizontalBlock"]:has(> div[data-testid="stColumn"] .st-key-pos_cart_outer_box),
div[data-testid="stHorizontalBlock"]:has(> div[data-testid="stColumn"] .st-key-pos_cart_outer_box) > div[data-testid="stColumn"],
div[data-testid="stHorizontalBlock"]:has(> div[data-testid="stColumn"] .st-key-pos_cart_outer_box) > div[data-testid="stColumn"] > div[data-testid="stVerticalBlock"],
div[data-testid="stHorizontalBlock"]:has(> div[data-testid="stColumn"] .st-key-pos_cart_outer_box) div[data-testid="stElementContainer"],
div[data-testid="stHorizontalBlock"]:has(> div[data-testid="stColumn"] .st-key-pos_cart_outer_box) div[data-testid="stLayoutWrapper"],
div.st-key-pos_busqueda_txt,
div.st-key-pos_quick_outer_box,
div.st-key-pos_quick_outer_box > div[data-testid="stVerticalBlock"],
div.st-key-pos_catalogo_grid_box,
div.st-key-pos_catalogo_grid_box > div[data-testid="stVerticalBlock"],
div.st-key-pos_web_orders_box {
max-width: 100% !important;
min-width: 0 !important;
box-sizing: border-box !important;
}
div.st-key-pos_quick_outer_box {
width: 100% !important;
max-width: 100% !important;
min-width: 0 !important;
box-sizing: border-box !important;
overflow-x: clip !important;
}
div.st-key-pos_quick_outer_box div[data-testid="stLayoutWrapper"]:has(.pos-quick-row-marker),
div.st-key-pos_quick_outer_box div[data-testid="stElementContainer"]:has(.pos-quick-row-marker) {
width: 100% !important;
max-width: 100% !important;
min-width: 0 !important;
box-sizing: border-box !important;
overflow-x: auto !important;
overflow-y: hidden !important;
}
div.st-key-pos_quick_outer_box div[data-testid="stHorizontalBlock"]:has(.pos-quick-row-marker) {
display: flex !important;
flex-direction: row !important;
flex-wrap: nowrap !important;
overflow-x: auto !important;
overflow-y: hidden !important;
-webkit-overflow-scrolling: touch !important;
scroll-snap-type: x proximity !important;
gap: 0.45rem !important;
padding-bottom: 0.4rem !important;
width: 100% !important;
max-width: 100% !important;
min-width: 0 !important;
box-sizing: border-box !important;
}
div.st-key-pos_quick_outer_box div[data-testid="stHorizontalBlock"]:has(.pos-quick-row-marker) > div[data-testid="stColumn"] {
flex: 0 0 calc((100% - 0.9rem) / 3) !important;
width: calc((100% - 0.9rem) / 3) !important;
min-width: 98px !important;
max-width: 132px !important;
scroll-snap-align: start !important;
box-sizing: border-box !important;
}
div[class*="st-key-pos_quick_wrap_"] {
width: 100% !important;
max-width: 100% !important;
min-width: 0 !important;
box-sizing: border-box !important;
overflow: hidden !important;
}
}
</style>""",
        unsafe_allow_html=True,
    )

    # -----------------------------------------------------------------
    # LOGIN PRIVADO (PIN DE 4 DÍGITOS)
    # -----------------------------------------------------------------
    if not st.session_state.autenticado:
        st.markdown("<div style='height: 2rem;'></div>", unsafe_allow_html=True)
        _, col_login, _ = st.columns([1, 1.25, 1])
        with col_login:
            st.markdown(
                '<div style="background:#FFFFFF; border:1px solid #DCE5D8; border-radius:16px; padding:1.5rem; margin-bottom:1rem; box-shadow:0 6px 20px rgba(5,66,4,0.06); text-align:center;">'
                '<div style="font-family:\'Outfit\',sans-serif; font-weight:800; font-size:1.4rem; color:#054204; margin-bottom:0.3rem;">🔐 Panel de Control — Minimarket Marthita</div>'
                '<div style="font-size:0.95rem; color:#4B5E4A;">Ingresa tu PIN secreto de 4 dígitos para ingresar al panel de administración</div>'
                '</div>',
                unsafe_allow_html=True,
            )
            st.markdown('<div class="admin-pin-wrap">', unsafe_allow_html=True)
            with st.form("form_login_admin"):
                pin_input = st.text_input(
                    "Ingresa tu PIN de 4 dígitos",
                    type="password",
                    max_chars=4,
                    placeholder="••••",
                )
                btn_login = st.form_submit_button("🔓 Ingresar al Panel", type="primary", use_container_width=True)
                if btn_login:
                    if negocio.autenticar_duena("admin", pin_input.strip()):
                        st.session_state.autenticado = True
                        st.rerun()
                    else:
                        st.error("PIN incorrecto. Verifica los 4 dígitos e intenta de nuevo.")
            st.markdown("</div>", unsafe_allow_html=True)
        return

    # -----------------------------------------------------------------
    # ESTADO DE SESIÓN Y CARGA DE DATOS BASE
    # -----------------------------------------------------------------
    st.session_state.setdefault("ver_rapidos_pos", True)
    st.session_state.setdefault("ver_carrito_pos_movil", False)
    st.session_state.setdefault("carrito_pos", [])
    st.session_state.setdefault("abono_metodo_turno", "Efectivo")
    st.session_state.setdefault("admin_vista_radio", "pos")
    st.session_state.setdefault("abrir_excel_inv", False)

    if "_admin_vista_pendiente" in st.session_state:
        st.session_state.admin_vista_radio = st.session_state.pop("_admin_vista_pendiente")

    resumen = negocio.obtener_resumen_duena()
    df_pedidos = negocio.obtener_pedidos()
    pedidos_recs = df_pedidos.to_dict(orient="records") if not df_pedidos.empty else []
    pedidos_reservados = [p for p in pedidos_recs if str(p.get("estado", "")).strip() == "Reservado"]
    pedidos_anteriores = [p for p in pedidos_recs if str(p.get("estado", "")).strip() != "Reservado"]
    cnt_pedidos_web = len(pedidos_reservados)

    df_acabarse_base = resumen.get("lista_por_acabarse")
    lista_acabarse_base = (
        df_acabarse_base.to_dict(orient="records")
        if (df_acabarse_base is not None and not df_acabarse_base.empty)
        else []
    )
    cnt_inv_urgente = len(lista_acabarse_base)

    # -----------------------------------------------------------------
    # BARRA LATERAL VERDE BOSQUE (st.sidebar)
    # -----------------------------------------------------------------
    with st.sidebar:
        st.markdown(
            '<div style="padding:0.2rem 0.25rem 0.65rem 0.25rem;">'
            '<div style="font-family:\'Outfit\',sans-serif; font-size:1.12rem; font-weight:800; color:#F8FAF7; letter-spacing:-0.2px; line-height:1.15;">🏪 MINIMARKET MARTHITA</div>'
            '<div style="font-size:0.8rem; font-weight:700; color:#79B425; margin-top:0.28rem;">● Tienda activa</div>'
            '</div>',
            unsafe_allow_html=True,
        )
        st.markdown("---")
        st.markdown(
            "<div style='font-size:0.72rem; font-weight:800; color:rgba(248,250,247,0.65); letter-spacing:0.8px; margin-bottom:0.35rem;'>MENÚ PRINCIPAL</div>",
            unsafe_allow_html=True,
        )

        etiquetas_vista = {
            "pos": f"🛒 Punto de Venta ({cnt_pedidos_web})",
            "dashboard": "📊 Dashboard",
            "inventario": f"📦 Inventario ({cnt_inv_urgente})",
            "fiados": "💳 Gestión y Fiados",
        }
        vista_activa = st.radio(
            "Navegación",
            ["pos", "dashboard", "inventario", "fiados"],
            format_func=lambda k: etiquetas_vista[k],
            key="admin_vista_radio",
            label_visibility="collapsed",
        )

        st.markdown("---")
        st.markdown(
            f'<div style="background:rgba(255,255,255,0.06); border:1px solid rgba(255,255,255,0.12); border-radius:12px; padding:0.75rem; margin-bottom:0.75rem;">'
            f'<div style="font-size:0.9rem; font-weight:800; color:#F8FAF7;">👩 Marthita (Dueña)</div>'
            f'<div style="font-size:0.78rem; color:rgba(248,250,247,0.75); margin-top:0.2rem;">{html.escape(DIRECCION_OFICIAL)}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )
        if st.button("🚪 Salir", key="btn_sidebar_salir", use_container_width=True):
            st.session_state.autenticado = False
            st.rerun()

    # -----------------------------------------------------------------
    # ENCABEZADO SUPERIOR DEL ÁREA PRINCIPAL
    # -----------------------------------------------------------------
    meta_vistas = {
        "pos": (
            "🛒 Punto de Venta (POS)",
            f"{DIRECCION_OFICIAL} • Cobro rápido en mostrador y pedidos web",
        ),
        "dashboard": (
            "📊 Dashboard del Negocio",
            "Indicadores financieros, ingresos cobrados y rotación por horario",
        ),
        "inventario": (
            "📦 Inventario y Mercadería",
            "Reposición por cajas, control de precios, catálogo Excel y auditoría",
        ),
        "fiados": (
            "💳 Gestión y Fiados",
            "Cuentas por cobrar, abonos, clientes, boletas, mermas y simulador",
        ),
    }
    tit_vista, sub_vista = meta_vistas[vista_activa]
    vendido_hoy_val = float(resumen.get("vendido_hoy_total", 0.0) or 0.0)
    total_items_pos_top = sum(int(it.get("cantidad", 1)) for it in st.session_state.carrito_pos)

    with st.container(key="adm_mobile_topbar_box"):
        mt_izq, mt_der = st.columns([3.0, 1.15], gap="small", vertical_alignment="center")
        with mt_izq:
            st.markdown(
                '<div class="adm-mobile-brand">'
                '<span class="adm-mobile-icon" aria-hidden="true">🏪</span>'
                '<div>'
                '<div class="adm-mobile-title">MINIMARKET MARTHITA</div>'
                '<div class="adm-mobile-status">● Tienda activa</div>'
                '</div>'
                '</div>',
                unsafe_allow_html=True,
            )
        with mt_der:
            def _cb_adm_mobile_cart(vista_actual: str):
                if vista_actual != "pos":
                    st.session_state._admin_vista_pendiente = "pos"
                    st.session_state.ver_carrito_pos_movil = True
                else:
                    st.session_state.ver_carrito_pos_movil = not st.session_state.ver_carrito_pos_movil

            st.button(
                f"🛒 ({total_items_pos_top})",
                key="btn_adm_mobile_cart",
                use_container_width=True,
                help="Abrir o cerrar carrito de venta",
                on_click=_cb_adm_mobile_cart,
                args=(vista_activa,),
            )

    c_top_izq, c_top_der = st.columns([2.15, 1.85], vertical_alignment="center")
    with c_top_izq:
        st.markdown(
            f'<div class="adm-header-title">'
            f'<h2>{html.escape(tit_vista)}</h2>'
            f'<span class="adm-caja-pill">Vendido hoy: S/ {vendido_hoy_val:,.2f}</span>'
            f'</div>'
            f'<div class="adm-header-sub">{html.escape(sub_vista)}</div>',
            unsafe_allow_html=True,
        )
    with c_top_der:
        with st.container(key="adm_top_actions_box"):
            b_top0, b_top1, b_top2 = st.columns([1.25, 1, 1], gap="small")
            with b_top0:
                st.button(
                    "🔄 Actualizar pedidos",
                    type="secondary",
                    use_container_width=True,
                    key="btn_top_actualizar_pedidos",
                    help="Refrescar pedidos reservados y stock",
                    on_click=st.cache_data.clear,
                )
            with b_top1:
                if st.button("Nueva Venta", type="primary", use_container_width=True, key="btn_top_nueva_venta"):
                    st.session_state._admin_vista_pendiente = "pos"
                    st.rerun()
            with b_top2:
                if st.button("Carga Masiva", type="secondary", use_container_width=True, key="btn_top_carga_masiva"):
                    st.session_state.abrir_excel_inv = True
                    st.session_state._admin_vista_pendiente = "inventario"
                    st.rerun()

    st.markdown("<div style='height:0.65rem;'></div>", unsafe_allow_html=True)

    # -----------------------------------------------------------------
    # HELPERS INTERNOS DE LAS 4 VISTAS
    # -----------------------------------------------------------------
    def _safe_int_dias(val, default: int = 9999) -> int:
        if val is None:
            return default
        try:
            num_v = float(val)
            if num_v != num_v:
                return default
            return int(num_v)
        except (TypeError, ValueError):
            return default

    def _agregar_a_carrito_pos(prod_dict: dict):
        cod = str(prod_dict.get("codigo", "")).strip()
        nom = str(prod_dict.get("nombre", "Producto")).strip()
        stk = int(prod_dict.get("stock_actual", 0) or 0)
        dias_v = _safe_int_dias(prod_dict.get("dias_vencer"), 9999)
        if dias_v < 0:
            st.toast(f"Producto vencido: {nom}", icon="⛔")
            return
        if stk <= 0:
            st.toast(f"Sin stock disponible de {nom}", icon="⚠️")
            return

        en_of = (0 <= dias_v <= 10) or bool(prod_dict.get("en_oferta", False)) or (str(prod_dict.get("estado_vencimiento", "")).strip() == "Oferta FEFO (<=10d)")
        p_base = float(prod_dict.get("precio_venta_unit", 0.0) or 0.0)
        p_fin_raw = prod_dict.get("precio_final")
        p_fin = None
        if p_fin_raw is not None and en_of:
            try:
                p_fin_f = float(p_fin_raw)
                if p_fin_f == p_fin_f:
                    p_fin = round(p_fin_f, 2)
            except (TypeError, ValueError):
                p_fin = None
        if p_fin is None:
            p_fin = round(p_base * 0.80, 2) if en_of else round(p_base, 2)

        existente = next((it for it in st.session_state.carrito_pos if it["codigo"] == cod), None)
        if existente is not None:
            if existente["cantidad"] + 1 <= stk:
                existente["cantidad"] += 1
                existente["stock_max"] = stk
                existente["precio_unit"] = p_fin
            else:
                st.toast(f"Stock máximo alcanzado para {nom} ({stk} unid.)", icon="⚠️")
        else:
            st.session_state.carrito_pos.append({
                "codigo": cod,
                "nombre": nom,
                "precio_unit": p_fin,
                "precio_base": round(p_base, 2),
                "en_oferta": en_of,
                "cantidad": 1,
                "stock_max": stk,
            })

    def _cb_toggle_rapidos_pos(mostrar: bool):
        st.session_state.ver_rapidos_pos = mostrar

    def _cb_limpiar_carrito_pos():
        st.session_state.carrito_pos = []

    def _cb_cerrar_carrito_pos_movil():
        st.session_state.ver_carrito_pos_movil = False

    def _cb_dec_carrito_pos(idx_c: int):
        if 0 <= idx_c < len(st.session_state.carrito_pos):
            if int(st.session_state.carrito_pos[idx_c]["cantidad"]) > 1:
                st.session_state.carrito_pos[idx_c]["cantidad"] -= 1
            else:
                st.session_state.carrito_pos.pop(idx_c)

    def _cb_inc_carrito_pos(idx_c: int):
        if 0 <= idx_c < len(st.session_state.carrito_pos):
            it_c = st.session_state.carrito_pos[idx_c]
            c_max = int(it_c.get("stock_max", 0))
            if int(it_c["cantidad"]) + 1 <= c_max:
                it_c["cantidad"] += 1
            else:
                st.toast(f"Stock máximo: {c_max} unid.", icon="⚠️")

    def _cb_rm_carrito_pos(idx_c: int):
        if 0 <= idx_c < len(st.session_state.carrito_pos):
            st.session_state.carrito_pos.pop(idx_c)

    @st.fragment
    def _render_vista_pos():
        if st.session_state.msg_pos_undo is not None:
            ok_u, txt_u = st.session_state.msg_pos_undo
            st.session_state.msg_pos_undo = None
            if ok_u:
                st.success(f"↩️ {txt_u}")
            else:
                st.warning(txt_u)

        df_panel = _cargar_panel_dueno()
        prods_recs = df_panel.to_dict(orient="records") if not df_panel.empty else []
        prods_map = {str(r.get("codigo", "")).strip(): r for r in prods_recs}

        df_cat_cli_pos = _cargar_catalogo_cliente()
        cat_cli_ofertas = {}
        if not df_cat_cli_pos.empty and "codigo" in df_cat_cli_pos.columns:
            for r_cc in df_cat_cli_pos.to_dict(orient="records"):
                cc_cod = str(r_cc.get("codigo", "")).strip()
                cc_reg = float(r_cc.get("precio_venta_unit", 0.0) or 0.0)
                cc_fin = float(r_cc.get("precio_final", cc_reg) or cc_reg)
                cc_of_raw = r_cc.get("en_oferta", False)
                cc_of = (
                    (cc_of_raw is True)
                    or (cc_of_raw is not None and isinstance(cc_of_raw, (int, float)) and cc_of_raw == cc_of_raw and cc_of_raw == 1)
                    or (str(cc_of_raw).strip().lower() in ("true", "1", "si", "sí"))
                    or (cc_fin < cc_reg)
                )
                if cc_cod and cc_of:
                    cat_cli_ofertas[cc_cod] = {
                        "precio_final": round(cc_fin, 2) if cc_fin < cc_reg else round(cc_reg * 0.80, 2),
                        "precio_venta_unit": round(cc_reg, 2),
                    }

        col_izq, col_der = st.columns([2.0, 1], gap="medium")

        # === COLUMNA IZQUIERDA: BUSCADOR + RÁPIDOS + CATÁLOGO 4 COLS ===
        with col_izq:
            st.session_state.setdefault("pos_busqueda_txt", "")
            busq_pos = st.text_input(
                "Buscar producto",
                placeholder="Nombre o código del producto (Ej: Leche, Arroz, P016)...",
                label_visibility="collapsed",
                key="pos_busqueda_txt",
            )

            if st.session_state.ver_rapidos_pos:
                with st.container(border=True, key="pos_quick_outer_box"):
                    cq_t, cq_x = st.columns([5.2, 0.8], vertical_alignment="center")
                    with cq_t:
                        st.markdown(
                            '<div class="pos-keep-row" style="font-size:0.92rem; font-weight:800; color:#054204;">'
                            '<span class="pos-quick-marker" style="display:none;"></span>'
                            '⚡ Productos Más Comprados <span style="font-weight:500; color:#4B5E4A;">(1 toque)</span>'
                            '</div>',
                            unsafe_allow_html=True,
                        )
                    with cq_x:
                        st.button(
                            "✕",
                            key="btn_ocultar_rapidos_pos",
                            use_container_width=True,
                            help="Ocultar accesos rápidos",
                            on_click=_cb_toggle_rapidos_pos,
                            args=(False,),
                        )

                    # Seleccionar hasta 6 productos disponibles priorizando top ventas reales
                    rapidos_list = []
                    vistos_cod = set()
                    df_top_v = negocio.obtener_top_productos_vendidos(top_n=10)
                    if not df_top_v.empty:
                        top_recs = df_top_v.reset_index().to_dict(orient="records")
                        prods_por_nom = {
                            str(r.get("nombre", "")).strip().lower(): r
                            for r in prods_recs
                            if int(r.get("stock_actual", 0) or 0) > 0 and _safe_int_dias(r.get("dias_vencer"), 9999) >= 0
                        }
                        for tr in top_recs:
                            t_nom = str(tr.get("nombre_producto") or tr.get("index") or "").strip().lower()
                            match_p = prods_por_nom.get(t_nom)
                            if match_p is not None:
                                c_m = str(match_p.get("codigo", "")).strip()
                                if c_m not in vistos_cod:
                                    rapidos_list.append(match_p)
                                    vistos_cod.add(c_m)
                            if len(rapidos_list) >= 6:
                                break

                    for r in prods_recs:
                        if len(rapidos_list) >= 6:
                            break
                        c_r = str(r.get("codigo", "")).strip()
                        if (
                            c_r not in vistos_cod
                            and int(r.get("stock_actual", 0) or 0) > 0
                            and _safe_int_dias(r.get("dias_vencer"), 9999) >= 0
                        ):
                            rapidos_list.append(r)
                            vistos_cod.add(c_r)

                    if rapidos_list:
                        q_cols = st.columns(len(rapidos_list), gap="small")
                        for idx_q, pq in enumerate(rapidos_list):
                            q_cod = str(pq.get("codigo", "")).strip()
                            q_nom = str(pq.get("nombre", "Producto")).strip()
                            q_cat = str(pq.get("categoria", "")).strip()
                            q_dias = _safe_int_dias(pq.get("dias_vencer"), 9999)
                            q_pbase = float(pq.get("precio_venta_unit", 0.0) or 0.0)
                            q_en_of = (0 <= q_dias <= 10) or (q_cod in cat_cli_ofertas) or (str(pq.get("estado_vencimiento", "")).strip() == "Oferta FEFO (<=10d)")
                            if q_cod in cat_cli_ofertas:
                                q_pfin = float(cat_cli_ofertas[q_cod]["precio_final"])
                            else:
                                q_pfin = round(q_pbase * 0.80, 2) if q_en_of else round(q_pbase, 2)
                            q_img_url = str(pq.get("imagen_url") or "").strip()
                            q_b64 = obtener_imagen_recortada_b64(q_img_url) if q_img_url else None
                            q_media = (
                                f'<img src="{q_b64}" alt="{html.escape(q_nom)}">'
                                if q_b64
                                else f'<span style="font-size:1.75rem;">{IMAGENES_CATEGORIAS.get(q_cat, "📦")}</span>'
                            )
                            q_row_marker = '<span class="pos-quick-row-marker" style="display:none;"></span>' if idx_q == 0 else ""
                            with q_cols[idx_q]:
                                with st.container(border=True, key=f"pos_quick_wrap_{idx_q}_{q_cod}"):
                                    st.markdown(
                                        f'<div class="pos-quick-top" title="{html.escape(q_nom)}">'
                                        f'{q_row_marker}'
                                        f'<div class="pos-quick-img">{q_media}</div>'
                                        f'<div class="pos-quick-name">{html.escape(q_nom)}</div>'
                                        f'</div>',
                                        unsafe_allow_html=True,
                                    )
                                    st.button(
                                        f"S/ {q_pfin:.2f}",
                                        key=f"btn_pos_quick_{idx_q}_{q_cod}",
                                        use_container_width=True,
                                        on_click=_agregar_a_carrito_pos,
                                        args=(pq,),
                                    )
                    else:
                        st.info("No hay productos disponibles en stock para acceso rápido.")
            else:
                st.button(
                    "⚡ Mostrar Productos Más Comprados",
                    key="btn_mostrar_rapidos_pos",
                    on_click=_cb_toggle_rapidos_pos,
                    args=(True,),
                )

            q_busq = busq_pos.strip().lower()
            if q_busq:
                prods_filtrados = [
                    r for r in prods_recs
                    if q_busq in str(r.get("nombre", "")).lower() or q_busq in str(r.get("codigo", "")).lower()
                ]
            else:
                prods_filtrados = prods_recs

            st.markdown(
                f'<div style="display:flex; justify-content:space-between; align-items:center; margin:0.65rem 0 0.5rem 0;">'
                f'<span style="font-size:0.78rem; font-weight:800; color:#4B5E4A; letter-spacing:0.6px;">CATÁLOGO DISPONIBLE EN TIENDA</span>'
                f'<span style="font-size:0.8rem; font-weight:700; color:#4B5E4A;">{len(prods_filtrados)} productos</span>'
                f'</div>',
                unsafe_allow_html=True,
            )

            if not prods_filtrados:
                st.info("No se encontraron productos con ese criterio de búsqueda.")
            else:
                with st.container(key="pos_catalogo_grid_box"):
                    for row_start in range(0, len(prods_filtrados), 4):
                        slice_p = prods_filtrados[row_start : row_start + 4]
                        g_cols = st.columns(4, gap="small")
                        for c_idx, p in enumerate(slice_p):
                            p_cod = str(p.get("codigo", "")).strip()
                            p_nom = str(p.get("nombre", "Producto")).strip()
                            p_cat = str(p.get("categoria", "")).strip()
                            p_stk = int(p.get("stock_actual", 0) or 0)
                            p_rop = int(p.get("rop", 0) or 0)
                            p_dias = _safe_int_dias(p.get("dias_vencer"), 9999)
                            p_vencido = p_dias < 0
                            p_oferta = (not p_vencido) and (
                                (0 <= p_dias <= 10)
                                or (p_cod in cat_cli_ofertas)
                                or (str(p.get("estado_vencimiento", "")).strip() == "Oferta FEFO (<=10d)")
                            )
                            p_base = float(p.get("precio_venta_unit", 0.0) or 0.0)
                            if p_oferta and p_cod in cat_cli_ofertas:
                                p_fin = float(cat_cli_ofertas[p_cod]["precio_final"])
                            else:
                                p_fin = round(p_base * 0.80, 2) if p_oferta else round(p_base, 2)
                            p_img_url = str(p.get("imagen_url") or "").strip()
                            p_b64 = obtener_imagen_recortada_b64(p_img_url) if p_img_url else None

                            if p_vencido:
                                top_left_html = (
                                    f'<span class="pos-prod-top-left">'
                                    f'<span class="pos-code">{html.escape(p_cod)}</span>'
                                    f'<span style="background:#FFF1F2; color:#BE123C; font-size:0.66rem; font-weight:800; padding:0.12rem 0.42rem; border-radius:9999px; white-space:nowrap; flex-shrink:0;">VENCIDO</span>'
                                    f'</span>'
                                )
                            elif p_oferta:
                                top_left_html = '<span class="pos-offer-badge">⚡ -20%</span>'
                            else:
                                top_left_html = f'<span class="pos-code">{html.escape(p_cod)}</span>'

                            if p_stk <= 0:
                                stk_bg, stk_fg = "#FFF1F2", "#BE123C"
                            elif p_stk <= p_rop:
                                stk_bg, stk_fg = "#FFFBEB", "#B45309"
                            else:
                                stk_bg, stk_fg = "#E7EFE3", "#1D6517"

                            media_html = (
                                f'<img src="{p_b64}" alt="{html.escape(p_nom)}">'
                                if p_b64
                                else f'<span style="font-size:2.4rem;">{IMAGENES_CATEGORIAS.get(p_cat, "📦")}</span>'
                            )
                            precio_old_html = (
                                f'<span class="pos-prod-price-old">S/ {p_base:.2f}</span>'
                                if p_oferta and p_base > p_fin
                                else ""
                            )

                            grid_marker_html = '<span class="pos-grid-row-marker" style="display:none;"></span>' if c_idx == 0 else ""
                            with g_cols[c_idx]:
                                with st.container(border=True, key=f"pos_prod_card_{row_start}_{c_idx}_{p_cod}"):
                                    st.markdown(
                                        f'<div class="pos-prod-body">'
                                        f'{grid_marker_html}'
                                        f'<div>'
                                        f'<div class="pos-prod-top">{top_left_html}'
                                        f'<span class="pos-stock-pill" style="background:{stk_bg}; color:{stk_fg};">Disp: {p_stk} unid.</span>'
                                        f'</div>'
                                        f'<div class="pos-img-wrap">{media_html}</div>'
                                        f'<div class="pos-prod-name" title="{html.escape(p_nom)}">{html.escape(p_nom)}</div>'
                                        f'</div>'
                                        f'<div class="pos-prod-foot">'
                                        f'<div><span class="pos-prod-price">S/ {p_fin:.2f}</span>{precio_old_html}</div>'
                                        f'<span class="pos-prod-cat" title="{html.escape(p_cat)}">{html.escape(p_cat)}</span>'
                                        f'</div>'
                                        f'</div>',
                                        unsafe_allow_html=True,
                                    )
                                    if p_vencido:
                                        btn_pos_lbl, btn_pos_dis = "Vencido", True
                                    elif p_stk <= 0:
                                        btn_pos_lbl, btn_pos_dis = "Agotado", True
                                    else:
                                        btn_pos_lbl, btn_pos_dis = "+ Agregar", False

                                    st.button(
                                        btn_pos_lbl,
                                        key=f"btn_pos_add_{row_start}_{c_idx}_{p_cod}",
                                        use_container_width=True,
                                        disabled=btn_pos_dis,
                                        on_click=_agregar_a_carrito_pos,
                                        args=(p,),
                                    )

        # === COLUMNA DERECHA: CARRITO POS + PEDIDOS WEB POR RECOGER ===
        with col_der:
            # Sincronizar stock y precios del carrito POS en vivo
            for it_c in st.session_state.carrito_pos:
                live_p = prods_map.get(it_c["codigo"])
                if live_p is not None:
                    it_c["stock_max"] = int(live_p.get("stock_actual", 0) or 0)
                    d_v = _safe_int_dias(live_p.get("dias_vencer"), 9999)
                    p_b = float(live_p.get("precio_venta_unit", 0.0) or 0.0)
                    es_of_live = (d_v >= 0) and (
                        (0 <= d_v <= 10)
                        or (it_c["codigo"] in cat_cli_ofertas)
                        or (str(live_p.get("estado_vencimiento", "")).strip() == "Oferta FEFO (<=10d)")
                    )
                    it_c["en_oferta"] = es_of_live
                    if es_of_live and it_c["codigo"] in cat_cli_ofertas:
                        it_c["precio_unit"] = float(cat_cli_ofertas[it_c["codigo"]]["precio_final"])
                    else:
                        it_c["precio_unit"] = round(p_b * 0.80, 2) if es_of_live else round(p_b, 2)

            total_items_pos = sum(int(it.get("cantidad", 1)) for it in st.session_state.carrito_pos)
            total_pos = round(
                sum(int(it.get("cantidad", 1)) * float(it.get("precio_unit", 0.0)) for it in st.session_state.carrito_pos),
                2,
            )

            cart_drawer_cls = "pos-cart-drawer-open" if st.session_state.ver_carrito_pos_movil else "pos-cart-drawer-closed"
            if st.session_state.ver_carrito_pos_movil:
                st.markdown('<div class="pos-cart-backdrop"></div>', unsafe_allow_html=True)
            with st.container(border=True, key="pos_cart_outer_box"):
                cc_t, cc_clr, cc_close = st.columns([2.15, 0.95, 0.5], gap="small", vertical_alignment="center")
                with cc_t:
                    st.markdown(
                        f'<div class="adm-outfit" style="font-size:0.94rem; font-weight:800; color:#054204; white-space:nowrap;">'
                        f'<span class="pos-keep-row {cart_drawer_cls}" style="display:none;"></span>🧾 Carrito de Venta</div>'
                        f'<div style="font-size:0.75rem; color:#4B5E4A;">{total_items_pos} ítems agregados</div>',
                        unsafe_allow_html=True,
                    )
                with cc_clr:
                    st.button(
                        "Limpiar",
                        key="btn_pos_limpiar",
                        use_container_width=True,
                        disabled=(len(st.session_state.carrito_pos) == 0),
                        on_click=_cb_limpiar_carrito_pos,
                    )
                with cc_close:
                    st.button(
                        "✕",
                        key="btn_pos_cerrar_carrito_movil",
                        help="Cerrar carrito",
                        on_click=_cb_cerrar_carrito_pos_movil,
                    )

                st.markdown("<hr style='margin:0.45rem 0; border:none; border-top:1px solid #DCE5D8;'>", unsafe_allow_html=True)

                if not st.session_state.carrito_pos:
                    st.markdown(
                        '<div style="background:#F8FAF7; border:1px dashed #C5DEC0; border-radius:10px; padding:1rem 0.65rem; text-align:center; color:#4B5E4A; font-size:0.84rem; margin-bottom:0.55rem;">'
                        'Carrito vacío. Toca un producto para iniciar la venta.'
                        '</div>',
                        unsafe_allow_html=True,
                    )
                else:
                    with st.container(key="pos_cart_items_list"):
                        for idx_c, it_c in enumerate(st.session_state.carrito_pos):
                            c_cod = it_c["codigo"]
                            c_nom = it_c["nombre"]
                            c_cant = int(it_c["cantidad"])
                            c_pu = float(it_c["precio_unit"])
                            c_max = int(it_c.get("stock_max", 0))
                            c_sub = round(c_cant * c_pu, 2)
                            aviso_stk = (
                                f' <span style="color:#BE123C; font-size:0.7rem;">(Disp: {c_max})</span>'
                                if c_cant > c_max
                                else ""
                            )
                            with st.container(key=f"pos_cart_row_{idx_c}_{c_cod}"):
                                st.markdown(
                                    f'<div class="pos-cart-info">'
                                    f'<div class="pos-cart-info-top">'
                                    f'<span class="pos-cart-name" title="{html.escape(c_nom)}">{html.escape(c_nom)}{aviso_stk}</span>'
                                    f'<span class="adm-outfit pos-cart-sub">S/ {c_sub:.2f}</span>'
                                    f'</div>'
                                    f'<div class="pos-cart-meta">S/ {c_pu:.2f} c/u • {html.escape(c_cod)}</div>'
                                    f'</div>',
                                    unsafe_allow_html=True,
                                )
                                b1, b2, b3, b4 = st.columns([1, 0.85, 1, 1], gap="small", vertical_alignment="center")
                                with b1:
                                    st.button(
                                        r"\-",
                                        key=f"pos_cart_dec_{idx_c}_{c_cod}",
                                        on_click=_cb_dec_carrito_pos,
                                        args=(idx_c,),
                                    )
                                with b2:
                                    st.markdown(
                                        f'<div class="adm-outfit pos-cart-qty">'
                                        f'<span class="pos-keep-row" style="display:none;"></span>{c_cant}</div>',
                                        unsafe_allow_html=True,
                                    )
                                with b3:
                                    st.button(
                                        r"\+",
                                        key=f"pos_cart_inc_{idx_c}_{c_cod}",
                                        on_click=_cb_inc_carrito_pos,
                                        args=(idx_c,),
                                    )
                                with b4:
                                    st.button(
                                        "🗑️",
                                        key=f"pos_cart_rm_{idx_c}_{c_cod}",
                                        on_click=_cb_rm_carrito_pos,
                                        args=(idx_c,),
                                    )

                st.markdown(
                    f'<div style="border-top:1px solid #DCE5D8; padding-top:0.55rem; margin-top:0.35rem;">'
                    f'<div style="display:flex; justify-content:space-between; font-size:0.88rem; color:#4B5E4A; margin-bottom:0.25rem;">'
                    f'<span>Subtotal</span><span>S/ {total_pos:,.2f}</span>'
                    f'</div>'
                    f'<div style="display:flex; justify-content:space-between; align-items:baseline; margin-bottom:0.65rem;">'
                    f'<span class="adm-outfit" style="font-size:1.35rem; font-weight:800; color:#054204;">TOTAL</span>'
                    f'<span class="pos-cart-total" style="font-size:1.35rem; font-weight:800; color:#1D6517; white-space:nowrap;">S/ {total_pos:,.2f}</span>'
                    f'</div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )

                st.markdown(
                    '<div style="font-size:0.76rem; font-weight:800; color:#4B5E4A; letter-spacing:0.6px; margin-bottom:0.25rem;">MÉTODO DE PAGO</div>',
                    unsafe_allow_html=True,
                )
                pos_metodo = st.radio(
                    "MÉTODO DE PAGO",
                    ["Efectivo", "Yape", "Fiado"],
                    horizontal=True,
                    label_visibility="collapsed",
                    key="pos_metodo_pago",
                )

                dni_fiado_val = ""
                nom_fiado_val = ""
                if pos_metodo == "Efectivo":
                    st.markdown(
                        '<div class="adm-efectivo-box">💵 Pago en efectivo directo en mostrador.</div>',
                        unsafe_allow_html=True,
                    )
                elif pos_metodo == "Yape":
                    st.markdown(
                        '<div class="adm-yape-box">📲 Yape de la tienda: <strong>959 330 961 — Minimarket Marthita</strong></div>',
                        unsafe_allow_html=True,
                    )
                else:
                    dni_fiado_val = st.text_input(
                        "DNI Cliente (8 dígitos) *",
                        max_chars=8,
                        placeholder="Ej: 12345678",
                        key="pos_dni_fiado",
                    )
                    nom_fiado_val = st.text_input(
                        "Nombre Cliente (opcional)",
                        placeholder="Ej: Rosa Pérez",
                        key="pos_nom_fiado",
                    )

                st.markdown("<div style='height:0.45rem;'></div>", unsafe_allow_html=True)
                if st.button(
                    f"COBRAR S/ {total_pos:.2f}",
                    type="primary",
                    use_container_width=True,
                    disabled=(len(st.session_state.carrito_pos) == 0),
                    key="btn_pos_cobrar",
                ):
                    dni_limpio = dni_fiado_val.strip()
                    nom_limpio = nom_fiado_val.strip()
                    error_validacion = None

                    if pos_metodo == "Fiado":
                        if not (len(dni_limpio) == 8 and dni_limpio.isdigit()):
                            error_validacion = "Para ventas al Fiado debes ingresar un DNI válido de 8 dígitos numéricos."

                    if error_validacion is None:
                        for it_v in st.session_state.carrito_pos:
                            p_live = prods_map.get(it_v["codigo"])
                            if p_live is None:
                                error_validacion = f"El producto '{it_v['nombre']}' ya no existe en el inventario."
                                break
                            stk_disp = int(p_live.get("stock_actual", 0) or 0)
                            if int(it_v["cantidad"]) > stk_disp:
                                error_validacion = (
                                    f"Stock insuficiente para '{it_v['nombre']}'. "
                                    f"Disponible: {stk_disp}, en carrito: {it_v['cantidad']}."
                                )
                                break

                    if error_validacion:
                        st.error(error_validacion)
                    else:
                        try:
                            res_carrito = negocio.registrar_venta_carrito_mostrador(
                                items=st.session_state.carrito_pos,
                                metodo_pago=pos_metodo,
                                dni_fiado=dni_limpio if pos_metodo == "Fiado" else "",
                                nombre_fiado=nom_limpio if pos_metodo == "Fiado" else "",
                            )
                            st.cache_data.clear()
                            venta_resumen = dict(res_carrito)
                            venta_resumen["dni_fiado_ref"] = dni_limpio
                            st.session_state.ultima_venta_pos = venta_resumen
                            st.session_state.carrito_pos = []
                            st.rerun()
                        except Exception as e:
                            st.error(f"Error al cobrar la venta: {e}")

                if st.session_state.ultima_venta_pos is not None:
                    rv = st.session_state.ultima_venta_pos
                    boleta_pos = rv.get("boleta")
                    num_bol = boleta_pos.get("numero_boleta") if isinstance(boleta_pos, dict) else ""
                    cant_tot = int(rv.get("cantidad_total", rv.get("cantidad", 0)) or 0)
                    msg_bol = f" | Boleta: **{num_bol}**" if num_bol else ""
                    st.success(
                        f"✅ Venta registrada ({cant_tot} ítem(s)) | "
                        f"Total: S/ {float(rv['total']):.2f} ({rv['metodo_pago']}){msg_bol}"
                    )
                    if rv.get("deuda_fiado_actual") is not None:
                        st.info(
                            f"💳 Saldo fiado total de {rv.get('dni_fiado_ref', '')}: "
                            f"S/ {float(rv['deuda_fiado_actual']):.2f}"
                        )
                    if isinstance(boleta_pos, dict):
                        c_dlp, c_clrp = st.columns([2.6, 1])
                        with c_dlp:
                            fname_safe = str(num_bol or "boleta_mostrador").strip()
                            st.download_button(
                                label="🧾 Descargar Boleta (.txt)",
                                data=_generar_texto_boleta(boleta_pos),
                                file_name=f"{fname_safe}.txt",
                                mime="text/plain",
                                use_container_width=True,
                                key="btn_dl_boleta_pos",
                            )
                        with c_clrp:
                            if st.button("Ocultar", key="btn_ocultar_boleta_pos", use_container_width=True):
                                st.session_state.ultima_venta_pos = None
                                st.rerun()

                if st.button("↩️ Deshacer última venta", use_container_width=True, key="btn_pos_deshacer"):
                    ok_u, msg_u = negocio.deshacer_ultima_venta_pos()
                    if ok_u:
                        st.cache_data.clear()
                        st.session_state.ultima_venta_pos = None
                    st.session_state.msg_pos_undo = (ok_u, msg_u)
                    st.rerun()

            # === PEDIDOS WEB POR RECOGER ===
            st.markdown("<div style='height:0.6rem;'></div>", unsafe_allow_html=True)
            with st.container(border=True, key="pos_web_orders_box"):
                st.markdown('<div class="pos-web-orders-marker" style="display:none;"></div>', unsafe_allow_html=True)
                st.markdown(
                    f'<div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.3rem; margin-bottom:0.55rem;">'
                    f'<span class="adm-outfit" style="font-size:0.9rem; font-weight:800; color:#054204;">🛍️ PEDIDOS WEB POR RECOGER ({cnt_pedidos_web})</span>'
                    f'<span style="background:#E7EFE3; color:#1D6517; border:1px solid #79B425; font-size:0.74rem; font-weight:800; padding:0.15rem 0.55rem; border-radius:9999px; white-space:nowrap;">Reserva 40 min</span>'
                    f'</div>',
                    unsafe_allow_html=True,
                )

                if st.session_state.ultima_entrega_web is not None:
                    ent = st.session_state.ultima_entrega_web
                    bol_ent = ent.get("boleta") if isinstance(ent, dict) else None
                    num_bol_ent = bol_ent.get("numero_boleta", "") if isinstance(bol_ent, dict) else ""
                    st.success(
                        f"✅ ¡Pedido #{ent.get('pedido_id')} entregado y cobrado!"
                        + (f" Boleta: **{num_bol_ent}**" if num_bol_ent else "")
                    )
                    if isinstance(bol_ent, dict):
                        c_dlw, c_clrw = st.columns([2.5, 1])
                        with c_dlw:
                            st.download_button(
                                label=f"🧾 Descargar Boleta {num_bol_ent}",
                                data=_generar_texto_boleta(bol_ent),
                                file_name=f"{num_bol_ent or 'boleta_web'}.txt",
                                mime="text/plain",
                                use_container_width=True,
                                key="btn_dl_boleta_web_entrega",
                            )
                        with c_clrw:
                            if st.button("Ocultar", key="btn_ocultar_entrega_web", use_container_width=True):
                                st.session_state.ultima_entrega_web = None
                                st.rerun()

                if pedidos_reservados:
                    for p_row in pedidos_reservados:
                        p_id = int(p_row["id"])
                        p_cli = str(p_row.get("cliente", "Cliente"))
                        p_wsp = str(p_row.get("whatsapp", ""))
                        p_tot = float(p_row.get("total", 0.0) or 0.0)
                        p_items = str(p_row.get("resumen_items", "") or "")
                        p_yape = str(p_row.get("codigo_yape", "") or "").strip()
                        p_fecha = str(p_row.get("fecha_creacion", ""))

                        raw_met = p_row.get("metodo_pago")
                        p_met = (
                            str(raw_met).strip()
                            if raw_met is not None and str(raw_met).strip().lower() not in ("", "nan", "none", "null")
                            else ("Yape" if p_yape and p_yape.lower() not in ("nan", "none") else "Efectivo")
                        )
                        if p_met.lower() == "efectivo":
                            pago_tag = "💵 Pago en Efectivo"
                            pago_bg, pago_fg = "#E7EFE3", "#1D6517"
                        else:
                            cod_y_txt = (
                                f" • Op: {html.escape(p_yape)}"
                                if p_yape and p_yape.lower() not in ("nan", "none", "")
                                else " • Confirmar Yape al entregar"
                            )
                            pago_tag = f"📲 Yape{cod_y_txt}"
                            pago_bg, pago_fg = "#F1F8EC", "#054204"

                        items_li = [it.strip() for it in p_items.split(",") if it.strip()]
                        items_ul = (
                            "<ul style='margin:4px 0 6px 16px; padding:0; font-size:0.84rem; color:#374151;'>"
                            + "".join(f"<li>{html.escape(x)}</li>" for x in items_li)
                            + "</ul>"
                            if items_li
                            else "<div style='font-size:0.82rem; color:#4B5E4A;'>Sin detalle de productos</div>"
                        )

                        st.markdown(
                            f'<div style="background:#FFFFFF; border:1px solid #DCE5D8; border-left:4px solid #79B425; border-radius:12px; padding:0.75rem; margin-bottom:0.45rem;">'
                            f'<div style="display:flex; justify-content:space-between; align-items:center; gap:0.4rem; flex-wrap:wrap;">'
                            f'<strong style="font-size:0.95rem; color:#054204;">#{p_id} — {html.escape(p_cli)}</strong>'
                            f'<strong class="adm-outfit" style="font-size:0.98rem; color:#1D6517;">S/ {p_tot:.2f}</strong>'
                            f'</div>'
                            f'<div style="font-size:0.78rem; color:#4B5E4A; margin-top:0.2rem;">📱 {html.escape(p_wsp)} • 📅 {html.escape(p_fecha)}</div>'
                            f'{items_ul}'
                            f'<div style="background:{pago_bg}; color:{pago_fg}; border-radius:8px; padding:0.35rem 0.6rem; font-size:0.8rem; font-weight:700;">{pago_tag}</div>'
                            f'</div>',
                            unsafe_allow_html=True,
                        )
                        idx_met_def = 1 if p_met.lower() == "yape" else 0
                        met_entrega = st.radio(
                            "Método de cobro al entregar:",
                            ["Efectivo", "Yape", "Fiado"],
                            index=idx_met_def,
                            horizontal=True,
                            key=f"web_met_entrega_{p_id}",
                        )
                        tiene_cod_yape = bool(p_yape and p_yape.lower() not in ("nan", "none", ""))
                        if tiene_cod_yape and met_entrega in ("Efectivo", "Fiado"):
                            st.warning(
                                f"⚠️ Este pedido ya tiene un código Yape registrado ({p_yape}) desde la web."
                            )
                        dni_entrega = ""
                        if met_entrega == "Fiado":
                            dni_entrega = st.text_input(
                                "DNI del Cliente (8 dígitos) *",
                                max_chars=8,
                                placeholder="Ej: 12345678",
                                key=f"web_dni_fiado_{p_id}",
                            ).strip()

                        cw1, cw2 = st.columns(2, gap="small")
                        with cw1:
                            if st.button("✅ Entregar", key=f"btn_entregar_{p_id}", type="primary", use_container_width=True):
                                if met_entrega == "Fiado" and not (len(dni_entrega) == 8 and dni_entrega.isdigit()):
                                    st.error("Para entregar al Fiado debes ingresar un DNI válido de 8 dígitos numéricos.")
                                else:
                                    try:
                                        res_ent = negocio.gestionar_pedido_duena(
                                            p_id,
                                            "Entregado",
                                            metodo_pago_real=met_entrega,
                                            dni_fiado=dni_entrega,
                                        )
                                        st.cache_data.clear()
                                        st.session_state.ultima_entrega_web = (
                                            res_ent
                                            if isinstance(res_ent, dict)
                                            else {"pedido_id": p_id, "estado": "Entregado"}
                                        )
                                        st.rerun()
                                    except Exception as e:
                                        st.error(f"Error al entregar pedido: {e}")
                        with cw2:
                            if st.button("❌ Cancelar", key=f"btn_cancel_duena_{p_id}", use_container_width=True):
                                try:
                                    negocio.gestionar_pedido_duena(p_id, "Cancelado")
                                    st.cache_data.clear()
                                    st.warning(f"Pedido #{p_id} cancelado y devuelto al inventario.")
                                    st.rerun()
                                except Exception as e:
                                    st.error(f"Error al cancelar: {e}")
                else:
                    st.info("✅ No tienes pedidos web pendientes por recoger en este momento.")

                if pedidos_anteriores:
                    with st.expander(f"📋 Pedidos anteriores ({len(pedidos_anteriores)})", expanded=False):
                        for p_ant in reversed(pedidos_anteriores[-10:]):
                            pa_id = int(p_ant["id"])
                            pa_est = str(p_ant.get("estado", "")).strip()
                            pa_cli = str(p_ant.get("cliente", ""))
                            pa_tot = float(p_ant.get("total", 0.0) or 0.0)
                            pa_col = "#1D6517" if pa_est == "Entregado" else "#BE123C"
                            st.markdown(
                                f'<div style="border-bottom:1px solid #DCE5D8; padding:0.4rem 0; font-size:0.82rem;">'
                                f'<strong>#{pa_id} {html.escape(pa_cli)}</strong> — S/ {pa_tot:.2f} '
                                f'<span style="color:{pa_col}; font-weight:700;">({html.escape(pa_est)})</span>'
                                f'</div>',
                                unsafe_allow_html=True,
                            )

    def _render_vista_dashboard():
        def _parsear_fecha_reg(val):
            txt = str(val or "").strip()
            if not txt or txt.lower() in ("nan", "none", "null", "nat"):
                return None
            parte = txt.split(" ")[0].strip()
            if len(parte) < 8:
                return None
            for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"):
                try:
                    return datetime.strptime(parte, fmt).date()
                except ValueError:
                    continue
            return _parsear_fecha_segura(parte)

        def _extraer_hora_reg(val) -> int:
            txt = str(val or "").strip()
            for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M"):
                try:
                    return datetime.strptime(txt, fmt).hour
                except ValueError:
                    continue
            if " " in txt:
                hora_part = txt.split(" ", 1)[1].strip()
                try:
                    return int(hora_part.split(":")[0])
                except (ValueError, IndexError):
                    pass
            return 12

        def _svg_donut_b64(segmentos: list, top_txt: str, mid_txt: str, bot_txt: str, bot_color: str = "#1D6517") -> str:
            radio = 58
            circ = 2.0 * 3.141592653589793 * radio
            total_seg = sum(max(0.0, float(s[0])) for s in segmentos)
            circulos = [
                f'<circle cx="75" cy="75" r="{radio}" fill="none" stroke="#E7EFE3" stroke-width="22"/>'
            ]
            if total_seg > 0:
                offset = 0.0
                for val_seg, col_seg in segmentos:
                    v = max(0.0, float(val_seg))
                    if v <= 0:
                        continue
                    seg_len = (v / total_seg) * circ
                    circulos.append(
                        f'<circle cx="75" cy="75" r="{radio}" fill="none" stroke="{col_seg}" '
                        f'stroke-width="22" stroke-dasharray="{seg_len:.2f} {circ:.2f}" '
                        f'stroke-dashoffset="{-offset:.2f}" transform="rotate(-90 75 75)"/>'
                    )
                    offset += seg_len

            svg_str = (
                f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 150 150" width="146" height="146">'
                f'{"".join(circulos)}'
                f'<text x="75" y="57" text-anchor="middle" font-family="Plus Jakarta Sans, Arial, sans-serif" '
                f'font-size="10" font-weight="700" fill="#5C6F5B">{html.escape(top_txt)}</text>'
                f'<text x="75" y="81" text-anchor="middle" font-family="Outfit, Arial, sans-serif" '
                f'font-size="22" font-weight="800" fill="#054204">{html.escape(mid_txt)}</text>'
                f'<text x="75" y="99" text-anchor="middle" font-family="Plus Jakarta Sans, Arial, sans-serif" '
                f'font-size="11" font-weight="700" fill="{bot_color}">{html.escape(bot_txt)}</text>'
                f'</svg>'
            )
            b64_svg = base64.b64encode(svg_str.encode("utf-8")).decode("ascii")
            return f"data:image/svg+xml;base64,{b64_svg}"

        def _porcentajes_exactos_100(valores: list) -> list:
            tot_v = sum(max(0.0, float(x)) for x in valores)
            if tot_v <= 0:
                return [0 for _ in valores]
            exactos = [(max(0.0, float(x)) / tot_v) * 100.0 for x in valores]
            pisos = [int(v) for v in exactos]
            faltante = 100 - sum(pisos)
            orden = sorted(
                range(len(valores)),
                key=lambda i: (exactos[i] - pisos[i], float(valores[i])),
                reverse=True,
            )
            for idx_rem in orden[:max(0, faltante)]:
                pisos[idx_rem] += 1
            return pisos

        # 1. Tarjeta superior: Pulso Financiero, Selector Temporal y Meta de Venta
        with st.container(border=True):
            st.markdown('<div class="dash-meta-prog" style="display:none;"></div>', unsafe_allow_html=True)
            cp_izq, cp_der = st.columns([1.2, 1.4], vertical_alignment="center")
            with cp_izq:
                st.markdown(
                    '<div class="adm-outfit" style="font-size:1.18rem; font-weight:800; color:#054204;">Pulso Financiero y Operativo</div>'
                    '<div style="font-size:0.84rem; color:#4B5E4A; margin-top:0.15rem;">'
                    'Lectura inmediata de ventas, utilidad limpia, cuentas por cobrar y alertas FEFO.'
                    '</div>',
                    unsafe_allow_html=True,
                )
            with cp_der:
                st.markdown('<div style="display:flex; justify-content:flex-end;">', unsafe_allow_html=True)
                periodo_sel = st.radio(
                    "Período",
                    ["Por Día", "Por Semana", "Por Mes", "Por Año"],
                    horizontal=True,
                    key="dash_periodo_sel",
                    label_visibility="collapsed",
                )
                st.markdown("</div>", unsafe_allow_html=True)

            hoy = date.today()
            cfg_periodos = {
                "Por Día": (350.0, "Hoy", "META DE VENTA (HOY)"),
                "Por Semana": (2450.0, "7 Días", "META DE VENTA (SEMANA)"),
                "Por Mes": (10500.0, "Este Mes", "META DE VENTA (MES)"),
                "Por Año": (126000.0, "Este Año", "META DE VENTA (AÑO)"),
            }
            meta_periodo, etiqueta_per, titulo_meta = cfg_periodos.get(
                periodo_sel, (350.0, "Hoy", "META DE VENTA (HOY)")
            )

            def _en_periodo(f_val) -> bool:
                f_reg = _parsear_fecha_reg(f_val)
                if f_reg is None:
                    return False
                if periodo_sel == "Por Día":
                    return f_reg == hoy
                if periodo_sel == "Por Semana":
                    return (hoy - timedelta(days=6)) <= f_reg <= hoy
                if periodo_sel == "Por Mes":
                    return f_reg.year == hoy.year and f_reg.month == hoy.month
                return f_reg.year == hoy.year

            df_ventas = negocio.obtener_ventas()
            ventas_all = df_ventas.to_dict(orient="records") if not df_ventas.empty else []
            ventas_periodo = [v for v in ventas_all if _en_periodo(v.get("fecha"))]

            df_mermas = negocio.obtener_mermas()
            mermas_all = df_mermas.to_dict(orient="records") if not df_mermas.empty else []
            mermas_periodo = [m for m in mermas_all if _en_periodo(m.get("fecha"))]

            df_panel_dash = _cargar_panel_dueno()
            panel_recs = df_panel_dash.to_dict(orient="records") if not df_panel_dash.empty else []
            costos_map = {
                str(r.get("codigo", "")).strip(): float(r.get("costo_unitario", 0.0) or 0.0)
                for r in panel_recs
                if str(r.get("codigo", "")).strip()
            }

            vendido_periodo = round(sum(float(v.get("total", 0.0) or 0.0) for v in ventas_periodo), 2)
            pct_meta = round((vendido_periodo / meta_periodo) * 100.0, 1) if meta_periodo > 0 else 0.0
            prog_val = min(1.0, max(0.0, vendido_periodo / meta_periodo)) if meta_periodo > 0 else 0.0

            st.markdown("<hr style='margin:0.65rem 0 0.7rem 0; border:none; border-top:1px solid #E7EFE3;'>", unsafe_allow_html=True)
            pct_barra = max(2.0, round(prog_val * 100.0, 2)) if vendido_periodo > 0 else 0.0
            st.markdown(
                f'<div style="display:flex; justify-content:space-between; align-items:flex-end; gap:0.75rem; flex-wrap:wrap; margin-bottom:0.45rem;">'
                f'<div>'
                f'<div style="font-size:0.75rem; font-weight:800; color:#5C6F5B; letter-spacing:0.6px; text-transform:uppercase;">{html.escape(titulo_meta)}</div>'
                f'<div class="dash-meta-amount" style="font-size:1.28rem; font-weight:800; color:#054204; margin-top:0.1rem;">'
                f'S/ {vendido_periodo:,.2f} <span style="font-size:1rem; font-weight:600; color:#4B5E4A;">de S/ {meta_periodo:,.2f}</span>'
                f'</div>'
                f'</div>'
                f'<span style="background:#E7EFE3; border:1px solid #C5DEC0; color:#1D6517; font-size:0.82rem; font-weight:800; padding:0.25rem 0.75rem; border-radius:9999px;">'
                f'{pct_meta:.1f}% completado'
                f'</span>'
                f'</div>'
                f'<div class="dash-meta-track"><div class="dash-meta-fill" style="width:{pct_barra:.2f}%;"></div></div>',
                unsafe_allow_html=True,
            )

        # Cálculos agregados del período
        num_ventas = len(ventas_periodo)
        efec_periodo = round(
            sum(float(v.get("total", 0.0) or 0.0) for v in ventas_periodo if str(v.get("metodo_pago", "")).strip().lower() == "efectivo"),
            2,
        )
        yape_periodo = round(
            sum(float(v.get("total", 0.0) or 0.0) for v in ventas_periodo if str(v.get("metodo_pago", "")).strip().lower() == "yape"),
            2,
        )
        fiado_periodo = round(
            sum(float(v.get("total", 0.0) or 0.0) for v in ventas_periodo if str(v.get("metodo_pago", "")).strip().lower() == "fiado"),
            2,
        )

        ganancia_bruta = 0.0
        for v in ventas_periodo:
            cod_v = str(v.get("codigo_producto", "")).strip()
            p_unit_v = float(v.get("precio_unit", 0.0) or 0.0)
            cant_v = int(v.get("cantidad", 0) or 0)
            costo_u = costos_map.get(cod_v, 0.0)
            ganancia_bruta += (p_unit_v - costo_u) * cant_v

        perdida_mermas = sum(float(m.get("perdida_soles", 0.0) or 0.0) for m in mermas_periodo)
        ganancia_limpia = round(ganancia_bruta - perdida_mermas, 2)
        margen_pct = round((ganancia_limpia / vendido_periodo) * 100.0, 1) if vendido_periodo > 0 else 0.0
        ticket_prom = round(vendido_periodo / num_ventas, 2) if num_ventas > 0 else 0.0

        fiados_cobrar = float(resumen.get("por_cobrar_total", 0.0) or 0.0)
        num_clientes_fiado = 0
        if fiados_cobrar > 0:
            df_bol_f = negocio.obtener_boletas()
            bol_f_recs = df_bol_f.to_dict(orient="records") if not df_bol_f.empty else []
            dnis_vistos = set()
            noms_sin_dni = set()
            for bf in bol_f_recs:
                if str(bf.get("metodo_pago", "")).strip().lower() != "fiado":
                    continue
                b_dni = str(bf.get("cliente_dni", "") or "").strip()
                b_nom = str(bf.get("cliente_nombre", "") or "").strip().lower()
                if b_dni:
                    if b_dni not in dnis_vistos:
                        dnis_vistos.add(b_dni)
                        info_cf = negocio.consultar_fiado(b_dni)
                        if info_cf is not None and float(info_cf.get("deuda_actual", 0.0) or 0.0) > 0:
                            num_clientes_fiado += 1
                elif b_nom and b_nom != "cliente general":
                    noms_sin_dni.add(b_nom)
            if num_clientes_fiado == 0:
                num_clientes_fiado = max(1, len(noms_sin_dni))

        st.markdown("<div style='height:0.65rem;'></div>", unsafe_allow_html=True)

        # 2. Fila de 4 Tarjetas KPI con altura visual igualada
        k1, k2, k3, k4 = st.columns(4, gap="medium")
        with k1:
            with st.container(border=True, key="dash_kpi_card_1"):
                sub_k1 = f"💵 Efec: S/ {efec_periodo:,.2f} • 📱 Yape: S/ {yape_periodo:,.2f}"
                st.markdown(
                    f'<span class="dash-kpi-marker" style="display:none;"></span>'
                    f'<div class="dash-kpi-head">'
                    f'<span class="dash-kpi-title">Vendido ({html.escape(etiqueta_per)})</span>'
                    f'<span class="dash-kpi-pill" style="background:#E7EFE3; color:#1D6517;">{num_ventas} ventas</span>'
                    f'</div>'
                    f'<div class="dash-kpi-val">S/ {vendido_periodo:,.2f}</div>',
                    unsafe_allow_html=True,
                )
                st.markdown(
                    f'<div class="dash-kpi-sub" title="{html.escape(sub_k1)}">{html.escape(sub_k1)}</div>',
                    unsafe_allow_html=True,
                )
        with k2:
            with st.container(border=True, key="dash_kpi_card_2"):
                st.markdown(
                    f'<span class="dash-kpi-marker" style="display:none;"></span>'
                    f'<div class="dash-kpi-head">'
                    f'<span class="dash-kpi-title">Ganancia Limpia</span>'
                    f'<span class="dash-kpi-pill" style="background:#F1F8EC; color:#1D6517; border:1px solid #D4E8B8;">{margen_pct:.1f}% margen</span>'
                    f'</div>'
                    f'<div class="dash-kpi-val" style="color:#1D6517;">S/ {ganancia_limpia:,.2f}</div>',
                    unsafe_allow_html=True,
                )
                st.markdown(
                    '<div class="dash-kpi-sub">Utilidad neta descontando costo</div>',
                    unsafe_allow_html=True,
                )
        with k3:
            with st.container(border=True, key="dash_kpi_card_3"):
                st.markdown(
                    f'<span class="dash-kpi-marker" style="display:none;"></span>'
                    f'<div class="dash-kpi-head">'
                    f'<span class="dash-kpi-title">Por Cobrar (Fiados)</span>'
                    f'<span class="dash-kpi-pill" style="background:#FEF3C7; color:#B45309;">{num_clientes_fiado} vecinos</span>'
                    f'</div>'
                    f'<div class="dash-kpi-val" style="color:#D97706;">S/ {fiados_cobrar:,.2f}</div>',
                    unsafe_allow_html=True,
                )
                if st.button("Registrar abono →", key="btn_dash_ir_fiados"):
                    st.session_state._admin_vista_pendiente = "fiados"
                    st.rerun()
        with k4:
            with st.container(border=True, key="dash_kpi_card_4"):
                st.markdown(
                    f'<span class="dash-kpi-marker" style="display:none;"></span>'
                    f'<div class="dash-kpi-head">'
                    f'<span class="dash-kpi-title">Ticket Promedio</span>'
                    f'<span class="dash-kpi-pill" style="background:#F1F5F9; color:#475569;">Por boleta</span>'
                    f'</div>'
                    f'<div class="dash-kpi-val">S/ {ticket_prom:,.2f}</div>',
                    unsafe_allow_html=True,
                )
                st.markdown(
                    f'<div class="dash-kpi-sub">{num_ventas} ventas registradas</div>',
                    unsafe_allow_html=True,
                )

        st.markdown("<div style='height:0.75rem;'></div>", unsafe_allow_html=True)

        # 3. Fila de 2 Columnas: Dinero Cobrado vs. Pendiente + Curva de Ventas por Horario
        col_liq, col_curva = st.columns(2, gap="medium")
        with col_liq:
            with st.container(border=True):
                st.markdown(
                    '<div class="adm-outfit" style="font-size:1.05rem; font-weight:800; color:#054204;">🍩 Dinero Cobrado vs. Pendiente</div>'
                    '<div style="font-size:0.82rem; color:#4B5E4A; margin-bottom:0.6rem;">Desglose completo al 100% del período</div>',
                    unsafe_allow_html=True,
                )
                df_pedidos_dash = negocio.obtener_pedidos()
                pedidos_dash_all = df_pedidos_dash.to_dict(orient="records") if not df_pedidos_dash.empty else []
                reservado_web_periodo = round(
                    sum(
                        float(p.get("total", 0.0) or 0.0)
                        for p in pedidos_dash_all
                        if str(p.get("estado", "")).strip() == "Reservado" and _en_periodo(p.get("fecha_creacion"))
                    ),
                    2,
                )
                montos_liq = [efec_periodo, yape_periodo, fiado_periodo, reservado_web_periodo]
                pct_efec, pct_yape, pct_fiado, pct_web = _porcentajes_exactos_100(montos_liq)
                pct_cobrado = pct_efec + pct_yape

                liq_svg_b64 = _svg_donut_b64(
                    [
                        (efec_periodo, "#1D6517"),
                        (yape_periodo, "#79B425"),
                        (fiado_periodo, "#D97706"),
                        (reservado_web_periodo, "#64748B"),
                    ],
                    "INGRESO",
                    f"{pct_cobrado}%",
                    "Ya ingresado",
                    "#1D6517",
                )
                st.markdown(
                    f'<div class="dash-donut-wrap">'
                    f'<div style="flex:0 0 auto; display:flex; justify-content:center;">'
                    f'<img src="{liq_svg_b64}" alt="Dinero Cobrado vs. Pendiente" style="width:146px; height:146px;">'
                    f'</div>'
                    f'<div class="dash-liq-list">'
                    f'<div class="dash-liq-item" style="background:#E7EFE3; border:1px solid #C5DEC0;">'
                    f'<span style="color:#054204;"><span style="display:inline-block; width:10px; height:10px; border-radius:50%; background:#1D6517; margin-right:0.5rem;"></span>Efectivo ({pct_efec}%)</span>'
                    f'<span class="adm-outfit" style="color:#054204; font-weight:800;">S/ {efec_periodo:,.2f}</span>'
                    f'</div>'
                    f'<div class="dash-liq-item" style="background:#F1F8EC; border:1px solid #D4E8B8;">'
                    f'<span style="color:#054204;"><span style="display:inline-block; width:10px; height:10px; border-radius:50%; background:#79B425; margin-right:0.5rem;"></span>Yape ({pct_yape}%)</span>'
                    f'<span class="adm-outfit" style="color:#1D6517; font-weight:800;">S/ {yape_periodo:,.2f}</span>'
                    f'</div>'
                    f'<div class="dash-liq-item" style="background:#FEF3C7; border:1px solid #FDE68A;">'
                    f'<span style="color:#92400E;"><span style="display:inline-block; width:10px; height:10px; border-radius:50%; background:#D97706; margin-right:0.5rem;"></span>Fiado ({pct_fiado}%)</span>'
                    f'<span class="adm-outfit" style="color:#B45309; font-weight:800;">S/ {fiado_periodo:,.2f}</span>'
                    f'</div>'
                    f'<div class="dash-liq-item" style="background:#F1F5F9; border:1px solid #CBD5E1;">'
                    f'<span style="color:#334155;"><span style="display:inline-block; width:10px; height:10px; border-radius:50%; background:#64748B; margin-right:0.5rem;"></span>Web por recoger ({pct_web}%)</span>'
                    f'<span class="adm-outfit" style="color:#475569; font-weight:800;">S/ {reservado_web_periodo:,.2f}</span>'
                    f'</div>'
                    f'</div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )

        with col_curva:
            franjas_orden = ["8am", "10am", "12pm", "2pm", "4pm", "6pm", "8pm", "10pm"]
            montos_franja = {f: 0.0 for f in franjas_orden}
            conteos_franja = {f: 0 for f in franjas_orden}

            for v in ventas_periodo:
                hr = _extraer_hora_reg(v.get("fecha"))
                if hr < 10:
                    slot = "8am"
                elif hr < 12:
                    slot = "10am"
                elif hr < 14:
                    slot = "12pm"
                elif hr < 16:
                    slot = "2pm"
                elif hr < 18:
                    slot = "4pm"
                elif hr < 20:
                    slot = "6pm"
                elif hr < 22:
                    slot = "8pm"
                else:
                    slot = "10pm"
                montos_franja[slot] += float(v.get("total", 0.0) or 0.0)
                conteos_franja[slot] += 1

            promedio_hora = round(sum(montos_franja.values()) / len(franjas_orden), 2)
            datos_horas = [
                {
                    "franja": f,
                    "monto": round(montos_franja[f], 2),
                    "ventas": conteos_franja[f],
                    "promedio": promedio_hora,
                }
                for f in franjas_orden
            ]

            with st.container(border=True):
                st.markdown(
                    '<div style="display:flex; justify-content:space-between; align-items:flex-start; flex-wrap:wrap; gap:0.5rem; margin-bottom:0.35rem;">'
                    '<div>'
                    '<div class="adm-outfit" style="font-size:1.05rem; font-weight:800; color:#054204;">📈 Curva de Ventas por Horario</div>'
                    '<div style="font-size:0.82rem; color:#4B5E4A;">Pasa el cursor o toca los puntos para ver el detalle</div>'
                    '</div>'
                    '<div style="display:flex; align-items:center; gap:0.9rem; font-size:0.82rem; font-weight:700;">'
                    '<span style="color:#1D6517;">● Venta Real</span>'
                    '<span style="color:#79B425;">-- Promedio</span>'
                    '</div>'
                    '</div>',
                    unsafe_allow_html=True,
                )
                max_m = max([d["monto"] for d in datos_horas] + [promedio_hora, 10.0])
                y_top = round(max_m * 1.18, 2)
                base_h = alt.Chart(alt.Data(values=datos_horas)).encode(
                    x=alt.X(
                        "franja:O",
                        sort=franjas_orden,
                        title=None,
                        axis=alt.Axis(
                            labelAngle=0,
                            labelColor="#4B5E4A",
                            labelFontWeight="bold",
                            labelFontSize=11,
                            domain=False,
                            ticks=False,
                        ),
                    )
                )
                y_axis_h = alt.Y(
                    "monto:Q",
                    title=None,
                    scale=alt.Scale(domain=[0, y_top]),
                    axis=alt.Axis(
                        tickCount=3,
                        labelExpr="'S/' + format(datum.value, ',.0f')",
                        labelColor="#64748B",
                        labelFontSize=11,
                        gridColor="#E7EFE3",
                        gridDash=[4, 4],
                        domain=False,
                        ticks=False,
                    ),
                )
                area_h = base_h.mark_area(
                    interpolate="monotone",
                    color=alt.Gradient(
                        gradient="linear",
                        stops=[
                            alt.GradientStop(color="rgba(29, 101, 23, 0.02)", offset=0),
                            alt.GradientStop(color="rgba(121, 180, 37, 0.28)", offset=1),
                        ],
                        x1=1,
                        x2=1,
                        y1=1,
                        y2=0,
                    ),
                ).encode(y=y_axis_h)
                line_h = base_h.mark_line(interpolate="monotone", color="#1D6517", strokeWidth=3).encode(y="monto:Q")
                rule_h = (
                    alt.Chart(alt.Data(values=[{"promedio": promedio_hora}]))
                    .mark_rule(color="#79B425", strokeDash=[6, 4], strokeWidth=2)
                    .encode(y="promedio:Q")
                )
                pts_h = base_h.mark_point(
                    filled=True,
                    fill="#FFFFFF",
                    stroke="#1D6517",
                    strokeWidth=2.5,
                    size=80,
                ).encode(
                    y="monto:Q",
                    tooltip=[
                        alt.Tooltip("franja:O", title="Franja horaria"),
                        alt.Tooltip("monto:Q", title="Vendido (S/)", format=",.2f"),
                        alt.Tooltip("ventas:Q", title="Cantidad de ventas"),
                        alt.Tooltip("promedio:Q", title="Promedio horario (S/)", format=",.2f"),
                    ],
                )
                chart_horas = (
                    alt.layer(area_h, line_h, rule_h, pts_h)
                    .properties(height=215)
                    .configure_view(strokeWidth=0)
                )
                st.altair_chart(chart_horas, use_container_width=True)

        st.markdown("<div style='height:0.75rem;'></div>", unsafe_allow_html=True)

        # 4. Fila de 2 Columnas: Top 5 Productos Más Vendidos y Alertas de Reposición / FEFO
        col_top, col_alertas_stack = st.columns(2, gap="medium")
        with col_top:
            with st.container(border=True):
                st.markdown(
                    f'<div class="adm-outfit" style="font-size:1.05rem; font-weight:800; color:#054204;">🏆 Top 5 Productos Más Vendidos ({html.escape(etiqueta_per)})</div>'
                    f'<div style="font-size:0.82rem; color:#4B5E4A; margin-bottom:0.6rem;">Participación por rotación en mostrador</div>',
                    unsafe_allow_html=True,
                )
                top_agg = {}
                for v in ventas_periodo:
                    nom_p = str(v.get("nombre_producto") or "Producto").strip() or "Producto"
                    cant_p = int(v.get("cantidad", 0) or 0)
                    tot_p = float(v.get("total", 0.0) or 0.0)
                    if nom_p not in top_agg:
                        top_agg[nom_p] = {"nombre": nom_p, "unidades": 0, "ingresos": 0.0}
                    top_agg[nom_p]["unidades"] += cant_p
                    top_agg[nom_p]["ingresos"] += tot_p

                top5_lista = sorted(
                    top_agg.values(),
                    key=lambda x: (x["unidades"], x["ingresos"]),
                    reverse=True,
                )[:5]

                if not top5_lista:
                    st.info(f"Sin ventas registradas en el período ({etiqueta_per}).")
                else:
                    colores_top = ["#054204", "#1D6517", "#79B425", "#D97706", "#64748B"]
                    tot_u_top5 = sum(it["unidades"] for it in top5_lista)
                    pcts_top5 = _porcentajes_exactos_100([it["unidades"] for it in top5_lista])
                    segs_top = [(it["unidades"], colores_top[idx % len(colores_top)]) for idx, it in enumerate(top5_lista)]
                    top_svg_b64 = _svg_donut_b64(segs_top, "TOP 5", "100%", "Rotación", "#1D6517")

                    filas_html = []
                    for idx_t, it_t in enumerate(top5_lista):
                        c_dot = colores_top[idx_t % len(colores_top)]
                        pct_t = pcts_top5[idx_t]
                        filas_html.append(
                            f'<div class="dash-top-row">'
                            f'<span style="color:#054204; font-weight:600; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;">'
                            f'<span style="display:inline-block; width:9px; height:9px; border-radius:50%; background:{c_dot}; margin-right:0.45rem;"></span>'
                            f'{html.escape(it_t["nombre"])} <span style="color:#5C6F5B; font-weight:500;">({it_t["unidades"]} u.)</span></span>'
                            f'<span class="adm-outfit" style="color:#054204; font-weight:800; flex-shrink:0;">{pct_t}%</span>'
                            f'</div>'
                        )

                    lideres = [it["nombre"] for it in top5_lista[:2]]
                    pct_2 = sum(pcts_top5[:2])
                    nota_top = (
                        f"💡 <strong>{html.escape(' y '.join(lideres))}</strong> concentran el "
                        f"<strong>{pct_2}%</strong> de la rotación del Top 5."
                    )
                    st.markdown(
                        f'<div class="dash-donut-wrap">'
                        f'<div style="flex:0 0 auto; display:flex; justify-content:center;">'
                        f'<img src="{top_svg_b64}" alt="Top 5" style="width:146px; height:146px;">'
                        f'</div>'
                        f'<div style="flex:1 1 210px; min-width:190px;">{"".join(filas_html)}</div>'
                        f'</div>'
                        f'<div style="background:#E7EFE3; border:1px solid #C5DEC0; border-radius:10px; padding:0.5rem 0.75rem; margin-top:0.65rem; font-size:0.82rem; color:#054204;">'
                        f'{nota_top}'
                        f'</div>',
                        unsafe_allow_html=True,
                    )

        with col_alertas_stack:
            with st.container(border=True, key="dash_alert_card_urg"):
                st.markdown(
                    '<div style="display:flex; justify-content:space-between; align-items:center; gap:0.5rem;">'
                    '<span class="adm-outfit" style="font-size:1.02rem; font-weight:800; color:#054204;">🚚 Reposición Urgente al Proveedor</span>'
                    '<span class="adm-badge-urg">Acción hoy</span>'
                    '</div>'
                    '<div style="font-size:0.82rem; color:#4B5E4A; margin-bottom:0.45rem;">Productos por debajo de su stock mínimo (Punto de Reorden)</div>',
                    unsafe_allow_html=True,
                )
                if not lista_acabarse_base:
                    st.success("✅ Todos tus productos tienen buen stock por ahora.")
                else:
                    lista_urg_ord = sorted(
                        lista_acabarse_base,
                        key=lambda it: (
                            int(it.get("stock_actual", 0) or 0) / max(1, int(it.get("rop", 1) or 1)),
                            int(it.get("stock_actual", 0) or 0),
                        ),
                    )

                    def _html_filas_urg(items_urg: list) -> str:
                        bloques = []
                        for item_u in items_urg:
                            u_nom = str(item_u.get("nombre", "Producto")).strip()
                            u_stk = int(item_u.get("stock_actual", 0) or 0)
                            u_rop = max(1, int(item_u.get("rop", 1) or 1))
                            pct_u = min(100.0, max(0.0, (u_stk / u_rop) * 100.0))
                            bloques.append(
                                f'<div class="dash-alert-row">'
                                f'<div class="dash-alert-top">'
                                f'<span class="dash-alert-name" title="{html.escape(u_nom)}">{html.escape(u_nom)}</span>'
                                f'<span class="dash-alert-val" style="color:#BE123C;">{u_stk} / {u_rop} unid.</span>'
                                f'</div>'
                                f'<div class="dash-alert-track"><div class="dash-alert-fill" style="width:{pct_u:.1f}%; background:#DC2626;"></div></div>'
                                f'</div>'
                            )
                        return "".join(bloques)

                    st.session_state.setdefault("dash_urg_expandido", True)
                    if len(lista_urg_ord) > 4:
                        vis_urg = lista_urg_ord if st.session_state.dash_urg_expandido else lista_urg_ord[:4]
                        st.markdown(_html_filas_urg(vis_urg), unsafe_allow_html=True)
                        lbl_urg_btn = "No ver más" if st.session_state.dash_urg_expandido else f"Ver más ({len(lista_urg_ord) - 4} más)"
                        if st.button(lbl_urg_btn, key="btn_dash_urg_toggle"):
                            st.session_state.dash_urg_expandido = not st.session_state.dash_urg_expandido
                            st.rerun()
                    else:
                        st.markdown(_html_filas_urg(lista_urg_ord), unsafe_allow_html=True)

            st.markdown("<div style='height:0.65rem;'></div>", unsafe_allow_html=True)

            with st.container(border=True, key="dash_alert_card_fefo"):
                st.markdown(
                    '<div style="display:flex; justify-content:space-between; align-items:center; gap:0.5rem;">'
                    '<span class="adm-outfit" style="font-size:1.02rem; font-weight:800; color:#054204;">⏳ Semáforo de Perecibles (FEFO)</span>'
                    '<span class="adm-badge-fefo">Rotación rápida</span>'
                    '</div>'
                    '<div style="font-size:0.82rem; color:#4B5E4A; margin-bottom:0.45rem;">Lotes próximos a vencer con descuento automático activo</div>',
                    unsafe_allow_html=True,
                )
                df_vencer = resumen.get("lista_por_vencer")
                lista_vencer = (
                    df_vencer.to_dict(orient="records")
                    if (df_vencer is not None and not df_vencer.empty)
                    else []
                )
                if not lista_vencer:
                    st.success("✅ No hay productos próximos a vencer en los siguientes 10 días.")
                else:
                    lista_fefo_ord = sorted(
                        lista_vencer,
                        key=lambda it: int(it.get("dias_vencer", 0) or 0),
                    )

                    def _html_filas_fefo(items_fefo: list) -> str:
                        bloques = []
                        for item_v in items_fefo:
                            v_nom = str(item_v.get("nombre", "Producto")).strip()
                            v_dias = int(item_v.get("dias_vencer", 0) or 0)
                            v_txt = "Vence hoy • -20%" if v_dias == 0 else f"Vence en {v_dias} días • -20%"
                            pct_v = min(100.0, max(5.0, (v_dias / 10.0) * 100.0))
                            bloques.append(
                                f'<div class="dash-alert-row">'
                                f'<div class="dash-alert-top">'
                                f'<span class="dash-alert-name" title="{html.escape(v_nom)}">{html.escape(v_nom)}</span>'
                                f'<span class="dash-alert-val" style="color:#B45309;">{v_txt}</span>'
                                f'</div>'
                                f'<div class="dash-alert-track"><div class="dash-alert-fill" style="width:{pct_v:.1f}%; background:#D97706;"></div></div>'
                                f'</div>'
                            )
                        return "".join(bloques)

                    st.session_state.setdefault("dash_fefo_expandido", True)
                    if len(lista_fefo_ord) > 4:
                        vis_fefo = lista_fefo_ord if st.session_state.dash_fefo_expandido else lista_fefo_ord[:4]
                        st.markdown(_html_filas_fefo(vis_fefo), unsafe_allow_html=True)
                        lbl_fefo_btn = "No ver más" if st.session_state.dash_fefo_expandido else f"Ver más ({len(lista_fefo_ord) - 4} más)"
                        if st.button(lbl_fefo_btn, key="btn_dash_fefo_toggle"):
                            st.session_state.dash_fefo_expandido = not st.session_state.dash_fefo_expandido
                            st.rerun()
                    else:
                        st.markdown(_html_filas_fefo(lista_fefo_ord), unsafe_allow_html=True)

        st.markdown("<div style='height:0.75rem;'></div>", unsafe_allow_html=True)

        # 5. Fila de 2 Columnas: Inventario por Categoría y Stock Crítico (todos los períodos)
        def _acortar_etiqueta_palabras(texto: str, max_len: int = 20, usados: set = None) -> str:
            palabras = str(texto or "").strip().split()
            completo = " ".join(palabras) if palabras else "Sin nombre"
            if len(completo) <= max_len:
                cand = completo
            else:
                acum = []
                for pal in palabras:
                    prueba = " ".join(acum + [pal])
                    if len(prueba) <= max_len or not acum:
                        acum.append(pal)
                    else:
                        break
                base = " ".join(acum)
                cand = (base + "…") if len(base) < len(completo) else base
            if usados is not None:
                etiq = cand
                suf = 2
                while etiq in usados:
                    etiq = f"{cand} ({suf})"
                    suf += 1
                usados.add(etiq)
                return etiq
            return cand

        col_cat_fin, col_stk_crit = st.columns(2, gap="medium")
        with col_cat_fin:
            with st.container(border=True):
                st.markdown(
                    '<div class="adm-outfit" style="font-size:1.02rem; font-weight:800; color:#054204;">📦 Capital Invertido vs. Venta Potencial por Categoría (S/)</div>'
                    '<div style="font-size:0.8rem; color:#4B5E4A; margin-bottom:0.35rem;">Valor en tienda a costo vs. ingreso potencial al público</div>',
                    unsafe_allow_html=True,
                )
                df_fin_cat = negocio.obtener_resumen_financiero_categorias()
                if not df_fin_cat.empty:
                    usados_cat = set()
                    orden_cats = []
                    datos_cat_fin = []
                    for cat_idx, row_cf in df_fin_cat.iterrows():
                        cat_full = str(cat_idx).strip()
                        cat_corta = _acortar_etiqueta_palabras(cat_full, max_len=18, usados=usados_cat)
                        orden_cats.append(cat_corta)
                        datos_cat_fin.append({
                            "categoria_full": cat_full,
                            "categoria_corto": cat_corta,
                            "Serie": "Capital Invertido",
                            "Monto": round(float(row_cf.get("Capital_Invertido", 0.0) or 0.0), 2),
                        })
                        datos_cat_fin.append({
                            "categoria_full": cat_full,
                            "categoria_corto": cat_corta,
                            "Serie": "Venta Potencial",
                            "Monto": round(float(row_cf.get("Venta_Potencial", 0.0) or 0.0), 2),
                        })
                    chart_cat_fin = (
                        alt.Chart(alt.Data(values=datos_cat_fin))
                        .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
                        .encode(
                            x=alt.X(
                                "categoria_corto:N",
                                sort=orden_cats,
                                title=None,
                                axis=alt.Axis(
                                    labelAngle=-25,
                                    labelFontSize=11,
                                    labelColor="#054204",
                                    labelFontWeight="bold",
                                    labelLimit=145,
                                    labelOverlap=False,
                                    ticks=False,
                                    domain=False,
                                ),
                            ),
                            xOffset=alt.XOffset("Serie:N", sort=["Capital Invertido", "Venta Potencial"]),
                            y=alt.Y(
                                "Monto:Q",
                                title=None,
                                axis=alt.Axis(
                                    labelExpr="'S/' + format(datum.value, ',.0f')",
                                    labelColor="#64748B",
                                    labelFontSize=11,
                                    gridColor="#E7EFE3",
                                    gridDash=[4, 4],
                                    domain=False,
                                    ticks=False,
                                ),
                            ),
                            color=alt.Color(
                                "Serie:N",
                                sort=["Capital Invertido", "Venta Potencial"],
                                scale=alt.Scale(
                                    domain=["Capital Invertido", "Venta Potencial"],
                                    range=["#1D6517", "#79B425"],
                                ),
                                legend=alt.Legend(
                                    title=None,
                                    orient="top",
                                    direction="horizontal",
                                    labelColor="#054204",
                                    labelFontSize=11,
                                    symbolType="square",
                                    padding=2,
                                    offset=6,
                                ),
                            ),
                            tooltip=[
                                alt.Tooltip("categoria_full:N", title="Categoría"),
                                alt.Tooltip("Serie:N", title="Indicador"),
                                alt.Tooltip("Monto:Q", title="Monto (S/)", format=",.2f"),
                            ],
                        )
                        .properties(
                            height=365,
                            padding={"left": 14, "right": 12, "top": 8, "bottom": 12},
                        )
                        .configure_view(strokeWidth=0)
                    )
                    st.altair_chart(chart_cat_fin, use_container_width=True)
                else:
                    st.info("Sin inventario registrado por categoría.")

        with col_stk_crit:
            with st.container(border=True):
                st.markdown(
                    '<div class="adm-outfit" style="font-size:1.02rem; font-weight:800; color:#054204;">📉 Stock Crítico vs. Mínimo Recomendado (ROP)</div>'
                    '<div style="font-size:0.8rem; color:#4B5E4A; margin-bottom:0.35rem;">Productos por debajo del punto de reorden</div>',
                    unsafe_allow_html=True,
                )
                df_crit = negocio.obtener_comparativa_stock_critico()
                if not df_crit.empty:
                    crit_filas = []
                    for prod_idx, row_cr in df_crit.iterrows():
                        s_act = int(row_cr.get("Stock_Actual", 0) or 0)
                        s_rop = int(row_cr.get("Punto_Reorden_ROP", 0) or 0)
                        crit_filas.append((
                            s_act / max(1, s_rop),
                            s_act,
                            str(prod_idx).strip(),
                            s_rop,
                        ))
                    crit_filas.sort(key=lambda t: (t[0], t[1]))

                    usados_crit = set()
                    orden_crit = []
                    datos_crit = []
                    for _, s_act, prod_full, s_rop in crit_filas:
                        prod_corto = _acortar_etiqueta_palabras(prod_full, max_len=28, usados=usados_crit)
                        orden_crit.append(prod_corto)
                        datos_crit.append({
                            "producto_full": prod_full,
                            "producto_corto": prod_corto,
                            "Serie": "Stock Actual",
                            "Unidades": s_act,
                        })
                        datos_crit.append({
                            "producto_full": prod_full,
                            "producto_corto": prod_corto,
                            "Serie": "Mínimo (ROP)",
                            "Unidades": s_rop,
                        })

                    chart_crit = (
                        alt.Chart(alt.Data(values=datos_crit))
                        .mark_bar(cornerRadiusTopRight=4, cornerRadiusBottomRight=4)
                        .encode(
                            y=alt.Y(
                                "producto_corto:N",
                                sort=orden_crit,
                                title=None,
                                axis=alt.Axis(
                                    labelAngle=0,
                                    labelFontSize=11,
                                    labelColor="#054204",
                                    labelFontWeight="bold",
                                    labelLimit=230,
                                    labelPadding=8,
                                    ticks=False,
                                    domain=False,
                                ),
                            ),
                            yOffset=alt.YOffset("Serie:N", sort=["Stock Actual", "Mínimo (ROP)"]),
                            x=alt.X(
                                "Unidades:Q",
                                title=None,
                                axis=alt.Axis(
                                    labelColor="#64748B",
                                    labelFontSize=11,
                                    gridColor="#E7EFE3",
                                    gridDash=[4, 4],
                                    domain=False,
                                    ticks=False,
                                ),
                            ),
                            color=alt.Color(
                                "Serie:N",
                                sort=["Stock Actual", "Mínimo (ROP)"],
                                scale=alt.Scale(
                                    domain=["Stock Actual", "Mínimo (ROP)"],
                                    range=["#DC2626", "#D97706"],
                                ),
                                legend=alt.Legend(
                                    title=None,
                                    orient="top",
                                    direction="horizontal",
                                    labelColor="#054204",
                                    labelFontSize=11,
                                    symbolType="square",
                                    padding=2,
                                    offset=6,
                                ),
                            ),
                            tooltip=[
                                alt.Tooltip("producto_full:N", title="Producto"),
                                alt.Tooltip("Serie:N", title="Indicador"),
                                alt.Tooltip("Unidades:Q", title="Unidades", format=",.0f"),
                            ],
                        )
                        .properties(
                            height=max(365, len(orden_crit) * 38),
                            padding={"left": 12, "right": 16, "top": 8, "bottom": 8},
                        )
                        .configure_view(strokeWidth=0)
                    )
                    st.altair_chart(chart_crit, use_container_width=True)
                else:
                    st.success("✅ Todos tus productos tienen buen stock por encima de su ROP.")

        st.markdown("<div style='height:0.75rem;'></div>", unsafe_allow_html=True)

        # 6. Fila Adicional de 2 Columnas: Evolución por Día y Mes
        col_dia_sem, col_mes_ev = st.columns(2, gap="medium")
        with col_dia_sem:
            with st.container(border=True):
                st.markdown(
                    '<div class="adm-outfit" style="font-size:1.02rem; font-weight:800; color:#054204;">📅 Ingresos por Día de la Semana (S/)</div>'
                    '<div style="font-size:0.8rem; color:#4B5E4A; margin-bottom:0.5rem;">Histórico acumulado de lunes a domingo</div>',
                    unsafe_allow_html=True,
                )
                df_dia_sem = negocio.obtener_ventas_por_dia_semana()
                if not df_dia_sem.empty:
                    datos_dia_sem = [
                        {"dia": str(idx_d), "Ingresos": round(float(r_d.get("Ingresos_Soles", 0.0) or 0.0), 2)}
                        for idx_d, r_d in df_dia_sem.iterrows()
                    ]
                    chart_dia = (
                        alt.Chart(alt.Data(values=datos_dia_sem))
                        .mark_bar(color="#1D6517", cornerRadiusTopLeft=5, cornerRadiusTopRight=5)
                        .encode(
                            x=alt.X(
                                "dia:N",
                                sort=[d["dia"] for d in datos_dia_sem],
                                title=None,
                                axis=alt.Axis(labelAngle=0, labelColor="#054204", labelFontWeight="bold", labelFontSize=11, ticks=False, domain=False),
                            ),
                            y=alt.Y(
                                "Ingresos:Q",
                                title=None,
                                axis=alt.Axis(labelExpr="'S/' + format(datum.value, ',.0f')", labelColor="#64748B", labelFontSize=11, gridColor="#E7EFE3", gridDash=[4, 4], ticks=False, domain=False),
                            ),
                            tooltip=[
                                alt.Tooltip("dia:N", title="Día"),
                                alt.Tooltip("Ingresos:Q", title="Ingresos (S/)", format=",.2f"),
                            ],
                        )
                        .properties(height=280, padding={"left": 6, "right": 8, "top": 6, "bottom": 4})
                        .configure_view(strokeWidth=0)
                    )
                    st.altair_chart(chart_dia, use_container_width=True)
                else:
                    st.info("Aún no hay ventas registradas por día de la semana.")

        with col_mes_ev:
            with st.container(border=True):
                st.markdown(
                    '<div class="adm-outfit" style="font-size:1.02rem; font-weight:800; color:#054204;">📆 Evolución de Ventas por Mes (S/)</div>'
                    '<div style="font-size:0.8rem; color:#4B5E4A; margin-bottom:0.5rem;">Tendencia mensual acumulada</div>',
                    unsafe_allow_html=True,
                )
                df_mes_ev = negocio.obtener_ventas_por_mes()
                if not df_mes_ev.empty:
                    datos_mes_ev = [
                        {"mes": str(idx_m), "Ingresos": round(float(r_m.get("Ingresos_Soles", 0.0) or 0.0), 2)}
                        for idx_m, r_m in df_mes_ev.iterrows()
                    ]
                    chart_mes = (
                        alt.Chart(alt.Data(values=datos_mes_ev))
                        .mark_bar(color="#79B425", cornerRadiusTopLeft=5, cornerRadiusTopRight=5)
                        .encode(
                            x=alt.X(
                                "mes:N",
                                sort=[m["mes"] for m in datos_mes_ev],
                                title=None,
                                axis=alt.Axis(labelAngle=0, labelColor="#054204", labelFontWeight="bold", labelFontSize=11, ticks=False, domain=False),
                            ),
                            y=alt.Y(
                                "Ingresos:Q",
                                title=None,
                                axis=alt.Axis(labelExpr="'S/' + format(datum.value, ',.0f')", labelColor="#64748B", labelFontSize=11, gridColor="#E7EFE3", gridDash=[4, 4], ticks=False, domain=False),
                            ),
                            tooltip=[
                                alt.Tooltip("mes:N", title="Mes"),
                                alt.Tooltip("Ingresos:Q", title="Ingresos (S/)", format=",.2f"),
                            ],
                        )
                        .properties(height=280, padding={"left": 6, "right": 8, "top": 6, "bottom": 4})
                        .configure_view(strokeWidth=0)
                    )
                    st.altair_chart(chart_mes, use_container_width=True)
                else:
                    st.info("Aún no hay ventas registradas por mes.")

    def _render_vista_inventario():
        if st.session_state.msg_inv_auditoria is not None:
            tipo_msg, texto_msg = st.session_state.msg_inv_auditoria
            st.session_state.msg_inv_auditoria = None
            if tipo_msg == "success":
                st.success(texto_msg)
            else:
                st.error(texto_msg)

        df_panel = _cargar_panel_dueno()
        prods_recs = df_panel.to_dict(orient="records") if not df_panel.empty else []

        # 1. Formularios rápidos lado a lado: Reponer Compra y Cambiar Precio
        c_rep, c_prec = st.columns(2, gap="medium")
        with c_rep:
            with st.container(border=True):
                st.markdown("##### 📦 Anotar Compra / Reponer Mercadería")
                if not prods_recs:
                    st.info("Todavía no tienes productos registrados.")
                else:
                    codigos_list = [f"{r['codigo']} — {r['nombre']}" for r in prods_recs]
                    cod_rep_sel = st.selectbox("Producto comprado:", codigos_list, key="rep_cod_sel")
                    cod_rep_val = cod_rep_sel.split(" — ")[0].strip()
                    prod_rep = next(r for r in prods_recs if str(r["codigo"]).strip() == cod_rep_val)

                    unid_rep = str(prod_rep.get("unidad_compra") or "Caja / Saco").strip()
                    factor_rep = max(1, int(prod_rep.get("factor_conversion") or 1))
                    p_venta_rep = float(prod_rep.get("precio_venta_unit") or 0.0)
                    stk_actual_rep = int(prod_rep.get("stock_actual") or 0)
                    costo_paq_ref = max(0.10, float(prod_rep.get("costo_paquete") or 20.0))

                    st.caption(
                        f"Presentación: **{unid_rep}** ({factor_rep} unid.) • Stock: **{stk_actual_rep}** • Venta: **S/ {p_venta_rep:.2f} c/u**"
                    )
                    cr1, cr2 = st.columns(2)
                    with cr1:
                        cajas_rep = st.number_input(
                            f"Cantidad de {unid_rep}(s):",
                            min_value=1,
                            value=1,
                            step=1,
                            key="rep_cajas",
                        )
                    with cr2:
                        costo_rep = st.number_input(
                            f"Costo por {unid_rep} (S/):",
                            min_value=0.10,
                            value=costo_paq_ref,
                            step=1.0,
                            format="%.2f",
                            key=f"rep_costo_{cod_rep_val}",
                        )

                    unid_ingresan = int(cajas_rep) * factor_rep
                    total_invertido = int(cajas_rep) * float(costo_rep)
                    costo_unit_nuevo = float(costo_rep) / factor_rep
                    ganancia_unit_nueva = p_venta_rep - costo_unit_nuevo
                    color_gan = "#1D6517" if ganancia_unit_nueva > 0 else "#BE123C"
                    bg_gan = "#E7EFE3" if ganancia_unit_nueva > 0 else "#FFF1F2"
                    bdr_gan = "#C5DEC0" if ganancia_unit_nueva > 0 else "#FECDD3"
                    aviso_gan = (
                        f"Ganas <strong>S/ {ganancia_unit_nueva:.2f}</strong> por unidad"
                        if ganancia_unit_nueva > 0
                        else f"⚠️ Pierdes S/ {abs(ganancia_unit_nueva):.2f} por unidad — sube el precio"
                    )
                    st.markdown(
                        f'<div style="background:{bg_gan}; border:1px solid {bdr_gan}; border-radius:10px; padding:0.65rem 0.8rem; margin:0.4rem 0 0.7rem 0; color:{color_gan}; font-size:0.88rem;">'
                        f'Ingresan <strong>{unid_ingresan} unid.</strong> • Total: <strong>S/ {total_invertido:.2f}</strong> (S/ {costo_unit_nuevo:.2f} c/u)<br>{aviso_gan}'
                        f'</div>',
                        unsafe_allow_html=True,
                    )
                    if st.button("📦 Guardar Compra y Sumar Stock", type="primary", key="btn_rep_submit", use_container_width=True):
                        try:
                            nuevo_stk, alerta_m = negocio.registrar_compra_mercaderia(cod_rep_val, int(cajas_rep), float(costo_rep))
                            st.cache_data.clear()
                            st.session_state.msg_inv_auditoria = (
                                "success",
                                f"✅ Listo: ahora tienes {nuevo_stk} unidades de {prod_rep['nombre']}. {alerta_m}",
                            )
                            st.session_state.edit_form_ver += 1
                            st.rerun()
                        except Exception as e:
                            st.error(f"Error al guardar la compra: {e}")

        with c_prec:
            with st.container(border=True):
                st.markdown("##### 🏷️ Cambiar Precio al Público")
                if not prods_recs:
                    st.info("Sin productos registrados.")
                else:
                    codigos_prec_list = [f"{r['codigo']} — {r['nombre']}" for r in prods_recs]
                    cod_prec_sel = st.selectbox("Producto a modificar:", codigos_prec_list, key="prec_cod_sel")
                    cod_prec_val = cod_prec_sel.split(" — ")[0].strip()
                    prod_match = next(r for r in prods_recs if str(r["codigo"]).strip() == cod_prec_val)

                    costo_u_ref = float(prod_match.get("costo_unitario") or 0.0)
                    precio_act_ref = max(0.10, float(prod_match.get("precio_venta_unit") or 0.10))

                    nuevo_p_val = st.number_input(
                        "Nuevo Precio por Unidad (S/):",
                        min_value=0.10,
                        value=precio_act_ref,
                        step=0.20,
                        format="%.2f",
                        key=f"prec_val_{cod_prec_val}",
                    )
                    gan_p = float(nuevo_p_val) - costo_u_ref
                    margen_est = ((gan_p / float(nuevo_p_val)) * 100.0) if float(nuevo_p_val) > 0 else 0.0
                    st.info(
                        f"Costo unitario: **S/ {costo_u_ref:.2f}** • Ganancia estimada: **S/ {gan_p:.2f}** ({margen_est:.1f}%)"
                    )
                    if st.button("💾 Actualizar Precio", type="primary", key="btn_prec_submit", use_container_width=True):
                        try:
                            negocio.cambiar_precio_publico(cod_prec_val, float(nuevo_p_val))
                            st.cache_data.clear()
                            st.session_state.msg_inv_auditoria = (
                                "success",
                                f"✅ Precio de {prod_match['nombre']} actualizado a S/ {float(nuevo_p_val):.2f}.",
                            )
                            st.session_state.edit_form_ver += 1
                            st.rerun()
                        except Exception as e:
                            st.error(f"Error: {e}")

        st.markdown("<div style='height:0.65rem;'></div>", unsafe_allow_html=True)

        # 2. Expanders: Crear Producto Nuevo, Editar Producto Existente, Excel (.xlsx)
        ver_new = st.session_state.new_form_ver
        with st.expander("➕ Crear Producto Nuevo", expanded=False):
            st.caption("Registra un producto nuevo que recién vas a vender en tu bodega.")
            codigo_sugerido = negocio.sugerir_siguiente_codigo()

            c_n1, c_n2, c_n3 = st.columns([2, 4, 3])
            with c_n1:
                cod_new = st.text_input("Código *", value=codigo_sugerido, key=f"new_prod_cod_{ver_new}")
            with c_n2:
                nom_new = st.text_input("Nombre del Producto *", placeholder="Ej: Arroz Extra Costeño 1kg", key=f"new_prod_nom_{ver_new}")
            with c_n3:
                cat_new = st.selectbox("Categoría *", CATEGORIAS_OFICIALES, key=f"new_prod_cat_{ver_new}")

            cod_new_limpio = cod_new.strip()
            prod_ya_existe = _obtener_producto_por_codigo_cache(cod_new_limpio) if cod_new_limpio else None
            if prod_ya_existe is not None:
                st.warning(
                    f"⚠️ El código '{cod_new_limpio}' ya existe ({prod_ya_existe.get('nombre', '')}). "
                    "Usa '✏️ Editar Producto Existente' para cambiarlo."
                )

            c_n4, c_n5, c_n6 = st.columns(3)
            with c_n4:
                prov_new = st.text_input("Proveedor", value="Distribuidor General", key=f"new_prod_prov_{ver_new}")
            with c_n5:
                unid_new = st.text_input("Unidad de compra", value="Unidad", placeholder="Caja, Saco, Paquete", key=f"new_prod_unid_{ver_new}")
            with c_n6:
                factor_new = st.number_input("Unidades por paquete *", min_value=1, value=1, step=1, key=f"new_prod_factor_{ver_new}")

            c_n7, c_n8, c_n9 = st.columns(3)
            with c_n7:
                costo_new = st.number_input("Costo del paquete (S/) *", min_value=0.01, value=10.00, step=1.00, format="%.2f", key=f"new_prod_costo_{ver_new}")
            with c_n8:
                precio_new = st.number_input("Precio venta unit. (S/) *", min_value=0.01, value=12.00, step=0.50, format="%.2f", key=f"new_prod_precio_{ver_new}")
            with c_n9:
                stock_act_new = st.number_input("Stock inicial *", min_value=0, value=10, step=1, key=f"new_prod_stock_act_{ver_new}")

            c_n10, c_n11, c_n12 = st.columns(3)
            with c_n10:
                stock_min_new = st.number_input("Stock mínimo", min_value=0, value=2, step=1, key=f"new_prod_stock_min_{ver_new}")
            with c_n11:
                venc_new = st.date_input("Fecha de Vencimiento *", key=f"new_prod_venc_{ver_new}")
            with c_n12:
                img_new = st.text_input("Foto (URL opcional)", placeholder="https://...", key=f"new_prod_img_{ver_new}")

            if st.button(
                "💾 Guardar Producto Nuevo",
                type="primary",
                use_container_width=True,
                disabled=(prod_ya_existe is not None),
                key="btn_registrar_prod_nuevo",
            ):
                if not cod_new_limpio:
                    st.error("El código del producto es obligatorio.")
                elif not nom_new.strip():
                    st.error("El nombre del producto es obligatorio.")
                elif _obtener_producto_por_codigo_cache(cod_new_limpio) is not None:
                    st.warning(f"⚠️ El código '{cod_new_limpio}' ya existe en tu tienda.")
                else:
                    datos_nuevo = {
                        "codigo": cod_new_limpio,
                        "nombre": nom_new.strip(),
                        "categoria": cat_new,
                        "unidad_compra": unid_new.strip() or "Unidad",
                        "factor_conversion": int(factor_new),
                        "costo_paquete": float(costo_new),
                        "precio_venta_unit": float(precio_new),
                        "stock_actual": int(stock_act_new),
                        "stock_minimo": int(stock_min_new) if stock_min_new > 0 else None,
                        "fecha_vencimiento": venc_new,
                        "proveedor": prov_new.strip() or "Distribuidor General",
                        "imagen_url": img_new.strip(),
                    }
                    _dialog_confirmar_creacion(datos_nuevo)

        ver_edit = st.session_state.edit_form_ver
        with st.expander("✏️ Editar Producto Existente", expanded=False):
            busq_edit = st.text_input(
                "Buscar producto por nombre o código:",
                placeholder="Ej: Leche, P001, arroz...",
                key="edit_busqueda_prod",
            )
            df_coinc = _buscar_productos_coincidencias_cache(busq_edit)
            if df_coinc.empty:
                st.info("No se encontraron productos con ese nombre o código.")
            else:
                coinc_recs = df_coinc.to_dict(orient="records")
                opciones_edit = [f"{r['codigo']} — {r['nombre']}" for r in coinc_recs]
                sel_edit = st.selectbox("Elige el producto:", opciones_edit, key="edit_select_prod")
                cod_edit_sel = sel_edit.split(" — ")[0].strip()
                prod_sel = _obtener_producto_por_codigo_cache(cod_edit_sel)

                if prod_sel is not None:
                    suf = f"{cod_edit_sel}_{ver_edit}"
                    cat_actual = prod_sel.get("categoria", "")
                    idx_cat = CATEGORIAS_OFICIALES.index(cat_actual) if cat_actual in CATEGORIAS_OFICIALES else 0

                    c_e1, c_e2, c_e3 = st.columns([2, 4, 3])
                    with c_e1:
                        st.text_input("Código", value=prod_sel["codigo"], disabled=True, key=f"edit_cod_{suf}")
                    with c_e2:
                        nom_edit = st.text_input("Nombre del Producto *", value=prod_sel["nombre"], key=f"edit_nom_{suf}")
                    with c_e3:
                        cat_edit = st.selectbox("Categoría *", CATEGORIAS_OFICIALES, index=idx_cat, key=f"edit_cat_{suf}")

                    c_e4, c_e5, c_e6 = st.columns(3)
                    with c_e4:
                        prov_edit = st.text_input("Proveedor", value=prod_sel.get("proveedor") or "Distribuidor General", key=f"edit_prov_{suf}")
                    with c_e5:
                        unid_edit = st.text_input("Unidad de compra", value=prod_sel.get("unidad_compra") or "Unidad", key=f"edit_unid_{suf}")
                    with c_e6:
                        factor_edit = st.number_input("Unidades por paquete *", min_value=1, value=max(1, int(prod_sel.get("factor_conversion", 1))), step=1, key=f"edit_factor_{suf}")

                    c_e7, c_e8, c_e9 = st.columns(3)
                    with c_e7:
                        costo_edit = st.number_input("Costo del paquete (S/) *", min_value=0.01, value=max(0.01, float(prod_sel.get("costo_paquete", 1.0))), step=0.50, format="%.2f", key=f"edit_costo_{suf}")
                    with c_e8:
                        precio_edit = st.number_input("Precio venta unit. (S/) *", min_value=0.01, value=max(0.01, float(prod_sel.get("precio_venta_unit", 1.5))), step=0.20, format="%.2f", key=f"edit_precio_{suf}")
                    with c_e9:
                        stock_act_edit = st.number_input("Stock actual *", min_value=0, value=max(0, int(prod_sel.get("stock_actual", 0))), step=1, key=f"edit_stock_act_{suf}")

                    c_e10, c_e11, c_e12 = st.columns(3)
                    with c_e10:
                        stock_min_edit = st.number_input("Stock mínimo", min_value=0, value=max(0, int(prod_sel.get("stock_minimo", 2))), step=1, key=f"edit_stock_min_{suf}")
                    with c_e11:
                        fecha_pre = _parsear_fecha_segura(prod_sel.get("fecha_vencimiento", ""))
                        venc_edit = st.date_input("Fecha de Vencimiento *", value=fecha_pre, key=f"edit_venc_{suf}")
                    with c_e12:
                        img_edit = st.text_input("Foto (URL opcional)", value=prod_sel.get("imagen_url") or "", key=f"edit_img_{suf}")

                    if st.button("💾 Guardar Cambios", type="primary", use_container_width=True, key="btn_guardar_cambios_prod"):
                        if not nom_edit.strip():
                            st.error("El nombre del producto no puede estar vacío.")
                        else:
                            datos_edit = {
                                "codigo": cod_edit_sel,
                                "nombre": nom_edit.strip(),
                                "categoria": cat_edit,
                                "unidad_compra": unid_edit.strip() or "Unidad",
                                "factor_conversion": int(factor_edit),
                                "costo_paquete": float(costo_edit),
                                "precio_venta_unit": float(precio_edit),
                                "stock_actual": int(stock_act_edit),
                                "stock_minimo": int(stock_min_edit) if stock_min_edit > 0 else None,
                                "fecha_vencimiento": venc_edit,
                                "proveedor": prov_edit.strip() or "Distribuidor General",
                                "imagen_url": img_edit.strip(),
                            }
                            _dialog_confirmar_actualizacion(prod_sel, datos_edit)

        abrir_excel = bool(st.session_state.pop("abrir_excel_inv", False))
        with st.expander("📥 Subir o Descargar Lista en Excel (.xlsx)", expanded=abrir_excel):
            st.markdown("Descarga el formato oficial en blanco o sube tu Excel actualizado para cargar productos de forma masiva:")
            c_desc, c_sub = st.columns(2)
            with c_desc:
                excel_semilla_bytes = negocio.generar_excel_semilla()
                st.download_button(
                    label="📥 Descargar Formato Excel (.xlsx)",
                    data=excel_semilla_bytes,
                    file_name="inventario_minimarket_marthita.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True,
                )
            with c_sub:
                archivo_excel = st.file_uploader("Subir archivo Excel (.xlsx):", type=["xlsx"], key="file_up_excel")
                if archivo_excel is not None:
                    if st.button("🚀 Subir y Actualizar Lista", type="primary", use_container_width=True, key="btn_up_excel_inv"):
                        try:
                            res_proc = negocio.procesar_excel_inventario(archivo_excel.getvalue())
                            st.cache_data.clear()
                            st.session_state.msg_inv_auditoria = (
                                "success",
                                f"✅ Lista actualizada: {res_proc['procesados']} filas leídas, "
                                f"{res_proc['corregidos']} corregidas.",
                            )
                            st.rerun()
                        except Exception as e:
                            st.error(f"Error al leer el archivo Excel: {e}")

        st.markdown("<div style='height:0.65rem;'></div>", unsafe_allow_html=True)

        # 3. Buscador + filtro por categoría sobre tabla completa
        with st.container(border=True):
            st.markdown("##### 📋 Catálogo Completo de Mercadería")
            if not prods_recs:
                st.info("Tu lista de mercadería está vacía.")
            else:
                cats_disp = ["Todas"] + sorted({str(r.get("categoria", "")).strip() for r in prods_recs if str(r.get("categoria", "")).strip()})
                cf1, cf2 = st.columns([2.5, 1.3])
                with cf1:
                    inv_busq = st.text_input("Buscar en inventario:", placeholder="Nombre, código o proveedor...", key="inv_tabla_busq")
                with cf2:
                    inv_cat = st.selectbox("Filtrar por categoría:", cats_disp, key="inv_tabla_cat")

                q_inv = inv_busq.strip().lower()
                filtrados_inv = []
                for r in prods_recs:
                    if inv_cat != "Todas" and str(r.get("categoria", "")).strip() != inv_cat:
                        continue
                    if q_inv:
                        txt_comp = f"{r.get('codigo', '')} {r.get('nombre', '')} {r.get('proveedor', '')}".lower()
                        if q_inv not in txt_comp:
                            continue
                    filtrados_inv.append({
                        "Código": r.get("codigo", ""),
                        "Producto": r.get("nombre", ""),
                        "Categoría": r.get("categoria", ""),
                        "Stock": int(r.get("stock_actual", 0) or 0),
                        "ROP": int(r.get("rop", 0) or 0),
                        "Costo c/u (S/)": round(float(r.get("costo_unitario", 0.0) or 0.0), 2),
                        "Precio (S/)": round(float(r.get("precio_venta_unit", 0.0) or 0.0), 2),
                        "Margen (%)": round(float(r.get("margen_pct", 0.0) or 0.0), 1),
                        "Vence el": r.get("fecha_vencimiento", ""),
                        "Estado": r.get("estado_stock", ""),
                        "Proveedor": r.get("proveedor", ""),
                    })

                if not filtrados_inv:
                    st.info("No hay productos que coincidan con el filtro seleccionado.")
                else:
                    st.dataframe(filtrados_inv, use_container_width=True, hide_index=True)

        st.markdown("<div style='height:0.65rem;'></div>", unsafe_allow_html=True)

        # 4. Historial reversible de cambios
        with st.container(border=True):
            st.markdown("##### 🕘 Historial Reversible de Cambios")
            df_hist = negocio.obtener_historial_cambios()
            if df_hist.empty:
                st.info("Aún no hay cambios guardados en el historial.")
            else:
                registros_hist = list(reversed(df_hist.to_dict(orient="records")))
                for h_row in registros_hist:
                    c_id = int(h_row["id"])
                    c_fecha = str(h_row.get("fecha", ""))
                    c_cod = str(h_row.get("codigo_producto", ""))
                    c_nom = str(h_row.get("nombre_producto", ""))
                    c_acc = str(h_row.get("accion", ""))
                    c_res = str(h_row.get("resumen_cambio", ""))
                    es_revertido = int(h_row.get("revertido", 0)) != 0

                    badge_rev = (
                        '<span style="background:#F1F5F9; color:#64748B; padding:2px 8px; border-radius:6px; font-size:0.78rem; font-weight:700;">Deshecho</span>'
                        if es_revertido
                        else '<span style="background:#E7EFE3; color:#1D6517; padding:2px 8px; border-radius:6px; font-size:0.78rem; font-weight:700;">Activo</span>'
                    )
                    col_h_info, col_h_btn = st.columns([5, 1.4], vertical_alignment="center")
                    with col_h_info:
                        st.markdown(
                            f'<div style="background:#F8FAF7; border:1px solid #DCE5D8; border-radius:10px; padding:0.65rem 0.85rem; margin-bottom:0.35rem;">'
                            f'<div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px;">'
                            f'<span style="color:#054204;"><strong>#{c_id} • {html.escape(c_acc)}</strong> — <code>{html.escape(c_cod)}</code> {html.escape(c_nom)}</span>'
                            f'{badge_rev}'
                            f'</div>'
                            f'<div style="font-size:0.85rem; color:#4B5E4A; margin-top:0.2rem;">{html.escape(c_res)}</div>'
                            f'<div style="font-size:0.76rem; color:#64748B; margin-top:0.15rem;">📅 {html.escape(c_fecha)}</div>'
                            f'</div>',
                            unsafe_allow_html=True,
                        )
                    with col_h_btn:
                        if not es_revertido:
                            if st.button("↩️ Deshacer", key=f"btn_rev_cambio_{c_id}", use_container_width=True):
                                _dialog_confirmar_reversion(h_row)
                        else:
                            st.button("Deshecho", disabled=True, key=f"btn_rev_dis_{c_id}", use_container_width=True)

    def _render_vista_fiados():
        if st.session_state.msg_fiado_admin is not None:
            st.success(st.session_state.msg_fiado_admin)
            st.session_state.msg_fiado_admin = None

        c_cons, c_abon = st.columns(2, gap="medium")

        # 1. Consulta de saldo y boletas fiadas por DNI o celular
        with c_cons:
            with st.container(border=True):
                st.markdown("##### 🔍 Consultar Saldo y Boletas Fiadas")
                c_cdni, c_cbtn = st.columns([2.4, 1.1], vertical_alignment="bottom")
                with c_cdni:
                    dni_cons_admin = st.text_input(
                        "DNI del cliente (8 dígitos):",
                        max_chars=8,
                        placeholder="Ej: 12345678",
                        key="admin_cons_dni",
                    )
                with c_cbtn:
                    btn_cons_admin = st.button("Buscar Saldo", type="primary", use_container_width=True, key="btn_admin_cons_dni")

                if btn_cons_admin:
                    dni_adm_limpio = dni_cons_admin.strip()
                    if not (len(dni_adm_limpio) == 8 and dni_adm_limpio.isdigit()):
                        st.warning("Ingresa un DNI válido de exactamente 8 dígitos numéricos.")
                    else:
                        info_f = negocio.consultar_fiado(dni_adm_limpio)
                        if info_f is not None:
                            deuda_act = float(info_f["deuda_actual"])
                            lim_cred = float(info_f["limite_credito"])
                            disp_cred = max(0.0, lim_cred - deuda_act)
                            st.markdown(
                                f'<div style="background:#FFFBEB; border:1px solid #FDE68A; border-left:4px solid #D97706; border-radius:10px; padding:0.75rem 0.9rem; margin:0.5rem 0;">'
                                f'<div style="font-weight:800; color:#054204;">👤 {html.escape(str(info_f.get("nombre", "")))} (DNI {html.escape(str(info_f.get("dni", "")))})</div>'
                                f'<div style="font-size:0.92rem; margin-top:0.25rem;">Deuda pendiente: <strong style="color:#D97706;">S/ {deuda_act:.2f}</strong> • Límite: S/ {lim_cred:.2f} • Disponible: <strong style="color:#1D6517;">S/ {disp_cred:.2f}</strong></div>'
                                f'</div>',
                                unsafe_allow_html=True,
                            )
                            hist_f = info_f.get("historial_compras") or []
                            if hist_f:
                                with st.expander(f"🧾 Boletas fiadas ({len(hist_f)})", expanded=True):
                                    for cf in hist_f:
                                        st.markdown(
                                            f"- **{cf.get('numero_boleta', '-')}** ({cf.get('fecha', '-')}) — {cf.get('detalle', '')} — **S/ {float(cf.get('total', 0.0)):.2f}**"
                                        )
                            else:
                                st.info("Sin boletas fiadas registradas todavía.")
                        else:
                            st.info("No se encontró cuenta de fiado con ese DNI.")

        # 2. Registrar Abono de Fiado (con medio de pago visual en session_state y abonar_fiado de 3 params)
        with c_abon:
            with st.container(border=True):
                st.markdown("##### 💳 Registrar Abono de Fiado")
                ca1, ca2 = st.columns(2)
                with ca1:
                    abono_dni = st.text_input("DNI del Cliente *", max_chars=8, placeholder="8 dígitos", key="abono_dni_input")
                with ca2:
                    abono_nom = st.text_input("Nombre del Cliente (opcional)", placeholder="Ej: Rosa Pérez", key="abono_nom_input")

                ca3, ca4 = st.columns([1.0, 1.35], vertical_alignment="bottom")
                with ca3:
                    abono_monto = st.number_input("Monto a abonar (S/) *", min_value=0.50, value=10.0, step=1.0, format="%.2f", key="abono_monto_input")
                with ca4:
                    medio_abono_turno = st.radio(
                        "Medio de pago del abono",
                        ["Efectivo", "Yape"],
                        horizontal=True,
                        key="abono_metodo_turno",
                    )

                if st.button("📥 Guardar Abono", type="primary", use_container_width=True, key="btn_abono_submit"):
                    if not abono_dni.strip():
                        st.warning("Debes ingresar el DNI del cliente.")
                    else:
                        try:
                            nueva_deuda = negocio.abonar_fiado(
                                abono_dni.strip(),
                                abono_nom.strip(),
                                float(abono_monto),
                            )
                            st.cache_data.clear()
                            st.session_state.msg_fiado_admin = (
                                f"✅ Abono de S/ {float(abono_monto):.2f} ({medio_abono_turno}) registrado. "
                                f"Nueva deuda de {abono_dni.strip()}: S/ {float(nueva_deuda):.2f}"
                            )
                            st.rerun()
                        except Exception as e:
                            st.error(f"Error al anotar abono: {e}")

        st.markdown("<div style='height:0.65rem;'></div>", unsafe_allow_html=True)

        # 3. Tabla de Clientes con Compras Registradas
        with st.container(border=True):
            st.markdown("##### 👥 Clientes con Compras Registradas")
            df_clientes = negocio.obtener_historial_clientes()
            if df_clientes.empty:
                st.info("Aún no se registran compras asociadas a clientes.")
            else:
                clientes_tabla = [
                    {
                        "Cliente": r.get("cliente_nombre", ""),
                        "DNI": r.get("cliente_dni", "") or "-",
                        "Teléfono": r.get("telefono", "") or "-",
                        "Compras": int(r.get("cantidad_compras", 0) or 0),
                        "Total Acumulado (S/)": round(float(r.get("monto_total", 0.0) or 0.0), 2),
                        "Última Compra": r.get("ultima_fecha_compra", ""),
                    }
                    for r in df_clientes.to_dict(orient="records")
                ]
                st.dataframe(clientes_tabla, use_container_width=True, hide_index=True)

        st.markdown("<div style='height:0.65rem;'></div>", unsafe_allow_html=True)

        # 4. Expanders finales: Boletas Emitidas, Merma y Simulador / Compra Óptima
        with st.expander("🧾 Historial de Boletas Emitidas", expanded=False):
            df_boletas = negocio.obtener_boletas()
            if df_boletas.empty:
                st.info("Aún no se han emitido boletas.")
            else:
                boletas_recs = list(reversed(df_boletas.to_dict(orient="records")))
                bol_tabla = [
                    {
                        "Boleta": b.get("numero_boleta", ""),
                        "Fecha": b.get("fecha", ""),
                        "Cliente": b.get("cliente_nombre", "Cliente General"),
                        "DNI": b.get("cliente_dni", "") or "-",
                        "Forma de pago": b.get("metodo_pago", ""),
                        "Canal": b.get("origen", ""),
                        "Total (S/)": round(float(b.get("total", 0.0) or 0.0), 2),
                    }
                    for b in boletas_recs
                ]
                st.dataframe(bol_tabla, use_container_width=True, hide_index=True)

                opciones_bol = [
                    f"{b.get('numero_boleta', '')} — {b.get('cliente_nombre', 'Cliente General')} | S/ {float(b.get('total', 0.0)):.2f} ({b.get('fecha', '')})"
                    for b in boletas_recs
                ]
                sel_bol_lbl = st.selectbox("Elige una boleta para ver detalle y descargar:", opciones_bol, key="sel_boleta_detalle")
                bol_sel = boletas_recs[opciones_bol.index(sel_bol_lbl)]

                c_bd, c_bdl = st.columns([3, 1.3], vertical_alignment="top")
                with c_bd:
                    items_bol = _parsear_items_boleta(bol_sel.get("items_json"))
                    items_bol_html = "".join(
                        f"<li>{int(it.get('cantidad', 1))}x {html.escape(str(it.get('nombre', it.get('codigo', ''))))} — S/ {float(it.get('precio_unit', 0.0)):.2f} c/u</li>"
                        for it in items_bol
                        if isinstance(it, dict)
                    )
                    st.markdown(
                        f'<div style="background:#F8FAF7; border:1px solid #DCE5D8; border-radius:10px; padding:0.85rem;">'
                        f'<div style="font-weight:800; color:#054204;">Boleta {html.escape(str(bol_sel.get("numero_boleta", "")))}</div>'
                        f'<div style="font-size:0.86rem; color:#4B5E4A; margin-top:0.2rem;">'
                        f'👤 <strong>Cliente:</strong> {html.escape(str(bol_sel.get("cliente_nombre", "Cliente General")))} '
                        f'| DNI: <strong>{html.escape(str(bol_sel.get("cliente_dni", "") or "-"))}</strong><br>'
                        f'💳 <strong>Pago:</strong> {html.escape(str(bol_sel.get("metodo_pago", "")))} '
                        f'| 🏷️ <strong>Canal:</strong> {html.escape(str(bol_sel.get("origen", "")))} '
                        f'| 📅 {html.escape(str(bol_sel.get("fecha", "")))}'
                        f'</div>'
                        f'<ul style="margin:0.45rem 0; padding-left:1.2rem; font-size:0.88rem; color:#054204;">{items_bol_html or "<li>Sin detalle</li>"}</ul>'
                        f'<div class="adm-outfit" style="font-weight:800; color:#1D6517;">Total: S/ {float(bol_sel.get("total", 0.0)):.2f}</div>'
                        f'</div>',
                        unsafe_allow_html=True,
                    )
                with c_bdl:
                    num_b = str(bol_sel.get("numero_boleta", "boleta"))
                    st.download_button(
                        label=f"⬇️ Descargar {num_b}",
                        data=_generar_texto_boleta(bol_sel),
                        file_name=f"{num_b}.txt",
                        mime="text/plain",
                        use_container_width=True,
                        key=f"btn_dl_bol_{num_b}",
                    )

        with st.expander("🗑️ Anotar Producto Dañado o Vencido (Merma)", expanded=False):
            df_panel_m = _cargar_panel_dueno()
            if df_panel_m.empty:
                st.info("No hay productos registrados en el inventario.")
            else:
                prods_m = df_panel_m.to_dict(orient="records")
                opciones_merm = [f"{r['codigo']} — {r['nombre']}" for r in prods_m]
                cod_merm_sel = st.selectbox("Producto:", opciones_merm, key="merm_cod_sel")
                cod_merm_val = cod_merm_sel.split(" — ")[0].strip()
                prod_merm = next(r for r in prods_m if str(r["codigo"]).strip() == cod_merm_val)
                stock_merm = max(0, int(prod_merm.get("stock_actual") or 0))

                cm1, cm2 = st.columns(2)
                with cm1:
                    cant_merm = st.number_input(
                        "¿Cuántas unidades se perdieron?:",
                        min_value=1,
                        max_value=max(1, stock_merm),
                        value=1,
                        step=1,
                        key="merm_cant",
                    )
                with cm2:
                    motivo_merm = st.selectbox(
                        "Motivo:",
                        ["Vencido", "Dañado / Roto", "Deterioro", "Robo / Pérdida", "Otro"],
                        key="merm_motivo",
                    )
                st.caption(f"Stock disponible actual: {stock_merm} unid.")
                if st.button("🗑️ Anotar Pérdida (Merma)", key="btn_merm_submit", use_container_width=True, disabled=(stock_merm <= 0)):
                    try:
                        perdida = negocio.reportar_merma_producto(cod_merm_val, int(cant_merm), motivo_merm)
                        st.cache_data.clear()
                        st.session_state.msg_fiado_admin = (
                            f"✅ Merma anotada en {cod_merm_val}. Pérdida registrada: S/ {float(perdida):.2f}"
                        )
                        st.rerun()
                    except Exception as e:
                        st.error(f"Error al anotar merma: {e}")

        with st.expander("🎯 Simulador de Precios y Compra Óptima", expanded=False):
            df_panel_s = _cargar_panel_dueno()
            if df_panel_s.empty:
                st.warning("Primero registra productos en Inventario para usar el simulador.")
            else:
                prods_s = df_panel_s.to_dict(orient="records")
                opciones_sim = [f"{r['codigo']} — {r['nombre']}" for r in prods_s]
                st.markdown("**🎯 Simulador de Sensibilidad de Precios**")
                cs1, cs2, cs3 = st.columns([3, 2, 2])
                with cs1:
                    sel_sim = st.selectbox("Producto a simular:", opciones_sim, key="sim_prod_sel")
                    cod_sim = sel_sim.split(" — ")[0].strip()
                    prod_s_row = next(r for r in prods_s if str(r["codigo"]).strip() == cod_sim)
                with cs2:
                    precio_base_s = max(0.10, float(prod_s_row.get("precio_venta_unit") or 1.0))
                    sim_nuevo_precio = st.number_input(
                        "Nuevo precio a probar (S/):",
                        min_value=0.10,
                        value=precio_base_s,
                        step=0.20,
                        format="%.2f",
                        key="sim_nuevo_p_input",
                    )
                with cs3:
                    sim_volumen = st.number_input(
                        "Volumen mensual estimado:",
                        min_value=1,
                        value=40,
                        step=5,
                        key="sim_volumen_input",
                    )

                try:
                    res_sim = negocio.simular_precio_producto(cod_sim, float(sim_nuevo_precio), int(sim_volumen))
                    ms1, ms2, ms3, ms4 = st.columns(4)
                    ms1.metric("Ganancia por unidad", f"S/ {res_sim['margen_unit']:.2f}")
                    ms2.metric("Margen (%)", f"{res_sim['margen_pct']:.1f}%")
                    ms3.metric("Utilidad mensual", f"S/ {res_sim['utilidad_mensual']:.2f}")
                    ms4.metric("Diferencia vs hoy", f"S/ {res_sim['diferencia_utilidad']:+.2f}")
                    if st.button("🏷️ Aplicar este precio en tienda", type="primary", key="btn_aplicar_precio_tienda"):
                        try:
                            negocio.cambiar_precio_publico(cod_sim, float(sim_nuevo_precio))
                            st.cache_data.clear()
                            st.session_state.msg_fiado_admin = (
                                f"✅ Precio de '{res_sim['nombre']}' actualizado a S/ {float(sim_nuevo_precio):.2f}."
                            )
                            st.rerun()
                        except Exception as e:
                            st.error(f"No se pudo cambiar el precio: {e}")
                except Exception as e:
                    st.error(f"Error al simular precio: {e}")

            st.markdown("---")
            st.markdown("**🧠 Compra Óptima según Presupuesto**")
            cp1, cp2 = st.columns([3, 1.8], vertical_alignment="bottom")
            with cp1:
                presupuesto_val = st.number_input(
                    "Presupuesto disponible para reponer (S/):",
                    min_value=10.0,
                    value=500.0,
                    step=50.0,
                    key="presupuesto_opt_input",
                )
            with cp2:
                st.button("⚙️ Calcular Compra Óptima", type="primary", use_container_width=True, key="btn_calc_optima")

            df_rec, total_gastado, vuelto_opt, msgs_prov = negocio.calcular_compra_optima(float(presupuesto_val))
            ko1, ko2, ko3 = st.columns(3)
            ko1.metric("Presupuesto", f"S/ {float(presupuesto_val):,.2f}")
            ko2.metric("Compra sugerida", f"S/ {float(total_gastado):,.2f}")
            ko3.metric("Vuelto sobrante", f"S/ {float(vuelto_opt):,.2f}")

            if df_rec.empty:
                st.info("Con ese presupuesto no hay cajas urgentes por pedir o no alcanza para una caja completa.")
            else:
                rec_tabla = [
                    {
                        "Código": r.get("codigo", ""),
                        "Producto": r.get("nombre", ""),
                        "Categoría": r.get("categoria", ""),
                        "Proveedor": r.get("proveedor", ""),
                        "Costo caja (S/)": round(float(r.get("costo_paquete", 0.0) or 0.0), 2),
                        "Cajas a pedir": int(r.get("cajas_a_comprar", 0) or 0),
                        "Unid. totales": int(r.get("unidades_totales", 0) or 0),
                        "Total (S/)": round(float(r.get("subtotal", 0.0) or 0.0), 2),
                        "Margen (%)": round(float(r.get("margen_pct", 0.0) or 0.0), 1),
                    }
                    for r in df_rec.to_dict(orient="records")
                ]
                st.dataframe(rec_tabla, use_container_width=True, hide_index=True)
                for prov_nombre, mensaje_texto in msgs_prov.items():
                    st.markdown(f"**📲 Mensaje WhatsApp para {html.escape(str(prov_nombre))}**")
                    st.code(mensaje_texto, language="markdown")

    # -----------------------------------------------------------------
    # DESPACHADOR DE LA VISTA ACTIVA
    # -----------------------------------------------------------------
    if vista_activa == "pos":
        _render_vista_pos()
    elif vista_activa == "dashboard":
        _render_vista_dashboard()
    elif vista_activa == "inventario":
        _render_vista_inventario()
    else:
        _render_vista_fiados()


pg = st.navigation(
    [
        st.Page(pagina_tienda, title="MINIMARKET MARTHITA", icon="🏪", default=True),
        st.Page(pagina_admin, title="Administración — Minimarket Marthita", icon="🔐", url_path="admin"),
    ],
    position="hidden",
)
pg.run()
