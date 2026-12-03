"""Fetch only the pinned public inputs for the course workbench."""

import argparse
from hashlib import sha1, sha256
import json
from pathlib import Path
import subprocess
from time import sleep
from urllib.parse import quote
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parent


def blob_id(content):
    return sha1(f"blob {len(content)}\0".encode("ascii") + content).hexdigest()


def download(url):
    request = Request(url, headers={"User-Agent": "RSI-Course-Workbench"})
    for attempt in range(2):
        try:
            with urlopen(request, timeout=60) as response:
                return response.read()
        except (OSError, TimeoutError):
            if attempt == 1:
                raise
            sleep(1)


def prepare_case(info, dataset, case_id, article_html, local_benchmarks):
    destination = ROOT / dataset / "inputs" / case_id
    destination.mkdir(parents=True, exist_ok=True)
    base = f"https://raw.githubusercontent.com/QuantaAlpha/{info['source']}/{info['revision']}"
    for entry in info["cases"][case_id]:
        target = destination / entry["file"]
        if target.is_file() and blob_id(target.read_bytes()) == entry["blob"]:
            continue
        if local_benchmarks is None:
            content = download(f"{base}/{quote(entry['path'], safe='/')}")
        else:
            source = local_benchmarks / info["source"]
            content = subprocess.check_output(
                ["git", "-C", str(source), "cat-file", "blob", f"{info['revision']}:{entry['path']}"]
            )
        if blob_id(content) != entry["blob"]:
            raise ValueError(f"{case_id}: checksum mismatch for {entry['path']}")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)

    if case_id in {"Trafilatura_02", "Trafilatura_03"}:
        case_list = json.loads((ROOT / "task3/lightweight/cases.json").read_text(encoding="utf-8"))
        expected = next(case["files"]["article.html"] for case in case_list if case["id"] == case_id)
        source = ROOT / "task3/lightweight/snapshots" / f"{case_id}.html"
        content = source.read_bytes()
        if sha256(content).hexdigest() != expected:
            raise ValueError(f"{case_id}: HTML 快照校验失败")
        (destination / "article.html").write_bytes(content)
    elif case_id == "Trafilatura_01":
        snapshot = destination / "article.html"
        source = article_html if article_html is not None else ROOT / "task3/article.html"
        content = source.read_bytes()
        if sha256(content).hexdigest() != "9e39c6b3bc89cb0fc03c7b2f5be14e08b422fd39425ddcd97cd5b433c268013e":
            raise ValueError("Trafilatura_01 需要上周固定的 HTML 快照")
        snapshot.write_bytes(content)
    print(f"{dataset}/{case_id}: ready")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=("gittaskbench", "skillgenbench"))
    parser.add_argument("--case", dest="case_id", help="Fetch only this case; defaults to all cases")
    parser.add_argument("--article-html", type=Path, help="Use a previously saved Trafilatura page")
    parser.add_argument("--local-benchmarks", type=Path,
                        help="Use local SkillGenBench and GitTaskBench repositories in this parent directory")
    args = parser.parse_args()

    manifest = json.loads((ROOT / "inputs-manifest.json").read_text(encoding="utf-8"))
    cases = [(dataset, case_id) for dataset, info in manifest.items()
             for case_id in info["cases"]
             if (args.dataset is None or args.dataset == dataset)
             and (args.case_id is None or args.case_id == case_id)]
    if not cases:
        parser.error("No case matched")
    for dataset, case_id in cases:
        prepare_case(manifest[dataset], dataset, case_id, args.article_html, args.local_benchmarks)


if __name__ == "__main__":
    main()
