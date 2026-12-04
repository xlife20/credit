import streamlit as st
import pandas as pd
import requests
import base64
import io
import math

st.set_page_config(page_title="Scadențar Complet Calculat", layout="wide")
st.title("📋 Scadențar Complet Calculat")

SOLD_INITIAL_CREDIT = 28000.00
DOBANDA_ANUALA = 0.075
COMISION_ANTICIPAT = 0.01
RATA_STANDARD = 484.12
CSV_PATH = "date_rambursare.csv"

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

def calculeaza_scadentar(df_baza):
    rezultate = []
    sold_curent = SOLD_INITIAL_CREDIT

    # 1. Calculăm scenariul inițial (fără nicio plată anticipată)
    sold_std = SOLD_INITIAL_CREDIT
    dobanda_totala_initiala = 17.26
    luni_initiale_exact = 1.0
    for _ in range(71):
        if sold_std > 0:
            d = round(sold_std * (DOBANDA_ANUALA / 12), 2)
            cap_disponibil = round(RATA_STANDARD - d, 2)
            if sold_std >= cap_disponibil:
                luni_initiale_exact += 1.0
                sold_std = round(sold_std - cap_disponibil, 2)
            else:
                luni_initiale_exact += sold_std / cap_disponibil
                sold_std = 0.0
            dobanda_totala_initiala += d

    # 2. Calculăm tabelul actual și proiecția exactă până la final
    dobanda_proiectata_totala = 0.0
    sold_proiectie = SOLD_INITIAL_CREDIT
    luni_proiectate_exact = 0.0

    for idx, row in df_baza.iterrows():
        data_scad = row["Dată Scadență"]
        rata = float(row["Rată Lunară Plătită"]) if pd.notnull(row["Rată Lunară Plătită"]) else 0.0
        anticipata = float(row["Plată Anticipată"]) if pd.notnull(row["Plată Anticipată"]) else 0.0

        # Afișare în tabel
        if sold_curent > 0 and (rata > 0 or anticipata > 0):
            if idx == 0:
                dobanda = 17.26
            else:
                dobanda = round(sold_curent * (DOBANDA_ANUALA / 12), 2)

            capital_rata = round(max(0.0, rata - dobanda), 2) if rata > 0 else 0.0
            if capital_rata > sold_curent:
                capital_rata = sold_curent

            # Plata anticipată stinge direct capital suplimentar + comision 1% separat
            if anticipata > 0 and (sold_curent - capital_rata) > 0:
                if anticipata > (sold_curent - capital_rata):
                    anticipata = round(sold_curent - capital_rata, 2)
                comision = round(anticipata * COMISION_ANTICIPAT, 2)
            else:
                anticipata = 0.0
                comision = 0.0

            # Capitalul total rambursat în luna respectivă = capital din rată + plata anticipată
            capital_total_luna = round(capital_rata + anticipata, 2)
            sold_ramas = round(max(0.0, sold_curent - capital_total_luna), 2)
            sold_ini_afisat = sold_curent
        else:
            dobanda = 0.0
            capital_total_luna = 0.0
            comision = 0.0
            sold_ramas = 0.0
            sold_ini_afisat = sold_curent if sold_curent > 0 and idx > 0 and rezultate[-1]["Rată Lunară Plătită"] > 0 else 0.0

        # Proiecție în fundal pentru economia de dobândă și luni reduse
        if sold_proiectie > 0:
            if idx == 0:
                dob_p = 17.26
                rata_p = rata if rata > 0 else 17.26
                luni_proiectate_exact += 1.0
                cap_p = round(max(0.0, rata_p - dob_p), 2)
                ant_p = min(sold_proiectie - cap_p, anticipata)
                sold_proiectie = round(max(0.0, sold_proiectie - cap_p - ant_p), 2)
            else:
                dob_p = round(sold_proiectie * (DOBANDA_ANUALA / 12), 2)
                rata_p = rata if rata > 0 else RATA_STANDARD
                cap_disp = round(max(0.0, rata_p - dob_p), 2)
                if sold_proiectie >= cap_disp:
                    luni_proiectate_exact += 1.0
                    cap_p = cap_disp
                else:
                    luni_proiectate_exact += (sold_proiectie / cap_disp) if cap_disp > 0 else 0.0
                    cap_p = sold_proiectie
                ant_p = min(sold_proiectie - cap_p, anticipata)
                sold_proiectie = round(max(0.0, sold_proiectie - cap_p - ant_p), 2)

            dobanda_proiectata_totala += dob_p

        rezultate.append({
            "Dată Scadență": data_scad,
            "Sold Inițial": sold_ini_afisat,
            "Rată Lunară Plătită": rata,
            "Dobândă Lunară (7.5%)": dobanda,
            "Capital Rambursat": capital_total_luna,
            "Plată Anticipată": anticipata,
            "Comision 1%": comision,
            "Sold Rămas": sold_ramas
        })

        if rata > 0 or anticipata > 0:
            sold_curent = sold_ramas

    dobanda_economisita = max(0.0, round(dobanda_totala_initiala - dobanda_proiectata_totala, 2))
    luni_scurtate = math.ceil(max(0.0, luni_initiale_exact - luni_proiectate_exact))
    return pd.DataFrame(rezultate), dobanda_economisita, luni_scurtate

if "df_baza" not in st.session_state:
    st.session_state.df_baza = load_from_github()

df_calculat, dobanda_economisita, luni_scurtate = calculeaza_scadentar(st.session_state.df_baza)

tot_rata = df_calculat["Rată Lunară Plătită"].sum()
tot_dobanda = df_calculat["Dobândă Lunară (7.5%)"].sum()
tot_capital = df_calculat["Capital Rambursat"].sum()
tot_anticipata = df_calculat["Plată Anticipată"].sum()
tot_comision = df_calculat["Comision 1%"].sum()

cols = st.columns(8)
cols[0].markdown("**TOTAL**")
cols[1].markdown("—")
cols[2].markdown(f"**{tot_rata:,.2f} EUR**")
cols[3].markdown(f"**{tot_dobanda:,.2f} EUR**")
cols[4].markdown(f"**{tot_capital:,.2f} EUR**")
cols[5].markdown(f"**{tot_anticipata:,.2f} EUR**")
cols[6].markdown(f"**{tot_comision:,.2f} EUR**")
cols[7].markdown(f"🟢 **Economisit: {dobanda_economisita:,.2f} EUR**  \n⏱️ **Durată: -{luni_scurtate} luni**")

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

if not edited_df[["Rată Lunară Plătită", "Plată Anticipată"]].equals(
    df_calculat[["Rată Lunară Plătită", "Plată Anticipată"]]
):
    st.session_state.df_baza["Rată Lunară Plătită"] = edited_df["Rată Lunară Plătită"]
    st.session_state.df_baza["Plată Anticipată"] = edited_df["Plată Anticipată"]
    st.rerun()

if st.button("💾 Salvează Permanent pe GitHub", type="primary"):
    if save_to_github(st.session_state.df_baza):
        st.success("✅ Modificările au fost salvate permanent!")
    else:
        st.error("❌ Eroare la salvare. Verifică GITHUB_TOKEN și GITHUB_REPO în Streamlit Secrets.")
