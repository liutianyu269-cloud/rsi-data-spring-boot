"""运行三组留出题对照。规则索引由上周的人工流程和注册目录构建。"""

import argparse
import hashlib
import re
from pathlib import Path

from experiment import BACKEND, HERE, key, prepare_catalog, read, trial, write

GROUP_ORDERS = (
    ("free", "guided", "retrieved"),
    ("guided", "retrieved", "free"),
    ("retrieved", "free", "guided"),
)
RETRIEVAL_LIMIT = 2
RETRIEVAL_DIR = HERE / "retrieval"


def catalog_types(catalog):
    skills = {skill["id"]: skill for skill in catalog["skills"]}
    fixtures = {(dataset["dataset"], case["id"]): case
                for dataset in catalog["datasets"] for case in dataset["cases"]}
    return skills, fixtures


def build_index(rules, skills, fixtures):
    index = []
    for rule in rules:
        workflow = read(HERE / "historical-workflows" / rule["source"])
        fixture = fixtures[(workflow["dataset"], workflow["caseId"])]
        if [node["skillId"] for node in workflow["nodes"]] != rule["historicalNodes"]:
            raise ValueError(f"历史流程与规则来源不一致 {rule['id']}")
        index.append({
            "id": rule["id"],
            "condition": rule["condition"],
            "source": rule["source"],
            "inputType": skills[workflow["nodes"][0]["skillId"]]["inputType"],
            "outputSuffix": Path(fixture["expectedOutput"]).suffix.lower(),
        })
    return index


def retrieve(case, input_type, index):
    query = case["statement"].lower()
    suffix = Path(case["output"]).suffix.lower()
    candidates = []
    for entry in index:
        if entry["inputType"] != input_type:
            continue
        terms = re.findall(r"[a-zA-Z]+|[\u4e00-\u9fff]{2}", entry["condition"].lower())
        matches = sorted({term for term in terms if term in query})
        same_format = bool(suffix and suffix == entry["outputSuffix"])
        candidates.append({
            "id": entry["id"],
            "matchedTerms": matches,
            "matchingOutputFormat": same_format,
            "score": len(matches) + 2 * int(same_format),
        })
    candidates.sort(key=lambda item: (-item["score"], int(item["id"][1:])))
    return {
        "inputType": input_type,
        "outputSuffix": suffix,
        "candidates": candidates,
        "selected": [item["id"] for item in candidates[:RETRIEVAL_LIMIT]],
        "fallback": None if candidates else "场景输入端口没有兼容的历史规则",
    }


def run(api, output, case_list):
    output.mkdir(parents=True, exist_ok=True)
    cases = read(case_list)
    rules = read(HERE / "rules.json")
    by_id = {rule["id"]: rule for rule in rules}
    catalog, public_skills = prepare_catalog(api, output)
    skills, fixtures = catalog_types(catalog)
    index = build_index(rules, skills, fixtures)
    decisions = {}
    for position, case in enumerate(cases):
        order = GROUP_ORDERS[position % len(GROUP_ORDERS)]
        fixture = fixtures[(case["dataset"], case["id"])]
        input_type = skills[fixture["skillId"]]["inputType"]
        root = BACKEND / fixture["inputRoot"]
        files = {path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                 for path in root.rglob("*") if path.is_file()}
        if files != case["files"]:
            raise ValueError(f"留出题输入与冻结清单不同 {case['id']}")
        decisions[case["id"]] = {**retrieve(case, input_type, index), "groupOrder": list(order)}
    frozen = {
        "caseListSha256": hashlib.sha256(case_list.read_bytes()).hexdigest(),
        "retrieverSha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "topK": RETRIEVAL_LIMIT,
        "index": index,
        "decisions": decisions,
    }
    snapshot = output / "retrieval.json"
    if snapshot.exists() and read(snapshot) != frozen:
        raise RuntimeError("留出题的检索条件发生变化")
    write(snapshot, frozen)
    token = key()
    for case in cases:
        decision = decisions[case["id"]]
        experience = {
            "free": [],
            "guided": rules,
            "retrieved": [by_id[rule_id] for rule_id in decision["selected"]],
        }
        for group in decision["groupOrder"]:
            trial(api, output, case, group, public_skills, decision["inputType"], experience[group], token)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", default="http://127.0.0.1:33479/api/skill-lab/v2")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--case-list", type=Path, default=RETRIEVAL_DIR / "cases.json")
    args = parser.parse_args()
    if not re.fullmatch(r"http://127\.0\.0\.1:\d+/api/skill-lab/v2", args.api):
        parser.error("课程后端须为本机地址")
    run(args.api, args.out, args.case_list)


if __name__ == "__main__":
    main()
