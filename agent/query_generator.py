"""
Generates targeted search queries for a company + role combination.
"""
from __future__ import annotations
from agent.job_planner import company_label


def generate_queries(company: str, role: str, role_variations: list[str]) -> list[str]:
    """
    Returns a list of search query strings, ordered from most to least specific.
    """
    brand = company_label(company)
    alternative = next((v for v in role_variations if v.casefold() != role.casefold()), role)
    queries = [f'site:linkedin.com/in "{company}" "{role}"',
               f'"{brand}" "{role}" team -site:linkedin.com',
               f'"{brand}" "{alternative}" LinkedIn',
               f'site:linkedin.com/in "{brand}" {alternative}',
               f'"{role}" at "{brand}" LinkedIn']

    # Primary variations
    for variation in role_variations[:3]:
        queries.append(f'"{company}" "{variation}" LinkedIn')
        queries.append(f'site:linkedin.com/in "{company}" "{variation}"')

    # Company official pages
    queries.append(f'{company} "{role}" leadership team')
    queries.append(f'{company} executive team "{role}"')
    queries.append(f'{company} management team site:{_company_domain(company)}')

    # News / press
    queries.append(f'{company} appoints "{role}"')
    queries.append(f'{company} new "{role}" appointed')

    # Remove duplicates while preserving order
    seen: set[str] = set()
    unique: list[str] = []
    for q in queries:
        if q not in seen:
            seen.add(q)
            unique.append(q)

    return unique


def _company_domain(company: str) -> str:
    """Best-guess domain for well-known companies."""
    domains = {
        "infosys": "infosys.com",
        "zoho": "zoho.com",
        "swiggy": "swiggy.com",
        "tcs": "tcs.com",
        "wipro": "wipro.com",
    }
    return domains.get(company.lower().split()[0], f"{company.lower().replace(' ', '')}.com")
