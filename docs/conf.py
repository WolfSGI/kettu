"""The site of the documentation, made by Sphinx for Read the Docs.

The pages are plain Markdown, readable on GitHub. Three of them come from
elsewhere, and their links are adapted to the site: see `PAGES`.

    pip install -r docs/requirements.txt
    sphinx-build -W --keep-going docs docs/_build/html
"""
import os
import posixpath
import re
import tomllib
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
METADATA = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))["project"]
GITHUB = METADATA["urls"]["Repository"] + "/blob/main/"

# The pages of the site whose text is in another file of the repository.
PAGES = {
    "index": "docs/README.md",
    "start": "README.md",
    "changelog": "CHANGELOG.md",
}
LINK = re.compile(r"\]\(([^)#:\s]+)(#[^)]*)?\)")


project = METADATA["name"]
author = METADATA["authors"][0]["name"]
copyright = author
version = release = METADATA["version"]

extensions = ["myst_parser"]
exclude_patterns = ["_build", "README.md"]
# The titles have the same anchors as on GitHub.
myst_heading_anchors = 4

html_theme = "furo"
html_title = f"{project} {release}"
# Three of the sources are nearly empty: nothing to show.
html_copy_source = False
html_baseurl = os.environ.get("READTHEDOCS_CANONICAL_URL", "/")


def adapt_links(text, origin):
    """Lead to the page of the site, or else to the file on GitHub.
    """
    # The absolute links to the repository are links like the others.
    here = posixpath.relpath(".", posixpath.dirname(origin) or ".")
    text = text.replace(f"]({GITHUB}", f"]({here}/")
    names = {path: name for name, path in PAGES.items()}

    def adapt(match):
        path, anchor = match[1], match[2] or ""
        target = posixpath.normpath(
            posixpath.join(posixpath.dirname(origin), path))
        if target in names:
            return f"]({names[target]}.md{anchor})"
        if posixpath.dirname(target) == "docs":
            return f"]({posixpath.basename(target)}{anchor})"
        if (ROOT / target).exists():
            return f"]({GITHUB}{target}{anchor})"
        return match[0]

    return LINK.sub(adapt, text)


def read_page(app, docname, content):
    origin = PAGES.get(docname, f"docs/{docname}.md")
    if docname in PAGES:
        app.env.note_dependency(ROOT / origin)
        text = (ROOT / origin).read_text("utf-8")
        content[0] = f"{text}\n{content[0]}"
    content[0] = adapt_links(content[0], origin)


def setup(app):
    app.connect("source-read", read_page)
