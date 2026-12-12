"""Decides WHO gets each announcement. Edit ROUTES to match your campus."""
import re

# category -> recipients. Replace with real addresses / mailing lists.
ROUTES: dict[str, list[str]] = {
    "Exam":       ["exam-cell@college.example"],
    "Fees":       ["accounts@college.example"],
    "Placement":  ["placement-cell@college.example"],
    "Assignment": [],
    "Club":       ["clubs@college.example"],
    "Event":      ["events@college.example"],
    "Holiday":    [],
    "Other":      [],
}

# department tag in the audience string -> department list
DEPT_LISTS: dict[str, str] = {
    "CSE": "cse-students@college.example",
    "ECE": "ece-students@college.example",
    "EEE": "eee-students@college.example",
    "MECH": "mech-students@college.example",
    "IT": "it-students@college.example",
    "CIVIL": "civil-students@college.example",
}
ALL_STUDENTS = "all-students@college.example"
ESCALATION = "hod-office@college.example"  # high-priority items are also copied here


def route(category: str, priority: str, audience: str) -> dict:
    to: list[str] = []
    depts = [d for d in DEPT_LISTS if re.search(rf"\b{d}\b", audience or "", re.I)]
    to += [DEPT_LISTS[d] for d in depts]
    if not depts:
        to.append(ALL_STUDENTS)
    cc = list(ROUTES.get(category, []))
    if priority == "high":
        cc.append(ESCALATION)
    dedup = lambda xs: list(dict.fromkeys(xs))
    return {"to": dedup(to), "cc": [c for c in dedup(cc) if c not in to]}
