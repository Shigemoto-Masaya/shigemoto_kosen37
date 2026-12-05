import html
import re
from datetime import datetime
import requests

PERMALINK = "m-shigemoto_oshima"
HTML_FILE = "index.html"

PUBS_START = "<!-- RESEARCHMAP_AUTO_START -->"
PUBS_END = "<!-- RESEARCHMAP_AUTO_END -->"

TEACHING_START = "<!-- RESEARCHMAP_TEACHING_START -->"
TEACHING_END = "<!-- RESEARCHMAP_TEACHING_END -->"

SECTIONS = [
    ("論文", "published_papers", "paper_title", "publication_date", "publication_name"),
    ("講演・口頭発表等", "presentations", "presentation_title", "publication_date", "event"),
    ("受賞", "awards", "award_title", "award_date", "award_name"),
]


def pick_text(obj):
    if isinstance(obj, dict):
        return obj.get("ja") or obj.get("en") or ""
    return str(obj) if obj else ""


def format_ym(date_str):
    """'2026-03' や '2026-03-01' を '2026年3月' に整形する"""
    if not date_str or str(date_str).startswith("9999"):
        return ""
    parts = str(date_str).split("-")
    if len(parts) >= 2 and parts[0].isdigit() and parts[1].isdigit():
        return f"{int(parts[0])}年{int(parts[1])}月"
    if len(parts) == 1 and parts[0].isdigit():
        return f"{int(parts[0])}年"
    return str(date_str)


def fetch_items(endpoint):
    url = f"https://api.researchmap.jp/{PERMALINK}/{endpoint}?limit=100"
    try:
        res = requests.get(url, timeout=30)
        if res.status_code == 404:
            print(f"[INFO] {endpoint}: 公開データなし (404)")
            return []
        res.raise_for_status()
        items = res.json().get("items", [])
        print(f"[INFO] {endpoint}: {len(items)} 件取得")
        return items
    except Exception as e:
        print(f"[WARN] {endpoint} の取得に失敗しました: {e}")
        return []


def build_pubs_html():
    blocks = []
    for heading, endpoint, title_key, date_key, venue_key in SECTIONS:
        items = fetch_items(endpoint)
        if not items:
            continue

        items.sort(key=lambda x: x.get(date_key, "") or "", reverse=True)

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

    if not blocks:
        blocks.append("      <p>現在公開されている研究業績はありません。</p>")

    updated = datetime.now().strftime("%Y-%m-%d")
    blocks.append(f'      <p style="font-size:12px; color:#555555;">最終自動更新：{updated}</p>')
    return "\n".join(blocks)


def build_teaching_html():
    items = fetch_items("teaching_experiences")
    if not items:
        return "      <p>現在公開されている担当授業情報はありません。</p>"

    # デバッグ用：最初の1件のキー構成をActionsログに出力
    print("[DEBUG] teaching_experiences keys:", list(items[0].keys()))

    # 開始日の新しい順に並べ替え
    items.sort(key=lambda x: x.get("from_date", "") or "", reverse=True)

    rows = [
        "        <tr><th>時期</th><th>科目名</th></tr>"
    ]
    for item in items:
        from_str = format_ym(item.get("from_date"))
        to_str = format_ym(item.get("to_date")) or "現在"
        period = f"{from_str} - {to_str}" if from_str else "-"

        # researchmap APIの科目名キー（course_name 等）を順に確認
        course = (
            pick_text(item.get("course_name"))
            or pick_text(item.get("course_title"))
            or pick_text(item.get("lecture_name"))
            or pick_text(item.get("title"))
            or ""
        )
        aff = pick_text(item.get("affiliation"))

        detail = f"<strong>{html.escape(course)}</strong>"
        if aff:
            detail += f" <span style='color:#555555; font-size:12px;'>（{html.escape(aff)}）</span>"

        rows.append(f"        <tr><th>{html.escape(period)}</th><td>{detail}</td></tr>")

    updated = datetime.now().strftime("%Y-%m-%d")
    return (
        '      <table class="retro-table">\n'
        + "\n".join(rows)
        + "\n      </table>\n"
        + f'      <p style="font-size:12px; color:#555555;">最終自動更新：{updated}</p>'
    )


def replace_block(content, start_marker, end_marker, new_html):
    pattern = re.compile(
        re.escape(start_marker) + r".*?" + re.escape(end_marker),
        re.DOTALL,
    )
    replacement = f"{start_marker}\n{new_html}\n      {end_marker}"
    updated_html, count = pattern.subn(replacement, content, count=1)
    if count == 0:
        print(f"[WARN] マーカー {start_marker} が {HTML_FILE} 内に見つかりませんでした（スキップします）。")
        return content
    return updated_html


def main():
    with open(HTML_FILE, "r", encoding="utf-8") as f:
        content = f.read()

    content = replace_block(content, PUBS_START, PUBS_END, build_pubs_html())
    content = replace_block(content, TEACHING_START, TEACHING_END, build_teaching_html())

    with open(HTML_FILE, "w", encoding="utf-8") as f:
        f.write(content)
    print("[INFO] index.html の更新が完了しました。")


if __name__ == "__main__":
    main()
