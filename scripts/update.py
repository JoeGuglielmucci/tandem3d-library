"""Gives each scene an issue for likes, counts them, and updates index.json and the README. Runs in GitHub Actions."""
import html
import json
import os
import re
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = os.environ["GITHUB_REPOSITORY"]


def gh(*args):
    return subprocess.run(["gh", "api", *args], check=True, capture_output=True, text=True).stdout


def issues():
    """Issues this script opened earlier, by scene id."""
    out = {}
    for line in gh("--paginate", f"repos/{REPO}/issues?state=all&labels=scene&per_page=100", "--jq", ".[] | [.number, .title] | @json").splitlines():
        number, title = json.loads(line)
        out[title] = number
    return out


def main():
    known, likes = issues(), {}
    week = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()
    for f in sorted((ROOT / "scenes").glob("*/scene.json")):
        sid = f.parent.name     # checked before merging: lowercase letters, digits and dashes only
        if sid not in known:
            known[sid] = int(gh("--method", "POST", f"repos/{REPO}/issues", "-f", f"title={sid}", "-f", "labels[]=scene",
                                "-f", f"body=Add a 👍 here if you like this scene. Open it with: `tandem3d library open {sid}`", "--jq", ".number"))
        dates = gh("--paginate", f"repos/{REPO}/issues/{known[sid]}/reactions?content=%2B1&per_page=100", "--jq", ".[].created_at").split()
        likes[sid] = {"issue": known[sid], "likes": len(dates), "likes_week": sum(d >= week for d in dates)}
    (ROOT / "likes.json").write_text(json.dumps(likes, indent=2) + "\n", encoding="utf-8")
    subprocess.run(["tandem3d", "library", "index", str(ROOT), "--likes", str(ROOT / "likes.json")], check=True)
    scenes = json.loads((ROOT / "index.json").read_text(encoding="utf-8"))["scenes"]
    top = sorted(scenes, key=lambda x: (x.get("likes_week", 0), x.get("created", "")), reverse=True)[:6]
    esc = lambda x: html.escape(" ".join(str(x).split()))
    cells = [f'<td width="33%"><a href="scenes/{x["id"]}"><img src="scenes/{x["id"]}/preview.jpg" alt=""></a><br><b>{esc(x["title"])}</b><br>'
             f'{esc(x["creator"]) or "no name"} · {esc(x["builder"])}{" + " + esc(x["finisher"]) if x["finisher"] else ""} · {esc(x["gpu"])} · 👍 {x.get("likes", 0)}</td>' for x in top]
    table = "<table>" + "".join("<tr>" + "".join(cells[i:i + 3]) + "</tr>" for i in range(0, len(cells), 3)) + "</table>" if cells else "No scenes yet. Yours could be the first."
    readme = ROOT / "README.md"
    text = readme.read_text(encoding="utf-8")
    readme.write_text(re.sub(r"(<!-- top:start -->\n).*?(\n<!-- top:end -->)", lambda m: m[1] + table + m[2], text, flags=re.S), encoding="utf-8")


if __name__ == "__main__":
    main()
