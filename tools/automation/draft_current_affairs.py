#!/usr/bin/env python3
"""Research-backed content drafting for Sulabham. Does not publish or commit anything.

The script gathers source material with Tavily, asks OpenAI for a JSON draft, and
writes it only to a local output file. Existing site validators remain the gate.
"""
import argparse
import datetime as dt
import json
import os
import re
import sys
import urllib.error
import urllib.request
from zoneinfo import ZoneInfo

API_TAVILY = "https://api.tavily.com/search"
API_OPENAI = "https://api.openai.com/v1/responses"

def post_json(url, payload, headers):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={**headers, "Content-Type":"application/json"})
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
            items.append({
                "title": hit.get("title", ""),
                "url": url,
                "content": raw[:9000],
                "published_date": hit.get("published_date")
            })
    return items

def openai_json(prompt, sources, key):
    instructions = (
        "You are the research and editorial assistant for Sulabham, an Andhra Pradesh "
        "exam-learning website. Use ONLY the source extracts provided. Do not infer missing "
        "facts, dates, statistics, quotations or official themes. If evidence is insufficient, "
        "return an error object with reason. All text must be bilingual English and natural Telugu "
        "with identical meaning. Every reference URL must exactly match a supplied source URL. "
        "Return valid JSON only, no markdown."
    )
    payload = {
        "model": "gpt-4.1-mini",
        "instructions": instructions,
        "input": prompt + "\n\nSOURCE EXTRACTS:\n" + json.dumps(sources, ensure_ascii=False),
        "max_output_tokens": 14000
    }
    result = post_json(API_OPENAI, payload, {"Authorization": "Bearer " + key})
    text = result.get("output_text")
    if not text:
        parts = []
        for block in result.get("output", []):
            for item in block.get("content", []):
                if item.get("type") == "output_text":
                    parts.append(item.get("text", ""))
        text = "\n".join(parts)
    if not text:
        raise RuntimeError("OpenAI returned no structured text.")
    text = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", text.strip())
    return json.loads(text)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", choices=("morning", "evening"), required=True)
    ap.add_argument("--date", default=dt.datetime.now(ZoneInfo("Asia/Kolkata")).date().isoformat())
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    tavily = os.environ.get("TAVILY_API_KEY")
    openai = os.environ.get("OPENAI_API_KEY")
    if not tavily or not openai:
        raise SystemExit("Missing TAVILY_API_KEY or OPENAI_API_KEY Actions secret.")
    day = dt.date.fromisoformat(args.date)
    existing_path = os.path.join("days" if args.task == "morning" else "cad", args.date + ".json")
    if os.path.exists(existing_path):
        raise SystemExit(f"Existing edition found at {existing_path}; refusing to overwrite it.")
    if args.task == "evening":
        queries = [
            f"Andhra Pradesh government policy scheme news {day.isoformat()}",
            f"India government polity Supreme Court RBI economy news {day.isoformat()}",
            f"India environment science technology international relations news {day.isoformat()}",
            f"India official reports indices appointments awards major sports news {day.isoformat()}"
        ]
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
        queries = [
            f"Andhra Pradesh important news government schemes policy {day.isoformat()}",
            f"India important days anniversaries born died on {day.strftime('%B %d')} official theme {day.year}",
            f"India explained current affairs polity economy environment science {day.isoformat()}",
            f"APPSC relevant India international relations reports judgments {day.isoformat()}"
        ]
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
If sources cannot support the full edition, return an error object rather than padding or inventing."""
    sources = []
    for query in queries:
        sources.extend(research(query, tavily))
    unique = {}
    for source in sources:
        unique[source["url"]] = source
    if len(unique) < 5:
        raise SystemExit("Not enough source pages with retrieved content; stopping without a draft.")
    draft = openai_json(prompt, list(unique.values())[:24], openai)
    if draft.get("error"):
        raise SystemExit("Draft stopped safely: " + draft.get("reason", draft["error"]))
    if draft.get("date") != args.date:
        raise SystemExit("Generated date does not match requested date.")
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(draft, f, ensure_ascii=False, indent=2)
    print(f"Draft saved to {args.out}; it has not been published.")

if __name__ == "__main__":
    main()
