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

# Funcție de calcul pentru întregul scadențar + dobânda economisită
def calculeaza_scadentar(df_baza):
    rezultate = []
    sold_curent = SOLD_INITIAL_CREDIT
    dobanda_economisita_total = 0.0

    # Simulăm scadențarul standard (fără plăți anticipate, cu rata de 484.12 EUR) pentru comparație
    sold_standard = SOLD_INITIAL_CREDIT

    for idx, row in df_baza.iterrows():
        data_scad = row["Dată Scadență"]
        rata = float(row["Rată Lunară Plătită"]) if pd.notnull(row["Rată Lunară Plătită"]) else 0.0
        anticipata = float(row["Plată Anticipată"]) if pd.notnull(row["Plată Anticipată"]) else 0.0

        # Calcul real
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

        # Calcul standard paralel (fără anticipate)
        if idx == 0:
            dob_std = 17.26
        else:
            if sold_standard > 0:
                dob_std = round(sold_standard * (DOBANDA_ANUALA / 12), 2)
                cap_std = min(sold_standard, round(484.12 - dob_std, 2))
                sold_standard = round(sold_standard - cap_std, 2)
            else:
                dob_std = 0.0

        # Adunăm economia de dobândă doar pentru lunile în care ai introdus rate sau după închiderea creditului
        if rata > 0 or sold_curent == 0:
            dobanda_economisita_total += max(0.0, dob_std - dobanda)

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

    return pd.DataFrame(rezultate), round(dobanda_economisita_total, 2)

# Inițializare date
if "df_baza" not in st.session_state:
    st.session_state.df_baza = load_from_github()

df_calculat, dobanda_economisita = calculeaza_scadentar(st.session_state.df_baza)

# Calcul totaluri
tot_rata = df_calculat["Rată Lunară Plătită"].sum()
tot_dobanda = df_calculat["Dobândă Lunară (7.5%)"].sum()
tot_capital = df_calculat["Capital Rambursat"].sum()
tot_anticipata = df_calculat["Plată Anticipată"].sum()
tot_comision = df_calculat["Comision 1%"].sum()

# Rândul TOTAL afișat fix deasupra antetului tabelului
cols = st.columns(8)
cols[0].markdown("**TOTAL**")
cols[1].markdown("—")
cols[2].markdown(f"**{tot_rata:,.2f} EUR**")
cols[3].markdown(f"**{tot_dobanda:,.2f} EUR**")
cols[4].markdown(f"**{tot_capital:,.2f} EUR**")
cols[5].markdown(f"**{tot_anticipata:,.2f} EUR**")
cols[6].markdown(f"**{tot_comision:,.2f} EUR**")
cols[7].markdown(f"🟢 **Economisit: {dobanda_economisita:,.2f} EUR**")

# Tabelul principal editabil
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
    height=720,
    hide_index=True,
    key="scadentar_principal"
)

# Recalculare automată imediat ce modifici o celulă în tabel
if not edited_df[["Rată Lunară Plătită", "Plată Anticipată"]].equals(
    df_calculat[["Rată Lunară Plătită", "Plată Anticipată"]]
):
    st.session_state.df_baza["Rată Lunară Plătită"] = edited_df["Rată Lunară Plătită"]
    st.session_state.df_baza["Plată Anticipată"] = edited_df["Plată Anticipată"]
    st.rerun()

# Butonul de salvare permanentă sub tabel
if st.button("💾 Salvează Permanent pe GitHub", type="primary"):
    if save_to_github(st.session_state.df_baza):
        st.success("✅ Modificările au fost salvate permanent!")
    else:
        st.error("❌ Eroare la salvare. Verifică GITHUB_TOKEN și GITHUB_REPO în Streamlit Secrets.")
