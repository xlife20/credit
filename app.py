import streamlit as st

st.title("Prima mea aplicație Streamlit!")
st.write("Salut! Aplicația rulează direct din GitHub.")

nume = st.text_input("Cum te numești?")
if nume:
    st.success(f"Bine ai venit, {nume}!")
