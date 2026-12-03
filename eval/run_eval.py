"""
给 RAG 检索链路做一次最小体检：自建考题 -> 跑真实检索 -> 出成绩单 + 错题本。

不改业务代码，只复用项目已有的 VectorStoreService（embedding 与线上完全一致）。
绕开 get_retriever() 写死的 k=3，直接取 top-5，才能看清 top-3 漏了什么。

用法（必须在「项目根目录」执行，chroma_db 是相对路径）：
    python eval/run_eval.py

前置：.env 里配好项目所需的模型 Key；向量库需已构建
      （本项目 README 的「首次构建向量库」步骤）。

产出：
    eval/report.md       Recall@1 / @3 / @5、MRR、三类坏例计数
    eval/bad_cases.md    逐题的机器观察 + 自动判断 + 留给你补的一句人话
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# 用 `python eval/run_eval.py` 跑时 sys.path[0] 是 eval/，补上项目根才能 import rag.*
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

EVAL_DIR = ROOT / "eval"
Q_FILE = EVAL_DIR / "questions.jsonl"
REPORT = EVAL_DIR / "report.md"
BAD_CASES = EVAL_DIR / "bad_cases.md"

TOP_K = 5

# 直接复用项目自己的向量库，绝不在评测脚本里另建 embedding 模型。
from rag.vector_store import VectorStoreService

_service = VectorStoreService()


def retrieve(question: str, k: int = TOP_K) -> list[tuple[str, float]]:
    """返回 [(来源文件名, 打分), ...]，保持检索返回顺序。

    打分通常是向量距离（越小越相关）；不同版本若返回相似度则方向相反。
    判断命中只看「排序」，不要只看分数大小。
    """
    pairs = _service.vector_store.similarity_search_with_score(question, k=k)
    out = []
    for doc, score in pairs:
        # TextLoader / PyPDFLoader 写入的 source 是绝对路径，统一取文件名
        src = doc.metadata.get("source") or doc.metadata.get("source_file") or ""
        out.append((Path(src).name, float(score)))
    return out


def load_cases() -> list[dict]:
    cases = []
    with Q_FILE.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#"):
                cases.append(json.loads(line))
    return cases


def as_list(v) -> list[str]:
    return v if isinstance(v, list) else [v]


def diagnose(c: dict, got: list[tuple[str, float]]) -> tuple[str, int, str]:
    """根据检索结果给出客观归因：谁挤占了前排、题目难在哪。"""
    names = [n for n, _ in got]
    top3 = names[:3]
    intruder = max(set(top3), key=top3.count) if top3 else "（无结果）"
    intruder_n = top3.count(intruder)

    kind = c.get("type", "")
    hints = []
    if kind in ("口语", "术语", "反问"):
        hints.append("问法口语化 / 用了手册里没有的说法")
    if kind == "跨文档" or len(as_list(c["gold_doc"])) > 1:
        hints.append("答案跨多份文档，单路检索难同时覆盖")
    if kind == "数字":
        hints.append("含数字或单位，向量检索对数值不敏感")
    if not hints:
        hints.append("问法与手册措辞接近，但仍未排到最前，值得看一眼切片质量")

    return intruder, intruder_n, "；".join(hints)


def case_lines(c, got, rank, level):
    """生成单条错题：客观事实由机器写，判断留一句给你自己补。"""
    intruder, intruder_n, hint = diagnose(c, got)
    lines = [
        f"### Q{c['id']} [{c.get('type', '')}] {c['question']}",
        f"- 应命中：{', '.join(as_list(c['gold_doc']))}",
        f"- 实际 top-{TOP_K}：" + " / ".join(f"{n}({s:.3f})" for n, s in got),
    ]
    if level == "A":
        lines += [
            f"- 机器观察：top-{TOP_K} 里正确文档一次都没出现；前 3 被「{intruder}」占 {intruder_n}/3",
            f"- 自动判断：属于**召回失败**，加 rerank 也救不了。优先查查询改写 / 切片是否切断 / 语料是否覆盖该问法。（{hint}）",
        ]
    elif level == "B":
        lines += [
            f"- 机器观察：正确文档首次出现在第 **{rank}** 位，线上只取前 3 所以漏了；前 3 被「{intruder}」占 {intruder_n}/3",
            f"- 自动判断：属于**排序问题**，这才值得上 rerank；也可先把 k 从 3 调到 5 做对照。（{hint}）",
        ]
    else:
        lines += [
            f"- 机器观察：正确文档排第 **{rank}** 位，进了 top-3 但不是第 1",
            f"- 自动判断：暂不影响回答，记为排序观察项；若同类题变多再考虑优化。（{hint}）",
        ]
    lines += [
        "- 你补一句人话：（自己填：为什么会出现这个错、你打算先改哪一处）",
        "",
    ]
    return lines


def main() -> None:
    cases = load_cases()
    hits = {1: 0, 3: 0, 5: 0}
    rr_sum = 0.0
    bad = []         # A：top-5 里完全没有正确文档
    borderline = []  # B：正确文档排第 4~5 位，被线上 top-3 砍掉
    near = []        # C：进了 top-3 但没排第 1

    for c in cases:
        got = retrieve(c["question"], k=TOP_K)
        names = [n for n, _ in got]
        golds = as_list(c["gold_doc"])
        rank = next((i + 1 for i, n in enumerate(names) if n in golds), None)

        for k in hits:
            if rank and rank <= k:
                hits[k] += 1
        if rank:
            rr_sum += 1.0 / rank
            if 3 < rank <= TOP_K:
                borderline.append((c, got, rank))
            elif rank > 1:
                near.append((c, got, rank))
        else:
            bad.append((c, got))

    n = len(cases)
    total = len(bad) + len(borderline) + len(near)
    lines = [
        "# 检索评测报告",
        "",
        f"- 评测集：{n} 条（{Q_FILE.name}，人工标注 gold_doc）",
        f"- 检索：与线上同一向量库 / 同一 embedding，取 top-{TOP_K}",
        "- 线上配置：见 config/chroma.yml（默认 k=3，未做 rerank 与查询改写）",
        "",
        "| 指标 | 数值 |",
        "| --- | --- |",
    ]
    for k in (1, 3, 5):
        lines.append(f"| Recall@{k} | {hits[k]}/{n} = {hits[k] / n:.1%} |")
    lines += [
        f"| MRR | {rr_sum / n:.3f} |",
        f"| A 类：完全未召回 | {len(bad)} 条 |",
        f"| B 类：被 top-3 砍掉 | {len(borderline)} 条 |",
        f"| C 类：命中但非第 1 | {len(near)} 条 |",
        f"| 可分析条目合计（A+B+C） | {total} 条 |",
        f"| top-3 相对 top-5 漏检 | {(hits[5] - hits[3]) / n:.1%} |",
        "",
        "> A 类改查询改写 / 切片 / 语料；B 类才值得上 rerank；C 类记录观察。",
        "> 指标只是体检结果，真正值钱的是 bad_cases.md 里逐条的归因。",
        "",
    ]
    REPORT.write_text("\n".join(lines), encoding="utf-8")

    b = [
        "# 检索坏例分析",
        "",
        f"共 {total} 条值得分析的题，按严重程度分三类：",
        f"- **A 完全未召回**：top-{TOP_K} 里都没有正确文档 → rerank 无效",
        "- **B 排序靠后**：正确文档在第 4~5 位，被线上 top-3 砍掉 → 这类才值得 rerank",
        "- **C 命中但非第 1**：不影响回答，记录为观察项",
        "",
    ]
    sections = [
        ("A", f"A. 完全未召回（{len(bad)} 条）", bad),
        ("B", f"B. 排序靠后 / 被 top-3 砍掉（{len(borderline)} 条）", borderline),
        ("C", f"C. 命中但没排第 1（{len(near)} 条）", near),
    ]
    for level, title, items in sections:
        b += [f"## {title}", ""]
        if not items:
            b += ["本次无。", ""]
            continue
        for item in items:
            c, got = item[0], item[1]
            rank = item[2] if len(item) > 2 else None
            b += case_lines(c, got, rank, level)
    BAD_CASES.write_text("\n".join(b), encoding="utf-8")

    print(f"Recall@3 = {hits[3]}/{n} = {hits[3] / n:.1%}，"
          f"A 类 {len(bad)} 条 / B 类 {len(borderline)} 条 / C 类 {len(near)} 条，共 {total} 条可分析")
    print(f"已写出 {REPORT} 和 {BAD_CASES}")


if __name__ == "__main__":
    main()
