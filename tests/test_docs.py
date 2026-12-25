"""The examples of the README and of the documentation, executed.

Those of a page run in order, as a single module. An excerpt that can't run
alone is marked `py` instead of `python`: it is not executed.
"""
import re
import pytest
from pathlib import Path


ROOT = Path(__file__).parent.parent
PAGES = [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md"))]
LINK = re.compile(r"\]\(([^)#:]+\.md)?(?:#([^)]+))?\)")


def page_id(page):
    return str(page.relative_to(ROOT))


def get_anchors(page):
    # Without the blocks of code: a comment looks like a title.
    text = re.sub(r"^```.*?^```", "", page.read_text("utf-8"), flags=re.M | re.S)
    return {
        re.sub(r"[^\w\- ]", "", title.lower()).replace(" ", "-")
        for title in re.findall(r"^#+ (.+)$", text, re.M)}


@pytest.mark.parametrize("page", PAGES, ids=page_id)
def test_examples(page):
    text = page.read_text("utf-8")
    namespace = {"__name__": f"docs_{page.stem}"}
    for block in re.finditer(r"^```python\n(.*?)^```", text, re.M | re.S):
        # An error is shown at its line in the page.
        line = text.count("\n", 0, block.start(1))
        code = compile("\n" * line + block[1], str(page), "exec")
        exec(code, namespace)


@pytest.mark.parametrize("page", PAGES, ids=page_id)
def test_links(page):
    for path, anchor in LINK.findall(page.read_text("utf-8")):
        target = page.parent / path if path else page
        assert target.exists(), path
        if anchor:
            assert anchor in get_anchors(target), f"{path}#{anchor}"
