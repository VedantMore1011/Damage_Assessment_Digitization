# Post-Disaster Damage Assessment Digitization

After floods, fires or building collapses in Mumbai, damage assessment and compensation often depend on manual, paper-based surveys. This delays relief to affected families. This project is a web application that digitizes the whole process.

## Main Objective
To build a web-based system that digitizes post-disaster damage assessment and compensation tracking in Mumbai and Maharashtra, so relief reaches affected families faster and more transparently than with paper surveys.

## Sub-Objectives
1. Digital data collection: replace paper surveys with a form capturing ward, damage level, casualties, photo and GPS.
2. Automatic compensation using SDRF/NDRF-style rates.
3. Transparent claim workflow: Submitted, Verified, Approved, Disbursed.
4. Accountability through an audit trail.
5. Role-based access for surveyors, officers and admins.
6. Data-driven planning using real historical flood data.
7. Live monitoring dashboard (damage by ward, claim status, map, average days to disbursal).

## Features
- Digital survey form with photo and location
- Automatic compensation calculator with editable rates
- 4-stage claims workflow
- Role-based login and audit trail
- Live dashboard and real flood data analytics

## Tech Stack
Python, Streamlit, Pandas, Plotly, SQLite, dbfread

## Roles
| Role | Access |
|---|---|
| Surveyor | Submit surveys, view own submissions |
| Officer | Verify/approve claims, dashboard, flood data |
| Admin | Everything, plus mark Disbursed, edit rates, manage users, audit log |

Demo logins: `admin / admin123`, `officer / officer123`, `surveyor / surveyor123`. **Change these before any real use.**

## Dataset
Global Active Archive of Large Flood Events, Dartmouth Flood Observatory (University of Colorado):
https://data.humdata.org/dataset/global-active-archive-of-large-flood-events-dfo

The dataset is not included. Download it, then place the `.dbf` (or a `.csv` / `.xlsx`) file in the `data/` folder. The app filters it to India.

## How to Run
```
pip install -r requirements.txt
streamlit run app.py
```
On Windows, if `streamlit` is not recognised, use `python -m streamlit run app.py`.

## Notes
- Compensation rates are sample values. Replace them with the official MHA SDRF/NDRF norms.
- The flood dataset is historical and used for planning, not live alerts.

## SDGs Addressed
SDG 1 (No Poverty), SDG 11 (Sustainable Cities and Communities), SDG 16 (Strong Institutions)
