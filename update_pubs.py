import html
import re
from datetime import datetime
import requests

PERMALINK = "m-shigemoto_oshima"
HTML_FILE = "index.html"
START_MARKER = "<!-- RESEARCHMAP_AUTO_START -->"
END_MARKER = "<!-- RESEARCHMAP_AUTO_END -->"

SECTIONS = [
    ("論文", "published_papers", "paper_title", "publication_date", "publication_name"),
    ("講演・口頭発表等", "presentations", "presentation_title", "publication_date", "event"),
    ("受賞", "awards", "award_title", "award_date", "award_name"),
]


def pick_text(obj):
    if isinstance(obj, dict):
        return obj.get("ja") or obj.get("en") or ""
    return str(obj) if obj else ""


def fetch_items(endpoint):
    url = f"https://api.researchmap.jp/{PERMALINK}/{endpoint}?limit=100"
    res = requests.get(url, timeout=30)
    res.raise_for_status()
    return res.json().get("items", [])


def build_html():
    blocks = []
    for heading, endpoint, title_key, date_key, venue_key in SECTIONS:
        items = fetch_items(endpoint)
        if not items:
            continue

        # 日付の新しい順に並べ替え
        items.sort(key=lambda x: x.get(date_key, ""), reverse=True)

        rows = []
        for item in items:
            date = html.escape(item.get(date_key, "-") or "-")
            title = html.escape(pick_text(item.get(title_key)))
            venue = html.escape(pick_text(item.get(venue_key)))
            detail = f"<strong>{title}</strong>"
            if venue:
                detail += f"<br><span style='color:#444444;'>{venue}</span>"
            rows.append(f"        <tr><th>{date}</th><td>{detail}</td></tr>")

        blocks.append(
            f"      <h3>{heading}</h3>\n"
            f'      <table class="retro-table">\n'
            + "\n".join(rows)
            + "\n      </table>"
        )

    updated = datetime.now().strftime("%Y-%m-%d")
    blocks.append(f'      <p style="font-size:12px; color:#555555;">最終自動更新：{updated}</p>')
    return "\n".join(blocks)


def main():
    new_content = build_html()
    with open(HTML_FILE, "r", encoding="utf-8") as f:
        content = f.read()

    pattern = re.compile(
        re.escape(START_MARKER) + r".*?" + re.escape(END_MARKER),
        re.DOTALL,
    )
    replacement = f"{START_MARKER}\n{new_content}\n      {END_MARKER}"
    updated_html, count = pattern.subn(replacement, content, count=1)

    if count == 0:
        raise RuntimeError("マーカーが index.html 内に見つかりませんでした。")

    with open(HTML_FILE, "w", encoding="utf-8") as f:
        f.write(updated_html)


if __name__ == "__main__":
    main()
