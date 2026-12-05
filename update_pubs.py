import html
import re
import xml.etree.ElementTree as ET
from datetime import datetime
import requests

PERMALINK = "m-shigemoto_oshima"
HTML_FILE = "index.html"

PUBS_START = "<!-- RESEARCHMAP_AUTO_START -->"
PUBS_END = "<!-- RESEARCHMAP_AUTO_END -->"

TEACHING_START = "<!-- RESEARCHMAP_TEACHING_START -->"
TEACHING_END = "<!-- RESEARCHMAP_TEACHING_END -->"

BLOG_START = "<!-- RESEARCHMAP_BLOG_START -->"
BLOG_END = "<!-- RESEARCHMAP_BLOG_END -->"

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
    try:
        res = requests.get(url, timeout=30)
        if res.status_code == 404:
            print(f"[INFO] {endpoint}: 公開データなし (404)")
            return []
        res.raise_for_status()
        return res.json().get("items", [])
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

    items.sort(key=lambda x: x.get("from_date", "") or "", reverse=True)

    rows = [
        "        <tr><th>期間</th><th>科目名</th><th>機関</th></tr>"
    ]
    for item in items:
        from_d = item.get("from_date", "") or ""
        to_d = item.get("to_date", "") or "現在"
        period = html.escape(f"{from_d} ～ {to_d}".strip(" ～") or "-")
        course = html.escape(pick_text(item.get("course_title")))
        aff = html.escape(pick_text(item.get("affiliation")))
        rows.append(f"        <tr><th>{period}</th><td><strong>{course}</strong></td><td>{aff}</td></tr>")

    updated = datetime.now().strftime("%Y-%m-%d")
    return (
        '      <table class="retro-table">\n'
        + "\n".join(rows)
        + "\n      </table>\n"
        + f'      <p style="font-size:12px; color:#555555;">最終自動更新：{updated}</p>'
    )


def strip_html_tags(text):
    clean = re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE)
    clean = re.sub(r"</p>", "\n\n", clean, flags=re.IGNORECASE)
    clean = re.sub(r"<[^>]+>", "", clean)
    return html.unescape(clean).strip()


def build_blog_html():
    rss_url = f"https://researchmap.jp/{PERMALINK}/research_blogs/rss"
    try:
        res = requests.get(rss_url, timeout=30)
        res.raise_for_status()
        root = ET.fromstring(res.content)
    except Exception as e:
        print(f"[WARN] ブログRSSの取得に失敗しました: {e}")
        return (
            f'      <p>活動記録は '
            f'<a href="https://researchmap.jp/{PERMALINK}/research_blogs" target="_blank" rel="noopener">'
            f'researchmap の活動記録ページ</a>をご覧ください。</p>'
        )

    entries = []
    items = root.findall(".//item")
    for item in items:
        title = html.escape((item.findtext("title") or "無題").strip())
        link = html.escape((item.findtext("link") or f"https://researchmap.jp/{PERMALINK}/research_blogs").strip())
        pub_date = html.escape((item.findtext("pubDate") or "").strip())
        desc_raw = item.findtext("description") or ""
        body = html.escape(strip_html_tags(desc_raw))

        entries.append(
            '      <div class="blog-entry">\n'
            '        <div class="blog-entry-header">\n'
            f'          <span class="blog-date">{pub_date}</span>\n'
            f'          <a class="blog-title" href="{link}" target="_blank" rel="noopener">{title}</a>\n'
            '        </div>\n'
            f'        <div class="blog-body">{body}</div>\n'
            '      </div>'
        )

    if not entries:
        return (
            f'      <p>現在公開されている活動記録はありません。'
            f'（<a href="https://researchmap.jp/{PERMALINK}/research_blogs" target="_blank" rel="noopener">researchmapで見る</a>）</p>'
        )

    updated = datetime.now().strftime("%Y-%m-%d")
    entries.append(f'      <p style="font-size:12px; color:#555555;">最終自動更新：{updated}</p>')
    return "\n".join(entries)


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
    content = replace_block(content, BLOG_START, BLOG_END, build_blog_html())

    with open(HTML_FILE, "w", encoding="utf-8") as f:
        f.write(content)
    print("[INFO] index.html の更新が完了しました。")


if __name__ == "__main__":
    main()
