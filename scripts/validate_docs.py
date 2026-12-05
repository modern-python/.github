# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "Markdown==3.11.4",
#     "pathspec==1.1.1",
#     "pymdown-extensions==13.1.2",
#     "PyYAML==6.0.4",
# ]
# ///

import argparse
import posixpath
from collections.abc import Iterator
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit

import yaml
from markdown import Markdown
from pathspec import GitIgnoreSpec

PAGE_SUFFIXES = {".md", ".markdown", ".mdown", ".mkdn", ".mkd"}


class ConfigLoader(yaml.SafeLoader):
    """Read references to plugin functions as names without importing them."""


ConfigLoader.add_multi_constructor("tag:yaml.org,2002:python/name:", lambda loader, name, node: name)


class LinkParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.destinations: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attribute = {"a": "href", "img": "src"}.get(tag)
        self.destinations.extend(value for name, value in attrs if name == attribute and value)


def nav_entries(nav: object) -> Iterator[str]:
    if isinstance(nav, str):
        path = urlsplit(nav)
        if not (path.scheme or path.netloc):
            yield posixpath.normpath(unquote(path.path))
    elif isinstance(nav, (dict, list)):
        for entry in nav.values() if isinstance(nav, dict) else nav:
            yield from nav_entries(entry)


def patterns(config: dict, key: str) -> GitIgnoreSpec:
    return GitIgnoreSpec.from_lines((config.get(key) or "").splitlines())


def output_path(page: str, directory_urls: bool) -> str:
    path = PurePosixPath(page)
    stem = "index" if path.stem == "README" else path.stem
    if directory_urls and stem != "index":
        return (path.parent / stem / "index.html").as_posix()
    return (path.parent / f"{stem}.html").as_posix()


def validate(config_path: Path) -> list[str]:
    config = yaml.load(config_path.read_text(encoding="utf-8"), Loader=ConfigLoader)
    if not isinstance(config, dict):
        raise ValueError("expected a configuration mapping")
    docs = config_path.parent / config.get("docs_dir", "docs")
    if not docs.is_dir():
        raise ValueError(f"docs_dir does not exist: {docs}")

    policy = config.get("validation") or {}
    links = {**policy, **(policy.get("links") or {})}
    exclude = GitIgnoreSpec.from_lines([".*", "/templates/"]) + patterns(config, "exclude_docs")
    drafts = patterns(config, "draft_docs")
    not_in_nav = patterns(config, "not_in_nav")
    files = {file.relative_to(docs).as_posix() for file in docs.rglob("*") if file.is_file()}
    files = {path for path in files if not exclude.match_file(path) and not drafts.match_file(path)}
    directory_urls = config.get("use_directory_urls", True)
    pages = {
        path: output_path(path, directory_urls)
        for path in files
        if PurePosixPath(path).suffix.lower() in PAGE_SUFFIXES
    }
    indexes = {output for page, output in pages.items() if PurePosixPath(page).stem == "index"}
    for page, output in list(pages.items()):
        if PurePosixPath(page).stem == "README" and output in indexes:
            del pages[page]
            files.remove(page)

    nav = config.get("nav")
    listed = set(nav_entries(nav))
    routes = files | set(pages.values())
    index_routes = {
        posixpath.dirname(route) or "."
        for route in routes
        if posixpath.basename(route) == "index.html"
    }
    routes.update(index_routes)
    messages = []
    markdown = Markdown(extensions=["meta", "attr_list", "md_in_html", "pymdownx.superfences"])
    for page, output in sorted(pages.items()):
        source = docs / page
        location = Path(posixpath.relpath(source, config_path.parent))
        if (
            nav is not None
            and policy.get("omitted_files") == "warn"
            and page not in listed
            and not not_in_nav.match_file(page)
        ):
            messages.append(f"{location}: omitted_files: page is missing from nav")

        parser = LinkParser()
        parser.feed(markdown.reset().convert(source.read_text(encoding="utf-8")))
        parser.close()
        for destination in dict.fromkeys(parser.destinations):
            url = urlsplit(destination)
            if url.scheme or url.netloc or not url.path:
                continue
            if destination.startswith("/"):
                if not destination.startswith("//") and links.get("absolute_links") == "warn":
                    messages.append(f"{location}: absolute_links: root-relative link {destination!r}")
            elif links.get("unrecognized_links") == "warn":
                path = unquote(url.path)
                if posixpath.splitext(path.rstrip("/"))[1]:
                    continue
                candidates = (
                    posixpath.normpath(posixpath.join(posixpath.dirname(base), path))
                    for base in (page, output)
                )
                if routes.isdisjoint(candidates):
                    messages.append(f"{location}: unrecognized_links: unresolved relative link {destination!r}")

    return messages


def main() -> int:
    parser = argparse.ArgumentParser(description="Check docs navigation and links alongside Zensical.")
    parser.add_argument("config", type=Path, nargs="?", default=Path("mkdocs.yml"))
    args = parser.parse_args()
    try:
        messages = validate(args.config)
    except (OSError, ValueError, yaml.YAMLError) as error:
        parser.exit(2, f"{args.config}: {error}\n")
    for message in messages:
        print(message)
    return int(bool(messages))


if __name__ == "__main__":
    raise SystemExit(main())
