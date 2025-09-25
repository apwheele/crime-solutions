'''
Written via ChatGPT
see https://chatgpt.com/share/68d58223-dae8-800e-9f29-02829c14999e
'''

import os
import re
import urllib.parse
import requests
from bs4 import BeautifulSoup

BASE_URL = "https://crimesolutions.ojp.gov/"  # Change this
OUTPUT_DIR = "crime_solutions"
TO_VISIT = set([BASE_URL])
VISITED = set()


def sanitize_filename(name):
    """Replace invalid filename characters with underscore."""
    return re.sub(r'[<>:"/\\|?*]', '_', name)


def local_path_from_url(url, force_html=False):
    """Convert a URL into a local file path, sanitized."""
    parsed = urllib.parse.urlparse(url)
    path = parsed.path

    if not path or path.endswith("/"):
        path = path + "index.html"

    # Only force .html for HTML pages
    if force_html:
        if not os.path.splitext(path)[1]:
            path = path + ".html"

    # Sanitize each path component
    parts = path.lstrip("/").split("/")
    parts = [sanitize_filename(p) for p in parts]
    return os.path.join(OUTPUT_DIR, *parts)


def save_file(local_path, content):
    """Write file to disk, ensuring directories exist."""
    os.makedirs(os.path.dirname(local_path), exist_ok=True)
    with open(local_path, "wb") as f:
        f.write(content)
    print(f"Saved: {local_path}")


def extract_links(url, html_text):
    """Return all same-domain links in the HTML page."""
    soup = BeautifulSoup(html_text, "html.parser")
    tags_attrs = {
        "a": "href",
        "link": "href",
        "script": "src",
        "img": "src"
    }
    new_urls = set()

    for tag, attr in tags_attrs.items():
        for element in soup.find_all(tag):
            link = element.get(attr)
            if not link:
                continue

            full_url = urllib.parse.urljoin(url, link)
            if full_url.startswith(BASE_URL):
                new_urls.add(full_url)
    return new_urls


def process_url(url):
    """Download a URL and save it. Returns new URLs if HTML."""
    try:
        resp = requests.get(url, timeout=15)
        resp.raise_for_status()
    except Exception as e:
        print(f"Failed: {url} ({e})")
        return set()

    content_type = resp.headers.get("Content-Type", "").lower()

    if "text/html" in content_type:
        # Extract new links before rewriting
        new_urls = extract_links(url, resp.text)

        soup = BeautifulSoup(resp.text, "html.parser")
        # Rewrite links to local files
        tags_attrs = {
            "a": "href",
            "link": "href",
            "script": "src",
            "img": "src"
        }

        for tag, attr in tags_attrs.items():
            for element in soup.find_all(tag):
                link = element.get(attr)
                if not link:
                    continue

                full_url = urllib.parse.urljoin(url, link)
                if full_url.startswith(BASE_URL):
                    ext = os.path.splitext(urllib.parse.urlparse(full_url).path)[1].lower()

                    try:
                        if ext in [".css", ".js", ".png", ".jpg", ".jpeg", ".gif", ".svg", ".ico", ".pdf"]:
                            local_ref = os.path.relpath(
                                local_path_from_url(full_url, force_html=False),
                                os.path.dirname(local_path_from_url(url, force_html=True))
                            )
                        else:
                            local_ref = os.path.relpath(
                                local_path_from_url(full_url, force_html=True),
                                os.path.dirname(local_path_from_url(url, force_html=True))
                            )
                    except Exception:
                        # If relpath fails, put the file in root
                        local_ref = sanitize_filename(os.path.basename(full_url))

                    element[attr] = local_ref.replace("\\", "/")
                    TO_VISIT.add(full_url)

        save_file(local_path_from_url(url, force_html=True), soup.prettify("utf-8"))
        return new_urls

    # CSS / JS
    elif any(x in content_type for x in ["text/css", "javascript", "application/javascript"]):
        try:
            save_file(local_path_from_url(url), resp.content)
        except Exception:
            save_file(os.path.join(OUTPUT_DIR, sanitize_filename(os.path.basename(url))), resp.content)
        return set()

    # PDF
    elif "application/pdf" in content_type or url.lower().endswith(".pdf"):
        try:
            save_file(local_path_from_url(url), resp.content)
        except Exception:
            save_file(os.path.join(OUTPUT_DIR, sanitize_filename(os.path.basename(url))), resp.content)
        return set()

    # Images
    elif any(url.lower().endswith(ext) for ext in [".png", ".jpg", ".jpeg", ".gif", ".svg", ".ico"]):
        try:
            save_file(local_path_from_url(url), resp.content)
        except Exception:
            save_file(os.path.join(OUTPUT_DIR, sanitize_filename(os.path.basename(url))), resp.content)
        return set()

    return set()


# ---- Main crawler loop ----
while TO_VISIT:
    current_url = TO_VISIT.pop()
    if current_url in VISITED:
        continue
    VISITED.add(current_url)

    process_url(current_url)
