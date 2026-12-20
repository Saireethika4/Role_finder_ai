"""
Job Planner.

Takes raw role and company inputs and produces a deduplicated list of
(company, role) task pairs. Normalises inputs and expands role synonyms
so the agent searches broadly.
"""
from __future__ import annotations

import re
from functools import lru_cache
from dataclasses import dataclass, field
from typing import List


# ── Role synonym expansion ─────────────────────────────────────────────────────

ROLE_EXPANSIONS: dict[str, list[str]] = {
    "hr": ["HR", "Human Resources", "HR Manager", "Human Resources Manager",
           "HR Executive", "Human Resources Executive", "HR Generalist", "HR Recruiter",
           "HR Specialist", "HR Business Partner", "HRBP", "Head of HR", "Head of Human Resources",
           "Human Resources Business Partner", "Human Resources Generalist", "Talent Acquisition",
           "People Operations", "Recruiter", "CHRO", "Chief Human Resources Officer"],
    "ceo": ["CEO", "Chief Executive Officer", "Managing Director"],
    "cto": ["CTO", "Chief Technology Officer", "Head of Technology", "Head of Engineering"],
    "cfo": ["CFO", "Chief Financial Officer", "Head of Finance", "Finance Director"],
    "coo": ["COO", "Chief Operating Officer", "Head of Operations"],
    "head of hr": ["Head of HR", "Head of Human Resources", "CHRO",
                    "Chief HR Officer", "VP HR", "HR Director"],
    "hr manager": ["HR Manager", "Human Resources Manager", "Manager HR",
                    "Manager Human Resources", "Senior HR Manager", "Human Resource Manager"],
    "hr business partner": ["HR Business Partner", "Human Resources Business Partner", "HRBP"],
    "marketing director": ["Marketing Director", "Director of Marketing",
                             "CMO", "Chief Marketing Officer", "Head of Marketing", "VP Marketing"],
}


def _normalise(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def expand_role(role: str) -> list[str]:
    """Return a list of title variations for a given role."""
    key = _normalise(role)
    if key in ("hr", "human resources", "human resource", "h.r."):
        return ROLE_EXPANSIONS["hr"].copy()
    variants = [re.sub(r"\s+", " ", role.strip())]
    if key in ROLE_EXPANSIONS:
        variants.extend(ROLE_EXPANSIONS[key])
    else:
        for group, aliases in ROLE_EXPANSIONS.items():
            if group != "hr" and key in {_normalise(v) for v in aliases}:
                variants.extend(aliases)
                break
    for short, full in [("HR", "Human Resources"), ("Sr", "Senior"), ("Jr", "Junior"),
                        ("VP", "Vice President"), ("IT", "Information Technology"),
                        ("QA", "Quality Assurance"), ("R&D", "Research and Development")]:
        for item in variants.copy():
            for old, new in [(short, full), (full, short)]:
                changed = re.sub(r"\b" + re.escape(old) + r"\b\.?", new, item, flags=re.I)
                if changed != item:
                    variants.append(changed)
    match = re.fullmatch(r"(.+?)\s+(manager|lead|director|head|executive|specialist)", key)
    if match:
        subject, rank = match.groups()
        variants.extend([f"{rank} of {subject}", f"{rank} {subject}"])
    return list(dict.fromkeys(variants))


def company_label(company: str) -> str:
    """Allow common legal suffixes to be absent in public profile headlines."""
    short = re.sub(r"(?:[,\s]+(?:private|pvt|limited|ltd|llc|incorporated|inc|plc|llp)\.?)+$",
                   "", company.strip(), flags=re.I)
    return short if len(short) >= 2 else company.strip()


def phrase(value: str) -> str:
    parts = re.split(r"[\s,|:/\-??]+", value.strip())
    return r"(?<!\w)" + r"[\s,|:/\-??]+".join(map(re.escape, parts)) + r"(?!\w)"


@lru_cache(maxsize=256)
def title_pattern(role: str):
    aliases = sorted(set(expand_role(role) + [role]), key=len, reverse=True)
    return re.compile("|".join(phrase(v) for v in aliases), re.I)


def normalise_company(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip())


@dataclass
class SearchTask:
    company: str
    requested_role: str
    role_variations: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.role_variations:
            self.role_variations = expand_role(self.requested_role)


class JobPlanner:
    """
    Creates deduplicated SearchTask objects from user input.
    """

    def plan(self, roles: list[str], companies: list[str]) -> list[SearchTask]:
        seen: set[str] = set()
        tasks: list[SearchTask] = []

        clean_companies = [normalise_company(c) for c in companies if c.strip()]
        clean_roles = [r.strip() for r in roles if r.strip()]

        # Deduplicate company names (case-insensitive)
        unique_companies: list[str] = []
        seen_companies: set[str] = set()
        for c in clean_companies:
            key = c.lower()
            if key not in seen_companies:
                seen_companies.add(key)
                unique_companies.append(c)

        for company in unique_companies:
            for role in clean_roles:
                key = f"{company.lower()}|{_normalise(role)}"
                if key not in seen:
                    seen.add(key)
                    tasks.append(SearchTask(company=company, requested_role=role))

        return tasks
