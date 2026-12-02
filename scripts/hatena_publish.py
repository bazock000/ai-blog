#!/usr/bin/env python3
"""Publish a finished article from the repo to Hatena Blog as a DRAFT (never public).

STEP 10 of the AI blog system:
  1. Upload the eyecatch image to Hatena Fotolife via AtomPub (WSSE auth),
     get the [f:id:...:image] syntax back.
  2. Convert the article Markdown to HTML, prepend the Fotolife image syntax.
  3. POST the entry to the blog AtomPub endpoint with <app:draft>yes</app:draft>.

Env (from GitHub Secrets in Actions, never printed):
  HATENA_ID, HATENA_API_KEY, HATENA_BLOG_DOMAIN
  ARTICLE (default articles/01-ai-blog-system.md)
  IMAGE   (default assets/01-ai-blog-system/eyecatch.png)
  TEMPLATE (default templates/entry.html; placeholders {{eyecatch}},
  {{content}}, {{title}}, {{category}}; falls back to eyecatch + body
  when missing). Each placeholder must appear exactly once in the
  template (category/title may be absent); otherwise the run fails
  instead of silently duplicating content. Headings get the monochrome
  style (h2 black background + white text; h3 bold with black left
  border).

Stdlib only, except `markdown` (pip install markdown) for Markdown -> HTML.
Prints the draft entry URL on success. Exits non-zero on any failure.
"""

import base64
import hashlib
import os
import re
import secrets
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

import markdown

ATOM_NS = "http://www.w3.org/2005/Atom"
APP_NS = "http://www.w3.org/2007/app"
HATENA_NS = "http://www.hatena.ne.jp/info/xmlns#"


def wsse_header(username: str, password: str) -> str:
    nonce = secrets.token_bytes(16)
    created = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    digest = base64.b64encode(
        hashlib.sha1(nonce + created.encode() + password.encode()).digest()
    ).decode()
    return (
        f'UsernameToken Username="{username}", '
        f'PasswordDigest="{digest}", '
        f'Nonce="{base64.b64encode(nonce).decode()}", '
        f'Created="{created}"'
    )


def post_xml(url: str, body: bytes, hatena_id: str, api_key: str, attempts: int = 3):
    last_err = None
    for i in range(attempts):
        req = urllib.request.Request(url, data=body, method="POST")
        req.add_header("Content-Type", "application/atom+xml; charset=utf-8")
        req.add_header("X-WSSE", wsse_header(hatena_id, api_key))
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                return resp.status, resp.read()
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "replace")[:500]
            print(f"HTTP {e.code} on attempt {i + 1}: {detail}", file=sys.stderr)
            # 4xx (auth / bad request) will not heal on retry.
            if 400 <= e.code < 500:
                raise SystemExit(f"FAILED: HTTP {e.code} from {url}: {detail}")
            last_err = e
        except Exception as e:  # network error: retry
            print(f"network error on attempt {i + 1}: {e}", file=sys.stderr)
            last_err = e
        time.sleep(2 * (i + 1))
    raise SystemExit(f"FAILED: {url} after {attempts} attempts: {last_err}")


def parse_frontmatter(text: str):
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    if not m:
        raise SystemExit("FAILED: article has no YAML frontmatter block")
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip().strip('"').strip("'")
    return meta, m.group(2)


def apply_heading_styles(html_body: str) -> str:
    """Monochrome minimal heading styles, after the Canva website template.

    h2: black background + white bold text. h3: bold with a thick black
    left border. markdown's "extra" extension emits plain <h2>/<h3> tags,
    so a plain-tag replace is enough.
    """
    html_body = re.sub(
        r"<h2>",
        '<h2 style="background:#000000;color:#ffffff;font-weight:900;'
        'padding:12px 16px;margin:32px 0 16px;font-size:22px;'
        'line-height:1.5;">',
        html_body)
    html_body = re.sub(
        r"<h3>",
        '<h3 style="font-weight:900;border-left:6px solid #000000;'
        'padding-left:12px;margin:28px 0 12px;font-size:18px;'
        'line-height:1.5;">',
        html_body)
    return html_body


def render_entry_html(title: str, eyecatch_syntax: str, html_body: str,
                      category: str = "") -> str:
    """Apply templates/entry.html to the article HTML.

    Placeholders: {{eyecatch}}, {{content}}, {{title}}. When the template
    file is missing, fall back to the previous layout (eyecatch paragraph
    followed by the article body) so old runs keep working.
    """
    template_path = os.environ.get("TEMPLATE", "templates/entry.html")
    if os.path.exists(template_path):
        with open(template_path, encoding="utf-8") as f:
            template = f.read()
        for name in ("{{eyecatch}}", "{{content}}"):
            if template.count(name) != 1:
                raise SystemExit(
                    "FAILED: template must contain exactly one "
                    + name + " placeholder: " + template_path)
        for name in ("{{title}}", "{{category}}"):
            if template.count(name) > 1:
                raise SystemExit(
                    "FAILED: template must contain at most one "
                    + name + " placeholder: " + template_path)
        if category:
            template = template.replace("{{category}}", category)
        else:
            # Drop the top black label bar when there is no category.
            template = re.sub(
                r'<div style="background:#000000[^>]*>\{\{category\}\}</div>\n?',
                "", template)
            template = template.replace("{{category}}", "")
        return (template.replace("{{eyecatch}}", eyecatch_syntax)
                        .replace("{{content}}", html_body)
                        .replace("{{title}}", title))
    print(f"no template at {template_path}; using default layout")
    return f"<p>{eyecatch_syntax}</p>\n" + html_body


def main():
    hatena_id = os.environ.get("HATENA_ID", "").strip()
    api_key = os.environ.get("HATENA_API_KEY", "").strip()
    blog_domain = os.environ.get("HATENA_BLOG_DOMAIN", "").strip()
    # Normalize: tolerate "https://domain/", "domain/" or stray whitespace.
    for prefix in ("https://", "http://"):
        if blog_domain.startswith(prefix):
            blog_domain = blog_domain[len(prefix):]
    blog_domain = blog_domain.rstrip("/").strip()
    # Diagnostics only (lengths, never values — GitHub masks secrets anyway).
    print(f"hatena_id len={len(hatena_id)} "
          f"api_key len={len(api_key)} blog_domain len={len(blog_domain)}")
    if not hatena_id or not api_key or not blog_domain:
        missing = [n for n, v in
                   (("HATENA_ID", hatena_id), ("HATENA_API_KEY", api_key),
                    ("HATENA_BLOG_DOMAIN", blog_domain)) if not v]
        raise SystemExit(
            "FAILED: missing secrets: " + ", ".join(missing) +
            " (add them in repo Settings > Secrets and variables > Actions)")

    article_path = os.environ.get("ARTICLE", "articles/01-ai-blog-system.md")
    image_path = os.environ.get("IMAGE", "assets/01-ai-blog-system/eyecatch.png")

    with open(article_path, encoding="utf-8") as f:
        meta, body_md = parse_frontmatter(f.read())
    title = meta.get("title", "")
    category = meta.get("category", "")
    tags = re.findall(r"[\w\u3040-\u30ff\u4e00-\u9fff\-]+",
                      meta.get("tags", "").strip("[]"))
    if not title:
        raise SystemExit("FAILED: frontmatter has no title")
    print(f"title: {title}")
    print(f"category: {category} / tags: {tags}")

    # 1. Upload eyecatch to Fotolife.
    with open(image_path, "rb") as f:
        img_b64 = base64.b64encode(f.read()).decode()
    entry = (
        '<entry xmlns="http://purl.org/atom/ns#">'
        "<title>eyecatch.png</title>"
        '<content mode="base64" type="image/png">' + img_b64 + "</content>"
        "</entry>"
    )
    status, resp = post_xml("https://f.hatena.ne.jp/atom/post/",
                            entry.encode(), hatena_id, api_key)
    print(f"fotolife upload: HTTP {status}")
    root = ET.fromstring(resp)
    syntax_el = root.find(f"{{{HATENA_NS}}}syntax")
    if syntax_el is None or not syntax_el.text:
        raise SystemExit("FAILED: Fotolife response has no hatena:syntax")
    syntax = syntax_el.text.strip()
    print(f"fotolife syntax: {syntax}")

    # 2. Markdown -> HTML, style the headings, apply the entry template.
    html_body = markdown.markdown(body_md, extensions=["extra", "sane_lists"])
    html_body = apply_heading_styles(html_body)
    content_html = render_entry_html(
        title, syntax, html_body, category=meta.get("category", ""))

    # 3. POST entry as draft.
    ET.register_namespace("", ATOM_NS)
    ET.register_namespace("app", APP_NS)
    entry_el = ET.Element(f"{{{ATOM_NS}}}entry")
    t = ET.SubElement(entry_el, f"{{{ATOM_NS}}}title")
    t.text = title
    author = ET.SubElement(entry_el, f"{{{ATOM_NS}}}author")
    name = ET.SubElement(author, f"{{{ATOM_NS}}}name")
    name.text = hatena_id
    content_el = ET.SubElement(entry_el, f"{{{ATOM_NS}}}content")
    content_el.set("type", "text/html")
    content_el.text = content_html
    for cat in [category] + tags:
        if cat:
            c = ET.SubElement(entry_el, f"{{{ATOM_NS}}}category")
            c.set("term", cat)
    draft = ET.SubElement(entry_el, f"{{{APP_NS}}}draft")
    draft.text = "yes"
    xml_body = ET.tostring(entry_el, encoding="utf-8", xml_declaration=True)

    entry_url = f"https://blog.hatena.ne.jp/{hatena_id}/{blog_domain}/atom/entry"
    status, resp = post_xml(entry_url, xml_body, hatena_id, api_key)
    print(f"blog entry post: HTTP {status}")
    root = ET.fromstring(resp)
    alt = None
    for link in root.findall(f"{{{ATOM_NS}}}link"):
        if link.get("rel") == "alternate":
            alt = link.get("href")
    edit = None
    for link in root.findall(f"{{{ATOM_NS}}}link"):
        if link.get("rel") == "edit":
            edit = link.get("href")
    print("DRAFT CREATED (not published).")
    print(f"draft url: {alt}")
    print(f"edit url: {edit}")
    if alt:
        with open("hatena_draft_url.txt", "w", encoding="utf-8") as f:
            f.write(alt + "\n")


if __name__ == "__main__":
    main()
