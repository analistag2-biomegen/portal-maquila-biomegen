import base64
from datetime import datetime
from functools import lru_cache
import io
import json
import os
import random
import re
import unicodedata

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import (
    Image as ReportlabImage,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
import streamlit as st

st.set_page_config(
    page_title="Portal de Maquila - BIOMEGEN",
    page_icon="🔬",
    layout="wide",
    initial_sidebar_state="expanded",
)

ARCHIVO_DATOS = "datos_maquila.json"

# -------------------------------------------------------------
# ESTILOS CSS LIMPIOS Y MODERNOS
# -------------------------------------------------------------
st.markdown(
    """
    <style>
    .stApp {
        background-color: #f8fafc !important;
    }

    [data-testid="stSidebar"] {
        background-color: #8CA7B8 !important;
    }

    [data-testid="stSidebar"] h1, [data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3,
    [data-testid="stSidebar"] p, [data-testid="stSidebar"] label, [data-testid="stSidebar"] span {
        color: #042234 !important;
    }

    div[data-baseweb="input"] > div, textarea {
        background-color: #ffffff !important;
        border: 1.5px solid #94a3b8 !important;
        border-radius: 8px !important;
        color: #0f172a !important;
    }

    div[data-baseweb="input"] input, textarea {
        color: #0f172a !important;
    }

    button[data-baseweb="tab"] {
        font-weight: 800 !important;
        font-size: 1rem !important;
        color: #094A73 !important;
        padding: 10px 18px !important;
    }

    button[aria-selected="true"] {
        border-bottom-color: #de6519 !important;
        color: #de6519 !important;
    }

    div.stButton > button, div.stDownloadButton > button {
        background-color: #094A73 !important;
        color: #ffffff !important;
        border: none !important;
        border-radius: 8px !important;
        font-weight: 700 !important;
    }

    div.stButton > button:hover, div.stDownloadButton > button:hover {
        background-color: #06324f !important;
        color: #ffffff !important;
    }

    div.stDownloadButton > button[kind="primary"] {
        background-color: #de6519 !important;
        color: #ffffff !important;
        font-size: 0.95rem !important;
    }

    div.stDownloadButton > button[kind="primary"]:hover {
        background-color: #c45412 !important;
    }

    div.stButton > button[kind="secondary"] {
        background-color: #ffffff !important;
        color: #094A73 !important;
        border: 1.5px solid #cbd5e1 !important;
    }

    div.stButton > button[kind="secondary"]:hover {
        border-color: #094A73 !important;
        background-color: #f1f5f9 !important;
    }

    .titulo-azul {
        color: #094A73 !important;
        font-weight: 800 !important;
    }

    .header-maquila {
        background: linear-gradient(90deg, #094A73 0%, #166596 100%);
        color: #ffffff;
        padding: 16px 22px;
        border-radius: 12px;
        margin-bottom: 12px;
    }

    .card-estudio {
        background-color: #ffffff;
        border: 1px solid #cbd5e1;
        border-left: 5px solid #094A73;
        border-radius: 10px;
        padding: 13px 16px;
        margin-bottom: 8px;
    }

    .badge-tubo {
        display: inline-block;
        background-color: #e0f2fe;
        color: #0369a1;
        border-radius: 6px;
        padding: 3px 9px;
        font-size: 0.82rem;
        font-weight: 700;
        margin-right: 6px;
        margin-bottom: 4px;
    }

    .badge-entrega {
        display: inline-block;
        background-color: #fef3c7;
        color: #92400e;
        border-radius: 6px;
        padding: 3px 9px;
        font-size: 0.82rem;
        font-weight: 700;
        margin-right: 6px;
        margin-bottom: 4px;
    }

    .badge-precio {
        display: inline-block;
        background-color: #dcfce7;
        color: #166534;
        border-radius: 6px;
        padding: 3px 9px;
        font-size: 0.85rem;
        font-weight: 800;
        margin-bottom: 4px;
    }

    .grupo-tubo-box {
        background-color: #f1f5f9;
        border: 1px solid #cbd5e1;
        border-radius: 8px;
        padding: 10px 14px;
        margin-bottom: 8px;
    }

    .paciente-card-header {
        background-color: #094A73;
        color: #ffffff;
        padding: 7px 14px;
        border-radius: 8px;
        font-weight: 800;
        font-size: 0.92rem;
        margin-top: 10px;
        margin-bottom: 8px;
    }

    .tarjeta-contacto {
        background-color: rgba(255, 255, 255, 0.86);
        border-left: 4px solid #094A73;
        border-radius: 8px;
        padding: 10px 12px;
        margin-bottom: 10px;
        font-size: 0.84rem;
        color: #042234;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

SINONIMOS_ABREVIATURAS = {
    "bh": "biometria hematica",
    "bhc": "biometria hematica",
    "ego": "examen general de orina",
    "qs": "quimica sanguinea",
    "pfh": "pruebas de funcion hepatica",
    "e2": "estradiol",
    "cpk": "creatinfosfoquinasa",
    "ldl": "colesterol ldl",
    "bun": "nitrogeno ureico",
}

STOP_WORDS = {
    "de", "del", "la", "el", "los", "las", "en", "para", "con", "sin", "un", "una", "y"
}

NUMEROS_QS = [3, 4, 5, 6, 12, 14, 19, 24, 27, 28, 30, 32, 36, 38, 44]
MAPA_ALIAS_QS = {
    f"qs{n}": [f"qs{n}", f"quimica sanguinea {n}", f"quimica sanguinea de {n}"]
    for n in NUMEROS_QS
}
MAPA_ALIAS_QS["bh"] = ["bh", "biometria hematica"]
MAPA_ALIAS_QS["ego"] = ["ego", "examen general de orina"]


@lru_cache(maxsize=None)
def normalizar(texto):
    if not texto:
        return ""
    texto_str = str(texto).lower()
    nfkd = unicodedata.normalize("NFKD", texto_str)
    texto_sin_acentos = "".join([c for c in nfkd if not unicodedata.combining(c)])
    texto_limpio = texto_sin_acentos.replace("-", " ")
    return re.sub(r"[^\w\s]", " ", texto_limpio).strip()


@lru_cache(maxsize=None)
def normalizar_sin_espacios(texto):
    return normalizar(texto).replace(" ", "")


@lru_cache(maxsize=None)
def obtener_palabras_clave(texto):
    norm = normalizar(texto)
    palabras = norm.split()
    return tuple(p for p in palabras if p not in STOP_WORDS and len(p) > 1)


def separar_terminos_multiformato(texto):
    if not texto:
        return []
    lineas = texto.splitlines()
    resultados = []
    for linea in lineas:
        actual = []
        nivel_parentesis = 0
        for char in linea:
            if char == "(":
                nivel_parentesis += 1
                actual.append(char)
            elif char == ")":
                if nivel_parentesis > 0:
                    nivel_parentesis -= 1
                actual.append(char)
            elif char == "," and nivel_parentesis == 0:
                termino = "".join(actual).strip()
                if termino:
                    resultados.append(termino)
                actual = []
            else:
                actual.append(char)
        if actual:
            termino = "".join(actual).strip()
            if termino:
                resultados.append(termino)
    return resultados


@lru_cache(maxsize=None)
def _tokens_objetivo(texto):
    return frozenset(obtener_palabras_clave(texto))


def coincide_busqueda(termino_buscado, texto_objetivo):
    t_clean = normalizar_sin_espacios(termino_buscado)
    obj_clean = normalizar_sin_espacios(texto_objetivo)

    if not t_clean or not obj_clean:
        return False

    if "ca27" in t_clean and "qs" in obj_clean:
        return False
    if "qs" in t_clean and "ca27" in obj_clean:
        return False

    if t_clean in obj_clean or obj_clean in t_clean:
        return True

    t_norm = normalizar(termino_buscado)
    t_expandido = SINONIMOS_ABREVIATURAS.get(t_norm, t_norm)
    if normalizar_sin_espacios(t_expandido) in obj_clean:
        return True

    tokens_buscados = obtener_palabras_clave(t_expandido)
    tokens_objetivo = _tokens_objetivo(texto_objetivo)

    if tokens_buscados:
        coincidencias = sum(
            1 for tok in tokens_buscados
            if tok in tokens_objetivo or any(tok in obj_tok for obj_tok in tokens_objetivo)
        )
        if coincidencias / len(tokens_buscados) >= 0.5:
            return True

    return False


def clasificar_recipientes_muestra(texto_muestra):
    m = normalizar(texto_muestra)
    if not m or m in ["na", "no especificada", "none"]:
        return ["⚪ Muestra estándar (Confirmar con lab)"]

    recipientes = []
    if "suero" in m:
        if "sin gel" in m or "no gel" in m or "tapa roja" in m or "tubo rojo" in m:
            recipientes.append("🔴 Tubo Rojo SIN Gel (Suero)")
        else:
            recipientes.append("🟡/🔴 Tubo Rojo o Amarillo (Suero)")
    if "edta" in m or ("sangre total" in m and "citrato" not in m and "heparina" not in m):
        recipientes.append("🟣 Tubo Lila (Sangre Total / EDTA)")
    if "citrat" in m:
        recipientes.append("🔵 Tubo Azul (Plasma Citratado)")
    if "heparin" in m:
        recipientes.append("🟢 Tubo Verde (Plasma Heparina)")
    if "orina" in m:
        recipientes.append("🧪 Frasco Estéril (Orina)")
    if "heces" in m or "copro" in m:
        recipientes.append("💩 Frasco Boca Ancha (Heces)")
    if "exudado" in m or "hisopo" in m:
        recipientes.append("🧫 Medio de Transporte / Hisopo")
    if "cabello" in m:
        recipientes.append("✉️ Sobre Limpio (Cabello)")

    if not recipientes:
        recipientes.append(f"🧬 {texto_muestra.strip()}")

    return recipientes


def limpiar_etiqueta_tubo_pdf(texto_tubo):
    """Elimina emojis y símbolos iniciales para que ReportLab renderice el texto limpio."""
    limpio = re.sub(r"[^\w\s/()-]", "", texto_tubo).strip()
    return limpio.lstrip("/ ").strip()


def calcular_tiempo_maximo_orden(lista_estudios):
    max_horas = -1
    etiqueta_max = "Mismo día"

    for est in lista_estudios:
        raw = str(est.get("tiempo_entrega", "")).strip()
        norm = normalizar(raw)
        if not norm or norm in ["na", "no especificado"]:
            continue

        horas = 0
        if "mismo dia" in norm:
            horas = 8
        elif "hr" in norm or "hora" in norm:
            nums = re.findall(r"\d+", norm)
            horas = int(nums[0]) if nums else 2
        elif "d h" in norm or "dh" in norm or "dia" in norm:
            nums = re.findall(r"\d+", norm)
            dias = int(nums[0]) if nums else 1
            horas = dias * 24
        else:
            horas = 24

        if horas > max_horas:
            max_horas = horas
            etiqueta_max = raw

    return etiqueta_max


def detectar_alertas_estabilidad(lista_estudios):
    alertas = set()
    for est in lista_estudios:
        nom = normalizar(est.get("nombre", ""))
        muestra = normalizar(est.get("tipo_muestra", ""))
        ind = normalizar(est.get("indicaciones", ""))

        if "citrat" in muestra or any(k in nom for k in ["protrombina", "tromboplastina", "fibrinogeno", "dimero"]):
            alertas.add("🔵 **Coagulación (Tubo Azul):** Llenar hasta la marca exacta y centrifugar antes de 2 horas.")
        if "acido lactico" in nom or "lactato" in nom:
            alertas.add("❄️ **Ácido Láctico:** Enviar plasma en frío (2–8 °C) inmediatamente tras la toma.")
        if any(k in nom for k in ["insulina", "peptido c", "paratohormona", "pth", "acth", "renina", "aldosterona"]):
            alertas.add("🧊 **Analito Sensible:** Separar suero/plasma de inmediato y mantener refrigerado.")
        if "cultivo" in nom or "exudado" in nom:
            alertas.add("🧫 **Microbiología:** Enviar en medio de transporte vigente sin congelar.")
        if "orina de 24" in muestra or "orina de 24" in nom:
            alertas.add("🧪 **Orina de 24 horas:** Anotar el volumen total recolectado en la orden.")
        if "anti doping" in nom or "antidoping" in nom or "presencia" in ind:
            alertas.add("📋 **Cadena de Custodia (Antidoping):** Requiere verificación de identidad y formato firmado.")
        if "sin gel" in muestra or "no gel" in muestra:
            alertas.add("🔴 **Suero Sin Gel:** No utilizar tubos con gel separador (interfiere con la técnica).")

    return sorted(list(alertas))


def generar_folio_hielera():
    hoy = datetime.now().strftime("%d%m")
    rand = random.randint(100, 999)
    return f"MAQ-{hoy}-{rand}"


RUTAS_POSIBLES_LOGO = ["LOGO BIOMEGEN SF.png", "LOGO BIOMEGEN.png", "LOGO BIOMEGEN_2.png"]


def buscar_logo():
    for ruta in RUTAS_POSIBLES_LOGO:
        if os.path.exists(ruta):
            return ruta
    return None


@st.cache_data
def logo_en_base64(ruta):
    with open(ruta, "rb") as image_file:
        return base64.b64encode(image_file.read()).decode()


# -------------------------------------------------------------
# GENERADOR DE PDF DE REMISIÓN / ORDEN DE MAQUILA
# -------------------------------------------------------------
def generar_pdf_remision_maquila(orden_envio, folio_hielera, lab_remitente, grupos_por_tubo, tiempo_max_orden, fecha_txt):
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        leftMargin=36,
        rightMargin=36,
        topMargin=36,
        bottomMargin=36,
    )

    styles = getSampleStyleSheet()
    style_normal = styles["Normal"]

    style_header_right = ParagraphStyle(
        "HeaderRight",
        parent=style_normal,
        fontName="Helvetica",
        fontSize=6.8,
        leading=8.5,
        alignment=2,
        textColor=colors.HexColor("#334155"),
    )

    style_banner = ParagraphStyle(
        "Banner",
        parent=style_normal,
        fontName="Helvetica-Bold",
        fontSize=10,
        leading=12,
        alignment=1,
        textColor=colors.HexColor("#0f172a"),
    )

    style_cell = ParagraphStyle(
        "Cell",
        parent=style_normal,
        fontName="Helvetica",
        fontSize=8.3,
        leading=10.2,
    )

    style_cell_bold = ParagraphStyle(
        "CellBold",
        parent=style_normal,
        fontName="Helvetica-Bold",
        fontSize=8.3,
        leading=10.2,
    )

    style_cell_right = ParagraphStyle(
        "CellRight",
        parent=style_normal,
        fontName="Helvetica-Bold",
        fontSize=8.3,
        leading=10.2,
        alignment=2,
    )

    style_leyenda = ParagraphStyle(
        "LeyendaDH",
        parent=style_normal,
        fontName="Helvetica-Oblique",
        fontSize=8,
        leading=10,
        textColor=colors.HexColor("#475569"),
    )

    story = []
    ruta_logo_final = buscar_logo()

    if ruta_logo_final:
        p_logo = ReportlabImage(ruta_logo_final, width=180, height=45)
    else:
        p_logo = Paragraph("<b>BIOMEGEN</b><br/><font size=8 color='#094A73'>LAB GENÓMICO</font>", style_cell_bold)

    p_addr = Paragraph(
        "<b>QUERÉTARO:</b> Hospital San José, Prolongación Constituyentes No. Ext. 302, Torre 3, Piso 17, Col. El Jacal, Querétaro, Qro.<br/>"
        "Tel: 442 903 5829 / 442 903 5830 | WhatsApp: 442 553 9123<br/>"
        "<b>CELAYA:</b> Hospital San José de Celaya, Eje Norte-Poniente Manuel J. Clouthier Ext. 200, Int. 804, Villas de la Hacienda, C.P. 38020, Celaya, Gto.<br/>"
        "Tel: 461 617 5253 | WhatsApp: 442 825 7499",
        style_header_right,
    )
    t_header = Table([[p_logo, p_addr]], colWidths=[170, 370])
    t_header.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))
    story.append(t_header)
    story.append(Spacer(1, 10))

    lab_texto = lab_remitente.strip() if lab_remitente.strip() else "Laboratorio Aliado / Maquila"
    pacientes_unicos = sorted(list({info.get("paciente", "Paciente 1") for info in orden_envio.values()}))

    p_meta_left = Paragraph(
        f"<b>Laboratorio Remitente:</b> {lab_texto}<br/>"
        f"<b>Pacientes en Hielera ({len(pacientes_unicos)}):</b> {', '.join(pacientes_unicos)}",
        style_cell,
    )
    p_meta_right = Paragraph(
        f"<b>Folio Hielera:</b> {folio_hielera}<br/>"
        f"<b>Fecha Emisión:</b> {fecha_txt}<br/>"
        f"<b>Entrega Máx. Estimada:</b> {tiempo_max_orden}",
        style_cell_right,
    )
    t_meta = Table([[p_meta_left, p_meta_right]], colWidths=[280, 260])
    t_meta.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
            ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
            ("PADDING", (0, 0), (-1, -1), 8),
        ])
    )
    story.append(t_meta)
    story.append(Spacer(1, 10))

    story.append(Paragraph("HOJA DE REMISIÓN Y COTIZACIÓN DE MAQUILA", style_banner))
    story.append(Spacer(1, 5))

    table_data = [[
        Paragraph("<b>PACIENTE</b>", style_cell_bold),
        Paragraph("<b>ESTUDIO / PERFIL</b>", style_cell_bold),
        Paragraph("<b>MUESTRA</b>", style_cell_bold),
        Paragraph("<b>ENTREGA</b>", style_cell_bold),
        Paragraph("<b>IMPORTE</b>", style_cell_right),
    ]]

    total_maquila = 0.0
    indicaciones_unicas = {}

    # Ordenar por paciente para una remisión clara
    items_ordenados = sorted(
        orden_envio.values(),
        key=lambda x: (x.get("paciente", "Paciente 1"), x["datos"].get("nombre", "")),
    )

    for item in items_ordenados:
        pac = item.get("paciente", "Paciente 1")
        datos_est = item["datos"]
        nom = datos_est.get("nombre", "Estudio")
        precio_u = float(datos_est.get("precio", 0.0))
        cant = item["cantidad"]
        sub = precio_u * cant
        total_maquila += sub

        muestra = datos_est.get("tipo_muestra", "No especificada")
        tiempo = datos_est.get("tiempo_entrega", "N/A")
        indicacion = datos_est.get("indicaciones", "Sin indicaciones especiales.")

        nombre_fmt = nom.upper()
        if cant > 1:
            nombre_fmt += f" (x{cant})"

        analitos_incluidos = datos_est.get("analitos_incluidos", [])
        analitos_limpios = [
            str(a).strip() for a in analitos_incluidos
            if a and normalizar(a) != normalizar(nom)
        ]
        if analitos_limpios:
            detalle_txt = ", ".join(analitos_limpios)
            celda_estudio_html = (
                f"<b>{nombre_fmt}</b><br/>"
                f"<font size='6.8' color='#475569'><i>Incluye: {detalle_txt}</i></font>"
            )
        else:
            celda_estudio_html = f"<b>{nombre_fmt}</b>"

        table_data.append([
            Paragraph(pac, style_cell_bold),
            Paragraph(celda_estudio_html, style_cell),
            Paragraph(muestra, style_cell),
            Paragraph(tiempo, style_cell),
            Paragraph(f"${sub:,.2f}", style_cell_right),
        ])

        if nom.upper() not in indicaciones_unicas:
            indicaciones_unicas[nom.upper()] = indicacion

    t_estudios = Table(table_data, colWidths=[85, 215, 105, 65, 70])
    t_estudios.setStyle(
        TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#000000")),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f5f9")),
            ("PADDING", (0, 0), (-1, -1), 5),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ])
    )
    story.append(t_estudios)
    story.append(Spacer(1, 8))

    totales_data = [[
        Paragraph("<b>Total Maquila:</b>", style_cell_right),
        Paragraph(f"<b>${total_maquila:,.2f} MXN</b>", style_cell_right),
    ]]
    t_totales = Table(totales_data, colWidths=[110, 110])
    t_totales.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "RIGHT"), ("PADDING", (0, 0), (-1, -1), 3)]))

    t_totales_wrapper = Table([["", t_totales]], colWidths=[320, 220])
    t_totales_wrapper.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    story.append(t_totales_wrapper)
    story.append(Spacer(1, 10))

    # Checklist de tubos en la hielera
    story.append(Paragraph("RESUMEN DE TUBOS / RECIPIENTES EN HIELERA", style_banner))
    story.append(Spacer(1, 4))

    tubos_data = [[
        Paragraph("<b>RECIPIENTE / TUBO</b>", style_cell_bold),
        Paragraph("<b>ESTUDIOS ASIGNADOS</b>", style_cell_bold),
    ]]
    for tubo_raw, lista_est in grupos_por_tubo.items():
        tubo_limpio = limpiar_etiqueta_tubo_pdf(tubo_raw)
        estudios_txt = "; ".join(sorted(list(set(lista_est))))
        tubos_data.append([Paragraph(tubo_limpio, style_cell_bold), Paragraph(estudios_txt, style_cell)])

    t_tubos = Table(tubos_data, colWidths=[180, 360])
    t_tubos.setStyle(
        TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#000000")),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f5f9")),
            ("PADDING", (0, 0), (-1, -1), 5),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ])
    )
    story.append(t_tubos)
    story.append(Spacer(1, 10))

    # Tabla de indicaciones preanalíticas
    story.append(Paragraph("REQUISITOS PREANALÍTICOS E INDICACIONES", style_banner))
    story.append(Spacer(1, 4))

    ind_data = [[
        Paragraph("<b>ESTUDIO</b>", style_cell_bold),
        Paragraph("<b>INDICACIONES / PREPARACIÓN</b>", style_cell_bold),
    ]]
    for est_nom, est_ind in indicaciones_unicas.items():
        ind_data.append([Paragraph(est_nom, style_cell), Paragraph(est_ind, style_cell)])

    t_indicaciones = Table(ind_data, colWidths=[200, 340])
    t_indicaciones.setStyle(
        TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#000000")),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f5f9")),
            ("PADDING", (0, 0), (-1, -1), 5),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ])
    )
    story.append(t_indicaciones)

    story.append(Spacer(1, 10))
    story.append(
        Paragraph(
            "* D.H. = Día Hábil. Los tiempos de entrega comienzan a correr al momento de la recepción y validación de la muestra en BIOMEGEN.",
            style_leyenda,
        )
    )
    story.append(Spacer(1, 10))

    # Recuadro de Conformidad Preanalítica / Disclaimer
    p_disclaimer = Paragraph(
        "<b>DECLARACIÓN DE CONFORMIDAD PREANALÍTICA Y ENVÍO:</b><br/>"
        "El laboratorio o clínica remitente hace constar que ha revisado los requisitos preanalíticos, tipo de recipiente/tubo, "
        "volumen mínimo, rotulado legible de las muestras y condiciones de conservación/temperatura indicadas por <b>BIOMEGEN</b>. "
        "Asimismo, manifiesta estar consciente de que cualquier muestra recibida hemolizada, lipémica, coagulada, sin rotular, "
        "con volumen insuficiente o fuera de estabilidad será motivo de rechazo o reprogramación sin responsabilidad para el laboratorio de referencia.<br/><br/>"
        "<b>Nombre y Firma del Responsable de Envío:</b> _________________________________________________ &nbsp;&nbsp;&nbsp; <b>Hora de envío:</b> ____________",
        ParagraphStyle(
            "DisclaimerBox",
            parent=style_normal,
            fontName="Helvetica",
            fontSize=7.4,
            leading=9.6,
            textColor=colors.HexColor("#1e293b"),
        ),
    )

    t_disclaimer = Table([[p_disclaimer]], colWidths=[540])
    t_disclaimer.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fffbeb")),
            ("BOX", (0, 0), (-1, -1), 0.7, colors.HexColor("#d97706")),
            ("PADDING", (0, 0), (-1, -1), 8),
        ])
    )
    story.append(t_disclaimer)

    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()


class CatalogoMaquila:
    def __init__(self, datos):
        self.datos = datos
        self.paquetes = {}
        self.singles = {}
        self.items_unificados = []
        self._analitos_por_paquete = {}

        vistos = set()

        for item in datos:
            tipo_item = item.get("tipo")
            if tipo_item == "paquete" or "paquetes" in item:
                for pkg in item.get("paquetes", []):
                    if isinstance(pkg, dict):
                        nom_p = pkg.get("nombre", "").strip()
                        if nom_p and nom_p not in self.paquetes:
                            pkg_copy = dict(pkg)
                            pkg_copy["_tipo_registro"] = "Paquete / Perfil"
                            pkg_copy["_categoria"] = "Paquetes y Perfiles"
                            self.paquetes[nom_p] = pkg_copy
                            if nom_p not in vistos:
                                vistos.add(nom_p)
                                self.items_unificados.append(pkg_copy)
            elif tipo_item in ["single", "individual"]:
                nom_s = item.get("analito", item.get("nombre", "")).strip()
                if nom_s:
                    s_copy = dict(item)
                    s_copy["nombre"] = nom_s
                    s_copy["_tipo_registro"] = "Prueba Individual"
                    s_copy["_categoria"] = item.get("categoria", "").strip() or "Pruebas Individuales"
                    self.singles[normalizar(nom_s)] = s_copy
                    if nom_s not in vistos:
                        vistos.add(nom_s)
                        self.items_unificados.append(s_copy)

        for item in datos:
            for pkg in item.get("paquetes", []):
                self._analitos_por_paquete.setdefault(pkg.get("nombre"), []).append(item.get("analito"))

        for nom_p, pkg in self.paquetes.items():
            if not pkg.get("analitos_incluidos"):
                pkg["analitos_incluidos"] = list(self._analitos_por_paquete.get(nom_p, []))

    def buscar_omnibus(self, termino):
        t_norm = normalizar(termino)
        t_sin = normalizar_sin_espacios(termino)
        variantes = MAPA_ALIAS_QS.get(t_norm, [t_norm])

        resultados = []
        vistos = set()

        for est in self.items_unificados:
            nom = est.get("nombre", "")
            nom_norm = normalizar(nom)
            nom_sin = normalizar_sin_espacios(nom)

            score = 0
            if t_norm == nom_norm or (t_sin and t_sin == nom_sin):
                score = 100
            elif any(v == nom_norm or f"({v})" in nom_norm or v in nom_norm for v in variantes):
                score = 85
            elif (t_sin and (t_sin in nom_sin or nom_sin in t_sin)) or coincide_busqueda(termino, nom):
                score = 70

            if score > 0 and nom not in vistos:
                vistos.add(nom)
                resultados.append((score, float(est.get("precio", 0.0)), est, "Coincidencia exacta"))

        for nom_p, pkg in self.paquetes.items():
            if nom_p in vistos:
                continue
            analitos = pkg.get("analitos_incluidos", [])
            if any(coincide_busqueda(termino, a) or any(v in normalizar(a) for v in variantes) for a in analitos):
                vistos.add(nom_p)
                resultados.append((40, float(pkg.get("precio", 0.0)), pkg, f"Perfil que incluye {termino.title()}"))

        resultados.sort(key=lambda x: (-x[0], x[1]))
        return resultados

    def _mejor_opcion_por_termino(self, termino):
        t_norm = normalizar(termino)
        t_sin = normalizar_sin_espacios(termino)
        variantes = MAPA_ALIAS_QS.get(t_norm, [t_norm])

        singles_cand = []
        for s_norm, s_obj in self.singles.items():
            s_sin = normalizar_sin_espacios(s_obj.get("nombre", ""))
            if (
                t_norm == s_norm
                or t_norm in s_norm
                or (t_sin and (t_sin == s_sin or t_sin in s_sin))
                or coincide_busqueda(termino, s_obj.get("nombre", ""))
            ):
                p = float(s_obj.get("precio", 0.0))
                if p > 0:
                    exacto = 0 if (t_norm == s_norm or t_sin == s_sin) else 1
                    singles_cand.append((exacto, p, len(s_norm), s_obj))
        singles_cand.sort(key=lambda x: (x[0], x[1], x[2]))
        mejor_single = singles_cand[0][3] if singles_cand else None

        pkgs_cand = []
        for nom_p, pkg in self.paquetes.items():
            p = float(pkg.get("precio", 0.0))
            if p <= 0:
                continue
            nom_p_norm = normalizar(nom_p)
            nom_p_sin = normalizar_sin_espacios(nom_p)
            analitos_p = pkg.get("analitos_incluidos", [])

            es_nombre_directo = (
                t_norm == nom_p_norm
                or (t_sin and (t_sin == nom_p_sin or t_sin in nom_p_sin))
                or any(v == nom_p_norm or v in nom_p_norm for v in variantes)
            )
            es_en_analitos = any(
                coincide_busqueda(termino, a) or any(v in normalizar(a) for v in variantes)
                for a in analitos_p
            )

            if es_nombre_directo:
                pkgs_cand.append((0, p, pkg))
            elif es_en_analitos:
                pkgs_cand.append((1, p, pkg))

        pkgs_cand.sort(key=lambda x: (x[0], x[1]))
        mejor_pkg = pkgs_cand[0][2] if pkgs_cand else None

        return {"single": mejor_single, "paquete": mejor_pkg}

    def analizar_terminos_busqueda(self, terminos_list):
        if len(terminos_list) < 2:
            return None

        info_terminos = {t: self._mejor_opcion_por_termino(t) for t in terminos_list}

        costo_separado = 0.0
        items_separados = []
        paquetes_ya_contados = set()

        for t in terminos_list:
            inf = info_terminos[t]
            if inf["single"]:
                s = inf["single"]
                p = float(s.get("precio", 0.0))
                costo_separado += p
                items_separados.append({"estudio": s, "detalle": f"{s.get('nombre')} (${p:,.2f})"})
            elif inf["paquete"]:
                pkg = inf["paquete"]
                nom_p = pkg.get("nombre")
                p = float(pkg.get("precio", 0.0))
                if nom_p not in paquetes_ya_contados:
                    paquetes_ya_contados.add(nom_p)
                    costo_separado += p
                    items_separados.append({"estudio": pkg, "detalle": f"{nom_p} (${p:,.2f})"})

        candidatos_combo = []
        for nom_p, pkg in self.paquetes.items():
            precio_pkg = float(pkg.get("precio", 0.0))
            if precio_pkg <= 0:
                continue

            texto_pkg = normalizar(nom_p + " " + " ".join(pkg.get("analitos_incluidos", [])))
            cubiertos = []
            faltantes = []

            for t in terminos_list:
                t_norm = normalizar(t)
                variantes = MAPA_ALIAS_QS.get(t_norm, [t_norm])
                if any(v in texto_pkg or coincide_busqueda(v, texto_pkg) for v in variantes):
                    cubiertos.append(t)
                else:
                    faltantes.append(t)

            if len(cubiertos) >= 2:
                costo_faltantes = 0.0
                items_combo = [{"estudio": pkg, "detalle": f"{nom_p} (${precio_pkg:,.2f})"}]
                paqs_extra = {nom_p}

                for f_t in faltantes:
                    inf_f = info_terminos[f_t]
                    opciones_f = []
                    if inf_f["single"]:
                        opciones_f.append((float(inf_f["single"].get("precio", 0.0)), inf_f["single"]))
                    if inf_f["paquete"]:
                        opciones_f.append((float(inf_f["paquete"].get("precio", 0.0)), inf_f["paquete"]))

                    if opciones_f:
                        p_min, obj_min = min(opciones_f, key=lambda x: x[0])
                        nom_min = obj_min.get("nombre")
                        if nom_min not in paqs_extra:
                            paqs_extra.add(nom_min)
                            costo_faltantes += p_min
                            items_combo.append({"estudio": obj_min, "detalle": f"+ {nom_min} (${p_min:,.2f})"})

                costo_total_combo = precio_pkg + costo_faltantes
                candidatos_combo.append({
                    "paquete_principal": pkg,
                    "cubiertos": cubiertos,
                    "faltantes": faltantes,
                    "costo_total": costo_total_combo,
                    "items_combo": items_combo,
                })

        if not candidatos_combo or costo_separado <= 0:
            return None

        candidatos_combo.sort(key=lambda x: (x["costo_total"], -len(x["cubiertos"])))
        mejor_combo = candidatos_combo[0]

        return {
            "costo_separado": costo_separado,
            "items_separados": items_separados,
            "mejor_combo": mejor_combo,
            "costo_combo": mejor_combo["costo_total"],
            "ahorro_combo": costo_separado - mejor_combo["costo_total"],
        }

    def detectar_ahorro_por_paciente(self, orden_dict):
        por_paciente = {}
        for uid, item in orden_dict.items():
            pac = item.get("paciente", "Paciente 1")
            por_paciente.setdefault(pac, []).append((uid, item))

        mejor_global = None
        mayor_ahorro = 0.0

        for pac, lista_items in por_paciente.items():
            items_unitarios = [(uid, it) for uid, it in lista_items if it["cantidad"] == 1]
            if len(items_unitarios) < 2:
                continue

            costo_pac = sum(float(it["datos"].get("precio", 0.0)) for _, it in items_unitarios)

            for nom_p, pkg in self.paquetes.items():
                precio_pkg = float(pkg.get("precio", 0.0))
                if precio_pkg <= 0 or precio_pkg >= costo_pac:
                    continue

                analitos_pkg = {normalizar(a) for a in pkg.get("analitos_incluidos", [])}
                analitos_pkg.add(normalizar(nom_p))

                uids_cubiertos = []
                nombres_cubiertos = []
                costo_no_cubiertos = 0.0

                for uid, it in items_unitarios:
                    est_item = it["datos"]
                    nom_item = est_item.get("nombre", "")
                    incl_item = est_item.get("analitos_incluidos", [])
                    if incl_item:
                        cubre = all(normalizar(a) in analitos_pkg for a in incl_item)
                    else:
                        cubre = (
                            normalizar(nom_item) in analitos_pkg
                            or any(coincide_busqueda(nom_item, ap) for ap in analitos_pkg)
                        )

                    if cubre:
                        uids_cubiertos.append(uid)
                        nombres_cubiertos.append(nom_item)
                    else:
                        costo_no_cubiertos += float(est_item.get("precio", 0.0))

                if len(uids_cubiertos) >= 2:
                    costo_nuevo = precio_pkg + costo_no_cubiertos
                    ahorro = costo_pac - costo_nuevo
                    if ahorro > mayor_ahorro:
                        mayor_ahorro = ahorro
                        mejor_global = {
                            "paciente": pac,
                            "paquete": pkg,
                            "uids_cubiertos": uids_cubiertos,
                            "nombres_cubiertos": nombres_cubiertos,
                            "ahorro": ahorro,
                        }

        return mejor_global


@st.cache_resource
def cargar_catalogo_v5(fecha_modificacion):
    with open(ARCHIVO_DATOS, "r", encoding="utf-8") as f:
        return CatalogoMaquila(json.load(f))


CATALOGO = cargar_catalogo_v5(os.path.getmtime(ARCHIVO_DATOS))


# -------------------------------------------------------------
# GESTIÓN DE PACIENTES Y HIELERA EN MEMORIA DE SESIÓN
# -------------------------------------------------------------
if "pacientes_lista" not in st.session_state:
    st.session_state.pacientes_lista = ["Paciente 1"]

if "paciente_seleccionado" not in st.session_state:
    st.session_state.paciente_seleccionado = "Paciente 1"

if "orden_envio" not in st.session_state:
    st.session_state.orden_envio = {}

if "folio_hielera" not in st.session_state:
    st.session_state.folio_hielera = generar_folio_hielera()

if "omnibus_input" not in st.session_state:
    st.session_state.omnibus_input = ""


def seleccionar_atajo_busqueda(termino):
    st.session_state.omnibus_input = termino


def registrar_nuevo_paciente(nombre_nuevo):
    nom = nombre_nuevo.strip()
    if not nom:
        return

    tiene_estudios_p1 = any(
        info.get("paciente") == "Paciente 1"
        for info in st.session_state.orden_envio.values()
    )

    if (
        st.session_state.pacientes_lista == ["Paciente 1"]
        and not tiene_estudios_p1
        and nom != "Paciente 1"
    ):
        st.session_state.pacientes_lista = [nom]
    elif nom not in st.session_state.pacientes_lista:
        st.session_state.pacientes_lista.append(nom)

    st.session_state.paciente_seleccionado = nom
    st.toast(f"👤 Paciente '{nom}' seleccionado", icon="✅")


def renombrar_paciente(nombre_viejo, nombre_nuevo):
    nuevo = nombre_nuevo.strip()
    if not nuevo or nuevo == nombre_viejo:
        return
    if nuevo in st.session_state.pacientes_lista:
        st.warning(f"Ya existe un paciente llamado '{nuevo}'.")
        return

    idx = st.session_state.pacientes_lista.index(nombre_viejo)
    st.session_state.pacientes_lista[idx] = nuevo

    if st.session_state.paciente_seleccionado == nombre_viejo:
        st.session_state.paciente_seleccionado = nuevo

    nuevos_items = {}
    for uid, info in st.session_state.orden_envio.items():
        if info["paciente"] == nombre_viejo:
            nom_est = info["datos"].get("nombre", "Estudio")
            nuevo_uid = f"{nuevo}::{nom_est}"
            nuevos_items[nuevo_uid] = {
                "datos": info["datos"],
                "cantidad": info["cantidad"],
                "paciente": nuevo,
            }
        else:
            nuevos_items[uid] = info
    st.session_state.orden_envio = nuevos_items
    st.toast(f"✏️ Renombrado a '{nuevo}'", icon="👤")


def eliminar_paciente(nombre_pac):
    if len(st.session_state.pacientes_lista) <= 1:
        st.warning("Debe haber al menos un paciente en la orden.")
        return
    st.session_state.pacientes_lista.remove(nombre_pac)
    st.session_state.orden_envio = {
        uid: info for uid, info in st.session_state.orden_envio.items()
        if info["paciente"] != nombre_pac
    }
    if st.session_state.paciente_seleccionado == nombre_pac:
        st.session_state.paciente_seleccionado = st.session_state.pacientes_lista[0]
    st.toast(f"🗑️ Paciente '{nombre_pac}' eliminado", icon="🧹")


def agregar_estudio_manifiesto(estudio, paciente_asignado=None):
    nombre = estudio.get("nombre", estudio.get("analito", "Estudio"))
    pac = (paciente_asignado or st.session_state.paciente_seleccionado).strip() or "Paciente 1"
    if pac not in st.session_state.pacientes_lista:
        st.session_state.pacientes_lista.append(pac)

    uid = f"{pac}::{nombre}"
    if uid in st.session_state.orden_envio:
        st.session_state.orden_envio[uid]["cantidad"] += 1
        st.toast(f"➕ {nombre} ({pac}) x{st.session_state.orden_envio[uid]['cantidad']}", icon="📦")
    else:
        st.session_state.orden_envio[uid] = {
            "datos": estudio,
            "cantidad": 1,
            "paciente": pac,
        }
        st.toast(f"✅ Añadido a {pac}: {nombre}", icon="📦")


def aplicar_reemplazo_paquete(sugerencia):
    pkg = sugerencia["paquete"]
    pac = sugerencia["paciente"]
    for uid_cov in sugerencia["uids_cubiertos"]:
        if uid_cov in st.session_state.orden_envio:
            del st.session_state.orden_envio[uid_cov]
    agregar_estudio_manifiesto(pkg, paciente_asignado=pac)
    st.toast(f"🎉 Optimizado en {pac} con {pkg.get('nombre')} (-${sugerencia['ahorro']:,.2f})", icon="💰")


def vaciar_todo_callback():
    st.session_state.orden_envio = {}
    st.session_state.pacientes_lista = ["Paciente 1"]
    st.session_state.paciente_seleccionado = "Paciente 1"
    st.session_state.folio_hielera = generar_folio_hielera()


# -------------------------------------------------------------
# MODALES: GUÍA PARA NUEVOS Y FICHA TÉCNICA
# -------------------------------------------------------------
@st.dialog("📦 Guía Rápida para Clientes de Maquila")
def mostrar_guia_envio():
    tab_g_portal, tab_g_muestras = st.tabs(["💻 ¿Cómo usar este Portal?", "🚚 Envío y Embalaje de Muestras"])

    with tab_g_portal:
        st.markdown("<h4 class='titulo-azul'>🚀 Arma tu orden de maquila en 4 pasos:</h4>", unsafe_allow_html=True)
        st.markdown(
            """
            **Paso 1 — Registra a tus pacientes (Barra superior)**
            * Escribe el nombre o iniciales de tu primer paciente en *"Registrar / cambiar a otro paciente"* y presiona **Crear / Usar**.
            * Si mandas muestras de varios pacientes en la misma hielera, agrégalos aquí y usa el desplegable izquierdo para elegir a quién le estás cargando estudios.

            **Paso 2 — Busca y compara ahorro (`🔍 1. Buscar y Cotizar`)**
            * Escribe uno o varios estudios separados por coma (ej. `Glucosa, BH, EGO` o `QS28`).
            * Si pides varios estudios, el sistema te mostrará un **Análisis de Ahorro** comparando cuánto cuestan por separado vs. si te conviene un paquete o perfil integral.
            * También puedes explorar todos los estudios en tabla en la pestaña **`📂 2. Explorar Todo el Catálogo`**.

            **Paso 3 — Revisa tu hielera y los tubos (`📦 Tu Hielera / Orden`)**
            * Verifica los estudios por paciente (puedes cambiar cantidades, renombrar pacientes o mover un estudio de un paciente a otro).
            * Revisa el **Checklist de Tubos** para confirmar cuántos recipientes físicos y de qué color debes mandar.

            **Paso 4 — Descarga tu Hoja de Remisión (PDF) o copia el resumen**
            * Escribe el nombre de tu laboratorio, descarga el **PDF de Remisión** para imprimirlo y meterlo en la hielera (o enviarlo por chat/correo) y asegúrate de revisar los requisitos preanalíticos.
            """
        )

    with tab_g_muestras:
        st.markdown("<h4 class='titulo-azul'>🧪 Reglas de Toma, Rotulado y Transporte:</h4>", unsafe_allow_html=True)
        st.markdown(
            """
            **1. Rotulado Obligatorio de Tubos / Frascos**
            * Cada tubo o frasco debe venir etiquetado de forma legible con: **Nombre o iniciales del paciente**, **fecha de toma** y **estudio(s) solicitado(s)**.

            **2. Preparación y Separación de Muestra**
            * **Suero (Tubo Rojo / Amarillo):** Dejar retraer el coágulo (15–30 min), centrifugar y separar el suero en tubo secundario si el traslado dura más de 2 horas.
            * **Sangre Total EDTA (Tubo Lila):** Invertir suavemente 8–10 veces tras la toma. **No congelar.**
            * **Coagulación (Tubo Azul):** Llenar exactamente hasta la marca de aforo y centrifugar antes de 2 horas.

            **3. Temperatura y Triple Embalaje**
            * Enviar en hielera con gel refrigerante (2–8 °C), evitando que los tubos toquen directamente el hielo para prevenir hemólisis.

            **4. Horarios de Recepción y Corte**
            * **Lunes a Viernes:** 7:00 a.m. a 6:00 p.m. *(Corte para entrega mismo día: 2:00 p.m.)*.
            * **Sábados:** 7:00 a.m. a 2:00 p.m.
            """
        )

@st.dialog("🫆 Ficha Técnica del Estudio")
def mostrar_ficha_tecnica(estudio):
    nombre = estudio.get("nombre", estudio.get("analito", "Estudio"))
    st.markdown(f"<h3 class='titulo-azul'>🧪 {nombre}</h3>", unsafe_allow_html=True)

    col_a, col_b = st.columns(2)
    with col_a:
        st.markdown(f"💰 **Precio Maquila:** `${estudio.get('precio', 0):,.2f} MXN`")
        st.markdown(f"⏳ **Tiempo de Entrega:** `{estudio.get('tiempo_entrega', 'N/A')}`")
    with col_b:
        st.markdown(f"💉 **Muestra / Volumen:** {estudio.get('tipo_muestra', 'No especificada')}")
        recipientes = clasificar_recipientes_muestra(estudio.get("tipo_muestra", ""))
        st.markdown(f"🧫 **Recipiente:** {', '.join(recipientes)}")

    st.divider()
    st.markdown("📜 **Preparación del Paciente / Requisitos:**")
    st.warning(estudio.get("indicaciones", "Sin indicaciones especiales."))

    st.markdown("💡 **Utilidad Clínica:**")
    st.info(estudio.get("definicion", "Sin definición disponible."))

    analitos_raw = estudio.get("analitos_incluidos", [])
    if analitos_raw:
        st.markdown(f"🔬 **Analitos incluidos ({len(analitos_raw)}):**")
        st.write(", ".join(analitos_raw))

    pac_act = st.session_state.paciente_seleccionado
    if st.button(f"➕ Añadir a {pac_act}", key=f"modal_add_{nombre}", use_container_width=True):
        agregar_estudio_manifiesto(estudio, paciente_asignado=pac_act)
        st.rerun()


# -------------------------------------------------------------
# SIDEBAR: LOGÍSTICA, CONTACTO Y GUÍA DE USO
# -------------------------------------------------------------
with st.sidebar:
    ruta_logo = buscar_logo()
    if ruta_logo:
        b64 = logo_en_base64(ruta_logo)
        st.markdown(
            f"""
            <div style="text-align: center; margin-bottom: 12px;">
                <img src="data:image/png;base64,{b64}" style="width: 100%; max-width: 220px; mix-blend-mode: multiply;" />
            </div>
            """,
            unsafe_allow_html=True,
        )

    if st.button("❓ ¿Nuevo en Maquila? Ver Guía", use_container_width=True):
        mostrar_guia_envio()

    st.divider()

    st.subheader("🕒 Horarios de Recepción")
    st.markdown(
        """
        <div class="tarjeta-contacto">
            <b>Lunes a Viernes:</b> 7:00 a.m. – 6:00 p.m.<br/>
            <b>Sábados:</b> 7:00 a.m. – 2:00 p.m.<br/>
            <i>* Corte de proceso mismo día: 2:00 p.m.</i>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.subheader("📞 Centros de Proceso")
    st.markdown(
        """
        <div class="tarjeta-contacto">
            <b>📍 QUERÉTARO</b><br/>
            Hospital San José, Torre 3, Piso 17, Col. El Jacal.<br/>
            <b>Tel:</b> 442 903 5829 / 442 903 5830<br/>
            <b>WhatsApp:</b> 442 553 9123
        </div>
        <div class="tarjeta-contacto">
            <b>📍 CELAYA</b><br/>
            Hospital San José de Celaya, Int. 804, Villas de la Hacienda.<br/>
            <b>Tel:</b> 461 617 5253<br/>
            <b>WhatsApp:</b> 442 825 7499
        </div>
        """,
        unsafe_allow_html=True,
    )


# -------------------------------------------------------------
# ENCABEZADO + BARRA GLOBAL DE PACIENTE ACTIVO
# -------------------------------------------------------------
st.markdown(
    """
    <div class="header-maquila">
        <div style="font-size: 1.4rem; font-weight: 800;">🔬 BIOMEGEN — Portal de Maquila</div>
        <div style="font-size: 0.9rem; opacity: 0.92;">
            Busca estudios, compara ahorro en paquetes y descarga tu Hoja de Remisión en PDF organizada por paciente.
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

with st.container(border=True):
    c_p1, c_p2, c_p3 = st.columns([1.8, 1.8, 1.0])
    with c_p1:
        pac_sel = st.selectbox(
            "👤 Agregando estudios para el paciente:",
            options=st.session_state.pacientes_lista,
            index=st.session_state.pacientes_lista.index(st.session_state.paciente_seleccionado),
            key="selector_paciente_global",
        )
        if pac_sel != st.session_state.paciente_seleccionado:
            st.session_state.paciente_seleccionado = pac_sel
            st.rerun()

    with c_p2:
        nuevo_pac_txt = st.text_input(
            "➕ Registrar / cambiar a otro paciente:",
            placeholder="Ej. María López o PAC-02",
            key="input_nuevo_pac_global",
        )
    with c_p3:
        st.write("")
        st.write("")
        if st.button("Crear / Usar", use_container_width=True):
            if nuevo_pac_txt.strip():
                registrar_nuevo_paciente(nuevo_pac_txt)
                st.rerun()
            else:
                sig_num = len(st.session_state.pacientes_lista) + 1
                registrar_nuevo_paciente(f"Paciente {sig_num}")
                st.rerun()


# -------------------------------------------------------------
# NAVEGACIÓN EN 3 PESTAÑAS CLARAS
# -------------------------------------------------------------
total_estudios_hielera = sum(it["cantidad"] for it in st.session_state.orden_envio.values())
etiqueta_tab_hielera = f"📦 Tu Hielera / Orden ({total_estudios_hielera})" if total_estudios_hielera > 0 else "📦 Tu Hielera / Orden"

tab_buscar, tab_explorar, tab_hielera = st.tabs([
    "🔍 1. Buscar y Cotizar",
    "📂 2. Explorar Todo el Catálogo",
    etiqueta_tab_hielera,
])


def dibujar_tarjeta_estudio(est, etiqueta_match, key_uid):
    nombre = est.get("nombre", "Estudio")
    precio = float(est.get("precio", 0.0))
    muestra = est.get("tipo_muestra", "No especificada")
    entrega = est.get("tiempo_entrega", "N/A")
    indicaciones = est.get("indicaciones", "Sin indicaciones.")
    analitos = est.get("analitos_incluidos", [])
    tipo_reg = est.get("_tipo_registro", "Estudio")

    with st.container():
        st.markdown(
            f"""
            <div class="card-estudio">
                <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; margin-bottom:4px;">
                    <span style="font-size:1.03rem; font-weight:800; color:#0f172a;">{nombre}</span>
                    <span style="font-size:0.76rem; color:#475569; background:#f1f5f9; padding:2px 8px; border-radius:4px;">
                        {tipo_reg} • {etiqueta_match}
                    </span>
                </div>
                <div style="margin-bottom:5px;">
                    <span class="badge-tubo">💉 {muestra}</span>
                    <span class="badge-entrega">⏳ {entrega}</span>
                    <span class="badge-precio">💰 ${precio:,.2f} MXN</span>
                </div>
                <div style="font-size:0.84rem; color:#334155;">
                    <b>📜 Requisitos:</b> {indicaciones}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if analitos:
            with st.expander(f"🔬 Ver qué incluye ({len(analitos)} analitos)"):
                st.write(", ".join(analitos))

        pac_dest = st.session_state.paciente_seleccionado
        c_btn1, c_btn2, _ = st.columns([1.4, 1.0, 2.2])
        with c_btn1:
            if st.button(f"➕ Añadir a {pac_dest}", key=f"add_{key_uid}", use_container_width=True):
                agregar_estudio_manifiesto(est, paciente_asignado=pac_dest)
                st.rerun()
        with c_btn2:
            if st.button("📄 Ver detalles", key=f"det_{key_uid}", type="secondary", use_container_width=True):
                mostrar_ficha_tecnica(est)


# =============================================================
# PESTAÑA 1: BUSCAR Y COTIZAR
# =============================================================
with tab_buscar:
    query_raw = st.text_area(
        "🔎 Escribe o pega los estudios que necesitas (separados por comas o uno por línea):",
        placeholder="Ej. Glucosa, Urea, Creatinina, Biometría hemática...",
        height=75,
        key="omnibus_input",
    )

    if not query_raw.strip():
        st.markdown("**⚡ Búsquedas rápidas frecuentes:**")
        q_cols = st.columns(5)
        atajos = [
            ("🧪 Químicas (QS)", "Química sanguínea"),
            ("🩺 Check-ups", "Check-up"),
            ("🦋 Perfil Tiroideo", "Perfil Tiroideo"),
            ("🤰 Prenatal / Preop", "Perfil Pre"),
            ("🚫 Antidoping", "Anti-doping"),
        ]
        for col_q, (label_q, term_q) in zip(q_cols, atajos):
            with col_q:
                st.button(
                    label_q,
                    key=f"atajo_{term_q}",
                    on_click=seleccionar_atajo_busqueda,
                    args=(term_q,),
                    type="secondary",
                    use_container_width=True,
                )

        st.info(
            "💡 **Tip:** Si escribes varios estudios separados por coma (ej. *Glucosa, Colesterol, Triglicéridos*), "
            "el sistema los comparará automáticamente para decirte si te sale más barato pedirlos sueltos o en paquete."
        )
    else:
        terminos_buscados = separar_terminos_multiformato(query_raw)

        if len(terminos_buscados) >= 2:
            analisis = CATALOGO.analizar_terminos_busqueda(terminos_buscados)
            if analisis:
                c_sep = analisis["costo_separado"]
                c_com = analisis["costo_combo"]
                ahorro = analisis["ahorro_combo"]
                mejor_combo = analisis["mejor_combo"]
                pkg_combo = mejor_combo["paquete_principal"]
                pac_dest = st.session_state.paciente_seleccionado

                with st.container(border=True):
                    st.markdown(f"<h4 class='titulo-azul'>📊 Análisis de Ahorro (para {pac_dest})</h4>", unsafe_allow_html=True)

                    col_opt1, col_opt2 = st.columns(2)

                    with col_opt1:
                        gana_sep = ahorro <= 0
                        borde_1 = "#16a34a" if gana_sep else "#cbd5e1"
                        fondo_1 = "#f0fdf4" if gana_sep else "#ffffff"
                        badge_1 = " ✅ <b>MÁS ECONÓMICO</b>" if gana_sep else ""
                        lista_html_1 = "".join([f"<li>{it['detalle'].replace('$', '&#36;')}</li>" for it in analisis["items_separados"]])

                        st.markdown(
                            f"""
                            <div style="border: 1.5px solid {borde_1}; background-color: {fondo_1}; border-radius: 10px; padding: 12px; height: 100%;">
                                <div style="font-weight: 700; color: #0f172a; font-size: 0.94rem;">
                                    🧪 Estudios por Separado{badge_1}
                                </div>
                                <div style="font-size: 1.3rem; font-weight: 800; color: #094A73; margin: 4px 0 8px 0;">
                                    &#36;{c_sep:,.2f} MXN
                                </div>
                                <ul style="margin: 0; padding-left: 18px; font-size: 0.85rem; color: #334155;">
                                    {lista_html_1}
                                </ul>
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )
                        st.write("")
                        if st.button(f"➕ Añadir por separado a {pac_dest}", key="btn_add_analisis_sep", type="secondary" if not gana_sep else "primary", use_container_width=True):
                            for it in analisis["items_separados"]:
                                agregar_estudio_manifiesto(it["estudio"], paciente_asignado=pac_dest)
                            st.rerun()

                    with col_opt2:
                        gana_combo = ahorro > 0
                        borde_2 = "#16a34a" if gana_combo else "#cbd5e1"
                        fondo_2 = "#f0fdf4" if gana_combo else "#ffffff"
                        badge_2 = f" ✅ <b>AHORRAS &#36;{ahorro:,.2f}</b>" if gana_combo else ""
                        lista_html_2 = "".join([f"<li>{it['detalle'].replace('$', '&#36;')}</li>" for it in mejor_combo["items_combo"]])

                        st.markdown(
                            f"""
                            <div style="border: 1.5px solid {borde_2}; background-color: {fondo_2}; border-radius: 10px; padding: 12px; height: 100%;">
                                <div style="font-weight: 700; color: #0f172a; font-size: 0.94rem;">
                                    🌟 Paquete / Combo Sugerido{badge_2}
                                </div>
                                <div style="font-size: 1.3rem; font-weight: 800; color: #094A73; margin: 4px 0 8px 0;">
                                    &#36;{c_com:,.2f} MXN
                                </div>
                                <ul style="margin: 0; padding-left: 18px; font-size: 0.85rem; color: #334155;">
                                    {lista_html_2}
                                </ul>
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )
                        st.write("")
                        if st.button(f"➕ Añadir {pkg_combo.get('nombre')} a {pac_dest}", key="btn_add_analisis_combo", type="primary" if gana_combo else "secondary", use_container_width=True):
                            for it in mejor_combo["items_combo"]:
                                agregar_estudio_manifiesto(it["estudio"], paciente_asignado=pac_dest)
                            st.rerun()

                    if gana_combo:
                        st.success(
                            f"🏆 **Recomendación:** Te conviene pedir el paquete **{pkg_combo.get('nombre')}** "
                            f"(cubre {len(mejor_combo['cubiertos'])} de {len(terminos_buscados)} estudios buscados) y ahorras **${ahorro:,.2f} MXN**."
                        )
                    else:
                        st.info(
                            f"💡 **Recomendación:** Te sale más económico pedir los estudios por separado (**${c_sep:,.2f} MXN**)."
                        )

        for idx_t, termino in enumerate(terminos_buscados):
            hallados = CATALOGO.buscar_omnibus(termino)
            st.markdown(f"#### 🧪 Resultados para: `{termino}` ({len(hallados)})")

            if hallados:
                top_res = hallados[:5]
                resto_res = hallados[5:]

                for idx_r, (_, _, est_obj, tag) in enumerate(top_res):
                    dibujar_tarjeta_estudio(est_obj, tag, f"t{idx_t}_top{idx_r}_{est_obj.get('nombre')}")

                if resto_res:
                    with st.expander(f"✨ Ver {len(resto_res)} opciones más para '{termino}'..."):
                        for idx_r, (_, _, est_obj, tag) in enumerate(resto_res):
                            dibujar_tarjeta_estudio(est_obj, tag, f"t{idx_t}_rest{idx_r}_{est_obj.get('nombre')}")
            else:
                st.warning(f"No se encontraron estudios para **{termino}**.")


# =============================================================
# PESTAÑA 2: EXPLORAR TODO EL CATÁLOGO
# =============================================================
with tab_explorar:
    st.markdown("<h3 class='titulo-azul'>📂 Directorio Completo de Maquila</h3>", unsafe_allow_html=True)
    st.write("Filtra por área, tubo o tiempo de entrega para explorar todos los estudios disponibles.")

    areas_cat = sorted(list({est.get("_categoria", "General") for est in CATALOGO.items_unificados}))
    f1, f2, f3, f4 = st.columns([1.4, 1.2, 1.2, 1.5])
    with f1:
        f_area = st.selectbox("📂 Área:", ["Todas las áreas"] + areas_cat, key="dir_area")
    with f2:
        f_entrega = st.selectbox("⏳ Entrega:", ["Cualquier tiempo", "⚡ Mismo día", "📅 1 Día Hábil"], key="dir_ent")
    with f3:
        f_tubo = st.selectbox("💉 Muestra:", ["Cualquier muestra", "Suero", "EDTA", "Orina", "Heces", "Citrato"], key="dir_tubo")
    with f4:
        f_txt = st.text_input("🔍 Filtrar por palabra:", placeholder="Ej. Hormona, Cultivo...", key="dir_txt")

    filtrados = []
    for est in CATALOGO.items_unificados:
        if f_area != "Todas las áreas" and est.get("_categoria") != f_area:
            continue
        ent_n = normalizar(est.get("tiempo_entrega", ""))
        if f_entrega == "⚡ Mismo día" and "mismo dia" not in ent_n:
            continue
        if f_entrega == "📅 1 Día Hábil" and "1 d h" not in ent_n and "1 dh" not in ent_n:
            continue
        m_n = normalizar(est.get("tipo_muestra", ""))
        if f_tubo == "Suero" and "suero" not in m_n:
            continue
        if f_tubo == "EDTA" and "edta" not in m_n and "sangre total" not in m_n:
            continue
        if f_tubo == "Orina" and "orina" not in m_n:
            continue
        if f_tubo == "Heces" and "heces" not in m_n:
            continue
        if f_tubo == "Citrato" and "citrat" not in m_n:
            continue
        if f_txt.strip() and normalizar(f_txt) not in normalizar(est.get("nombre", "")):
            continue
        filtrados.append(est)

    filtrados.sort(key=lambda x: x.get("nombre", ""))
    st.caption(f"Mostrando **{len(filtrados)}** estudios.")

    tabla_vista = [
        {
            "Estudio / Perfil": e.get("nombre", ""),
            "Área": e.get("_categoria", ""),
            "Muestra / Volumen": e.get("tipo_muestra", ""),
            "Entrega": e.get("tiempo_entrega", ""),
            "Precio Maquila": f"${float(e.get('precio', 0.0)):,.2f}",
        }
        for e in filtrados
    ]
    st.dataframe(tabla_vista, use_container_width=True, hide_index=True)

    if filtrados:
        st.divider()
        st.markdown(f"**⚡ Acción rápida (se añadirá a: `{st.session_state.paciente_seleccionado}`):**")
        c_sel, c_b1, c_b2 = st.columns([2.5, 1.1, 1.0])
        with c_sel:
            est_elegido_nom = st.selectbox(
                "Selecciona un estudio de la tabla:",
                options=[e.get("nombre", "") for e in filtrados],
                key="dir_sel_estudio",
                label_visibility="collapsed",
            )
        est_elegido_obj = next((e for e in filtrados if e.get("nombre") == est_elegido_nom), None)
        with c_b1:
            if est_elegido_obj and st.button(f"➕ Añadir a {st.session_state.paciente_seleccionado}", key="dir_add_btn", use_container_width=True):
                agregar_estudio_manifiesto(est_elegido_obj)
                st.rerun()
        with c_b2:
            if est_elegido_obj and st.button("📄 Ver detalles", key="dir_det_btn", type="secondary", use_container_width=True):
                mostrar_ficha_tecnica(est_elegido_obj)


# =============================================================
# PESTAÑA 3: TU HIELERA / ORDEN DE ENVÍO (PDF + TEXTO COPIABLE)
# =============================================================
with tab_hielera:
    col_h_izq, col_h_der = st.columns([1.4, 1.1], gap="large")

    # ---------------------------------------------------------
    # COLUMNA IZQUIERDA DE HIELERA: GESTOR DE PACIENTES Y ESTUDIOS
    # ---------------------------------------------------------
    with col_h_izq:
        st.markdown(f"<h3 class='titulo-azul'>📦 Contenido de Hielera — Folio: {st.session_state.folio_hielera}</h3>", unsafe_allow_html=True)

        with st.expander("👥 Administrar / Renombrar Pacientes de esta Hielera", expanded=(len(st.session_state.orden_envio) == 0)):
            st.caption("Aquí puedes cambiar el nombre/iniciales de tus pacientes en cualquier momento o agregar nuevos:")
            for idx_p, pac_nom in enumerate(list(st.session_state.pacientes_lista)):
                cp1, cp2, cp3 = st.columns([2.2, 0.9, 0.5])
                with cp1:
                    nuevo_nombre_p = st.text_input(
                        f"Paciente {idx_p + 1}",
                        value=pac_nom,
                        key=f"edit_pac_{idx_p}_{pac_nom}",
                        label_visibility="collapsed",
                    )
                with cp2:
                    if st.button("Guardar", key=f"save_pac_{idx_p}_{pac_nom}", type="secondary", use_container_width=True):
                        renombrar_paciente(pac_nom, nuevo_nombre_p)
                        st.rerun()
                with cp3:
                    if len(st.session_state.pacientes_lista) > 1:
                        if st.button("🗑️", key=f"del_pac_{idx_p}_{pac_nom}", type="secondary", use_container_width=True):
                            eliminar_paciente(pac_nom)
                            st.rerun()

            cn1, cn2 = st.columns([2.5, 1.1])
            with cn1:
                add_pac_hielera = st.text_input(
                    "Nuevo paciente:",
                    placeholder="Escribe nombre o iniciales para agregar otro paciente...",
                    key="input_add_pac_hielera",
                    label_visibility="collapsed",
                )
            with cn2:
                if st.button("➕ Agregar Paciente", key="btn_add_pac_hielera", use_container_width=True):
                    if add_pac_hielera.strip():
                        registrar_nuevo_paciente(add_pac_hielera)
                    else:
                        registrar_nuevo_paciente(f"Paciente {len(st.session_state.pacientes_lista) + 1}")
                    st.rerun()

        if not st.session_state.orden_envio:
            st.info("Tu hielera aún está vacía. Ve a la pestaña **🔍 1. Buscar y Cotizar** o **📂 2. Explorar Todo el Catálogo** para agregar estudios.")
        else:
            sugerencia = CATALOGO.detectar_ahorro_por_paciente(st.session_state.orden_envio)
            if sugerencia:
                pkg_sug = sugerencia["paquete"]
                pac_sug = sugerencia["paciente"]
                st.success(
                    f"💡 **Oportunidad de ahorro en {pac_sug}:** *{', '.join(sugerencia['nombres_cubiertos'])}* entran en **{pkg_sug.get('nombre')}** (${float(pkg_sug.get('precio', 0)):,.2f}). "
                    f"Ahorras **${sugerencia['ahorro']:,.2f} MXN**."
                )
                if st.button(
                    f"🔄 Cambiar en {pac_sug} por {pkg_sug.get('nombre')} (-${sugerencia['ahorro']:,.2f})",
                    key="btn_optimizar_manifiesto",
                    use_container_width=True,
                ):
                    aplicar_reemplazo_paquete(sugerencia)
                    st.rerun()

            estudios_por_paciente = {}
            for uid, info in list(st.session_state.orden_envio.items()):
                pac = info.get("paciente", "Paciente 1")
                estudios_por_paciente.setdefault(pac, []).append((uid, info))

            for pac, lista_pac in estudios_por_paciente.items():
                st.markdown(f"<div class='paciente-card-header'>👤 {pac}</div>", unsafe_allow_html=True)

                for uid, info in lista_pac:
                    est = info["datos"]
                    nom = est.get("nombre", "Estudio")
                    cant = info["cantidad"]
                    precio = float(est.get("precio", 0.0))
                    sub = precio * cant

                    with st.container(border=True):
                        c_info, c_mover, c_qty, c_del = st.columns([2.2, 1.3, 0.9, 0.45])
                        with c_info:
                            st.markdown(f"**{nom}**")
                            st.caption(f"💉 {est.get('tipo_muestra', 'N/A')} | ⏳ {est.get('tiempo_entrega', 'N/A')} | **${sub:,.2f}**")
                        with c_mover:
                            pac_destino = st.selectbox(
                                "Paciente:",
                                options=st.session_state.pacientes_lista,
                                index=st.session_state.pacientes_lista.index(pac),
                                key=f"move_{uid}",
                                label_visibility="collapsed",
                            )
                            if pac_destino != pac:
                                del st.session_state.orden_envio[uid]
                                agregar_estudio_manifiesto(est, paciente_asignado=pac_destino)
                                st.rerun()
                        with c_qty:
                            nueva_cant = st.number_input(
                                "Cant",
                                min_value=1,
                                max_value=50,
                                value=int(cant),
                                step=1,
                                key=f"qty_inp_{uid}",
                                label_visibility="collapsed",
                            )
                            if nueva_cant != cant:
                                st.session_state.orden_envio[uid]["cantidad"] = nueva_cant
                                st.rerun()
                        with c_del:
                            if st.button("✕", key=f"m_del_{uid}", type="secondary"):
                                del st.session_state.orden_envio[uid]
                                st.rerun()

    # ---------------------------------------------------------
    # COLUMNA DERECHA DE HIELERA: TUBOS, PDF Y TEXTO COPIABLE
    # ---------------------------------------------------------
    with col_h_der:
        st.markdown("<h3 class='titulo-azul'>🧫 Resumen de Tubos y Remisión</h3>", unsafe_allow_html=True)

        if st.session_state.orden_envio:
            estudios_activos = [info["datos"] for info in st.session_state.orden_envio.values()]
            tiempo_max_orden = calcular_tiempo_maximo_orden(estudios_activos)

            total_maquila = 0.0
            grupos_por_tubo = {}
            estudios_por_paciente = {}

            for uid, info in st.session_state.orden_envio.items():
                pac = info.get("paciente", "Paciente 1")
                estudios_por_paciente.setdefault(pac, []).append((uid, info))
                est = info["datos"]
                cant = info["cantidad"]
                total_maquila += float(est.get("precio", 0.0)) * cant

                recipientes = clasificar_recipientes_muestra(est.get("tipo_muestra", ""))
                for rec in recipientes:
                    grupos_por_tubo.setdefault(rec, []).append(f"[{pac}] {est.get('nombre')} ({est.get('tipo_muestra', '')})")

            st.info(f"⏳ **Tiempo máximo de entrega de esta orden:** `{tiempo_max_orden}`")

            alertas_criticas = detectar_alertas_estabilidad(estudios_activos)
            if alertas_criticas:
                st.markdown("**⚠️ Cuidados especiales de muestra:**")
                for al in alertas_criticas:
                    st.warning(al)

            st.markdown("**Checklist de Tubos / Recipientes a Enviar:**")
            for tubo, lista_est in grupos_por_tubo.items():
                estudios_unicos_tubo = sorted(list(set(lista_est)))
                items_li = "".join([f"<li style='font-size:0.82rem;'>{e}</li>" for e in estudios_unicos_tubo])
                st.markdown(
                    f"""
                    <div class="grupo-tubo-box">
                        <div style="font-weight:700; color:#094A73; font-size:0.88rem;">{tubo}</div>
                        <ul style="margin:3px 0 0 0; padding-left:16px; color:#334155;">{items_li}</ul>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

            st.divider()

            lab_remitente = st.text_input(
                "🏥 Nombre de tu Laboratorio / Clínica (opcional):",
                placeholder="Ej. Lab Análisis Clínicos San Martín",
                key="lab_remitente_input",
            )

            st.markdown(f"### 💵 Total Maquila: **${total_maquila:,.2f} MXN**")

            ahora = datetime.now()
            fecha_impresion = ahora.strftime("%d/%m/%Y %H:%M")

            # Generar PDF de Hoja de Remisión / Cotización
            pdf_remision_bytes = generar_pdf_remision_maquila(
                st.session_state.orden_envio,
                st.session_state.folio_hielera,
                lab_remitente,
                grupos_por_tubo,
                tiempo_max_orden,
                fecha_impresion,
            )

            col_pdf, col_clr = st.columns([2.2, 1])
            with col_pdf:
                st.download_button(
                    label="📄 Descargar Hoja de Remisión (PDF)",
                    data=pdf_remision_bytes,
                    file_name=f"Remision_{st.session_state.folio_hielera}_{ahora.strftime('%Y%m%d')}.pdf",
                    mime="application/pdf",
                    type="primary",
                    use_container_width=True,
                )
            with col_clr:
                st.button(
                    "🧹 Vaciar",
                    on_click=vaciar_todo_callback,
                    type="secondary",
                    use_container_width=True,
                )

            # Texto listo para copiar y pegar manualmente
            encabezado_txt = [
                "*ORDEN DE MAQUILA — BIOMEGEN*",
                f"*Folio Hielera:* {st.session_state.folio_hielera}",
            ]
            if lab_remitente.strip():
                encabezado_txt.append(f"*Laboratorio:* {lab_remitente.strip()}")
            encabezado_txt.append(f"*Fecha:* {fecha_impresion}\n")

            cuerpo_txt = ["*Detalle por Paciente:*"]
            for pac, lista_pac in estudios_por_paciente.items():
                cuerpo_txt.append(f"\n👤 *{pac}:*")
                for _, info in lista_pac:
                    nom = info["datos"].get("nombre", "Estudio")
                    cant = info["cantidad"]
                    sub = float(info["datos"].get("precio", 0.0)) * cant
                    c_txt = f" (x{cant})" if cant > 1 else ""
                    cuerpo_txt.append(f"  • {nom}{c_txt} — ${sub:,.2f}")

            tubos_txt = ["\n*Resumen de Tubos en Hielera:*"] + [f"• {t}" for t in grupos_por_tubo.keys()]
            pie_txt = [
                f"\n*Entrega máxima estimada:* {tiempo_max_orden}",
                f"*Total Maquila:* ${total_maquila:,.2f} MXN",
            ]

            texto_final_orden = "\n".join(encabezado_txt + cuerpo_txt + tubos_txt + pie_txt)

            with st.expander("📋 Copiar texto de la orden (para pegar en chat o correo)"):
                st.code(texto_final_orden, language="text")