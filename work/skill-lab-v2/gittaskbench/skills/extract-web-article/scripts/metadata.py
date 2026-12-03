"""Read title, author, date and URL from a published HTML snapshot."""

import argparse
from pathlib import Path

from trafilatura import extract_metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case_id", choices=("Trafilatura_03",))
    parser.add_argument("input_root", type=Path)
    parser.add_argument("output_root", type=Path)
    args = parser.parse_args()
    url = (args.input_root / f"{args.case_id}_input.txt").read_text(encoding="utf-8").strip()
    page = (args.input_root / "article.html").read_bytes()
    metadata = extract_metadata(page, default_url=url)
    if metadata is None or not metadata.title:
        raise ValueError("The saved page has no readable title metadata")
    values = {"title": metadata.title, "author": metadata.author, "date": metadata.date,
              "url": metadata.url or url}
    lines = [f"{label}: {(' '.join(str(value).split()) if value else '')}"
             for label, value in values.items()]
    args.output_root.mkdir(parents=True, exist_ok=True)
    (args.output_root / "metadata.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
