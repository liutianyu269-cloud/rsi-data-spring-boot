"""Export the content of a published HTML snapshot as Markdown."""

import argparse
from pathlib import Path

from trafilatura import extract


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case_id", choices=("Trafilatura_02",))
    parser.add_argument("input_root", type=Path)
    parser.add_argument("output_root", type=Path)
    args = parser.parse_args()
    url = (args.input_root / f"{args.case_id}_input.txt").read_text(encoding="utf-8").strip()
    page = (args.input_root / "article.html").read_bytes()
    markdown = extract(page, url=url, output_format="markdown", include_comments=False,
                       include_links=True, favor_recall=True)
    if not markdown or not markdown.strip():
        raise ValueError("The saved page has no extractable Markdown content")
    args.output_root.mkdir(parents=True, exist_ok=True)
    (args.output_root / "article.md").write_text(markdown.rstrip() + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
