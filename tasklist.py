# app.py
import json
import uuid
from datetime import date, datetime
from pathlib import Path
import pandas as pd
import streamlit as st

DATA_DIR = Path("data")
DATA_FILE = DATA_DIR / "tasks.json"



PRIORITIES = ["High", "Medium", "Low"]
STATUSES = ["To-Do", "In Progress", "Done"]

# ---------- Storage ----------
def load_data():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not DATA_FILE.exists():
        save_data(DEFAULT_DATA)
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        # basic shape guarantee
        data.setdefault("projects", {})
        data.setdefault("last_project", next(iter(data["projects"]), "My First Project"))
        if not data["projects"]:
            data["projects"]["My First Project"] = []
        return data
    except Exception:
        # fallback if file is corrupted
        save_data(DEFAULT_DATA)
        return DEFAULT_DATA

def save_data(data):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

# ---------- Helpers ----------
def normalize_task(t: dict) -> dict:
    # Ensure required fields
    base = {
        "id": t.get("id", str(uuid.uuid4())),
        "title": t.get("title", "").strip(),
        "desc": t.get("desc", "").strip(),
        "priority": t.get("priority", "Medium"),
        "status": t.get("status", "To-Do"),
        "due": t.get("due", None),  # ISO str "YYYY-MM-DD" or None
        "created": t.get("created", datetime.utcnow().isoformat()),
        "updated": datetime.utcnow().isoformat(),
    }
    # Fix invalid enums
    if base["priority"] not in PRIORITIES:
        base["priority"] = "Medium"
    if base["status"] not in STATUSES:
        base["status"] = "To-Do"
    return base

def tasks_to_df(tasks: list) -> pd.DataFrame:
    if not tasks:
        return pd.DataFrame(columns=["title", "priority", "status", "due", "desc", "id"])
    df = pd.DataFrame(tasks)
    # nicer ordering
    cols = ["title", "priority", "status", "due", "desc", "id", "created", "updated"]
    df = df[[c for c in cols if c in df.columns]]
    return df

def progress(tasks: list) -> float:
    if not tasks:
        return 0.0
    done = sum(1 for t in tasks if t.get("status") == "Done")
    return done / len(tasks)

# ---------- UI ----------
st.set_page_config(page_title="Project Task List", page_icon="Y", layout="wide")

st.title("Project Task List (Streamlit)")
st.caption("Per-project tasks with persistent storage (JSON)")

data = load_data()

# Sidebar: Project management
with st.sidebar:
    st.header("Projects")
    project_names = sorted(list(data["projects"].keys()))
    default_index = max(0, project_names.index(data.get("last_project", project_names[0])) if project_names else 0)
    current_project = st.selectbox("Select project", options=project_names, index=default_index, key="project_select")

    # Add new project
    with st.popover("➕ New project"):
        new_name = st.text_input("Project name", placeholder="e.g., ISA Website Revamp")
        if st.button("Create project"):
            name = new_name.strip()
            if name and name not in data["projects"]:
                data["projects"][name] = []
                data["last_project"] = name
                save_data(data)
                st.success(f"Created project '{name}'")
                st.rerun()
            else:
                st.warning("Enter a unique, non-empty name.")

    # Rename project
    with st.popover("✏️ Rename project"):
        new_label = st.text_input("New name", value=current_project)
        if st.button("Rename"):
            tgt = new_label.strip()
            if tgt and tgt not in data["projects"]:
                data["projects"][tgt] = data["projects"].pop(current_project)
                data["last_project"] = tgt
                save_data(data)
                st.success(f"Renamed to '{tgt}'")
                st.rerun()
            else:
                st.warning("Choose a unique, non-empty name.")

    # Delete project
    with st.popover("🗑 Delete project"):
        st.warning("This will permanently remove the project and its tasks.")
        if st.button("Confirm delete"):
            if len(data["projects"]) <= 1:
                st.error("You must keep at least one project.")
            else:
                data["projects"].pop(current_project, None)
                data["last_project"] = next(iter(data["projects"]))
                save_data(data)
                st.success("Project deleted")
                st.rerun()

# Remember last project
if current_project != data.get("last_project"):
    data["last_project"] = current_project
    save_data(data)

tasks = data["projects"][current_project]

# Top bar: quick stats & export
col1, col2, col3 = st.columns([2, 4, 2])
with col1:
    st.subheader(current_project)
with col2:
    pct = progress(tasks)
    st.progress(pct, text=f"{int(pct*100)}% complete")
with col3:
    df_export = tasks_to_df(tasks)
    csv = df_export.to_csv(index=False).encode("utf-8")
    st.download_button("⬇️ Export CSV", data=csv, file_name=f"{current_project.replace(' ', '_')}_tasks.csv", mime="text/csv")

st.divider()

# Add task form
with st.expander("➕ Add a new task", expanded=True):
    c1, c2 = st.columns([2, 1])
    with c1:
        title = st.text_input("Title", placeholder="e.g., Build MVP, Write README")
        desc = st.text_area("Description", placeholder="Optional details/acceptance criteria…")
    with c2:
        priority = st.selectbox("Priority", PRIORITIES, index=1)
        status = st.selectbox("Status", STATUSES, index=0)
        due_date = st.date_input("Due date", value=None, format="YYYY-MM-DD")
        due_iso = due_date.isoformat() if isinstance(due_date, date) else None
        if st.button("Add task", type="primary", use_container_width=True):
            if title.strip():
                t = normalize_task({
                    "title": title,
                    "desc": desc,
                    "priority": priority,
                    "status": status,
                    "due": due_iso
                })
                tasks.append(t)
                save_data(data)
                st.success("Task added")
                st.rerun()
            else:
                st.warning("Title cannot be empty.")

st.divider()

# Filters
with st.expander("🔎 Filters", expanded=False):
    fcol1, fcol2, fcol3, fcol4 = st.columns(4)
    with fcol1:
        f_text = st.text_input("Search text", placeholder="matches title/desc")
    with fcol2:
        f_priority = st.multiselect("Priority", PRIORITIES, default=PRIORITIES)
    with fcol3:
        f_status = st.multiselect("Status", STATUSES, default=STATUSES)
    with fcol4:
        hide_done = st.toggle("Hide Done", value=False)

def passes_filters(t):
    if hide_done and t.get("status") == "Done":
        return False
    if f_priority and t.get("priority") not in f_priority:
        return False
    if f_status and t.get("status") not in f_status:
        return False
    if f_text:
        blob = f"{t.get('title','')} {t.get('desc','')}".lower()
        if f_text.lower() not in blob:
            return False
    return True

filtered = [t for t in tasks if passes_filters(t)]

# Task table with inline actions
st.subheader("Tasks")
if not filtered:
    st.info("No tasks match the current filters.")
else:
    # Sort by priority then due date
    priority_rank = {p: i for i, p in enumerate(PRIORITIES)}
    def sort_key(t):
        pr = priority_rank.get(t.get("priority", "Medium"), 1)
        due = t.get("due") or "9999-12-31"
        return (pr, due, t.get("title",""))
    filtered = sorted(filtered, key=sort_key)

    for t in filtered:
        box = st.container(border=True)
        with box:
            top = st.columns([6, 2, 2, 2, 1.5, 1.5])
            with top[0]:
                st.markdown(f"**{t['title']}**")
                if t.get("desc"):
                    st.caption(t["desc"])
            with top[1]:
                st.selectbox("Priority", PRIORITIES, key=f"p-{t['id']}", index=PRIORITIES.index(t["priority"]), label_visibility="collapsed")
            with top[2]:
                st.selectbox("Status", STATUSES, key=f"s-{t['id']}", index=STATUSES.index(t["status"]), label_visibility="collapsed")
            with top[3]:
                current_due = None
                if t.get("due"):
                    try:
                        current_due = datetime.strptime(t["due"], "%Y-%m-%d").date()
                    except Exception:
                        current_due = None
                new_due = st.date_input("Due", value=current_due, key=f"d-{t['id']}", format="YYYY-MM-DD", label_visibility="collapsed")
            with top[4]:
                if st.button("💾 Save", key=f"save-{t['id']}", use_container_width=True):
                    t["priority"] = st.session_state[f"p-{t['id']}"]
                    t["status"]   = st.session_state[f"s-{t['id']}"]
                    t["due"]      = new_due.isoformat() if isinstance(new_due, date) else None
                    t["updated"]  = datetime.utcnow().isoformat()
                    save_data(data)
                    st.toast("Saved", icon="💾")
            with top[5]:
                if st.button("🗑 Delete", key=f"del-{t['id']}", use_container_width=True):
                    tasks[:] = [x for x in tasks if x["id"] != t["id"]]
                    save_data(data)
                    st.toast("Deleted", icon="🗑")
                    st.rerun()
