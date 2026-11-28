"""Replay the ten human-edited frontend cases through the course RSI Flow API."""

import argparse
import json
from pathlib import Path
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[1]
FRONTEND_CASES = REPO.parent / "rsi-data-platform/app/liutianyu-skill-lab/workflow/cases"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def request(api, path, method="GET", body=None):
    payload = None if body is None else json.dumps(body).encode("utf-8")
    headers = {"Content-Type": "application/json"} if payload is not None else {}
    with urlopen(Request(api + path, data=payload, headers=headers, method=method), timeout=150) as response:
        return json.load(response)


def run_case(api, number, workflow, output):
    nodes = workflow["nodes"]
    for skill_id in dict.fromkeys(node["skillId"] for node in nodes):
        request(api, f"/registry/{skill_id}", "PUT", {"action": "register"})
    config = request(api, "/workflows", "PUT", workflow)
    registered = [node for node in config["nodes"] if node["type"] == "flow"]
    expected = [(node["id"], node["skillId"]) for node in nodes]
    actual = [(node["id"], node["reference"].rsplit("/", 1)[-1]) for node in registered]
    if actual != expected:
        raise RuntimeError(f"Case {number}: the generated flow does not match the frontend nodes")

    checked_in = ROOT / "cases" / f"case{number}.json"
    if checked_in.is_file() and read_json(checked_in) != config:
        raise RuntimeError(f"Case {number}: the native flow differs from {checked_in.name}")
    write_json(output / f"case{number}.json", config)

    run = request(api, "/workflows/run", "POST", {"flowId": config["id"]})
    write_json(output / f"result{number}.json", run)
    if run["flowId"] != config["id"] or run["status"] != "passed":
        raise RuntimeError(f"Case {number}: see {output / f'result{number}.json'}")
    if [node["id"] for node in run["nodes"]] != [node["id"] for node in nodes]:
        raise RuntimeError(f"Case {number}: the executed nodes do not match the frontend nodes")
    print(f"Case {number}: {workflow['caseId']} passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", default="http://127.0.0.1:33479/api/skill-lab/v2")
    parser.add_argument("--frontend-cases", type=Path, default=FRONTEND_CASES)
    parser.add_argument("--case", type=int, choices=range(1, 11))
    parser.add_argument("--output", type=Path, default=REPO / "outputs" / "typical-cases")
    args = parser.parse_args()

    args.output.mkdir(parents=True, exist_ok=True)
    case_numbers = [args.case] if args.case is not None else range(1, 11)
    for number in case_numbers:
        workflow = read_json(args.frontend_cases / f"case{number}.json")
        run_case(args.api.rstrip("/"), number, workflow, args.output)


if __name__ == "__main__":
    main()
