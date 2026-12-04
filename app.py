import streamlit as st
import pandas as pd
import requests
import base64
import io
import math
import re

st.set_page_config(page_title="Scadențar Complet Calculat", layout="wide")
st.title("📋 Scadențar Complet Calculat")

SOLD_INITIAL_CREDIT = 28000.00
DOBANDA_ANUALA = 0.075
COMISION_ANTICIPAT = 0.01
RATA_STANDARD = 484.12
CSV_PATH = "date_rambursare.csv"

def parse_num(val):
    if val is None or (isinstance(val, float) and math.isnan(val)):
        return 0.0
    s = str(val).replace("EUR", "").replace(",", "").strip()
    if s == "" or s.lower() == "none" or s.lower() == "nan":
        return 0.0
    m = re.search(r"[-+]?\d*\.?\d+", s)
    return float(m.group()) if m else 0.0

def fmt_eur(val):
    if val is None or val <= 0:
        return ""
    return f"{val:,.2f} EUR"

def get_default_df():
    date_scadenta = ["29.01.2026"] + [
        d.strftime("%d.%m.%Y") for d in pd.date_range(start="2026-03-01", end="2032-01-01", freq="MS")
    ]
    rate_initiale = [17.26] + [484.12] * 10 + [0.0] * (len(date_scadenta) - 11)
    anticipate_initiale = [0.0] * 9 + [657.29] + [0.0] * (len(date_scadenta) - 10)
    comisioane_initiale = [0.0] * 9 + [6.57] + [0.0] * (len(date_scadenta) - 10)
    return pd.DataFrame({
        "Dată Scadență": date_scadenta,
        "Rată Lunară Plătită": rate_initiale,
        "Plată Anticipată": anticipate_initiale,
        "Comision 1%": comisioane_initiale,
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
            for col in ["Rată Lunară Plătită", "Plată Anticipată"]:
                df[col] = df[col].apply(parse_num)
            if "Comision 1%" not in df.columns:
                df["Comision 1%"] = df["Plată Anticipată"].apply(lambda x: round(x * COMISION_ANTICIPAT, 2) if x > 0 else 0.0)
            else:
                df["Comision 1%"] = df["Comision 1%"].apply(parse_num)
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

    df_to_save = df[["Dată Scadență", "Rată Lunară Plătită", "Plată Anticipată", "Comision 1%"]].copy()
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

    dobanda_proiectata_totala = 0.0
    sold_proiectie = SOLD_INITIAL_CREDIT
    luni_proiectate_exact = 0.0
    ultimul_index_activ = -1

    for idx, row in df_baza.iterrows():
        data_scad = row["Dată Scadență"]
        rata_val = parse_num(row["Rată Lunară Plătită"])
        ant_val = parse_num(row["Plată Anticipată"])
        com_val = parse_num(row["Comision 1%"])

        has_activity = (rata_val > 0 or ant_val > 0) and sold_curent > 0

        if has_activity:
            ultimul_index_activ = idx
            if idx == 0:
                dobanda = 17.26
            else:
                dobanda = round(sold_curent * (DOBANDA_ANUALA / 12), 2)

            capital_rata = round(max(0.0, rata_val - dobanda), 2) if rata_val > 0 else 0.0
            if capital_rata > sold_curent:
                capital_rata = sold_curent

            if ant_val > 0 and (sold_curent - capital_rata) > 0:
                if ant_val > (sold_curent - capital_rata):
                    ant_val = round(sold_curent - capital_rata, 2)
                comision = com_val if com_val > 0 else round(ant_val * COMISION_ANTICIPAT, 2)
            else:
                ant_val = 0.0
                comision = com_val if com_val > 0 else 0.0

            capital_total_luna = round(capital_rata + ant_val, 2)
            sold_ramas = round(max(0.0, sold_curent - capital_total_luna), 2)
            sold_ini_afisat = sold_curent
            sold_curent = sold_ramas
        else:
            dobanda = 0.0
            capital_total_luna = 0.0
            comision = 0.0
            sold_ramas = 0.0
            sold_ini_afisat = sold_curent if (idx == ultimul_index_activ + 1 and sold_curent > 0) else 0.0

        if sold_proiectie > 0:
            if idx == 0:
                dob_p = 17.26
                rata_p = rata_val if rata_val > 0 else 17.26
                luni_proiectate_exact += 1.0
                cap_p = round(max(0.0, rata_p - dob_p), 2)
                ant_p = min(sold_proiectie - cap_p, ant_val)
                sold_proiectie = round(max(0.0, sold_proiectie - cap_p - ant_p), 2)
            else:
                dob_p = round(sold_proiectie * (DOBANDA_ANUALA / 12), 2)
                rata_p = rata_val if rata_val > 0 else RATA_STANDARD
                cap_disp = round(max(0.0, rata_p - dob_p), 2)
                if sold_proiectie >= cap_disp:
                    luni_proiectate_exact += 1.0
                    cap_p = cap_disp
                else:
                    luni_proiectate_exact += (sold_proiectie / cap_disp) if cap_disp > 0 else 0.0
                    cap_p = sold_proiectie
                ant_p = min(sold_proiectie - cap_p, ant_val)
                sold_proiectie = round(max(0.0, sold_proiectie - cap_p - ant_p), 2)

            dobanda_proiectata_totala += dob_p

        rezultate.append({
            "Dată Scadență": data_scad,
            "Sold Inițial": fmt_eur(sold_ini_afisat),
            "Rată Lunară Plătită": fmt_eur(rata_val),
            "Dobândă Lunară (7.5%)": fmt_eur(dobanda),
            "Capital Rambursat": fmt_eur(capital_total_luna),
            "Plată Anticipată": fmt_eur(ant_val),
            "Comision 1%": fmt_eur(comision),
            "Sold Rămas": fmt_eur(sold_ramas)
        })

    df_complet = pd.DataFrame(rezultate)

    nr_randuri_vizibile = ultimul_index_activ + 1
    if sold_curent > 0 and nr_randuri_vizibile < len(df_complet):
        nr_randuri_vizibile += 1

    df_vizibil = df_complet.iloc[:nr_randuri_vizibile].copy()

    dobanda_economisita = max(0.0, round(dobanda_totala_initiala - dobanda_proiectata_totala, 2))
    luni_scurtate = math.ceil(max(0.0, luni_initiale_exact - luni_proiectate_exact))
    return df_vizibil, dobanda_economisita, luni_scurtate

if "df_baza" not in st.session_state:
    st.session_state.df_baza = load_from_github()

df_vizibil, dobanda_economisita, luni_scurtate = calculeaza_scadentar(st.session_state.df_baza)

tot_rata = sum(parse_num(x) for x in df_vizibil["Rată Lunară Plătită"])
tot_dobanda = sum(parse_num(x) for x in df_vizibil["Dobândă Lunară (7.5%)"])
tot_capital = sum(parse_num(x) for x in df_vizibil["Capital Rambursat"])
tot_anticipata = sum(parse_num(x) for x in df_vizibil["Plată Anticipată"])
tot_comision = sum(parse_num(x) for x in df_vizibil["Comision 1%"])

cols = st.columns(8)
cols[0].markdown("**TOTAL**")
cols[1].markdown("—")
cols[2].markdown(f"**{tot_rata:,.2f} EUR**")
cols[3].markdown(f"**{tot_dobanda:,.2f} EUR**")
cols[4].markdown(f"**{tot_capital:,.2f} EUR**")
cols[5].markdown(f"**{tot_anticipata:,.2f} EUR**")
cols[6].markdown(f"**{tot_comision:,.2f} EUR**")
cols[7].markdown(f"🟢 **Economisit: {dobanda_economisita:,.2f} EUR**  \n⏱️ **Durată: -{luni_scurtate} luni**")

inaltime_tabel = min(750, max(220, (len(df_vizibil) + 1) * 38))

edited_df = st.data_editor(
    df_vizibil,
    column_config={
        "Dată Scadență": st.column_config.TextColumn(disabled=True),
        "Sold Inițial": st.column_config.TextColumn(disabled=True),
        "Rată Lunară Plătită": st.column_config.TextColumn(disabled=False),
        "Dobândă Lunară (7.5%)": st.column_config.TextColumn(disabled=True),
        "Capital Rambursat": st.column_config.TextColumn(disabled=True),
        "Plată Anticipată": st.column_config.TextColumn(disabled=False),
        "Comision 1%": st.column_config.TextColumn(disabled=False),
        "Sold Rămas": st.column_config.TextColumn(disabled=True),
    },
    use_container_width=True,
    height=inaltime_tabel,
    hide_index=True,
    key="scadentar_principal"
)

n = len(edited_df)
schimbat = False
for i in range(n):
    r_nou = parse_num(edited_df.loc[i, "Rată Lunară Plătită"])
    a_nou = parse_num(edited_df.loc[i, "Plată Anticipată"])
    c_nou = parse_num(edited_df.loc[i, "Comision 1%"])

    r_vechi = parse_num(st.session_state.df_baza.loc[i, "Rată Lunară Plătită"])
    a_vechi = parse_num(st.session_state.df_baza.loc[i, "Plată Anticipată"])
    c_vechi = parse_num(st.session_state.df_baza.loc[i, "Comision 1%"])

