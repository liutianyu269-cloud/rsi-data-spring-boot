# GitTaskBench 轻量题补测 · 18 题覆盖

## 范围和条件

本轮沿用此前固定的 18 道轻量 GitTaskBench 题，覆盖 Excel、合成数据、生理信号、PDF 和网页提取。版本为 `df188a73013393d036442bfb0f323c4c995fa5e1`。范围仅涵盖现有轻量清单。已有本周结果的 11 题直接引用，余下 7 题按自由、全部经验、检索经验三组各跑一次。每组上限 6 次请求，使用同一个 DeepSeek Flash、原生 RSI Flow、已登记 Skill 目录和原评分器。[18 题范围](scope.json) · [七题和输入哈希](cases.json) · [已有十题报告](../报告.md) · [已有三题检索](../retrieval/README.md)

Trafilatura_02 和 Trafilatura_03 沿用此前已保存的公开 HTML 快照，运行期间直接读取文件。NeuroKit_03 题面称 EOG，公开输入表头为 ECG、RSP、EDA 和 PhotoSensor。沿用历史实现，从 RSP 计算呼吸指标，按题面将单元格写成数组。PyPDF2_03 与跨数据集的 PyPDF2_gtb03 使用相同 PDF 文件，因此跨数据集汇总时应注明输入重合。

## 正式运行

七题全部发起三组试次，共 21 次，实际发送 25 次模型请求。共同提示输入通过逐题对照核验。三组原评分均为 **5 道通过 / 7 道启动**，每组有 5 道可作有效判分。既有 11 题与本轮 5 题合计 **16/18 道在模型试次中获得有效通过**。

| 题号 | 自由组请求 / 原评分 | 全部经验组请求 / 原评分 | 检索组请求 / 原评分 | 判断依据 |
| --- | ---: | ---: | ---: | --- |
| Eparse_01 | 1 / 1 | 1 / 1 | 1 / 1 | 两份公开工作簿形成文本报告 |
| Faker_02 | 1 / 1 | 1 / 1 | 1 / 1 | 按题面生成合成公司 CSV，检索无匹配时回退 |
| PDFPlumber_01 | 1 / 1 | 1 / 1 | 1 / 1 | 导出 PDF 首页文本 |
| NeuroKit_03 | 1 / 未评分 | 1 / 未评分 | 2 / 评分异常 | 前两组的验收节点未兼容题号，检索组已交付，原评分器处理数组时异常 |
| PyPDF2_03 | 1 / 1 | 1 / 1 | 1 / 1 | 导出 PDF 元数据 JSON |
| Trafilatura_02 | 2 / 未评分 | 2 / 未评分 | 2 / 未评分 | 三组都由正确 Markdown 提取、错误验收端口，修订成仅支持纯文本的处理 Skill |
| Trafilatura_03 | 1 / 1 | 1 / 1 | 1 / 1 | 全部经验组的最后一个验收节点失败，模型指定的前一节点已经交付，原评分为 1 |

| 组别 | 模型请求 | 完整执行 | 交付产物 | 有效原评分 |
| --- | ---: | ---: | ---: | ---: |
| 自由编排 | 8 | 5/7 | 5/7 | 5/7 |
| 全部经验 | 8 | 4/7 | 5/7 | 5/7 |
| 检索经验 | 9 | 6/7 | 6/7 | 5/7 |

本批较早的十题与三道留出题使用当时冻结的 Skill 目录。本批为新增题补齐了原子入口，各组共享本批冻结版本。三批组别、输入和目录见各自的报告。本批每个方案、校验反馈、工作流、轨迹和独立评分可在 [正式运行目录](results) 对照，检索命中和无匹配回退见 [检索记录](results/retrieval.json)。

## 无模型工程回放

- **NeuroKit_03**。修正通用 CSV 验收缺少题号的兼容问题，回放自由组和全部经验组的既有计划，两组都完成执行且交付。原评分器把两个数组字段交给数值运算并记录 Python 异常，保留原始布尔返回值与异常判定。
- **Trafilatura_02**。三个模型计划的首轮都选中 Markdown 提取，但验收节点要求 UTF-8 文本，端口校验退回后，模型改选只支持纯文本题的 `gtb-web-article`。用 Markdown 提取和通用文件验收替换模型计划的两个 Skill，三个回放都交付。原评分器正常执行并判 0，表明这版提取结果未达到参考相似度阈值。
- **Trafilatura_03**。让通用文本验收能识别元数据题的产物字段。全部经验组的原计划回放后走完全部节点，已交付产物再次得 1。

工程回放额外提供 Trafilatura_02 的有效评分，并保留 NeuroKit_03 的评分异常。结合工程回放，18 道轻量题都有本机执行和产物证据，其中 **17 道有可解释的原评分，16 道通过，1 道有效 0，另 1 道评分异常**。工程回放没有发送任何模型请求，结果见 [回放目录](replays)。

## 复现

按 [任务三说明](../README.md) 准备课程工作台。准备脚本从固定版本获取公开输入并核对哈希。以下第一条编排命令会产生模型费用，评分命令使用独立的原评分器。评分环境还需为 Trafilatura_02 提供 `Levenshtein`。

```powershell
& $python work/skill-lab-v2/prepare_inputs.py --dataset gittaskbench
& $python work/skill-lab-v2/task3/retrieve.py --case-list work/skill-lab-v2/task3/lightweight/cases.json --out outputs/gtb-lightweight
& $python work/skill-lab-v2/task3/score.py --case-list work/skill-lab-v2/task3/lightweight/cases.json --out outputs/gtb-lightweight --gtb "$env:GTB_CHECKOUT" --sgb "$env:SGB_CHECKOUT" --private "$env:TASK3_PRIVATE_JUDGE" --group free --group guided --group retrieved
```
