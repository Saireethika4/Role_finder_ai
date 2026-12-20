"""Generate SQL for manually selected verified records. No remote connection."""
import argparse
from datetime import date
import json
from urllib.request import urlopen


def literal(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 255:
        raise ValueError("Check the selected profile for missing or long fields")
    return "E'" + value.replace(chr(92), chr(92) * 2).replace("'", "''") + "'"


def selected_sql(person):
    if person["verification_status"] != "verified" or person["is_duplicate"]:
        raise ValueError("Only verified non-duplicate profiles can be selected")
    fields = [person[key] for key in ("name", "company_name", "actual_title")]
    checked = date.fromisoformat(person["checked_date"][:10])
    values = ", ".join(literal(field) for field in fields)
    return f"""INSERT INTO role_finder.directory
(name, company_name, actual_title, checked_date, published)
SELECT {values}, DATE '{checked}', true
WHERE NOT EXISTS (
  SELECT 1 FROM role_finder.directory
  WHERE (name, company_name, actual_title) = ({values}) AND published
);"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ids", nargs="*", type=int)
    args = parser.parse_args()
    with urlopen("http://127.0.0.1:8501/results", timeout=10) as response:
        people = {p["id"]: p for p in json.load(response)["people"]
                  if p["verification_status"] == "verified" and not p["is_duplicate"]}
    if not args.ids:
        for key, p in people.items():
            print(key, p["name"], p["company_name"], p["actual_title"])
    elif not set(args.ids).issubset(people):
        parser.error("Choose only listed verified IDs")
    else:
        statements = [selected_sql(people[key]) for key in dict.fromkeys(args.ids)]
        print("BEGIN;", *statements, "COMMIT;", sep=chr(10))
