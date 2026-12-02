# 任务三 · 让 DeepSeek Flash 编排原子 Skill

[十题报告](报告.md)记录了两组正式试验，同一题两组各一次。工作台按题号展示这批试验的原评分。自由和干预组各 10/10。原始请求、原生流程、执行轨迹、提交文件与逐题评分位于 [results](results)。

## 启动与回放一题

按仓库根 README 准备课程 Maven 依赖、JDK 8 与 Python 环境，在后端根目录执行。首次加载公开输入可用已有固定版本的本地检出，也可按输入清单获取公开文件。Trafilatura 默认从本目录读取已校验的上周 HTML 快照。

```powershell
$python = (Resolve-Path '.venv/Scripts/python.exe').Path
& $python work/skill-lab-v2/prepare_inputs.py --dataset gittaskbench --case Eparse_02
java '-Dfile.encoding=UTF-8' '-Dloader.main=com.horsecoder.skilllab.liutianyu.SkillLabStarter' -cp core-starter/target/core-starter-1.0.0-executable.jar org.springframework.boot.loader.PropertiesLauncher '--server.address=127.0.0.1' '--server.port=33479' '--eureka.client.enabled=false' "--liutianyu.v2.workspace=$PWD" "--liutianyu.v2.python=$python"
```

本次实跑复用了上周缓存的后端可执行 JAR、JDK 8u514 和 WSL Ubuntu 的课程 Python；Java 启动参数相同，仅 JAR 和解释器路径按本机安装位置传入。前端使用 Node.js 24.18.0、Next.js 16.2.6，从前端根目录启动。完成前端 README 的依赖安装后运行：

```powershell
$env:NEXT_PUBLIC_LTY_WORKFLOW_BACKEND = 'http://127.0.0.1:33479'
node node_modules/next/dist/bin/next dev --webpack --hostname 127.0.0.1 --port 3105
```

打开 [工作台](http://127.0.0.1:3105/liutianyu-skill-lab/workflow)，选择 GitTaskBench 和 Eparse_02。在“任务三 · 正式评分”查看两组结果。点击“载入人工经验干预流程”，再点“运行工作流”。可在执行记录中查看三个节点和 `eparse_cells.jsonl`。这条路径复用已保存的模型编排，模型费用为零。正式评分属于带运行编号的历史试验，新的回放会生成新运行编号。准备全部场景时省去准备命令的两个筛选参数。

## 重新让模型编排（会产生模型费用）

先启动课程后端并准备该题的公开输入。使用本机已授权的 `THINGO_API_KEY` 环境变量，或通过 `THINGO_ENV_FILE` 指向已有本机配置。凭据只在发送请求时读取。本轮目标模型为思高 `deepseek-flash`。在后端根目录使用独立的输出目录复现实验，Eparse_02 会产生自由和干预两次独立试验，每个试验最多 6 个实际转发请求，预算包含修订。每次运行的请求、回复和工作台证据写入输出目录。已开始但中断的试次目录会阻止覆盖和自动重跑。

```powershell
& $python work/skill-lab-v2/task3/experiment.py --out outputs/task3-reproduction --case Eparse_02
```

模型输入包含题面、公开输入清单、共同的 Skill 目录以及工作台端口契约。干预组额外收到人工经验文字，模型自己绑定前驱、端口和交付节点。各题在 `catalog.json` 的 `inputRoot` 加载；使用 `PUT /api/skill-lab/v2/registry/{id}` 装配原子 Skill，`PUT /api/skill-lab/v2/workflows` 注册原生组合流，`POST /api/skill-lab/v2/workflows/run` 按流程 ID 执行。单个编排驱动进程顺序执行，避免同题两个组竞争课程平台的同一流程 ID。

## 独立评分（无模型费用）

在评分端准备固定版本 GitTaskBench `df188a73013393d036442bfb0f323c4c995fa5e1` 和 SkillGenBench `5a8bd61d8191e34fa1bbbffbff7f70db1d2a027d` 的检出，包含本题原评分脚本及参照文件。把评分目录和环境放在工作台公开输入目录之外。配置 `GTB_CHECKOUT`、`SGB_CHECKOUT` 和 `TASK3_PRIVATE_JUDGE` 为这三个实际路径，评分 Python 应具备原评分器依赖（十题涉及 pandas、numpy、pypdf、charset-normalizer 等）。在能读取复现产物的后端根目录执行：

```powershell
& $python work/skill-lab-v2/task3/score.py --out outputs/task3-reproduction --case Eparse_02 --gtb "$env:GTB_CHECKOUT" --sgb "$env:SGB_CHECKOUT" --private "$env:TASK3_PRIVATE_JUDGE"
```

本次使用同一脚本的 `--frozen` 入口对上周冻结的 GitTaskBench 评分包判分；九个脚本逐一核对过固定 Git 版本的 blob。SkillGenBench 脚本 SHA-256 与上周在线试次留存的评分器相同。每题每组的 `result.json` 记录评分器哈希、退出码、Process、Result 与得分；完整 grader 日志和 JSONL 仅在评分端留存。检查请求达限、缺交、执行故障请结合 `stop`、`submitted`、`grading` 与 `score`。若需从已结算的全套结果重建前端展示文件，在后端根目录运行：

```powershell
& $python work/skill-lab-v2/task3/export_workbench.py --out work/skill-lab-v2/task3/results --frontend ../rsi-data-platform
```

十题和原生定义、规则、逐题实际提交与证据随实验分支存档。隐藏评分材料与本机密钥不随仓库分发。
