"""Keep the checkout's Markdown index, local links and Python examples usable."""
import re
import subprocess
import sys
import unittest
from xml.etree import ElementTree
from pathlib import Path
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
GUIDES = sorted(ROOT.glob("*.md")) + sorted((ROOT / "docs").rglob("*.md"))
LINK = re.compile(r'\]\(([^\s)]+)\)')
PYTHON = re.compile(r"^```python\n(.*?)^```$", re.MULTILINE | re.DOTALL)


def headings(markdown):
    """Match simple ATX headings used by these guides, including repeated IDs."""
    used = set()
    for title in re.findall(r"^#{1,6} (.+)$", markdown, re.MULTILINE):
        base = re.sub(r"[^\w -]", "", title.lower()).replace(" ", "-")
        slug = base
        count = 0
        while slug in used:
            count += 1
            slug = f"{base}-{count}"
        used.add(slug)
    return used


class Documentation(unittest.TestCase):
    def test_readme_indexes_all_guides(self):
        links = {urlsplit(link).path for link in LINK.findall(README.read_text(encoding="utf8"))}
        for path in [*GUIDES, ROOT / "LICENSE"]:
            if path != README:
                self.assertIn(path.relative_to(ROOT).as_posix(), links)

    def test_visual_guide(self):
        guide = (ROOT / "docs/VISUALS.md").read_text(encoding="utf8")
        for image in (ROOT / "docs/diagrams").glob("*.svg"):
            self.assertIn(f"(diagrams/{image.name})", guide)
            root = ElementTree.parse(image).getroot()
            self.assertTrue(root.findtext("{*}title"))
            self.assertTrue(root.findtext("{*}desc"))

    def test_flowcharts_have_visual_guide_links(self):
        guide = ROOT / "docs/VISUALS.md"
        index = guide.read_text(encoding="utf8")
        for page in [*ROOT.glob("*.md"), *ROOT.glob("docs/*.md"), *ROOT.glob("lab/*.md")]:
            if page == guide:
                continue
            for section in re.split(r"^#{1,6} ", page.read_text(encoding="utf8"), flags=re.MULTILINE):
                if "```mermaid" in section:
                    title = section.splitlines()[0]
                    anchor = re.sub(r"[^\w -]", "", title.lower()).replace(" ", "-")
                    self.assertIn(f"{page.name}#{anchor})", index)

    def test_local_links_and_sections(self):
        for path in GUIDES:
            source = path.read_text(encoding="utf8")
            self.assertEqual(source.count("```") % 2, 0, path)
            for link in LINK.findall(source):
                url = urlsplit(link)
                if url.scheme or url.netloc:
                    continue
                with self.subTest(guide=path.name, link=link):
                    target = (path.parent / unquote(url.path)).resolve() if url.path else path
                    self.assertTrue(target.is_relative_to(ROOT) and target.exists(), link)
                    if url.fragment and target.suffix == ".md":
                        self.assertIn(unquote(url.fragment), headings(target.read_text(encoding="utf8")))

    def test_python_examples(self):
        # Treat fenced Python examples as reviewed test code, one process per example.
        for path in GUIDES:
            for i, code in enumerate(PYTHON.findall(path.read_text(encoding="utf8"))):
                with self.subTest(guide=path.name, example=i+1):
                    run = subprocess.run([sys.executable, "-c", code], cwd=ROOT,
                                         text=True, capture_output=True, timeout=30)
                    self.assertEqual(run.returncode, 0, run.stderr)
