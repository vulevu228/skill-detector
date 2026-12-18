"""Collector settings. Changing anything that affects WHAT is searched -> bump COLLECTOR_VERSION."""

from __future__ import annotations

import os
from pathlib import Path

# Pi 5 SSD by default; tests and PC runs point SD_DATA_ROOT somewhere else.
DATA_ROOT = Path(os.environ.get("SD_DATA_ROOT", "/mnt/ssd/skilldetector"))

USER_AGENT = "skill-detector/0.1 (+https://github.com/vulevu228/skill-detector)"

# --- BA Jobsuche -------------------------------------------------------------------------------
BA_URL = "https://rest.arbeitsagentur.de/jobboerse/jobsuche-service/pc"
BA_HEADERS = {"X-API-Key": "jobboerse-jobsuche"}  # BA's public key, documented by BA itself
SEARCH_LIMIT = 10_000  # API refuses results past 10,000 per search (M0, 2026-12-18)
BA_PAGE_SIZE = 500  # largest size the API accepts
BA_LIST_PAUSE_S = 0.1
BA_DETAIL_PAUSE_S = 0.15
# Ad texts per day. ~6,600 new office ads/day; the rest of the cap works off the backlog,
# newest first. 12,000 x ~0.25 s = ~50 min.
BA_DETAIL_CAP = int(os.environ.get("SD_BA_DETAIL_CAP", "12000"))

# Office jobs = these 33 BA job fields ("berufsfeld"), decided 2026-12-18 (docs/decisions.md).
OFFICE_FIELDS = [
    # core office (28)
    "Informatik",
    "Softwareentwicklung und Programmierung",
    "IT-Netzwerktechnik, -Administration, -Organisation",
    "IT-Systemanalyse, -Anwendungsberatung und -Vertrieb",
    "Mathematik und Statistik",
    "Büro und Sekretariat",
    "Einkauf und Vertrieb",
    "Kaufleute - Verkehr und Logistik",
    "Personalwesen und -dienstleistung",
    "Rechnungswesen, Controlling und Revision",
    "Steuerberatung",
    "Rechtsberatung, -sprechung und -ordnung",
    "Unternehmensorganisation und -strategie",
    "Geschäftsführung und Vorstand",
    "Versicherungs- und Finanzdienstleistungen",
    "Verwaltung",
    "Werbung und Marketing",
    "Öffentlichkeitsarbeit",
    "Redaktion und Journalismus",
    "Verlags- und Medienwirtschaft",
    "Medien-, Dokumentations- und Informationsdienste",
    "Immobilienwirtschaft und Facility-Management",
    "Wirtschaftswissenschaften",
    "Veranstaltungsservice und -management",
    "Gesellschaftswissenschaften",
    "Geisteswissenschaften",
    "Technische Mediengestaltung",
    "Umweltmanagement und -beratung",
    # desk engineering (5)
    "Technische Produktionsplanung und -steuerung",
    "Technische Forschung und Entwicklung",
    "Technisches Zeichnen, Konstruktion und Modellbau",
    "Bauplanung und -überwachung, Architektur",
    "Produkt- und Industriedesign",
]

# Exact splits for searches over SEARCH_LIMIT, tried level by level (M1 test 2026-12-18:
# each level's parts add up exactly to the parent; 11,008 of 11,008 ads received).
BA_SPLITS = [
    [  # private recruiter (pav) x temp agency (zeitarbeit)
        {"pav": "false", "zeitarbeit": "false"},
        {"pav": "true", "zeitarbeit": "false"},
        {"pav": "false", "zeitarbeit": "true"},
        {"pav": "true", "zeitarbeit": "true"},
    ],
    [{"befristung": b} for b in (1, 2, 3)],  # fixed-term / permanent / not stated
]

# --- Arbeitnow ---------------------------------------------------------------------------------
ARBEITNOW_URL = "https://www.arbeitnow.com/api/job-board-api"
ARBEITNOW_PAUSE_S = 1.5  # Cloudflare in front; HamburgStudentJobs uses the same pace

# --- Company career pages (from HamburgStudentJobs, 2026-12-18; Workday left out) --------------
COMPANIES = [
    ("smartrecruiters", "aboutyougmbh", "ABOUT YOU"),
    ("smartrecruiters", "vattenfall", "Vattenfall"),
    ("greenhouse", "freenow", "FREENOW"),
    ("greenhouse", "moia", "MOIA"),
    ("greenhouse", "appinio", "Appinio"),
    ("greenhouse", "dept", "DEPT"),
    ("greenhouse", "sumup", "SumUp"),
    ("greenhouse", "hellofresh", "HelloFresh"),
    ("greenhouse", "raisin", "Raisin"),
    ("greenhouse", "scout24", "Scout24"),
    ("greenhouse", "mongodb", "MongoDB"),
    ("greenhouse", "ogilvy", "Ogilvy"),
    ("ashby", "statista", "Statista"),
    ("ashby", "enpal", "Enpal"),
    ("ashby", "thoughtworks", "Thoughtworks"),
    ("ashby", "adjoe", "adjoe"),
    ("lever", "netlight", "Netlight"),
    ("personio", "1komma5grad", "1KOMMA5°"),
    ("personio", "bigpoint", "Bigpoint"),
    ("personio", "metergrid", "metergrid"),
    ("personio", "snocks", "SNOCKS"),
    ("personio", "closed", "CLOSED"),
    ("personio", "infiniteroots", "infinite roots"),
    ("personio", "lemundo", "Lemundo"),
    ("personio", "natsana", "Natsana"),
    ("personio", "hvv", "hvv"),
]
ATS_PAUSE_S = 0.5

# --- Adzuna (summary calls only) ---------------------------------------------------------------
ADZUNA_URL = "https://api.adzuna.com/v1/api/jobs/de"
# Free plan 250 calls/day, 2,500/month - shared with HamburgStudentJobs (~13/day).
ADZUNA_MAX_CALLS = 40
