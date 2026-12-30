# Sulabham — Current Affairs: daily (evening), weekly (Sunday), monthly (1st)

> **First read `tools/CONTENT_STANDARD.md`** — the owner's charter (UNDERSTAND. CONNECT. REMEMBER. APPLY.): Group 2 first, teaching / exam / bilingual / accuracy / website rules and the quality-control checklist. Follow it for everything below.


Page: https://sulabham.in/current.html (tabs Daily / Weekly / Monthly).
Audience: Andhra Pradesh aspirants — APPSC Group 1 & Group 2 first. Every text field is bilingual `{"en": "...", "te": "..."}`.
Telegram posting is automatic (GitHub Action) when a NEW file is pushed — never post yourself.

## General rules (all three)
- Research with web search using the current date. Every fact, number and date must come from a page you actually read.
  Source priority: PIB (pib.gov.in), official ministry / RBI / ECI / AP government sites and gazettes, The Hindu & The Indian Express,
  All India Radio (newsonair.gov.in); for AP news also Eenadu / Sakshi / The Hindu AP edition. Coaching sites only to cross-check.
- Topic priority: cover all APPSC syllabus subjects across editions — History/culture, Geography, Polity/Constitution, governance/public administration, Economy, agriculture/rural development, environment/climate, science/technology, health, international relations, defence/internal security, society/social justice/education and ethics/accountability — alongside Andhra Pradesh developments in every relevant subject. Do not restrict AP coverage to schemes or national coverage to polity/economy.
- Research editorials, Explained articles, committee findings and important public debates. Extract the central question, background, present status, evidence, attributed viewpoints, implications and unresolved issues. Clearly separate facts, stakeholder positions and analysis; never present editorial opinion as fact.
- Keep a rolling subject-coverage check against the official APPSC syllabus; prioritise neglected areas only when a credible, current issue exists. No forced quotas or filler.
- No filler: no celebrity/film news, minor sports, crime, party quarrels, stock-market moves. Neutral on politics.
- Simple language: explain every technical term at first use; build what → why → how → result → APPSC link, using one familiar example. Telugu: natural, simple Telugu like Eenadu/Sakshi exam pages; keep official names/acronyms in English. English and Telugu must have equal facts and reasoning.
- For every visual, add a bilingual explanation immediately below/in the item: “What this picture shows”, “How to read it” (arrows, stages, colours, markers, units or comparisons), and “Remember this”. Visuals must teach, be phone-readable, and use only verified data. Choose flow/timeline/map/comparison/chart/mechanism according to the topic; never use decoration as explanation.
- Quizzes/tests follow the APPSC Group 1 Prelims pattern: mostly statement-based ("Consider the following statements… I/II/III" with
  combination options), match List-I/List-II, chronological order, "which is INCORRECT", application questions. Max 20% simple one-liners.
  Spread correct answers across (a)–(d). Every option plausible. Each `why` explains the answer and names the trap.
  Question format: `{"topic":"<item id>","q":{..},"st":[{..},...optional],"o":[{..}x4],"a":0-3,"why":{..}}`
  Keep options under 100 characters and question + statements under 300 characters where possible (Telegram quiz poll limits).

## 1. Daily current affairs — every evening → `cad/YYYY-MM-DD.json`
Today's date: `TZ=Asia/Kolkata date +%F`. If the file exists, stop. Cover news of the last 24–36 hours that is NOT already
explained in this morning's `days/<today>.json` articles (read it first; you may build quiz questions on its topics too).
```
{ "date": "YYYY-MM-DD", "day": {"en": "Monday, 19 October 2026", "te": "సోమవారం, 19 అక్టోబర్ 2026"},
  "items": [   // 8-10 items (6-12 allowed), AP items first
    { "id": "short-id", "cat": "ap|polity|economy|schemes|reports|ir|science|env|defence|health|awards|sports|days",
      "title": {..},                        // short headline
      "pts": [ {..}, {..}, {..} ],          // 2-5 easy points: what happened → why → key detail
      "facts": [ [ {key}, {value} ], ... ], // optional 2-5 rows: dates, numbers, places, heads, HQ
      "exam": {..},                         // one line: what the examiner can ask / static-GK link / trap
      "pics": [ { ... } ],                  // pictures: same types as tools/daily/README.md (timeline/flow/compare/dots/bars/MAP).
                                            // Give a picture whenever it helps understanding; a MAP for every place-based news item (AP districts, borders, countries, summits, disasters).
      "refs": [ {"t": "PIB — <title>, 19 Oct 2026", "u": "https://..."} ] } ],   // REQUIRED
  "quiz": [ 10 questions ] }               // based on today's items (topic = item id)
```
Run `python3 tools/cad/make_cad.py cad/<date>.json`, fix errors, look at `cards/cad/<date>/summary-te.png` and `quiz-te.png`.
Commit `cad/` + `cards/cad/` with message `Current affairs: <date>` and push.

## 2. Weekly — every Sunday evening (after that day's daily file) → `caw/YYYY-Www.json`
Week id = ISO week of today: `python3 -c "import datetime;y,w,_=datetime.date.today().isocalendar();print(f'{y}-W{w:02d}')"`.
Read all `cad/<date>.json` of Monday–Sunday of this week (and the morning `days/` articles). Write ONLY:
```
{ "id": "2026-W43",
  "rev": [ 5-8 {..} ],     // "must-revise" one-liners: the most exam-worthy facts of the week
  "test": [ 25 questions ] }   // mixed across the week's topics; no copy-paste of the daily quizzes — new angles, combine topics
```
Run `python3 tools/cad/make_week.py caw/<id>.json` (it adds dates, labels and subject-wise groups automatically), check
`cards/caw/<id>/week-te.png`, commit `caw/` + `cards/caw/` with message `Weekly current affairs: <id>` and push.

## 3. Monthly — on the 1st of every month, for the PREVIOUS month → `ca/YYYY-MM.json` (₹29, free preview)
1. Read all `cad/` files (and `days/` articles) of last month. Write a 50-question monthly test to a file OUTSIDE the repo,
   e.g. `/tmp/month-test.json` = `{"test": [50 questions]}` (all subjects of the month, APPSC pattern, answers spread a–d).
   NEVER commit the test file — questions 11–50 are paid content.
   Then join repeated stories (a cyclone tracked over many days, multi-phase local-body polls, a summit with
   preview/opening/outcome, a visit spread over 2–3 days, a morning article on the same news as an evening item)
   in `/tmp/month-merge.json` = `[{"title": {"en","te"}, "members": ["YYYY-MM-DD/<cad id>", "YYYY-MM-DD/#<days item index>", ...]}]`.
   Each group becomes ONE topic with a dated timeline. Never mix free week 1 (days 1–7) with later weeks in one group
   (the script refuses). Merge only true repeats of the same story — not two different news items on one theme.
2. Run `python3 tools/cad/make_month.py <YYYY-MM> /tmp/month-test.json /tmp/month-codes.json --merge /tmp/month-merge.json`.
   It builds week-wise notes (week 1 free), the test (first 10 free), 4 encrypted PDFs, the UPI QR, and prints `UNLOCK CODE: XXX-XXXXXX`.
3. Commit `ca/` with message `Monthly current affairs: <YYYY-MM>` and push.
4. In your final message, give the owner the UNLOCK CODE clearly (it is the code paid students receive). Never write it in the repo.
