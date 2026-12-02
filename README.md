# rsi-data-spring-boot

## 任务三 · DeepSeek Flash 编排实验

工作台接入了固定十题和两组真实运行。启动后端、回放一题、付费调用模型重新编排、独立评分的命令见[任务三复现说明](work/skill-lab-v2/task3/README.md)。逐题原评分、API 请求数、节点轨迹与历史对照见[实验报告](work/skill-lab-v2/task3/报告.md)。

第四周论文组 Skill 研究后端。基于课程 [rsi-skill-spring-boot](https://github.com/ymxiong/rsi-skill-spring-boot) 的 `ff6db08`，通过 RSI Flow 注册原子流程和组合流程。前端是 [rsi-data-platform](https://github.com/liutianyu269-cloud/rsi-data-platform)，前端编排框架是 [rsi-data-visual](https://github.com/liutianyu269-cloud/rsi-data-visual)。三个仓库的克隆命令见[前端 README](https://github.com/liutianyu269-cloud/rsi-data-platform#启动)。

## 准备环境

- JDK 8、Maven 3.9.x、Python 3.12。前端按自己的 README 使用 nvm 安装 Node.js 24。
- Maven 首次构建需要能读课程的 Maven 发布仓。使用老师提供的 `settings.xml`，把它放在 Maven 用户目录或用 `-s` 指定。访问失败且出现 401 时，检查课程仓权限以及 `<servers>` 的 ID 是否对应实际仓库或镜像。发布仓地址和课程依赖可在根目录 `pom.xml` 查到。
- 本地验收入口停用 Eureka 客户端，可以在没有注册中心和数据库的情况下测试。要接入课程注册中心，启动 [spring-center](https://github.com/ymxiong/spring-center) 后使用对应服务地址。

## Windows 从源码启动

在仓库根目录的 PowerShell 中执行。确认 `$env:JAVA_HOME` 指向 JDK 8。`-s` 后使用本机实际的课程 Maven 配置文件路径。若 Maven 已自动加载同一文件，可以省略此参数。

```powershell
java -version
mvn -v
py -3.12 -m venv .venv
$python = (Resolve-Path '.venv/Scripts/python.exe').Path
& $python -m pip install -r work/skill-lab-v2/requirements.txt
& $python work/skill-lab-v2/prepare_inputs.py
mvn -s "$env:USERPROFILE/.m2/settings.xml" -pl core-starter -am package -DskipTests
java '-Dfile.encoding=UTF-8' '-Dloader.main=com.horsecoder.skilllab.liutianyu.SkillLabStarter' -cp core-starter/target/core-starter-1.0.0-executable.jar org.springframework.boot.loader.PropertiesLauncher '--eureka.client.enabled=false' "--liutianyu.v2.workspace=$PWD" "--liutianyu.v2.python=$python"
```

Linux 的虚拟环境解释器是 `.venv/bin/python`。Windows Java 搭配 Ubuntu WSL 的 Python 时，把 `--liutianyu.v2.python` 指向 WSL 中虚拟环境的绝对路径。

输入准备脚本从文件内记录的 SkillGenBench 和 GitTaskBench 固定 Git 版本下载公开输入，并校验 Git 对象摘要。只验证 PDF 流程时，可以改用 `prepare_inputs.py --dataset skillgenbench --case PyPDF2_gtb03`。Trafilatura 按题目给出的 URL 获取网页。评分复现时用 `--article-html` 指定实验用的网页快照，避免网站内容变动。

如果机器上已有这两个数据集仓库，追加 `--local-benchmarks <两个仓库的共同父目录>`，脚本会直接从本地 Git 对象读取固定版本的输入。

## 验收

后端启动后在另一个 PowerShell 窗口执行以下命令。目录接口应返回 7 条 GitTaskBench、3 条 SkillGenBench 和对应 Skill 的注册状态。

```powershell
$api = 'http://127.0.0.1:33479/api/skill-lab/v2'
$catalog = Invoke-RestMethod "$api/catalog"
$catalog.datasets | Select-Object dataset
```

按前端 README 开启人工编排工作台，选择案例后点「载入人工编排并注册 Skill」，再点「运行工作流」。案例 8 `PyPDF2_gtb03` 会运行三个节点并生成 `pdf_metadata.json`。

也可以在后端根目录用与后端同宿主的 Python 复跑 10 条案例。脚本读取同级前端仓库中的 `caseN.json`，核对生成的 RSI Flow 配置，并按流程 ID 执行。可加 `--case 8` 仅复跑案例 8。

```powershell
$python = (Resolve-Path '.venv/Scripts/python.exe').Path
& $python work/skill-lab-v2/replay_cases.py
```

复跑结果默认写入 `outputs/typical-cases/`。提交的后端 [case1–case10.json](work/skill-lab-v2/cases)、[result1–result10.json](work/skill-lab-v2/results) 与 [10 条案例分析](https://github.com/liutianyu269-cloud/research/blob/week4-skill-defense/week4/skill-benchmark/case1-10-analysis.md) 可逐条核对。
