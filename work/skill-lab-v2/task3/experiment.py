"""任务三正式编排。工作台走本机 HTTP，付费规划只发往既有 Thingo 端点。"""
import argparse
import hashlib
import http.client
import json
import os
import re
import shutil
import ssl
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parents[2]
LIMIT = 6
MODEL = "deepseek-flash"
HOST = "uniapi.thingo.com.cn"
GROUPS = ("free", "guided")
LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({}))
SYSTEM = """根据公开题面编排能实际执行的 RSI Flow。自行选择原子 Skill、顺序和输入依赖，可按需省略或增加节点。
仅输出 JSON 对象，包含 nodes 和 submitNode。nodes 是按执行顺序排列的 1 到 10 个节点，各有 id（node- 开头，仅 ASCII 字母数字、短横线或下划线）、skillId、input。
从题面输入绑定 {"from":"case","port":"fixtures"}，从前置节点绑定 {"from":"node","nodeId":"该节点id","port":"artifact"}。
运行器提供每个节点的题号、输入目录、输出目录。可绑定的参数是输入来源、端口和前驱。不得虚构额外参数。
目录中的 * 接收任意上游产物。检查类节点可以转发输入。多格式处理 Skill 的实际输出类型按本题产物细化。
submitNode 指定交付目录来自哪个节点。上游未完成时下游不会运行。
只使用给定原子能力。不要访问网络、评分资料或历史答案。"""

def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))

def write(path, value):
    tmp = path.with_suffix(path.suffix+".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    tmp.replace(path)

def rsi(api, method, endpoint, payload=None, timeout=60):
    req=urllib.request.Request(api+endpoint, method=method,
        data=None if payload is None else json.dumps(payload).encode(),
        headers={"Content-Type":"application/json"})
    with LOCAL.open(req,timeout=timeout) as response:
        return json.load(response)

def key():
    value=os.getenv("THINGO_API_KEY")
    if not value and os.getenv("THINGO_ENV_FILE"):
        for line in Path(os.environ["THINGO_ENV_FILE"]).read_text(encoding="utf-8-sig").splitlines():
            name, sep, val=line.partition("=")
            if sep and name.strip()=="THINGO_API_KEY":
                value=val.strip().strip(chr(34)+chr(39))
                break
    if not value:
        raise RuntimeError("本机 THINGO_API_KEY 未配置")
    return value

def prepare_catalog(api, root):
    catalog=rsi(api,"GET","/catalog")
    public=[]
    revisions={}
    for atom in sorted(catalog["skills"],key=lambda s:s["id"]):
        sid=atom["id"]
        if not catalog["registrations"][sid]["loaded"]:
            registration=rsi(api,"PUT","/registry/"+sid,{"action":"register"})
            if not registration["loaded"]:
                raise ValueError("注册未生效 "+sid)
        public.append({k:atom[k] for k in ("id","title","description","inputType","outputType")})
        if atom.get("script"):
            revisions[sid]=hashlib.sha256((BACKEND/atom["script"]).read_bytes()).hexdigest()
    frozen={"skills":public,"scriptSha256":revisions,"model":MODEL,"limit":LIMIT,
        "promptSha256":hashlib.sha256(SYSTEM.encode()).hexdigest(),
        "rulesSha256":hashlib.sha256((HERE/"rules.json").read_bytes()).hexdigest(),
        "casesSha256":hashlib.sha256((HERE/"cases.json").read_bytes()).hexdigest()}
    snapshot=root/"settings.json"
    if snapshot.exists() and read(snapshot)!=frozen:
        raise RuntimeError("冻结的正式实验配置发生变化")
    write(snapshot,frozen)
    return catalog,public

def plan_nodes(raw, known):
    content=raw.strip()
    if content.startswith("```") and content.endswith("```"):
        content=content.partition("\n")[2][:-3].strip()
    result=json.loads(content)
    if not isinstance(result,dict) or not isinstance(result.get("nodes"),list) or not 1<=len(result["nodes"])<=10:
        raise ValueError("nodes 需要含 1–10 个节点")
    previous=set()
    for node in result["nodes"]:
        if not isinstance(node,dict) or set(node)!={"id","skillId","input"}:
            raise ValueError("节点只接受 id、skillId、input")
        nid=node["id"]
        if not isinstance(nid,str) or not re.fullmatch(r"node-[a-zA-Z0-9_-]{1,100}",nid) or nid in previous:
            raise ValueError("节点 ID 非法或重复")
        if node["skillId"] not in known:
            raise ValueError("未注册的 Skill ID")
        port=node["input"]
        if port!={"from":"case","port":"fixtures"} and not (
                isinstance(port,dict) and set(port)=={"from","port","nodeId"} and port["from"]=="node"
                and port["port"]=="artifact" and port["nodeId"] in previous):
            raise ValueError("输入应绑定场景或已经定义的前驱输出端口")
        previous.add(nid)
    if result.get("submitNode") not in previous:
        raise ValueError("需选择有效的产物交付节点")
    return result

def request(messages, token, folder, number):
    payload={"model":MODEL,"messages":messages,"temperature":0.2,"thinking":{"type":"disabled"},"max_tokens":2200,"stream":False}
    write(folder/f"request-{number}.json",payload)
    client=http.client.HTTPSConnection(HOST,timeout=100,context=ssl.create_default_context())
    try:
        client.connect()
        # 收到响应前发生中断时按可能已转发占用预算，保留不确定性，不重发。
        (folder/f"dispatch-{number}").touch(exist_ok=False)
        client.request("POST","/v1/chat/completions",json.dumps(payload).encode(),{
                    "Authorization":"Bearer "+token,"Content-Type":"application/json"})
        response=client.getresponse()
        if response.status!=200:
            raise RuntimeError("思高 HTTP "+str(response.status))
        raw=json.loads(response.read())
        write(folder/f"response-{number}.json",raw)
        return raw["choices"][0]
    finally:
        client.close()

def trial(api, out, case, group, public, fixture_type, rules, token):
    folder=out/case["id"]/group
    folder.parent.mkdir(parents=True,exist_ok=True)
    if (folder/"result.json").is_file():
        print(case["id"],group,"已有正式记录",flush=True)
        return
    folder.mkdir(exist_ok=False)
    state=dict(caseId=case["id"],dataset=case["dataset"],group=group,requests=0,possibleRequests=0,
               generated=False,registered=False,executed=False,submitted=False,score=None,stop=None)
    data={"题面":case["statement"],"题号":case["id"],"公开输入文件":list(case["files"]),
          "场景输入类型":fixture_type,"预期文件或目录名":case["output"],"原子Skill":public}
    if group in ("guided", "retrieved") and rules:
        data["人工经验"]=[{k:r[k] for k in ("id","condition","rule","dependency")} for r in rules]
    messages=[{"role":"system","content":SYSTEM},{"role":"user","content":json.dumps(data,ensure_ascii=False)}]
    known={s["id"] for s in public}
    start=time.monotonic()
    try:
        for number in range(1,LIMIT+1):
            choice=request(messages,token,folder,number)
            if choice.get("finish_reason")=="length":
                state["stop"]="令牌达限"
                break
            content=choice["message"]["content"]
            try:
                plan=plan_nodes(content,known)
                workflow={"dataset":case["dataset"],"caseId":case["id"],"nodes":plan["nodes"]}
                state["generated"]=True
                write(folder/"workflow.json",workflow)
                compiled=rsi(api,"PUT","/workflows",workflow)
            except (ValueError,TypeError,KeyError,urllib.error.HTTPError) as err:
                if isinstance(err,urllib.error.HTTPError):
                    if err.code not in (400,409,422): raise
                    feedback=json.loads(err.read()).get("error",str(err))
                else:
                    feedback=str(err)
                write(folder/f"validation-{number}.json",{"error":feedback})
                messages.extend([{"role":"assistant","content":content},{"role":"user","content":"校验返回 "+feedback+"。请返回修订后的完整方案。"}])
                state["stop"]="请求达限" if number==LIMIT else "校验未通过"
                continue
            state["registered"]=True
            write(folder/"native-flow.json",compiled)
            run=rsi(api,"POST","/workflows/run",{"flowId":compiled["id"]},timeout=1250)
            write(folder/"trace.json",run)
            state.update(executed=bool(run["nodes"]),runId=run["id"],executionStatus=run["status"],submitNode=plan["submitNode"])
            selected=next((n for n in run["nodes"] if n["id"]==plan["submitNode"] and n["status"]=="passed"),None)
            if selected:
                path=BACKEND/selected["outputDirectory"]/case["output"]
                if path.is_file() or path.is_dir() and any(p.is_file() for p in path.rglob("*")):
                    target=folder/"submission"/case["output"]
                    target.parent.mkdir()
                    if path.is_dir(): shutil.copytree(path,target)
                    else: shutil.copyfile(path,target)
                    state["submitted"]=True
            if run["status"]!="passed":
                errors=" ".join((n.get("error") or "") for n in run["nodes"])
                state["stop"]="运行超时" if "超时" in errors or "状态 124" in errors else "执行故障"
            else:
                state["stop"]="已交付" if state["submitted"] else "缺交"
            break
    except (TimeoutError,OSError,ValueError,RuntimeError,KeyError,http.client.HTTPException) as err:
        state["stop"]="通信超时" if isinstance(err,TimeoutError) else "通信或运行故障"
        state["error"]=str(err)
    finally:
        state["requests"]=len(list(folder.glob("response-*.json")))
        state["possibleRequests"]=len(list(folder.glob("dispatch-*")))
        state["elapsedSeconds"]=round(time.monotonic()-start,2)
        write(folder/"result.json",state)
        print(case["id"],group,state["stop"],"API",state["requests"],flush=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api",default="http://127.0.0.1:33479/api/skill-lab/v2")
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--case",action="append",required=True)
    args=parser.parse_args()
    if not re.fullmatch(r"http://127\.0\.0\.1:\d+/api/skill-lab/v2",args.api): parser.error("课程后端须为本机地址")
    args.out.mkdir(parents=True,exist_ok=True)
    token=key()
    catalog,public=prepare_catalog(args.api,args.out)
    defs={s["id"]:s for s in public}
    fixtures={(d["dataset"],c["id"]):c for d in catalog["datasets"] for c in d["cases"]}
    cases=read(HERE/"cases.json")
    if set(args.case)-{c["id"] for c in cases}: parser.error("题号不在清单中")
    for case in cases:
        if case["id"] not in args.case: continue
        fixture=fixtures[(case["dataset"],case["id"])]
        files={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (BACKEND/fixture["inputRoot"]).iterdir() if p.is_file()}
        if files!=case["files"]: raise ValueError("公开输入与冻结清单不同")
        for group in GROUPS:
            trial(args.api,args.out,case,group,public,defs[fixture["skillId"]]["inputType"],read(HERE/"rules.json"),token)

if __name__=="__main__":
    main()
