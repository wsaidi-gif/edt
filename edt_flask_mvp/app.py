\
import os
from pathlib import Path
from flask import Flask, render_template, request, redirect, url_for, send_from_directory
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
EXPORTS_DIR = BASE_DIR / "exports"
DATA_DIR.mkdir(exist_ok=True)
EXPORTS_DIR.mkdir(exist_ok=True)

app = Flask(__name__)

def read_optional_xlsx(path, **kwargs):
    try:
        return pd.read_excel(path, **kwargs)
    except Exception:
        return pd.DataFrame()

def load_data():
    # structure
    struct_path = list(DATA_DIR.glob("structure*.xlsx"))
    salles_path = list(DATA_DIR.glob("salles*.xlsx"))
    ens_path = list(DATA_DIR.glob("enseignants*.xlsx"))
    creneaux_path = list(DATA_DIR.glob("creneaux*.xlsx"))
    sessions_path = list(DATA_DIR.glob("sessions*.xlsx"))

    filieres = semestres = groupes = pd.DataFrame()
    if struct_path:
        try:
            with pd.ExcelFile(struct_path[0]) as xls:
                filieres = pd.read_excel(xls, "Filieres")
                semestres = pd.read_excel(xls, "Semestres")
                groupes = pd.read_excel(xls, "Groupes")
        except Exception:
            pass

    salles = read_optional_xlsx(salles_path[0]) if salles_path else pd.DataFrame()
    enseignants = read_optional_xlsx(ens_path[0]) if ens_path else pd.DataFrame()
    creneaux = read_optional_xlsx(creneaux_path[0]) if creneaux_path else pd.DataFrame()
    sessions = read_optional_xlsx(sessions_path[0]) if sessions_path else pd.DataFrame()

    return {
        "filieres": filieres, "semestres": semestres, "groupes": groupes,
        "salles": salles, "enseignants": enseignants, "creneaux": creneaux, "sessions": sessions
    }

def time_to_minutes(t):
    if pd.isna(t): 
        return None
    s = str(t).strip()
    if ":" in s:
        hh, mm = s.split(":")[:2]
        return int(hh) * 60 + int(mm)
    return None

def overlap(a_start, a_dur, b_start, b_dur):
    if a_start is None or b_start is None or a_dur is None or b_dur is None:
        return False
    a_end = a_start + a_dur
    b_end = b_start + b_dur
    return (a_start < b_end) and (b_start < a_end)

def compute_conflicts(df_sessions, df_salles):
    conflicts = []
    sessions = df_sessions.copy()
    if sessions.empty:
        return conflicts, sessions

    # Normalize columns
    for col in ["FiliereCode","Semestre","Groupe","Module","Enseignant","Jour","Heure début","Durée (minutes)","Salle","Effectif"]:
        if col not in sessions.columns:
            sessions[col] = None

    sessions["_start"] = sessions["Heure début"].apply(time_to_minutes)
    sessions["_dur"] = pd.to_numeric(sessions["Durée (minutes)"], errors="coerce").fillna(0).astype(int)

    # capacity map
    cap = {}
    if not df_salles.empty and "Salle" in df_salles.columns and "Capacité" in df_salles.columns:
        cap = dict(zip(df_salles["Salle"].astype(str), pd.to_numeric(df_salles["Capacité"], errors="coerce").fillna(0).astype(int)))

    # Pre-flag
    sessions["_flag"] = "ok"

    # Capacity conflicts
    for idx, row in sessions.iterrows():
        salle = str(row["Salle"]) if pd.notna(row["Salle"]) else ""
        eff = int(row["Effectif"]) if pd.notna(row["Effectif"]) else 0
        if salle in cap and eff > cap[salle]:
            sessions.loc[idx, "_flag"] = "cap"
            conflicts.append({
                "type": "CAPACITE",
                "jour": row["Jour"],
                "heure": f"{row['Heure début']} (+{row['Durée (minutes)']}m)",
                "details": f"Effectif {eff} > capacité {cap[salle]} – {row['FiliereCode']} {row['Semestre']} {row['Groupe']} @ {salle}"
            })

    # Room/Teacher overlaps per day
    for day, grp in sessions.groupby("Jour"):
        # room overlaps
        for salle, g2 in grp.groupby("Salle"):
            items = g2.to_dict(orient="records")
            for i in range(len(items)):
                for j in range(i+1, len(items)):
                    a, b = items[i], items[j]
                    if overlap(a["_start"], a["_dur"], b["_start"], b["_dur"]):
                        sessions.loc[sessions.index == g2.index[i], "_flag"] = "err"
                        sessions.loc[sessions.index == g2.index[j], "_flag"] = "err"
                        conflicts.append({
                            "type": "SALLE",
                            "jour": day,
                            "heure": f"{a['Heure début']}~{b['Heure début']}",
                            "details": f"Salle {salle} déjà prise : {a['FiliereCode']} {a['Semestre']} {a['Groupe']} vs {b['FiliereCode']} {b['Semestre']} {b['Groupe']}"
                        })
        # teacher overlaps
        for prof, g2 in grp.groupby("Enseignant"):
            items = g2.to_dict(orient="records")
            for i in range(len(items)):
                for j in range(i+1, len(items)):
                    a, b = items[i], items[j]
                    if overlap(a["_start"], a["_dur"], b["_start"], b["_dur"]):
                        sessions.loc[sessions.index == g2.index[i], "_flag"] = "err"
                        sessions.loc[sessions.index == g2.index[j], "_flag"] = "err"
                        conflicts.append({
                            "type": "PROF",
                            "jour": day,
                            "heure": f"{a['Heure début']}~{b['Heure début']}",
                            "details": f"Enseignant {prof} en double : {a['FiliereCode']} {a['Semestre']} {a['Groupe']} ({a['Salle']}) vs {b['FiliereCode']} {b['Semestre']} {b['Groupe']} ({b['Salle']})"
                        })

    return conflicts, sessions

@app.route("/")
def home():
    data = load_data()
    stats = {
        "filieres": len(data["filieres"]),
        "semestres": len(data["semestres"]),
        "groupes": len(data["groupes"]),
        "salles": len(data["salles"]),
        "enseignants": len(data["enseignants"]),
        "creneaux": len(data["creneaux"]),
        "sessions": len(data["sessions"]),
    }
    return render_template("home.html", active="home", stats=stats)

@app.route("/upload", methods=["GET","POST"])
def upload():
    if request.method == "POST":
        files = {
            "structure": "structure_filieres.xlsx",
            "salles": "salles.xlsx",
            "enseignants": "enseignants.xlsx",
            "creneaux": "creneaux.xlsx",
            "sessions": "sessions.xlsx",
        }
        for field, dest_name in files.items():
            f = request.files.get(field)
            if f and f.filename.lower().endswith(".xlsx"):
                f.save(DATA_DIR / dest_name)
        return redirect(url_for("home"))
    return render_template("upload.html", active="upload")

@app.route("/sessions")
def sessions():
    data = load_data()
    conflicts, enriched = compute_conflicts(data["sessions"], data["salles"])
    # sort by jour, start time
    if not enriched.empty:
        enriched = enriched.sort_values(by=["Jour", "Heure début"])
    records = [] if enriched.empty else enriched.to_dict(orient="records")
    return render_template("sessions.html", active="sessions", sessions=records)

@app.route("/conflicts")
def conflicts():
    data = load_data()
    conflicts, enriched = compute_conflicts(data["sessions"], data["salles"])
    return render_template("conflicts.html", active="conflicts", conflicts=conflicts)

@app.route("/export")
def export_page():
    return render_template("export.html", active="export")

@app.route("/export/conflicts.xlsx")
def export_conflicts():
    data = load_data()
    conflicts, _ = compute_conflicts(data["sessions"], data["salles"])
    out = pd.DataFrame(conflicts or [])
    out_path = EXPORTS_DIR / "Conflits.xlsx"
    if out.empty:
        out = pd.DataFrame([{"type":"OK","jour":"","heure":"","details":"Aucun conflit"}])
    out.to_excel(out_path, index=False)
    return send_from_directory(EXPORTS_DIR, "Conflits.xlsx", as_attachment=True)

if __name__ == "__main__":
    app.run(debug=True)
