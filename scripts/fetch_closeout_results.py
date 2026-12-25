"""Fetch observed 2026 closeout classifications and final standings from Jolpica.

This archive is deliberately separate from the telemetry fingerprint store.
"""
import json
from datetime import datetime, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://api.jolpi.ca/ergast/f1/2026"
TARGET = ROOT / "store" / "2026_closeout_results.json"
ROUNDS = {21: "LasVegas", 22: "Qatar", 23: "AbuDhabi"}


def fetch(path):
    response = requests.get(f"{BASE}/{path}.json", params={"limit": 100}, timeout=30)
    response.raise_for_status()
    return response.json()["MRData"]


def driver(row):
    d = row["Driver"]
    return {"code": d["code"], "name": f"{d['givenName']} {d['familyName']}"}


def standings(kind):
    lists = fetch(kind + "Standings")["StandingsTable"]["StandingsLists"]
    if len(lists) != 1 or int(lists[0]["round"]) != 23:
        raise ValueError("Expected final round 23 standings")
    rows = lists[0]["DriverStandings" if kind == "driver" else "ConstructorStandings"]
    output = []
    for row in rows:
        common = {"pos": int(row["position"]), "points": float(row["points"]), "wins": int(row["wins"])}
        if kind == "driver":
            output.append({**common, **driver(row), "team": row["Constructors"][-1]["name"]})
        else:
            output.append({**common, "team": row["Constructor"]["name"]})
    return output


def build():
    rounds = {}
    for number, circuit in ROUNDS.items():
        data = {"circuit": circuit, "sessions": {}}
        for session, endpoint, key in [("Q", "qualifying", "QualifyingResults"), ("R", "results", "Results")]:
            races = fetch(f"{number}/{endpoint}")["RaceTable"]["Races"]
            if len(races) != 1 or int(races[0]["round"]) != number:
                raise ValueError(f"Incorrect race for R{number} {session}")
            race = races[0]
            rows = []
            for row in race[key]:
                item = {"pos": int(row["position"]), **driver(row), "team": row["Constructor"]["name"]}
                if session == "Q":
                    item.update({q: row.get(q) for q in ("Q1", "Q2", "Q3")})
                else:
                    item.update(grid=int(row["grid"]), laps=int(row["laps"]), points=float(row["points"]),
                                status=row["status"], time=row.get("Time", {}).get("time"))
                rows.append(item)
            if len(rows) != 22 or len({r["code"] for r in rows}) != 22:
                raise ValueError(f"Incomplete or duplicated R{number} {session} classification")
            if set(r["pos"] for r in rows) != set(range(1, 23)):
                raise ValueError(f"Unexpected positions in R{number} {session}")
            data["date"] = race["date"]
            data["sessions"][session] = {"source": f"{BASE}/{number}/{endpoint}.json", "rows": rows}
        rounds[str(number)] = data
    drivers, constructors = standings("driver"), standings("constructor")
    final_teams = {row["code"]: row["team"] for row in rounds["23"]["sessions"]["R"]["rows"]}
    for row in drivers:
        # Jolpica may list multiple constructors in non-chronological order.
        row["team"] = final_teams.get(row["code"], row["team"])
    if len(drivers) < 22 or len(constructors) != 11:
        raise ValueError("Incomplete final standings")
    return {"year": 2026, "final_round": 23, "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "source": BASE, "rounds": rounds, "driver_standings": drivers, "constructor_standings": constructors}


if __name__ == "__main__":
    data = build()
    temp = TARGET.with_suffix(".tmp")
    temp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temp.replace(TARGET)
    print(f"Wrote {TARGET}: 6 classifications, final standings")
