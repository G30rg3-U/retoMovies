import json
from pathlib import Path

import streamlit as st
import pandas as pd
from google.cloud import firestore
from google.oauth2 import service_account


def get_firestore_client():
    try:
        if "firebase" in st.secrets:
            credentials_info = st.secrets["firebase"]
        elif "textkeys" in st.secrets:
            credentials_info = json.loads(st.secrets["textkeys"])
        else:
            local_key = Path("keys.json")
            if local_key.exists():
                return firestore.Client.from_service_account_json(str(local_key))

            st.error(
                "No se encontraron credenciales de Firebase. "
                "Agrega `st.secrets['firebase']` en Streamlit Cloud o crea `keys.json` localmente para desarrollo."
            )
            st.stop()

        creds = service_account.Credentials.from_service_account_info(credentials_info)
        project_id = credentials_info.get("project_id")
        return firestore.Client(credentials=creds, project=project_id)
    except Exception as e:
        st.error(f"Error al conectar con Firestore: {e}")
        st.stop()


# Iniciar conexión a Firestore
db = get_firestore_client()

st.header("Netflix App")

# Crear variables de sesion para recordar el filtro que tiene activo el usuario
if 'tipo_filtro' not in st.session_state:
    st.session_state.tipo_filtro = 'todos'  # Opciones: 'todos', 'titulo', 'director'
if 'valor_filtro' not in st.session_state:
    st.session_state.valor_filtro = ''

# Cargar el dataframe completo en cada actualización
movies_ref = list(db.collection('movies').stream())
if movies_ref:
    movies_dict = list(map(lambda x: x.to_dict(), movies_ref))
    df_global = pd.DataFrame(movies_dict)
else:
    df_global = pd.DataFrame(columns=["name", "genre", "director", "company"])

agree = st.sidebar.checkbox("¿Mostrar todos los filmes?")
if agree:
    st.session_state.tipo_filtro = 'todos'
    st.session_state.valor_filtro = ''

# Búsqueda por Título 
st.sidebar.markdown("---")
st.sidebar.subheader("Buscador por Título")
nameSearch = st.sidebar.text_input("Título del filme", value="")
btnFiltrar = st.sidebar.button("Buscar filme")

if btnFiltrar:
    if nameSearch:
        st.session_state.tipo_filtro = 'titulo'
        st.session_state.valor_filtro = nameSearch
    else:
        st.sidebar.error("Escribe un título para buscar.")

# Filtro por Director
st.sidebar.markdown("---")
st.sidebar.subheader("Filtro por Director")

if not df_global.empty and 'director' in df_global.columns:
    lista_directores = sorted(df_global['director'].dropna().unique())
else:
    lista_directores = []

director_seleccionado = st.sidebar.selectbox("Selecciona un Director:", options=lista_directores)
btnFiltrarDirector = st.sidebar.button("Filtrar por Director")

if btnFiltrarDirector:
    if director_seleccionado:
        st.session_state.tipo_filtro = 'director'
        st.session_state.valor_filtro = director_seleccionado

# Registro de filmes
st.sidebar.markdown("---")
st.sidebar.subheader("Nuevo filme")

with st.sidebar.form(key="form_nuevo_filme", clear_on_submit=True):
    name = st.text_input("Nombre del filme")
    genre = st.text_input("Género")
    director = st.text_input("Director")
    company = st.text_input("Compañía")
    issubmit = st.form_submit_button("Crear nuevo registro")

if issubmit:
    if name and genre and director and company:
        db.collection("movies").document(name).set({
            "name": name,
            "genre": genre,
            "director": director,
            "company": company
        })
        st.sidebar.success(f"¡{name} guardado con éxito!")
        # Al añadir un filme, reseteamos la vista para ver todo el catálogo actualizado con el nuevo film
        st.session_state.tipo_filtro = 'todos'
        st.session_state.valor_filtro = ''
        st.rerun()
    else:
        st.sidebar.error("Todos los campos son obligatorios.")

# Libro de Visitas
st.sidebar.markdown("---")
st.sidebar.subheader("Libro de visitas")

with st.sidebar.form(key="form_visitas", clear_on_submit=True):
    email = st.text_input("Email:")
    comment = st.text_input("Comentario:")
    submitVisit = st.form_submit_button("Registrar Visita")

if submitVisit:
    if email and comment:
        db.collection("visitas").add({
            "email": email,
            "comment": comment,
            "fecha": firestore.SERVER_TIMESTAMP
        })
        st.sidebar.success("Visita registrada con éxito.")
        st.rerun()
    else:
        st.sidebar.error("Por favor completa todos los campos.")


st.title("Todos los filmes")

# Evaluamos qué filtro guardó el usuario en el Session State y preparamos los datos
if st.session_state.tipo_filtro == 'titulo':
    df_mostrar = df_global[
        df_global['name'].str.contains(st.session_state.valor_filtro, case=False, na=False)
    ]
    st.subheader(f"🔍 Resultados de búsqueda para: '{st.session_state.valor_filtro}'")

elif st.session_state.tipo_filtro == 'director':
    df_mostrar = df_global[df_global['director'] == st.session_state.valor_filtro]
    total_filmes = len(df_mostrar)
    st.subheader(f" Filmes dirigidos por: {st.session_state.valor_filtro}")
    st.info(f"Total de filmes encontrados: {total_filmes}")

else:
    df_mostrar = df_global
    st.subheader(" Catálogo Completo de Filmes")

# Renderizamos la tabla única de películas (siempre se mantendrá actualizada)
st.dataframe(df_mostrar, use_container_width=True)

# --- Sección Inferior: Tabla de visitas desde la BD ---
st.markdown("---")
st.subheader(" Registro de Visitas")

visitas_ref = list(db.collection("visitas").stream())
if visitas_ref:
    df_visitas = pd.DataFrame([v.to_dict() for v in visitas_ref])
    if 'fecha' in df_visitas.columns:
        df_visitas = df_visitas.sort_values(by='fecha', ascending=False)
    st.dataframe(df_visitas, use_container_width=True)
else:
    st.info("Aún no hay registros en el libro de visitas.")