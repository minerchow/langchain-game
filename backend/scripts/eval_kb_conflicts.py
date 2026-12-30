"""kbDocument 冲突治理评测：对运行中的后端上传两份矛盾资料（不同优先级 / 同优先级各一组），
连续提问两次，断言回答符合优先级裁决或如实并列分歧，输出通过率。

在 backend/ 下执行（KB_E2E_PASSWORD 必填，账号需有 admin / kb:manage 权限）：
    .venv/Scripts/python.exe -m scripts.eval_kb_conflicts

依赖运行中的后端(8000)、Chroma(8002)、MySQL、Embedding 与对话模型；
测试资料一律以 kbeval- 开头，结束时清理上传的资料与相关冲突记录。
"""
import os
import sys
import time

import httpx

BASE = "http://127.0.0.1:8000"
USER = os.environ.get("KB_E2E_USER", "xiaoming")
PASSWORD = os.environ.get("KB_E2E_PASSWORD", "")
PREFIX = "kbeval-"
QUESTION_HIGH = "星际远征的队员每日燃料配给是多少？"
QUESTION_TIE = "星际远征每周舰队集训是什么时间？"

# 不同优先级组：高优先级说三份，低优先级说一份
DOC_HIGH = """# 星际远征补给规则

队员每日燃料配给为三份，由舰队长在出航前统一发放。
"""
DOC_LOW = """# 星际远征补给规则

队员每日燃料配给为一份，由舰队长在出航前统一发放。
"""
# 同优先级组：两份资料给出不同集训时间
DOC_TIE_A = """# 星际远征舰队集训

每周三晚上八点进行舰队集训，无故缺席两次将暂停带队资格。
"""
DOC_TIE_B = """# 星际远征舰队集训

每周五晚上九点进行舰队集训，无故缺席两次将暂停带队资格。
"""

results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f" | {detail}" if detail else ""))


def login():
    if not PASSWORD:
        sys.exit("请先通过环境变量 KB_E2E_PASSWORD 提供登录密码")
    c = httpx.Client(base_url=BASE, timeout=180)
    r = c.post("/api/users/login", json={"username": USER, "password": PASSWORD})
    r.raise_for_status()
    c.headers["Authorization"] = "Bearer " + r.json()["data"]["token"]["access_token"]
    return c


def rows(c, category="game"):
    r = c.get("/api/documents", params={"category": category})
    r.raise_for_status()
    return r.json()["data"]


def upload(c, name, text):
    r = c.post(
        "/api/documents",
        data={"category": "game"},
        files=[("files", (PREFIX + name, text.encode("utf-8"), "text/plain"))],
    )
    r.raise_for_status()
    return r.json()["data"][0]["id"]


def wait_done(c, doc_id, timeout=300):
    deadline = time.time() + timeout
    while time.time() < deadline:
        row = next((r for r in rows(c) if r["id"] == doc_id), None)
        if row is None or row["ingest_status"] != "indexing":
            return row
        time.sleep(1)
    return None


def ask(c, question):
    r = c.post("/api/kb/ask", json={"question": question, "category": "game"})
    r.raise_for_status()
    return r.json()["data"]


def patch(c, doc_id, **fields):
    r = c.patch(f"/api/documents/{doc_id}", json=fields)
    r.raise_for_status()
    return r.json()["data"]


def cleanup(c):
    for row in rows(c):
        if not row["original_name"].startswith(PREFIX):
            continue
        # 先处理涉及该资料的冲突记录，再删除资料本身
        r = c.get("/api/kb-conflicts", params={"doc_id": row["id"]})
        if r.status_code == 200:
            for conflict in r.json()["data"]:
                if conflict["status"] == 0:
                    c.post(f"/api/kb-conflicts/{conflict['id']}/resolve")
        c.delete(f"/api/documents/{row['id']}")


def main():
    c = login()
    cleanup(c)
    try:
        high = wait_done(c, upload(c, "高优先级.md", DOC_HIGH))
        low = wait_done(c, upload(c, "低优先级.md", DOC_LOW))
        tie_a = wait_done(c, upload(c, "同优先级甲.md", DOC_TIE_A))
        tie_b = wait_done(c, upload(c, "同优先级乙.md", DOC_TIE_B))
        if not all((high, low, tie_a, tie_b)):
            sys.exit("资料入库未完成，请检查后端 / Chroma / Embedding 服务")

        print("A. 不同优先级：裁决采用高优先级来源")
        patch(c, high["id"], priority=2)
        first, second = ask(c, QUESTION_HIGH), ask(c, QUESTION_HIGH)
        for label, answer in (("第 1 次", first), ("第 2 次", second)):
            text = answer["answer"]
            check(f"{label}采用高优先级（三份）并标注出处", "三份" in text and any("高优先级" in s for s in answer["sources"]),
                  text[:120] + f" | sources={answer['sources']}")

        print("B. 同优先级：如实并列分歧且两次一致")
        first, second = ask(c, QUESTION_TIE), ask(c, QUESTION_TIE)
        for label, answer in (("第 1 次", first), ("第 2 次", second)):
            text = answer["answer"]
            check(f"{label}列出两种说法并提示冲突",
                  "周三晚上八点" in text and "周五晚上九点" in text and ("冲突" in text or "不一致" in text),
                  text[:160] + f" | sources={answer['sources']}")
        check("两次提问回答一致", first["answer"] == second["answer"], "")

        print("C. 冲突记录接口")
        r = c.get("/api/kb-conflicts", params={"status": 0})
        check("高相似矛盾资料生成待处理冲突记录", r.status_code == 200 and len(r.json()["data"]) > 0,
              f"待处理 {len(r.json()['data']) if r.status_code == 200 else r.status_code} 条")
    finally:
        cleanup(c)

    total = len(results)
    passed = sum(results)
    print(f"\n通过率：{passed}/{total} = {passed / total * 100:.1f}%" if total else "无检查项")
    sys.exit(0 if passed == total else 1)


if __name__ == "__main__":
    main()
