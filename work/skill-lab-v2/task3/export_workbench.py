"""导出工作台可读的正式分数和模型工作流，仅在全部试次已结算后发布。"""
import argparse
from pathlib import Path
from experiment import HERE, GROUPS, read, write

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--frontend",type=Path,required=True)
    args=parser.parse_args()
    cases=[]
    for case in read(HERE/"cases.json"):
        trials=[]
        for group in GROUPS:
            folder=args.out/case["id"]/group
            result=read(folder/"result.json")
            if not result.get("grading"): raise ValueError("尚未判分 "+str(folder))
            trial={k:result.get(k) for k in ("group","score","stop","requests","runId")}
            trial["workflow"]=read(folder/"workflow.json") if result["registered"] else None
            trials.append(trial)
        cases.append({"dataset":case["dataset"],"id":case["id"],"trials":trials})
    write(args.frontend/"app/liutianyu-skill-lab/workflow/task3-results.json",cases)
if __name__=="__main__":
    main()
