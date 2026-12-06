import streamlit as st
import pandas as pd
import requests, base64, io, math, re

st.set_page_config(page_title="Rambursare Credit - CaixaBank", layout="wide")

st.markdown("""
<style>
    .stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {
        background-color: #000000 !important;
        color: #FFFFFF !important;
    }
    
    h1, h2, h3, p, span, div, label {
        color: #FFFFFF;
    }

    .custom-table-wrapper {
        width: 100%;
        overflow-x: auto;
        border: 1px solid #4A4A4A;
        border-radius: 6px;
        margin-bottom: 16px;
        font-family: 'Segoe UI', Arial, sans-serif;
    }

    .custom-table {
        width: 100%;
        border-collapse: collapse;
        font-size: 14px;
        text-align: left;
    }

    .custom-table tr.total-row {
        background-color: #2B2B2B;
        border-bottom: 2px solid #32CD32;
    }
    .custom-table tr.total-row td {
        padding: 10px 12px;
        font-weight: 700;
        color: #FFFFFF;
        border-right: 1px solid #3D3D3D;
    }
    .custom-table tr.total-row td.total-title {
        color: #32CD32;
        letter-spacing: 0.5px;
    }

    .custom-table thead th {
        background-color: #2B2B2B;
        color: #32CD32;
        font-weight: 700;
        padding: 10px 12px;
        border-bottom: 2px solid #142B0E;
        border-right: 1px solid #3D3D3D;
        white-space: nowrap;
    }

    .custom-table tbody tr:nth-child(odd) {
        background-color: #1B3B13;
    }
    .custom-table tbody tr:nth-child(even) {
        background-color: #244D19;
    }
    .custom-table tbody tr:hover {
        background-color: #2E6320;
    }

    .custom-table tbody td {
        padding: 8px 12px;
        color: #FFFFFF;
        border-bottom: 1px solid #142B0E;
        border-right: 1px solid #142B0E;
        white-space: nowrap;
    }

    div.stButton > button[kind="primary"] {
        background-color: #244D19 !important;
        color: #FFFFFF !important;
        border: 1px solid #32CD32 !important;
        font-weight: bold;
    }
    div.stButton > button[kind="primary"]:hover {
        background-color: #32CD32 !important;
        color: #000000 !important;
    }
</style>

<div style="display: flex; align-items: center; gap: 10px; margin-bottom: -10px;">
    <svg width="38" height="38" viewBox="0 0 100 100" xmlns="http://w3.org">
        <path d="M46 28 C44 42 35 48 16 52 C34 55 41 62 32 82 C45 68 53 67 66 82 C58 63 65 55 84 52 C65 48 56 42 54 28 Z" fill="#007EAE"/>
        <circle cx="50" cy="15" r="7.5" fill="#F3B200"/>
        <circle cx="81" cy="34" r="6.5" fill="#E30613"/>
    </svg>
    <span style="font-size: 30px; font-weight: 700; color: #FFFFFF; font-family: 'Segoe UI', Arial, sans-serif; letter-spacing: -0.5px;">CaixaBank</span>
</div>
""", unsafe_allow_html=True)

st.title("📋 Rambursare Credit")

SOLD_INI, DOBANDA, COMISION, RATA_STD = 28000.00, 0.075, 0.01, 484.12
API_URL = "https://" + "api." + "github.com" + "/repos/xlife20/credit/contents/date_rambursare.csv"

def pnum(val):
    if val is None or (isinstance(val, float) and math.isnan(val)): return 0.0
    s = str(val).replace("EUR", "").replace("€", "").replace(",", "").strip()
    if s == "" or s.lower() in ["none", "nan"]: return 0.0
    m = re.search(r"[-+]?\d*\.?\d+", s)
    return float(m.group()) if m else 0.0

def feur(val):
    return f"{val:,.2f} €" if val is not None and val > 0 else ""

def ensure_cols(df):
    for c in ["Rată Lunară Plătită", "Plată Anticipată"]:
        df[c] = df[c].apply(pnum) if c in df.columns else 0.0
    df["Comision 1%"] = df["Comision 1%"].apply(pnum) if "Comision 1%" in df.columns else df["Plată Anticipată"].apply(lambda x: round(x * COMISION, 2) if x > 0 else 0.0)
    return df

def get_default_df():
    date_scad = ["29.01.2026"] + [d.strftime("%d.%m.%Y") for d in pd.date_range("2026-03-01", "2032-01-01", freq="MS")]
    n = len(date_scad)
    return pd.DataFrame({
        "Dată Scadență": date_scad,
        "Rată Lunară Plătită": [17.26] + [484.12] * 10 + [0.0] * (n - 11),
        "Plată Anticipată": [0.0] * 9 + [657.29] + [0.0] * (n - 10),
        "Comision 1%": [0.0] * 9 + [6.57] + [0.0] * (n - 10),
    })

def load_github():
    try:
        token = st.secrets["GITHUB_TOKEN"].strip()
        r = requests.get(API_URL, headers={"Authorization": f"token {token}"})
        if r.status_code == 200:
            df = pd.read_csv(io.StringIO(base64.b64decode(r.json()["content"]).decode("utf-8")))
            df.columns = [c.replace(" (Manual)", "") for c in df.columns]
            return ensure_cols(df[df["Dată Scadență"] != "TOTAL"].reset_index(drop=True))
    except Exception:
        pass
    return get_default_df()

def save_github(df):
    try:
        token = st.secrets["GITHUB_TOKEN"].strip()
        headers = {"Authorization": f"token {token}"}
        r = requests.get(API_URL, headers=headers)
        sha = r.json().get("sha") if r.status_code == 200 else None
        content = base64.b64encode(df[["Dată Scadență", "Rată Lunară Plătită", "Plată Anticipată", "Comision 1%"]].to_csv(index=False).encode("utf-8")).decode("utf-8")
        data = {"message": "Update scadentar", "content": content}
        if sha: data["sha"] = sha
        res = requests.put(url=API_URL, headers=headers, json=data)
        if res.status_code == 200 or res.status_code == 201:
            return True
        st.error(f"Răspuns GitHub ({res.status_code}): {res.json().get('message', '')}")
        return False
    except Exception as e:
        st.error(f"Detaliu: {e}")
        return False

def calculeaza(df_baza):
    rez, sold_c, sold_s, dob_ini, luni_ini = [], SOLD_INI, SOLD_INI, 17.26, 1.0
    for _ in range(71):
        if sold_s > 0:
            d = round(sold_s * (DOBANDA / 12), 2)
            cd = round(RATA_STD - d, 2)
            if sold_s >= cd: luni_ini += 1.0; sold_s = round(sold_s - cd, 2)
            else: luni_ini += sold_s / cd; sold_s = 0.0
            dob_ini += d

    dob_p_tot, sold_p, luni_p, ult_idx = 0.0, SOLD_INI, 0.0, -1
    for idx, row in df_baza.iterrows():
        rv, av, cv = pnum(row["Rată Lunară Plătită"]), pnum(row["Plată Anticipată"]), pnum(row["Comision 1%"])
        if (rv > 0 or av > 0) and sold_c > 0:
            ult_idx = idx
            dob = 17.26 if idx == 0 else round(sold_c * (DOBANDA / 12), 2)
            cap_r = min(sold_c, round(max(0.0, rv - dob), 2)) if rv > 0 else 0.0
            av = min(round(sold_c - cap_r, 2), av) if av > 0 else 0.0
            com = cv if cv > 0 else (round(av * COMISION, 2) if av > 0 else 0.0)
            cap_tot = round(cap_r + av, 2)
            sold_r = round(max(0.0, sold_c - cap_tot), 2)
            s_ini = sold_c
            sold_c = sold_r
        else:
            dob = cap_tot = com = sold_r = 0.0
            s_ini = sold_c if (idx == ult_idx + 1 and sold_c > 0) else 0.0

        if sold_p > 0:
            if idx == 0:
                dp, rp, luni_p = 17.26, (rv if rv > 0 else 17.26), luni_p + 1.0
                cp = round(max(0.0, rp - dp), 2)
            else:
                dp = round(sold_p * (DOBANDA / 12), 2)
                rp = rv if rv > 0 else RATA_STD
                cd = round(max(0.0, rp - dp), 2)
                if sold_p >= cd: luni_p += 1.0; cp = cd
                else: luni_p += (sold_p / cd) if cd > 0 else 0.0; cp = sold_p
            sold_p = round(max(0.0, sold_p - cp - min(sold_p - cp, av)), 2)
            dob_p_tot += dp

        rez.append({"Dată Scadență": row["Dată Scadență"], "Sold Inițial": feur(s_ini), "Rată Lunară Plătită": feur(rv), "Dobândă Lunară (7.5%)": feur(dob), "Capital Rambursat": feur(cap_tot), "Plată Anticipată": feur(av), "Comision 1%": feur(com), "Sold Rămas": feur(sold_r)})

    df_c = pd.DataFrame(rez)
    n_vis = ult_idx + 2 if (sold_c > 0 and ult_idx + 1 < len(df_c)) else ult_idx + 1
    return df_c.iloc[:n_vis].copy(), max(0.0, round(dob_ini - dob_p_tot, 2)), math.ceil(max(0.0, luni_ini - luni_p))

st.session_state.df_baza = load_github() if "df_baza" not in st.session_state else ensure_cols(st.session_state.df_baza)
df_v, dob_ec, luni_sc = calculeaza(st.session_state.df_baza)

tot_rata = sum(pnum(x) for x in df_v['Rată Lunară Plătită'])
tot_dob = sum(pnum(x) for x in df_v['Dobândă Lunară (7.5%)'])
tot_cap = sum(pnum(x) for x in df_v['Capital Rambursat'])
tot_ant = sum(pnum(x) for x in df_v['Plată Anticipată'])
tot_com = sum(pnum(x) for x in df_v['Comision 1%'])

cols_list = ["Dată Scadență", "Sold Inițial", "Rată Lunară Plătită", "Dobândă Lunară (7.5%)", "Capital Rambursat", "Plată Anticipată", "Comision 1%", "Sold Rămas"]

html_parts = [
    '<div class="custom-table-wrapper"><table class="custom-table"><thead>',
    '<tr class="total-row">',
    '<td class="total-title">TOTAL</td>',
    '<td style="color:#888888;">—</td>',
    f'<td>{tot_rata:,.2f} €</td>',
    f'<td>{tot_dob:,.2f} €</td>',
    f'<td>{tot_cap:,.2f} €</td>',
    f'<td>{tot_ant:,.2f} €</td>',
    f'<td>{tot_com:,.2f} €</td>',
    f'<td style="line-height: 1.3;"><span style="color: #32CD32;">Economisit: {dob_ec:,.2f} €</span><br><span style="color: #FFFFFF;">Durată: -{luni_sc} luni</span></td>',
    '</tr><tr>'
]

for col in cols_list:
    html_parts.append(f'<th>{col}</th>')

html_parts.append('</tr></thead><tbody>')

for _, r in df_v.iterrows():
    html_parts.append('<tr>')
    for col in cols_list:
        html_parts.append(f'<td>{r[col]}</td>')
    html_parts.append('</tr>')

html_parts.append('</tbody></table></div>')
st.markdown("".join(html_parts), unsafe_allow_html=True)

with st.expander("✏️ Editează Rate / Plăți Anticipate", expanded=False):
    def on_edit():
        for idx_s, sch in st.session_state["ed"]["edited_rows"].items():
            i = int(idx_s)
            if "Rată Lunară Plătită" in sch: st.session_state.df_baza.loc[i, "Rată Lunară Plătită"] = pnum(sch["Rată Lunară Plătită"])
            if "Plată Anticipată" in sch:
                an = pnum(sch["Plată Anticipată"])
