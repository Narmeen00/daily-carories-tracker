"""Simple Calorie Tracker for Pakistani meals.
Built with Streamlit. Optional AI features use the free Groq API.
"""

import json
import os
import re
import uuid
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import streamlit as st

st.set_page_config(page_title="Calorie Tracker", page_icon="🥗", layout="centered")

# ----------------------------------------------------------------------------
# Settings
# ----------------------------------------------------------------------------
DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)

GROQ_MODEL = "llama-3.1-8b-instant"  # free Groq model; change here if Groq renames it

MEALS = ["Breakfast", "Lunch", "Dinner", "Snacks"]

ACTIVITY = {
    "Sedentary (desk work, little exercise)": 1.2,
    "Lightly active (exercise 1-3 days/week)": 1.375,
    "Moderately active (exercise 3-5 days/week)": 1.55,
    "Very active (hard exercise 6-7 days/week)": 1.725,
}

# Goal -> daily calorie adjustment (kcal). About 0.35 kg/week loss, 0.25 kg/week gain.
GOALS = {
    "Maintain weight": 0,
    "Gradual loss": -400,
    "Gradual gain": 300,
}

MIN_KCAL = {"Male": 1500, "Female": 1200}  # never go below these
MACRO_SPLIT = {"protein": 0.20, "carbs": 0.50, "fat": 0.30}  # share of calories

# name, portion, grams, kcal, protein g, carbs g, fat g (per ONE portion)
FOOD_ROWS = [
    ("Roti (chapati)", "1 medium", 40, 120, 3.5, 20, 3),
    ("Plain paratha", "1 piece", 80, 260, 5, 32, 12),
    ("Aloo paratha", "1 piece", 120, 300, 6, 40, 13),
    ("Naan", "1 piece", 90, 260, 8, 46, 5),
    ("Puri", "1 piece", 50, 150, 3, 17, 8),
    ("Bread slice", "1 slice", 30, 80, 3, 14, 1),
    ("Rusk", "1 piece", 12, 50, 1, 9, 1),
    ("Boiled rice (chawal)", "1 cup", 160, 205, 4, 45, 0.5),
    ("Chicken biryani", "1 plate", 300, 520, 24, 65, 18),
    ("Chicken pulao", "1 plate", 300, 480, 22, 60, 15),
    ("Masoor daal", "1 bowl", 200, 230, 13, 30, 6),
    ("Chana daal", "1 bowl", 200, 280, 14, 35, 9),
    ("Mash daal", "1 bowl", 200, 260, 13, 28, 10),
    ("Moong daal", "1 bowl", 200, 210, 12, 28, 5),
    ("Chole (chana masala)", "1 bowl", 200, 280, 12, 36, 10),
    ("Lobia (black-eyed beans)", "1 bowl", 200, 240, 12, 32, 7),
    ("Chana chaat", "1 bowl", 150, 220, 9, 32, 6),
    ("Chicken salan / karahi", "1 bowl", 200, 320, 26, 8, 21),
    ("Chicken qorma", "1 bowl", 200, 340, 24, 10, 23),
    ("Beef salan", "1 bowl", 200, 380, 28, 8, 26),
    ("Mutton karahi", "1 bowl", 200, 420, 27, 6, 32),
    ("Aloo gosht", "1 bowl", 250, 360, 20, 20, 22),
    ("Qeema", "1 bowl", 200, 350, 25, 6, 25),
    ("Nihari", "1 bowl", 250, 450, 30, 8, 33),
    ("Haleem", "1 bowl", 250, 340, 22, 30, 14),
    ("Fried fish", "1 piece", 120, 250, 22, 8, 14),
    ("Chicken tikka", "1 piece", 100, 150, 22, 2, 6),
    ("Seekh kebab", "1 piece", 60, 150, 10, 3, 11),
    ("Chapli kebab", "1 piece", 100, 250, 15, 8, 18),
    ("Shami kebab", "1 piece", 50, 110, 7, 6, 6),
    ("Aloo bhujia (potato sabzi)", "1 bowl", 150, 160, 3, 22, 7),
    ("Bhindi (okra)", "1 bowl", 150, 140, 3, 12, 9),
    ("Saag (spinach/mustard)", "1 bowl", 200, 220, 8, 12, 16),
    ("Mixed vegetable sabzi", "1 bowl", 150, 130, 3, 14, 7),
    ("Kadhi pakora", "1 bowl", 200, 250, 8, 20, 15),
    ("Egg, boiled", "1 egg", 50, 75, 6, 0.5, 5),
    ("Egg, fried", "1 egg", 50, 90, 6, 0.5, 7),
    ("Omelette (2 eggs)", "1 omelette", 120, 200, 13, 2, 15),
    ("Dahi (yogurt)", "1 bowl", 150, 95, 5, 7, 5),
    ("Raita", "1 small bowl", 100, 60, 3, 5, 3),
    ("Lassi, sweet", "1 glass", 250, 230, 7, 36, 6),
    ("Lassi, salted", "1 glass", 250, 120, 7, 9, 6),
    ("Milk, full cream", "1 glass", 250, 160, 8, 12, 9),
    ("Chai (milk + 1 tsp sugar)", "1 cup", 150, 90, 3, 12, 3.5),
    ("Chai (milk, no sugar)", "1 cup", 150, 80, 3, 6, 4),
    ("Samosa", "1 piece", 60, 155, 3, 16, 9),
    ("Pakora", "4 pieces", 80, 200, 5, 18, 12),
    ("Halwa (suji)", "1 small bowl", 100, 280, 3, 40, 12),
    ("Kheer", "1 bowl", 150, 230, 6, 32, 9),
    ("Jalebi", "1 piece", 50, 190, 1, 35, 5),
    ("Biscuit", "1 piece", 15, 70, 1, 10, 3),
    ("Peanuts", "1 handful", 30, 170, 8, 5, 14),
    ("Dates (khajoor)", "3 pieces", 25, 70, 0.6, 19, 0.1),
    ("Apple", "1 medium", 180, 95, 0.5, 25, 0.3),
    ("Banana", "1 medium", 120, 105, 1.3, 27, 0.4),
    ("Mango", "1 medium", 200, 130, 1.5, 32, 0.8),
    ("Guava", "1 medium", 100, 68, 2.6, 14, 1),
    ("Cold drink (soft drink)", "1 glass", 250, 105, 0, 27, 0),
    ("Butter", "1 tbsp", 14, 100, 0, 0, 11),
    ("Desi ghee", "1 tsp", 5, 45, 0, 0, 5),
]

BASE_FOODS = [
    {"name": n, "portion": p, "grams": g, "kcal": k, "protein": pr, "carbs": c, "fat": f}
    for (n, p, g, k, pr, c, f) in FOOD_ROWS
]

# ----------------------------------------------------------------------------
# Styling (works in both light and dark mode: no fixed colours for text/background)
# ----------------------------------------------------------------------------
st.markdown(
    """
    <style>
    .stButton > button, .stFormSubmitButton > button, .stDownloadButton > button {
        min-height: 3.2rem; font-size: 1.1rem; font-weight: 600;
        border-radius: 14px; width: 100%;
    }
    div[data-testid="stMetric"] {
        background: rgba(128, 128, 128, 0.12);
        padding: 14px 16px; border-radius: 16px;
    }
    div[data-testid="stMetricValue"] { font-size: 1.8rem; }
    button[data-baseweb="tab"] { font-size: 1.05rem; padding: 12px 14px; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ----------------------------------------------------------------------------
# Saving and loading (one JSON file per profile name)
# ----------------------------------------------------------------------------
def safe_name(text):
    return re.sub(r"[^a-z0-9_-]", "", text.strip().lower().replace(" ", "_"))[:30]


def data_path(key):
    return DATA_DIR / f"{key}.json"


def new_data():
    return {"profile": {}, "custom_foods": [], "log": []}


def load_data(key):
    path = data_path(key)
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return new_data()
    return new_data()


def save_data():
    key = st.session_state.user_key
    data_path(key).write_text(json.dumps(st.session_state.data, indent=2), encoding="utf-8")


# ----------------------------------------------------------------------------
# Calculations
# ----------------------------------------------------------------------------
def compute_target(p):
    """Return (target_kcal or None, list of explanation lines)."""
    if not p:
        return None, ["Please fill in and save your profile first."]
    if p["age"] < 18:
        return None, [
            "Calorie targets are not provided for people under 18. "
            "Please speak to a doctor or a registered dietitian."
        ]
    if p.get("pregnant"):
        return None, [
            "Calorie targets are not provided during pregnancy or breastfeeding. "
            "Please speak to your doctor or a registered dietitian."
        ]

    w, h, a = p["weight"], p["height_cm"], p["age"]
    sex_const = 5 if p["sex"] == "Male" else -161
    bmr = 10 * w + 6.25 * h - 5 * a + sex_const
    factor = ACTIVITY[p["activity"]]
    tdee = bmr * factor
    adjust = GOALS[p["goal"]]
    raw = tdee + adjust
    floor = MIN_KCAL[p["sex"]]
    target = max(raw, floor)

    lines = [
        f"**Step 1 - BMR (Mifflin-St Jeor):** 10 x {w:g} kg + 6.25 x {h:.0f} cm - 5 x {a} "
        f"{'+ 5' if sex_const > 0 else '- 161'} = **{bmr:.0f} kcal**",
        f"**Step 2 - Activity factor:** {bmr:.0f} x {factor} = **{tdee:.0f} kcal** (maintenance)",
        f"**Step 3 - Goal ({p['goal']}):** {tdee:.0f} {adjust:+d} = **{raw:.0f} kcal**",
    ]
    if raw < floor:
        lines.append(
            f"**Step 4 - Safety minimum:** to keep you safe, the target is never below "
            f"{floor} kcal, so your target is **{floor} kcal**."
        )
    else:
        lines.append(f"**Your daily target: {target:.0f} kcal**")
    return round(target), lines


def day_entries(d):
    items = [e for e in st.session_state.data["log"] if e["date"] == d.isoformat()]
    items.sort(key=lambda e: MEALS.index(e["meal"]))
    return items


def totals(entries):
    t = {"kcal": 0.0, "protein": 0.0, "carbs": 0.0, "fat": 0.0}
    for e in entries:
        for k in t:
            t[k] += e[k] * e["servings"]
    return t


def all_foods():
    return BASE_FOODS + st.session_state.data["custom_foods"]


# ----------------------------------------------------------------------------
# Groq (free AI model)
# ----------------------------------------------------------------------------
def get_groq_key():
    try:
        return st.secrets["GROQ_API_KEY"]
    except Exception:
        return os.environ.get("GROQ_API_KEY")


def ask_groq(system_prompt, user_prompt):
    key = get_groq_key()
    if not key:
        raise RuntimeError("No Groq API key found. Add GROQ_API_KEY to your app secrets.")
    from groq import Groq

    client = Groq(api_key=key)
    reply = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.4,
        max_tokens=500,
    )
    return reply.choices[0].message.content


# ----------------------------------------------------------------------------
# Sidebar: who is using the app + backup
# ----------------------------------------------------------------------------
st.title("🥗 Calorie Tracker")
st.caption("Track Pakistani meals in household portions. Estimates only, not medical advice.")

name = st.sidebar.text_input("Your name (your data is saved under this name)")
user_key = safe_name(name)
if not user_key:
    st.info("👈 Type your name in the sidebar to begin. Use the same name next time to see your saved data.")
    st.stop()

if st.session_state.get("user_key") != user_key:
    for k in list(st.session_state.keys()):
        if k.startswith(("pf_", "cf_", "tip")):
            del st.session_state[k]
    st.session_state.user_key = user_key
    st.session_state.data = load_data(user_key)

data = st.session_state.data

st.sidebar.divider()
st.sidebar.subheader("Backup")
st.sidebar.download_button(
    "Download my data",
    data=json.dumps(data, indent=2),
    file_name=f"calorie_data_{user_key}.json",
    mime="application/json",
)
backup = st.sidebar.file_uploader("Restore from a backup file", type="json")
if backup is not None and st.sidebar.button("Restore now"):
    try:
        restored = json.loads(backup.getvalue().decode("utf-8"))
        if all(k in restored for k in ("profile", "custom_foods", "log")):
            st.session_state.data = restored
            save_data()
            st.rerun()
        else:
            st.sidebar.error("That file does not look like a backup from this app.")
    except Exception:
        st.sidebar.error("Could not read that file.")

tab_dash, tab_log, tab_profile, tab_foods = st.tabs(["📊 Dashboard", "🍽️ Food log", "👤 Profile", "➕ My foods"])

profile = data["profile"]
target, target_lines = compute_target(profile)

# ----------------------------------------------------------------------------
# Tab: Dashboard
# ----------------------------------------------------------------------------
with tab_dash:
    today = date.today()
    eaten = totals(day_entries(today))
    st.subheader(f"Today, {today.strftime('%A %d %B')}")

    if target:
        remaining = target - eaten["kcal"]
        c1, c2, c3 = st.columns(3)
        c1.metric("Eaten", f"{eaten['kcal']:.0f} kcal")
        c2.metric("Target", f"{target} kcal")
        c3.metric("Remaining", f"{max(remaining, 0):.0f} kcal")
        st.progress(min(eaten["kcal"] / target, 1.0))
        if remaining < 0:
            st.info(
                f"You are {abs(remaining):.0f} kcal above today's target. That is completely okay - "
                "one day does not define your progress. Tomorrow is a fresh start."
            )

        st.markdown("#### Macros today")
        goals_g = {
            "protein": target * MACRO_SPLIT["protein"] / 4,
            "carbs": target * MACRO_SPLIT["carbs"] / 4,
            "fat": target * MACRO_SPLIT["fat"] / 9,
        }
        for key, label in (("protein", "Protein"), ("carbs", "Carbs"), ("fat", "Fat")):
            st.write(f"**{label}:** {eaten[key]:.0f} g of about {goals_g[key]:.0f} g")
            st.progress(min(eaten[key] / goals_g[key], 1.0))
        st.caption("Macro goals use a simple split: 20% protein, 50% carbs, 30% fat of your calorie target.")
    else:
        st.metric("Eaten today", f"{eaten['kcal']:.0f} kcal")
        st.warning(target_lines[0])
        c1, c2, c3 = st.columns(3)
        c1.metric("Protein", f"{eaten['protein']:.0f} g")
        c2.metric("Carbs", f"{eaten['carbs']:.0f} g")
        c3.metric("Fat", f"{eaten['fat']:.0f} g")

    st.markdown("#### Last 7 days")
    days = [today - timedelta(days=i) for i in range(6, -1, -1)]
    daily = [totals(day_entries(d))["kcal"] for d in days]
    chart = pd.DataFrame({"Calories": daily}, index=pd.to_datetime(days))
    st.bar_chart(chart)
    logged = [x for x in daily if x > 0]
    if logged:
        st.caption(f"Average on days you logged: {sum(logged) / len(logged):.0f} kcal")

    st.markdown("#### Friendly tips (AI)")
    if st.button("Get tips for today"):
        try:
            summary = (
                f"Calories eaten today: {eaten['kcal']:.0f}. Protein {eaten['protein']:.0f} g, "
                f"carbs {eaten['carbs']:.0f} g, fat {eaten['fat']:.0f} g. "
                f"Daily target: {target if target else 'not set'}. "
                f"Foods logged: {', '.join(e['food'] for e in day_entries(today)) or 'none yet'}."
            )
            with st.spinner("Thinking..."):
                st.session_state.tip = ask_groq(
                    "You are a kind nutrition helper for people in Pakistan. Give 3 short, practical tips "
                    "using common Pakistani foods. Be warm and encouraging. Never shame, never use words "
                    "like 'bad', 'cheat' or 'guilty'. Do not give medical advice.",
                    summary,
                )
        except Exception as err:
            st.session_state.tip = f"Sorry, tips are not available right now. ({err})"
    if st.session_state.get("tip"):
        st.write(st.session_state.tip)

# ----------------------------------------------------------------------------
# Tab: Food log
# ----------------------------------------------------------------------------
with tab_log:
    log_date = st.date_input("Date", value=date.today(), max_value=date.today())

    st.markdown("#### Add food")
    foods = all_foods()
    labels = {
        f"{f['name']} - {f['portion']}" + (" (mine)" if f in data["custom_foods"] else ""): f for f in foods
    }
    with st.form("add_food", clear_on_submit=True):
        meal = st.selectbox("Meal", MEALS)
        label = st.selectbox("Food (type to search)", list(labels.keys()))
        servings = st.number_input("How many portions?", min_value=0.25, max_value=20.0, value=1.0, step=0.25)
        if st.form_submit_button("Add to log", type="primary"):
            f = labels[label]
            data["log"].append(
                {
                    "id": uuid.uuid4().hex[:8],
                    "date": log_date.isoformat(),
                    "meal": meal,
                    "food": f["name"],
                    "portion": f["portion"],
                    "servings": servings,
                    "kcal": f["kcal"],
                    "protein": f["protein"],
                    "carbs": f["carbs"],
                    "fat": f["fat"],
                }
            )
            save_data()
            st.success(f"Added {f['name']}.")
            st.rerun()

    st.markdown(f"#### {log_date.strftime('%A %d %B')}")
    entries = day_entries(log_date)
    if not entries:
        st.write("Nothing logged for this day yet.")
    for e in entries:
        kcal = e["kcal"] * e["servings"]
        with st.expander(f"{e['meal']}: {e['food']} x {e['servings']:g} - {kcal:.0f} kcal"):
            st.caption(
                f"{e['servings']:g} x {e['portion']} | Protein {e['protein'] * e['servings']:.0f} g, "
                f"Carbs {e['carbs'] * e['servings']:.0f} g, Fat {e['fat'] * e['servings']:.0f} g"
            )
            c1, c2 = st.columns(2)
            new_servings = c1.number_input(
                "Portions", min_value=0.25, max_value=20.0, value=float(e["servings"]),
                step=0.25, key=f"s_{e['id']}",
            )
            new_meal = c2.selectbox("Meal", MEALS, index=MEALS.index(e["meal"]), key=f"m_{e['id']}")
            b1, b2 = st.columns(2)
            if b1.button("Save changes", key=f"save_{e['id']}"):
                e["servings"] = new_servings
                e["meal"] = new_meal
                save_data()
                st.rerun()
            if b2.button("Delete", key=f"del_{e['id']}"):
                data["log"] = [x for x in data["log"] if x["id"] != e["id"]]
                save_data()
                st.rerun()

    day_total = totals(entries)
    if entries:
        st.success(
            f"Day total: {day_total['kcal']:.0f} kcal | Protein {day_total['protein']:.0f} g | "
            f"Carbs {day_total['carbs']:.0f} g | Fat {day_total['fat']:.0f} g"
        )

# ----------------------------------------------------------------------------
# Tab: Profile
# ----------------------------------------------------------------------------
with tab_profile:
    st.subheader("About you")
    st.caption("Used only to calculate your daily calorie target.")

    saved_cm = profile.get("height_cm", 165.0)
    total_in = saved_cm / 2.54

    age = st.number_input("Age (years)", min_value=5, max_value=100, value=int(profile.get("age", 25)), key="pf_age")
    sex = st.radio("Sex", ["Male", "Female"], index=0 if profile.get("sex", "Male") == "Male" else 1,
                   horizontal=True, key="pf_sex")
    unit = st.radio("Height unit", ["cm", "ft / in"], horizontal=True, key="pf_unit")
    if unit == "cm":
        height_cm = st.number_input("Height (cm)", min_value=100.0, max_value=230.0,
                                    value=float(round(saved_cm)), step=1.0, key="pf_cm")
    else:
        c1, c2 = st.columns(2)
        ft = c1.number_input("Feet", min_value=3, max_value=7, value=int(total_in // 12), key="pf_ft")
        inch = c2.number_input("Inches", min_value=0.0, max_value=11.5, value=float(round(total_in % 12)),
                               step=0.5, key="pf_in")
        height_cm = (ft * 12 + inch) * 2.54
        st.caption(f"= {height_cm:.0f} cm")
    weight = st.number_input("Weight (kg)", min_value=20.0, max_value=300.0,
                             value=float(profile.get("weight", 65.0)), step=0.5, key="pf_weight")
    activity_names = list(ACTIVITY.keys())
    activity = st.selectbox("Activity level", activity_names,
                            index=activity_names.index(profile.get("activity", activity_names[0])), key="pf_act")
    goal_names = list(GOALS.keys())
    goal = st.selectbox("Goal", goal_names, index=goal_names.index(profile.get("goal", goal_names[0])), key="pf_goal")

    pregnant = False
    if sex == "Female":
        pregnant = st.checkbox("I am pregnant or breastfeeding", value=profile.get("pregnant", False), key="pf_preg")

    if st.button("Save profile", type="primary"):
        data["profile"] = {
            "age": int(age), "sex": sex, "height_cm": float(height_cm), "weight": float(weight),
            "activity": activity, "goal": goal, "pregnant": bool(pregnant),
        }
        save_data()
        st.rerun()

    st.markdown("---")
    st.subheader("How your target is calculated")
    if target:
        for line in target_lines:
            st.markdown(line)
        st.caption("Estimates only. For personal advice, please see a registered dietitian.")
    else:
        st.warning(target_lines[0])

# ----------------------------------------------------------------------------
# Tab: My foods (custom foods)
# ----------------------------------------------------------------------------
def ai_estimate():
    ss = st.session_state
    if not ss.cf_name.strip():
        ss.cf_msg = "Type a food name first."
        return
    try:
        text = ask_groq(
            "You are a nutrition database. Reply with ONLY a JSON object and nothing else.",
            f"Estimate the nutrition of ONE portion of this food as eaten in Pakistan.\n"
            f"Food: {ss.cf_name}\nPortion: {ss.cf_portion}\n"
            'Reply as: {"grams": number, "kcal": number, "protein": number, "carbs": number, "fat": number}',
        )
        result = json.loads(re.search(r"\{.*\}", text, re.S).group())
        ss.cf_grams = float(result["grams"])
        ss.cf_kcal = float(result["kcal"])
        ss.cf_protein = float(result["protein"])
        ss.cf_carbs = float(result["carbs"])
        ss.cf_fat = float(result["fat"])
        ss.cf_msg = "AI estimate filled in below. Please check the numbers before saving."
    except Exception as err:
        ss.cf_msg = f"Could not get an estimate ({err}). You can type the numbers yourself."


def save_custom_food():
    ss = st.session_state
    if not ss.cf_name.strip() or ss.cf_kcal <= 0:
        ss.cf_msg = "Please enter a name and calories above 0."
        return
    ss.data["custom_foods"].append(
        {
            "name": ss.cf_name.strip(), "portion": ss.cf_portion.strip() or "1 serving",
            "grams": ss.cf_grams, "kcal": ss.cf_kcal, "protein": ss.cf_protein,
            "carbs": ss.cf_carbs, "fat": ss.cf_fat,
        }
    )
    save_data()
    ss.cf_msg = f"Saved '{ss.cf_name.strip()}'. You can now find it in the Food log."
    ss.cf_name, ss.cf_portion = "", "1 serving"
    ss.cf_grams = ss.cf_kcal = ss.cf_protein = ss.cf_carbs = ss.cf_fat = 0.0


with tab_foods:
    st.subheader("Add your own food")
    for key, default in (("cf_name", ""), ("cf_portion", "1 serving"), ("cf_grams", 0.0), ("cf_kcal", 0.0),
                         ("cf_protein", 0.0), ("cf_carbs", 0.0), ("cf_fat", 0.0), ("cf_msg", "")):
        st.session_state.setdefault(key, default)

    st.text_input("Food name", key="cf_name")
    st.text_input("Portion (for example: 1 plate, 1 piece)", key="cf_portion")
    st.button("✨ Estimate with AI", on_click=ai_estimate)
    c1, c2 = st.columns(2)
    c1.number_input("Grams per portion", min_value=0.0, step=5.0, key="cf_grams")
    c2.number_input("Calories (kcal)", min_value=0.0, step=5.0, key="cf_kcal")
    c3, c4, c5 = st.columns(3)
    c3.number_input("Protein (g)", min_value=0.0, step=1.0, key="cf_protein")
    c4.number_input("Carbs (g)", min_value=0.0, step=1.0, key="cf_carbs")
    c5.number_input("Fat (g)", min_value=0.0, step=1.0, key="cf_fat")
    st.button("Save food", type="primary", on_click=save_custom_food)
    if st.session_state.cf_msg:
        st.info(st.session_state.cf_msg)

    if data["custom_foods"]:
        st.markdown("#### Your saved foods")
        for i, f in enumerate(data["custom_foods"]):
            c1, c2 = st.columns([3, 1])
            c1.write(f"**{f['name']}** ({f['portion']}): {f['kcal']:.0f} kcal")
            if c2.button("Remove", key=f"rm_{i}"):
                data["custom_foods"].pop(i)
                save_data()
                st.rerun()

    with st.expander("See the built-in food list"):
        table = pd.DataFrame(BASE_FOODS).rename(
            columns={"name": "Food", "portion": "Portion", "grams": "Grams", "kcal": "Calories",
                     "protein": "Protein g", "carbs": "Carbs g", "fat": "Fat g"}
        )
        st.dataframe(table, hide_index=True, width="stretch")
