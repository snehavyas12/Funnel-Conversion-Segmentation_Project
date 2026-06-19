# User Behavior & Conversion Analysis for an AI Web App

## Project Overview
This project analyzes signup, product usage, retention, and paid upgrades for an AI content generation web app. It answers four business questions:

1. How do users move through the activation and paid conversion funnel?
2. Which countries, devices, and acquisition sources convert best?
3. Which behavioral signals are associated with paid upgrades?
4. What should the product team do to improve activation, retention, and paid conversion?

## Dataset
- `data/users.csv`: 800 users with signup date, country, device, and source.
- `data/events.csv`: 4,692 user events after signup.
- `data/payments.csv`: 224 successful paid upgrades.

## Main Assumptions
- Funnel is treated as nested: users must complete previous steps to be counted in the next step.
- `Returned within 7 days` is defined as any event from day 1 to day 7 after signup, excluding signup day.
- Weekly retention uses event activity by week since signup. Week 1 = days 0-6.
- Upgrade within 30 days is calculated using `payment_date - signup_date <= 30`.

## Key Findings
- Overall signup-to-paid upgrade rate: **28.0%** (224 of 800 users).
- Nested funnel: 800 signed up -> 702 viewed a feature -> 398 returned within 7 days -> 169 upgraded.
- Biggest funnel leakage: **Viewed feature -> Returned within 7 days**, with a **43.3%** drop-off.
- Week 2 retention is **53.9%**, while week 3 retention is **57.1%**.
- Best country by upgrade rate: **India (35.4%)**; weakest: **Brazil (20.0%)**.
- Best device by upgrade rate: **tablet (31.8%)**; weakest: **mobile (26.7%)**.
- Best source by upgrade rate: **social (30.6%)**; weakest: **partner (24.6%)**.
- Upgraded users averaged **9.1 events/user** vs **4.6** for non-upgraded users.
- Users with **4+ distinct actions** converted at **48.1%**, versus **3.6%** for others.

## Folder Structure
```text
user_behavior_conversion_project/
├── data/                         # Original CSV files
├── diagrams/                     # Funnel and data-model diagrams
├── notebooks/                    # Reproducible Jupyter notebook
├── outputs/
│   ├── figures/                  # Analysis charts
│   └── tables/                   # Exported result tables
├── report/                       # Final PDF report
├── scripts/                      # Reproducible Python script
├── sql/                          # PostgreSQL queries
└── README.md
```

## How to Run
```bash
pip install pandas numpy matplotlib reportlab
python scripts/user_behavior_analysis.py
```

The final report is available at:

```text
report/User_Behavior_Conversion_Report.pdf
```

## Deliverables Included
- PDF report with funnel, segment, cohort, signal analysis, and recommendations.
- PostgreSQL SQL file with funnel, segmentation, cohort, and signal queries.
- Jupyter notebook for analysis reproduction.
- Python script that recreates all outputs.
- Diagrams and charts as PNG files.
- Output tables as CSV files.
