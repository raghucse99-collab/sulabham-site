#!/usr/bin/env python3
"""Research-backed content drafting for Sulabham. Drafts only; validators remain the gate."""
import argparse
import datetime as dt
import difflib
import json
import os
import re
import urllib.error
import urllib.request
from zoneinfo import ZoneInfo

API_TAVILY = "https://api.tavily.com/search"
API_GEMINI = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent"
API_GEMINI_FALLBACK = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash:generateContent"


def post_json(url, payload, headers):
    """POST JSON with bounded retries for transient provider/network failures."""
    retryable_statuses = {408, 429, 500, 502, 503, 504}
    max_attempts = 4
    last_error = None
    for attempt in range(1, max_attempts + 1):
        req = urllib.request.Request(
            url, data=json.dumps(payload).encode("utf-8"),
            headers={**headers, "Content-Type": "application/json"}
        )
        try:
            with urllib.request.urlopen(req, timeout=90) as res:
                return json.loads(res.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace")[:1200]
            last_error = RuntimeError(f"API request failed ({exc.code}): {body}")
            if exc.code not in retryable_statuses or attempt == max_attempts:
                raise last_error from exc
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            last_error = RuntimeError(f"Temporary API network failure: {exc}")
            if attempt == max_attempts:
                raise last_error from exc
        # Bounded exponential backoff: 5s, 10s, 20s.
        delay = 5 * (2 ** (attempt - 1))
        print(f"Temporary API failure; retrying in {delay}s (attempt {attempt + 1}/{max_attempts}).")
        import time
        time.sleep(delay)
    raise last_error or RuntimeError("API request failed after retries.")


def research(query, key):
    result = post_json(API_TAVILY, {
        "api_key": key, "query": query, "search_depth": "advanced",
        "max_results": 5, "include_answer": False,
        "include_raw_content": True, "include_images": False
    }, {})
    items = []
    for hit in result.get("results", []):
        url = hit.get("url", "")
        raw = hit.get("raw_content") or hit.get("content") or ""
        if url.startswith("https://") and raw.strip():
            items.append({"title": hit.get("title", ""), "url": url,
                          "content": raw[:4500],
                          "published_date": hit.get("published_date")})
    return items


def gemini_json(prompt, sources, key):
    instructions = (
        "You are Sulabham's APPSC exam editorial assistant. Use ONLY supplied source extracts. "
        "Never invent facts, dates, statistics, themes or citations. If evidence is insufficient, "
        "return a small JSON error object with reason. All required bilingual fields must be JSON "
        "objects containing nonempty en and te strings. Return one complete valid JSON object only. "
        "Keep prose concise while satisfying every requested count and field. Do not use markdown."
    )
    payload = {
        "systemInstruction": {"parts": [{"text": instructions}]},
        "contents": [{"role": "user", "parts": [{"text": prompt + "\n\nSOURCE EXTRACTS:\n" +
                    json.dumps(sources, ensure_ascii=False)}]}],
        "generationConfig": {"responseMimeType": "application/json", "maxOutputTokens": 24000}
    }
    try:
        result = post_json(API_GEMINI, payload, {"x-goog-api-key": key})
    except RuntimeError as exc:
        # Switch models only after the primary model exhausts its bounded 503 retries.
        if "503" not in str(exc) and "UNAVAILABLE" not in str(exc):
            raise
        print("Primary Gemini model remains unavailable; trying Gemini 3.8 Flash.")
        result = post_json(API_GEMINI_FALLBACK, payload, {"x-goog-api-key": key})
    candidates = result.get("candidates", [])
    if not candidates:
        raise RuntimeError("Gemini returned no candidate text; check quota and safety feedback.")
    candidate = candidates[0]
    parts = candidate.get("content", {}).get("parts", [])
    text = "\n".join(part.get("text", "") for part in parts if part.get("text")).strip()
    if not text:
        raise RuntimeError("Gemini returned no structured text.")
    text = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError as first_error:
        # One syntax-only repair pass: preserve all facts and wording, fix JSON structure only.
        repair_payload = {
            "systemInstruction": {"parts": [{"text":
                "You are a strict JSON syntax repair tool. Return exactly one valid JSON object. "
                "Preserve every value, fact, URL, English sentence and Telugu sentence exactly. "
                "Do not add, remove, summarize, translate or invent content. Repair only syntax, "
                "quotes, commas, brackets and escaping. No markdown fences or commentary."}]},
            "contents": [{"role": "user", "parts": [{"text":
                "Repair this malformed JSON without changing its content:\\n" + text}]}],
            "generationConfig": {"responseMimeType": "application/json", "maxOutputTokens": 24000}
        }
        repaired = post_json(API_GEMINI, repair_payload, {"x-goog-api-key": key})
        repaired_candidates = repaired.get("candidates", [])
        repaired_parts = repaired_candidates[0].get("content", {}).get("parts", []) if repaired_candidates else []
        repaired_text = "\\n".join(p.get("text", "") for p in repaired_parts if p.get("text")).strip()
        repaired_text = re.sub(r"^\\s*```(?:json)?\\s*|\\s*```$", "", repaired_text)
        try:
            return json.loads(repaired_text)
        except json.JSONDecodeError as exc:
            reason = candidate.get("finishReason", "unknown")
            raise RuntimeError(
                f"Gemini returned malformed JSON after one syntax-repair attempt "
                f"(finishReason={reason}, original line={first_error.lineno}, repair line={exc.lineno})."
            ) from exc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", choices=("morning", "evening"), required=True)
    ap.add_argument("--date", default=dt.datetime.now(ZoneInfo("Asia/Kolkata")).date().isoformat())
    ap.add_argument("--out", required=True)
    ap.add_argument("--replace-existing", action="store_true", help="Allow an explicitly requested manual regeneration of an existing edition.")
    args = ap.parse_args()
    tavily = os.environ.get("TAVILY_API_KEY")
    gemini = os.environ.get("GEMINI_API_KEY")
    if not tavily or not gemini:
        raise SystemExit("Missing GEMINI_API_KEY or TAVILY_API_KEY Actions secret.")
    day = dt.date.fromisoformat(args.date)
    existing_path = os.path.join("days" if args.task == "morning" else "cad", args.date + ".json")
    if os.path.exists(existing_path) and not args.replace_existing:
        raise SystemExit(f"Existing edition found at {existing_path}; refusing to overwrite it. Use --replace-existing only for an intentional manual regeneration.")
    if args.task == "evening":
        queries = [
            f"Andhra Pradesh government policy scheme news {day.isoformat()}",
            f"India government polity Supreme Court RBI economy news {day.isoformat()}",
            f"India environment science technology international relations news {day.isoformat()}",
            f"India official reports indices appointments awards major sports news {day.isoformat()}"
        ]
        prompt = """Create a draft Sulabham evening current-affairs JSON for DATE.
Follow tools/cad/README.md and tools/CONTENT_STANDARD.md. Return date, day:{en,te}, items (6-12, target 8-10), quiz (exactly 10).
Each item: unique id; cat from ap,polity,economy,schemes,reports,ir,science,env,defence,health,awards,sports,days;
title:{en,te}; pts: 2-5 concise bilingual objects; optional facts as bilingual key/value pairs; exam:{en,te};
pics using supported daily README visual types; refs:[{t,u}] with exact supplied https URLs.
All claims must be supported by extracts; AP topics first. Quiz: topic=item id, q:{en,te}, st:[{en,te}],
o:[four {en,te}], a: integer 0-3, why:{en,te}. Original APPSC-pattern questions; spread answers a-d.
If fewer than 6 distinct items are supported, return an error object rather than padding or inventing.""".replace("DATE", day.isoformat())
    else:
        queries = [
            f"Andhra Pradesh important news government schemes policy {day.isoformat()}",
            f"India important days anniversaries born died on {day.strftime('%B %d')} official theme {day.year}",
            f"India explained current affairs polity economy environment science {day.isoformat()}",
            f"APPSC relevant India international relations reports judgments {day.isoformat()}"
        ]
        prompt = """Create a draft Sulabham morning Today JSON for DATE.
Follow tools/daily/README.md and tools/CONTENT_STANDARD.md. Return date, day:{en,te},
words (exactly 5 objects {w,en,te,ex,topic}), items (exactly 5: 2 kind=day and 3 kind=article), quiz (exactly 10).
Each item: id, kind, color (dark hex), icon (one of sirsyed,poverty,food,ghats,unsc,oci,law,rocket,trophy,rupee,leaf,shield,calendar),
mcq:{q:{en,te},st:[{en,te}],o:[four {en,te}],a:0-3,why:{en,te}},
tag:{en,te}, title:{en,te}, line:{en,te},
easy: array of 2-3 objects each exactly {en:"English paragraph",te:"Telugu paragraph"},
facts: array of 4-7 two-element arrays, each [ {en:fact label English,te:fact label Telugu}, {en:fact value English,te:fact value Telugu} ], matching the validator's [bilingual key, bilingual value] structure; refs:[{t,u}] exact supplied https URLs,
pics: include at least one picture object per item. To guarantee the exact schema, use ONLY type="flow" and this exact structure: {"type":"flow","h":{"en":"Short process heading","te":"చిన్న శీర్షిక"},"items":[{"i":"🌱","t":{"en":"Bilingual step text","te":"దశ వివరణ"}},{"i":"💧","t":{"en":"Bilingual step text","te":"దశ వివరణ"}}]}. Each flow must have 2-4 items. Every item MUST contain both "i" (one emoji) and "t" ({en,te}). Do not use timeline, bars, compare, dots, map, mindmap or any other picture type in this draft. Do not omit "t".
Include trap:{en,te}, tip:{en,te}, mains:{en,te}, src:{en,te} when supported.
Every word topic and quiz topic must match an item id. Quiz: topic, q:{en,te}, st:[{en,te}],
o:[four {en,te}], a: integer 0-3, why:{en,te}. Use original statement/application questions,
explain answer and trap, spread answers a-d. Keep every explanation concise. Never invent.
If sources cannot support the full edition, return an error object rather than padding.""".replace("DATE", day.isoformat())
    sources = []
    for query in queries:
        sources.extend(research(query, tavily))
    unique = {source["url"]: source for source in sources}
    if len(unique) < 5:
        raise SystemExit("Not enough source pages with retrieved content; stopping without a draft.")
    draft = gemini_json(prompt, list(unique.values())[:16], gemini)
    if draft.get("error"):
        raise SystemExit("Draft stopped safely: " + draft.get("reason", draft["error"]))
    if draft.get("date") != args.date:
        raise SystemExit("Generated date does not match requested date.")
    # Resolve invalid model-generated word topics only when a clear textual match exists.
    if args.task == "morning" and isinstance(draft.get("items"), list):
        items = draft["items"]
        valid_ids = {str(item.get("id", "")) for item in items}
        for index, word in enumerate(draft.get("words", [])):
            topic = str(word.get("topic", "")).strip()
            if topic in valid_ids:
                continue
            topic_norm = re.sub(r"[^a-z0-9]+", " ", topic.lower()).strip()
            scored = []
            for item in items:
                item_id = str(item.get("id", ""))
                labels = [item_id]
                for field in ("title", "tag", "line"):
                    value = item.get(field, {})
                    if isinstance(value, dict):
                        labels.extend(str(value.get(lang, "")) for lang in ("en", "te"))
                    elif isinstance(value, str):
                        labels.append(value)
                normalized = [re.sub(r"[^a-z0-9]+", " ", x.lower()).strip()
                              for x in labels if x]
                score = max((difflib.SequenceMatcher(None, topic_norm, x).ratio()
                             for x in normalized if x), default=0)
                if topic_norm and any(topic_norm in x or x in topic_norm
                                      for x in normalized if x):
                    score = max(score, 0.85)
                scored.append((score, item_id))
            scored.sort(reverse=True)
            if scored and scored[0][0] >= 0.55 and (len(scored) == 1 or scored[0][0] - scored[1][0] >= 0.08):
                print(f"Resolved words[{index}] topic {topic!r} to item {scored[0][1]!r}.")
                word["topic"] = scored[0][1]
            else:
                raise SystemExit(f"Word {index + 1} topic {topic!r} does not clearly match an item ID; stopping rather than attaching it to an unrelated topic.")
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(draft, f, ensure_ascii=False, indent=2)
    print(f"Draft saved to {args.out}; it has not been published.")


if __name__ == "__main__":
    main()
