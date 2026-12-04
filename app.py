import streamlit as st
import pandas as pd

st.set_page_config(page_title="Grafic Dinamic de Rambursare", layout="wide")

st.title("📊 Panou Control și Grafic Dinamic de Rambursare")

# Parametri inițiali din fișierul tău
SOLD_INITIAL_CREDIT = 28000.00
DOBANDA_ANUALA = 0.075  # 7.5%
COMISION_ANTICIPAT = 0.01  # 1%

# Generare date inițiale (72 de scadențe: 29.01.2026 - 01.01.2032)
date_scadenta = ["29.01.2026"] + [
    d.strftime("%d.%m.%Y") for d in pd.date_range(start="2026-03-01", end="2032-01-01", freq="MS")
]

# Precompletăm primele 11 luni exact ca în tabelul tău
rate_initiale = [17.26] + [484.12] * 10 + [0.0] * (len(date_scadenta) - 11)
anticipate_initiale = [0.0] * 9 + [657.29] + [0.0] * (len(date_scadenta) - 10)

if "df_input" not in st.session_state:
    st.session_state.df_input = pd.DataFrame({
        "Dată Scadență": date_scadenta,
        "Rată Lunară Plătită (Manual)": rate_initiale,
        "Plată Anticipată (Manual)": anticipate_initiale,
    })

st.info("💡 **Instrucțiuni:** Modifică sumele direct în coloanele **Rată Lunară Plătită** sau **Plată Anticipată**. Tabelul și indicatorii de sus se recalculează automat.")

# Buton de resetare la valorile originale
if st.button("🔄 Resetează la datele inițiale"):
    st.session_state.df_input["Rată Lunară Plătită (Manual)"] = rate_initiale
    st.session_state.df_input["Plată Anticipată (Manual)"] = anticipate_initiale
    st.rerun()

# Tabel editabil pentru input-uri manuale
edited_df = st.data_editor(
    st.session_state.df_input,
    column_config={
        "Dată Scadență": st.column_config.TextColumn(disabled=True),
        "Rată Lunară Plătită (Manual)": st.column_config.NumberColumn(format="%.2f EUR", min_value=0.0, step=10.0),
        "Plată Anticipată (Manual)": st.column_config.NumberColumn(format="%.2f EUR", min_value=0.0, step=50.0),
    },
    use_container_width=True,
    height=350,
    key="editor_rambursare"
)

# Calculul dinamic al scadențarului
rezultate = []
sold_curent = SOLD_INITIAL_CREDIT
dobanda_fara_anticipate = 0.0
sold_teoretic = SOLD_INITIAL_CREDIT
luni_ramase_active = 0
data_finalizare = "Nefinalizat"

for idx, row in edited_df.iterrows():
    data_scad = row["Dată Scadență"]
    rata = row["Rată Lunară Plătită (Manual)"]
    anticipata = row["Plată Anticipată (Manual)"]

    # Calcul dobândă lunară (în prima lună e 17.26 fix, apoi Sold * 7.5% / 12)
    if idx == 0:
        dobanda = 17.26 if sold_curent > 0 else 0.0
    else:
        dobanda = round(sold_curent * (DOBANDA_ANUALA / 12), 2) if sold_curent > 0 else 0.0

    # Capital rambursat din rata normală
    if rata > 0 and sold_curent > 0:
        capital = round(max(0.0, rata - dobanda), 2)
        if capital > sold_curent:
            capital = sold_curent
        luni_ramase_active += 1
    else:
        capital = 0.0

    # Comision 1% și ajustare plată anticipată dacă depășește soldul
    if anticipata > 0 and (sold_curent - capital) > 0:
        if anticipata > (sold_curent - capital):
            anticipata = round(sold_curent - capital, 2)
        comision = round(anticipata * COMISION_ANTICIPAT, 2)
    else:
        anticipata = 0.0
        comision = 0.0

    sold_ramas = round(max(0.0, sold_curent - capital - anticipata), 2)

    if sold_curent > 0 and sold_ramas == 0 and data_finalizare == "Nefinalizat":
        data_finalizare = data_scad

    # Simulare paralelă fără plăți anticipate pentru a calcula dobânda economisită
    if idx == 0:
        dob_teor = 17.26
        sold_teoretic = 28000.00
    else:
        if sold_teoretic > 0:
            dob_teor = round(sold_teoretic * (DOBANDA_ANUALA / 12), 2)
            cap_teor = min(sold_teoretic, round(484.12 - dob_teor, 2))
            sold_teoretic = round(sold_teoretic - cap_teor, 2)
        else:
            dob_teor = 0.0
    dobanda_fara_anticipate += dob_teor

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

df_final = pd.DataFrame(rezultate)

# Calcul indicatori KPI (Panou de Control)
total_dobanda_platita = df_final["Dobândă Lunară (7.5%)"].sum()
# Dobânda totală pe toată durata standard a creditului (72 luni) este ~6,892.39 EUR
dobanda_totala_standard = 6892.39
dobanda_economisita = max(0.0, round(dobanda_totala_standard - total_dobanda_platita, 2))
suma_ramasa = df_final["Sold Rămas"].iloc[-1]
total_comision = df_final["Comision 1%"].sum()

st.divider()
st.subheader("📈 Indicatori Cheie (Panou de Control)")

col1, col2, col3, col4, col5 = st.columns(5)
col1.metric("Suma de Plată Rămasă", f"{suma_ramasa:,.2f} EUR")
col2.metric("Total Dobândă Plătită", f"{total_dobanda_platita:,.2f} EUR")
col3.metric("Total Comision Anticipat", f"{total_comision:,.2f} EUR")
col4.metric("Luni cu Plăți Introduse", f"{luni_ramase_active} luni")
col5.metric("Data Finalizării", data_finalizare)

# Grafic vizual al evoluției soldului
st.subheader("📉 Evoluția Soldului Rămas")
st.area_chart(df_final.set_index("Dată Scadență")["Sold Rămas"], color="#2e7d32")

# Tabelul complet calculat
st.subheader("📋 Scadențar Complet Calculat")
st.dataframe(
    df_final.style.format({
        "Sold Inițial": "{:,.2f} EUR",
        "Rată Lunară Plătită": "{:,.2f} EUR",
        "Dobândă Lunară (7.5%)": "{:,.2f} EUR",
        "Capital Rambursat": "{:,.2f} EUR",
        "Plată Anticipată": "{:,.2f} EUR",
        "Comision 1%": "{:,.2f} EUR",
        "Sold Rămas": "{:,.2f} EUR",
    }),
    use_container_width=True,
    height=500
)
