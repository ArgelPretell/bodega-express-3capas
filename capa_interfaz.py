import streamlit as st
import capa_negocio as negocio
import time

negocio.iniciar_sistema()

st.set_page_config(
    page_title="MINIMARKET MARTITA",
    page_icon="🏪",
    layout="wide"
)

# Diccionario de imágenes/emojis representativos por categoría
IMAGENES_CATEGORIAS = {
    "Todas": "🏪",
    "Ofertas FEFO": "⚡",
    "Abarrotes": "🌾",
    "Aceites": "🌻",
    "Carnes y Huevos": "🥩",
    "Cuidado Personal": "🧴",
    "Frescos": "🍓",
    "Galletas y Snacks": "🍪",
    "Limpieza": "✨",
    "Lácteos": "🥛",
    "Mascotas": "🐶"
}

# Inicialización de variables de sesión
if "autenticado" not in st.session_state:
    st.session_state.autenticado = False

if "mostrar_login" not in st.session_state:
    st.session_state.mostrar_login = False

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

# Inyección de estilos CSS limpios, paleta oficial y bordes neutros
st.markdown("""
<style>
    /* Ocultar barra superior nativa de Streamlit y pie de página */
    header[data-testid="stHeader"], #MainMenu, footer, .stDeployButton {
        display: none !important;
        visibility: hidden !important;
    }

    /* Reducir espacio superior */
    .block-container {
        padding-top: 1rem !important;
        padding-bottom: 2rem !important;
        padding-left: 1.5rem !important;
        padding-right: 1.5rem !important;
        max-width: 1400px;
    }

    /* Regla de bordes neutros - PROHIBIDO bordes verdes */
    .tienda-header-container {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 1rem;
        padding-bottom: 0.5rem;
    }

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

    /* Barra de recojo */
    .pickup-strip {
        background-color: #F8F9FA;
        border: 1px solid #E5E7EB;
        border-radius: 12px;
        padding: 0.65rem 1rem;
        display: flex;
        align-items: center;
        justify-content: space-between;
        margin-top: 0.6rem;
        margin-bottom: 1.2rem;
        font-size: 0.88rem;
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

    .badge-fefo {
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
        height: 88px;
        display: flex;
        align-items: center;
        justify-content: center;
        margin-bottom: 0.5rem;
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

    /* Botón agregar */
    div[data-testid="stButton"] > button.btn-agregar {
        background-color: #1D6517 !important;
        color: #FFFFFF !important;
        border: none !important;
        border-radius: 8px !important;
        font-weight: 700 !important;
        font-size: 0.85rem !important;
        padding: 0.35rem 0.75rem !important;
    }
    div[data-testid="stButton"] > button.btn-agregar:hover {
        background-color: #154c11 !important;
        color: #FFFFFF !important;
    }

    /* Botón carrito en header */
    div[data-testid="stButton"] > button[key="btn_toggle_carrito"] {
        background-color: #FFFFFF !important;
        border: 1px solid #E5E7EB !important;
        color: #054204 !important;
        font-weight: 700 !important;
        border-radius: 10px !important;
    }

    /* Modal / Popover mapa */
    .map-btn-link {
        color: #55A6C3 !important;
        font-weight: 700;
        text-decoration: none;
        display: inline-flex;
        align-items: center;
        gap: 0.3rem;
    }

    /* Botón candado discreto */
    div[data-testid="stButton"] > button[key="btn_candado_discreto"] {
        background: transparent !important;
        border: none !important;
        color: #D1D5DB !important;
        font-size: 0.95rem !important;
        box-shadow: none !important;
        padding: 0.2rem !important;
    }
    div[data-testid="stButton"] > button[key="btn_candado_discreto"]:hover {
        color: #6B7280 !important;
    }
</style>
""", unsafe_allow_html=True)


# =====================================================================
# MODO 1: VISTA PÚBLICA PARA CLIENTES (autenticado == False)
# =====================================================================
if not st.session_state.autenticado:

    # -------------------------------------------------------------
    # 1. ENCABEZADO (HEADER) EN UNA SOLA FILA LIMPIA
    # -------------------------------------------------------------
    c_brand, c_cats, c_search, c_cart = st.columns([3.0, 1.4, 4.2, 1.8], vertical_alignment="center")

    with c_brand:
        st.markdown("""
        <div style="line-height: 1.1;">
            <div class="brand-title">🏪 MINIMARKET MARTITA</div>
            <div class="brand-sub">Fresco, rápido y cerca de ti</div>
        </div>
        """, unsafe_allow_html=True)

    with c_cats:
        popover_cats = st.popover("☰ Categorías", use_container_width=True)
        with popover_cats:
            st.markdown("<p style='font-size:0.85rem; font-weight:700; color:#054204; margin-bottom:0.4rem;'>Filtrar por categoría</p>", unsafe_allow_html=True)
            for c_nom, c_icon in IMAGENES_CATEGORIAS.items():
                es_activa = (st.session_state.cat_activa == c_nom)
                prefix = "✓ " if es_activa else ""
                if st.button(f"{prefix}{c_icon} {c_nom}", key=f"pop_cat_{c_nom}", use_container_width=True):
                    st.session_state.cat_activa = c_nom
                    st.rerun()

    with c_search:
        filtro_nombre = st.text_input(
            "Buscar productos",
            placeholder="¿Qué estás buscando hoy? Ej: Leche, arroz, galletas...",
            label_visibility="collapsed",
            key="filtro_nombre_cliente"
        )

    with c_cart:
        total_items_carrito = sum(item.get("cantidad", 1) for item in st.session_state.carrito)
        btn_cart_label = f"🛒 Carrito ({total_items_carrito})"
        if st.button(btn_cart_label, key="btn_toggle_carrito", use_container_width=True):
            st.session_state.ver_carrito = not st.session_state.ver_carrito
            st.rerun()

    # -------------------------------------------------------------
    # 2. BANNER PRINCIPAL DINÁMICO AUTO-ROTATIVO (HTML/JS 3s)
    # -------------------------------------------------------------
    # Extraemos producto FEFO real de negocio para el Slide 2
    df_cat_completo = negocio.obtener_catalogo_cliente()
    prod_oferta_nombre = "Leche Gloria Azul 400g"
    prod_oferta_precio = "S/ 3.36"
    prod_oferta_regular = "S/ 4.20"
    prod_oferta_stock = "6"
    prod_oferta_id = ""

    if not df_cat_completo.empty and "en_oferta" in df_cat_completo.columns:
        df_fefo_real = df_cat_completo[df_cat_completo["en_oferta"] == True]
        if not df_fefo_real.empty:
            primer_fefo = df_fefo_real.iloc[0]
            prod_oferta_nombre = str(primer_fefo.get("nombre", prod_oferta_nombre))
            prod_oferta_precio = f"S/ {float(primer_fefo.get('precio_final', 3.36)):.2f}"
            prod_oferta_regular = f"S/ {float(primer_fefo.get('precio_regular', 4.20)):.2f}"
            prod_oferta_stock = str(int(primer_fefo.get("stock_actual", 6)))
            prod_oferta_id = str(primer_fefo.get("codigo") or primer_fefo.get("id") or "")

    banner_carousel_html = f"""
    <!DOCTYPE html>
    <html>
    <head>
    <meta charset="utf-8">
    <style>
        * {{ box-sizing: border-box; margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }}
        body {{ background: transparent; overflow: hidden; }}
        .carousel-wrapper {{
            position: relative;
            width: 100%;
            height: 315px;
            border-radius: 20px;
            overflow: hidden;
            border: 1px solid #E5E7EB;
            box-shadow: 0 4px 14px rgba(0,0,0,0.04);
        }}
        .slide {{
            position: absolute;
            top: 0; left: 0; width: 100%; height: 100%;
            opacity: 0;
            visibility: hidden;
            transition: opacity 0.6s ease-in-out, visibility 0.6s ease-in-out;
            display: flex;
        }}
        .slide.active {{
            opacity: 1;
            visibility: visible;
        }}
        /* Slide 1 */
        .slide-1 {{
            background: linear-gradient(135deg, #1D6517 0%, #134B0F 55%, #054204 100%);
            color: #FFFFFF;
            padding: 2.2rem 3rem;
            align-items: center;
            justify-content: space-between;
        }}
        .slide-1-content {{
            max-width: 65%;
        }}
        .slide-badge {{
            display: inline-block;
            background: rgba(255,255,255,0.18);
            border: 1px solid rgba(255,255,255,0.3);
            color: #C0DE7B;
            padding: 0.3rem 0.8rem;
            border-radius: 9999px;
            font-size: 0.8rem;
            font-weight: 700;
            letter-spacing: 0.5px;
            margin-bottom: 0.8rem;
            text-transform: uppercase;
        }}
        .slide-title {{
            font-size: 2.1rem;
            font-weight: 800;
            line-height: 1.18;
            margin-bottom: 0.7rem;
            letter-spacing: -0.5px;
        }}
        .slide-desc {{
            font-size: 0.95rem;
            color: #E2E8F0;
            line-height: 1.4;
            margin-bottom: 1.4rem;
        }}
        .slide-btn {{
            display: inline-block;
            background: #C0DE7B;
            color: #054204;
            font-weight: 800;
            font-size: 0.9rem;
            padding: 0.65rem 1.4rem;
            border-radius: 9999px;
            text-decoration: none;
            box-shadow: 0 4px 10px rgba(0,0,0,0.15);
        }}
        /* Slide 2: Oferta FEFO Dividida */
        .slide-2 {{
            display: flex;
            width: 100%;
            height: 100%;
        }}
        .slide-2-left {{
            flex: 1.6;
            background: linear-gradient(135deg, #1D6517 0%, #154c11 100%);
            color: #FFFFFF;
            padding: 2.2rem 2.8rem;
            display: flex;
            flex-direction: column;
            justify-content: center;
        }}
        .slide-2-right {{
            flex: 1;
            background: #F5F6F5;
            border-left: 1px solid #E5E7EB;
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            padding: 2rem;
            text-align: center;
        }}
        /* Slide 3 */
        .slide-3 {{
            background: linear-gradient(135deg, #054204 0%, #134B0F 50%, #1D6517 100%);
            color: #FFFFFF;
            padding: 2.2rem 3rem;
            display: flex;
            align-items: center;
            justify-content: space-between;
        }}
        /* Puntos indicadores */
        .indicators {{
            position: absolute;
            bottom: 14px;
            left: 50%;
            transform: translateX(-50%);
            display: flex;
            gap: 8px;
            z-index: 10;
        }}
        .dot {{
            width: 9px;
            height: 9px;
            border-radius: 50%;
            background: rgba(255,255,255,0.4);
            cursor: pointer;
            transition: all 0.3s ease;
        }}
        .dot.active {{
            width: 24px;
            border-radius: 12px;
            background: #C0DE7B;
        }}
    </style>
    </head>
    <body>
        <div class="carousel-wrapper">
            <!-- Slide 1 -->
            <div class="slide slide-1 active" id="slide-0">
                <div class="slide-1-content">
                    <div class="slide-badge">📍 Yanahuara • Arequipa</div>
                    <div class="slide-title">Todo fresco y cerca de ti:<br>pide online y recoge en 1 hora</div>
                    <div class="slide-desc">Arma tu canasta desde casa, recibe tu código PIN de 4 dígitos y pasa directo por mostrador sin colas.</div>
                    <div class="slide-btn">Ver Ofertas FEFO ⚡</div>
                </div>
                <div style="font-size: 6.5rem; opacity: 0.95; padding-right: 1.5rem;">🥦🍎🥛</div>
            </div>

            <!-- Slide 2 -->
            <div class="slide slide-2" id="slide-1">
                <div class="slide-2-left">
                    <div class="slide-badge" style="background:#79B425; color:#FFFFFF;">⚡ OFERTA RELÁMPAGO FEFO • -20% DCTO</div>
                    <div class="slide-title" style="font-size: 1.85rem;">{prod_oferta_nombre} a solo {prod_oferta_precio}</div>
                    <div class="slide-desc">Precio regular {prod_oferta_regular}. Últimas {prod_oferta_stock} unidades con descuento especial del día por fecha próxima.</div>
                    <div><span class="slide-btn" style="background:#79B425; color:#FFFFFF;">¡Aprovechar Ahora!</span></div>
                </div>
                <div class="slide-2-right">
                    <div style="font-size: 0.75rem; font-weight:800; color:#55A6C3; text-transform:uppercase; letter-spacing:0.5px; margin-bottom:0.4rem;">STOCK LIMITADO</div>
                    <div style="font-size: 2.3rem; font-weight:900; color:#1D6517; line-height:1;">{prod_oferta_precio}</div>
                    <div style="font-size: 0.9rem; color:#6B7280; margin-top:0.3rem;">Reserva con Yape, Plin o Efectivo</div>
                    <div style="font-size: 3.5rem; margin-top: 0.6rem;">🏷️</div>
                </div>
            </div>

            <!-- Slide 3 -->
            <div class="slide slide-3" id="slide-2">
                <div class="slide-1-content">
                    <div class="slide-badge">⏱️ Recojo Exprés</div>
                    <div class="slide-title">Sin colas ni esperas:<br>Tu pedido listo en 30 minutos</div>
                    <div class="slide-desc">Avisa por WhatsApp con tu comprobante y retira tu bolsa empacada al instante en caja rápida.</div>
                    <div class="slide-btn">Hacer Pedido Ahora 🛒</div>
                </div>
                <div style="font-size: 6.5rem; opacity: 0.95; padding-right: 1.5rem;">🛍️📲⚡</div>
            </div>

            <!-- Indicadores -->
            <div class="indicators">
                <div class="dot active" onclick="gotoSlide(0)"></div>
                <div class="dot" onclick="gotoSlide(1)"></div>
                <div class="dot" onclick="gotoSlide(2)"></div>
            </div>
        </div>

        <script>
            let current = 0;
            const total = 3;
            function showSlide(idx) {{
                for (let i = 0; i < total; i++) {{
                    const s = document.getElementById('slide-' + i);
                    const d = document.getElementsByClassName('dot')[i];
                    if (s) s.className = (i === idx) ? 'slide ' + s.classList[1] + ' active' : 'slide ' + s.classList[1];
                    if (d) d.className = (i === idx) ? 'dot active' : 'dot';
                }}
            }}
            function nextSlide() {{
                current = (current + 1) % total;
                showSlide(current);
            }}
            function gotoSlide(idx) {{
                current = idx;
                showSlide(current);
            }}
            setInterval(nextSlide, 3000);
        </script>
    </body>
    </html>
    """
    st.components.v1.html(banner_carousel_html, height=325)

    # -------------------------------------------------------------
    # 3. FRANJA DE RECOJO CON BOTÓN POPOVER DEL MAPA
    # -------------------------------------------------------------
    col_strip_txt, col_strip_map = st.columns([7.5, 2.5], vertical_alignment="center")
    with col_strip_txt:
        st.markdown("""
        <div style="background-color: #F8F9FA; border: 1px solid #E5E7EB; border-radius: 12px; padding: 0.65rem 1rem; display: flex; align-items: center; gap: 0.6rem; font-size: 0.88rem; color: #374151;">
            <span>🏪</span>
            <span><strong>Modalidad:</strong> Solo recojo en tienda (listo en 1 hora con código PIN)</span>
            <span style="color:#D1D5DB;">•</span>
            <span style="color:#6B7280;">Av. Ejército 412, Yanahuara, Arequipa</span>
        </div>
        """, unsafe_allow_html=True)

    with col_strip_map:
        popover_mapa = st.popover("📍 Ver ubicación en el mapa", use_container_width=True)
        with popover_mapa:
            st.markdown("""
            <div style="text-align: center; padding: 0.5rem;">
                <p style="font-weight: 700; color: #054204; margin-bottom: 0.3rem;">Minimarket Martita</p>
                <p style="font-size: 0.85rem; color: #4B5563; margin-bottom: 0.6rem;">Av. Ejército 412, Yanahuara, Arequipa<br><span style="color:#1D6517; font-weight:600;">Atención: Lun a Dom 7:00 am - 10:00 pm</span></p>
                <a href="https://maps.google.com/?q=Yanahuara,Arequipa" target="_blank" style="display:inline-block; background-color:#55A6C3; color:#FFFFFF; padding:0.4rem 1rem; border-radius:8px; text-decoration:none; font-size:0.85rem; font-weight:700;">Abrir en Google Maps ↗</a>
            </div>
            """, unsafe_allow_html=True)

    # -------------------------------------------------------------
    # 4. SELECTOR HORIZONTAL DE CATEGORÍAS CENTRADAS
    # -------------------------------------------------------------
    lista_categorias = list(IMAGENES_CATEGORIAS.keys())
    cat_cols = st.columns(len(lista_categorias))

    for i, cat_name in enumerate(lista_categorias):
        cat_icon = IMAGENES_CATEGORIAS.get(cat_name, "📦")
        es_seleccionada = (st.session_state.cat_activa == cat_name)
        
        # Estilo de tarjeta centrada
        bg_card = "#1D6517" if es_seleccionada else "#F5F6F5"
        color_text = "#FFFFFF" if es_seleccionada else "#054204"
        border_style = "1px solid #1D6517" if es_seleccionada else "1px solid #E5E7EB"

        with cat_cols[i]:
            card_html = f"""
            <div style="background-color: {bg_card}; border: {border_style}; border-radius: 14px; min-height: 100px; display: flex; flex-direction: column; align-items: center; justify-content: center; text-align: center; padding: 0.5rem 0.3rem; margin-bottom: 0.3rem; transition: all 0.2s ease;">
                <div style="font-size: 1.8rem; line-height: 1; margin-bottom: 0.35rem;">{cat_icon}</div>
                <div style="font-size: 0.76rem; font-weight: 700; color: {color_text}; line-height: 1.15; padding: 0 2px;">{cat_name}</div>
            </div>
            """
            st.markdown(card_html, unsafe_allow_html=True)
            # Botón invisible/discreto para seleccionar la categoría
            btn_lbl = "✓" if es_seleccionada else "Elegir"
            if st.button(btn_lbl, key=f"btn_cat_sel_{cat_name}", use_container_width=True):
                st.session_state.cat_activa = cat_name
                st.rerun()

    st.markdown("<div style='height: 1.2rem;'></div>", unsafe_allow_html=True)

    # -------------------------------------------------------------
    # 5. FILTRADO Y OBTENCIÓN DEL CATÁLOGO
    # -------------------------------------------------------------
    df_catalogo = negocio.obtener_catalogo_cliente()

    # Filtrado en Python puro sobre el DataFrame retornado
    if not df_catalogo.empty:
        if st.session_state.cat_activa == "Ofertas FEFO":
            if "en_oferta" in df_catalogo.columns:
                df_catalogo = df_catalogo[df_catalogo["en_oferta"] == True]
        elif st.session_state.cat_activa != "Todas":
            if "categoria" in df_catalogo.columns:
                df_catalogo = df_catalogo[df_catalogo["categoria"] == st.session_state.cat_activa]

        if filtro_nombre.strip() and "nombre" in df_catalogo.columns:
            query = filtro_nombre.strip().lower()
            df_catalogo = df_catalogo[df_catalogo["nombre"].astype(str).str.lower().str.contains(query, na=False)]

    # -------------------------------------------------------------
    # 6. DISTRIBUCIÓN DINÁMICA: 5 COLUMNAS O 3 COLUMNAS + CARRITO
    # -------------------------------------------------------------
    if st.session_state.ver_carrito:
        col_grid, col_cart = st.columns([3.2, 1.3], gap="medium")
    else:
        col_grid = st.container()
        col_cart = None

    # Renderizado del Grid de Productos
    with col_grid:
        cant_prods = len(df_catalogo) if not df_catalogo.empty else 0
        titulo_seccion = "Todos los productos" if st.session_state.cat_activa == "Todas" else f"Categoría: {st.session_state.cat_activa}"
        
        st.markdown(f"""
        <div style="display:flex; justify-content:space-between; align-items:baseline; margin-bottom: 0.8rem;">
            <div style="display:flex; align-items:baseline; gap: 0.6rem;">
                <h3 style="margin:0; font-size:1.3rem; font-weight:800; color:#054204;">{titulo_seccion}</h3>
                <span style="font-size:0.85rem; color:#6B7280; font-weight:600;">{cant_prods} productos</span>
            </div>
            <div style="font-size:0.75rem; color:#9CA3AF;">Precios incluyen IGV • Stock en tienda actualizado al instante</div>
        </div>
        """, unsafe_allow_html=True)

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
                    p_reg = float(p.get("precio_regular", 0.0))
                    p_fin = float(p.get("precio_final", p_reg))
                    p_stock = int(p.get("stock_actual", 0))
                    p_fefo = bool(p.get("en_oferta", False))
                    p_img = str(p.get("imagen_url", "")).strip() if p.get("imagen_url") is not None else ""

                    with grid_cols[c_idx]:
                        # Contenedor de imagen / ícono
                        img_tag = f'<img src="{p_img}" style="max-height:80px; max-width:90%; object-fit:contain; border-radius:8px;">'
                        icon_tag = f'<span style="font-size: 3rem;">{IMAGENES_CATEGORIAS.get(p_cat, "📦")}</span>'
                        img_visual = img_tag if p_img.startswith("http") else icon_tag
                        
                        # Badge FEFO
                        fefo_html = '<div class="badge-fefo">⚡ -20% FEFO</div>' if p_fefo else '<div style="height:22px;"></div>'

                        # Precios
                        if p_fefo and p_fin < p_reg:
                            precio_html = f'<span class="prod-price">S/ {p_fin:.2f}</span><span class="prod-price-old">S/ {p_reg:.2f}</span>'
                        else:
                            precio_html = f'<span class="prod-price">S/ {p_fin:.2f}</span>'

                        card_content = f"""
                        <div class="prod-card">
                            <div>
                                {fefo_html}
                                <div class="prod-img-box">
                                    {img_visual}
                                </div>
                                <div class="prod-title">{p_nombre}</div>
                                <div class="prod-stock">Disp: {p_stock} unid.</div>
                            </div>
                            <div style="margin-top: 0.5rem; margin-bottom: 0.6rem;">
                                {precio_html}
                            </div>
                        </div>
                        """
                        st.markdown(card_content, unsafe_allow_html=True)

                        # Botón agregar al carrito
                        if p_stock > 0:
                            if st.button("+ Agregar", key=f"btn_add_{p_id}_{row_start}_{c_idx}", use_container_width=True):
                                # Lógica pura de Python para actualizar carrito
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
                                            "en_oferta": p_fefo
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
            # Cabecera del carrito
            c_cart_tit, c_cart_close = st.columns([4, 1], vertical_alignment="center")
            with c_cart_tit:
                st.markdown(f"""
                <div style="display:flex; align-items:baseline; gap:0.4rem;">
                    <h3 style="margin:0; font-size:1.25rem; font-weight:800; color:#054204;">Tu Carrito</h3>
                    <span style="background-color:#79B425; color:#FFFFFF; font-size:0.75rem; font-weight:700; padding:0.15rem 0.5rem; border-radius:9999px;">{total_items_carrito} items</span>
                </div>
                """, unsafe_allow_html=True)
            with c_cart_close:
                if st.button("✕", key="btn_cerrar_carrito", help="Ocultar carrito"):
                    st.session_state.ver_carrito = False
                    st.rerun()

            st.markdown("""
            <div style="background-color:#FFFBEB; border:1px solid #FEF3C7; border-radius:10px; padding:0.5rem 0.8rem; font-size:0.78rem; color:#92400E; margin-top:0.4rem; margin-bottom:0.8rem;">
                🏠 <strong>Solo recojo:</strong> Av. Ejército 412 (1h)
            </div>
            """, unsafe_allow_html=True)

            if not st.session_state.carrito:
                st.info("Tu carrito está vacío. Agrega productos desde el catálogo.")
            else:
                subtotal_general = 0.0
                ahorro_fefo_total = 0.0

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
                        ahorro_fefo_total += c_cant * (c_preg - c_pfin)

                    st.markdown(f"""
                    <div style="background:#FFFFFF; border:1px solid #E5E7EB; border-radius:10px; padding:0.55rem; margin-bottom:0.4rem;">
                        <div style="font-size:0.85rem; font-weight:700; color:#054204; line-height:1.2;">{c_nom}</div>
                        <div style="font-size:0.85rem; font-weight:800; color:#1D6517; margin-top:0.15rem;">S/ {sub_item:.2f} <span style="font-size:0.72rem; color:#6B7280; font-weight:normal;">(S/ {c_pfin:.2f} c/u)</span></div>
                    </div>
                    """, unsafe_allow_html=True)

                    c_btn_m, c_btn_q, c_btn_p, c_btn_del = st.columns([1, 1, 1, 1])
                    with c_btn_m:
                        if st.button("➖", key=f"cart_dec_{c_id}_{idx_c}"):
                            if c_cant > 1:
                                it["cantidad"] -= 1
                            else:
                                st.session_state.carrito.pop(idx_c)
                            st.rerun()
                    with c_btn_q:
                        st.markdown(f"<div style='text-align:center; font-size:0.85rem; font-weight:700; padding-top:0.3rem;'>{c_cant}</div>", unsafe_allow_html=True)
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

                # Resumen de totales
                st.markdown("<hr style='margin: 0.8rem 0; border: none; border-top: 1px solid #E5E7EB;'>", unsafe_allow_html=True)
                
                ahorro_html = f"""
                <div style="display:flex; justify-content:space-between; font-size:0.82rem; color:#79B425; font-weight:700; margin-bottom:0.25rem;">
                    <span>Ahorro por ofertas FEFO</span>
                    <span>- S/ {ahorro_fefo_total:.2f}</span>
                </div>
                """ if ahorro_fefo_total > 0 else ""

                st.markdown(f"""
                <div style="background:#F8F9FA; border:1px solid #E5E7EB; border-radius:10px; padding:0.7rem; margin-bottom:0.8rem;">
                    <div style="display:flex; justify-content:space-between; font-size:0.85rem; color:#4B5563; margin-bottom:0.25rem;">
                        <span>Subtotal productos</span>
                        <span>S/ {subtotal_general + ahorro_fefo_total:.2f}</span>
                    </div>
                    {ahorro_html}
                    <div style="display:flex; justify-content:space-between; font-size:1.1rem; font-weight:800; color:#054204; margin-top:0.4rem; padding-top:0.4rem; border-top:1px dashed #E5E7EB;">
                        <span>Total a pagar</span>
                        <span style="color:#1D6517;">S/ {subtotal_general:.2f}</span>
                    </div>
                </div>
                """, unsafe_allow_html=True)

                # Formulario ágil de reserva
                st.markdown("<div style='font-size:0.82rem; font-weight:800; color:#054204; margin-bottom:0.4rem; text-transform:uppercase; letter-spacing:0.5px;'>Datos para tu recojo en 1 hora</div>", unsafe_allow_html=True)
                
                with st.form("form_reserva_cliente", clear_on_submit=False):
                    f_nombre = st.text_input("Tu Nombre Completo *", placeholder="Ej: Camila Luna")
                    f_fono = st.text_input("Tu WhatsApp *", placeholder="Ej: 987654321")
                    f_metodo = st.radio("Método de pago en tienda", ["Yape", "Plin", "Efectivo"], horizontal=True)
                    f_operacion = st.text_input("Código de operación Yape/Plin (opcional)", placeholder="Si ya pagaste, ingresa los últimos 4 dígitos")

                    btn_confirmar = st.form_submit_button("✅ Confirmar Reserva (Recojo en 1h)", use_container_width=True)

                    if btn_confirmar:
                        if not f_nombre.strip() or not f_fono.strip():
                            st.error("Por favor ingresa tu Nombre y WhatsApp para procesar la reserva.")
                        else:
                            # Preparamos lista para negocio.crear_pedido_cliente
                            items_pedido = [{"codigo": it["id"], "id": it["id"], "cantidad": it["cantidad"]} for it in st.session_state.carrito]
                            exito, mensaje, datos_pedido = negocio.crear_pedido_cliente(
                                cliente_nombre=f_nombre.strip(),
                                cliente_telefono=f_fono.strip(),
                                items=items_pedido,
                                codigo_operacion_yape=f_operacion.strip() if f_operacion.strip() else None
                            )

                            if exito:
                                st.session_state.ultimo_pedido = datos_pedido
                                st.session_state.carrito = []
                                st.success("¡Tu pedido fue reservado con éxito!")
                                st.rerun()
                            else:
                                st.error(f"No se pudo completar la reserva: {mensaje}")

            # Mostrar confirmación si hay un pedido recién emitido
            if st.session_state.ultimo_pedido is not None:
                p_info = st.session_state.ultimo_pedido
                st.markdown("<hr style='margin: 0.8rem 0; border: none; border-top: 1px solid #E5E7EB;'>", unsafe_allow_html=True)
                st.markdown(f"""
                <div style="background:#ECFDF5; border:1px solid #A7F3D0; border-radius:12px; padding:0.8rem; margin-bottom:0.6rem;">
                    <div style="font-size:0.9rem; font-weight:800; color:#065F46;">✅ ¡Reserva #{p_info.get('id')} Confirmada!</div>
                    <div style="font-size:0.82rem; color:#047857; margin-top:0.25rem;">
                        <strong>Hora límite de recojo:</strong> {p_info.get('hora_limite', 'En 30 minutos')}<br>
                        <strong>Total:</strong> S/ {float(p_info.get('total', 0.0)):.2f}
                    </div>
                </div>
                """, unsafe_allow_html=True)

                if p_info.get("link_whatsapp"):
                    st.link_button("📲 Avisar a la Bodega por WhatsApp", p_info["link_whatsapp"], use_container_width=True)

                if st.button("❌ Cancelar mi pedido", key="btn_cancelar_pedido_reciente", use_container_width=True):
                    ok_can, msg_can = negocio.gestionar_pedido_duena(p_info["id"], "cancelar")
                    if ok_can:
                        st.session_state.ultimo_pedido = None
                        st.info("Pedido cancelado.")
                        st.rerun()
                    else:
                        st.error(msg_can)

    # -------------------------------------------------------------
    # 8. PIE DE PÁGINA (CONSULTA FIADO Y CANDADO DISCRETO)
    # -------------------------------------------------------------
    st.markdown("<div style='height: 2.5rem;'></div>", unsafe_allow_html=True)
    st.markdown("<hr style='border: none; border-top: 1px solid #E5E7EB; margin-bottom: 1.2rem;'>", unsafe_allow_html=True)

    with st.expander("💳 Consultar mi Cuenta / Fiado", expanded=False):
        st.markdown("<p style='font-size:0.88rem; color:#4B5563;'>Ingresa tu DNI para consultar tu estado de cuenta de fiados pendientes y saldo disponible.</p>", unsafe_allow_html=True)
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
                if res_fiado.get("encontrado"):
                    st.markdown(f"""
                    <div style="background:#F8F9FA; border:1px solid #E5E7EB; border-radius:10px; padding:0.8rem; margin-top:0.6rem;">
                        <div style="font-weight:700; color:#054204;">Cliente: {res_fiado.get('nombre')}</div>
                        <div style="font-size:0.9rem; margin-top:0.3rem;">Deuda pendiente: <strong style="color:#DC2626;">S/ {float(res_fiado.get('deuda_total', 0.0)):.2f}</strong></div>
                        <div style="font-size:0.9rem;">Límite de crédito: <strong>S/ {float(res_fiado.get('limite_credito', 0.0)):.2f}</strong></div>
                        <div style="font-size:0.9rem;">Saldo disponible para fiar: <strong style="color:#1D6517;">S/ {float(res_fiado.get('saldo_disponible', 0.0)):.2f}</strong></div>
                    </div>
                    """, unsafe_allow_html=True)
                else:
                    st.info(res_fiado.get("mensaje", "No se encontró registro de cliente con ese DNI."))

    # Pie inferior discreto con candado de acceso a la dueña
    col_foot_copy, col_foot_lock = st.columns([9.5, 0.5], vertical_alignment="center")
    with col_foot_copy:
        st.markdown("<span style='font-size:0.75rem; color:#9CA3AF;'>© 2026 MINIMARKET MARTITA • Sistema de Bodega Inteligente • Yanahuara, Arequipa</span>", unsafe_allow_html=True)
    with col_foot_lock:
        if st.button("🔒", key="btn_candado_discreto", help="Acceso de Administración"):
            st.session_state.mostrar_login = not st.session_state.mostrar_login
            st.rerun()

    # Formulario modal de login para la dueña
    if st.session_state.mostrar_login:
        st.markdown("<div style='height: 1rem;'></div>", unsafe_allow_html=True)
        with st.container():
            st.markdown("""
            <div style="background-color: #FFFFFF; border: 1px solid #E5E7EB; border-radius: 14px; padding: 1.2rem; max-width: 420px; margin: 0 auto; box-shadow: 0 4px 15px rgba(0,0,0,0.06);">
                <div style="font-weight:800; font-size:1.1rem; color:#054204; margin-bottom:0.2rem;">🔒 Acceso Exclusivo Administrador</div>
                <div style="font-size:0.8rem; color:#6B7280; margin-bottom:0.8rem;">Ingresa tus credenciales para gestionar el Minimarket</div>
            </div>
            """, unsafe_allow_html=True)

            with st.form("form_login_duena_modal"):
                u_input = st.text_input("Usuario", placeholder="admin")
                p_input = st.text_input("Contraseña", type="password")
                b_entrar, b_cerrar = st.columns(2)
                with b_entrar:
                    btn_login = st.form_submit_button("Ingresar", use_container_width=True)
                with b_cerrar:
                    btn_cancel = st.form_submit_button("Cancelar", use_container_width=True)

                if btn_login:
                    if negocio.autenticar_duena(u_input, p_input):
                        st.session_state.autenticado = True
                        st.session_state.mostrar_login = False
                        st.rerun()
                    else:
                        st.error("Credenciales incorrectas.")
                if btn_cancel:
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
