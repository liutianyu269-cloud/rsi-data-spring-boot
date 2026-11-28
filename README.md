# rsi-data-spring-boot

第四周论文组 Skill 研究后端。基于课程 [rsi-skill-spring-boot](https://github.com/ymxiong/rsi-skill-spring-boot) 的 `ff6db08`，通过 RSI Flow 注册原子流程和组合流程。前端是 [rsi-data-platform](https://github.com/liutianyu269-cloud/rsi-data-workbench/tree/rsi-data-platform)，前端编排框架是 [rsi-data-visual](https://github.com/liutianyu269-cloud/rsi-data-workbench/tree/rsi-data-visual)。三分支的检出命令见[前端 README](https://github.com/liutianyu269-cloud/rsi-data-workbench/tree/rsi-data-platform#启动)。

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

后端启动后在另一个 PowerShell 窗口执行以下命令。目录接口正常应返回两个数据集、用例列表和 Skill 注册状态。

```powershell
$api = 'http://127.0.0.1:33479/api/skill-lab/v2'
$catalog = Invoke-RestMethod "$api/catalog"
$catalog.datasets | Select-Object dataset
```

按前端 README 开启人工编排工作台，选择 `SkillGenBench / PyPDF2_gtb03`，依次注册并添加 `parse-pdf`、`pdf-inspect` 和 `check-metadata-json`。运行后应显示组合流程 ID、三个成功节点和 `pdf_metadata.json` 产物。

也可以从仓库根目录复跑已保存的人工编排，用命令行核对组合流程对子流程 ID 的引用，以及各节点的执行结果。

```powershell
$python = (Resolve-Path '.venv/Scripts/python.exe').Path
& $python work/skill-lab-v2/skillgenbench/register_workflows.py run-composite --api 'http://127.0.0.1:33479/api/skill-lab/v2' --register-catalog --workflow-dir work/skill-lab-v2/workflows
```

`work/skill-lab-v2/workflows/` 保存 14 道 GitTaskBench 和 10 道 SkillGenBench 的人工编排配置。运行命令只使用本地 RSI Flow 和产物检查。历史无 Skill 基线、DeepSeek Flash 与 DSH 对照、原评分器复评结果、失败原因、提取标准和人工编排依据，见[第四周实验报告与验收证据](https://github.com/liutianyu269-cloud/research/tree/week4-skill-defense/week4/skill-benchmark)。
