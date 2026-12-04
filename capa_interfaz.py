import base64
import html
import io
import json
import os
import re
import time
import unicodedata
import urllib.request
from datetime import date, datetime

from PIL import Image, ImageChops
import streamlit as st
import capa_negocio as negocio

negocio.iniciar_sistema()

st.set_page_config(
    page_title="MINIMARKET MARTITA",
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
    codigo_yape = str(p_info.get("codigo_yape", "") or "").strip()
    yape_linea = f"\nOp. Yape     : {codigo_yape}" if codigo_yape else ""

    return (
        f"================================================\n"
        f"MINIMARKET MARTITA — {DIRECCION_OFICIAL}\n"
        f"COMPROBANTE DE RESERVA WEB\n"
        f"================================================\n"
        f"Reserva N°   : #{p_info.get('id', '')}\n"
        f"Cliente      : {p_info.get('cliente', 'Cliente')}\n"
        f"WhatsApp     : {p_info.get('whatsapp', '-')}\n"
        f"Método Pago  : {p_info.get('metodo_pago', 'Efectivo')}{yape_linea}\n"
        f"Hora Límite  : {p_info.get('hora_limite', '')}\n"
        f"------------------------------------------------\n"
        f"DETALLE DE PRODUCTOS:\n"
        f"{detalle_txt}\n"
        f"------------------------------------------------\n"
        f"TOTAL A PAGAR: S/ {float(p_info.get('total', 0.0)):.2f}\n"
        f"================================================\n"
        f"Modalidad: Solo recojo en tienda (máx. 1 hora con PIN; luego se libera)\n"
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


@st.cache_data(show_spinner=False, ttl=3600)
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


@st.cache_data(show_spinner=False, ttl=3600)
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


@st.cache_data(show_spinner=False, ttl=3600)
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
        f"MINIMARKET MARTITA — {DIRECCION_OFICIAL}\n"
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
                st.session_state.msg_inv_auditoria = ("success", f"↩️ {mensaje}")
                st.session_state.edit_form_ver += 1
                st.session_state.new_form_ver += 1
                st.rerun()
            else:
                st.error(f"❌ {mensaje}")
    with c_cancel:
        if st.button("Cancelar", use_container_width=True, key=f"dlg_rev_cancel_{cambio_id}"):
            st.rerun()


# Inyección de estilos CSS limpios, paleta oficial y bordes neutros
st.markdown("""
<style>
    /* Ocultar barra superior nativa de Streamlit y pie de página sin dejar espacio blanco */
    header[data-testid="stHeader"], #MainMenu, footer, .stDeployButton, div[data-testid="stToolbar"], div[data-testid="stDecoration"] {
        display: none !important;
        height: 0px !important;
        min-height: 0px !important;
        visibility: hidden !important;
    }

    html, body, .stApp, div[data-testid="stAppViewContainer"] {
        overflow-x: hidden !important;
    }

    /* Eliminar espacio superior en contenedor principal */
    .stApp, .main, .main .block-container, div[data-testid="stAppViewContainer"], div[data-testid="stMainBlockContainer"], .block-container {
        padding-top: 0 !important;
        margin-top: 0 !important;
    }
    .block-container, div[data-testid="stMainBlockContainer"] {
        padding-bottom: 2rem !important;
        padding-left: 1.5rem !important;
        padding-right: 1.5rem !important;
        max-width: 1400px;
    }

    /* Franja verde superior de ancho completo */
    .top-green-bar {
        width: 100vw;
        margin-left: calc(50% - 50vw);
        height: 34px;
        background-color: #2E6B24;
        color: #FFFFFF;
        display: flex;
        align-items: center;
        justify-content: center;
        text-align: center;
        font-size: 0.82rem;
        font-weight: 600;
        padding: 0 1rem;
        margin-bottom: 0.85rem;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
    }
    @media (max-width: 768px) {
        .top-green-bar {
            font-size: 0.72rem;
            height: auto;
            min-height: 34px;
            padding: 0.35rem 0.75rem;
            white-space: normal;
        }
    }

    /* Header 100% alineado en una sola fila y botón de categorías verde */
    div[data-testid="stHorizontalBlock"]:has(.brand-title) {
        align-items: center !important;
        gap: 0.75rem !important;
    }
    div[data-testid="stHorizontalBlock"]:has(.brand-title) > div[data-testid="stColumn"] {
        display: flex !important;
        flex-direction: column !important;
        justify-content: center !important;
        padding-top: 0 !important;
        padding-bottom: 0 !important;
        margin: 0 !important;
    }
    div[data-testid="stHorizontalBlock"]:has(.brand-title) div[data-testid="stPopover"] button {
        background-color: #2E6B24 !important;
        border: 1px solid #2E6B24 !important;
        color: #FFFFFF !important;
        font-weight: 700 !important;
        border-radius: 10px !important;
        height: 42px !important;
        min-height: 42px !important;
        margin: 0 !important;
    }
    div[data-testid="stHorizontalBlock"]:has(.brand-title) div[data-testid="stPopover"] button:hover {
        background-color: #23531B !important;
        border-color: #23531B !important;
        color: #FFFFFF !important;
    }
    div[data-testid="stHorizontalBlock"]:has(.brand-title) div[data-testid="stPopover"] button svg {
        fill: #FFFFFF !important;
        color: #FFFFFF !important;
    }
    div[data-testid="stHorizontalBlock"]:has(.brand-title) div[data-testid="stTextInput"] label {
        display: none !important;
        margin: 0 !important;
    }
    div[data-testid="stHorizontalBlock"]:has(.brand-title) div[data-testid="stTextInput"] > div > div {
        height: 42px !important;
        min-height: 42px !important;
    }

    /* Encabezado tienda */
    .brand-title {
        font-size: 1.5rem;
        font-weight: 800;
        color: #054204;
        margin: 0;
        line-height: 1.1;
        letter-spacing: -0.5px;
    }

    .brand-sub {
        font-size: 0.78rem;
        color: #6B7280;
        margin: 0;
        font-weight: 500;
    }

    /* Botones de categoría como tarjetas centradas de 1 solo clic */
    div[class*="st-key-btn_cat_sel_"] button {
        min-width: 126px !important;
        min-height: 146px !important;
        height: auto !important;
        border-radius: 14px !important;
        padding: 0.45rem 0.25rem !important;
        display: flex !important;
        flex-direction: column !important;
        align-items: center !important;
        justify-content: center !important;
        text-align: center !important;
        transition: all 0.18s ease !important;
    }
    div[class*="st-key-btn_cat_sel_"] button[kind="primary"],
    div[class*="st-key-btn_cat_sel_"] button[data-testid="stBaseButton-primary"] {
        background-color: #1D6517 !important;
        border: 1px solid #1D6517 !important;
        color: #FFFFFF !important;
    }
    div[class*="st-key-btn_cat_sel_"] button[kind="secondary"],
    div[class*="st-key-btn_cat_sel_"] button[data-testid="stBaseButton-secondary"] {
        background-color: #F5F6F5 !important;
        border: 1px solid #E5E7EB !important;
        color: #054204 !important;
    }
    div[class*="st-key-btn_cat_sel_"] button[kind="secondary"]:hover,
    div[class*="st-key-btn_cat_sel_"] button[data-testid="stBaseButton-secondary"]:hover {
        background-color: #E8F3E8 !important;
        border-color: #C7DEC7 !important;
    }
    div[class*="st-key-btn_cat_sel_"] button div[data-testid="stMarkdownContainer"] {
        display: flex !important;
        flex-direction: column !important;
        align-items: center !important;
        justify-content: center !important;
        gap: 0.3rem !important;
        width: 100% !important;
    }
    div[class*="st-key-btn_cat_sel_"] button div[data-testid="stMarkdownContainer"] p {
        margin: 0 !important;
        line-height: 1.15 !important;
        text-align: center !important;
    }
    div[class*="st-key-btn_cat_sel_"] button div[data-testid="stMarkdownContainer"] p:not(:last-child) {
        font-size: 2.8rem !important;
        line-height: 1 !important;
        height: 94px !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
    }
    div[class*="st-key-btn_cat_sel_"] button div[data-testid="stMarkdownContainer"] p:last-child {
        font-size: 0.74rem !important;
        font-weight: 700 !important;
    }

    /* Tarjeta de producto */
    .prod-card {
        background: #FFFFFF;
        border: 1px solid #E5E7EB;
        border-radius: 16px;
        padding: 0.9rem;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
        height: 100%;
        transition: transform 0.15s ease, box-shadow 0.15s ease;
        position: relative;
    }
    .prod-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 4px 12px rgba(0,0,0,0.05);
    }

    .badge-oferta {
        background-color: #79B425;
        color: #FFFFFF;
        font-size: 0.72rem;
        font-weight: 700;
        padding: 0.2rem 0.55rem;
        border-radius: 9999px;
        display: inline-block;
        margin-bottom: 0.4rem;
        text-transform: uppercase;
        letter-spacing: 0.3px;
    }

    .prod-img-box {
        height: 180px;
        padding: 4px;
        display: flex;
        align-items: center;
        justify-content: center;
        margin-bottom: 0.5rem;
    }
    .prod-img-box img {
        max-height: 100%;
        max-width: 100%;
        width: auto;
        height: auto;
        object-fit: contain;
        border-radius: 8px;
    }

    .prod-title {
        font-size: 0.9rem;
        font-weight: 700;
        color: #054204;
        line-height: 1.25;
        min-height: 2.6em;
        margin-bottom: 0.25rem;
    }

    .prod-stock {
        font-size: 0.75rem;
        font-weight: 600;
        color: #55A6C3;
        margin-bottom: 0.4rem;
    }

    .prod-price {
        font-size: 1.15rem;
        font-weight: 800;
        color: #1D6517;
    }

    .prod-price-old {
        font-size: 0.8rem;
        color: #9CA3AF;
        text-decoration: line-through;
        margin-left: 0.35rem;
        font-weight: normal;
    }

    /* Botón carrito en header */
    div.st-key-btn_toggle_carrito button {
        background-color: #FFFFFF !important;
        border: 1px solid #E5E7EB !important;
        color: #054204 !important;
        font-weight: 700 !important;
        border-radius: 10px !important;
        height: 42px !important;
        min-height: 42px !important;
        margin: 0 !important;
    }

    /* Alerta de pedidos en admin */
    .order-alert {
        background-color: #FEF3C7;
        border: 1px solid #F59E0B;
        color: #92400E;
        border-radius: 10px;
        padding: 0.75rem 1rem;
        margin-bottom: 0.8rem;
        font-size: 0.9rem;
    }

    /* Responsive Tablet (768px - 1024px): carrito fijo a la derecha (34%) + catálogo 2 cols (66%) */
    @media (min-width: 768px) and (max-width: 1024px) {
        div[data-testid="stHorizontalBlock"]:has(div[class*="st-key-btn_cat_sel_"]) {
            flex-wrap: nowrap !important;
            overflow-x: auto !important;
            -webkit-overflow-scrolling: touch !important;
            gap: 0.5rem !important;
            padding-bottom: 0.35rem !important;
        }
        div[data-testid="stHorizontalBlock"]:has(div[class*="st-key-btn_cat_sel_"]) > div[data-testid="stColumn"] {
            flex: 0 0 118px !important;
            min-width: 118px !important;
            width: 118px !important;
        }
        div[data-testid="stHorizontalBlock"]:has(.martita-cart-anchor) {
            flex-direction: row !important;
            flex-wrap: nowrap !important;
            align-items: flex-start !important;
        }
        div[data-testid="stColumn"]:has(.martita-grid-anchor) {
            flex: 0 0 66% !important;
            width: 66% !important;
            max-width: 66% !important;
            min-width: 0 !important;
        }
        div[data-testid="stColumn"]:has(.martita-cart-anchor) {
            flex: 0 0 34% !important;
            width: 34% !important;
            max-width: 34% !important;
            min-width: 0 !important;
            position: sticky !important;
            top: 42px !important;
            align-self: flex-start !important;
        }
        div[data-testid="stColumn"]:has(.martita-grid-anchor) div[data-testid="stHorizontalBlock"]:has(.prod-card) {
            display: flex !important;
            flex-direction: row !important;
            flex-wrap: wrap !important;
            gap: 0.65rem !important;
        }
        div[data-testid="stColumn"]:has(.martita-grid-anchor) div[data-testid="stHorizontalBlock"]:has(.prod-card) > div[data-testid="stColumn"] {
            flex: 0 0 calc(50% - 0.35rem) !important;
            width: calc(50% - 0.35rem) !important;
            max-width: calc(50% - 0.35rem) !important;
            min-width: 0 !important;
        }
    }

    /* Responsive Celular (max-width: 767px): logo compacto, categorías scroll táctil 78x78, 2 cols productos, carrito drawer derecho */
    @media (max-width: 767px) {
        .block-container, div[data-testid="stMainBlockContainer"] {
            padding-left: 0.75rem !important;
            padding-right: 0.75rem !important;
        }
        .brand-title {
            font-size: 13.5px !important;
            line-height: 1.1 !important;
        }
        .brand-sub {
            font-size: 9.5px !important;
        }
        div[data-testid="stHorizontalBlock"]:has(div[class*="st-key-btn_cat_sel_"]) {
            flex-wrap: nowrap !important;
            overflow-x: auto !important;
            -webkit-overflow-scrolling: touch !important;
            gap: 0.5rem !important;
            padding-bottom: 0.35rem !important;
        }
        div[data-testid="stHorizontalBlock"]:has(div[class*="st-key-btn_cat_sel_"]) > div[data-testid="stColumn"] {
            flex: 0 0 106px !important;
            min-width: 106px !important;
            width: 106px !important;
        }
        div[class*="st-key-btn_cat_sel_"] button {
            min-width: 102px !important;
            min-height: 122px !important;
        }
        div[class*="st-key-btn_cat_sel_"] button::before {
            width: 78px !important;
            height: 78px !important;
            border-radius: 50% !important;
        }
        div[class*="st-key-btn_cat_sel_"] button div[data-testid="stMarkdownContainer"] p:not(:last-child) {
            height: 78px !important;
            font-size: 2.2rem !important;
        }
        div[data-testid="stHorizontalBlock"]:has(.prod-card) {
            display: flex !important;
            flex-direction: row !important;
            flex-wrap: wrap !important;
            gap: 0.55rem !important;
        }
        div[data-testid="stHorizontalBlock"]:has(.prod-card) > div[data-testid="stColumn"] {
            flex: 0 0 calc(50% - 0.3rem) !important;
            width: calc(50% - 0.3rem) !important;
            max-width: calc(50% - 0.3rem) !important;
            min-width: 0 !important;
        }
        div[data-testid="stColumn"]:has(.martita-cart-anchor) {
            position: fixed !important;
            top: 34px !important;
            right: 0 !important;
            width: min(88vw, 330px) !important;
            max-width: min(88vw, 330px) !important;
            height: calc(100vh - 34px) !important;
            z-index: 9999 !important;
            overflow-y: auto !important;
            background: #FFFFFF !important;
            padding: 1rem !important;
            border-left: 1px solid #E5E7EB !important;
            box-shadow: -8px 0 24px rgba(0, 0, 0, 0.18) !important;
        }
    }
</style>
""", unsafe_allow_html=True)


# =====================================================================
# MODO 1: VISTA PÚBLICA PARA CLIENTES
# =====================================================================
def pagina_tienda():
    if st.session_state.cat_activa not in IMAGENES_CATEGORIAS:
        st.session_state.cat_activa = "Todas"

    # Aplicar sugerencia seleccionada antes de instanciar st.text_input
    if "_filtro_nombre_pendiente" in st.session_state:
        st.session_state.filtro_nombre_cliente = st.session_state.pop("_filtro_nombre_pendiente")

    df_cat_completo = negocio.obtener_catalogo_cliente()

    # -------------------------------------------------------------
    # 0. FRANJA VERDE SUPERIOR DE ANCHO COMPLETO
    # -------------------------------------------------------------
    st.markdown(
        f'<div class="top-green-bar">📍 {DIRECCION_OFICIAL} • Solo recojo en tienda • Reserva válida hasta máximo 1 hora con PIN (luego se libera)</div>',
        unsafe_allow_html=True,
    )

    # -------------------------------------------------------------
    # 1. ENCABEZADO (HEADER) EN UNA SOLA FILA LIMPIA
    # -------------------------------------------------------------
    c_brand, c_cats, c_search, c_cart = st.columns([3.0, 1.4, 4.2, 1.8], vertical_alignment="center")

    with c_brand:
        st.markdown(
            '<div style="line-height: 1.1; margin: 0; padding: 0;">'
            '<div class="brand-title">🏪 MINIMARKET MARTITA</div>'
            '<div class="brand-sub">Fresco, rápido y cerca de ti</div>'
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
        if texto_busqueda and not df_cat_completo.empty:
            sugerencias = [
                row
                for row in df_cat_completo.to_dict(orient="records")
                if texto_busqueda in str(row.get("nombre", "")).lower()
            ][:6]
            coincidencia_unica_exacta = (
                len(sugerencias) == 1
                and str(sugerencias[0].get("nombre", "")).strip().lower() == texto_busqueda
            )
            if sugerencias and not coincidencia_unica_exacta:
                with st.container(border=True):
                    for idx_sug, sug in enumerate(sugerencias):
                        sug_nombre = str(sug.get("nombre", ""))
                        sug_precio = float(sug.get("precio_final", 0.0))
                        if st.button(
                            f"🔍 {sug_nombre} — S/ {sug_precio:.2f}",
                            key=f"btn_sug_{idx_sug}_{sug.get('codigo', idx_sug)}",
                            use_container_width=True,
                        ):
                            st.session_state._filtro_nombre_pendiente = sug_nombre
                            st.rerun()

    with c_cart:
        total_items_carrito = sum(item.get("cantidad", 1) for item in st.session_state.carrito)
        btn_cart_label = f"🛒 Carrito ({total_items_carrito})"
        if st.button(btn_cart_label, key="btn_toggle_carrito", use_container_width=True):
            st.session_state.ver_carrito = not st.session_state.ver_carrito
            st.rerun()

    # -------------------------------------------------------------
    # 2. CARRUSEL RESPONSIVE (BANNERS DE MARCA + OFERTAS DINÁMICAS)
    # -------------------------------------------------------------
    brand_slides = [
        {
            "tipo": "brand",
            "tag": "FRESCURA Y RAPIDEZ EN TU BARRIO",
            "titulo_html": 'Tu compra diaria,<br><span style="color:#2E6B24">lista para recoger</span>',
            "subtitulo": f"Separa online con tu PIN en {DIRECCION_OFICIAL}",
            "badge": "Reserva válida hasta máx. 1 hora con PIN",
            "sello_circular": "RECOJO SIN COLAS",
            "b64": obtener_imagen_banner_b64("banner_1"),
        },
        {
            "tipo": "brand",
            "tag": "DESPENSA COMPLETA • PRECIOS JUSTOS",
            "titulo_html": 'Todo para tu hogar <span style="color:#2E6B24">en un solo lugar</span>',
            "subtitulo": "Stock actualizado en abarrotes, lácteos y limpieza • Paga con Efectivo o Yape",
            "badge": "Solo recojo en tienda • Reserva válida hasta máx. 1 hora con PIN",
            "sello_circular": "",
            "b64": obtener_imagen_banner_b64("banner_2"),
        },
    ]

    oferta_slides = []
    if not df_cat_completo.empty:
        df_con_stock = (
            df_cat_completo[df_cat_completo["stock_actual"] > 0]
            if "stock_actual" in df_cat_completo.columns
            else df_cat_completo
        )
        if "en_oferta" in df_con_stock.columns:
            df_ofertas = df_con_stock[df_con_stock["en_oferta"] == True]
            for row in df_ofertas.head(4).to_dict(orient="records"):
                row["tipo"] = "product"
                oferta_slides.append(row)

        if not oferta_slides and not df_con_stock.empty:
            for row in df_con_stock.head(2).to_dict(orient="records"):
                row["tipo"] = "product"
                oferta_slides.append(row)

    slides_data = brand_slides + oferta_slides
    num_slides = len(slides_data)
    duracion_slide_seg = 4.0
    duracion_total_seg = num_slides * duracion_slide_seg

    if num_slides >= 2:
        slot_pct = 100.0 / num_slides
        fade_pct = min(4.0, slot_pct * 0.15)
        fade_seg = (fade_pct / 100.0) * duracion_total_seg
        keyframes_css = (
            f"@keyframes martitaHeroFade {{"
            f"0% {{ opacity: 0; z-index: 1; }}"
            f"{fade_pct:.3f}% {{ opacity: 1; z-index: 2; }}"
            f"{slot_pct:.3f}% {{ opacity: 1; z-index: 2; }}"
            f"{slot_pct + fade_pct:.3f}% {{ opacity: 0; z-index: 1; }}"
            f"100% {{ opacity: 0; z-index: 1; }}"
            f"}}"
        )
    else:
        fade_seg = 0.0
        keyframes_css = ""

    banner_css = (
        "<style>"
        ".martita-hero-wrap { position: relative; width: 100%; height: 280px; background: #F2F5F0; border: 1px solid #DCE5D8; border-radius: 20px; overflow: hidden; margin-bottom: 14px; box-shadow: 0 4px 16px rgba(5, 66, 4, 0.05); }"
        ".martita-hero-slide { position: absolute; inset: 0; display: flex; align-items: center; justify-content: space-between; padding: 1.6rem 2.4rem; gap: 1.5rem; opacity: 0; z-index: 1; overflow: hidden; }"
        ".martita-hero-left { position: relative; z-index: 3; flex: 1.4; min-width: 0; display: flex; flex-direction: column; justify-content: center; gap: 0.5rem; }"
        ".martita-hero-tag { display: inline-block; align-self: flex-start; background: #1D6517; color: #FFFFFF; font-size: 0.72rem; font-weight: 800; letter-spacing: 0.5px; padding: 0.28rem 0.85rem; border-radius: 9999px; text-transform: uppercase; }"
        ".martita-hero-title { font-size: 1.72rem; font-weight: 800; color: #054204; line-height: 1.18; letter-spacing: -0.4px; margin: 0; }"
        ".martita-hero-prices { display: flex; align-items: baseline; gap: 0.65rem; margin-top: 0.1rem; }"
        ".martita-hero-price-now { font-size: 2rem; font-weight: 900; color: #1D6517; line-height: 1; }"
        ".martita-hero-price-old { font-size: 1.02rem; color: #6B7280; text-decoration: line-through; font-weight: 600; }"
        ".martita-hero-note { font-size: 0.8rem; color: #134B0F; font-weight: 600; background: rgba(231, 239, 227, 0.94); border: 1px solid #DCE5D8; border-radius: 10px; padding: 0.4rem 0.75rem; align-self: flex-start; }"
        ".martita-hero-right { position: relative; z-index: 3; flex: 0 0 220px; display: flex; align-items: center; justify-content: center; }"
        ".martita-hero-img-card { position: relative; width: 198px; height: 198px; background: #FFFFFF; border-radius: 50%; border: 1px solid #DCE5D8; box-shadow: 0 10px 26px rgba(5, 66, 4, 0.09); display: flex; align-items: center; justify-content: center; padding: 16px; }"
        ".martita-hero-img-card img { max-width: 100%; max-height: 100%; object-fit: contain; }"
        ".martita-hero-seal { position: absolute; top: 6px; right: 4px; background: #1D6517; color: #FFFFFF; font-size: 0.8rem; font-weight: 900; padding: 0.32rem 0.62rem; border-radius: 9999px; box-shadow: 0 4px 10px rgba(29, 101, 23, 0.25); }"
        ".martita-brand-bg { position: absolute; top: 0; right: 0; width: 58%; height: 100%; object-fit: cover; object-position: center; z-index: 1; }"
        ".martita-brand-overlay { position: absolute; inset: 0; background: linear-gradient(90deg, #F2F5F0 0%, rgba(242, 245, 240, 0.96) 44%, rgba(242, 245, 240, 0.28) 100%); z-index: 2; }"
        ".martita-brand-seal { position: relative; z-index: 3; width: 104px; height: 104px; border-radius: 50%; background: #2E6B24; color: #FFFFFF; display: flex; align-items: center; justify-content: center; text-align: center; font-size: 0.78rem; font-weight: 900; line-height: 1.18; letter-spacing: 0.4px; padding: 0.7rem; box-shadow: 0 8px 20px rgba(46, 107, 36, 0.28); border: 3px solid #DCE5D8; }"
        f"{keyframes_css}"
        ".martita-hero-wrap:hover .martita-hero-slide { animation-play-state: paused !important; }"
        "@media (min-width: 768px) and (max-width: 1024px) {"
        " .martita-hero-wrap { height: 240px; }"
        " .martita-hero-slide { padding: 1.25rem 1.7rem; gap: 1rem; }"
        " .martita-hero-title { font-size: 1.4rem; }"
        " .martita-hero-price-now { font-size: 1.68rem; }"
        " .martita-hero-right { flex: 0 0 175px; }"
        " .martita-hero-img-card { width: 162px; height: 162px; padding: 14px; }"
        "}"
        "@media (max-width: 767px) {"
        " .martita-hero-wrap { width: 100vw; margin-left: calc(50% - 50vw); border-radius: 0; border-left: none; border-right: none; height: auto; min-height: 250px; }"
        " .martita-hero-slide { flex-direction: row; padding: 1.15rem 1rem; gap: 0.75rem; justify-content: space-between; align-items: center; }"
        " .martita-hero-left { flex: 1.35; }"
        " .martita-hero-title { font-size: clamp(16px, 4.5vw, 20px); }"
        " .martita-hero-price-now { font-size: 1.48rem; }"
        " .martita-hero-note { font-size: 0.72rem; padding: 0.32rem 0.6rem; }"
        " .martita-hero-right { flex: 0 0 116px; }"
        " .martita-hero-img-card { width: 112px; height: 112px; padding: 10px; }"
        " .martita-brand-seal { width: 82px; height: 82px; font-size: 0.66rem; }"
        " .martita-brand-bg { width: 65%; opacity: 0.92; }"
        " .martita-brand-overlay { background: linear-gradient(90deg, #F2F5F0 64%, rgba(242, 245, 240, 0.35) 100%); }"
        "}"
        "</style>"
    )

    slides_html_parts = []
    for idx_s, s_item in enumerate(slides_data):
        if num_slides >= 2:
            delay_seg = -(((num_slides - idx_s) % num_slides) * duracion_slide_seg + fade_seg)
            anim_style = f"animation: martitaHeroFade {duracion_total_seg:.2f}s infinite {delay_seg:.3f}s;"
        else:
            anim_style = "opacity: 1; z-index: 2;"

        if s_item.get("tipo") == "brand":
            b_tag = html.escape(str(s_item.get("tag", "")))
            b_tit_html = str(s_item.get("titulo_html", ""))
            b_sub = html.escape(str(s_item.get("subtitulo", "")))
            b_badge = html.escape(str(s_item.get("badge", "")))
            b_sello = html.escape(str(s_item.get("sello_circular", "") or ""))
            b_img = s_item.get("b64")
            bg_html = (
                f'<img class="martita-brand-bg" src="{b_img}" alt="{b_tag}">'
                f'<div class="martita-brand-overlay"></div>'
                if b_img
                else ""
            )
            if b_sello:
                right_html = f'<div class="martita-hero-right"><div class="martita-brand-seal">{b_sello}</div></div>'
            elif not b_img:
                right_html = '<div class="martita-hero-right"><div class="martita-hero-img-card"><span style="font-size:0.92rem;font-weight:800;color:#1D6517;text-align:center;">Minimarket<br>Martita</span></div></div>'
            else:
                right_html = ""
            slides_html_parts.append(
                f'<div class="martita-hero-slide" style="{anim_style}">'
                f'{bg_html}'
                f'<div class="martita-hero-left">'
                f'<div class="martita-hero-tag">{b_tag}</div>'
                f'<div class="martita-hero-title">{b_tit_html}</div>'
                f'<div style="font-size:0.9rem;color:#374151;font-weight:500;">{b_sub}</div>'
                f'<div class="martita-hero-note">{b_badge}</div>'
                f'</div>'
                f'{right_html}'
                f'</div>'
            )
        else:
            s_nombre = html.escape(str(s_item.get("nombre", "Producto")))
            s_cat = str(s_item.get("categoria", ""))
            s_reg = float(s_item.get("precio_venta_unit", 0.0))
            s_fin = float(s_item.get("precio_final", s_reg))
            s_oferta = bool(s_item.get("en_oferta", False))
            s_img_src = str(s_item.get("imagen_url") or "").strip()
            s_b64 = obtener_imagen_recortada_b64(s_img_src) if s_img_src else None

            etiqueta_oferta = "OFERTA DEL DÍA • AHORRA 20%" if s_oferta else "PRECIO ESPECIAL DE HOY"
            precio_old_html = (
                f'<span class="martita-hero-price-old">S/ {s_reg:.2f}</span>'
                if s_oferta and s_reg > s_fin
                else ""
            )
            precios_html = (
                f'<div class="martita-hero-prices">'
                f'<span class="martita-hero-price-now">S/ {s_fin:.2f}</span>'
                f'{precio_old_html}'
                f'</div>'
                if s_fin > 0
                else ""
            )
            media_html = (
                f'<img src="{s_b64}" alt="{s_nombre}">'
                if s_b64
                else f'<span style="font-size:0.88rem;font-weight:800;color:#1D6517;text-align:center;">{html.escape(s_cat or "Minimarket Martita")}</span>'
            )
            sello_html = '<div class="martita-hero-seal">-20%</div>' if s_oferta else '<div class="martita-hero-seal">HOY</div>'

            slides_html_parts.append(
                f'<div class="martita-hero-slide" style="{anim_style}">'
                f'<div class="martita-hero-left">'
                f'<div class="martita-hero-tag">{etiqueta_oferta}</div>'
                f'<div class="martita-hero-title">{s_nombre}</div>'
                f'{precios_html}'
                f'<div class="martita-hero-note">Solo recojo en tienda • Reserva válida hasta máximo 1 hora con PIN (luego se libera)</div>'
                f'</div>'
                f'<div class="martita-hero-right">'
                f'<div class="martita-hero-img-card">{sello_html}{media_html}</div>'
                f'</div>'
                f'</div>'
            )

    st.markdown(
        f'{banner_css}<div class="martita-hero-wrap">{"".join(slides_html_parts)}</div>',
        unsafe_allow_html=True,
    )

    # -------------------------------------------------------------
    # 3. FRANJA DE RECOJO CON BOTÓN POPOVER DEL MAPA
    # -------------------------------------------------------------
    col_strip_txt, col_strip_map = st.columns([7.5, 2.5], vertical_alignment="center")
    with col_strip_txt:
        st.markdown(
            f'<div style="background-color: #F8F9FA; border: 1px solid #E5E7EB; border-radius: 12px; padding: 0.65rem 1rem; display: flex; align-items: center; gap: 0.6rem; font-size: 0.88rem; color: #374151;">'
            f'<span>🏪</span>'
            f'<span><strong>Modalidad:</strong> Solo recojo en tienda • Reserva válida hasta máximo 1 hora con PIN (luego se libera)</span>'
            f'<span style="color:#D1D5DB;">•</span>'
            f'<span style="color:#6B7280;">{DIRECCION_OFICIAL}</span>'
            f'</div>',
            unsafe_allow_html=True,
        )

    with col_strip_map:
        popover_mapa = st.popover("📍 Ver ubicación en el mapa", use_container_width=True)
        with popover_mapa:
            st.markdown(
                f'<div style="text-align: center; padding: 0.5rem;">'
                f'<p style="font-weight: 700; color: #054204; margin-bottom: 0.3rem;">Minimarket Martita</p>'
                f'<p style="font-size: 0.85rem; color: #4B5563; margin-bottom: 0.6rem;">{DIRECCION_OFICIAL}<br>'
                f'<span style="color:#1D6517; font-weight:600;">Atención: Lun a Dom 7:00 am - 10:00 pm</span></p>'
                f'<a href="{GOOGLE_MAPS_URL}" target="_blank" style="display:inline-block; background-color:#55A6C3; color:#FFFFFF; padding:0.4rem 1rem; border-radius:8px; text-decoration:none; font-size:0.85rem; font-weight:700;">Abrir en Google Maps ↗</a>'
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
                f'content: ""; display: block; width: 94px; height: 94px; padding: 2px; box-sizing: border-box; '
                f'margin: 0 auto 0.3rem auto; background-image: url("{b64_cat}"); '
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

    st.markdown("<div style='height: 1.2rem;'></div>", unsafe_allow_html=True)

    # -------------------------------------------------------------
    # 5. FILTRADO DEL CATÁLOGO
    # -------------------------------------------------------------
    df_catalogo = df_cat_completo.copy() if not df_cat_completo.empty else df_cat_completo

    if not df_catalogo.empty:
        if st.session_state.cat_activa == "Ofertas -20%":
            if "en_oferta" in df_catalogo.columns:
                df_catalogo = df_catalogo[df_catalogo["en_oferta"] == True]
        elif st.session_state.cat_activa != "Todas":
            if "categoria" in df_catalogo.columns:
                df_catalogo = df_catalogo[df_catalogo["categoria"] == st.session_state.cat_activa]

        if filtro_nombre.strip() and "nombre" in df_catalogo.columns:
            query = filtro_nombre.strip().lower()
            df_catalogo = df_catalogo[df_catalogo["nombre"].astype(str).str.lower().str.contains(query, regex=False, na=False)]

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
            f'<div style="display:flex; justify-content:space-between; align-items:baseline; margin-bottom: 0.8rem;">'
            f'<div style="display:flex; align-items:baseline; gap: 0.6rem;">'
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

            for row_start in range(0, len(prods), num_cols):
                row_slice = prods[row_start : row_start + num_cols]
                grid_cols = st.columns(num_cols)

                for c_idx, p in enumerate(row_slice):
                    p_id = p.get("codigo") or p.get("id")
                    p_nombre = str(p.get("nombre", "Producto"))
                    p_cat = str(p.get("categoria", ""))
                    p_reg = float(p.get("precio_venta_unit", 0.0))
                    p_fin = float(p.get("precio_final", p_reg))
                    p_stock = int(p.get("stock_actual", 0))
                    p_oferta = bool(p.get("en_oferta", False))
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
                            f'<div style="margin-top: 0.5rem; margin-bottom: 0.6rem;">{precio_html}</div>'
                            '</div>'
                        )
                        st.markdown(card_content, unsafe_allow_html=True)

                        if p_stock > 0:
                            if st.button("+ Agregar", key=f"btn_add_{p_id}_{row_start}_{c_idx}", use_container_width=True):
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
                                    st.rerun()
                                else:
                                    st.toast(f"No hay más stock disponible de {p_nombre}", icon="⚠️")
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
                if st.button("✕", key="btn_cerrar_carrito", help="Ocultar carrito"):
                    st.session_state.ver_carrito = False
                    st.rerun()

            st.markdown(
                '<div style="background-color:#FFFBEB; border:1px solid #FEF3C7; border-radius:10px; padding:0.5rem 0.8rem; font-size:0.78rem; color:#92400E; margin-top:0.4rem; margin-bottom:0.8rem;">'
                f'🏠 <strong>Solo recojo en tienda:</strong> {DIRECCION_OFICIAL} • Reserva válida hasta máximo 1 hora con PIN (luego se libera)'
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
                    c_max = it["stock_max"]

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
                        if st.button("➖", key=f"cart_dec_{c_id}_{idx_c}"):
                            if c_cant > 1:
                                it["cantidad"] -= 1
                            else:
                                st.session_state.carrito.pop(idx_c)
                            st.rerun()
                    with c_btn_q:
                        st.markdown(
                            f"<div style='text-align:center; font-size:0.85rem; font-weight:700; padding-top:0.3rem;'>{c_cant}</div>",
                            unsafe_allow_html=True,
                        )
                    with c_btn_p:
                        if st.button("➕", key=f"cart_inc_{c_id}_{idx_c}"):
                            if c_cant + 1 <= c_max:
                                it["cantidad"] += 1
                                st.rerun()
                            else:
                                st.toast(f"Stock máximo: {c_max} unid.", icon="⚠️")
                    with c_btn_del:
                        if st.button("🗑️", key=f"cart_rm_{c_id}_{idx_c}"):
                            st.session_state.carrito.pop(idx_c)
                            st.rerun()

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
                    "<div style='font-size:0.82rem; font-weight:800; color:#054204; margin-bottom:0.4rem; text-transform:uppercase; letter-spacing:0.5px;'>Datos para tu recojo en 1 hora</div>",
                    unsafe_allow_html=True,
                )

                with st.form("form_reserva_cliente", clear_on_submit=False):
                    f_nombre = st.text_input("Tu Nombre Completo *", placeholder="Ej: Camila Luna")
                    f_fono = st.text_input("Tu WhatsApp *", placeholder="Ej: 987654321")
                    f_metodo = st.radio("Método de pago en tienda", ["Efectivo", "Yape"], horizontal=True)
                    f_operacion = st.text_input(
                        "Código de operación Yape (opcional)",
                        placeholder="Si ya pagaste por Yape, ingresa los últimos 4 dígitos",
                    )

                    btn_confirmar = st.form_submit_button("✅ Confirmar Reserva (Recojo en 1h)", use_container_width=True)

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
                                codigo_yape=f_operacion.strip(),
                            )

                            if exito:
                                pedido_guardado = dict(resultado)
                                pedido_guardado["cliente"] = f_nombre.strip()
                                pedido_guardado["whatsapp"] = f_fono.strip()
                                pedido_guardado["metodo_pago"] = f_metodo
                                pedido_guardado["codigo_yape"] = f_operacion.strip()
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
                st.markdown("<hr style='margin: 0.8rem 0; border: none; border-top: 1px solid #E5E7EB;'>", unsafe_allow_html=True)
                st.markdown(
                    '<div style="background:#ECFDF5; border:1px solid #A7F3D0; border-radius:12px; padding:0.8rem; margin-bottom:0.6rem;">'
                    f'<div style="font-size:0.9rem; font-weight:800; color:#065F46;">✅ ¡Reserva #{p_info.get("id")} Confirmada!</div>'
                    '<div style="font-size:0.82rem; color:#047857; margin-top:0.25rem;">'
                    f'<strong>Hora límite de recojo:</strong> {p_info.get("hora_limite", "Máximo 1 hora con PIN")}<br>'
                    f'<strong>Total:</strong> S/ {float(p_info.get("total", 0.0)):.2f}'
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
                        st.session_state.ultimo_pedido = None
                        st.info("Pedido cancelado.")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Error al cancelar el pedido: {e}")

    # -------------------------------------------------------------
    # 8. PIE DE PÁGINA (CONSULTA FIADO)
    # -------------------------------------------------------------
    st.markdown("<div style='height: 2.5rem;'></div>", unsafe_allow_html=True)
    st.markdown("<hr style='border: none; border-top: 1px solid #E5E7EB; margin-bottom: 1.2rem;'>", unsafe_allow_html=True)

    with st.expander("💳 Consultar mi Cuenta / Fiado", expanded=False):
        st.markdown(
            "<p style='font-size:0.88rem; color:#4B5563;'>Ingresa tu DNI para consultar tu estado de cuenta de fiados pendientes y saldo disponible.</p>",
            unsafe_allow_html=True,
        )
        col_dni, col_btn_dni = st.columns([3, 1], vertical_alignment="bottom")
        with col_dni:
            dni_input = st.text_input("DNI del Cliente", max_chars=8, placeholder="Ej: 12345678", key="txt_dni_fiado")
        with col_btn_dni:
            btn_cons_dni = st.button("Consultar Saldo", use_container_width=True, key="btn_cons_fiado_cli")

        if btn_cons_dni:
            if not dni_input.strip():
                st.warning("Por favor ingresa un número de DNI.")
            else:
                res_fiado = negocio.consultar_fiado(dni_input.strip())
                if res_fiado is not None:
                    deuda_actual = float(res_fiado["deuda_actual"])
                    limite_credito = float(res_fiado["limite_credito"])
                    saldo_disponible = max(0.0, limite_credito - deuda_actual)
                    st.markdown(
                        '<div style="background:#F8F9FA; border:1px solid #E5E7EB; border-radius:10px; padding:0.8rem; margin-top:0.6rem;">'
                        f'<div style="font-weight:700; color:#054204;">Cliente: {html.escape(str(res_fiado.get("nombre", "")))}</div>'
                        f'<div style="font-size:0.9rem; margin-top:0.3rem;">Deuda pendiente: <strong style="color:#DC2626;">S/ {deuda_actual:.2f}</strong></div>'
                        f'<div style="font-size:0.9rem;">Límite de crédito: <strong>S/ {limite_credito:.2f}</strong></div>'
                        f'<div style="font-size:0.9rem;">Saldo disponible para fiar: <strong style="color:#1D6517;">S/ {saldo_disponible:.2f}</strong></div>'
                        '</div>',
                        unsafe_allow_html=True,
                    )
                else:
                    st.info("No se encontró registro de cliente con ese DNI.")

    st.markdown(
        f"<div style='font-size:0.75rem; color:#9CA3AF; margin-top: 0.8rem;'>© 2026 MINIMARKET MARTITA • Sistema de Bodega Inteligente • {DIRECCION_OFICIAL}</div>",
        unsafe_allow_html=True,
    )


# =====================================================================
# MODO 2: PANEL PRIVADO DE LA DUEÑA
# =====================================================================
def pagina_admin():
    if not st.session_state.autenticado:
        st.markdown("<div style='height: 3rem;'></div>", unsafe_allow_html=True)
        _, col_login, _ = st.columns([1, 1.4, 1])
        with col_login:
            st.markdown(
                '<div style="background-color: #FFFFFF; border: 1px solid #E5E7EB; border-radius: 14px; padding: 1.4rem; margin-bottom: 0.8rem; box-shadow: 0 4px 15px rgba(0,0,0,0.06); text-align: center;">'
                '<div style="font-weight:800; font-size:1.2rem; color:#054204; margin-bottom:0.25rem;">🔐 Administración — Minimarket Martita</div>'
                '<div style="font-size:0.82rem; color:#6B7280;">Ingresa tus credenciales para gestionar el Minimarket</div>'
                '</div>',
                unsafe_allow_html=True,
            )

            with st.form("form_login_admin"):
                u_input = st.text_input("Usuario", placeholder="admin")
                p_input = st.text_input("Contraseña", type="password")
                btn_login = st.form_submit_button("Ingresar", type="primary", use_container_width=True)

                if btn_login:
                    if negocio.autenticar_duena(u_input, p_input):
                        st.session_state.autenticado = True
                        st.rerun()
                    else:
                        st.error("Credenciales incorrectas.")
        return

    # 1. Cabecera con control de sesión y auto-actualización
    col_cab_t, col_cab_auto, col_cab_out = st.columns([5, 3, 2])
    with col_cab_t:
        st.markdown(
            "<h3 class='titulo-bodega' style='margin:0; padding:0; color: #111827; font-weight: 800;'>🏪 Minimarket Martita — Panel Dueña</h3>",
            unsafe_allow_html=True,
        )
        st.caption(f"Gestión integral de operaciones, inventario, pedidos web y finanzas • {DIRECCION_OFICIAL}")
    with col_cab_auto:
        auto_refresh = st.checkbox("🔄 Auto-actualizar pedidos (30s)", value=False, key="chk_auto_refresh")
    with col_cab_out:
        if st.button("🚪 Cerrar Sesión", type="secondary", use_container_width=True):
            st.session_state.autenticado = False
            st.rerun()

    st.write("")

    # Organización en 5 pestañas
    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "🛒 1. Mostrador (POS) y Pedidos Web",
        "📦 2. Inventario (Crear, Editar y Auditoría)",
        "🧾 3. Boletas, Clientes y Fiados",
        "📊 4. Analítica de Ventas",
        "🎯 5. Simulador y Compra Óptima",
    ])

    dialogo_abierto = False

    # -----------------------------------------------------------------
    # PESTAÑA 1: MOSTRADOR (POS) Y PEDIDOS WEB
    # -----------------------------------------------------------------
    with tab1:
        st.markdown("#### ⚡ Venta Rápida Presencial (POS Mostrador)")
        df_prod_panel = negocio.obtener_panel_dueno()

        if df_prod_panel.empty:
            st.warning("No hay productos registrados en el inventario. Por favor sube una plantilla Excel en la pestaña 2.")
        else:
            opciones_productos = []
            mapa_productos = {}
            for _, r in df_prod_panel.iterrows():
                etiqueta = f"{r['nombre']} — Stock: {int(r['stock_actual'])} | S/ {float(r['precio_venta_unit']):.2f} [{r['codigo']}]"
                opciones_productos.append(etiqueta)
                mapa_productos[etiqueta] = r

            c_pos1, c_pos2, c_pos3 = st.columns([3, 1, 2])
            with c_pos1:
                prod_seleccionado_lbl = st.selectbox("Seleccionar Producto:", opciones_productos, key="pos_prod_sel")
            with c_pos2:
                prod_data = mapa_productos[prod_seleccionado_lbl]
                stock_limite = max(1, int(prod_data["stock_actual"]))
                pos_cantidad = st.number_input("Cantidad:", min_value=1, max_value=stock_limite, value=1, step=1, key="pos_cant")
            with c_pos3:
                pos_metodo = st.selectbox("Método de Pago:", ["Efectivo", "Yape", "Fiado"], key="pos_metodo")

            dni_fiado_val = ""
            nom_fiado_val = ""
            if pos_metodo == "Fiado":
                st.info("⚠️ Venta al Fiado: Registra el DNI del cliente para cargar a su cuenta corriente.")
                cf1, cf2 = st.columns(2)
                with cf1:
                    dni_fiado_val = st.text_input("DNI del Cliente *", max_chars=12, key="pos_dni_fiado")
                with cf2:
                    nom_fiado_val = st.text_input("Nombre del Cliente (opcional)", key="pos_nom_fiado")

            if st.button("💵 Registrar Venta en Mostrador", type="primary", use_container_width=True, key="btn_pos_vender"):
                try:
                    cod_vender = str(prod_data["codigo"]).strip()
                    res_venta = negocio.registrar_venta_mostrador(
                        codigo=cod_vender,
                        cantidad=int(pos_cantidad),
                        metodo_pago=pos_metodo,
                        dni_fiado=dni_fiado_val.strip(),
                        nombre_fiado=nom_fiado_val.strip(),
                    )
                    res_venta["dni_fiado_ref"] = dni_fiado_val.strip()
                    st.session_state.ultima_venta_pos = res_venta
                    st.rerun()
                except Exception as e:
                    st.error(f"Error al registrar venta: {e}")

        if st.session_state.ultima_venta_pos is not None:
            rv = st.session_state.ultima_venta_pos
            boleta_pos = rv.get("boleta")
            num_boleta_pos = boleta_pos.get("numero_boleta") if isinstance(boleta_pos, dict) else None
            msg_boleta = f" | Boleta emitida: **{num_boleta_pos}**" if num_boleta_pos else ""
            st.success(
                f"✅ Venta registrada: {rv['cantidad']}x {rv['nombre']} | Total: S/ {rv['total']:.2f} ({rv['metodo_pago']}). Stock restante: {rv['stock_restante']}{msg_boleta}"
            )
            if rv.get("deuda_fiado_actual") is not None:
                st.info(f"💳 Saldo fiado total de {rv.get('dni_fiado_ref', '')}: S/ {rv['deuda_fiado_actual']:.2f}")
            if isinstance(boleta_pos, dict):
                c_dl_pos, c_clr_pos = st.columns([3, 1])
                with c_dl_pos:
                    st.download_button(
                        label=f"🧾 Descargar Boleta {num_boleta_pos or ''}",
                        data=_generar_texto_boleta(boleta_pos),
                        file_name=f"{num_boleta_pos or 'boleta_pos'}.txt",
                        mime="text/plain",
                        use_container_width=True,
                        key="btn_dl_boleta_pos",
                    )
                with c_clr_pos:
                    if st.button("Ocultar", key="btn_ocultar_boleta_pos", use_container_width=True):
                        st.session_state.ultima_venta_pos = None
                        st.rerun()

        st.write("")
        st.markdown("---")

        # Lista de Pedidos Web por Recoger
        st.markdown("#### 📦 Pedidos Web por Recoger")

        if st.session_state.ultima_entrega_web is not None:
            ent = st.session_state.ultima_entrega_web
            bol_ent = ent.get("boleta") if isinstance(ent, dict) else None
            num_bol_ent = bol_ent.get("numero_boleta", "") if isinstance(bol_ent, dict) else ""
            st.success(
                f"✅ ¡Pedido #{ent.get('pedido_id')} marcado como Entregado! Venta registrada."
                + (f" Boleta generada: **{num_bol_ent}**" if num_bol_ent else "")
            )
            if isinstance(bol_ent, dict):
                c_dl_web, c_clr_web = st.columns([3, 1])
                with c_dl_web:
                    st.download_button(
                        label=f"🧾 Descargar Boleta {num_bol_ent}",
                        data=_generar_texto_boleta(bol_ent),
                        file_name=f"{num_bol_ent or 'boleta_web'}.txt",
                        mime="text/plain",
                        use_container_width=True,
                        key="btn_dl_boleta_web_entrega",
                    )
                with c_clr_web:
                    if st.button("Ocultar", key="btn_ocultar_entrega_web", use_container_width=True):
                        st.session_state.ultima_entrega_web = None
                        st.rerun()

        df_pedidos = negocio.obtener_pedidos()

        pedidos_reservados = []
        if not df_pedidos.empty and "estado" in df_pedidos.columns:
            for _, ped_row in df_pedidos.iterrows():
                if ped_row.get("estado") == "Reservado":
                    pedidos_reservados.append(ped_row)

        if pedidos_reservados:
            st.markdown(
                f'<div class="order-alert">'
                f'<strong>🔔 ¡Alerta de Pedidos Web!</strong> Hay <strong>{len(pedidos_reservados)}</strong> pedido(s) en estado <strong>\'Reservado\'</strong> pendientes de entrega.'
                f'</div>',
                unsafe_allow_html=True,
            )

        if df_pedidos.empty:
            st.info("No hay pedidos web registrados en el historial.")
        else:
            for _, p_row in df_pedidos.iterrows():
                p_id = int(p_row["id"])
                p_estado = str(p_row.get("estado", "")).strip()
                p_cli = str(p_row.get("cliente", ""))
                p_wsp = str(p_row.get("whatsapp", ""))
                p_tot = float(p_row.get("total", 0.0))
                p_items = str(p_row.get("resumen_items", "") or "")
                p_yape = str(p_row.get("codigo_yape", "")).strip()
                p_fecha = str(p_row.get("fecha_creacion", ""))

                color_estado = "#64748b"
                if p_estado == "Reservado":
                    color_estado = "#f59e0b"
                elif p_estado == "Entregado":
                    color_estado = "#10b981"
                elif p_estado in ("Cancelado", "Expirado"):
                    color_estado = "#ef4444"

                items_lista = [it.strip() for it in p_items.split(",") if it.strip()]
                if items_lista:
                    lis_html = "".join(f"<li>{html.escape(it)}</li>" for it in items_lista)
                    items_ul_html = f'<ul style="margin: 4px 0 4px 18px; padding: 0; color: #1e293b;">{lis_html}</ul>'
                else:
                    items_ul_html = '<div style="color:#64748b; margin-top:4px;">Sin detalle de ítems</div>'

                yape_txt = (
                    html.escape(p_yape)
                    if p_yape and p_yape.lower() not in ("nan", "none", "")
                    else "Sin código (Pago en efectivo)"
                )

                with st.container():
                    pedido_card_html = (
                        '<div style="background: #ffffff; border: 1px solid #e2e8f0; border-radius: 12px; padding: 12px; margin-bottom: 10px;">'
                        '<div style="display: flex; justify-content: space-between; align-items: center;">'
                        f'<strong>Pedido #{p_id} — {html.escape(p_cli)}</strong>'
                        f'<span style="background: {color_estado}; color: white; padding: 2px 8px; border-radius: 6px; font-size: 0.75rem; font-weight: bold;">{html.escape(p_estado)}</span>'
                        '</div>'
                        '<div style="font-size: 0.85rem; color: #475569; margin-top: 4px;">'
                        f'📱 Tel: <strong>{html.escape(p_wsp)}</strong> | 📅 {html.escape(p_fecha)} | 💰 <strong>S/ {p_tot:.2f}</strong>'
                        '</div>'
                        '<div style="font-size: 0.85rem; color: #1e293b; margin-top: 6px;">'
                        '<strong>🛒 Productos:</strong>'
                        f'{items_ul_html}'
                        '</div>'
                        '<div style="font-size: 0.8rem; color: #64748b; margin-top: 4px;">'
                        f'📲 Yape: <strong>{yape_txt}</strong>'
                        '</div>'
                        '</div>'
                    )
                    st.markdown(pedido_card_html, unsafe_allow_html=True)

                    if p_estado == "Reservado":
                        c_entregar, c_cancelar = st.columns(2)
                        with c_entregar:
                            if st.button("✅ Confirmar Entrega", key=f"btn_entregar_{p_id}", type="primary", use_container_width=True):
                                try:
                                    res_ent = negocio.gestionar_pedido_duena(p_id, "Entregado")
                                    st.session_state.ultima_entrega_web = (
                                        res_ent
                                        if isinstance(res_ent, dict)
                                        else {"pedido_id": p_id, "estado": "Entregado"}
                                    )
                                    st.rerun()
                                except Exception as e:
                                    st.error(f"Error al entregar pedido: {e}")
                        with c_cancelar:
                            if st.button("❌ Cancelar", key=f"btn_cancel_duena_{p_id}", use_container_width=True):
                                try:
                                    negocio.gestionar_pedido_duena(p_id, "Cancelado")
                                    st.warning(f"Pedido #{p_id} cancelado y unidades devueltas al inventario.")
                                    st.rerun()
                                except Exception as e:
                                    st.error(f"Error al cancelar: {e}")

    # -----------------------------------------------------------------
    # PESTAÑA 2: INVENTARIO (CREAR, EDITAR Y AUDITORÍA)
    # -----------------------------------------------------------------
    with tab2:
        if st.session_state.msg_inv_auditoria is not None:
            tipo_msg, texto_msg = st.session_state.msg_inv_auditoria
            st.session_state.msg_inv_auditoria = None
            if tipo_msg == "success":
                st.success(texto_msg)
            else:
                st.error(texto_msg)

        df_panel = negocio.obtener_panel_dueno()

        total_skus = len(df_panel)
        capital_total = sum(float(r["valor_inventario"]) for _, r in df_panel.iterrows()) if not df_panel.empty else 0.0
        alertas_rop = sum(1 for _, r in df_panel.iterrows() if r.get("estado_stock") == "REPONER URGENTE") if not df_panel.empty else 0
        vencidos_urgentes = sum(1 for _, r in df_panel.iterrows() if int(r.get("dias_vencer", 9999)) <= 10) if not df_panel.empty else 0

        st.markdown("#### 📌 Métricas Clave de Inventario (KPIs)")
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Total Productos", f"{total_skus} SKUs")
        k2.metric("Capital Invertido", f"S/ {capital_total:,.2f}")
        k3.metric("Alertas ROP", f"{alertas_rop} por reponer")
        k4.metric("Vencidos / Alerta", f"{vencidos_urgentes} en riesgo")

        st.write("")

        # Desplegable Plantilla Semilla / Importación Masiva Excel
        with st.expander("📥 / 📤 Plantilla Semilla e Importación Masiva Excel"):
            st.markdown("Descarga la plantilla oficial estandarizada de 12 columnas o sube tu archivo actualizado:")
            c_desc, c_sub = st.columns([1, 1])
            with c_desc:
                excel_semilla_bytes = negocio.generar_excel_semilla()
                st.download_button(
                    label="📥 Descargar Plantilla Semilla (.xlsx)",
                    data=excel_semilla_bytes,
                    file_name="inventario_semilla_bodega_express.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True,
                )
                st.caption("Plantilla estandarizada de 12 columnas para carga masiva de inventario.")

            with c_sub:
                archivo_excel = st.file_uploader("Subir archivo .xlsx de Inventario:", type=["xlsx"], key="file_up_excel")
                if archivo_excel is not None:
                    if st.button("🚀 Procesar e Importar Inventario", type="primary", use_container_width=True):
                        try:
                            res_procesamiento = negocio.procesar_excel_inventario(archivo_excel.getvalue())
                            st.session_state.msg_inv_auditoria = (
                                "success",
                                f"✅ Archivo procesado: {res_procesamiento['procesados']} filas procesadas, "
                                f"{res_procesamiento['corregidos']} corregidas, "
                                f"{res_procesamiento['costos_estimados']} costos estimados.",
                            )
                            st.rerun()
                        except Exception as e:
                            st.error(f"Error al procesar el archivo Excel: {e}")

        st.write("")

        # Bloque 1: Registrar Producto Nuevo
        ver_new = st.session_state.new_form_ver
        with st.expander("➕ Registrar Producto Nuevo", expanded=False):
            st.caption("Crea un producto nuevo en el catálogo. El código no debe existir previamente en inventario.")
            codigo_sugerido = negocio.sugerir_siguiente_codigo()

            c_n1, c_n2, c_n3 = st.columns([2, 4, 3])
            with c_n1:
                cod_new = st.text_input(
                    "Código *",
                    value=codigo_sugerido,
                    key=f"new_prod_cod_{ver_new}",
                    help="Código único del producto (ej: P054)",
                )
            with c_n2:
                nom_new = st.text_input(
                    "Nombre del Producto *",
                    placeholder="Ej: Arroz Extra Costeño 1kg",
                    key=f"new_prod_nom_{ver_new}",
                )
            with c_n3:
                cat_new = st.selectbox("Categoría *", CATEGORIAS_OFICIALES, key=f"new_prod_cat_{ver_new}")

            cod_new_limpio = cod_new.strip()
            prod_ya_existe = negocio.obtener_producto_por_codigo(cod_new_limpio) if cod_new_limpio else None
            if prod_ya_existe is not None:
                st.warning(
                    f"⚠️ El código '{cod_new_limpio}' ya existe ({prod_ya_existe.get('nombre', '')}). "
                    "Bloqueamos la creación para evitar sobrescribirlo; usa '✏️ Actualizar Producto Existente'."
                )

            c_n4, c_n5, c_n6 = st.columns(3)
            with c_n4:
                prov_new = st.text_input("Proveedor", value="Distribuidor General", key=f"new_prod_prov_{ver_new}")
            with c_n5:
                unid_new = st.text_input(
                    "Unidad de Compra",
                    value="Unidad",
                    placeholder="Caja, Fardo, Paquete, Unidad",
                    key=f"new_prod_unid_{ver_new}",
                )
            with c_n6:
                factor_new = st.number_input(
                    "Factor de Conversión (unid/paquete) *",
                    min_value=1,
                    value=1,
                    step=1,
                    key=f"new_prod_factor_{ver_new}",
                )

            c_n7, c_n8, c_n9 = st.columns(3)
            with c_n7:
                costo_new = st.number_input(
                    "Costo Paquete (S/) *",
                    min_value=0.01,
                    value=10.00,
                    step=1.00,
                    format="%.2f",
                    key=f"new_prod_costo_{ver_new}",
                )
            with c_n8:
                precio_new = st.number_input(
                    "Precio Venta Unitario (S/) *",
                    min_value=0.01,
                    value=12.00,
                    step=0.50,
                    format="%.2f",
                    key=f"new_prod_precio_{ver_new}",
                )
            with c_n9:
                stock_act_new = st.number_input(
                    "Stock Actual (unid) *",
                    min_value=0,
                    value=10,
                    step=1,
                    key=f"new_prod_stock_act_{ver_new}",
                )

            c_n10, c_n11, c_n12 = st.columns(3)
            with c_n10:
                stock_min_new = st.number_input(
                    "Stock Mínimo (referencial)",
                    min_value=0,
                    value=2,
                    step=1,
                    key=f"new_prod_stock_min_{ver_new}",
                )
            with c_n11:
                venc_new = st.date_input("Fecha de Vencimiento *", key=f"new_prod_venc_{ver_new}")
            with c_n12:
                img_new = st.text_input("URL de Imagen (opcional)", placeholder="https://...", key=f"new_prod_img_{ver_new}")

            if st.button(
                "💾 Registrar Producto",
                type="primary",
                use_container_width=True,
                disabled=(prod_ya_existe is not None),
                key="btn_registrar_prod_nuevo",
            ):
                if not cod_new_limpio:
                    st.error("El código del producto es obligatorio.")
                elif not nom_new.strip():
                    st.error("El nombre del producto es obligatorio.")
                elif negocio.obtener_producto_por_codigo(cod_new_limpio) is not None:
                    st.warning(f"⚠️ El código '{cod_new_limpio}' ya existe en el inventario.")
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
                    dialogo_abierto = True
                    _dialog_confirmar_creacion(datos_nuevo)

        # Bloque 2: Actualizar Producto Existente
        ver_edit = st.session_state.edit_form_ver
        with st.expander("✏️ Actualizar Producto Existente", expanded=False):
            st.caption("Busca por nombre o código y selecciona un producto para precargar y editar sus datos.")
            busq_edit = st.text_input(
                "Buscar producto por nombre o código:",
                placeholder="Ej: Leche, P001, arroz...",
                key="edit_busqueda_prod",
            )
            df_coinc = negocio.buscar_productos_coincidencias(busq_edit)

            if df_coinc.empty:
                st.info("No se encontraron productos coincidentes.")
            else:
                opciones_edit = [f"{r['codigo']} — {r['nombre']}" for _, r in df_coinc.iterrows()]
                sel_edit = st.selectbox("Coincidencias encontradas:", opciones_edit, key="edit_select_prod")
                cod_edit_sel = sel_edit.split(" — ")[0].strip()
                prod_sel = negocio.obtener_producto_por_codigo(cod_edit_sel)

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
                        prov_edit = st.text_input(
                            "Proveedor",
                            value=prod_sel.get("proveedor") or "Distribuidor General",
                            key=f"edit_prov_{suf}",
                        )
                    with c_e5:
                        unid_edit = st.text_input(
                            "Unidad de Compra",
                            value=prod_sel.get("unidad_compra") or "Unidad",
                            key=f"edit_unid_{suf}",
                        )
                    with c_e6:
                        factor_edit = st.number_input(
                            "Factor de Conversión (unid/paquete) *",
                            min_value=1,
                            value=max(1, int(prod_sel.get("factor_conversion", 1))),
                            step=1,
                            key=f"edit_factor_{suf}",
                        )

                    c_e7, c_e8, c_e9 = st.columns(3)
                    with c_e7:
                        costo_edit = st.number_input(
                            "Costo Paquete (S/) *",
                            min_value=0.01,
                            value=max(0.01, float(prod_sel.get("costo_paquete", 1.0))),
                            step=0.50,
                            format="%.2f",
                            key=f"edit_costo_{suf}",
                        )
                    with c_e8:
                        precio_edit = st.number_input(
                            "Precio Venta Unitario (S/) *",
                            min_value=0.01,
                            value=max(0.01, float(prod_sel.get("precio_venta_unit", 1.5))),
                            step=0.20,
                            format="%.2f",
                            key=f"edit_precio_{suf}",
                        )
                    with c_e9:
                        stock_act_edit = st.number_input(
                            "Stock Actual (unid) *",
                            min_value=0,
                            value=max(0, int(prod_sel.get("stock_actual", 0))),
                            step=1,
                            key=f"edit_stock_act_{suf}",
                        )

                    c_e10, c_e11, c_e12 = st.columns(3)
                    with c_e10:
                        stock_min_edit = st.number_input(
                            "Stock Mínimo (referencial)",
                            min_value=0,
                            value=max(0, int(prod_sel.get("stock_minimo", 2))),
                            step=1,
                            key=f"edit_stock_min_{suf}",
                        )
                    with c_e11:
                        fecha_pre = _parsear_fecha_segura(prod_sel.get("fecha_vencimiento", ""))
                        venc_edit = st.date_input("Fecha de Vencimiento *", value=fecha_pre, key=f"edit_venc_{suf}")
                    with c_e12:
                        img_edit = st.text_input(
                            "URL de Imagen (opcional)",
                            value=prod_sel.get("imagen_url") or "",
                            key=f"edit_img_{suf}",
                        )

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
                            dialogo_abierto = True
                            _dialog_confirmar_actualizacion(prod_sel, datos_edit)

        st.write("")

        # Tres formularios táctiles compactos
        st.markdown("#### ⚙️ Operaciones Rápidas de Inventario")
        f_rep, f_prec, f_merm = st.columns(3)

        with f_rep:
            with st.container():
                st.markdown("<div style='background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 12px; padding: 12px;'>", unsafe_allow_html=True)
                st.markdown("<strong>📦 Reponer Compra</strong>", unsafe_allow_html=True)
                if not df_panel.empty:
                    codigos_list = [f"{r['codigo']} — {r['nombre']}" for _, r in df_panel.iterrows()]
                    cod_rep_sel = st.selectbox("Producto:", codigos_list, key="rep_cod_sel")
                    cod_rep_val = cod_rep_sel.split(" — ")[0].strip()
                    cajas_rep = st.number_input("Cajas / Paquetes:", min_value=1, value=1, step=1, key="rep_cajas")
                    costo_rep = st.number_input("Costo Paquete (S/):", min_value=0.10, value=50.0, step=5.0, key="rep_costo")

                    if st.button("Registrar Ingreso", key="btn_rep_submit", use_container_width=True):
                        try:
                            nuevo_stk, alerta_m = negocio.registrar_compra_mercaderia(cod_rep_val, int(cajas_rep), float(costo_rep))
                            st.session_state.msg_inv_auditoria = ("success", f"Stock de {cod_rep_val} actualizado a {nuevo_stk} unid. {alerta_m}")
                            st.session_state.edit_form_ver += 1
                            st.rerun()
                        except Exception as e:
                            st.error(f"Error: {e}")
                else:
                    st.caption("Sin productos.")
                st.markdown("</div>", unsafe_allow_html=True)

        with f_prec:
            with st.container():
                st.markdown("<div style='background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 12px; padding: 12px;'>", unsafe_allow_html=True)
                st.markdown("<strong>🏷️ Cambiar Precio</strong>", unsafe_allow_html=True)
                if not df_panel.empty:
                    codigos_prec_list = [f"{r['codigo']} — {r['nombre']}" for _, r in df_panel.iterrows()]
                    cod_prec_sel = st.selectbox("Producto:", codigos_prec_list, key="prec_cod_sel")
                    cod_prec_val = cod_prec_sel.split(" — ")[0].strip()

                    prod_match = None
                    for _, r in df_panel.iterrows():
                        if r["codigo"] == cod_prec_val:
                            prod_match = r
                            break
                    costo_u_ref = float(prod_match["costo_unitario"]) if prod_match is not None else 0.0
                    precio_act_ref = float(prod_match["precio_venta_unit"]) if prod_match is not None else 1.0

                    nuevo_p_val = st.number_input("Nuevo Precio Unit (S/):", min_value=0.10, value=precio_act_ref, step=0.20, key="prec_val")
                    st.caption(f"Costo unitario actual: S/ {costo_u_ref:.2f}")

                    if st.button("Actualizar Precio", key="btn_prec_submit", use_container_width=True):
                        try:
                            negocio.cambiar_precio_publico(cod_prec_val, float(nuevo_p_val))
                            st.session_state.msg_inv_auditoria = ("success", f"¡Precio de {cod_prec_val} actualizado a S/ {float(nuevo_p_val):.2f}!")
                            st.session_state.edit_form_ver += 1
                            st.rerun()
                        except Exception as e:
                            st.error(f"Error: {e}")
                else:
                    st.caption("Sin productos.")
                st.markdown("</div>", unsafe_allow_html=True)

        with f_merm:
            with st.container():
                st.markdown("<div style='background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 12px; padding: 12px;'>", unsafe_allow_html=True)
                st.markdown("<strong>🗑️ Reportar Merma</strong>", unsafe_allow_html=True)
                if not df_panel.empty:
                    codigos_merm_list = [f"{r['codigo']} — {r['nombre']}" for _, r in df_panel.iterrows()]
                    cod_merm_sel = st.selectbox("Producto:", codigos_merm_list, key="merm_cod_sel")
                    cod_merm_val = cod_merm_sel.split(" — ")[0].strip()
                    cant_merm = st.number_input("Unidades mermadas:", min_value=1, value=1, step=1, key="merm_cant")
                    motivo_merm = st.selectbox("Motivo:", ["Vencido", "Dañado / Roto", "Deterioro", "Robo / Pérdida", "Otro"], key="merm_motivo")

                    if st.button("Registrar Pérdida", key="btn_merm_submit", use_container_width=True):
                        try:
                            perdida = negocio.reportar_merma_producto(cod_merm_val, int(cant_merm), motivo_merm)
                            st.session_state.msg_inv_auditoria = ("success", f"Merma registrada en {cod_merm_val}. Pérdida calculada: S/ {perdida:.2f}")
                            st.session_state.edit_form_ver += 1
                            st.rerun()
                        except Exception as e:
                            st.error(f"Error: {e}")
                else:
                    st.caption("Sin productos.")
                st.markdown("</div>", unsafe_allow_html=True)

        st.write("")
        st.markdown("---")

        # Consola de Consultas Inteligentes
        st.markdown("#### 💬 Consola de Consultas Inteligentes")
        st.caption("Haz preguntas en lenguaje natural sobre stock, vencimientos, márgenes o valor de inventario.")

        b_q1, b_q2, b_q3, b_q4 = st.columns(4)
        pregunta_ejecutar = ""
        with b_q1:
            if st.button("📦 ¿Qué debo pedir?", use_container_width=True, key="btn_q_reponer"):
                pregunta_ejecutar = "¿Qué debo pedir?"
        with b_q2:
            if st.button("📅 ¿Qué vence pronto?", use_container_width=True, key="btn_q_vence"):
                pregunta_ejecutar = "¿Qué productos vencen pronto?"
        with b_q3:
            if st.button("📉 ¿Qué deja poco margen?", use_container_width=True, key="btn_q_margen"):
                pregunta_ejecutar = "¿Qué productos tienen bajo margen de ganancia?"
        with b_q4:
            if st.button("💰 ¿Cuánto capital tengo?", use_container_width=True, key="btn_q_capital"):
                pregunta_ejecutar = "¿Cuánto capital tengo invertido en inventario?"

        txt_libre = st.text_input(
            "Escribe tu consulta personalizada:",
            placeholder="Ej: ¿Qué productos de limpieza tenemos?, ¿Cuánto arroz queda?...",
            key="input_consulta_libre",
        )

        if txt_libre.strip():
            pregunta_ejecutar = txt_libre.strip()

        if pregunta_ejecutar:
            resp_texto, df_resultado = negocio.responder_consulta(pregunta_ejecutar)
            st.markdown(
                f'<div style="background: #eff6ff; border-left: 4px solid #3b82f6; padding: 12px 16px; border-radius: 8px; margin: 12px 0;">{resp_texto}</div>',
                unsafe_allow_html=True,
            )
            if not df_resultado.empty:
                st.dataframe(df_resultado, use_container_width=True)

        st.write("")
        st.markdown("---")

        # Tabla completa de negocio.obtener_panel_dueno()
        st.markdown("#### 📋 Detalle Completo del Inventario")
        if df_panel.empty:
            st.info("El inventario se encuentra actualmente vacío.")
        else:
            st.dataframe(df_panel, use_container_width=True)

        st.write("")
        st.markdown("---")

        # Historial de Cambios e Inventario (Auditoría Reversible)
        st.markdown("#### 🕘 Historial de Cambios e Inventario (Auditoría Reversible)")
        df_hist = negocio.obtener_historial_cambios()
        if df_hist.empty:
            st.info("Aún no hay cambios registrados en el historial de auditoría.")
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
                    '<span style="background:#E5E7EB; color:#4B5563; padding:2px 8px; border-radius:6px; font-size:0.75rem; font-weight:700;">Revertido</span>'
                    if es_revertido
                    else '<span style="background:#DCFCE7; color:#166534; padding:2px 8px; border-radius:6px; font-size:0.75rem; font-weight:700;">Activo</span>'
                )

                col_h_info, col_h_btn = st.columns([5, 1.3], vertical_alignment="center")
                with col_h_info:
                    st.markdown(
                        '<div style="background:#FFFFFF; border:1px solid #E5E7EB; border-radius:10px; padding:0.7rem 0.9rem; margin-bottom:0.4rem;">'
                        '<div style="display:flex; justify-content:space-between; align-items:center;">'
                        f'<span><strong>#{c_id} • {html.escape(c_acc)}</strong> — <code>{html.escape(c_cod)}</code> {html.escape(c_nom)}</span>'
                        f'{badge_rev}'
                        '</div>'
                        f'<div style="font-size:0.82rem; color:#4B5563; margin-top:0.25rem;">{html.escape(c_res)}</div>'
                        f'<div style="font-size:0.75rem; color:#9CA3AF; margin-top:0.15rem;">📅 {html.escape(c_fecha)}</div>'
                        '</div>',
                        unsafe_allow_html=True,
                    )
                with col_h_btn:
                    if not es_revertido:
                        if st.button("↩️ Revertir", key=f"btn_rev_cambio_{c_id}", use_container_width=True):
                            dialogo_abierto = True
                            _dialog_confirmar_reversion(h_row)
                    else:
                        st.button("Revertido", disabled=True, key=f"btn_rev_dis_{c_id}", use_container_width=True)

    # -----------------------------------------------------------------
    # PESTAÑA 3: BOLETAS, CLIENTES Y FIADOS
    # -----------------------------------------------------------------
    with tab3:
        if st.session_state.msg_fiado_admin is not None:
            st.success(st.session_state.msg_fiado_admin)
            st.session_state.msg_fiado_admin = None

        # 1. Historial de Boletas
        st.markdown("#### 🧾 Historial de Boletas")
        df_boletas = negocio.obtener_boletas()
        if df_boletas.empty:
            st.info("Aún no se han emitido boletas.")
        else:
            boletas_recs = list(reversed(df_boletas.to_dict(orient="records")))
            cols_vista = [c for c in ["numero_boleta", "fecha", "cliente_nombre", "cliente_dni", "metodo_pago", "origen", "total"] if c in df_boletas.columns]
            st.dataframe(df_boletas.iloc[::-1][cols_vista] if cols_vista else df_boletas.iloc[::-1], use_container_width=True)

            opciones_bol = [
                f"{b.get('numero_boleta', '')} — {b.get('cliente_nombre', 'Cliente General')} | S/ {float(b.get('total', 0.0)):.2f} ({b.get('fecha', '')})"
                for b in boletas_recs
            ]
            sel_bol_lbl = st.selectbox("Selecciona una boleta para ver su detalle y descargar:", opciones_bol, key="sel_boleta_detalle")
            idx_bol = opciones_bol.index(sel_bol_lbl)
            bol_sel = boletas_recs[idx_bol]

            c_b_det, c_b_dl = st.columns([3, 1.3], vertical_alignment="top")
            with c_b_det:
                items_bol = _parsear_items_boleta(bol_sel.get("items_json"))
                items_bol_html = "".join(
                    f"<li>{int(it.get('cantidad', 1))}x {html.escape(str(it.get('nombre', it.get('codigo', ''))))} — S/ {float(it.get('precio_unit', 0.0)):.2f} c/u</li>"
                    for it in items_bol
                    if isinstance(it, dict)
                )
                st.markdown(
                    '<div style="background:#F8FAFC; border:1px solid #E2E8F0; border-radius:10px; padding:0.9rem;">'
                    f'<div style="font-weight:800; color:#054204;">Boleta {html.escape(str(bol_sel.get("numero_boleta", "")))}</div>'
                    f'<div style="font-size:0.85rem; color:#475569; margin-top:0.25rem;">'
                    f'👤 <strong>Cliente:</strong> {html.escape(str(bol_sel.get("cliente_nombre", "Cliente General")))} '
                    f'| DNI: <strong>{html.escape(str(bol_sel.get("cliente_dni", "") or "-"))}</strong><br>'
                    f'💳 <strong>Método:</strong> {html.escape(str(bol_sel.get("metodo_pago", "")))} '
                    f'| 🏷️ <strong>Origen:</strong> {html.escape(str(bol_sel.get("origen", "")))} '
                    f'| 📅 {html.escape(str(bol_sel.get("fecha", "")))}'
                    '</div>'
                    f'<ul style="margin:0.5rem 0 0.5rem 1.2rem; font-size:0.86rem;">{items_bol_html or "<li>Sin detalle</li>"}</ul>'
                    f'<div style="font-weight:800; color:#1D6517;">Total: S/ {float(bol_sel.get("total", 0.0)):.2f}</div>'
                    '</div>',
                    unsafe_allow_html=True,
                )
            with c_b_dl:
                num_b = str(bol_sel.get("numero_boleta", "boleta"))
                st.download_button(
                    label=f"⬇️ Descargar {num_b}",
                    data=_generar_texto_boleta(bol_sel),
                    file_name=f"{num_b}.txt",
                    mime="text/plain",
                    use_container_width=True,
                    key=f"btn_dl_bol_{num_b}",
                )

        st.write("")
        st.markdown("---")

        # 2. Historial de Clientes y Compras
        st.markdown("#### 👥 Historial de Clientes y Compras")
        df_clientes = negocio.obtener_historial_clientes()
        if df_clientes.empty:
            st.info("Aún no se registran compras asociadas a clientes.")
        else:
            st.dataframe(df_clientes, use_container_width=True)

        st.write("")
        st.markdown("---")

        # 3. Consulta de Saldo por DNI y Abono a Cuenta Fiada
        st.markdown("#### 🔍 Consulta de Saldo Fiado por DNI")
        c_cdni, c_cbtn = st.columns([3, 1], vertical_alignment="bottom")
        with c_cdni:
            dni_cons_admin = st.text_input("DNI del Cliente a consultar:", max_chars=12, placeholder="Ej: 12345678", key="admin_cons_dni")
        with c_cbtn:
            btn_cons_admin = st.button("Consultar Saldo", use_container_width=True, key="btn_admin_cons_dni")

        if btn_cons_admin:
            if not dni_cons_admin.strip():
                st.warning("Ingresa un número de DNI para consultar.")
            else:
                info_f = negocio.consultar_fiado(dni_cons_admin.strip())
                if info_f is not None:
                    deuda_act = float(info_f["deuda_actual"])
                    lim_cred = float(info_f["limite_credito"])
                    disp_cred = max(0.0, lim_cred - deuda_act)
                    st.info(
                        f"👤 **{info_f.get('nombre', '')}** (DNI {info_f.get('dni', '')}) — "
                        f"Deuda actual: **S/ {deuda_act:.2f}** | Límite: S/ {lim_cred:.2f} | Disponible: S/ {disp_cred:.2f}"
                    )
                else:
                    st.info("No se encontró cuenta de fiado registrada con ese DNI.")

        st.write("")
        st.markdown("#### 💳 Registrar Abono a Cuenta Fiada")
        c_ab1, c_ab2, c_ab3 = st.columns([2, 2, 2])
        with c_ab1:
            abono_dni = st.text_input("DNI del Cliente *", max_chars=12, key="abono_dni_input")
        with c_ab2:
            abono_nom = st.text_input("Nombre del Cliente", key="abono_nom_input")
        with c_ab3:
            abono_monto = st.number_input("Monto del Abono (S/) *", min_value=0.50, value=10.0, step=1.0, key="abono_monto_input")

        if st.button("📥 Registrar Abono", type="primary", use_container_width=True, key="btn_abono_submit"):
            if not abono_dni.strip():
                st.warning("Debes ingresar el DNI del cliente.")
            else:
                try:
                    nueva_deuda = negocio.abonar_fiado(
                        dni=abono_dni.strip(),
                        nombre=abono_nom.strip(),
                        monto_abono=float(abono_monto),
                    )
                    st.session_state.msg_fiado_admin = (
                        f"✅ Abono de S/ {abono_monto:.2f} registrado con éxito. "
                        f"Nueva deuda actual de {abono_dni.strip()}: S/ {nueva_deuda:.2f}"
                    )
                    st.rerun()
                except Exception as e:
                    st.error(f"Error al registrar abono: {e}")

    # -----------------------------------------------------------------
    # PESTAÑA 4: ANALÍTICA DE VENTAS
    # -----------------------------------------------------------------
    with tab4:
        st.markdown("#### 📈 Tablero de Analítica Comercial e Inventario")

        col_g1, col_g2 = st.columns(2)
        with col_g1:
            st.markdown("##### 📅 Ventas por Día de la Semana")
            df_dia_sem = negocio.obtener_ventas_por_dia_semana()
            if not df_dia_sem.empty:
                st.bar_chart(df_dia_sem)
            else:
                st.info("Aún no hay ventas registradas por día de la semana.")

        with col_g2:
            st.markdown("##### 📆 Ventas por Mes")
            df_mes = negocio.obtener_ventas_por_mes()
            if not df_mes.empty:
                st.bar_chart(df_mes)
            else:
                st.info("Aún no hay ventas registradas por mes.")

        st.write("")
        col_g3, col_g4 = st.columns(2)
        with col_g3:
            st.markdown("##### 🏆 Top Productos Más Vendidos")
            df_top = negocio.obtener_top_productos_vendidos()
            if not df_top.empty:
                st.bar_chart(df_top)
            else:
                st.info("Aún no hay ventas registradas para calcular el Top de productos.")

        with col_g4:
            st.markdown("##### 💰 Ingresos por Método de Pago")
            df_pagos = negocio.obtener_resumen_ventas_metodo()
            if not df_pagos.empty:
                st.bar_chart(df_pagos)
            else:
                st.info("Aún no hay ventas registradas para mostrar ingresos por método de pago.")

        st.write("")
        st.markdown("##### 📦 Valorización de Inventario por Categoría")
        df_val = negocio.obtener_resumen_financiero_categorias()
        if not df_val.empty:
            st.bar_chart(df_val)
        else:
            st.info("No hay datos de inventario para mostrar la valorización por categoría.")

    # -----------------------------------------------------------------
    # PESTAÑA 5: SIMULADOR Y COMPRA ÓPTIMA
    # -----------------------------------------------------------------
    with tab5:
        df_panel_sim = negocio.obtener_panel_dueno()

        st.markdown("#### 🎯 Simulador de Precios, Elasticidad y Márgenes")
        st.caption("Evalúa el impacto en la utilidad mensual antes de cambiar precios en tienda.")

        if df_panel_sim.empty:
            st.warning("Debes cargar productos en inventario para usar el simulador.")
        else:
            opciones_sim = [f"{r['codigo']} — {r['nombre']}" for _, r in df_panel_sim.iterrows()]
            c_s1, c_s2, c_s3 = st.columns([3, 2, 2])
            with c_s1:
                sel_sim = st.selectbox("Selecciona Producto para Simular:", opciones_sim, key="sim_prod_sel")
                cod_sim = sel_sim.split(" — ")[0].strip()

                prod_sel_row = None
                for _, r in df_panel_sim.iterrows():
                    if r["codigo"] == cod_sim:
                        prod_sel_row = r
                        break

            with c_s2:
                precio_base = float(prod_sel_row["precio_venta_unit"]) if prod_sel_row is not None else 1.0
                sim_nuevo_precio = st.number_input(
                    "Nuevo Precio Propuesto (S/):",
                    min_value=0.10,
                    value=precio_base,
                    step=0.20,
                    key="sim_nuevo_p_input",
                )

            with c_s3:
                sim_volumen = st.number_input(
                    "Volumen Mensual Estimado (unid):",
                    min_value=1,
                    value=40,
                    step=5,
                    key="sim_volumen_input",
                )

            try:
                res_sim = negocio.simular_precio_producto(cod_sim, float(sim_nuevo_precio), int(sim_volumen))
                m_sim1, m_sim2, m_sim3, m_sim4 = st.columns(4)
                m_sim1.metric("Margen Unitario", f"S/ {res_sim['margen_unit']:.2f}")
                m_sim2.metric("Margen Comercial", f"{res_sim['margen_pct']:.1f}%")
                m_sim3.metric("Utilidad Mensual", f"S/ {res_sim['utilidad_mensual']:.2f}")
                m_sim4.metric(
                    "Diferencia vs Actual",
                    f"S/ {res_sim['diferencia_utilidad']:+.2f}",
                    delta=f"{res_sim['diferencia_utilidad']:.2f}",
                )

                st.write("")
                if st.button("🏷️ Aplicar este precio en tienda", type="primary", key="btn_aplicar_precio_tienda"):
                    try:
                        negocio.cambiar_precio_publico(cod_sim, float(sim_nuevo_precio))
                        st.success(f"¡Precio de '{res_sim['nombre']}' actualizado a S/ {sim_nuevo_precio:.2f} con éxito!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"No se pudo aplicar el precio: {e}")

            except Exception as e:
                st.error(f"Error en la simulación: {e}")

        st.write("")
        st.markdown("---")

        st.markdown("#### 🧠 Compra Óptima de Reposición con Presupuesto")
        st.caption("Algoritmo industrial que prioriza quiebres de stock (ROP) y rentabilidad dentro de tu presupuesto.")

        c_pres, c_btn_opt = st.columns([3, 2])
        with c_pres:
            presupuesto_val = st.number_input(
                "Presupuesto Disponible para Compras (S/):",
                min_value=10.0,
                value=500.0,
                step=50.0,
                key="presupuesto_opt_input",
            )
        with c_btn_opt:
            st.write("")
            st.write("")
            st.button("⚙️ Calcular Compra Óptima", type="primary", use_container_width=True, key="btn_calc_optima")

        df_rec, total_gastado, vuelto, msgs_prov = negocio.calcular_compra_optima(float(presupuesto_val))

        k_opt1, k_opt2, k_opt3 = st.columns(3)
        k_opt1.metric("Presupuesto Asignado", f"S/ {presupuesto_val:.2f}")
        k_opt2.metric("Inversión Sugerida", f"S/ {total_gastado:.2f}")
        k_opt3.metric("Vuelto / Saldo Libre", f"S/ {vuelto:.2f}")

        st.write("")
        st.markdown("##### 📦 Sugerencia de Compra por Producto:")
        if df_rec.empty:
            st.info("Con el presupuesto actual no se requieren compras urgentes o el monto no alcanza para comprar cajas completas.")
        else:
            st.dataframe(df_rec, use_container_width=True)

            st.write("")
            st.markdown("##### 📲 Mensajes Listos para WhatsApp a Proveedores:")
            for prov_nombre, mensaje_texto in msgs_prov.items():
                with st.expander(f"📦 Pedido para: {prov_nombre}"):
                    st.code(mensaje_texto, language="markdown")
                    st.caption("Copia este mensaje formal y envíaselo por WhatsApp a tu proveedor.")

        st.write("")
        st.markdown("---")
        st.markdown("#### 📉 Productos en Alerta de Stock vs. Punto de Reorden (ROP)")
        df_crit = negocio.obtener_comparativa_stock_critico()
        if not df_crit.empty:
            st.bar_chart(df_crit)
        else:
            st.success("✅ No hay productos en alerta crítica de stock (todos superan su Punto de Reorden ROP).")

    # Auto-actualización periódica si fue activada (evitando bloquear modales)
    if auto_refresh and not dialogo_abierto:
        time.sleep(30)
        st.rerun()


pg = st.navigation(
    [
        st.Page(pagina_tienda, title="MINIMARKET MARTITA", icon="🏪", default=True),
        st.Page(pagina_admin, title="Administración — Minimarket Martita", icon="🔐", url_path="admin"),
    ],
    position="hidden",
)
pg.run()
