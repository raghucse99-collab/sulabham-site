#!/usr/bin/env python3
"""Research-backed content drafting for Sulabham. Drafts only; validators remain the gate."""
import argparse
import datetime as dt
import json
import os
import re
import urllib.error
import urllib.request
from zoneinfo import ZoneInfo

API_TAVILY = "https://api.tavily.com/search"
API_GEMINI = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent"
API_GEMINI_FALLBACKS = [
    "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash:generateContent",
    "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.6-flash:generateContent",
]


def post_json(url, payload, headers):
    """POST JSON with bounded retries for transient provider/network failures."""
    retryable_statuses = {408, 429, 500, 502, 503, 504}
    max_attempts = 3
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
        # Bounded exponential backoff for provider capacity spikes: 15s, then 30s.
        delay = 15 * (2 ** (attempt - 1))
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


def gemini_json(prompt, sources, key, compact_retry=False):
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
        "generationConfig": {"responseMimeType": "application/json", "maxOutputTokens": 30000}
    }
    result = None
    model_urls = [API_GEMINI, *API_GEMINI_FALLBACKS]
    for model_index, model_url in enumerate(model_urls):
        try:
            result = post_json(model_url, payload, {"x-goog-api-key": key})
            if model_index:
                print(f"Gemini fallback model {model_index} succeeded.")
            break
        except RuntimeError as exc:
            message = str(exc)
            capacity_error = any(token in message for token in ("503", "UNAVAILABLE", "429", "RESOURCE_EXHAUSTED", "Temporary API network failure", "timed out"))
            if not capacity_error or model_index == len(model_urls) - 1:
                raise
            print(f"Gemini model {model_index} unavailable after retries; trying next configured model.")
    if result is None:
        raise RuntimeError("All configured Gemini models were unavailable.")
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
    except json.JSONDecodeError as exc:
        reason = candidate.get("finishReason", "unknown")
        if reason == "MAX_TOKENS":
            if not compact_retry:
                print("Gemini response hit MAX_TOKENS; retrying once with compact source extracts while preserving the required JSON schema and editorial depth.")
                compact_sources = [
                    {**source, "content": (source.get("content") or "")[:2200]}
                    for source in sources[:10]
                ]
                compact_prompt = prompt + """

COMPACT RETRY INSTRUCTION:
Return the complete required JSON object, not a partial response. Preserve every required item,
word and quiz count, bilingual English/Telugu fields, statement-based APPSC difficulty, and schema.
Reduce only verbosity: keep paragraphs focused, quiz explanations concise, and facts to the strongest
verified points. Do not omit required fields, invent content, or use placeholders.
"""
                return gemini_json(compact_prompt, compact_sources, key, compact_retry=True)
            raise RuntimeError("Gemini output exceeded the token limit on both the standard and compact attempts.") from exc
        # A malformed response can be truncated or contain invalid quoting even when
        # Gemini reports STOP. Retry once with a smaller source bundle before repair.
        if not compact_retry:
            print(
                f"Gemini returned malformed JSON (line={exc.lineno}, column={exc.colno}); "
                "retrying once with compact source extracts."
            )
            compact_sources = [
                {**source, "content": (source.get("content") or "")[:1800]}
                for source in sources[:8]
            ]
            compact_prompt = prompt + """

JSON RECOVERY RETRY:
Return exactly one complete, syntactically valid JSON object matching the entire requested schema.
Do not add markdown fences, comments, trailing commas, or explanatory text outside JSON.
Keep all required counts and bilingual English/Telugu fields. Shorten wording only; do not omit
required fields or invent facts. Use only the supplied source extracts.
"""
            return gemini_json(compact_prompt, compact_sources, key, compact_retry=True)

        # Repair syntax only; downstream schema/content validators remain mandatory.
        try:
            from json_repair import loads as repair_json
            repaired = repair_json(text, return_objects=True)
            if isinstance(repaired, dict):
                print(f"Gemini JSON syntax repaired (original line={exc.lineno}, column={exc.colno}); continuing to strict edition validation.")
                return repaired
        except Exception as repair_exc:
            print(f"JSON repair could not recover the response: {type(repair_exc).__name__}.")
        raise RuntimeError(f"Gemini returned malformed JSON after compact retry and repair (finishReason={reason}, line={exc.lineno}, column={exc.colno}).") from exc



def balance_quiz_answer_positions(draft, task, edition_date):
    """Move each verified correct option to a balanced, date-seeded position.

    The option texts are rotated as complete bilingual objects, so the correct
    answer remains the same proposition. The saved answer index is updated with
    the rotation. Existing published editions are never touched by this helper.
    """
    import hashlib
    import random

    quiz = draft.get("quiz")
    if not isinstance(quiz, list) or len(quiz) != 10:
        raise SystemExit("Quiz answer-position check failed: expected exactly 10 questions.")

    positions = [0, 1, 2, 3, 0, 1, 2, 3, 0, 1]
    seed_text = f"sulabham-answer-positions:{task}:{edition_date}"
    seed = int(hashlib.sha256(seed_text.encode("utf-8")).hexdigest()[:16], 16)
    random.Random(seed).shuffle(positions)

    for index, question in enumerate(quiz):
        if not isinstance(question, dict):
            raise SystemExit(f"Quiz answer-position check failed: question {index + 1} is not an object.")
        options = question.get("o")
        answer = question.get("a")
        if (not isinstance(options, list) or len(options) != 4 or
                not isinstance(answer, int) or isinstance(answer, bool) or not 0 <= answer < 4):
            raise SystemExit(f"Quiz answer-position check failed: question {index + 1} has invalid options/answer.")
        for option_index, option in enumerate(options):
            if (not isinstance(option, dict) or
                    not isinstance(option.get("en"), str) or not option["en"].strip() or
                    not isinstance(option.get("te"), str) or not option["te"].strip()):
                raise SystemExit(
                    f"Quiz answer-position check failed: question {index + 1}, "
                    f"option {option_index + 1} is not complete bilingual text."
                )

        target = positions[index]
        # A left rotation by (old answer - target) moves the same correct
        # bilingual option to target without changing any option's wording.
        shift = (answer - target) % 4
        if shift:
            question["o"] = options[shift:] + options[:shift]
        question["a"] = target

    counts = [sum(1 for q in quiz if q["a"] == position) for position in range(4)]
    if max(counts) - min(counts) > 1 or max(counts) > 3:
        raise SystemExit(f"Quiz answer-position check failed: unbalanced distribution {counts}.")
    print("Quiz correct-answer positions balanced across a-d: " +
          ", ".join(f"{chr(65 + i)}={count}" for i, count in enumerate(counts)))



def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", choices=("morning", "evening"), required=True)
    ap.add_argument("--date", default=dt.datetime.now(ZoneInfo("Asia/Kolkata")).date().isoformat())
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    tavily = os.environ.get("TAVILY_API_KEY")
    gemini = os.environ.get("GEMINI_API_KEY")
    if not tavily or not gemini:
        raise SystemExit("Missing GEMINI_API_KEY or TAVILY_API_KEY Actions secret.")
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
Follow tools/cad/README.md and tools/CONTENT_STANDARD.md. Return date, day:{en,te}, items (6-12, target 8-10), quiz (exactly 10).
Each item: unique id; cat from ap,polity,economy,schemes,reports,ir,science,env,defence,health,awards,sports,days;
title:{en,te}; pts: 2-5 concise bilingual objects; optional facts must be an array of two-element arrays [[{en,te},{en,te}], ...]. Every English AND Telugu value must be nonempty. If you cannot provide a complete bilingual fact pair, OMIT that fact; if no complete pairs are supported, OMIT the entire facts field. Never emit partial, one-language, string, or malformed facts; exam:{en,te};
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
words (exactly 5 objects {w,en,te,ex,ex_te,topic}; ex is a natural English example sentence and ex_te is its accurate Telugu translation), items (exactly 5: 2 kind=day and 3 kind=article), quiz (exactly 10).
Each item: id, kind, color (dark hex), icon (one of sirsyed,poverty,food,ghats,unsc,oci,law,rocket,trophy,rupee,leaf,shield,calendar),
mcq:{q:{en,te},st:[{en,te}],o:[four {en,te}],a:0-3,why:{en,te}},
tag:{en,te}, title:{en,te}, line:{en,te},
easy: array of 2-3 objects each exactly {en:"English paragraph",te:"Telugu paragraph"},
facts: array of 4-7 two-element arrays, each [ {en:fact label English,te:fact label Telugu}, {en:fact value English,te:fact value Telugu} ], matching the validator's [bilingual key, bilingual value] structure; refs:[{t,u}] exact supplied https URLs,
pics: an array containing at least one OBJECT (never a string). Use this exact valid flow shape: [{"type":"flow","h":{"en":"Process title","te":"ప్రక్రియ శీర్షిక"},"items":[{"i":"🌱","t":{"en":"Step one","te":"మొదటి దశ"}},{"i":"💧","t":{"en":"Step two","te":"రెండవ దశ"}}]}]. For reliability, use ONLY type="flow" for every morning pic. Each pic must exactly match this schema: {"type":"flow","h":{"en":"...","te":"..."},"items":[{"i":"🌱","t":{"en":"...","te":"..."}},{"i":"💧","t":{"en":"...","te":"..."}}]}. Include 2–6 items. Every items[] object MUST contain both i (one emoji) and t (a nonempty bilingual {en,te} object). Do not use timeline, compare, dots, bars, map, or mindmap in this edition. Never emit item labels as strings, never omit t, and never put y/label/title in place of t. The renderer expects items[].t exactly.
Include trap:{en,te}, tip:{en,te}, mains:{en,te}, src:{en,te} when supported.
Every word topic and quiz topic must match an item id. Quiz: topic, q:{en,te},
st:[3-4 bilingual STATEMENTS only, each written as "I. ...", "II. ...", "III. ..." (never put answer choices in st)],
o:[exactly four bilingual ANSWER OPTIONS only, normally combinations such as "I and II only", "I and III only", "II and III only", "I, II and III"],
a: integer 0-3, why:{en,te}. Every question must be an APPSC statement-based/application question; do not use one-line recall questions.
At least one statement per question must test a common misconception. Ensure st contains only numbered factual statements and o contains only answer choices; NEVER copy options into st. Verify the correct combination against the statements before setting a. Spread correct answers across a-d. Keep explanations concise. Never invent.
If sources cannot support the full edition, return an error object rather than padding.""".replace("DATE", day.isoformat())
    # Owner-approved editorial depth rules: enforce the CONTENT_STANDARD in the actual model prompt,
    # not only in documentation. Keep the existing JSON schema and page renderer unchanged.
    depth_rules = """

MANDATORY SULABHAM EDITORIAL QUALITY GATE — apply to EVERY item, in BOTH languages.
Audience: APPSC Group 2 first, Group 1 depth where relevant. Do not imitate or copy newspaper/coaching text; write original, source-grounded teaching material.

DEPTH (do not reduce this to generic 2-line summaries):
- Morning article easy[]: exactly 3 substantial, connected paragraphs per language. Paragraph 1: what happened + background/context + why it matters. Paragraph 2: explain the underlying concept/law/process from basics and how it works; define technical terms. Paragraph 3: consequences/implications, India/AP relevance where supported, and connection to static syllabus. Use short sentences but preserve depth.
- Morning day item easy[]: 2–3 substantial paragraphs explaining the person/event, historical context, significance and exam relevance; never treat an unrelated observance as today's event.
- Evening pts[]: target 4–5 meaningful bilingual points per item, in logical order: what happened; background/concept; why/how; implications; APPSC/static connection. Avoid fragments and repetitive filler.
- facts[]: use 5–7 high-value fact rows where sources support them; never exceed the existing schema's maximum of 7. Distinguish similar Articles, Acts, bodies, dates, categories and figures. Do not pad.
- chain: include only meaningful, accurate connections to static syllabus topics (constitutional provisions, committees, judgments, schemes, history, geography, economy). Explain why the connection matters; no unrelated date lists.
- trap: state a realistic exam confusion and correct distinction. tip: give a logical memory aid with its key, not an artificial mnemonic. mains: ask an analytical question linked to an APPSC syllabus area.

EXPLAINER STRUCTURE — use when the topic is a law, Bill, court ruling, public policy, federal issue, state identity or institutional change:
- Open with a clear issue statement: what changed, who acted, and the current legal/status stage. Distinguish proposal, Bill passed by one/both Houses, Governor's assent, Act, commencement and rules/notification. Never call a Bill an enforceable Act before the required legal steps are complete.
- Explain the background and chronology: origin of the issue, earlier attempts/committees/agreements and why the issue has returned now.
- Explain the constitutional/statutory framework from first principles. Give exact Article/Section only when supported by a source; explain its meaning and how it applies. Separate constitutional text, statute, rules, executive practice and convention.
- Explain the mechanism: competent authority, procedure, safeguards, restrictions, enforcement, appeal and penalties, but include only provisions verified from the actual Bill/Act or official source.
- Add a comparison only where useful (other States, earlier legal arrangements, similar institutions or schemes). Explain both similarities and differences; do not imply that one State's position automatically applies to another.
- Analyse implications: federalism, national unity, linguistic/cultural rights, fundamental duties, governance, citizens and Andhra Pradesh relevance where genuinely connected. Label fact, government position, stakeholder demand and editorial analysis separately.
- Finish with APPSC linkage: prelims facts/traps, static syllabus connections and one analytical mains angle. Do not force every possible GS paper connection.

IMPORTANT DAYS / HISTORICAL OBSERVANCES:
- Verify the date, proclaiming/adopting authority, resolution/notification number and year, first observance (if known), annual purpose, relevant institution and current-year theme from official sources.
- For historical events with differing dates or interpretations, state the source-attributed variation briefly; never silently combine conflicting dates into one definitive claim.
- Distinguish the observance date from the historical event date, announcement date and resolution date.
- Connect the day to a concept (history, public health, environment, human rights, child welfare, etc.) and an exam-relevant institution or policy; avoid generic celebration language.

SOURCE AND EDITORIAL METHOD:
- Use newspaper Explained/editorial material to identify the questions, historical context and competing arguments. Verify legal provisions, dates, penalties, official themes and statistics against primary documents (Bill/Act, Gazette, Constitution, court judgment, UN resolution, PIB, ministry/WHO source).
- Never reproduce source paragraphs, headlines, illustrations or distinctive layout. Produce original Sulabham explanations and phone-readable teaching visuals.
- Cite the exact source URL for each material claim. If an important claim cannot be verified from the supplied extracts, qualify or omit it; do not let an attractive narrative outrun the evidence.

VISUAL TEACHING:
- Select the visual by learning purpose: timeline for chronology; flow for cause/process/authority chain; compare for similar concepts; mindmap for a topic's branches; bars/dots for verified numbers; map for places.
- Each visual must teach a relationship, include concise bilingual labels, and use only facts present in the source extracts. Prefer one clear phone-readable diagram over decorative imagery. Do not create a visual just to satisfy a quota if the topic cannot support one; for morning, include at least one meaningful visual for each item when supported by facts.
- Add a short explanation in easy[] or pts[] telling the learner how to read the diagram and what distinction/process to notice.

QUIZ VALIDATION BY REASONING (not just JSON shape):
- Difficulty target: APPSC Group 2 standard with Group 1-quality reasoning. Do NOT produce school-level or one-line fact-recall questions.
- At least 7 of the 10 questions must be multi-statement questions with 3–4 numbered statements and a combination-based answer set (e.g. I and III only). At least 2 of the remaining questions must test application, cause–effect, chronology, institutional roles or interpretation rather than a standalone date/place/person/amount.
- Reject direct stems such as "Who?", "Where?", "When?" or "How much?" unless the fact is genuinely high-value and is embedded in a comparison, chronology or application problem. Never use a bare location, name, date or amount as the only learning objective.
- Distractors must be plausible, syllabus-relevant misconceptions; avoid absurd options, repeated patterns, or answer choices that make the answer obvious by length or wording. Vary correct answer positions.
- For multi-statement questions, provide 3–4 individually meaningful statements; at least one should test a common conceptual or institutional confusion. The options must enumerate all logically possible combinations needed to select exactly one correct answer.
- Do not repeat the same topic/fact in multiple questions. Spread all 10 questions across at least 6 different news items/topics.
- Each question must test a fact/concept actually explained in its linked item.
- The question stem, statements and options must belong to the SAME question. Never ask about an award category and then offer unrelated categories or mismatched answer forms.
- Use 3–4 statements for statement questions, with one plausible misconception; use options such as I and III only. Other valid formats: match lists, chronology, assertion–reason, application.
- All four options must be grammatically parallel, mutually distinguishable and answer the exact stem. No duplicate/equivalent options. Exactly one correct option unless the question explicitly says otherwise.
- why:{en,te} must identify the answer, explain the governing concept, and explain why each incorrect statement/option fails; mention the exam trap. Keep bilingual meaning identical.
- Never invent a previous APPSC question or claim a topic is frequently asked without evidence. Label generated questions as original Sulabham practice.

BILINGUAL AND FACTUAL CONTROL:
- English and Telugu must have identical factual scope and depth; Telugu must be natural AP exam language, not a compressed translation.
- Use primary official sources for laws, judgments, statistics, awards, schemes and government decisions; use newspaper editorials/Explained pieces for context and arguments, not as substitutes for primary legal/statistical documents.
- Attribute disputed or evaluative claims. If evidence is missing, omit the claim rather than guess. Do not present an older observance as today's importance.
- Never invent a source, source URL, date, statistic, quote, judgment, constitutional provision or Telugu translation.
"""
    prompt += depth_rules
    sources = []
    for query in queries:
        sources.extend(research(query, tavily))
    unique = {source["url"]: source for source in sources}
    if len(unique) < 5:
        raise SystemExit("Not enough source pages with retrieved content; stopping without a draft.")
    source_bundle = list(unique.values())[:16]
    draft = gemini_json(prompt, source_bundle, gemini)
    # A focused repair pass enforces APPSC statement-question depth when needed.
    if args.task == "morning" and isinstance(draft.get("quiz"), list):
        statement_count = sum(
            1 for q in draft["quiz"]
            if isinstance(q, dict) and isinstance(q.get("st"), list) and len(q["st"]) >= 3
        )
        if len(draft["quiz"]) == 10 and statement_count < 7:
            print(f"Quiz depth check: {statement_count}/10; requesting one focused repair.")
            repair_prompt = (
                "Return ONLY a JSON object with one key, quiz, containing exactly 10 rewritten "
                "bilingual APPSC Group 2/Group 1 practice questions. At least 7 questions MUST "
                "have 3 or 4 meaningful statements in st. Every question must have topic matching "
                "one supplied item id, q:{en,te}, st:[{en,te}], exactly four o:[{en,te}], "
                "a integer 0-3, and why:{en,te}. Keep English and Telugu equivalent. Use ONLY "
                "the supplied item content and source extracts; do not add facts. Make options "
                "plausible, mutually distinct and exactly one correct. Include statement-combination, "
                "application, chronology or institutional-role reasoning. Return JSON only. DATE=" + args.date +
                "\nITEMS AND EXISTING QUIZ:\n" +
                json.dumps({"items": draft.get("items", []), "quiz": draft["quiz"]}, ensure_ascii=False)
            )
            repaired = gemini_json(repair_prompt, source_bundle, gemini)
            repaired_quiz = repaired.get("quiz")
            repaired_count = sum(
                1 for q in repaired_quiz
                if isinstance(q, dict) and isinstance(q.get("st"), list) and len(q["st"]) >= 3
            ) if isinstance(repaired_quiz, list) else 0
            if isinstance(repaired_quiz, list) and len(repaired_quiz) == 10 and repaired_count >= 7:
                draft["quiz"] = repaired_quiz
                print(f"Quiz depth repair passed: {repaired_count}/10 statement-based questions.")
            else:
                raise SystemExit(
                    f"Quiz depth repair did not meet APPSC requirement "
                    f"({repaired_count}/10); stopping without publishing."
                )
    if draft.get("error"):
        raise SystemExit("Draft stopped safely: " + draft.get("reason", draft["error"]))
    if draft.get("date") != args.date:
        raise SystemExit("Generated date does not match requested date.")

    # Validate the quiz structure before balancing answer positions. If Gemini
    # returns a malformed question, request one focused quiz-only correction.
    def quiz_shape_errors(quiz):
        errors = []
        if not isinstance(quiz, list) or len(quiz) != 10:
            return ["quiz must contain exactly 10 questions"]
        for qi, question in enumerate(quiz, 1):
            if not isinstance(question, dict):
                errors.append(f"question {qi} must be an object")
                continue
            options = question.get("o")
            answer = question.get("a")
            if not isinstance(options, list) or len(options) != 4:
                errors.append(f"question {qi} must have exactly four options")
            if not isinstance(answer, int) or isinstance(answer, bool) or not 0 <= answer < 4:
                errors.append(f"question {qi} answer must be an integer from 0 to 3")
            for field in ("q", "why"):
                value = question.get(field)
                if not isinstance(value, dict) or not all(
                    isinstance(value.get(lang), str) and value[lang].strip()
                    for lang in ("en", "te")
                ):
                    errors.append(f"question {qi} {field} must have nonempty English and Telugu")
            statements = question.get("st")
            if not isinstance(statements, list) or not 3 <= len(statements) <= 4:
                errors.append(f"question {qi} must have 3-4 bilingual statements")
            else:
                roman = ("I", "II", "III", "IV")
                for si, statement in enumerate(statements, 1):
                    if not isinstance(statement, dict) or not all(
                        isinstance(statement.get(lang), str) and statement[lang].strip()
                        for lang in ("en", "te")
                    ):
                        if isinstance(statement, dict):
                            shape = ",".join(
                                f"{key}:{type(value).__name__}"
                                for key, value in sorted(statement.items())
                            )
                            errors.append(
                                f"question {qi} statement {si} must have English and Telugu "
                                f"(received object fields/types: {shape or 'empty'})"
                            )
                        else:
                            errors.append(
                                f"question {qi} statement {si} must be a bilingual object "
                                f"(received {type(statement).__name__})"
                            )
                        continue
                    # Add only missing statement labels; preserve all generated wording.
                    en_text = statement["en"].strip()
                    te_text = statement["te"].strip()
                    if not re.match(r"^[IVX]+[.)]", en_text, re.I):
                        statement["en"] = f"{roman[si - 1]}. {en_text}"
                    if not re.match(r"^प्रकటన\s*[IVX]+\s*[:.)]", te_text, re.I):
                        statement["te"] = f"ప్రకటన {roman[si - 1]}: {te_text}"
            if isinstance(options, list):
                for oi, option in enumerate(options, 1):
                    if not isinstance(option, dict) or not all(
                        isinstance(option.get(lang), str) and option[lang].strip()
                        for lang in ("en", "te")
                    ):
                        errors.append(f"question {qi} option {oi} must have nonempty English and Telugu")
        return errors

    def normalize_bilingual_quiz_fields(quiz):
        """Normalize common bilingual key aliases without changing wording."""
        if not isinstance(quiz, list):
            return
        aliases = {
            "en": ("en", "english", "English", "eng", "en_text", "english_text", "text_en", "statement_en", "option_en", "value_en", "label_en"),
            "te": ("te", "telugu", "Telugu", "తెలుగు", "te_text", "telugu_text", "text_te", "statement_te", "option_te", "value_te", "label_te")
        }
        def normalize(value):
            if isinstance(value, str):
                return value
            if not isinstance(value, dict):
                return value
            out = dict(value)
            # Some model responses wrap bilingual text one level deeper.
            for wrapper in ("statement", "option", "text", "content", "value"):
                nested = out.get(wrapper)
                if isinstance(nested, dict):
                    for target, keys in aliases.items():
                        if not isinstance(out.get(target), str) or not out[target].strip():
                            for key in keys:
                                candidate = nested.get(key)
                                if isinstance(candidate, str) and candidate.strip():
                                    out[target] = candidate.strip()
                                    break
            for target, keys in aliases.items():
                if not isinstance(out.get(target), str) or not out[target].strip():
                    for key in keys[1:]:
                        candidate = out.get(key)
                        if isinstance(candidate, str) and candidate.strip():
                            out[target] = candidate.strip()
                            break
            return out
        for question in quiz:
            if not isinstance(question, dict):
                continue
            for field in ("q", "why"):
                question[field] = normalize(question.get(field))
            for field in ("st", "o"):
                values = question.get(field)
                if isinstance(values, list):
                    question[field] = [normalize(value) for value in values]
            # Accept a model's named statement/options collections, then map them to the renderer schema.
            if not isinstance(question.get("st"), list):
                for alias in ("statements", "statements_list"):
                    if isinstance(question.get(alias), list):
                        question["st"] = [normalize(value) for value in question[alias]]
                        break
            if not isinstance(question.get("o"), list):
                for alias in ("options", "choices"):
                    if isinstance(question.get(alias), list):
                        question["o"] = [normalize(value) for value in question[alias]]
                        break

    normalize_bilingual_quiz_fields(draft.get("quiz"))
    quiz_errors = quiz_shape_errors(draft.get("quiz"))
    if quiz_errors:
        print("Quiz schema check failed; requesting one focused correction: " + "; ".join(quiz_errors[:8]))
        quiz_repair_prompt = (
            "Return ONLY one JSON object: {\"quiz\":[...]} with exactly 10 question objects. "
            "STRICT OUTPUT SCHEMA — do not use aliases or alternate nesting: "
            "each question must be exactly shaped as "
            "{\"topic\":\"one supplied item id\","
            "\"q\":{\"en\":\"English question\",\"te\":\"తెలుగు ప్రశ్న\"},"
            "\"st\":[{\"en\":\"I. English factual statement\",\"te\":\"ప్రకటన I: తెలుగు వాస్తవ ప్రకటన\"},"
            "{\"en\":\"II. English factual statement\",\"te\":\"ప్రకటన II: తెలుగు వాస్తవ ప్రకటన\"},"
            "{\"en\":\"III. English factual statement\",\"te\":\"ప్రకటన III: తెలుగు వాస్తవ ప్రకటన\"}],"
            "\"o\":[{\"en\":\"English answer choice\",\"te\":\"తెలుగు జవాబు ఎంపిక\"},"
            "{\"en\":\"English answer choice\",\"te\":\"తెలుగు జవాబు ఎంపిక\"},"
            "{\"en\":\"English answer choice\",\"te\":\"తెలుగు జవాబు ఎంపిక\"},"
            "{\"en\":\"English answer choice\",\"te\":\"తెలుగు జవాబు ఎంపిక\"}],"
            "\"a\":0,\"why\":{\"en\":\"Reasoned explanation\",\"te\":\"కారణంతో కూడిన వివరణ\"}}. "
            "For every st entry and every o entry, output a JSON OBJECT with both string keys en and te. "
            "Never output a statement or option as a bare string, array of strings, null, or nested object. "
            "Do not use keys english, telugu, statement, text, content, statements, options or choices. "
            "Each question must have 3 or 4 factual statements; English labels I., II., III., IV. and matching Telugu labels ప్రకటన I:, ప్రకటన II:, ప్రకటన III:, ప్రకటన IV:. "
            "Answer combinations belong only in the four o objects, never in st. Keep English and Telugu equivalent. "
            "Preserve the factual meaning and correct answer from the original quiz; make exactly one option correct. "
            "Use only supplied items and source extracts; do not invent facts or citations. Return valid JSON only. "
            "Before responding, verify all 10 questions and every st/o object has nonempty en and te strings. "
            "TASK=" + args.task + " DATE=" + args.date +
            "\nITEMS AND ORIGINAL QUIZ:\n" +
            json.dumps({"items": draft.get("items", []), "quiz": draft.get("quiz", [])}, ensure_ascii=False)
        )
        quiz_repair = gemini_json(quiz_repair_prompt, source_bundle, gemini)
        repaired_quiz = quiz_repair.get("quiz") if isinstance(quiz_repair, dict) else None
        # Apply the same bilingual schema normalizer to Gemini's repair response
        # before validating it; previously only the first response was normalized.
        normalize_bilingual_quiz_fields(repaired_quiz)
        remaining_errors = quiz_shape_errors(repaired_quiz)
        if remaining_errors:
            raise SystemExit("Quiz schema correction failed: " + "; ".join(remaining_errors[:8]))
        draft["quiz"] = repaired_quiz
        print("Focused quiz schema correction passed all 10 questions.")
    # Optional facts must never break a scheduled edition because of a partial translation.
    # Keep only complete, source-grounded bilingual key/value pairs; omit malformed optional facts.
    if args.task == "evening":
        for item in draft.get("items", []):
            facts = item.get("facts")
            if facts is None:
                continue
            valid_facts = []
            if isinstance(facts, list):
                for pair in facts:
                    if (isinstance(pair, list) and len(pair) == 2 and
                        all(isinstance(part, dict) and isinstance(part.get("en"), str) and part["en"].strip()
                            and isinstance(part.get("te"), str) and part["te"].strip() for part in pair)):
                        valid_facts.append(pair)
            if valid_facts:
                item["facts"] = valid_facts
            else:
                item.pop("facts", None)
    # Fill a missing display tag with a neutral bilingual label so one omitted label cannot block the morning edition.
    if args.task == "morning":
        for item in draft.get("items", []):
            if not isinstance(item.get("tag"), dict) or not item["tag"].get("en") or not item["tag"].get("te"):
                item["tag"] = {"en": "TODAY'S FOCUS", "te": "నేటి ముఖ్యాంశం"}
    # Set weekday labels from Python's calendar, never from generated model text.
    # Gemini may return an incorrect weekday even when the requested ISO date is correct.
    expected_day_en = day.strftime("%A")
    expected_day_te = {
        "Monday": "సోమవారం", "Tuesday": "మంగళవారం", "Wednesday": "బుధవారం",
        "Thursday": "గురువారం", "Friday": "శుక్రవారం", "Saturday": "శనివారం",
        "Sunday": "ఆదివారం"
    }[expected_day_en]
    draft["day"] = {
        "en": f"{expected_day_en}, {day.strftime('%B')} {day.day}, {day.year}",
        "te": f"{expected_day_te}, {day.day} {day.strftime('%m')} {day.year}"
    }
    # Repair accidental CJK glyph contamination in Telugu strings before strict validators run.
    # Preserve the English counterpart and all factual meaning; never silently delete characters.
    def collect_cjk(value, path=""):
        found = []
        if isinstance(value, dict):
            for key, child in value.items():
                child_path = f"{path}.{key}" if path else str(key)
                # Only inspect Telugu-language fields, not URLs, IDs, or English prose.
                if key == "te" and isinstance(child, str) and re.search(r"[\u4e00-\u9fff]", child):
                    found.append(child_path)
                elif isinstance(child, (dict, list)):
                    found.extend(collect_cjk(child, child_path))
        elif isinstance(value, list):
            for index, child in enumerate(value):
                found.extend(collect_cjk(child, f"{path}[{index}]"))
        return found

    cjk_paths = collect_cjk(draft)
    if cjk_paths:
        print(f"Telugu language check: found unexpected CJK characters in {len(cjk_paths)} Telugu field(s); requesting focused correction.")

        def path_tokens(path):
            matches = re.findall(r"\[(\d+)\]|([^.\[\]]+)", path)
            return [int(index) if index else key for index, key in matches]

        def get_path(root, path):
            current = root
            for token in path_tokens(path):
                current = current[token]
            return current

        def set_path(root, path, value):
            tokens = path_tokens(path)
            current = root
            for token in tokens[:-1]:
                current = current[token]
            current[tokens[-1]] = value

        fields = []
        for path in cjk_paths:
            parent_path, _, field = path.rpartition(".")
            en_value = get_path(draft, parent_path + ".en") if field == "te" else ""
            fields.append({"path": path, "en": en_value, "te": get_path(draft, path)})
        correction_prompt = (
            "Correct ONLY the Telugu strings listed below. One or more Telugu strings contain accidental Chinese/CJK characters. "
            "Rewrite each as natural, accurate Telugu suitable for APPSC Group 2/Group 1 learners. "
            "Use the English counterpart only to preserve meaning; do not add facts. Keep technical English terms in parentheses only when useful. "
            "Return ONLY valid JSON: {\"fixes\":[{\"path\":\"exact supplied path\",\"te\":\"corrected Telugu\"}, ...]}. "
            "Return exactly one correction for every supplied path and no other keys.\nFIELDS:\n" +
            json.dumps(fields, ensure_ascii=False)
        )
        correction = gemini_json(correction_prompt, source_bundle, gemini)
        fixes = correction.get("fixes") if isinstance(correction, dict) else None
        if not isinstance(fixes, list) or len(fixes) != len(cjk_paths):
            raise SystemExit("Telugu language correction failed: incomplete CJK text repair; stopping without publishing.")
        fixed_paths = set()
        for fix in fixes:
            if not isinstance(fix, dict) or fix.get("path") not in cjk_paths or not isinstance(fix.get("te"), str) or not fix["te"].strip() or re.search(r"[\u4e00-\u9fff]", fix["te"]):
                raise SystemExit("Telugu language correction failed: invalid or still-contaminated replacement; stopping without publishing.")
            set_path(draft, fix["path"], fix["te"].strip())
            fixed_paths.add(fix["path"])
        if fixed_paths != set(cjk_paths):
            raise SystemExit("Telugu language correction failed: not every contaminated field was repaired.")
        print(f"Telugu language correction passed: repaired {len(fixed_paths)} field(s).")

    # Repair quiz topic identifiers against the actual item IDs before the renderer validates coverage.
    # Questions/options/answers remain untouched; Gemini only assigns each question to its matching item.
    valid_item_ids = [item.get("id") for item in draft.get("items", []) if isinstance(item, dict) and item.get("id")]
    quiz = draft.get("quiz")
    if isinstance(quiz, list) and valid_item_ids:
        invalid_topic_questions = [
            {"index": index, "topic": question.get("topic"), "q": question.get("q"),
             "st": question.get("st"), "items": [
                 {"id": item.get("id"), "title": item.get("title"), "line": item.get("line")}
                 for item in draft.get("items", []) if isinstance(item, dict)
             ]}
            for index, question in enumerate(quiz)
            if isinstance(question, dict) and question.get("topic") not in valid_item_ids
        ]
        if invalid_topic_questions:
            print(f"Quiz topic check: repairing {len(invalid_topic_questions)} invalid item reference(s).")
            topic_prompt = (
                "Assign each listed quiz question to the ONE best matching news item. "
                "Use ONLY the exact item IDs supplied. Do not change question wording or infer new facts. "
                'Return ONLY JSON: {"topics":[{"index":0,"topic":"exact-item-id"}, ...]}. '
                "Return exactly one mapping for each supplied question index.\n"
                + json.dumps(invalid_topic_questions, ensure_ascii=False)
            )
            topic_result = gemini_json(topic_prompt, source_bundle, gemini)
            mappings = topic_result.get("topics") if isinstance(topic_result, dict) else None
            if not isinstance(mappings, list) or len(mappings) != len(invalid_topic_questions):
                raise SystemExit("Quiz topic repair failed: incomplete mappings; stopping without publishing.")
            expected_indexes = {entry["index"] for entry in invalid_topic_questions}
            repaired_indexes = set()
            for mapping in mappings:
                if (not isinstance(mapping, dict) or mapping.get("index") not in expected_indexes
                        or mapping.get("topic") not in valid_item_ids):
                    raise SystemExit("Quiz topic repair failed: invalid index or unknown item ID.")
                quiz[mapping["index"]]["topic"] = mapping["topic"]
                repaired_indexes.add(mapping["index"])
            if repaired_indexes != expected_indexes:
                raise SystemExit("Quiz topic repair failed: not every invalid topic was repaired.")
            print(f"Quiz topic repair passed: {len(repaired_indexes)} question(s) now reference valid items.")

    balance_quiz_answer_positions(draft, args.task, args.date)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(draft, f, ensure_ascii=False, indent=2)
    print(f"Draft saved to {args.out}; it has not been published.")


if __name__ == "__main__":
    main()
