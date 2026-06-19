"""
Reproduce the User Behavior & Conversion Analysis outputs.
Run from the project root:
    python scripts/user_behavior_analysis.py
"""
from pathlib import Path
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT_TABLES = ROOT / "outputs" / "tables"
OUT_FIGS = ROOT / "outputs" / "figures"
OUT_TABLES.mkdir(parents=True, exist_ok=True)
OUT_FIGS.mkdir(parents=True, exist_ok=True)

users = pd.read_csv(DATA / "users.csv", parse_dates=["signup_date"])
events = pd.read_csv(DATA / "events.csv", parse_dates=["event_time"])
payments = pd.read_csv(DATA / "payments.csv", parse_dates=["payment_date"])

users["signup_date"] = users["signup_date"].dt.normalize()
events["event_date"] = events["event_time"].dt.normalize()
payments["payment_date"] = payments["payment_date"].dt.normalize()

# Assumption: returned within 7 days excludes signup day, because signup-day homepage activity is initial onboarding.
events_u = events.merge(users[["user_id", "signup_date"]], on="user_id", how="left")
events_u["days_since_signup"] = (events_u["event_date"] - events_u["signup_date"]).dt.days

viewed_users = set(events.loc[events["event_name"] == "viewed_feature", "user_id"])
returned_7d_users = set(events_u.loc[(events_u.days_since_signup >= 1) & (events_u.days_since_signup <= 7), "user_id"])
paid_users = set(payments["user_id"])

analysis_users = users.copy()
analysis_users["viewed_feature"] = analysis_users.user_id.isin(viewed_users)
analysis_users["returned_7d"] = analysis_users.user_id.isin(returned_7d_users)
analysis_users["upgraded"] = analysis_users.user_id.isin(paid_users)

pay_with_signup = payments.merge(users[["user_id", "signup_date"]], on="user_id", how="left")
pay_with_signup["days_to_upgrade"] = (pay_with_signup["payment_date"] - pay_with_signup["signup_date"]).dt.days
upgrade_30_users = set(pay_with_signup.loc[(pay_with_signup.days_to_upgrade >= 0) & (pay_with_signup.days_to_upgrade <= 30), "user_id"])
analysis_users["upgrade_30d"] = analysis_users.user_id.isin(upgrade_30_users)

# Nested funnel
s1 = set(analysis_users.user_id)
s2 = s1 & viewed_users
s3 = s2 & returned_7d_users
s4 = s3 & paid_users
funnel = pd.DataFrame({
    "step_order": [1, 2, 3, 4],
    "funnel_step": ["Signed up", "Viewed feature", "Returned within 7 days", "Upgraded to paid"],
    "users": [len(s1), len(s2), len(s3), len(s4)],
})
funnel["conversion_from_previous"] = funnel["users"] / funnel["users"].shift(1)
funnel.loc[0, "conversion_from_previous"] = 1.0
funnel["overall_conversion_from_signup"] = funnel["users"] / len(s1)
funnel["dropoff_users"] = funnel["users"].shift(1) - funnel["users"]
funnel.loc[0, "dropoff_users"] = 0
funnel["dropoff_rate_from_previous"] = 1 - funnel["conversion_from_previous"]
funnel.to_csv(OUT_TABLES / "funnel_summary.csv", index=False)

# Weekly retention
ret = events_u[events_u.days_since_signup >= 0].copy()
ret["week_number"] = (ret.days_since_signup // 7 + 1).astype(int)
weekly_retention = ret.drop_duplicates(["user_id", "week_number"]).groupby("week_number").user_id.nunique().reset_index(name="active_users")
weekly_retention["retention_rate"] = weekly_retention.active_users / len(users)
weekly_retention.to_csv(OUT_TABLES / "weekly_retention.csv", index=False)

# Segment tables
def segment_table(seg: str) -> pd.DataFrame:
    out = analysis_users.groupby(seg).agg(
        users=("user_id", "count"),
        viewed_feature=("viewed_feature", "sum"),
        returned_7d=("returned_7d", "sum"),
        upgraded=("upgraded", "sum"),
        upgrade_30d=("upgrade_30d", "sum"),
    ).reset_index()
    out["view_rate"] = out.viewed_feature / out.users
    out["return_7d_rate"] = out.returned_7d / out.users
    out["upgrade_rate"] = out.upgraded / out.users
    out["upgrade_30d_rate"] = out.upgrade_30d / out.users
    return out.sort_values("upgrade_rate", ascending=False)

segments = {"country": segment_table("country"), "device": segment_table("device"), "source": segment_table("source")}
for name, df in segments.items():
    df.to_csv(OUT_TABLES / f"segment_{name}.csv", index=False)

# Conversion signal features
agg = events.groupby("user_id").agg(
    events_per_user=("event_name", "size"),
    distinct_actions=("event_name", "nunique"),
    first_event=("event_time", "min"),
    last_event=("event_time", "max"),
).reset_index()
agg["active_days"] = (agg.last_event.dt.normalize() - agg.first_event.dt.normalize()).dt.days + 1
first_view = events[events.event_name == "viewed_feature"].groupby("user_id").event_time.min().reset_index(name="first_viewed_feature")
features = users.merge(agg, on="user_id", how="left").merge(first_view, on="user_id", how="left")
features[["events_per_user", "distinct_actions", "active_days"]] = features[["events_per_user", "distinct_actions", "active_days"]].fillna(0)
features["days_to_first_feature"] = (features.first_viewed_feature.dt.normalize() - features.signup_date).dt.days
features["upgraded"] = features.user_id.isin(paid_users)
features.to_csv(OUT_TABLES / "user_level_features.csv", index=False)

signal_summary = features.groupby("upgraded").agg(
    users=("user_id", "count"),
    avg_events=("events_per_user", "mean"),
    median_events=("events_per_user", "median"),
    avg_distinct_actions=("distinct_actions", "mean"),
    median_distinct_actions=("distinct_actions", "median"),
    avg_active_days=("active_days", "mean"),
    median_active_days=("active_days", "median"),
    avg_days_to_first_feature=("days_to_first_feature", "mean"),
    median_days_to_first_feature=("days_to_first_feature", "median"),
).reset_index()
signal_summary.to_csv(OUT_TABLES / "conversion_signals.csv", index=False)

# Figures
def savefig(path):
    plt.tight_layout()
    plt.savefig(path, dpi=180, bbox_inches="tight")
    plt.close()

plt.figure(figsize=(10, 5))
y = np.arange(len(funnel))
plt.barh(y, funnel["users"])
plt.yticks(y, funnel["funnel_step"])
plt.gca().invert_yaxis()
plt.xlabel("Users")
plt.title("Product Funnel - Nested Conversion")
for i, v in enumerate(funnel["users"]):
    plt.text(v + max(funnel.users) * 0.01, i, f"{v:,} ({funnel.loc[i, 'overall_conversion_from_signup']:.1%})", va="center")
savefig(OUT_FIGS / "funnel_chart.png")

plt.figure(figsize=(8, 4))
plt.plot(weekly_retention.week_number, weekly_retention.retention_rate, marker="o")
plt.ylim(0, 1.05)
plt.xlabel("Week since signup")
plt.ylabel("Retention rate")
plt.title("Weekly Retention")
savefig(OUT_FIGS / "weekly_retention.png")

for seg, tab in segments.items():
    plt.figure(figsize=(9, 4.5))
    plt.bar(tab[seg].astype(str), tab["upgrade_rate"])
    plt.ylabel("Signup -> Paid upgrade rate")
    plt.title(f"Upgrade Rate by {seg.title()}")
    plt.xticks(rotation=25, ha="right")
    savefig(OUT_FIGS / f"upgrade_by_{seg}.png")

print("Analysis complete. Tables and figures refreshed in outputs/.")
