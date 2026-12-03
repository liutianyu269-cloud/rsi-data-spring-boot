"""在隔离评分端调用冻结的原脚本，仅把退出状态和原生布尔判定写回实验记录。"""
import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from experiment import HERE, read, write

def native_grader(case, frozen, sgb, gtb):
    cid=case["id"]
    if case["dataset"]=="skillgenbench":
        if cid == "Pillow_gen01":
            return sgb/"skill_evaluation/code_repo/pillow"/cid/"tests/test_outputs.py", None
        task=sgb/"skill_evaluation/code_repo/pypdf2"/cid
        return task/"tests/test_script.py", task/"context/groundtruth/PyPDF2_03/gt.json"
    if gtb:
        references={"Eparse_02":"gt.txt","Eparse_03":"gt.json","NeuroKit_02":"gt.csv",
                    "Trafilatura_01":"gt.txt","PDFPlumber_02":"gt.csv","PyPDF2_02":"gt",
                    "Faker_03":"gt.txt","NeuroKit_01":"gt.csv","PDFPlumber_03":"gt.txt"}
        references.update({"PyPDF2_01": "gt.txt", "Eparse_01": "gt.txt", "PDFPlumber_01": "gt.txt",
                           "NeuroKit_03": "gt.csv", "PyPDF2_03": "gt.json",
                           "Trafilatura_02": "gt.md", "Trafilatura_03": "gt.txt"})
        reference = gtb/"groundtruth"/cid/references[cid] if cid not in {"Faker_01", "Faker_02"} else None
        return gtb/"test_scripts"/cid/"test_script.py", reference
    for root in frozen:
        entry=next((t for t in read(root/"index.json")["tasks"] if t["id"]==cid),None)
        if entry:
            if entry["output"]!=case["output"]: raise ValueError("评分产物名有差异")
            return root/entry["grader"], root/entry["reference"] if entry["reference"] else None
    raise ValueError("未找到对应原评分器")

def grade(case, folder, private, frozen, sgb, python, gtb):
    state=read(folder/"result.json")
    if state.get("grading") in ("有效评分","缺交","未评分"): return
    if not state["submitted"]:
        state["grading"]="缺交" if state["stop"]=="缺交" else "未评分"
    else:
        try:
            script,reference=native_grader(case,frozen,sgb,gtb)
            if not script.is_file() or reference and not reference.exists(): raise FileNotFoundError("缺少原评分器或参考资料")
            private.mkdir(parents=True,exist_ok=True)
            native=private/"native.jsonl"
            # 原评分器以追加模式输出。每次独立评分使用新的文件。
            with tempfile.TemporaryDirectory(dir=private) as temp:
                record=Path(temp)/"native.jsonl"
                args=[str(python),"-B",str(script),"--output",str(folder/"submission"/case["output"]),"--result",str(record)]
                if reference: args+=["--groundtruth",str(reference)]
                with (private/"grader.log").open("wb") as log:
                    run=subprocess.run(args,cwd=temp,stdout=log,stderr=subprocess.STDOUT,timeout=120)
                if run.returncode:
                    raise RuntimeError("原评分进程退出 "+str(run.returncode))
                if not record.is_file():
                    raise RuntimeError("原评分器未生成结果文件，检查 grader.log")
                rows=[json.loads(l) for l in record.read_text(encoding="utf-8-sig").splitlines() if l.strip()]
                if len(rows)!=1 or not all(type(rows[0].get(k)) is bool for k in ("Process","Result")): raise ValueError("原评分输出无效")
                native.write_bytes(record.read_bytes())
            process,success=rows[0]["Process"],rows[0]["Result"]
            state["judge"]={"Process":process,"Result":success,"sha256":hashlib.sha256(script.read_bytes()).hexdigest(),"exitCode":run.returncode}
            comments = rows[0].get("comments", "")
            if isinstance(comments, str) and "Traceback (most recent call last):" in comments:
                raise RuntimeError("原评分器记录 Python 异常，判分结果不可用")
            if not process: raise RuntimeError("原评分器返回 Process=false，须核对隔离端日志")
            state.update(score=int(success),grading="有效评分")
            state.pop("gradingError", None)
        except (OSError,ValueError,RuntimeError,subprocess.TimeoutExpired) as error:
            state.update(score=None,grading="评分故障",gradingError=str(error))
    write(folder/"result.json",state)
    print(case["id"],state["group"],state["grading"],state["score"],flush=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--private",type=Path,required=True)
    source=parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--frozen",type=Path,action="append",help="上周冻结的私有评分目录，可多次指定")
    source.add_argument("--gtb",type=Path,help="固定版本 GitTaskBench 检出的根目录")
    parser.add_argument("--sgb",type=Path,required=True)
    parser.add_argument("--python",type=Path,default=Path(sys.executable))
    parser.add_argument("--case",action="append")
    parser.add_argument("--case-list",type=Path,default=HERE/"cases.json")
    parser.add_argument("--group",action="append",choices=("free","guided","retrieved"))
    args=parser.parse_args()
    for case in read(args.case_list):
        if args.case and case["id"] not in args.case: continue
        for group in args.group or ("free","guided"):
            folder=(args.out/case["id"]/group).resolve()
            if (folder/"result.json").is_file():
                grade(case,folder,(args.private/case["id"]/group).resolve(),[p.resolve() for p in args.frozen or []],
                      args.sgb.resolve(),args.python.absolute(),args.gtb.resolve() if args.gtb else None)

if __name__=="__main__":
    main()
