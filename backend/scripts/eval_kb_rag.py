"""资料库 RAG 问答质量评测：复用线上 /api/kb/ask 的检索与提示词，用 RAGAS 对回答打分。

在 backend/ 下执行（需要 MySQL、Chroma(8002)、Embedding 与 LLM 服务可用）：
    .venv/Scripts/python.exe -m scripts.eval_kb_rag --check     只校验问答集格式，不访问任何服务
    .venv/Scripts/python.exe -m scripts.eval_kb_rag --dry-run   只跑检索和回答，不调裁判模型、不打分
    .venv/Scripts/python.exe -m scripts.eval_kb_rag             完整评测（每条样本另需多次裁判模型调用）

问答集 data/kb_eval_cases.json：条目为 {id, category, question, reference_answer}。
报告写入 data/kb_eval_report.json。faithfulness 低 = 回答含资料片段支撑之外的内容（幻觉）；
context_precision / context_recall 衡量检索质量，以 reference_answer 为比对基准。
"""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import warnings
from datetime import date
from pathlib import Path

# ragas 0.4 对旧指标入口的弃用提示会在 import 时刷屏，评测脚本忽略之
warnings.filterwarnings("ignore", message=".*from 'ragas.metrics' is deprecated.*")

from langchain_core.messages import HumanMessage
from langchain_openai import OpenAIEmbeddings
from ragas import evaluate
from ragas.dataset_schema import EvaluationDataset
from ragas.llms import LangchainLLMWrapper
from ragas.metrics import answer_relevancy, context_precision, context_recall, faithfulness

# 环境变量由 config/db_conf.py 统一加载（所有入口都先导入它）
from config.db_conf import AsyncSessionLocal
from crud import kbDocument as crud
from routers.kbAsk import (
    LLM_MODEL_NAME,
    MAX_QUESTION_LENGTH,
    QA_PROMPT,
    _build_context,
    _get_llm,
    _source_label,
)
from services.doc_rag_service import DocSignal, KB_CATEGORIES, search_docs

BACKEND = Path(__file__).resolve().parent.parent
DEFAULT_CASES = BACKEND / "data" / "kb_eval_cases.json"
DEFAULT_REPORT = BACKEND / "data" / "kb_eval_report.json"

# 与 routers/kbAsk.py _prepare_ask 的空结果文案保持一致
EMPTY_ANSWER = "资料库中暂未检索到与问题相关的内容，请先上传相关资料。"


def load_cases(path: Path, category: str | None, limit: int) -> list[dict]:
    """读取并校验问答集：字段齐全、分类合法、问题不超长、id 不重复。"""
    data = json.loads(path.read_text(encoding="utf-8"))
    cases = data["cases"] if isinstance(data, dict) else data
    seen: set[str] = set()
    for i, case in enumerate(cases):
        where = f"第 {i + 1} 条（id={case.get('id', '?')}）"
        for field in ("id", "category", "question", "reference_answer"):
            if not str(case.get(field) or "").strip():
                raise SystemExit(f"{where}缺少字段 {field}")
        if case["id"] in seen:
            raise SystemExit(f"{where} id 重复")
        seen.add(case["id"])
        if case["category"] not in KB_CATEGORIES:
            raise SystemExit(f"{where} category 必须是 {'/'.join(KB_CATEGORIES)}")
        if len(case["question"]) > MAX_QUESTION_LENGTH:
            raise SystemExit(f"{where} 问题超过 {MAX_QUESTION_LENGTH} 个字符")
    if category:
        cases = [c for c in cases if c["category"] in category.split(",")]
    if limit:
        cases = cases[:limit]
    if not cases:
        raise SystemExit("筛选后没有可用的评测条目")
    return cases


async def run_case(db, case: dict) -> dict:
    """按线上 /api/kb/ask 同样的链路跑一条：检索 → 拼提示词 → 模型回答。"""
    row = {**case, "status": "ok", "answer": "", "sources": [], "chunks": 0, "contexts": []}

    active_docs = await crud.list_active_kb_documents(db, case["category"])
    doc_signals = {
        str(doc.id): DocSignal(
            doc_id=str(doc.id),
            priority=doc.priority,
            uploaded_at=doc.created_at.strftime("%Y-%m-%d") if doc.created_at else "",
        )
        for doc in active_docs
    }
    result = await search_docs(case["question"], case["category"], doc_signals)
    if not result["ok"]:
        row.update(status="retrieval_error", error=result["error"])
        return row

    items = result["items"]
    row["chunks"] = len(items)
    row["sources"] = list(dict.fromkeys(_source_label(item) for item in items))
    row["contexts"] = [item["content"] for item in items]
    if not items:
        row.update(status="no_context", answer=EMPTY_ANSWER)
        return row

    prompt = QA_PROMPT.format(
        today=date.today().isoformat(),
        context=_build_context(items),
        question=case["question"],
    )
    try:
        message = await _get_llm().ainvoke([HumanMessage(content=prompt)])
    except Exception as exc:
        row.update(status="llm_error", error=f"模型调用失败：{exc}")
        return row
    answer = (message.text if hasattr(message, "text") else str(message.content)).strip()
    if not answer:
        row.update(status="llm_error", error="助手未生成回答")
        return row
    row["answer"] = answer
    return row


def build_embeddings() -> OpenAIEmbeddings | None:
    """answer_relevancy 需要向量化；Embedding 未配置时跳过该指标而不是整个评测失败。"""
    api_key = os.getenv("EMBEDDING_API_KEY", "")
    model = os.getenv("EMBEDDING_MODEL", "")
    if not api_key.strip() or not model.strip():
        return None
    return OpenAIEmbeddings(
        model=model,
        base_url=os.getenv("EMBEDDING_BASE_URL", "") or None,
        api_key=api_key,
    )


def score_rows(rows: list[dict]) -> dict:
    """对检索成功的样本跑 RAGAS 指标，把分数按原顺序写回各行。"""
    ok_rows = [r for r in rows if r["status"] == "ok"]
    if not ok_rows:
        return {"metrics": [], "averages": {}}

    embeddings = build_embeddings()
    metrics = [faithfulness, context_precision, context_recall]
    if embeddings is not None:
        metrics.append(answer_relevancy)
    dataset = EvaluationDataset.from_list(
        [
            {
                "user_input": r["question"],
                "response": r["answer"],
                "retrieved_contexts": r["contexts"],
                "reference": r["reference_answer"],
            }
            for r in ok_rows
        ]
    )
    result = evaluate(
        dataset,
        metrics=metrics,
        llm=LangchainLLMWrapper(_get_llm()),
        embeddings=embeddings,
        raise_exceptions=False,
        show_progress=True,
    )
    df = result.to_pandas()
    # 列名来自指标自身的 name 属性（如 answer_relevancy），与类名小写不同
    names = [getattr(m, "name", type(m).__name__.lower()) for m in metrics]
    available = [n for n in names if n in df.columns]
    for i, r in enumerate(ok_rows):
        r["scores"] = {
            n: (None if df.iloc[i][n] != df.iloc[i][n] else round(float(df.iloc[i][n]), 4))
            for n in available
        }
    averages = {
        n: (None if df[n].isna().all() else round(float(df[n].mean()), 4)) for n in available
    }
    return {"metrics": available, "averages": averages}


def write_report(path: Path, args, cases_count: int, rows: list[dict], scores: dict) -> None:
    report = {
        "generated_at": date.today().isoformat(),
        "cases_file": str(args.cases),
        "cases_total": cases_count,
        "llm_model": LLM_MODEL_NAME,
        "judge_model": LLM_MODEL_NAME,
        "metrics": scores["metrics"],
        "metric_averages": scores["averages"],
        "status_counts": {
            status: sum(1 for r in rows if r["status"] == status)
            for status in ("ok", "no_context", "retrieval_error", "llm_error")
            if any(r["status"] == status for r in rows)
        },
        # contexts 不写入报告：分数里已体现，需要时用 --dry-run 复现
        "rows": [{k: v for k, v in r.items() if k != "contexts"} for r in rows],
    }
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"报告已写入 {path}")


def print_summary(rows: list[dict], scores: dict) -> None:
    print(f"\n共 {len(rows)} 条：" + "，".join(
        f"{status} {count}" for status, count in sorted(
            {s: sum(1 for r in rows if r["status"] == s) for s in {r["status"] for r in rows}}.items()
        )
    ))
    if scores["averages"]:
        print("指标均值（0~1，越高越好）：")
        for name, value in scores["averages"].items():
            print(f"  {name:20s} {value if value is not None else '无有效值'}")
    for r in rows:
        if r["status"] in ("retrieval_error", "llm_error"):
            print(f"  [{r['status']}] {r['id']} {r['question'][:30]}… -> {r.get('error', '')}")


async def main() -> None:
    parser = argparse.ArgumentParser(description="资料库 RAG 问答 RAGAS 评测")
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES, help="问答集 JSON 路径")
    parser.add_argument("--output", type=Path, default=DEFAULT_REPORT, help="报告输出路径")
    parser.add_argument("--category", default=None, help="只评测指定分类，逗号分隔，如 game,companion")
    parser.add_argument("--limit", type=int, default=0, help="只评测前 N 条（0 = 全部）")
    parser.add_argument("--check", action="store_true", help="只校验问答集格式，不访问任何服务")
    parser.add_argument("--dry-run", action="store_true", help="只跑检索和回答，不打分")
    args = parser.parse_args()

    cases = load_cases(args.cases, args.category, args.limit)
    print(f"问答集 {len(cases)} 条（game {sum(1 for c in cases if c['category'] == 'game')}，"
          f"companion {sum(1 for c in cases if c['category'] == 'companion')}）")
    if args.check:
        return

    rows = []
    # development 环境的 SQLAlchemy echo=True 会把每条 SQL 打到输出，直接关闭该日志器
    logging.getLogger("sqlalchemy.engine").disabled = True
    async with AsyncSessionLocal() as db:
        for case in cases:
            print(f"评测 {case['id']}：{case['question'][:40]}")
            rows.append(await run_case(db, case))

    scores = {"metrics": [], "averages": {}}
    if not args.dry_run:
        scores = score_rows(rows)
    write_report(args.output, args, len(cases), rows, scores)
    print_summary(rows, scores)


if __name__ == "__main__":
    asyncio.run(main())
