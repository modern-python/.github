from pathlib import Path

import pytest

from scripts.validate_docs import validate


@pytest.fixture
def site(tmp_path: Path) -> Path:
    config = tmp_path / "mkdocs.yml"
    config.write_text(
        """docs_dir: content
nav:
  - Home: index.md
  - Guides:
    - Install: guide/README.md
    - External: https://example.com/
exclude_docs: |
  /agents/
not_in_nav: |
  /hidden.md
validation:
  omitted_files: warn
  links:
    absolute_links: warn
    unrecognized_links: warn
""",
        encoding="utf-8",
    )
    for name in ("index.md", "guide/README.md", "hidden.md", "agents/private.md"):
        page = tmp_path / "content" / name
        page.parent.mkdir(parents=True, exist_ok=True)
        page.write_text("# Page\n", encoding="utf-8")
    return config


def test_reports_only_included_pages_missing_from_nav(site: Path) -> None:
    docs = site.parent / "content"
    (docs / "orphan.md").write_text("# Page\n", encoding="utf-8")
    (docs / "README.md").write_text("# Superseded by index\n", encoding="utf-8")
    assert validate(site) == ["content/orphan.md: omitted_files: page is missing from nav"]


def test_reports_root_relative_and_unrecognized_reference_links(site: Path) -> None:
    (site.parent / "content/index.md").write_text(
        "[Broken][missing]\n\n[Root](/guide/index.html)\n\n[missing]: missing-route?x=1#anchor\n",
        encoding="utf-8",
    )
    assert validate(site) == [
        "content/index.md: unrecognized_links: unresolved relative link 'missing-route?x=1#anchor'",
        "content/index.md: absolute_links: root-relative link '/guide/index.html'",
    ]


def test_accepts_local_routes_assets_and_links_outside_scope(site: Path) -> None:
    docs = site.parent / "content"
    (docs / "download").touch()
    (docs / "index.md").write_text(
        """[Guide](guide/#start) [Asset](download) [External](//example.com/path)
[Fragment](#start) [Source link](missing.md)
```markdown
[Example](/not-a-link)
```
""",
        encoding="utf-8",
    )
    assert validate(site) == []


@pytest.mark.parametrize("mode", ["relative_to_docs", "ignore"])
def test_honors_absolute_link_policy(site: Path, mode: str) -> None:
    site.write_text(site.read_text(encoding="utf-8").replace("absolute_links: warn", f"absolute_links: {mode}"))
    (site.parent / "content/index.md").write_text("[Guide](/guide/README.md#start)\n", encoding="utf-8")
    assert validate(site) == []


def test_implicit_navigation_does_not_report_orphans(site: Path) -> None:
    site.write_text("docs_dir: content\nvalidation:\n  omitted_files: warn\n", encoding="utf-8")
    assert validate(site) == []
