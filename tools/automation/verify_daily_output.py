#!/usr/bin/env python3
"""Fail the draft workflow if generated bilingual cards or exports are missing/invalid."""
import json
import sys
from pathlib import Path

try:
    from PIL import Image
except ImportError as exc:
    raise SystemExit("Pillow is required for generated-image verification.") from exc


def main():
    if len(sys.argv) != 3:
        raise SystemExit("usage: verify_daily_output.py EDITION_JSON CARD_DIRECTORY")
    edition_path, card_dir = Path(sys.argv[1]), Path(sys.argv[2])
    data = json.loads(edition_path.read_text(encoding="utf-8"))
    date = data.get("date")
    if not date or edition_path.stem != date:
        raise SystemExit("Edition date is missing or does not match the JSON filename.")
    items = data.get("items") or []
    is_evening = edition_path.parent.name == "cad"
    minimum, maximum = (6, 12) if is_evening else (5, 5)
    if not minimum <= len(items) <= maximum:
        raise SystemExit(f"Expected {minimum}-{maximum} content items; found {len(items)}.")
    item_ids = [item.get("id") for item in items]
    if any(not item_id for item_id in item_ids) or len(set(item_ids)) != len(item_ids):
        raise SystemExit("Every content item must have a non-empty, unique id.")
    for item in items:
        refs = item.get("refs") or []
        if not refs:
            raise SystemExit(f"{item.get('id')}: at least one source reference is required.")
        for ref in refs:
            if not ref.get("t") or not str(ref.get("u", "")).startswith("https://"):
                raise SystemExit(f"{item.get('id')}: source references need a title and HTTPS URL.")
    quiz = data.get("quiz") or []
    if len(quiz) != 10:
        raise SystemExit(f"Expected exactly 10 quiz questions; found {len(quiz)}.")
    for number, question in enumerate(quiz, 1):
        if question.get("topic") not in set(item_ids):
            raise SystemExit(f"Quiz question {number}: topic does not match a content item.")
        for field in ("q", "why"):
            value = question.get(field) or {}
            if not value.get("en") or not value.get("te"):
                raise SystemExit(f"Quiz question {number}: {field} must be bilingual.")
    words = data.get("words")
    if not is_evening and (not isinstance(words, list) or len(words) != 5):
        raise SystemExit("Morning edition must contain exactly five vocabulary words.")
    if not card_dir.is_dir():
        raise SystemExit(f"Rendered card directory is missing: {card_dir}")
    expected = [card_dir / f"summary-{lang}.png" for lang in ("en", "te")]
    if is_evening:
        expected += [card_dir / f"ca-{lang}.txt" for lang in ("en", "te")]
    else:
        expected += [card_dir / f"{item['id']}-{lang}.png" for item in items for lang in ("en", "te")]
        expected += [card_dir / f"captions-{lang}.txt" for lang in ("en", "te")]
        if data.get("words"):
            expected += [card_dir / f"words-{lang}.txt" for lang in ("en", "te")]
    if data.get("quiz"):
        expected += [card_dir / f"quiz-{lang}.png" for lang in ("en", "te")]
        expected += [card_dir / f"quiz-{lang}.txt" for lang in ("en", "te")]
        expected += [card_dir / f"quiz-polls-{lang}.txt" for lang in ("en", "te")]
    missing = [str(path) for path in expected if not path.is_file() or path.stat().st_size == 0]
    if missing:
        raise SystemExit("Missing or empty generated outputs:\n" + "\n".join(missing))
    for path in (p for p in expected if p.suffix.lower() == ".png"):
        try:
            with Image.open(path) as image:
                image.verify()
            with Image.open(path) as image:
                if image.size != (1080, 1350):
                    raise SystemExit(f"{path}: expected 1080x1350, got {image.size}.")
        except Exception as exc:
            raise SystemExit(f"Invalid poster image {path}: {exc}") from exc
    print(f"Output verification passed: {len(items)} items, summaries, "
          f"{'quiz and polls, ' if data.get('quiz') else ''}"
          f"{'current-affairs text exports, ' if is_evening else 'bilingual cards, captions, '}"
          f"{'vocabulary, ' if data.get('words') and not is_evening else ''}all image dimensions.")
    print("Date:", date)


if __name__ == "__main__":
    main()
