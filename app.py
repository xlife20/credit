import streamlit as st
import pandas as pd
import requests
import base64
import io

st.set_page_config(page_title="Scadențar Complet Calculat", layout="wide")
st.title("📋 Scadențar Complet Calculat")

SOLD_INITIAL_CREDIT = 28000.00
DOBANDA_ANUALA = 0.075
COMISION_ANTICIPAT = 0.01
CSV_PATH = "date_rambursare.csv"

# Date implicite (dacă nu există încă fișier salvat pe GitHub)
def get_default_df():
    date_scadenta = ["29.01.2026"] + [
        d.strftime("%d.%m.%Y") for d in pd.date_range(start="2026-03-01", end="2032-01-01", freq="MS")
    ]
    rate_initiale = [17.26] + [484.12] * 10 + [0.0] * (len(date_scadenta) - 11)
    anticipate_initiale = [0.0] * 9 + [657.29] + [0.0] * (len(date_scadenta) - 10)
    return pd.DataFrame({
        "Dată Scadență": date_scadenta,
        "Rată Lunară Plătită": rate_initiale,
        "Plată Anticipată": anticipate_initiale,
    })

# Citire date din GitHub
def load_from_github():
    try:
        token = st.secrets["GITHUB_TOKEN"]
        repo = st.secrets["GITHUB_REPO"]
        url = f"https://github.com{repo}/contents/{CSV_PATH}"
        headers = {"Authorization": f"token {token}"}
        r = requests.get(url, headers=headers)
        if r.status_code == 200:
            content = base64.b64decode(r.json()["content"]).decode("utf-8")
            df = pd.read_csv(io.StringIO(content))
            df.columns = [c.replace(" (Manual)", "") for c in df.columns]
            df = df[df["Dată Scadență"] != "TOTAL"].reset_index(drop=True)
            return df
    except Exception:
        pass
    return get_default_df()

# Salvare date în GitHub
def save_to_github(df):
    token = st.secrets["GITHUB_TOKEN"]
    repo = st.secrets["GITHUB_REPO"]
    url = f"https://github.com{repo}/contents/{CSV_PATH}"
    headers = {"Authorization": f"token {token}"}

    r = requests.get(url, headers=headers)
    sha = r.json().get("sha") if r.status_code == 200 else None

    df_to_save = df[["Dată Scadență", "Rată Lunară Plătită", "Plată Anticipată"]]
    csv_content = df_to_save.to_csv(index=False)
    encoded_content = base64.b64encode(csv_content.encode("utf-8")).decode("utf-8")

    data = {
        "message": "Actualizare scadențar din Streamlit",
        "content": encoded_content,
    }
    if sha:
        data["sha"] = sha

    put_r = requests.put(url, headers=headers, json=data)
    return put_r.status_code in [200, 201]

# Funcție de calcul pentru întregul scadențar + rândul TOTAL
def calculeaza_scadentar(df_baza):
    rezultate = []
    sold_curent = SOLD_INITIAL_CREDIT

    for idx, row in df_baza.iterrows():
        data_scad = row["Dată Scadență"]
        rata = float(row["Rată Lunară Plătită"]) if pd.notnull(row["Rată Lunară Plătită"]) else 0.0
        anticipata = float(row["Plată Anticipată"]) if pd.notnull(row["Plată Anticipată"]) else 0.0

        if idx == 0:
            dobanda = 17.26 if sold_curent > 0 else 0.0
        else:
            dobanda = round(sold_curent * (DOBANDA_ANUALA / 12), 2) if sold_curent > 0 else 0.0

        if rata > 0 and sold_curent > 0:
            capital = round(max(0.0, rata - dobanda), 2)
            if capital > sold_curent:
                capital = sold_curent
        else:
            capital = 0.0

        if anticipata > 0 and (sold_curent - capital) > 0:
            if anticipata > (sold_curent - capital):
                anticipata = round(sold_curent - capital, 2)
            comision = round(anticipata * COMISION_ANTICIPAT, 2)
        else:
            anticipata = 0.0
            comision = 0.0

        sold_ramas = round(max(0.0, sold_curent - capital - anticipata), 2)

        rezultate.append({
            "Dată Scadență": data_scad,
            "Sold Inițial": sold_curent,
            "Rată Lunară Plătită": rata,
            "Dobândă Lunară (7.5%)": dobanda,
            "Capital Rambursat": capital,
            "Plată Anticipată": anticipata,
            "Comision 1%": comision,
            "Sold Rămas": sold_ramas
        })
        sold_curent = sold_ramas

    df_res = pd.DataFrame(rezultate)

    # Adăugare rând TOTAL la final
    total_row = pd.DataFrame([{
        "Dată Scadență": "TOTAL",
        "Sold Inițial": None,
        "Rată Lunară Plătită": round(df_res["Rată Lunară Plătită"].sum(), 2),
        "Dobândă Lunară (7.5%)": round(df_res["Dobândă Lunară (7.5%)"].sum(), 2),
        "Capital Rambursat": round(df_res["Capital Rambursat"].sum(), 2),
        "Plată Anticipată": round(df_res["Plată Anticipată"].sum(), 2),
        "Comision 1%": round(df_res["Comision 1%"].sum(), 2),
        "Sold Rămas": None
    }])

    return pd.concat([df_res, total_row], ignore_index=True)

# Inițializare date
if "df_baza" not in st.session_state:
    st.session_state.df_baza = load_from_github()

df_calculat = calculeaza_scadentar(st.session_state.df_baza)

# Tabelul principal editabil cu rândul TOTAL inclus
edited_df = st.data_editor(
    df_calculat,
    column_config={
        "Dată Scadență": st.column_config.TextColumn(disabled=True),
        "Sold Inițial": st.column_config.NumberColumn(format="%.2f EUR", disabled=True),
        "Rată Lunară Plătită": st.column_config.NumberColumn(format="%.2f EUR", min_value=0.0, step=10.0),
        "Dobândă Lunară (7.5%)": st.column_config.NumberColumn(format="%.2f EUR", disabled=True),
        "Capital Rambursat": st.column_config.NumberColumn(format="%.2f EUR", disabled=True),
        "Plată Anticipată": st.column_config.NumberColumn(format="%.2f EUR", min_value=0.0, step=50.0),
        "Comision 1%": st.column_config.NumberColumn(format="%.2f EUR", disabled=True),
        "Sold Rămas": st.column_config.NumberColumn(format="%.2f EUR", disabled=True),
    },
    use_container_width=True,
    height=750,
    hide_index=True,
    key="scadentar_principal"
)

# Extragem doar rândurile lunare (fără rândul TOTAL) pentru verificare și recalculare
edited_lunare = edited_df.iloc[:-1].reset_index(drop=True)
calculat_lunare = df_calculat.iloc[:-1].reset_index(drop=True)

if not edited_lunare[["Rată Lunară Plătită", "Plată Anticipată"]].equals(
    calculat_lunare[["Rată Lunară Plătită", "Plată Anticipată"]]
):
    st.session_state.df_baza["Rată Lunară Plătită"] = edited_lunare["Rată Lunară Plătită"]
    st.session_state.df_baza["Plată Anticipată"] = edited_lunare["Plată Anticipată"]
    st.rerun()

# Butonul de salvare permanentă sub tabel
if st.button("💾 Salvează Permanent pe GitHub", type="primary"):
    if save_to_github(st.session_state.df_baza):
        st.success("✅ Modificările au fost salvate permanent!")
    else:
        st.error("❌ Eroare la salvare. Verifică GITHUB_TOKEN și GITHUB_REPO în Streamlit Secrets.")
