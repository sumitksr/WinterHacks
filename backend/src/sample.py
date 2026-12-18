"""Generate a realistic sample wedding: guests, tables and rules.

Run `python sample.py` to write ../../sample/guests.csv for the demo.
"""

from __future__ import annotations

import csv
import random
from pathlib import Path

SURNAMES = ["Sharma", "Verma", "Gupta", "Singh", "Kumar", "Agarwal", "Mehta", "Iyer", "Reddy", "Nair",
            "Joshi", "Patel", "Chopra", "Malhotra", "Bansal", "Saxena", "Mishra", "Pandey", "Yadav", "Rao"]
FIRST = ["Aarav", "Priya", "Rohan", "Ananya", "Vikram", "Sneha", "Arjun", "Kavya", "Rahul", "Meera",
         "Raj", "Suresh", "Pooja", "Amit", "Neha", "Karan", "Divya", "Sanjay", "Ritu", "Manoj"]
ELDER = ["Dadi", "Dada", "Nani", "Nana", "Bua", "Tauji", "Taiji", "Mausi"]


def make_wedding(n_guests: int = 400, n_tables: int = 42, capacity: int = 10, seed: int = 7):
    rng = random.Random(seed)
    guests, i, fam_no = [], 0, 0
    while i < n_guests:
        fam_no += 1
        family = f"{rng.choice(SURNAMES)} family {fam_no}"
        size = min(rng.choice([2, 3, 4, 4, 5, 6, 7]), n_guests - i)
        for k in range(size):
            i += 1
            elder = k == 0 and rng.random() < 0.45
            guests.append({
                "id": f"g{i}",
                "name": f"{rng.choice(ELDER)} {family.split()[0]}" if elder else f"{rng.choice(FIRST)} {family.split()[0]}",
                "family": family,
                "age_group": "elder" if elder else rng.choice(["adult", "adult", "adult", "child"]),
                "wheelchair": elder and rng.random() < 0.25,
            })
    tables = []
    for t in range(1, n_tables + 1):
        warmth = "warm" if t <= 12 else ("draughty" if t > n_tables - 8 else "normal")
        tables.append({"id": f"t{t}", "name": f"Table {t}", "capacity": capacity,
                       "warmth": warmth, "accessible": t % 4 == 1})
    # The two uncles who must not share a table.
    a, b = guests[10], guests[200]
    a["name"], b["name"] = "Raj Uncle", "Suresh Uncle"
    rules = [{"type": "apart", "guests": [a["id"], b["id"]]}]
    return guests, tables, rules


def write_csv(guests, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["name", "family", "age_group", "wheelchair"])
        w.writeheader()
        for g in guests:
            w.writerow({k: ("yes" if g[k] is True else "no" if g[k] is False else g[k]) for k in w.fieldnames})


if __name__ == "__main__":
    guests, tables, rules = make_wedding()
    out = Path(__file__).resolve().parents[2] / "sample" / "guests.csv"
    write_csv(guests, out)
    print(f"Wrote {len(guests)} guests to {out}")
