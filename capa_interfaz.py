"""
capa_interfaz.py
================
Capa de Presentación y Experiencia de Usuario (UI/UX Móvil) para 'Bodega Express'.
Especialidad: Frontend Mobile-First con Streamlit.

REGLAS ESTRICTAS DE ARQUITECTURA:
- Importar EXCLUSIVAMENTE streamlit as st, capa_negocio as negocio y time.
- PROHIBIDO importar sqlite3 o hacer cálculos matemáticos con pandas aquí.
- Toda la lógica de negocio y persistencia proviene de 'negocio'.
"""

import time
import streamlit as st
import capa_negocio as negocio

# Inicialización obligatoria del sistema (tablas y datos semilla)
negocio.iniciar_sistema()

# Configuración de página optimizada para visualización clara y limpia
st.set_page_config(
    page_title="MINIMARKET MARTITA",
    page_icon="🏪",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# =====================================================================
# ESTILOS CSS PERSONALIZADOS (TEMA CLARO / MODERNO / MOBILE-FIRST)
# =====================================================================
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

    html, body, [class*="css"] {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    }

    /* Ocultar por completo la barra superior nativa de Streamlit y Deploy */
    header[data-testid="stHeader"],
    #MainMenu,
    footer,
    .stDeployButton {
        display: none !important;
        visibility: hidden !important;
    }

    /* Reducción de espaciados nativos para evitar recortes superiores */
    .block-container {
        padding-top: 1rem !important;
        padding-bottom: 2.5rem !important;
        padding-left: 1rem !important;
        padding-right: 1rem !important;
        max-width: 100% !important;
        background-color: #FFFFFF;
    }

    /* Título en panel privado */
    .titulo-bodega {
        color: #111827 !important;
        font-weight: 800 !important;
    }

    /* Botones táctiles cómodos */
    .stButton > button {
        border-radius: 12px !important;
        min-height: 44px !important;
        font-weight: 600 !important;
        font-size: 0.92rem !important;
        transition: transform 0.15s ease, box-shadow 0.15s ease !important;
    }
    .stButton > button:active {
        transform: scale(0.98) !important;
    }

    /* Botón de enlace (link_button) estilizado */
    .stLinkButton > a {
        border-radius: 12px !important;
        min-height: 44px !important;
        font-weight: 700 !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
        background-color: #25D366 !important;
        color: #FFFFFF !important;
        border: none !important;
        text-decoration: none !important;
        box-shadow: 0 4px 12px rgba(37, 211, 102, 0.28) !important;
    }
    .stLinkButton > a:hover {
        background-color: #20bd5a !important;
        color: #FFFFFF !important;
    }

    /* Línea inferior suave del Header */
    .martita-header-line {
        border-bottom: 1px solid #E2E8F0;
        margin: 0.55rem 0 0.95rem 0;
    }

    /* Banner Promocional Principal (2 bloques ~215px) */
    .martita-banner-wrap {
        display: flex;
        flex-wrap: wrap;
        border-radius: 18px;
        overflow: hidden;
        min-height: 215px;
        box-shadow: 0 6px 20px rgba(15, 23, 42, 0.06);
        margin-bottom: 0.9rem;
    }
    .martita-banner-left {
        flex: 1.45 1 320px;
        background: linear-gradient(135deg, #E11D48 0%, #BE123C 100%);
        color: #FFFFFF;
        padding: 24px 28px;
        display: flex;
        flex-direction: column;
        justify-content: center;
    }
    .martita-banner-right {
        flex: 1 1 270px;
        background-color: #FFD60A;
        color: #0F172A;
        padding: 20px 24px;
        display: flex;
        flex-direction: column;
        justify-content: center;
    }

    /* Franja intermedia de recojo en tienda */
    .st-key-franja_recojo {
        border: 1px solid #E2E8F0 !important;
        border-radius: 12px !important;
        background-color: #FFFFFF !important;
        padding: 8px 14px !important;
        margin-bottom: 0.9rem !important;
    }

    /* Categorías circulares: CSS aislado EXCLUSIVAMENTE a .st-key-fila_categorias button */
    .st-key-fila_categorias button {
        width: 62px !important;
        height: 62px !important;
        min-height: 62px !important;
        border-radius: 50% !important;
        margin: 0 auto !important;
        padding: 0 !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
        font-size: 1.45rem !important;
        background-color: #F8FAFC !important;
        border: 1.5px solid #E2E8F0 !important;
        color: #0F172A !important;
        box-shadow: 0 2px 6px rgba(15, 23, 42, 0.04) !important;
    }
    .st-key-fila_categorias button:hover {
        border-color: #E11D48 !important;
        background-color: #FFF1F2 !important;
    }
    .st-key-fila_categorias button[kind="primary"] {
        border: 2px solid #E11D48 !important;
        background-color: #FFF1F2 !important;
        color: #E11D48 !important;
    }
    .cat-label-text {
        text-align: center;
        font-size: 0.76rem;
        font-weight: 600;
        color: #334155;
        min-height: 2.4em;
        line-height: 1.2;
        margin-top: 6px;
        display: flex;
        align-items: flex-start;
        justify-content: center;
    }
    .cat-label-active {
        color: #E11D48 !important;
        font-weight: 700 !important;
    }

    /* Tarjetas compactas de producto en grilla */
    .st-key-grid_catalogo [data-testid="stVerticalBlockBorderWrapper"] {
        background-color: #FFFFFF !important;
        border: 1px solid #E2E8F0 !important;
        border-radius: 14px !important;
        padding: 10px !important;
        box-shadow: 0 2px 8px rgba(15, 23, 42, 0.03) !important;
    }
    .prod-badge-slot {
        min-height: 24px;
        margin-bottom: 6px;
        display: flex;
        align-items: center;
    }
    .badge-fefo {
        background-color: #E11D48;
        color: #FFFFFF;
        font-size: 0.70rem;
        font-weight: 800;
        padding: 2px 8px;
        border-radius: 999px;
        display: inline-block;
        letter-spacing: 0.3px;
    }
    .prod-visual-box {
        height: 88px;
        background-color: #F8FAFC;
        border-radius: 10px;
        display: flex;
        align-items: center;
        justify-content: center;
        margin-bottom: 8px;
        overflow: hidden;
    }
    .prod-visual-box img {
        max-height: 80px;
        max-width: 100%;
        object-fit: contain;
        border-radius: 6px;
    }
    .prod-title-uniform {
        font-size: 0.88rem;
        font-weight: 700;
        color: #0F172A;
        min-height: 2.6em;
        line-height: 1.3;
        margin-bottom: 4px;
        display: -webkit-box;
        -webkit-line-clamp: 2;
        -webkit-box-orient: vertical;
        overflow: hidden;
    }
    .prod-meta {
        font-size: 0.74rem;
        color: #64748B;
        margin-bottom: 4px;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
    }
    .prod-price-row {
        display: flex;
        align-items: baseline;
        gap: 6px;
        margin: 4px 0 8px 0;
        min-height: 26px;
    }
    .precio-anterior {
        font-size: 0.80rem;
        color: #94A3B8;
        text-decoration: line-through;
    }
    .precio-destacado {
        font-size: 1.15rem;
        font-weight: 800;
        color: #059669;
    }
    }

    /* Panel lateral del carrito */
    .st-key-panel_carrito_lateral {
        background-color: #FFFFFF !important;
        border: 1px solid #E2E8F0 !important;
        border-radius: 16px !important;
        padding: 14px !important;
        box-shadow: 0 4px 16px rgba(15, 23, 42, 0.06) !important;
    }

    /* Estilos conservados para Modo 2 (Panel Dueña) */
    .order-alert {
        background: #fef3c7;
        border-left: 4px solid #f59e0b;
        padding: 12px 16px;
        border-radius: 8px;
        margin-bottom: 16px;
    }
    [data-testid="stMetricValue"] {
        font-size: 1.4rem !important;
        font-weight: 800 !important;
    }
    .stTabs [data-baseweb="tab-list"] {
        gap: 6px;
    }
    .stTabs [data-baseweb="tab"] {
        border-radius: 10px;
        padding: 10px 14px;
        font-weight: 600;
        font-size: 0.95rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# =====================================================================
# INICIALIZACIÓN DE VARIABLES DE ESTADO (SESSION STATE)
# =====================================================================
if "autenticado" not in st.session_state:
    st.session_state.autenticado = False

if "mostrar_login" not in st.session_state:
    st.session_state.mostrar_login = False

if "carrito" not in st.session_state:
    st.session_state.carrito = []

if "ultimo_pedido" not in st.session_state:
    st.session_state.ultimo_pedido = None

if "consulta_consola_pregunta" not in st.session_state:
    st.session_state.consulta_consola_pregunta = ""

st.session_state.setdefault("ver_carrito", False)
st.session_state.setdefault("cat_activa", "Todas")


# =====================================================================
# FUNCIONES AUXILIARES DE PRESENTACIÓN
# =====================================================================
def _obtener_icono_categoria(categoria: str) -> str:
    """Retorna un emoji temático según la categoría del producto."""
    cat = str(categoria).lower().strip()
    if "abarrote" in cat:
        return "🍚"
    elif "aceite" in cat:
        return "🛢️"
    elif "lacteo" in cat or "lácteo" in cat:
        return "🥛"
    elif "bebida" in cat or "gaseosa" in cat:
        return "🥤"
    elif "galleta" in cat or "snack" in cat:
        return "🍪"
    elif "conserva" in cat or "atun" in cat or "atún" in cat:
        return "🥫"
    elif "limpieza" in cat or "detergente" in cat or "jabon" in cat or "jabón" in cat:
        return "🧼"
    return "📦"


def _es_url_valida(url: str) -> bool:
    """Valida si un string parece una URL HTTP/HTTPS válida para imagen."""
    if not url or not isinstance(url, str):
        return False
    u = url.strip().lower()
    return (u.startswith("http://") or u.startswith("https://")) and len(u) > 10


def _agregar_al_carrito(codigo: str, nombre: str, precio_unit: float, stock_max: int) -> None:
    """Gestiona la incorporación de un ítem al carrito de reserva del cliente."""
    cod = str(codigo).strip()
    for item in st.session_state.carrito:
        if item["codigo"] == cod:
            if item["cantidad"] < stock_max:
                item["cantidad"] += 1
                st.toast(f"¡Agregado! {nombre} ({item['cantidad']} en carrito)", icon="🛒")
            else:
                st.toast(f"Stock máximo disponible alcanzado ({stock_max} unid.)", icon="⚠️")
            return

    st.session_state.carrito.append({
        "codigo": cod,
        "nombre": str(nombre).strip(),
        "cantidad": 1,
        "precio_unit": float(precio_unit),
    })
    st.toast(f"¡Agregado al carrito! {nombre}", icon="🛒")


# =====================================================================
# MODO 1: VISTA PÚBLICA PARA CLIENTES (autenticado == False)
# (100% amigable para el vecino — CERO mención de panel o dueña)
# =====================================================================
if not st.session_state.autenticado:
    # Carga de catálogo para clientes (reglas FEFO aplicadas en negocio)
    df_catalogo = negocio.obtener_catalogo_cliente()

    # Conteo total de ítems en carrito (Python puro)
    total_items_carrito = sum(int(item.get("cantidad", 0)) for item in st.session_state.carrito)

    # 1. ENCABEZADO EN UNA SOLA FILA LIMPIA
    col_h_brand, col_h_search, col_h_cart = st.columns([2.2, 4.3, 1.5], vertical_alignment="center")
    with col_h_brand:
        st.markdown(
            """
            <div style='display:flex; align-items:center; gap:10px;'>
                <div style='width:42px; height:42px; border-radius:11px; background:#FFF1F2; border:1px solid #FECDD3; display:flex; align-items:center; justify-content:center; font-size:1.5rem;'>🏪</div>
                <div style='line-height:1.1;'>
                    <div style='font-size:0.74rem; font-weight:700; letter-spacing:0.6px; color:#0F172A;'>MINIMARKET</div>
                    <div style='font-size:1.22rem; font-weight:800; color:#E11D48;'>MARTITA</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with col_h_search:
        texto_busqueda = st.text_input(
            "Buscar producto",
            placeholder="¿Qué estás buscando hoy? Ej: Leche, arroz, galletas...",
            label_visibility="collapsed",
            key="filtro_nombre_cliente",
        )
    with col_h_cart:
        if st.button(
            f"🛒 Tu Carrito ({total_items_carrito})",
            key="btn_toggle_carrito",
            type="primary" if st.session_state.ver_carrito else "secondary",
            use_container_width=True,
        ):
            st.session_state.ver_carrito = not st.session_state.ver_carrito
            st.rerun()

    st.markdown("<div class='martita-header-line'></div>", unsafe_allow_html=True)

    # 2. BANNER PRINCIPAL PROMOCIONAL (ALTO ~215px) + OFERTAS FEFO
    df_ofertas = (
        df_catalogo[df_catalogo["en_oferta"] == True]
        if (not df_catalogo.empty and "en_oferta" in df_catalogo.columns)
        else df_catalogo
    )

    if df_ofertas.empty:
        bloque_ofertas_html = (
            "<div style='font-size:0.74rem; font-weight:800; letter-spacing:0.6px; text-transform:uppercase; margin-bottom:6px;'>⚡ OFERTAS RELÁMPAGO FEFO (-20%)</div>"
            "<div style='font-size:1.12rem; font-weight:800; line-height:1.25; margin-bottom:6px;'>¡Precios justos todos los días!</div>"
            "<div style='font-size:0.85rem; line-height:1.45; color:#1E293B;'>En este momento no hay productos en liquidación por vencimiento cercano. Descubre todo nuestro catálogo fresco de la tienda.</div>"
        )
    else:
        tarjetas_of_html = []
        mostrados = 0
        for _, of_row in df_ofertas.iterrows():
            if mostrados >= 2:
                break
            nom_of = str(of_row.get("nombre") or "").strip().replace("<", "&lt;").replace(">", "&gt;")
            p_orig = float(of_row.get("precio_venta_unit") or 0.0)
            p_fin = float(of_row.get("precio_final") or 0.0)
            stk_of = int(of_row.get("stock_actual") or 0)
            tarjetas_of_html.append(
                f"<div style='background:rgba(255,255,255,0.65); border-radius:10px; padding:7px 11px; margin-top:6px; display:flex; justify-content:space-between; align-items:center; gap:8px;'>"
                f"<div style='font-size:0.83rem; font-weight:700; color:#0F172A;'>{nom_of} <span style='font-weight:500; font-size:0.74rem; color:#334155;'>({stk_of} unid.)</span></div>"
                f"<div style='white-space:nowrap;'><span style='font-size:0.74rem; text-decoration:line-through; color:#64748B; margin-right:5px;'>S/ {p_orig:.2f}</span><span style='font-size:0.96rem; font-weight:800; color:#BE123C;'>S/ {p_fin:.2f}</span></div>"
                f"</div>"
            )
            mostrados += 1

        total_ofertas = len(df_ofertas)
        pie_extra = (
            f"<div style='font-size:0.74rem; font-weight:700; margin-top:7px; color:#0F172A;'>+ {total_ofertas - 2} oferta(s) adicional(es) en Ofertas FEFO</div>"
            if total_ofertas > 2
            else ""
        )
        bloque_ofertas_html = (
            "<div style='font-size:0.74rem; font-weight:800; letter-spacing:0.6px; text-transform:uppercase; margin-bottom:4px;'>⚡ OFERTAS RELÁMPAGO FEFO (-20%)</div>"
            "<div style='font-size:0.84rem; font-weight:600; margin-bottom:4px;'>Descuento automático del 20% por frescura y rotación:</div>"
            + "".join(tarjetas_of_html)
            + pie_extra
        )

    st.markdown(
        f"""
        <div class='martita-banner-wrap'>
            <div class='martita-banner-left'>
                <div style='display:inline-block; background:rgba(255,255,255,0.18); padding:4px 11px; border-radius:999px; font-size:0.72rem; font-weight:700; letter-spacing:0.6px; width:fit-content; margin-bottom:10px;'>✨ MINIMARKET MARTITA • YANAHUARA</div>
                <div style='font-size:1.52rem; font-weight:800; line-height:1.18; margin-bottom:8px;'>Todo fresco y cerca de ti: pide online y recoge rápido en tienda</div>
                <div style='font-size:0.9rem; opacity:0.95; line-height:1.42;'>Precios justos todos los días, frescura garantizada y reserva rápida por 30 minutos para recoger directo en mostrador sin colas.</div>
            </div>
            <div class='martita-banner-right'>
                {bloque_ofertas_html}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # 3. FRANJA INTERMEDIA DE RECOJO EN TIENDA Y MAPA
    with st.container(key="franja_recojo"):
        col_fr_info, col_fr_mapa = st.columns([4.5, 1.5], vertical_alignment="center")
        with col_fr_info:
            st.markdown(
                "<div style='font-size:0.88rem; color:#334155;'>"
                "🏪 <strong style='color:#0F172A;'>Modalidad: Solo recojo en tienda</strong>"
                " &nbsp;•&nbsp; "
                "📍 <strong style='color:#0F172A;'>Av. Ejército 412, Yanahuara, Arequipa</strong>"
                "</div>",
                unsafe_allow_html=True,
            )
        with col_fr_mapa:
            with st.popover("📍 Ver ubicación en el mapa", use_container_width=True):
                st.markdown("**🏪 MINIMARKET MARTITA**")
                st.write("📍 **Dirección:** Av. Ejército 412, Yanahuara, Arequipa")
                st.write("🕒 **Horario de atención:** Lunes a Domingo de 7:00 a.m. a 9:30 p.m.")
                st.write("🧭 **Referencia:** A media cuadra del óvalo de Yanahuara, frente al paradero principal.")
                st.link_button(
                    "🗺️ Abrir en Google Maps",
                    "https://www.google.com/maps/search/?api=1&query=Av.+Ejercito+412,+Yanahuara,+Arequipa",
                    use_container_width=True,
                )

    # 4. CATEGORÍAS EN CÍRCULOS COMPACTOS (1 SOLA FILA ALINEADA Y CSS AISLADO)
    categorias_unicas = []
    if not df_catalogo.empty and "categoria" in df_catalogo.columns:
        vistas_cat = set()
        for _, row_cat in df_catalogo.iterrows():
            val_cat = row_cat.get("categoria")
            if val_cat is None:
                continue
            txt_cat = str(val_cat).strip()
            if txt_cat and txt_cat.lower() not in ("nan", "none", "null") and txt_cat not in vistas_cat:
                vistas_cat.add(txt_cat)
                categorias_unicas.append(txt_cat)

    categorias_fila = ["Todas", "Ofertas FEFO"] + sorted(categorias_unicas)
    if st.session_state.cat_activa not in categorias_fila:
        st.session_state.cat_activa = "Todas"

    with st.container(key="fila_categorias"):
        cols_cats = st.columns(len(categorias_fila))
        for idx_cat, nombre_cat in enumerate(categorias_fila):
            with cols_cats[idx_cat]:
                if nombre_cat == "Todas":
                    icono_cat = "🛍️"
                elif nombre_cat == "Ofertas FEFO":
                    icono_cat = "🔥"
                else:
                    icono_cat = _obtener_icono_categoria(nombre_cat)

                es_activa = st.session_state.cat_activa == nombre_cat
                if st.button(
                    icono_cat,
                    key=f"cat_circle_{idx_cat}_{nombre_cat}",
                    type="primary" if es_activa else "secondary",
                    help=nombre_cat,
                ):
                    st.session_state.cat_activa = nombre_cat
                    st.rerun()

                clase_lbl = "cat-label-text cat-label-active" if es_activa else "cat-label-text"
                st.markdown(f"<div class='{clase_lbl}'>{nombre_cat}</div>", unsafe_allow_html=True)

    # 5. FILTRADO DE CATÁLOGO EN PYTHON PURO
    productos_filtrados = []
    stock_por_codigo = {}
    busq_lower = texto_busqueda.strip().lower()
    cat_sel = st.session_state.cat_activa

    if not df_catalogo.empty:
        for _, row_p in df_catalogo.iterrows():
            raw_cod = row_p.get("codigo")
            cod_p = "" if raw_cod is None or str(raw_cod).strip().lower() in ("nan", "none", "null") else str(raw_cod).strip()

            raw_nom = row_p.get("nombre")
            nom_p = "" if raw_nom is None or str(raw_nom).strip().lower() in ("nan", "none", "null") else str(raw_nom).strip()

            raw_cat = row_p.get("categoria")
            cat_p = "" if raw_cat is None or str(raw_cat).strip().lower() in ("nan", "none", "null") else str(raw_cat).strip()

            raw_uni = row_p.get("unidad_compra")
            uni_p = "Unidad" if raw_uni is None or str(raw_uni).strip().lower() in ("nan", "none", "null", "") else str(raw_uni).strip()

            raw_img = row_p.get("imagen_url")
            img_p = "" if raw_img is None or str(raw_img).strip().lower() in ("nan", "none", "null") else str(raw_img).strip()

            stk_p = int(row_p.get("stock_actual") or 0)
            stock_por_codigo[cod_p] = stk_p
            en_of_p = bool(row_p.get("en_oferta", False))

            if busq_lower and busq_lower not in nom_p.lower():
                continue
            if cat_sel == "Ofertas FEFO":
                if not en_of_p:
                    continue
            elif cat_sel != "Todas":
                if cat_p != cat_sel:
                    continue

            productos_filtrados.append({
                "codigo": cod_p,
                "nombre": nom_p,
                "categoria": cat_p,
                "unidad_compra": uni_p,
                "precio_venta_unit": float(row_p.get("precio_venta_unit") or 0.0),
                "precio_final": float(row_p.get("precio_final") or 0.0),
                "en_oferta": en_of_p,
                "stock_actual": stk_p,
                "imagen_url": img_p,
            })

    # Encabezado de sección de catálogo
    titulo_cat_sec = "Todos los productos" if cat_sel == "Todas" else cat_sel
    st.markdown(
        f"""
        <div style='display:flex; justify-content:space-between; align-items:center; margin: 10px 0 12px 0; flex-wrap:wrap; gap:8px;'>
            <div style='display:flex; align-items:center; gap:8px;'>
                <span style='font-size:1.15rem; font-weight:800; color:#0F172A;'>{titulo_cat_sec}</span>
                <span style='background:#F1F5F9; color:#475569; font-size:0.75rem; font-weight:600; padding:3px 9px; border-radius:999px;'>{len(productos_filtrados)} productos</span>
            </div>
            <div style='font-size:0.76rem; color:#64748B;'>Precios incluyen IGV • Stock en tienda actualizado al instante</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Función local auxiliar para renderizar la grilla de productos sin duplicar código
    def _render_grilla_productos(lista_prods, columnas_por_fila):
        with st.container(key="grid_catalogo"):
            if not lista_prods:
                st.info("No se encontraron productos que coincidan con tu búsqueda o categoría seleccionada.")
                return

            for idx_inicio in range(0, len(lista_prods), columnas_por_fila):
                cols_fila = st.columns(columnas_por_fila, gap="small")
                for offset in range(columnas_por_fila):
                    if idx_inicio + offset >= len(lista_prods):
                        break
                    prod = lista_prods[idx_inicio + offset]
                    with cols_fila[offset]:
                        with st.container(border=True):
                            if prod["en_oferta"]:
                                st.markdown(
                                    "<div class='prod-badge-slot'><span class='badge-fefo'>⚡ -20% FEFO</span></div>",
                                    unsafe_allow_html=True,
                                )
                            else:
                                st.markdown("<div class='prod-badge-slot'></div>", unsafe_allow_html=True)

                            img_url = str(prod.get("imagen_url") or "").strip()
                            icono_p = _obtener_icono_categoria(prod["categoria"])
                            nom_alt = prod["nombre"].replace("'", "&#39;").replace('"', "&quot;")
                            if _es_url_valida(img_url):
                                st.markdown(
                                    f"<div class='prod-visual-box'>"
                                    f"<img src='{img_url}' alt='{nom_alt}' onerror=\"this.style.display='none'; this.nextElementSibling.style.display='block';\" />"
                                    f"<span style='display:none; font-size:2.6rem;'>{icono_p}</span>"
                                    f"</div>",
                                    unsafe_allow_html=True,
                                )
                            else:
                                st.markdown(
                                    f"<div class='prod-visual-box'><span style='font-size:2.6rem;'>{icono_p}</span></div>",
                                    unsafe_allow_html=True,
                                )

                            st.markdown(f"<div class='prod-title-uniform'>{prod['nombre']}</div>", unsafe_allow_html=True)
                            st.markdown(
                                f"<div class='prod-meta'>{prod['unidad_compra']} • Disp: {prod['stock_actual']} unid.</div>",
                                unsafe_allow_html=True,
                            )

                            if prod["en_oferta"]:
                                st.markdown(
                                    f"<div class='prod-price-row'>"
                                    f"<span class='precio-destacado'>S/ {prod['precio_final']:.2f}</span>"
                                    f"<span class='precio-anterior'>S/ {prod['precio_venta_unit']:.2f}</span>"
                                    f"</div>",
                                    unsafe_allow_html=True,
                                )
                            else:
                                st.markdown(
                                    f"<div class='prod-price-row'>"
                                    f"<span class='precio-destacado'>S/ {prod['precio_final']:.2f}</span>"
                                    f"</div>",
                                    unsafe_allow_html=True,
                                )

                            if st.button(
                                "+ Agregar",
                                key=f"add_{prod['codigo']}",
                                use_container_width=True,
                            ):
                                _agregar_al_carrito(
                                    prod["codigo"],
                                    prod["nombre"],
                                    prod["precio_final"],
                                    prod["stock_actual"],
                                )
                                st.rerun()

    # 6. CATÁLOGO COMPACTO Y CARRITO LATERAL DERECHO
    if not st.session_state.ver_carrito:
        _render_grilla_productos(productos_filtrados, 5)
    else:
        col_catalogo, col_carrito = st.columns([3.2, 1.3], gap="medium")

        with col_catalogo:
            _render_grilla_productos(productos_filtrados, 3)

        with col_carrito:
            with st.container(key="panel_carrito_lateral"):
                c_tit, c_cerr = st.columns([4, 1], vertical_alignment="center")
                with c_tit:
                    st.markdown(
                        f"<div style='display:flex; align-items:center; gap:8px;'>"
                        f"<span style='font-size:1.1rem; font-weight:800; color:#0F172A;'>Tu Carrito</span>"
                        f"<span style='background:#FFF1F2; color:#E11D48; font-size:0.75rem; font-weight:700; padding:2px 8px; border-radius:999px;'>{total_items_carrito} ítems</span>"
                        f"</div>",
                        unsafe_allow_html=True,
                    )
                with c_cerr:
                    if st.button("✕", key="btn_cerrar_carrito_lat", help="Cerrar carrito"):
                        st.session_state.ver_carrito = False
                        st.rerun()

                st.markdown(
                    "<div style='background:#FFFBEB; border:1px solid #FDE68A; border-radius:8px; padding:7px 10px; font-size:0.78rem; color:#78350F; margin:8px 0 10px 0;'>"
                    "🏪 <strong>Solo recojo:</strong> Av. Ejército 412 (Reserva 30 min)"
                    "</div>",
                    unsafe_allow_html=True,
                )

                if not st.session_state.carrito and not st.session_state.ultimo_pedido:
                    st.info("Tu carrito está vacío. Agrega productos desde el catálogo.")
                elif st.session_state.carrito:
                    total_acumulado = 0.0
                    for i, item in enumerate(st.session_state.carrito):
                        subtotal = round(item["cantidad"] * item["precio_unit"], 2)
                        total_acumulado += subtotal

                        st.markdown(
                            f"<div style='font-size:0.86rem; font-weight:700; color:#0F172A;'>{item['nombre']}</div>"
                            f"<div style='font-size:0.76rem; color:#64748B; margin-bottom:4px;'>Unit: S/ {item['precio_unit']:.2f} • Subtotal: <strong style='color:#059669;'>S/ {subtotal:.2f}</strong></div>",
                            unsafe_allow_html=True,
                        )
                        b_menos, b_cant, b_mas, b_del = st.columns([1, 1, 1, 1])
                        with b_menos:
                            if st.button("➖", key=f"cart_sub_{i}", use_container_width=True):
                                if item["cantidad"] > 1:
                                    item["cantidad"] -= 1
                                else:
                                    st.session_state.carrito.pop(i)
                                st.rerun()
                        with b_cant:
                            st.markdown(
                                f"<div style='text-align:center; padding-top:10px; font-weight:700; font-size:0.9rem;'>{item['cantidad']}</div>",
                                unsafe_allow_html=True,
                            )
                        with b_mas:
                            if st.button("➕", key=f"cart_add_{i}", use_container_width=True):
                                stock_max_item = stock_por_codigo.get(item["codigo"], 9999)
                                if item["cantidad"] < stock_max_item:
                                    item["cantidad"] += 1
                                else:
                                    st.toast(f"Stock máximo alcanzado ({stock_max_item} unid.)", icon="⚠️")
                                st.rerun()
                        with b_del:
                            if st.button("🗑️", key=f"cart_del_{i}", use_container_width=True):
                                st.session_state.carrito.pop(i)
                                st.rerun()

                        st.markdown("<hr style='margin:8px 0; border-color:#F1F5F9;'>", unsafe_allow_html=True)

                    st.markdown(
                        f"""
                        <div style='background:#F8FAFC; border:1px solid #E2E8F0; border-radius:10px; padding:10px 12px; margin:8px 0 12px 0; display:flex; justify-content:space-between; align-items:center;'>
                            <span style='font-size:0.9rem; font-weight:600; color:#475569;'>Total a pagar</span>
                            <span style='font-size:1.25rem; font-weight:800; color:#0F172A;'>S/ {total_acumulado:.2f}</span>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

                    # Formulario rápido sin registro previo
                    with st.form("form_reserva_cliente"):
                        st.markdown("<div style='font-size:0.82rem; font-weight:700; color:#475569; margin-bottom:4px;'>DATOS PARA TU RESERVA (30 MIN)</div>", unsafe_allow_html=True)
                        cli_nombre = st.text_input("Tu Nombre Completo *", placeholder="Ej: Camila Luna")
                        cli_whatsapp = st.text_input("Tu WhatsApp *", placeholder="Ej: 987654321")
                        cli_yape = st.text_input(
                            "Código de operación Yape / Plin (Opcional)",
                            placeholder="Ej: 849201",
                        )

                        btn_confirmar = st.form_submit_button(
                            "✅ Confirmar Reserva",
                            type="primary",
                            use_container_width=True,
                        )

                        if btn_confirmar:
                            if not cli_nombre.strip() or not cli_whatsapp.strip():
                                st.error("Completa tu Nombre y WhatsApp para reservar.")
                            else:
                                exito, resp = negocio.crear_pedido_cliente(
                                    nombre=cli_nombre.strip(),
                                    whatsapp=cli_whatsapp.strip(),
                                    carrito=st.session_state.carrito,
                                    codigo_yape=cli_yape.strip(),
                                )
                                if exito and isinstance(resp, dict):
                                    st.session_state.ultimo_pedido = resp
                                    st.session_state.carrito = []
                                    st.rerun()
                                else:
                                    st.error(f"No fue posible reservar: {resp}")

                # Visualización del Pedido Confirmado
                if st.session_state.ultimo_pedido:
                    pedido = st.session_state.ultimo_pedido
                    st.markdown(
                        f"""
                        <div style='background:#ECFDF5; border:2px solid #10B981; border-radius:12px; padding:12px; margin:8px 0 10px 0;'>
                            <div style='color:#065F46; font-weight:800; font-size:0.95rem;'>🎉 ¡Pedido #{pedido['id']} Reservado!</div>
                            <div style='color:#047857; font-size:0.85rem; margin-top:4px;'>Total: <strong>S/ {float(pedido['total']):.2f}</strong></div>
                            <div style='color:#B45309; font-size:0.82rem; font-weight:600; margin-top:4px;'>⏰ Recojo límite: <strong>{pedido['hora_limite']}</strong> (30 min)</div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

                    st.link_button(
                        "📲 Avisar a la Bodega por WhatsApp",
                        pedido["link_whatsapp"],
                        type="primary",
                        use_container_width=True,
                    )

                    st.write("")
                    if st.button("❌ Cancelar Pedido", key=f"btn_cancel_cli_{pedido['id']}", use_container_width=True):
                        try:
                            negocio.gestionar_pedido_duena(pedido["id"], "Cancelado")
                            st.session_state.ultimo_pedido = None
                            st.warning("Reserva cancelada y stock devuelto.")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Error al cancelar: {e}")

                    if st.button("🛒 Hacer Otro Pedido", key="btn_otro_pedido", use_container_width=True):
                        st.session_state.ultimo_pedido = None
                        st.rerun()

    # 7. PIE DE PÁGINA: CONSULTA DE CUENTA / FIADO Y ACCESO PRIVADO DUEÑA
    st.markdown("<div style='margin-top: 32px; border-top: 1px solid #E2E8F0; padding-top: 16px;'></div>", unsafe_allow_html=True)
    col_foot_fiado, col_foot_lock = st.columns([11, 1], vertical_alignment="top")

    with col_foot_fiado:
        with st.expander("💳 Consultar mi Cuenta / Fiado", expanded=False):
            st.write("Consulta tu saldo pendiente de pago y tu límite de crédito autorizado.")
            col_dni_in, col_dni_btn = st.columns([3, 1])
            with col_dni_in:
                dni_consulta = st.text_input("Ingresa tu número de DNI:", max_chars=12, key="dni_fiado_cliente_input")
            with col_dni_btn:
                st.write("")
                st.write("")
                btn_ver_fiado = st.button("🔍 Consultar", key="btn_consultar_fiado_submit", use_container_width=True)

            if btn_ver_fiado or (dni_consulta and len(dni_consulta.strip()) >= 8):
                if dni_consulta.strip():
                    datos_f = negocio.consultar_fiado(dni_consulta.strip())
                    if datos_f:
                        deuda_act = float(datos_f["deuda_actual"])
                        limite_cred = float(datos_f["limite_credito"])
                        disponible = limite_cred - deuda_act
                        st.success(f"Titular: **{datos_f['nombre']}** (DNI: {datos_f['dni']})")
                        k1, k2, k3 = st.columns(3)
                        k1.metric("Deuda Actual", f"S/ {deuda_act:.2f}")
                        k2.metric("Límite de Crédito", f"S/ {limite_cred:.2f}")
                        k3.metric("Crédito Disponible", f"S/ {disponible:.2f}")
                    else:
                        st.info(f"No se encontró ninguna cuenta corriente registrada para el DNI {dni_consulta.strip()}.")
                else:
                    st.warning("Por favor ingresa un número de DNI válido.")

    with col_foot_lock:
        if st.button("🔒", key="btn_candado_discreto", help="Acceso"):
            st.session_state.mostrar_login = not st.session_state.mostrar_login
            st.rerun()

    # Formulario de autenticación exclusivo de la dueña
    if st.session_state.mostrar_login:
        st.markdown(
            """
            <div style='background: #F8FAFC; border: 1px solid #CBD5E1; border-radius: 12px; padding: 14px; margin-top: 10px;'>
                <h5 style='margin: 0 0 10px 0; color: #334155;'>Acceso al Sistema</h5>
            </div>
            """,
            unsafe_allow_html=True,
        )
        col_u, col_p = st.columns(2)
        with col_u:
            txt_usuario = st.text_input("Usuario", key="input_user_login")
        with col_p:
            txt_pass = st.text_input("Contraseña", type="password", key="input_pass_login")

        b_entrar, b_cerrar = st.columns(2)
        with b_entrar:
            if st.button("Ingresar", type="primary", use_container_width=True, key="btn_validar_login"):
                if negocio.autenticar_duena(txt_usuario.strip(), txt_pass.strip()):
                    st.session_state.autenticado = True
                    st.session_state.mostrar_login = False
                    st.rerun()
                else:
                    st.error("Credenciales incorrectas.")
        with b_cerrar:
            if st.button("Cancelar", use_container_width=True, key="btn_cancelar_login_modal"):
                st.session_state.mostrar_login = False
                st.rerun()


# =====================================================================
# MODO 2: PANEL PRIVADO DE LA DUEÑA (autenticado == True)
# =====================================================================
else:
    # 1. Cabecera con control de sesión y auto-actualización
    col_cab_t, col_cab_auto, col_cab_out = st.columns([5, 3, 2])
    with col_cab_t:
        st.markdown("<h3 class='titulo-bodega' style='margin:0; padding:0; color: #111827; font-weight: 800;'>🏪 Bodega Express — Panel Dueña</h3>", unsafe_allow_html=True)
        st.caption("Gestión integral de operaciones, inventario, pedidos web y finanzas.")
    with col_cab_auto:
        auto_refresh = st.checkbox("🔄 Auto-actualizar pedidos (30s)", value=False, key="chk_auto_refresh")
    with col_cab_out:
        if st.button("🚪 Cerrar Sesión", type="secondary", use_container_width=True):
            st.session_state.autenticado = False
            st.session_state.mostrar_login = False
            st.rerun()

    st.write("")

    # Organización en 3 pestañas táctiles
    tab1, tab2, tab3 = st.tabs([
        "🛒 1. Mostrador (POS) y Pedidos",
        "📊 2. Inventario, Excel y Consultas",
        "🎯 3. Simulador y Compra Óptima",
    ])

    # -----------------------------------------------------------------
    # PESTAÑA 1: MOSTRADOR (POS) Y PEDIDOS
    # -----------------------------------------------------------------
    with tab1:
        st.markdown("#### ⚡ Venta Rápida Presencial (POS Mostrador)")
        df_prod_panel = negocio.obtener_panel_dueno()

        if df_prod_panel.empty:
            st.warning("No hay productos registrados en el inventario. Por favor sube una plantilla Excel en la pestaña 2.")
        else:
            # Lista formateada de productos disponibles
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
                pos_cantidad = st.number_input("Cantidad:", min_value=1, max_value=max(1, stock_limite), value=1, step=1, key="pos_cant")
            with c_pos3:
                pos_metodo = st.selectbox("Método de Pago:", ["Efectivo", "Yape/Plin", "Fiado"], key="pos_metodo")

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
                    st.success(
                        f"✅ Venta registrada: {res_venta['cantidad']}x {res_venta['nombre']} | Total: S/ {res_venta['total']:.2f} ({res_venta['metodo_pago']}). Stock restante: {res_venta['stock_restante']}"
                    )
                    if res_venta.get("deuda_fiado_actual") is not None:
                        st.info(f"💳 Saldo fiado total de {dni_fiado_val}: S/ {res_venta['deuda_fiado_actual']:.2f}")
                    st.rerun()
                except Exception as e:
                    st.error(f"Error al registrar venta: {e}")

        st.write("")
        st.markdown("---")

        # Lista de Pedidos Web por Recoger
        st.markdown("#### 📦 Pedidos Web por Recoger")
        df_pedidos = negocio.obtener_pedidos()

        # Alerta si hay pedidos en estado 'Reservado'
        pedidos_reservados = []
        if not df_pedidos.empty and "estado" in df_pedidos.columns:
            for _, ped_row in df_pedidos.iterrows():
                if ped_row.get("estado") == "Reservado":
                    pedidos_reservados.append(ped_row)

        if pedidos_reservados:
            st.markdown(
                f"""
                <div class='order-alert'>
                    <strong>🔔 ¡Alerta de Pedidos Web!</strong> Hay <strong>{len(pedidos_reservados)}</strong> pedido(s) en estado <strong>'Reservado'</strong> pendientes de entrega.
                </div>
                """,
                unsafe_allow_html=True,
            )

        if df_pedidos.empty:
            st.info("No hay pedidos web registrados en el historial.")
        else:
            # Mostrar cada pedido en tarjetas ordenadas
            for _, p_row in df_pedidos.iterrows():
                p_id = int(p_row["id"])
                p_estado = str(p_row.get("estado", "")).strip()
                p_cli = p_row.get("cliente", "")
                p_wsp = p_row.get("whatsapp", "")
                p_tot = float(p_row.get("total", 0.0))
                p_items = p_row.get("resumen_items", "")
                p_yape = str(p_row.get("codigo_yape", "")).strip()
                p_fecha = str(p_row.get("fecha_creacion", ""))

                # Color de estado
                color_estado = "#64748b"
                if p_estado == "Reservado":
                    color_estado = "#f59e0b"
                elif p_estado == "Entregado":
                    color_estado = "#10b981"
                elif p_estado in ("Cancelado", "Expirado"):
                    color_estado = "#ef4444"

                with st.container():
                    st.markdown(
                        f"""
                        <div style='background: #ffffff; border: 1px solid #e2e8f0; border-radius: 12px; padding: 12px; margin-bottom: 10px;'>
                            <div style='display: flex; justify-content: space-between; align-items: center;'>
                                <strong>Pedido #{p_id} — {p_cli}</strong>
                                <span style='background: {color_estado}; color: white; padding: 2px 8px; border-radius: 6px; font-size: 0.75rem; font-weight: bold;'>{p_estado}</span>
                            </div>
                            <div style='font-size: 0.85rem; color: #475569; margin-top: 4px;'>
                                📱 Tel: <strong>{p_wsp}</strong> | 📅 {p_fecha} | 💰 <strong>S/ {p_tot:.2f}</strong>
                            </div>
                            <div style='font-size: 0.85rem; color: #1e293b; margin-top: 4px;'>
                                🛒 <em>{p_items}</em>
                            </div>
                            <div style='font-size: 0.8rem; color: #64748b; margin-top: 2px;'>
                                📲 Yape/Plin: <strong>{p_yape if p_yape and p_yape.lower() not in ('nan', 'none', '') else 'Sin código (Pago en efectivo)'}</strong>
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

                    # Botones de acción táctiles si el pedido está Reservado
                    if p_estado == "Reservado":
                        c_entregar, c_cancelar = st.columns(2)
                        with c_entregar:
                            if st.button("✅ Confirmar Entrega", key=f"btn_entregar_{p_id}", type="primary", use_container_width=True):
                                try:
                                    negocio.gestionar_pedido_duena(p_id, "Entregado")
                                    st.success(f"¡Pedido #{p_id} marcado como Entregado! Venta registrada.")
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

        st.write("")
        st.markdown("---")

        # Formulario rápido para registrar abonos de fiados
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
                    st.success(f"✅ Abono de S/ {abono_monto:.2f} registrado con éxito. Nueva deuda actual de {abono_dni.strip()}: S/ {nueva_deuda:.2f}")
                    st.rerun()
                except Exception as e:
                    st.error(f"Error al registrar abono: {e}")

    # -----------------------------------------------------------------
    # PESTAÑA 2: INVENTARIO, EXCEL Y CONSULTAS
    # -----------------------------------------------------------------
    with tab2:
        df_panel = negocio.obtener_panel_dueno()

        # 4 Tarjetas KPI (st.metric) calculadas con funciones puras de Python
        total_skus = len(df_panel)
        capital_total = sum(float(r["valor_inventario"]) for _, r in df_panel.iterrows()) if not df_panel.empty else 0.0
        alertas_rop = sum(1 for _, r in df_panel.iterrows() if r.get("estado_stock") == "REPONER URGENTE") if not df_panel.empty else 0
        vencidos_urgentes = sum(1 for _, r in df_panel.iterrows() if int(r.get("dias_vencer", 9999)) <= 10) if not df_panel.empty else 0

        st.markdown("#### 📌 Métricas Clave de Inventario (KPIs)")
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Total Productos", f"{total_skus} SKUs")
        k2.metric("Capital Invertido", f"S/ {capital_total:,.2f}")
        k3.metric("Alertas ROP", f"{alertas_rop} por reponer")
        k4.metric("Vencidos / FEFO", f"{vencidos_urgentes} en riesgo")

        st.write("")

        # Bloque desplegable para descargar el Excel semilla y subir el .xlsx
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
                            st.success(
                                f"✅ Archivo procesado correctamente:\n"
                                f"• Filas procesadas: {res_procesamiento['procesados']}\n"
                                f"• Filas corregidas/limpiadas: {res_procesamiento['corregidos']}\n"
                                f"• Costos estimados automáticamente: {res_procesamiento['costos_estimados']}"
                            )
                            st.rerun()
                        except Exception as e:
                            st.error(f"Error al procesar el archivo Excel: {e}")

        st.write("")

        # Desplegable para agregar o actualizar productos manualmente
        with st.expander("➕ Agregar o Actualizar Producto", expanded=False):
            with st.form("form_producto_manual"):
                st.markdown("##### 📝 Registro / Actualización Individual de Producto")
                st.caption("Completa los datos del producto. Si el código ya existe, se actualizará su información.")

                c_m1, c_m2, c_m3 = st.columns([2, 4, 3])
                with c_m1:
                    codigo_sugerido = negocio.sugerir_siguiente_codigo()
                    cod_man = st.text_input("Código *", value=codigo_sugerido, key="man_prod_cod", help="Código único del producto (ej: P054)")
                with c_m2:
                    nom_man = st.text_input("Nombre del Producto *", placeholder="Ej: Arroz Extra Costeño 1kg", key="man_prod_nom")
                with c_m3:
                    cat_man = st.selectbox(
                        "Categoría *",
                        ["Abarrotes", "Aceites", "Lácteos", "Bebidas", "Galletas y Snacks", "Conservas", "Limpieza", "Otros"],
                        key="man_prod_cat",
                    )

                c_m4, c_m5, c_m6 = st.columns(3)
                with c_m4:
                    prov_man = st.text_input("Proveedor", value="Distribuidor General", key="man_prod_prov")
                with c_m5:
                    unid_man = st.text_input("Unidad de Compra", value="Unidad", placeholder="Caja, Fardo, Paquete, Unidad", key="man_prod_unid")
                with c_m6:
                    factor_man = st.number_input("Factor de Conversión (unid/paquete) *", min_value=1, value=1, step=1, key="man_prod_factor")

                c_m7, c_m8, c_m9 = st.columns(3)
                with c_m7:
                    costo_man = st.number_input("Costo Paquete (S/) *", min_value=0.01, value=10.00, step=1.00, format="%.2f", key="man_prod_costo")
                with c_m8:
                    precio_man = st.number_input("Precio Venta Unitario (S/) *", min_value=0.01, value=12.00, step=0.50, format="%.2f", key="man_prod_precio")
                with c_m9:
                    stock_act_man = st.number_input("Stock Actual (unid) *", min_value=0, value=10, step=1, key="man_prod_stock_act")

                c_m10, c_m11, c_m12 = st.columns(3)
                with c_m10:
                    stock_min_man = st.number_input("Stock Mínimo (referencial)", min_value=0, value=2, step=1, key="man_prod_stock_min")
                with c_m11:
                    venc_man = st.date_input("Fecha de Vencimiento *", key="man_prod_venc")
                with c_m12:
                    img_man = st.text_input("URL de Imagen (opcional)", placeholder="https://...", key="man_prod_img")

                btn_guardar_manual = st.form_submit_button("💾 Guardar Producto", type="primary", use_container_width=True)
                if btn_guardar_manual:
                    exito, mensaje = negocio.registrar_producto_manual(
                        codigo=cod_man.strip(),
                        nombre=nom_man.strip(),
                        categoria=cat_man,
                        unidad_compra=unid_man.strip(),
                        factor_conversion=int(factor_man),
                        costo_paquete=float(costo_man),
                        precio_venta_unit=float(precio_man),
                        stock_actual=int(stock_act_man),
                        stock_minimo=int(stock_min_man) if stock_min_man > 0 else None,
                        fecha_vencimiento=venc_man,
                        proveedor=prov_man.strip(),
                        imagen_url=img_man.strip(),
                    )
                    if exito:
                        st.success(f"✅ {mensaje}")
                        time.sleep(1)
                        st.rerun()
                    else:
                        st.error(f"❌ {mensaje}")

        st.write("")

        # Tres formularios táctiles compactos
        st.markdown("#### ⚙️ Operaciones Rápidas de Inventario")
        f_rep, f_prec, f_merm = st.columns(3)

        # Formulario 1: Reponer Compra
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
                            st.success(f"Stock actualizado a {nuevo_stk} unid. {alerta_m}")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Error: {e}")
                else:
                    st.caption("Sin productos.")
                st.markdown("</div>", unsafe_allow_html=True)

        # Formulario 2: Cambiar Precio de Venta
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
                            st.success("¡Precio actualizado exitosamente!")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Error: {e}")
                else:
                    st.caption("Sin productos.")
                st.markdown("</div>", unsafe_allow_html=True)

        # Formulario 3: Reportar Merma / Vencido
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
                            st.warning(f"Merma registrada. Pérdida calculada: S/ {perdida:.2f}")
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

        # 4 botones rápidos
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

        # Cuadro de texto libre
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
                f"""
                <div style='background: #eff6ff; border-left: 4px solid #3b82f6; padding: 12px 16px; border-radius: 8px; margin: 12px 0;'>
                    {resp_texto}
                </div>
                """,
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

    # -----------------------------------------------------------------
    # PESTAÑA 3: SIMULADOR Y COMPRA ÓPTIMA
    # -----------------------------------------------------------------
    with tab3:
        df_panel_sim = negocio.obtener_panel_dueno()

        # 1. Simulador de Precios y Márgenes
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

        # 2. Compra Óptima con Presupuesto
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
            btn_calcular_opt = st.button("⚙️ Calcular Compra Óptima", type="primary", use_container_width=True, key="btn_calc_optima")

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

            # Mensajes listos para copiar y enviar por WhatsApp a cada proveedor
            st.write("")
            st.markdown("##### 📲 Mensajes Listos para WhatsApp a Proveedores:")
            for prov_nombre, mensaje_texto in msgs_prov.items():
                with st.expander(f"📦 Pedido para: {prov_nombre}"):
                    st.code(mensaje_texto, language="markdown")
                    st.caption("Copia este mensaje formal y envíaselo por WhatsApp a tu proveedor.")

    # -----------------------------------------------------------------
    # Auto-actualización periódica si fue activada
    # -----------------------------------------------------------------
    if auto_refresh:
        time.sleep(30)
        st.rerun()
