#!/usr/bin/env python3
"""Build a phone-friendly review document from the exact generated assets."""
import json, os, sys
from pathlib import Path

task, date = sys.argv[1], sys.argv[2]
root = Path.cwd()
data_path = root / ("days" if task == "morning" else "cad") / f"{date}.json"
data = json.loads(data_path.read_text(encoding="utf-8"))
asset_dir = Path("cards") / date if task == "morning" else Path("cards") / "cad" / date
branch = os.environ.get("BRANCH_NAME", "main")
base = f"https://raw.githubusercontent.com/{os.environ['GITHUB_REPOSITORY']}/{branch}/"
lines = [f"# Sulabham {task.title()} Edition — {date}", "", "> Visual and text review copy. Compare English and Telugu exactly as generated. Not a publication.", ""]
for lang, label in (("en", "English"), ("te", "తెలుగు")):
    lines += [f"## {label}", ""]
    poster = asset_dir / f"summary-{lang}.png"
    if poster.exists(): lines += [f"![{label} summary]({base}{poster.as_posix()})", ""]
    for i, item in enumerate(data.get("items", []), 1):
        L = lambda obj: obj.get(lang, "") if isinstance(obj, dict) else str(obj)
        lines += [f"### {i}. {L(item.get('title', {}))}", "", L(item.get("line", {})), ""]
        for pair in item.get("facts", []): lines += [f"- **{L(pair[0])}:** {L(pair[1])}"]
        if item.get("trap"): lines += ["", f"**Exam trap:** {L(item['trap'])}"]
        if item.get("src"): lines += ["", f"**Source:** {L(item['src'])}"]
        image = asset_dir / f"{item['id']}-{lang}.png"
        if image.exists(): lines += ["", f"![{label} card {i}]({base}{image.as_posix()})"]
        lines += [""]
    if data.get("quiz"):
        lines += ["## Daily quiz — all 10 questions", ""]
        labels = ("a", "b", "c", "d") if lang == "en" else ("ఎ", "బి", "సి", "డి")
        for i, q in enumerate(data["quiz"], 1):
            lines += [f"### Q{i}. {L(q['q'])}", ""]
            for st_i, st in enumerate(q.get("st", []), 1): lines += [f"{st_i}. {L(st)}"]
            lines += [""]
            for j, option in enumerate(q["o"]): lines += [f"- **({labels[j]})** {L(option)}"]
            lines += ["", f"**Correct answer:** ({labels[q['a']]}) {L(q['o'][q['a']])}", "", f"**Explanation:** {L(q['why'])}", ""]
        quiz_img = asset_dir / f"quiz-{lang}.png"
        if quiz_img.exists(): lines += [f"![{label} quiz poster]({base}{quiz_img.as_posix()})", ""]
        for suffix in ("quiz", "quiz-polls"):
            txt = asset_dir / f"{suffix}-{lang}.txt"
            if txt.exists():
                fence = chr(96) * 3
                lines += [f"### Exact {suffix} share text", "", fence + "text", txt.read_text(encoding="utf-8"), fence, ""]
out = root / ("days" if task == "morning" else "cad") / f"{date}-REVIEW.md"
out.write_text("\n".join(lines), encoding="utf-8")
print(f"Created {out}")
