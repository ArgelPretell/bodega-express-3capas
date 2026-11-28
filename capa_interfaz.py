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

# Configuración de página optimizada para visualización mobile-first
st.set_page_config(
    page_title="Bodega Express",
    page_icon="🛒",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# =====================================================================
# ESTILOS CSS PERSONALIZADOS (MOBILE-FIRST / TÁCTIL)
# =====================================================================
st.markdown(
    """
    <style>
    /* Tipografía y márgenes pensados para pantallas móviles */
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

    html, body, [class*="css"] {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    }

    /* Reducción de espaciados nativos de Streamlit para móviles con margen superior seguro */
    .block-container {
        padding-top: 3.2rem !important;
        padding-bottom: 2.5rem !important;
        padding-left: 1rem !important;
        padding-right: 1rem !important;
        max-width: 100% !important;
    }

    @media (max-width: 768px) {
        .block-container {
            padding-top: 3.0rem !important;
            padding-left: 0.8rem !important;
            padding-right: 0.8rem !important;
        }
    }

    /* Títulos y encabezados superiores en color oscuro #111827 */
    .block-container h1,
    .block-container h2,
    .block-container h3,
    .titulo-bodega {
        color: #111827 !important;
        font-weight: 800 !important;
    }

    /* Botón de sesión en la barra superior con texto oscuro #111827 de alto contraste */
    button[kind="secondary"],
    .stButton > button[kind="secondary"] {
        color: #111827 !important;
        background-color: #f3f4f6 !important;
        border: 1.5px solid #d1d5db !important;
        font-weight: 700 !important;
    }
    button[kind="secondary"]:hover,
    .stButton > button[kind="secondary"]:hover {
        color: #111827 !important;
        background-color: #e5e7eb !important;
        border-color: #9ca3af !important;
    }
    button[kind="secondary"] p,
    button[kind="secondary"] span,
    .stButton > button[kind="secondary"] p,
    .stButton > button[kind="secondary"] span {
        color: #111827 !important;
        font-weight: 700 !important;
    }

    /* Botones táctiles cómodos para dedo (mínimo 44px de altura) */
    .stButton > button {
        border-radius: 12px !important;
        min-height: 46px !important;
        font-weight: 600 !important;
        font-size: 0.95rem !important;
        transition: transform 0.15s ease, box-shadow 0.15s ease !important;
    }
    .stButton > button:active {
        transform: scale(0.98) !important;
    }

    /* Botón de enlace (link_button) estilizado */
    .stLinkButton > a {
        border-radius: 12px !important;
        min-height: 46px !important;
        font-weight: 700 !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
        background-color: #25D366 !important;
        color: white !important;
        border: none !important;
        text-decoration: none !important;
        box-shadow: 0 4px 12px rgba(37, 211, 102, 0.3) !important;
    }
    .stLinkButton > a:hover {
        background-color: #20bd5a !important;
        color: white !important;
    }

    /* Tarjetas de Producto con elevación sutil y alto contraste asegurado */
    .card-producto {
        background-color: #ffffff !important;
        border: 1px solid #e2e8f0 !important;
        border-radius: 14px !important;
        padding: 12px !important;
        margin-bottom: 12px !important;
        box-shadow: 0 2px 8px rgba(0,0,0,0.04) !important;
        color: #0f172a !important;
    }

    .card-oferta {
        background: linear-gradient(180deg, #ffffff 0%, #fff7f7 100%) !important;
        border: 1.5px solid #fda4af !important;
        box-shadow: 0 4px 12px rgba(225, 29, 72, 0.08) !important;
    }

    /* Asegurar contraste y legibilidad impecable en textos de productos */
    .prod-nombre, .prod-nombre-oferta {
        color: #0f172a !important;
        font-weight: 700 !important;
        font-size: 1.02rem !important;
        line-height: 1.35 !important;
        margin-top: 8px !important;
        margin-bottom: 3px !important;
    }

    .prod-subtitulo {
        color: #64748b !important;
        font-size: 0.82rem !important;
        margin-bottom: 6px !important;
        font-weight: 500 !important;
    }

    .prod-stock-info {
        color: #475569 !important;
        font-size: 0.82rem !important;
        margin-top: 4px !important;
        margin-bottom: 8px !important;
        font-weight: 500 !important;
    }

    /* Alerta de pedidos web reservados */
    .order-alert {
        background: linear-gradient(90deg, #fef3c7, #fde68a) !important;
        color: #92400e !important;
        border-left: 5px solid #f59e0b !important;
        padding: 12px 16px !important;
        border-radius: 10px !important;
        font-weight: 500 !important;
        margin-bottom: 12px !important;
    }

    /* Barra destacada de ofertas relámpago con alto contraste */
    .banner-ofertas {
        background: linear-gradient(90deg, #fff1f2, #ffe4e6) !important;
        padding: 14px 18px !important;
        border-radius: 12px !important;
        border-left: 6px solid #e11d48 !important;
        margin: 16px 0 14px 0 !important;
        box-shadow: 0 2px 8px rgba(225, 29, 72, 0.08) !important;
    }
    .banner-ofertas h3 {
        margin: 0 !important;
        color: #9f1239 !important;
        font-size: 1.18rem !important;
        font-weight: 800 !important;
    }
    .banner-ofertas p {
        margin: 4px 0 0 0 !important;
        color: #881337 !important;
        font-size: 0.88rem !important;
        font-weight: 500 !important;
    }

    .badge-oferta {
        background: linear-gradient(135deg, #e11d48, #f43f5e) !important;
        color: #ffffff !important;
        font-size: 0.74rem !important;
        font-weight: 800 !important;
        padding: 4px 10px !important;
        border-radius: 12px !important;
        display: inline-block !important;
        letter-spacing: 0.5px !important;
        margin-bottom: 6px !important;
        box-shadow: 0 2px 6px rgba(225, 29, 72, 0.25) !important;
    }

    .precio-anterior {
        font-size: 0.85rem !important;
        color: #94a3b8 !important;
        text-decoration: line-through !important;
        margin-right: 6px !important;
    }

    .precio-destacado {
        font-size: 1.28rem !important;
        font-weight: 800 !important;
        color: #059669 !important;
    }

    /* Métricas del Panel compactas */
    [data-testid="stMetricValue"] {
        font-size: 1.4rem !important;
        font-weight: 800 !important;
    }

    /* Tabs táctiles con buen área de contacto */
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
    # 1. Cabecera amigable con botón de sesión en la barra superior
    col_logo, col_desc, col_sesion = st.columns([1, 4, 1.4])
    with col_logo:
        st.markdown("<div style='font-size: 3rem; text-align: center;'>🏪</div>", unsafe_allow_html=True)
    with col_desc:
        st.markdown("<h2 class='titulo-bodega' style='margin: 0; padding: 0; color: #111827; font-weight: 800;'>Bodega Express</h2>", unsafe_allow_html=True)
        st.caption("Tu bodega de barrio favorita • Precios justos, ofertas del día y recojo express en 30 minutos")
    with col_sesion:
        st.write("")
        if st.button("🔐 Dueña", key="btn_login_top", type="secondary", use_container_width=True):
            st.session_state.mostrar_login = not st.session_state.mostrar_login
            st.rerun()

    st.write("")

    # Carga de catálogo para clientes (reglas FEFO aplicadas en negocio)
    df_catalogo = negocio.obtener_catalogo_cliente()

    # Filtros de búsqueda (Buscador por nombre + Selector por categoría)
    col_busq, col_cat = st.columns([3, 2])
    with col_busq:
        texto_busqueda = st.text_input(
            "🔍 Buscar producto:",
            placeholder="Ej: Leche Gloria, Aceite Primor, Arroz...",
            label_visibility="collapsed",
            key="filtro_nombre_cliente",
        )
    with col_cat:
        if not df_catalogo.empty and "categoria" in df_catalogo.columns:
            cats_disponibles = ["Todas las Categorías"] + sorted(list(set(df_catalogo["categoria"].dropna().unique())))
        else:
            cats_disponibles = ["Todas las Categorías"]
        cat_seleccionada = st.selectbox(
            "📂 Categoría:",
            cats_disponibles,
            label_visibility="collapsed",
            key="filtro_cat_cliente",
        )

    # Aplicar filtrado en memoria sin alterar negocio
    df_filtrado = df_catalogo
    if not df_filtrado.empty:
        if texto_busqueda.strip():
            filtro_txt = texto_busqueda.strip().lower()
            df_filtrado = df_filtrado[df_filtrado["nombre"].str.lower().str.contains(filtro_txt, na=False)]
        if cat_seleccionada != "Todas las Categorías":
            df_filtrado = df_filtrado[df_filtrado["categoria"] == cat_seleccionada]

    # 2. Sección Destacada: "🔥 Ofertas Relámpago (-20%)"
    if not df_catalogo.empty and "en_oferta" in df_catalogo.columns:
        df_ofertas = df_catalogo[df_catalogo["en_oferta"] == True]
        if not df_ofertas.empty:
            st.markdown(
                """
                <div class='banner-ofertas'>
                    <h3>🔥 Ofertas Relámpago (-20%)</h3>
                    <p>Productos frescos con descuento especial por rotación FEFO. ¡Aprovecha antes que se agoten!</p>
                </div>
                """,
                unsafe_allow_html=True,
            )

            # Tarjetas de ofertas en 2 columnas táctiles
            cols_ofertas = st.columns(2)
            idx_o = 0
            for _, prod in df_ofertas.iterrows():
                with cols_ofertas[idx_o % 2]:
                    with st.container():
                        st.markdown("<div class='card-producto card-oferta'>", unsafe_allow_html=True)
                        st.markdown("<span class='badge-oferta'>⚡ OFERTA -20%</span>", unsafe_allow_html=True)
                        
                        img_url = str(prod.get("imagen_url", "")).strip()
                        if _es_url_valida(img_url):
                            try:
                                st.image(img_url, use_container_width=True)
                            except Exception:
                                icono = _obtener_icono_categoria(prod.get("categoria", ""))
                                st.markdown(f"<div style='font-size: 3rem; text-align: center; background: #f8fafc; border-radius: 8px; padding: 10px;'>{icono}</div>", unsafe_allow_html=True)
                        else:
                            icono = _obtener_icono_categoria(prod.get("categoria", ""))
                            st.markdown(f"<div style='font-size: 3rem; text-align: center; background: #f8fafc; border-radius: 8px; padding: 10px;'>{icono}</div>", unsafe_allow_html=True)

                        st.markdown(
                            f"<div class='prod-nombre-oferta'>{prod['nombre']}</div>"
                            f"<div class='prod-subtitulo'>{prod.get('categoria', '')} • {prod.get('unidad_compra', 'Unidad')}</div>",
                            unsafe_allow_html=True,
                        )
                        st.markdown(
                            f"<div>"
                            f"<span class='precio-anterior'>S/ {float(prod['precio_venta_unit']):.2f}</span>"
                            f"<span class='precio-destacado'>S/ {float(prod['precio_final']):.2f}</span>"
                            f"</div>"
                            f"<div class='prod-stock-info'>Disponible: <strong>{int(prod['stock_actual'])}</strong> unidades</div>",
                            unsafe_allow_html=True,
                        )

                        if st.button(
                            "➕ Agregar",
                            key=f"btn_add_oferta_{prod['codigo']}",
                            use_container_width=True,
                        ):
                            _agregar_al_carrito(
                                prod["codigo"],
                                prod["nombre"],
                                prod["precio_final"],
                                int(prod["stock_actual"]),
                            )
                            st.rerun()

                        st.markdown("</div>", unsafe_allow_html=True)
                idx_o += 1

    st.write("")

    # 3. Catálogo General de Productos
    st.markdown("### 🛒 Catálogo de Productos")
    if df_filtrado.empty:
        st.info("No se encontraron productos que coincidan con tu búsqueda.")
    else:
        cols_catalogo = st.columns(2)
        idx_c = 0
        for _, prod in df_filtrado.iterrows():
            with cols_catalogo[idx_c % 2]:
                with st.container():
                    es_oferta = bool(prod.get("en_oferta", False))
                    clase_card = "card-producto card-oferta" if es_oferta else "card-producto"
                    st.markdown(f"<div class='{clase_card}'>", unsafe_allow_html=True)
                    if es_oferta:
                        st.markdown("<span class='badge-oferta'>⚡ OFERTA -20%</span>", unsafe_allow_html=True)

                    img_url = str(prod.get("imagen_url", "")).strip()
                    if _es_url_valida(img_url):
                        try:
                            st.image(img_url, use_container_width=True)
                        except Exception:
                            icono = _obtener_icono_categoria(prod.get("categoria", ""))
                            st.markdown(f"<div style='font-size: 3rem; text-align: center; background: #f8fafc; border-radius: 8px; padding: 10px;'>{icono}</div>", unsafe_allow_html=True)
                    else:
                        icono = _obtener_icono_categoria(prod.get("categoria", ""))
                        st.markdown(f"<div style='font-size: 3rem; text-align: center; background: #f8fafc; border-radius: 8px; padding: 10px;'>{icono}</div>", unsafe_allow_html=True)

                    clase_nom = "prod-nombre-oferta" if es_oferta else "prod-nombre"
                    st.markdown(
                        f"<div class='{clase_nom}'>{prod['nombre']}</div>"
                        f"<div class='prod-subtitulo'>{prod.get('categoria', '')} • {prod.get('unidad_compra', 'Unidad')}</div>",
                        unsafe_allow_html=True,
                    )

                    if es_oferta:
                        st.markdown(
                            f"<div>"
                            f"<span class='precio-anterior'>S/ {float(prod['precio_venta_unit']):.2f}</span>"
                            f"<span class='precio-destacado'>S/ {float(prod['precio_final']):.2f}</span>"
                            f"</div>"
                            f"<div class='prod-stock-info'>Disponible: <strong>{int(prod['stock_actual'])}</strong> unidades</div>",
                            unsafe_allow_html=True,
                        )
                    else:
                        st.markdown(
                            f"<div>"
                            f"<span class='precio-destacado'>S/ {float(prod['precio_final']):.2f}</span>"
                            f"</div>"
                            f"<div class='prod-stock-info'>Disponible: <strong>{int(prod['stock_actual'])}</strong> unidades</div>",
                            unsafe_allow_html=True,
                        )

                    if st.button(
                        "➕ Agregar al Carrito",
                        key=f"btn_add_cat_{prod['codigo']}",
                        use_container_width=True,
                    ):
                        _agregar_al_carrito(
                            prod["codigo"],
                            prod["nombre"],
                            prod["precio_final"],
                            int(prod["stock_actual"]),
                        )
                        st.rerun()

                    st.markdown("</div>", unsafe_allow_html=True)
            idx_c += 1

    st.write("")
    st.markdown("---")

    # 4. Carrito de Reserva (30 minutos)
    st.markdown("### 🛍️ Mi Carrito de Reserva (30 Minutos)")
    st.caption("Haz tu reserva en línea y pasa a recogerlo a la bodega sin colas ni demoras.")

    if not st.session_state.carrito and not st.session_state.ultimo_pedido:
        st.info("Tu carrito de compras está vacío. Agrega tus productos favoritos desde el catálogo de arriba.")
    elif st.session_state.carrito:
        # Listado táctil de ítems en carrito
        total_acumulado = 0.0
        for i, item in enumerate(st.session_state.carrito):
            subtotal = round(item["cantidad"] * item["precio_unit"], 2)
            total_acumulado += subtotal
            c_info, c_ctrl, c_sub = st.columns([4, 3, 2])
            with c_info:
                st.markdown(
                    f"<div style='color: #0f172a; font-weight: 700; font-size: 0.95rem; line-height: 1.3;'>{item['nombre']}</div>"
                    f"<div style='color: #64748b; font-size: 0.82rem;'>Precio: S/ {item['precio_unit']:.2f}</div>",
                    unsafe_allow_html=True,
                )
            with c_ctrl:
                b_menos, b_cant, b_mas = st.columns([1, 1, 1])
                with b_menos:
                    if st.button("➖", key=f"cart_sub_{i}"):
                        if item["cantidad"] > 1:
                            item["cantidad"] -= 1
                        else:
                            st.session_state.carrito.pop(i)
                        st.rerun()
                with b_cant:
                    st.markdown(f"<div style='text-align: center; padding-top: 10px; font-weight: bold;'>{item['cantidad']}</div>", unsafe_allow_html=True)
                with b_mas:
                    if st.button("➕", key=f"cart_add_{i}"):
                        item["cantidad"] += 1
                        st.rerun()
            with c_sub:
                st.markdown(f"<div style='text-align: right; font-weight: 700; padding-top: 10px;'>S/ {subtotal:.2f}</div>", unsafe_allow_html=True)
                if st.button("🗑️", key=f"cart_del_{i}"):
                    st.session_state.carrito.pop(i)
                    st.rerun()

        st.markdown(
            f"""
            <div style='background: #f8fafc; border: 1px solid #cbd5e1; border-radius: 10px; padding: 12px; margin: 14px 0; text-align: right;'>
                <span style='font-size: 1.1rem; color: #475569;'>Total del Pedido: </span>
                <span style='font-size: 1.45rem; font-weight: 800; color: #0f172a;'>S/ {total_acumulado:.2f}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Formulario de Reserva
        with st.form("form_reserva_cliente"):
            st.markdown("##### Datos para tu Reserva")
            cli_nombre = st.text_input("Tu Nombre Completo *", placeholder="Ej: Camila Luna")
            cli_whatsapp = st.text_input("Tu WhatsApp *", placeholder="Ej: 987654321")
            cli_yape = st.text_input(
                "Código de operación Yape / Plin (Opcional)",
                placeholder="Ej: 849201 (Asegura tu reserva prioritaria)",
            )
            st.caption("ℹ️ Tu reserva guardará el stock por 30 minutos. Si colocas tu código de pago Yape/Plin, tu pedido se empaquetará de inmediato.")

            btn_confirmar = st.form_submit_button(
                "✅ Confirmar Reserva de Pedido",
                type="primary",
                use_container_width=True,
            )

            if btn_confirmar:
                if not cli_nombre.strip() or not cli_whatsapp.strip():
                    st.error("Por favor completa tu Nombre y WhatsApp para procesar la reserva.")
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
                        st.error(f"No fue posible completar la reserva: {resp}")

    # Visualización del Pedido Confirmado
    if st.session_state.ultimo_pedido:
        pedido = st.session_state.ultimo_pedido
        st.markdown(
            f"""
            <div style='background: #ecfdf5; border: 2px solid #10b981; border-radius: 14px; padding: 16px; margin: 16px 0;'>
                <h4 style='color: #065f46; margin: 0;'>🎉 ¡Pedido #{pedido['id']} Reservado con Éxito!</h4>
                <p style='color: #047857; margin: 6px 0;'>Total a pagar: <strong>S/ {float(pedido['total']):.2f}</strong></p>
                <p style='color: #b45309; margin: 6px 0; font-weight: 600;'>⏰ Hora límite de recojo en tienda: <strong>{pedido['hora_limite']}</strong> (30 min)</p>
                <p style='font-size: 0.85rem; color: #4b5563;'>Presiona el botón verde para enviar los datos de tu pedido directo a la bodega por WhatsApp:</p>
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
        col_canc, col_nuevo = st.columns(2)
        with col_canc:
            if st.button("❌ Cancelar Pedido", key=f"btn_cancel_cli_{pedido['id']}", use_container_width=True):
                try:
                    negocio.gestionar_pedido_duena(pedido["id"], "Cancelado")
                    st.session_state.ultimo_pedido = None
                    st.warning("Tu reserva ha sido cancelada y los productos fueron devueltos a la tienda.")
                    st.rerun()
                except Exception as e:
                    st.error(f"Error al cancelar: {e}")
        with col_nuevo:
            if st.button("🛒 Realizar Otro Pedido", key="btn_otro_pedido", use_container_width=True):
                st.session_state.ultimo_pedido = None
                st.rerun()

    st.write("")
    st.markdown("---")

    # 5. Bloque desplegable: "💳 Consultar mi Cuenta / Fiado"
    with st.expander("💳 Consultar mi Cuenta / Fiado"):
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

    # 6. Pie de página discreto con botón de candado "🔒"
    st.write("")
    st.write("")
    st.markdown("<div style='margin-top: 40px;'></div>", unsafe_allow_html=True)
    c_espacio, c_candado = st.columns([11, 1])
    with c_candado:
        if st.button("🔒", key="btn_candado_discreto", help="Acceso"):
            st.session_state.mostrar_login = not st.session_state.mostrar_login
            st.rerun()

    # Formulario de autenticación que solo aparece si se tocó el candado
    if st.session_state.mostrar_login:
        st.markdown(
            """
            <div style='background: #f8fafc; border: 1px solid #cbd5e1; border-radius: 12px; padding: 14px; margin-top: 10px;'>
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
