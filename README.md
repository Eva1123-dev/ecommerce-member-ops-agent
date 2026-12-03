# 云商城 · 会员运营智能助手

[![Python](https://img.shields.io/badge/Python-3.12%2B-blue)](https://www.python.org/)
[![LangChain](https://img.shields.io/badge/LangChain-1.5.2-1C3C3C)](https://python.langchain.com/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.67.0-FF4B4B)](https://streamlit.io/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](LICENSE)

**项目地址**：[Eva1123-dev/ecommerce-member-ops-agent](https://github.com/Eva1123-dev/ecommerce-member-ops-agent) · **作者**：Eva

基于 **RAG 检索 + ReAct Agent + 工具编排 + 动态提示词切换** 的电商会员服务与月度经营分析助手。

用户可以用自然语言咨询平台规则、查询会员消费数据，或直接生成一份带运营建议的月度经营报告。

> 这是一个演示项目：业务数据为可替换的 mock 数据，不接入真实生产系统，不含任何真实用户信息。

## 能做什么

| 能力 | 说明 |
| --- | --- |
| 知识库问答 | 从 5 份运营手册（会员权益、售后退换、订单物流、优惠券活动、品类选购）检索资料后总结回答 |
| 业务工具查询 | 会员 ID / 所在城市 / 配送时效 / 月度消费记录，7 个工具由 Agent 自主编排调用 |
| 月度经营报告 | 识别「生成报告」意图后自动切换为报告写手提示词，输出结构化 Markdown 报告 |
| 多轮对话 | 显式传入历史，支持追问与上下文引用，只回传最近 10 轮纯文本 |
| 流式输出 | 打字机式逐字输出，只展示最终答复，不把思考过程与工具结果混入正文 |
| 可观测与兜底 | 工具调用日志、异常转 ToolMessage 交回模型、RAG 入库按 MD5 去重 |

## 效果截图

### 知识库问答（RAG 检索）

提问：`PLUS 会员有哪些权益？七天无理由退货怎么算？`

![知识库问答：PLUS 权益与七天无理由退货](docs/qa-demo.png)

### 会员月度经营报告

提问：`帮我生成这个月的会员经营报告`

![会员M1001 2025-12 月度经营分析报告：画像与消费表现](docs/report-demo-1.png)

![会员月度经营分析报告（续）：售后健康度、同层级对比与运营建议](docs/report-demo-2.png)

## 技术架构

```mermaid
flowchart TD
    U[用户 / Streamlit UI] --> A[ReactAgent<br/>create_agent]
    A --> MW[中间件层]
    MW -->|dynamic_prompt 动态切换| SP[main_prompt / report_prompt]
    MW -->|wrap_tool_call 监控与异常兜底| T[工具层]
    MW -->|before_model 日志| LOG[(logs/)]
    A --> T
    T --> R[rag_summarize]
    T --> B[会员 / 配送 / 消费查询]
    R --> C[(Chroma 向量库<br/>member_kb)]
    C -.离线入库.-> D[data/*.txt 运营手册]
    B -.读取.-> E[(records.csv<br/>mock 业务数据)]
    D -.Embedding.-> EMB[Qianfan bge-large-zh]
    A --> LLM[Chat Model<br/>DashScope]
```

核心链路：

- `create_agent` 组装模型、7 个工具、3 个中间件；
- `dynamic_prompt` 每轮模型调用前读取 `runtime.context["report"]`，决定用客服提示词还是报告提示词；
- `wrap_tool_call` 统一记录工具入参与结果，工具异常不冒泡到页面；
- `VectorStoreService` 负责离线入库，`RagSummarizeService` 负责检索 + 资料总结链。

## 目录结构

```
.
├── app.py                      # Streamlit UI、多轮历史、流式输出
├── README.md / LICENSE / requirements.txt / .env.example
├── TROUBLESHOOTING.md          # 开发排障笔记（API、Embedding 批量限制）
├── docs/                       # 效果截图
├── agent/
│   ├── react_agent.py          # Agent 编排、历史构造、最终答复提取
│   └── tools/
│       ├── agent_tools.py      # 7 个工具 + 消费数据加载
│       └── middleware.py       # 工具监控、异常兜底、动态提示词切换
├── rag/
│   ├── vector_store.py         # Chroma 入库（MD5 去重）
│   └── rag_service.py          # 检索 + 资料总结链
├── model/factory.py            # Chat / Embedding 工厂
├── utils/                      # 配置、路径、日志、提示词加载、文件解析
├── config/*.yml                # 模型、向量库、提示词路径、演示数据配置
├── prompts/*.txt               # 主提示词 / 报告提示词 / RAG 总结提示词
├── eval/                       # 检索评测：评测集、评测脚本、结果报告
├── data/                       # 知识库语料 + 演示消费数据
└── chroma_db/                  # 运行时生成，不入库
```

## 快速开始

### 1. 环境

建议 Python 3.12+（本项目验证于 Python 3.14.6）。

### 2. 安装依赖

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows；macOS / Linux 用 source .venv/bin/activate
pip install -r requirements.txt
```

### 3. 配置密钥

```bash
cp .env.example .env            # Windows CMD 用 copy .env.example .env
```

编辑 `.env`，填入自己的 Key：

| 变量 | 用途 |
| --- | --- |
| `DASHSCOPE_API_KEY` | 阿里云百炼，对话模型（OpenAI 兼容协议） |
| `QIANFAN_API_KEY` | 百度千帆，Embedding 模型 `bge-large-zh` |

> Key 与 Base URL 必须成套匹配，排障见 [TROUBLESHOOTING.md](TROUBLESHOOTING.md)。`.env` 已被 `.gitignore` 忽略，不会被提交。

### 4. 首次构建向量库（必须）

```bash
python -m rag.vector_store
```

脚本读取 `data/*.txt`，按文件 MD5 去重后切片、向量化并写入 `chroma_db/`。

**向量库与 `md5.text` 不在版本库内，clone 后必须执行这一步，否则 RAG 检索为空。**

- 新增语料：直接再执行一次，MD5 去重会只入库新文件；
- 修改或替换已有语料：先删除 `chroma_db/` 并清空 `md5.text`，再执行一次，否则旧向量会残留在库中。

### 5. 启动

```bash
streamlit run app.py
```

浏览器打开 `http://localhost:8501`。侧边栏「清空对话」可重置会话。

## SQL 查询层（sql/）

演示数据原本是一张拼好字符串的 CSV 宽表，没法 JOIN、没法数值聚合。`sql/` 把它规范化成关系模型，作为数据库层的最小实践：

- `sql/build_db.py`：解析 CSV → 拆成 **维表 `members`**（城市 / 会员等级等维度，10 行）+ **事实表 `monthly_records`**（每月数值指标，120 行）→ 写入 SQLite（单文件库，`sqlite3` 内置零配置）；
- `sql/queries.sql`：5 条覆盖「多表关联 + 窗口函数」的分析查询，口径与月度经营报告一一对应：
  | 查询 | SQL 能力 | 对应报告内容 |
  | --- | --- | --- |
  | ① 每月 GMV Top3（JOIN + RANK 子查询） | 多表关联 + 窗口排序 | 重点会员圈选 |
  | ② 会员各月 GMV 排名 | `RANK() OVER (PARTITION BY ...)` | 消费表现 |
  | ③ 本月 vs 上月环比 | `LAG()` 窗口 | 消费表现环比解读 |
  | ④ 年内滚动累计消费 | `SUM() OVER` | 累计消费口径 |
  | ⑤ 复购率 vs 同层级均值 | JOIN + `AVG() OVER` 窗口 | 同层级对比 |

```bash
python sql/build_db.py      # 生成 data/external/shop.db（不入库，clone 后重建）
python sql/run_queries.py   # 执行 queries.sql 并打印结果
```

也可以用 PyCharm 的 Database 工具窗直接打开 `shop.db` 逐条调试查询。

## 检索评测（eval/）

RAG 答得准不准不能靠肉眼感觉，所以我给检索链路做了一套最小评测：**36 条人工标注的问答评测集 + 自动打分脚本**，直接复用线上同一个 `VectorStoreService` 与 embedding，只把写死的 `k=3` 拆开、额外测到 top-5，用来回答「固定取 3 条到底漏了什么」。

### 怎么跑

```bash
# 先按「快速开始」第 4 步构建好向量库，再执行：
python eval/run_eval.py
```

产出两个文件：

| 文件 | 内容 |
| --- | --- |
| `eval/report.md` | Recall@1 / @3 / @5、MRR、top-3 相对 top-5 的漏检率 |
| `eval/bad_cases.md` | 未命中题目逐条归因，按「A 类：top-5 内没有（rerank 救不了）/ B 类：排第 4~5 位被砍（值得上 rerank）/ C 类：命中但不是第一名」分类 |

评测集在 `eval/questions.jsonl`，每条标注 `question`（用户问法）与 `gold_doc`（答案应出自哪份手册），题型覆盖：手册原文问法、口语化改写、跨两份文档的问题、数字/规则细节题。

### 本次结果

| 指标 | 数值 |
| --- | --- |
| Recall@1 / Recall@3 / Recall@5 | 36/36 = **100%** |
| MRR | 1.000 |
| 未命中（A / B / C 类） | 0 条 |

**诚实的解读**：本知识库只有 5 份手册、约 47 个切片，评测全通过说明当前 `chunk_size=200、top-k=3` 的配置在这个量级下够用，**不代表检索能力上限**。这套评测的真正价值在于可复跑——语料扩充后指标会自动反映退化，坏例分类直接给出「该上查询改写还是 rerank」的判断依据，而不是凭感觉堆模块。

### 设计取舍

- 评测与线上共用同一向量库和 embedding，保证「测的就是部署的」；
- 没有另建评测框架（如 RAGAS），36 条规模下手写脚本更可控、零额外依赖；
- 结果已随仓库提交，语料变更后重跑即可对比。


## 配置说明

| 文件 | 关键项 |
| --- | --- |
| `config/rag.yml` | 对话模型名、Embedding 模型名 |
| `config/chroma.yml` | `collection_name`、`persist_directory`、切片大小、检索 top-k |
| `config/prompts.yml` | 三份提示词文件路径 |
| `config/agent.yml` | 消费数据路径、演示用会员 ID / 月份 / 城市 |

所有路径都经 `utils/path_tool.get_abs_path()` 转成基于项目根的绝对路径，与启动目录无关。

## 工作流程

**普通咨询**：判断信息是否充足 → 需要时调用 `rag_summarize` / `get_member_city` / `get_logistics_eta` → 依据知识库口径回答。

**报告生成**（主提示词中的强约束）：

```
get_member_id → get_current_month → fill_context_for_report → fetch_external_data → 生成报告
```

`fill_context_for_report` 由中间件把 `runtime.context["report"]` 置为 `True`，下一次模型调用前自动切到报告写手提示词。

### 防幻觉设计

- 工具是所有业务数值的唯一来源，报告不得自行推算或补全；
- 报告提示词强制逐字引用会员 ID、月份与每个字段名/数值；
- 查不到记录时只回复「未查询到该月份的会员消费记录，无法生成报告」；
- 最终答复禁止夹带思考过程、检索状态与工具调用说明；
- 工具异常转为 `ToolMessage` 交回模型，页面不出现 traceback。

### 多轮对话

UI 历史与模型历史是同一份 `list[dict]`；发给模型前转成 `HumanMessage` / `AIMessage`，只传最近 10 轮的纯文本，不回传 `ToolMessage` 与中间思考，避免上下文膨胀。

## 报告输出示例（文字版）

提问：`帮我生成这个月的会员经营报告`

```markdown
# 会员M1001 2025-12 月度经营分析报告

## 一、会员画像与本月概览
该会员为 25-34岁 用户，常驻 深圳，品类偏好 数码3C，当前为 PLUS会员。
本月贡献 15单、月度GMV ¥5,040、复购率 56%，退货率 1.2%、售后工单 0单已闭环……

## 二、消费表现
| 指标 | 本月数值 | 解读 |
| --- | --- | --- |
| 本月订单 | 15单 | 下单频次高，属于强活跃状态 |
| 客单价 | ¥336 | 处于同层级前20% |
| 月度GMV | ¥5,040 | 高频 × 高客单双轮驱动 |
| 复购率 | 56% | 粘性强，非一次性流量型用户 |

## 三、售后与权益健康度 / 四、同层级对比 / 五、运营建议（略）
```

## 数据与隐私

- `data/external/records.csv` 为程序生成的演示数据：10 个会员 × 12 个月，共 120 条月度记录；
- 知识库语料为自行编写的运营手册示例，不含第三方受版权保护内容；
- 运行日志写入 `logs/`，不入库；`.env`、向量库、`.workbuddy/` 均已被忽略；
- 开发过程中踩过的 API / Embedding 坑记录在 [TROUBLESHOOTING.md](TROUBLESHOOTING.md)。

## 已知限制

- 业务查询工具返回的是确定性 mock 数据，接真实系统时需替换 `agent_tools.py` 中的实现；
- 会话记忆保存在进程内，服务重启后清空（未使用持久化 checkpointer）；
- `report` 标记由中间件写入**本次调用**的 `runtime.context`（每轮新建 dict，不会跨会话串扰），属便于演示的简化实现，生产环境建议改为显式 state 字段；
- 检索固定 top-k=3，未做 rerank 与查询改写；在当前 5 份手册 / 47 切片的语料上经 [检索评测](#检索评测eval) 验证 Recall@3 = 100%，语料扩充后需重跑评测再决定是否引入 rerank。

## License

[MIT](LICENSE) © 2026 Eva
