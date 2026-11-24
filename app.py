from pathlib import Path
import pandas as pd
import streamlit as st
from upstash_redis import Redis

st.set_page_config(
    page_title="Premios al Peor Trabajo - Chillypills",
    page_icon="🏆",
    layout="wide",
)

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Comic+Neue:wght@400;700&display=swap');

    html, body, .stApp, .stMarkdown, h1, h2, h3, h4, p, label, button, input, select, textarea {
        font-family: "Comic Sans MS", "Comic Sans", "Comic Neue", cursive !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# --- CONEXIÓN A UPSTASH REDIS (desde .streamlit/secrets.toml) ---
redis = Redis(
    url=st.secrets["UPSTASH_REDIS_REST_URL"],
    token=st.secrets["UPSTASH_REDIS_REST_TOKEN"],
)
ADMIN_PASSWORD = st.secrets["ADMIN_PASSWORD"]
TOKENS = st.secrets["tokens"]

EXTENSIONES_IMG = {".png", ".jpg", ".jpeg", ".webp"}
EXTENSIONES_VID = {".mp4", ".mov", ".webm"}
CARPETA_NOMINADOS = Path("nominados")


def cargar_nominados():
    """Lee automáticamente fotos y vídeos de la carpeta nominados/."""
    nominados = {}
    if CARPETA_NOMINADOS.exists():
        for archivo in sorted(CARPETA_NOMINADOS.iterdir()):
            ext = archivo.suffix.lower()
            if ext in EXTENSIONES_IMG or ext in EXTENSIONES_VID:
                nominados[archivo.stem] = {
                    "ruta": str(archivo),
                    "tipo": "video" if ext in EXTENSIONES_VID else "imagen",
                }
    return nominados


def ya_voto(token: str) -> bool:
    return bool(redis.sismember("tokens_usados", token))


def guardar_voto(token: str, primero: str, segundo: str, tercero: str):
    """Guarda el token como usado y suma 3, 2 y 1 puntos de forma anónima."""
    redis.sadd("tokens_usados", token)
    redis.hincrby("puntos", primero, 3)
    redis.hincrby("puntos", segundo, 2)
    redis.hincrby("puntos", tercero, 1)
    redis.hincrby("primeros_puestos", primero, 1)


def obtener_resultados():
    puntos = redis.hgetall("puntos") or {}
    primeros = redis.hgetall("primeros_puestos") or {}
    total_votantes = redis.scard("tokens_usados") or 0

    filas = []
    for nombre, pts in puntos.items():
        filas.append({
            "Nominado": nombre,
            "Puntos": int(pts),
            "Veces 1.º peor": int(primeros.get(nombre, 0)),
        })
    df = pd.DataFrame(filas)
    if not df.empty:
        df = df.sort_values(by=["Puntos", "Veces 1.º peor"], ascending=False)
    return df, total_votantes


# --- PANEL ADMIN EN SIDEBAR ---
with st.sidebar:
    with st.expander("🔒 Zona Admin"):
        pwd = st.text_input("Contraseña", type="password")
        if pwd == ADMIN_PASSWORD:
            df_res, total = obtener_resultados()
            st.metric("Han votado", f"{total} / {len(TOKENS)}")
            if not df_res.empty:
                st.bar_chart(df_res.set_index("Nominado")["Puntos"])
                st.dataframe(df_res, use_container_width=True, hide_index=True)
            else:
                st.info("Todavía no hay votos.")


# --- VALIDACIÓN DEL ENLACE ÚNICO (?token=...) ---
token = st.query_params.get("token", "").strip()

if not token or token not in TOKENS:
    st.error("🚫 Enlace no válido. Usa el enlace personal que te enviaron para votar.")
    st.stop()

datos_votante = TOKENS[token]
email_votante = datos_votante["email"]
nombre_bloqueado = datos_votante.get("bloqueado", "")

if "paso" not in st.session_state:
    st.session_state.paso = "inicio"

if ya_voto(token) and st.session_state.paso != "confirmacion":
    st.warning("👀 Este enlace ya ha sido utilizado. ¡Solo se puede votar una vez!")
    st.stop()


# --- PANTALLA 1: INICIO ---
if st.session_state.paso == "inicio":
    st.title("🏆 Gala del Peor Trabajo de Chillypills")
    st.write(f"Hola **{email_votante}**, tu voto es 100 % secreto.")

    col1, col2 = st.columns(2)
    with col1:
        st.image("assets/diseño gráfico.png", width=470)
    with col2:
        st.image("assets/dibujo paint.png", width=280)

    st.divider()
    if st.button("Entrar a ver los desastres 👉", type="primary", width=280):
        st.session_state.paso = "votacion"
        st.rerun()


# --- PANTALLA 2: VOTACIÓN (GALERÍA ANÓNIMA + PODIO 3-2-1) ---
elif st.session_state.paso == "votacion":
    st.title("🎨 Galería de horrores")
    _, col_img, _ = st.columns([1, 2, 1])
    with col_img:
        st.image("assets/paisaje niño.jpg", width=320)

    nominados = cargar_nominados()

    # Mapeo anónimo: {"Nominado 1": "Ana", "Nominado 2": "Andrés", ...}
    etiquetas_a_reales = {
        f"Nominado {i + 1}": nombre for i, nombre in enumerate(nominados.keys())
    }
    lista_etiquetas = list(etiquetas_a_reales.keys())

    st.divider()
    st.subheader(f"Los {len(nominados)} nominados")

    cols = st.columns(3)
    for i, (etiqueta, nombre_real) in enumerate(etiquetas_a_reales.items()):
        info = nominados[nombre_real]
        with cols[i % 3]:
            st.markdown(f"### {etiqueta}")
            if info["tipo"] == "video":
                st.video(info["ruta"])
            else:
                st.image(info["ruta"], use_container_width=True)

    st.divider()
    st.subheader("🏅 Elige tu podio del horror")

    with st.form("form_podio"):
        c1, c2, c3 = st.columns(3)
        opciones = ["— Selecciona —"] + lista_etiquetas

        with c1:
            st.image("assets/1.png", width=100)
            p1 = st.selectbox("1.º Peor (3 puntos)", opciones)
        with c2:
            st.image("assets/2.png", width=100)
            p2 = st.selectbox("2.º Peor (2 puntos)", opciones)
        with c3:
            st.image("assets/3.png", width=100)
            p3 = st.selectbox("3.º Peor (1 punto)", opciones)

        enviar = st.form_submit_button("Emitir voto definitivo", type="primary", use_container_width=True)

    if enviar:
        elegidos = [p1, p2, p3]
        if "— Selecciona —" in elegidos:
            st.warning("Tienes que rellenar los 3 puestos del podio antes de votar.")
        elif len(set(elegidos)) < 3:
            st.error("¡No vale repetir! Elige a 3 nominados distintos.")
        else:
            # Traducimos "Nominado X" al nombre real para validar y guardar
            real_p1 = etiquetas_a_reales[p1]
            real_p2 = etiquetas_a_reales[p2]
            real_p3 = etiquetas_a_reales[p3]

            if nombre_bloqueado and real_p1 == nombre_bloqueado:
                st.error("¡Quieto parao! No te puedes votar a ti mismo como 1.º peor, deja que te hundan tus compañeros.")
            elif nombre_bloqueado and real_p2 == nombre_bloqueado:
                st.error("¡A ver, figura! Prohibido el autovoto en el 2.º puesto. Aquí se viene a criticar el trabajo ajeno.")
            elif nombre_bloqueado and real_p3 == nombre_bloqueado:
                st.error("¡Menudo pillo! No vale votarse a uno mismo ni para el 3.º, que el premio hay que ganárselo con el odio de los demás.")
            elif ya_voto(token):
                st.warning("Este enlace ya registró un voto.")
            else:
                guardar_voto(token, real_p1, real_p2, real_p3)
                st.session_state.paso = "confirmacion"
                st.rerun()


# --- PANTALLA 3: CONFIRMACIÓN ---
elif st.session_state.paso == "confirmacion":
    st.balloons()
    st.title("✅ ¡Voto registrado!")
    st.success("Gracias por contribuir a la historia negra del diseño en Chillypills.")

    _, col_centro, _ = st.columns([1, 2, 1])
    with col_centro:
        st.image("assets/dibujo calvo.png", width=250)

    st.caption("Ya puedes cerrar esta pestaña. Nos vemos en el recuento.")