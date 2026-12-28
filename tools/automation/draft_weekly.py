#!/usr/bin/env python3
"""Create a review-only weekly revision/test from the week's committed daily files."""
import argparse, datetime as dt, json, os, sys
from zoneinfo import ZoneInfo
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from draft_current_affairs import openai_json

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--week", help="ISO week id YYYY-Www; defaults to the current India week")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    today = dt.datetime.now(ZoneInfo("Asia/Kolkata")).date()
    iso = today.isocalendar()
    wid = a.week or f"{iso.year}-W{iso.week:02d}"
    year, week = wid.split("-W")
    monday = dt.date.fromisocalendar(int(year), int(week), 1)
    days = [monday + dt.timedelta(days=i) for i in range(7)]
    records, missing = [], []
    for day in days:
        path = os.path.join("cad", day.isoformat() + ".json")
        if not os.path.isfile(path):
            missing.append(day.isoformat()); continue
        data = json.load(open(path, encoding="utf-8"))
        if data.get("date") != day.isoformat():
            raise SystemExit(f"Date mismatch in {path}")
        morning_path = os.path.join("days", day.isoformat() + ".json")
        morning = []
        if os.path.isfile(morning_path):
            morning_data = json.load(open(morning_path, encoding="utf-8"))
            if morning_data.get("date") != day.isoformat():
                raise SystemExit(f"Date mismatch in {morning_path}")
            morning = [x for x in morning_data.get("items", []) if x.get("kind") == "article"]
        records.append({"date": day.isoformat(), "day": data.get("day"), "items": data.get("items", []), "morning_articles": morning})
    # Do not silently create a partial weekly test: all seven daily editions are required.
    if missing:
        raise SystemExit("Weekly generation stopped; missing committed daily files: " + ", ".join(missing))
    if sum(len(x["items"]) for x in records) < 20:
        raise SystemExit("Insufficient weekly coverage; need at least 20 daily topics.")
    prompt = f"""Create the Sulabham APPSC weekly revision JSON for ISO week {wid}.
Return exactly this schema: {{"id":"{wid}","rev":[4-10 objects {{"en":"...","te":"..."}}],"test":[25 questions]}}.
Each question: {{"topic":"a source item id","q":{{"en":"...","te":"..."}},"st":[optional bilingual statements],"o":[four bilingual options],"a":integer 0-3,"why":{{"en":"...","te":"..."}}}}.
Follow tools/CONTENT_STANDARD.md and tools/cad/README.md. Group 2 first, Group 1 support; AP topics receive priority.
Questions must be new angles, not copied from daily quizzes. Use mostly statement-based, match, chronology, incorrect-statement and application formats. Spread correct answers across a-d, keep options plausible, explain the answer and trap. No invented facts. Return an error object if the source material cannot support 25 sound questions.
Use only the following committed daily source data; source facts must remain faithful:
{json.dumps(records, ensure_ascii=False)}"""
    key = os.environ.get("OPENAI_API_KEY")
    if not key: raise SystemExit("Missing OPENAI_API_KEY Actions secret.")
    result = openai_json(prompt, records, key)
    if result.get("error"): raise SystemExit("Weekly draft stopped: " + str(result.get("reason", result["error"])))
    if result.get("id") != wid: raise SystemExit("Generated weekly id mismatch.")
    if not 4 <= len(result.get("rev", [])) <= 10: raise SystemExit("Weekly revision must contain 4-10 points.")
    if len(result.get("test", [])) != 25: raise SystemExit("Weekly test must contain exactly 25 questions.")
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f: json.dump(result, f, ensure_ascii=False, indent=2)
    print(f"Weekly draft saved for {wid}; no repository files were changed.")

if __name__ == "__main__": main()
