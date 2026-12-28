#!/usr/bin/env python3
"""Research-backed content drafting for Sulabham. Does not publish or commit anything.

The script gathers source material with Tavily, asks Gemini for a JSON draft, and
writes it only to a local output file. Existing site validators remain the gate.
"""
import argparse
import datetime as dt
import json
import os
import re
import urllib.error
import urllib.request
from zoneinfo import ZoneInfo

API_TAVILY = "https://api.tavily.com/search"
# Gemini 2.5 Flash is deprecated for new projects; use the current Flash-Lite model.
API_GEMINI = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent"

def post_json(url, payload, headers):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={**headers, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=90) as res:
            return json.loads(res.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")[:1200]
        raise RuntimeError(f"API request failed ({exc.code}): {body}") from exc

def research(query, key):
    result = post_json(API_TAVILY, {
        "api_key": key, "query": query, "search_depth": "advanced",
        "max_results": 6, "include_answer": False,
        "include_raw_content": True, "include_images": False
    }, {})
    items = []
    for hit in result.get("results", []):
        url = hit.get("url", "")
        raw = hit.get("raw_content") or hit.get("content") or ""
        if url.startswith("https://") and raw.strip():
            items.append({"title": hit.get("title", ""), "url": url, "content": raw[:9000], "published_date": hit.get("published_date")})
    return items

def gemini_json(prompt, sources, key):
    instructions = (
        "You are the research and editorial assistant for Sulabham, an Andhra Pradesh "
        "exam-learning website. Use ONLY the source extracts provided. Do not infer missing "
        "facts, dates, statistics, quotations or official themes. If evidence is insufficient, "
        "return an error object with reason. All text must be bilingual English and natural Telugu "
        "with identical meaning. Every reference URL must exactly match a supplied source URL. "
        "Return valid JSON only, no markdown."
    )
    payload = {
        "systemInstruction": {"parts": [{"text": instructions}]},
        "contents": [{"role": "user", "parts": [{"text": prompt + "\n\nSOURCE EXTRACTS:\n" + json.dumps(sources, ensure_ascii=False)}]}],
        "generationConfig": {"responseMimeType": "application/json", "maxOutputTokens": 14000}
    }
    result = post_json(API_GEMINI, payload, {"x-goog-api-key": key})
    candidates = result.get("candidates", [])
    if not candidates: raise RuntimeError("Gemini returned no candidate text; check API quota and safety feedback.")
    parts = candidates[0].get("content", {}).get("parts", [])
    text = "\n".join(part.get("text", "") for part in parts if part.get("text"))
    if not text: raise RuntimeError("Gemini returned no structured text.")
    text = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", text.strip())
    try: return json.loads(text)
    except json.JSONDecodeError as exc: raise RuntimeError("Gemini response was not valid JSON.") from exc

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", choices=("morning", "evening"), required=True)
    ap.add_argument("--date", default=dt.datetime.now(ZoneInfo("Asia/Kolkata")).date().isoformat())
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    tavily = os.environ.get("TAVILY_API_KEY")
    gemini = os.environ.get("GEMINI_API_KEY")
    if not tavily or not gemini: raise SystemExit("Missing GEMINI_API_KEY or TAVILY_API_KEY Actions secret.")
    day = dt.date.fromisoformat(args.date)
    existing_path = os.path.join("days" if args.task == "morning" else "cad", args.date + ".json")
    if os.path.exists(existing_path): raise SystemExit(f"Existing edition found at {existing_path}; refusing to overwrite it.")
    if args.task == "evening":
        queries = [f"Andhra Pradesh government policy scheme news {day.isoformat()}", f"India government polity Supreme Court RBI economy news {day.isoformat()}", f"India environment science technology international relations news {day.isoformat()}", f"India official reports indices appointments awards major sports news {day.isoformat()}"]
        prompt = """Create a draft Sulabham evening current-affairs JSON for DATE.
Follow tools/cad/README.md and tools/CONTENT_STANDARD.md exactly. Return date, day:{en,te}, items (6-12, target 8-10), and quiz (exactly 10).
Each item: unique id; cat from ap,polity,economy,schemes,reports,ir,science,env,defence,health,awards,sports,days;
title:{en,te}; pts: 2-5 bilingual objects; optional facts as bilingual key/value pairs; exam:{en,te};
pics using supported daily README visual types and verified data; refs:[{t,u}] where u is the exact https URL of a retrieved source.
All claims must be supported by retrieved extracts; AP topics first. Quiz objects: topic=item id, q:{en,te},
st:[{en,te}], o:[four {en,te}], a: integer 0-3, why:{en,te}. Original APPSC-pattern questions only;
spread answers a-d and explain the correct answer and main trap. If fewer than 6 distinct items are supported,
return an error object rather than padding or inventing.""".replace("DATE", day.isoformat())
    else:
        queries = [f"Andhra Pradesh important news government schemes policy {day.isoformat()}", f"India important days anniversaries born died on {day.strftime('%B %d')} official theme {day.year}", f"India explained current affairs polity economy environment science {day.isoformat()}", f"APPSC relevant India international relations reports judgments {day.isoformat()}"]
        prompt = """Create a draft Sulabham morning Today JSON for DATE.
Follow tools/daily/README.md and tools/CONTENT_STANDARD.md exactly. Return date, day:{en,te},
words (exactly 5 objects {w,en,te,ex,topic}), items (exactly 5: 2 kind=day and 3 kind=article),
and quiz (exactly 10). Each item must include: id, kind, color (dark hex), icon (one of sirsyed,poverty,food,ghats,unsc,oci,law,rocket,trophy,rupee,leaf,shield,calendar), mcq:{q:{en,te},st:[{en,te}],o:[four {en,te}],a:0-3,why:{en,te}},
tag:{en,te}, title:{en,te}, line:{en,te}, easy (2-3 bilingual paragraphs), facts (4-7 bilingual key/value pairs),
refs:[{t,u}] with exact retrieved https URLs, and pics (at least one valid educational visual from daily README).
Include trap:{en,te}, tip:{en,te}, mains:{en,te}, src:{en,te} when supported. Every word topic and quiz topic
must match an item id. Quiz objects: topic, q:{en,te}, st:[{en,te}], o:[four {en,te}], a: integer 0-3,
why:{en,te}. Use original statement-based/application questions; explain the correct answer and trap; spread
answers a-d. Do not invent anniversaries, official themes, coordinates, statistics or previous-year questions.
If sources cannot support the full edition, return an error object rather than padding or inventing.""".replace("DATE", day.isoformat())
    sources=[]
    for query in queries: sources.extend(research(query,tavily))
    unique={}
    for source in sources: unique[source["url"]]=source
    if len(unique)<5: raise SystemExit("Not enough source pages with retrieved content; stopping without a draft.")
    draft=gemini_json(prompt,list(unique.values())[:24],gemini)
    if draft.get("error"): raise SystemExit("Draft stopped safely: "+draft.get("reason",draft["error"]))
    if draft.get("date") != args.date: raise SystemExit("Generated date does not match requested date.")
    # Verify the model's weekday labels against Python's deterministic calendar.
    expected_day_en = day.strftime("%A")
    expected_day_te = {
        "Monday": "సోమవారం", "Tuesday": "మంగళవారం", "Wednesday": "బుధవారం",
        "Thursday": "గురువారం", "Friday": "శుక్రవారం", "Saturday": "శనివారం",
        "Sunday": "ఆదివారం"
    }[expected_day_en]
    generated_day = draft.get("day")
    expected_en_label = f"{expected_day_en}, {day.strftime('%B')} {day.day}, {day.year}"
    if not isinstance(generated_day, dict) or generated_day.get("en", "").strip() != expected_en_label:
        received = generated_day.get("en") if isinstance(generated_day, dict) else None
        raise SystemExit(f"Generated English weekday/date mismatch: expected {expected_en_label!r}; received {received!r}.")
    if not generated_day.get("te", "").strip().startswith(expected_day_te):
        raise SystemExit(f"Generated Telugu weekday mismatch: expected {expected_day_te!r}; received {generated_day.get('te')!r}.")
    os.makedirs(os.path.dirname(os.path.abspath(args.out)),exist_ok=True)
    with open(args.out,"w",encoding="utf-8") as f: json.dump(draft,f,ensure_ascii=False,indent=2)
    print(f"Draft saved to {args.out}; it has not been published.")
if __name__ == "__main__": main()
