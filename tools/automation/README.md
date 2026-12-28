# Sulabham automation setup

This automation is intentionally review-first. It creates content on a separate review branch and opens a pull request; it does not push generated content to `main` or publish the live site by itself.

## Required GitHub Actions secrets

Add these under **Repository → Settings → Secrets and variables → Actions → New repository secret**:

- `GEMINI_API_KEY`: a Google AI Studio Gemini API key. The workflow uses the current `gemini-3.5-flash-lite` model.
- `TAVILY_API_KEY`: a Tavily Search API key used to discover and retrieve current source material.

Never put either key in a file, commit, workflow input, issue, or chat message. Do not reuse a key that has been exposed publicly.

## Planned schedule (Asia/Kolkata)

GitHub cron uses UTC:

- Morning Today page: 02:15 UTC = 07:45 IST every day.
- Evening Current Affairs: 13:20 UTC = 18:50 IST every day.
- Weekly revision: Sunday, 13:45 UTC = 19:15 IST.

GitHub Actions scheduled events can be delayed during busy periods. The workflow can also be started manually for testing.

## Safety and publishing

- All generated files must be validated by the existing `tools/daily/make_day.py`, `tools/cad/make_cad.py`, and (for weekly) `tools/cad/make_week.py` scripts.
- Source URLs must come from pages actually retrieved by the research step. If evidence is insufficient, the run must stop rather than invent facts.
- The review branch is separate from `main`. A human must review the bilingual content, references, images, quizzes, and generated cards before merging.
- The existing Pages workflow deploys only from `main`; this automation must not change that behavior.
- DP 777, payments, Telegram integrations, and existing content are out of scope and must remain untouched.

## Weekly and monthly safeguards

Weekly content is generated only after the week's daily files are present and validated. The monthly builder has a special security requirement: its 50-question test file and unlock-code file must remain outside the repository. Questions 11–50 and the four encrypted PDFs are paid material. The monthly task must not be enabled until a secure owner-only delivery for the unlock code has been tested. Never print the code into public Actions logs or commit the plaintext test.

## Current status

The Gemini provider migration is proposed on a separate pull request. API-backed end-to-end tests must pass before scheduled automation can be considered active. Generated content remains review-only and is never published automatically.
