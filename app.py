"""Post-Disaster Damage Assessment Digitization (Mumbai / Maharashtra)
Digital replacement for paper surveys + real flood dataset analytics.
Run:  streamlit run app.py
"""
import glob, hashlib, json, os, secrets, sqlite3, uuid
from datetime import datetime

import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="Damage Assessment Digitization", page_icon="🌊", layout="wide")
DB, PHOTO_DIR = "assessments.db", "photos"
os.makedirs(PHOTO_DIR, exist_ok=True)

WARDS = ["A", "B", "C", "D", "E", "F/S", "F/N", "G/S", "G/N", "H/E", "H/W", "K/E", "K/W",
         "L", "M/E", "M/W", "N", "P/S", "P/N", "R/S", "R/C", "R/N", "S", "T"]
STATUSES = ["Submitted", "Verified", "Approved", "Disbursed"]

# ILLUSTRATIVE rates (Rs). Replace with current MHA SDRF/NDRF norms before real use.
DEFAULT_RATES = {"death": 400000, "house_full": 120000, "house_severe": 60000,
                 "house_partial": 6500, "household_goods": 2500}


# ---------------- database ----------------
def db():
    con = sqlite3.connect(DB)
    con.execute("""CREATE TABLE IF NOT EXISTS survey(
        id TEXT PRIMARY KEY, created TEXT, surveyor TEXT, ward TEXT, disaster TEXT,
        household TEXT, house_damage TEXT, deaths INT, injured INT, goods_lost INT,
        lat REAL, lon REAL, photo TEXT, compensation REAL, status TEXT, updated TEXT)""")
    return con


def hash_pw(pw, salt=None):
    salt = salt or secrets.token_hex(8)
    return salt + "$" + hashlib.pbkdf2_hmac("sha256", pw.encode(), salt.encode(), 100_000).hex()


def check_pw(pw, stored):
    return hash_pw(pw, stored.split("$")[0]) == stored


def init_auth():
    with db() as con:
        con.execute("CREATE TABLE IF NOT EXISTS users(username TEXT PRIMARY KEY, pw TEXT, role TEXT)")
        con.execute("CREATE TABLE IF NOT EXISTS audit(ts TEXT, user TEXT, claim_id TEXT, action TEXT)")
        con.execute("CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY, v TEXT)")
        if con.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
            for u, p, r in [("admin", "admin123", "admin"), ("officer", "officer123", "officer"),
                            ("surveyor", "surveyor123", "surveyor")]:
                con.execute("INSERT INTO users VALUES(?,?,?)", (u, hash_pw(p), r))


def log(user, claim_id, action):
    with db() as con:
        con.execute("INSERT INTO audit VALUES(?,?,?,?)",
                    (datetime.now().isoformat(timespec="seconds"), user, claim_id, action))


def get_rates():
    with db() as con:
        row = con.execute("SELECT v FROM settings WHERE k='rates'").fetchone()
    return json.loads(row[0]) if row else dict(DEFAULT_RATES)


def load_surveys():
    with db() as con:
        return pd.read_sql("SELECT * FROM survey ORDER BY created DESC", con)


def compensation(house_damage, deaths, goods_lost, r):
    amt = deaths * r["death"] + (r["household_goods"] if goods_lost else 0)
    amt += {"Fully destroyed": r["house_full"], "Severely damaged": r["house_severe"],
            "Partially damaged": r["house_partial"]}.get(house_damage, 0)
    return amt


# ---------------- real dataset ----------------
@st.cache_data
def load_flood_data():
    files = glob.glob("data/*.csv") + glob.glob("data/*.xlsx") + glob.glob("data/*.dbf")
    if not files:
        return None
    f = files[0]
    if f.endswith(".csv"):
        df = pd.read_csv(f, encoding_errors="ignore")
    elif f.endswith(".dbf"):  # attribute table of a shapefile
        from dbfread import DBF
        df = pd.DataFrame(list(DBF(f, encoding="latin-1")))
    else:
        df = pd.read_excel(f)
    df.columns = [c.strip().lower() for c in df.columns]

    def pick(*names):
        return next((c for c in df.columns if any(n in c for n in names)), None)

    m = {"country": pick("country"), "began": pick("began", "start", "date"),
         "dead": pick("dead", "death", "fatal"), "displaced": pick("displaced"),
         "cause": pick("maincause", "cause"), "severity": pick("severity"),
         "area": pick("affected sq km", "area"), "lat": pick("centroid y", "lat"),
         "lon": pick("centroid x", "lon")}
    out = pd.DataFrame({k: df[v] for k, v in m.items() if v})
    if "country" in out:
        out = out[out["country"].astype(str).str.contains("India", case=False, na=False)]
    if "began" in out:
        out["year"] = pd.to_datetime(out["began"], errors="coerce").dt.year
    for c in ["dead", "displaced", "area", "lat", "lon"]:
        if c in out:
            out[c] = pd.to_numeric(out[c], errors="coerce")
    return out


# ---------------- login ----------------
init_auth()
if "user" not in st.session_state:
    st.title("🌊 Damage Assessment Platform")
    st.subheader("Sign in")
    with st.form("login"):
        u = st.text_input("Username")
        p = st.text_input("Password", type="password")
        if st.form_submit_button("Login"):
            with db() as con:
                row = con.execute("SELECT pw, role FROM users WHERE username=?", (u,)).fetchone()
            if row and check_pw(p, row[0]):
                st.session_state.user, st.session_state.role = u, row[1]
                log(u, "-", "login")
                st.rerun()
            else:
                st.error("Invalid credentials.")
    st.caption("Demo logins: admin / officer / surveyor (password: <role>123). Change them in the Users tab.")
    st.stop()

user, role = st.session_state.user, st.session_state.role
rates = get_rates()

# ---------------- sidebar ----------------
st.sidebar.title("🌊 Damage Assessment")
st.sidebar.write(f"👤 **{user}** · `{role}`")
if st.sidebar.button("Logout"):
    log(user, "-", "logout")
    st.session_state.clear()
    st.rerun()
if role == "admin":
    st.sidebar.subheader("Compensation rates (₹)")
    rates = {k: st.sidebar.number_input(k.replace("_", " ").title(), value=int(v), step=500)
             for k, v in rates.items()}
    if st.sidebar.button("Save rates"):
        with db() as con:
            con.execute("INSERT OR REPLACE INTO settings VALUES('rates', ?)", (json.dumps(rates),))
        log(user, "-", "rates updated")
        st.sidebar.success("Saved")
    st.sidebar.warning("Rates are illustrative. Verify with latest MHA norms.")

st.title("Post-Disaster Damage Assessment Platform")
TABS = {"surveyor": ["📝 Field Survey", "📋 My Submissions"],
        "officer": ["🗂️ Claims Workflow", "📊 Live Dashboard", "🌍 Flood Data (Real)"],
        "admin": ["📝 Field Survey", "🗂️ Claims Workflow", "📊 Live Dashboard",
                  "🌍 Flood Data (Real)", "👥 Users & Audit"]}[role]
T = dict(zip(TABS, st.tabs(TABS)))

# ---------------- tab 1: survey form ----------------
if "📝 Field Survey" in T:
    with T["📝 Field Survey"]:
        st.subheader("Digital damage survey (replaces paper form)")
        with st.form("survey", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            surveyor = c1.text_input("Surveyor", value=user, disabled=True)
            ward = c2.selectbox("BMC ward", WARDS)
            disaster = c3.selectbox("Disaster type", ["Flood", "Fire", "Building collapse", "Landslide"])
            household = st.text_input("Household head / ID")
            c4, c5, c6 = st.columns(3)
            house_damage = c4.radio("House damage", ["No damage", "Partially damaged",
                                                     "Severely damaged", "Fully destroyed"])
            deaths = c5.number_input("Deaths", 0, 20, 0)
            injured = c5.number_input("Injured", 0, 20, 0)
            goods = c6.checkbox("Household goods lost")
            c7, c8 = st.columns(2)
            lat = c7.number_input("Latitude", value=19.0760, format="%.5f")
            lon = c8.number_input("Longitude", value=72.8777, format="%.5f")
            photo = st.camera_input("Damage photo (optional)") or st.file_uploader("…or upload", type=["jpg", "png"])
            est = compensation(house_damage, deaths, goods, rates)
            st.info(f"Estimated compensation: **₹{est:,.0f}**")
            if st.form_submit_button("Submit survey"):
                if not surveyor or not household:
                    st.error("Surveyor and household are required.")
                else:
                    sid, now, path = uuid.uuid4().hex[:8], datetime.now().isoformat(timespec="seconds"), ""
                    surveyor = user
                    if photo:
                        path = f"{PHOTO_DIR}/{sid}.jpg"
                        open(path, "wb").write(photo.getvalue())
                    with db() as con:
                        con.execute("INSERT INTO survey VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                                    (sid, now, surveyor, ward, disaster, household, house_damage, deaths,
                                     injured, int(goods), lat, lon, path, est, "Submitted", now))
                    log(user, sid, "survey submitted")
                    st.success(f"Saved. Claim ID: {sid}")

# ---------------- tab 2: workflow ----------------
if "🗂️ Claims Workflow" in T:
    with T["🗂️ Claims Workflow"]:
        st.subheader("Verification → Approval → Disbursement")
        s = load_surveys()
        if s.empty:
            st.info("No surveys yet. Submit one in the Field Survey tab.")
        else:
            flt = st.multiselect("Status", STATUSES, default=STATUSES)
            st.dataframe(s[s.status.isin(flt)].drop(columns=["photo"]), use_container_width=True)
            c1, c2, c3 = st.columns([2, 2, 1])
            cid = c1.selectbox("Claim ID", s.id)
            allowed = STATUSES if role == "admin" else ["Verified", "Approved"]
            new = c2.selectbox("Move to", allowed)
            if c3.button("Update"):
                with db() as con:
                    con.execute("UPDATE survey SET status=?, updated=? WHERE id=?",
                                (new, datetime.now().isoformat(timespec="seconds"), cid))
                log(user, cid, f"status -> {new}")
                st.rerun()
            row = s[s.id == cid].iloc[0]
            if row.photo and os.path.exists(row.photo):
                st.image(row.photo, width=300)
            st.download_button("Export all (CSV)", s.to_csv(index=False), "claims.csv")

# ---------------- tab 3: dashboard ----------------
if "📊 Live Dashboard" in T:
    with T["📊 Live Dashboard"]:
        s = load_surveys()
        if s.empty:
            st.info("Dashboard appears once surveys are submitted.")
        else:
            a, b, c, d = st.columns(4)
            a.metric("Households surveyed", len(s))
            b.metric("Total compensation", f"₹{s.compensation.sum():,.0f}")
            c.metric("Deaths recorded", int(s.deaths.sum()))
            disb = s[s.status == "Disbursed"]
            days = (pd.to_datetime(disb.updated) - pd.to_datetime(disb.created)).dt.total_seconds().mean() / 86400 if len(disb) else 0
            d.metric("Avg. days to disbursal", f"{days:.1f}")
            l, r = st.columns(2)
            l.plotly_chart(px.histogram(s, x="ward", color="house_damage", title="Damage by ward"), use_container_width=True)
            r.plotly_chart(px.pie(s, names="status", title="Claim status"), use_container_width=True)
            st.plotly_chart(px.scatter_map(s, lat="lat", lon="lon", color="house_damage", zoom=10,
                                              map_style="open-street-map", hover_data=["id", "ward"]),
                            use_container_width=True)

# ---------------- tab 4: real dataset ----------------
if "🌍 Flood Data (Real)" in T:
    with T["🌍 Flood Data (Real)"]:
        st.subheader("Historical flood events in India (real dataset)")
        df = load_flood_data()
        if df is None:
            st.error("Put the dataset CSV/XLSX in the `data/` folder (see README).")
        else:
            if "year" in df:
                lo, hi = int(df.year.min()), int(df.year.max())
                yr = st.slider("Years", lo, hi, (lo, hi))
                df = df[df.year.between(*yr)]
            k1, k2, k3 = st.columns(3)
            k1.metric("Flood events", len(df))
            if "dead" in df: k2.metric("Total deaths", f"{df.dead.sum():,.0f}")
            if "displaced" in df: k3.metric("Total displaced", f"{df.displaced.sum():,.0f}")
            l, r = st.columns(2)
            if "year" in df:
                l.plotly_chart(px.histogram(df, x="year", title="Events per year"), use_container_width=True)
            if "cause" in df:
                top = df.cause.value_counts().head(8).reset_index()
                r.plotly_chart(px.bar(top, x="count", y="cause", orientation="h", title="Main causes"),
                               use_container_width=True)
            if {"lat", "lon"} <= set(df.columns):
                st.plotly_chart(px.scatter_map(df.dropna(subset=["lat", "lon"]), lat="lat", lon="lon",
                                                  size="dead" if "dead" in df else None, zoom=3.5,
                                                  map_style="open-street-map",
                                                  hover_data=[c for c in ["year", "cause", "dead"] if c in df]),
                                use_container_width=True)
            st.caption("Use this history to pre-position survey teams and size the relief budget.")


# ---------------- my submissions (surveyor) ----------------
if "📋 My Submissions" in T:
    with T["📋 My Submissions"]:
        s = load_surveys()
        mine = s[s.surveyor == user].drop(columns=["photo"])
        st.metric("My surveys", len(mine))
        st.dataframe(mine, use_container_width=True)

# ---------------- users & audit (admin) ----------------
if "👥 Users & Audit" in T:
    with T["👥 Users & Audit"]:
        with db() as con:
            users = pd.read_sql("SELECT username, role FROM users", con)
            audit = pd.read_sql("SELECT * FROM audit ORDER BY ts DESC LIMIT 200", con)
        st.subheader("Users")
        st.dataframe(users, use_container_width=True)
        with st.form("newuser", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            nu, npw = c1.text_input("Username"), c2.text_input("Password", type="password")
            nr = c3.selectbox("Role", ["surveyor", "officer", "admin"])
            if st.form_submit_button("Add / reset user") and nu and npw:
                with db() as con:
                    con.execute("INSERT OR REPLACE INTO users VALUES(?,?,?)", (nu, hash_pw(npw), nr))
                log(user, "-", f"user {nu} set as {nr}")
                st.rerun()
        du = st.selectbox("Delete user", [u for u in users.username if u != user])
        if st.button("Delete"):
            with db() as con:
                con.execute("DELETE FROM users WHERE username=?", (du,))
            log(user, "-", f"user {du} deleted")
            st.rerun()
        st.subheader("Audit trail")
        st.dataframe(audit, use_container_width=True)
