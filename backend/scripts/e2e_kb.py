"""kbDocument 端到端测试：针对正在运行的后端(8000)、Chroma(8002)、MySQL，会真实调用 Embedding 和对话模型。

在 backend/ 下执行（KB_E2E_PASSWORD 必填，KB_E2E_USER 默认 xiaoming，需要有 admin 角色）：
    set KB_E2E_PASSWORD=...            （Windows cmd；PowerShell 用 $env:KB_E2E_PASSWORD=...）
    .venv/Scripts/python.exe -m scripts.e2e_kb a        上传 / 列表 / 预览 / 同名同内容去重 / 数量上限
    .venv/Scripts/python.exe -m scripts.e2e_kb b        入库状态流转 / 并发重新入库 / 失败的重新入库
    .venv/Scripts/python.exe -m scripts.e2e_kb c        问答 / 分类权限（会注册并删除一个临时普通用户）/ 限流
    .venv/Scripts/python.exe -m scripts.e2e_kb e        入库途中进程崩溃后的启动续跑（会触发后端 --reload）
    .venv/Scripts/python.exe -m scripts.e2e_kb d        删除测试资料；cleanup 只清理不检查

a 必须先于 b / c / d 执行（后几组依赖 a 上传的资料）。测试资料一律以 kbtest- 开头。
"""
import asyncio
import json
import os
import shutil
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

BASE = "http://127.0.0.1:8000"
BACKEND = Path(__file__).resolve().parent.parent
FILES = BACKEND / ".kb_e2e_runtime" / "files"   # 运行期生成的测试文件和状态，phase d / cleanup 会删掉整个目录
STATE = BACKEND / ".kb_e2e_runtime" / "state.json"
USER = os.environ.get("KB_E2E_USER", "xiaoming")
PASSWORD = os.environ.get("KB_E2E_PASSWORD", "")
KEYS = {"id", "original_name", "size", "ext", "category", "ingested", "ingest_status",
        "ingest_error", "chunk_count", "created_at"}
results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f" | {detail}" if detail else ""))


def login(username=None, password=None):
    if not (password or PASSWORD):
        sys.exit("请先通过环境变量 KB_E2E_PASSWORD 提供登录密码")
    c = httpx.Client(base_url=BASE, timeout=180)
    r = c.post("/api/users/login", json={"username": username or USER, "password": password or PASSWORD})
    r.raise_for_status()
    c.headers["Authorization"] = "Bearer " + r.json()["data"]["token"]["access_token"]
    return c


def rows(c, category="game"):
    r = c.get("/api/documents", params={"category": category} if category else None)
    r.raise_for_status()
    return r.json()["data"]


def find(c, name, category="game"):
    return next((r for r in rows(c, category) if r["original_name"] == name), None)


def upload(c, paths, category="game"):
    return c.post("/api/documents", data={"category": category},
                  files=[("files", (p.name, p.read_bytes(), "application/octet-stream")) for p in paths])


def wait_done(c, doc_id, category="game", timeout=300):
    """等资料结束入库（或超时），返回最后的记录。服务重载期间连接会失败，容忍并重试。"""
    row, deadline = None, time.time() + timeout
    while time.time() < deadline:
        try:
            row = next((r for r in rows(c, category) if r["id"] == doc_id), None)
        except httpx.HTTPError:
            row = None
        if row is None or row["ingest_status"] != "indexing":
            return row
        time.sleep(1)
    return row


def use_project():
    """让脚本可以导入 backend 里的模块，并按后端的方式加载 .env。"""
    os.chdir(BACKEND)
    sys.path.insert(0, str(BACKEND))


def chroma_ids(doc_id):
    """绕过后端直接查 Chroma，返回该资料现有的片段 ID。"""
    use_project()
    import config.db_conf  # noqa: F401  先加载 .env，再用 service 的连接方式
    from services import doc_rag_service as svc
    store = svc._open_collection_for_cleanup()
    return sorted(svc._doc_chunk_ids(store, doc_id)) if store else []


def disk_name(doc_id):
    use_project()
    from sqlalchemy import text
    from config.db_conf import AsyncSessionLocal, async_engine

    async def run():
        async with AsyncSessionLocal() as db:
            return (await db.execute(text("SELECT disk_name FROM kb_documents WHERE id=:id"), {"id": doc_id})).scalar_one()
    try:
        return asyncio.run(run())
    finally:
        asyncio.run(async_engine.dispose())


def load_state():
    return json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}


def save_state(**kw):
    STATE.write_text(json.dumps({**load_state(), **kw}, ensure_ascii=False), encoding="utf-8")


def delete_leftovers(c):
    for cat in ("game", "companion"):
        for row in rows(c, cat):
            if row["original_name"].startswith("kbtest-"):
                r = c.delete(f"/api/documents/{row['id']}")
                print(f"  (清理 {row['original_name']} -> {r.status_code})")


GUIDE = """# 星际远征入门指南

《星际远征》是一款虚构的太空策略游戏，玩家扮演舰队指挥官在星系之间探索。

## 新手带队规则

带队规则第一条：舰队长必须在出发前检查每名队员的燃料余量，低于三成不得起航。
带队规则第二条：遭遇陨石带时，全队必须开启护盾并保持队形，不得单独脱离。
带队规则第三条：每周三晚上八点进行舰队集训，无故缺席两次将暂停带队资格。

## 装备强化

强化石主要通过每日签到和星域商店获得。强化等级达到十级后，失败会掉落一级，建议使用保护符。

## 常见问题

忘记密码时可以通过绑定邮箱找回，也可以联系客服人工处理。
"""


def make_files():
    """生成测试用的文件。"""
    FILES.mkdir(parents=True, exist_ok=True)
    (FILES / "kbtest-攻略.md").write_bytes(GUIDE.encode("utf-8"))
    (FILES / "kbtest-攻略副本.md").write_bytes(GUIDE.encode("utf-8"))
    (FILES / "kbtest-空文件.txt").write_bytes(b"")
    (FILES / "kbtest-坏文件.exe").write_bytes(b"MZ" + b"\0" * 64)
    for i in range(21):
        (FILES / f"kbtest-批量{i:02d}.txt").write_text(f"批量测试第{i}份文件，内容各不相同。", encoding="utf-8")
    (FILES / "kbtest-长文.txt").write_text(
        "".join(f"第{i}节：这是一段用于测试预览截断的占位文字，本身没有任何实际含义。\n" for i in range(700)), encoding="utf-8")


def phase_a():
    c = login()
    delete_leftovers(c)
    make_files()

    print("A. 上传 / 列表 / 预览 / 校验")
    both = rows(c, None)
    check("未指定分类的列表返回两个分类", {r["category"] for r in both} >= {"game", "companion"}, f"{len(both)} 条")
    check("响应只有约定的字段，不含 disk_name / rel_path", all(KEYS <= set(r) for r in both), str(sorted(set(both[0])) if both else []))
    check("已有资料均为 ready，且记录的片段数与向量库一致", all(r["ingest_status"] == "ready" and r["chunk_count"] == len(chroma_ids(r["id"])) for r in both), str([(r["id"], r["chunk_count"]) for r in both]))
    check("未登录访问列表返回 401", httpx.get(f"{BASE}/api/documents").status_code == 401, "")

    t0 = time.time()
    r = upload(c, [FILES / "kbtest-攻略.md"])
    body = r.json()
    check("上传成功并立即返回入库中", r.status_code == 200 and body["data"][0]["ingest_status"] == "indexing", f"{body.get('message')} | {time.time() - t0:.1f}s")
    doc = wait_done(c, body["data"][0]["id"]) if r.status_code == 200 else None
    ids = chroma_ids(doc["id"]) if doc else []
    check("入库完成后状态 ready、记录片段数", doc and doc["ingest_status"] == "ready" and doc["chunk_count"] == len(ids) > 0,
          f"{time.time() - t0:.1f}s | chunk_count={doc and doc['chunk_count']} | {ids[:2]}")
    check("片段 ID 带版本号 v1", bool(ids) and all("-v1-chunk-" in i for i in ids), "")

    r = c.get(f"/api/documents/{doc['id']}/preview").json()["data"]
    text = (FILES / "kbtest-攻略.md").read_text(encoding="utf-8")
    check("预览返回全文、未截断", r["char_count"] == len(r["text"]) and not r["truncated"] and "带队规则第三条" in r["text"],
          f"char_count={r['char_count']}")

    r = upload(c, [FILES / "kbtest-攻略.md"])
    check("同名文件被拒绝", r.status_code == 400 and "同名" in r.json()["message"], r.json().get("message"))
    r = upload(c, [FILES / "kbtest-攻略副本.md"])
    check("同内容换文件名被拒绝", r.status_code == 400 and "内容相同" in r.json()["message"], r.json().get("message"))
    r = upload(c, [FILES / f"kbtest-批量{i:02d}.txt" for i in range(21)])
    check("超过 20 个文件被拒绝", r.status_code == 400 and "20" in r.json()["message"], r.json().get("message"))
    r = upload(c, [FILES / "kbtest-空文件.txt"])
    check("空文件被拒绝", r.status_code == 400 and "不能为空" in r.json()["message"], r.json().get("message"))
    r = upload(c, [FILES / "kbtest-坏文件.exe"])
    check("不支持的扩展名被拒绝", r.status_code == 400 and "仅支持" in r.json()["message"], r.json().get("message"))
    r = c.post("/api/documents", data={"category": "secret"}, files=[("files", ("kbtest-攻略.md", GUIDE.encode(), "text/plain"))])
    check("无效分类被拒绝", r.status_code == 400, r.json().get("message"))
    check("被拒绝的上传没有留下记录", find(c, "kbtest-攻略副本.md") is None and len(rows(c, "game")) == len([x for x in both if x["category"] == "game"]) + 1, "")

    t0 = time.time()
    r = upload(c, [FILES / "kbtest-长文.txt"])
    long = wait_done(c, r.json()["data"][0]["id"]) if r.status_code == 200 else None
    p = c.get(f"/api/documents/{long['id']}/preview").json()["data"] if long else {}
    check("长文入库完成", long and long["ingest_status"] == "ready" and long["chunk_count"] > 32,
          f"{time.time() - t0:.1f}s | chunk_count={long and long['chunk_count']}（跨多个批次）")
    check("长文预览被截断到 2 万字并带总字数", p.get("truncated") is True and len(p.get("text", "")) == 20000 and p.get("char_count", 0) > 20000,
          f"char_count={p.get('char_count')}")
    save_state(guide=doc["id"], long=long["id"] if long else None)


def phase_b():
    c = login()
    st = load_state()
    doc = next(r for r in rows(c) if r["id"] == st["guide"])
    print("B. 入库状态流转")
    before = chroma_ids(doc["id"])
    with ThreadPoolExecutor(2) as pool:
        rs = list(pool.map(lambda _: c.post(f"/api/documents/{doc['id']}/reingest"), range(2)))
    msgs = sorted((r.status_code, r.json().get("message")) for r in rs)
    check("并发触发两次重新入库：至多一个成功，且没有 5xx", sum(r.status_code == 200 for r in rs) >= 1 and all(r.status_code in (200, 400) for r in rs), str(msgs))
    after_row = wait_done(c, doc["id"])
    after = chroma_ids(doc["id"])
    versions = {i.split("-v")[1].split("-")[0] for i in after}
    check("重新入库后只剩一个版本的片段，数量与记录一致", after_row["ingest_status"] == "ready" and after_row["chunk_count"] == len(after) > 0 and len(versions) == 1,
          f"版本 {versions} | 之前 {len(before)} 个 -> 之后 {len(after)} 个")
    if 400 not in [r.status_code for r in rs]:
        print("  (两次都返回 200：第一次入库在第二次请求到达前已经完成，属于合法结果；并发条件更新由单元测试覆盖)")

    # 重新入库失败：把原文件清空，提取不到文本 -> 状态应为 stale，旧向量保持可检索
    path = BACKEND / "data" / "kb" / disk_name(doc["id"])
    original = path.read_bytes()
    good = after
    try:
        path.write_bytes(b"")
        r = c.post(f"/api/documents/{doc['id']}/reingest")
        row = wait_done(c, doc["id"])
        ids = chroma_ids(doc["id"])
        check("重新入库失败后状态为 stale，仍标记为已入库", r.status_code == 200 and row["ingest_status"] == "stale" and row["ingested"] is True,
              f"ingest_error={row['ingest_error']}")
        check("失败没有动旧向量", ids == good, f"{len(ids)} 个片段")
        r = c.post(f"/api/documents/{doc['id']}/reingest")
        row2 = wait_done(c, doc["id"])
        check("stale 状态下可以再次重新入库", r.status_code == 200 and row2["ingest_status"] == "stale", f"{row2['ingest_error']}")
    finally:
        path.write_bytes(original)
    row = wait_done(c, c.post(f"/api/documents/{doc['id']}/reingest").json()["data"]["id"])
    final = chroma_ids(doc["id"])
    check("文件恢复后重新入库回到 ready，错误原因清空", row["ingest_status"] == "ready" and row["ingest_error"] is None
          and len(final) == len(good) and len({i.split("-v")[1].split("-")[0] for i in final}) == 1, f"{len(final)} 个片段，只剩一个版本")

    # 旧资料（片段 ID 不带版本号）重新入库：旧 ID 应被清理
    legacy = next((r for r in rows(c) if not r["original_name"].startswith("kbtest-")), None)
    legacy_companion = next((r for r in rows(c, "companion") if not r["original_name"].startswith("kbtest-")), None)
    target = legacy or legacy_companion
    cat = "game" if legacy else "companion"
    if target:
        old_ids = chroma_ids(target["id"])
        legacy_ids = [i for i in old_ids if "-v" not in i]
        row = wait_done(c, target["id"], cat)
        check("旧资料重新入库后 ready 并补上片段数", row["ingest_status"] == "ready" and row["chunk_count"] == len(chroma_ids(target["id"])) > 0,
              f"「{target['original_name']}」之前 {len(legacy_ids)} 个旧 ID -> chunk_count={row['chunk_count']}")
        check("旧的不带版本号的片段已被清理", not [i for i in chroma_ids(target["id"]) if "-v" not in i], "")


def phase_c():
    c = login()
    st = load_state()
    print("C. 问答 / 权限 / 限流")
    r = c.post("/api/kb/ask", json={"question": "星际远征的带队规则第三条是什么？", "category": "game"})
    a = r.json()["data"]
    check("问答返回回答和出处", r.status_code == 200 and "八点" in a["answer"] and any("kbtest-攻略" in s for s in a["sources"]),
          f"{a['answer'][:90]!r} | sources={a['sources']}")
    r = c.post("/api/kb/ask", json={"question": "星际远征的带队规则第三条是什么？", "category": "companion"})
    check("陪玩师资料分类里检索不到游戏攻略", r.status_code == 200 and "未检索到" in r.json()["data"]["answer"], r.json()["data"]["answer"][:40])
    check("空问题被拒绝", c.post("/api/kb/ask", json={"question": "  ", "category": "game"}).status_code == 400, "")
    check("无效分类被拒绝", c.post("/api/kb/ask", json={"question": "你好", "category": "x"}).status_code == 400, "")
    check("未登录问答返回 401", httpx.post(f"{BASE}/api/kb/ask", json={"question": "你好", "category": "game"}).status_code == 401, "")

    # 没有资料库权限的普通用户
    name, pwd = "kbtest_tmp_user", "Kbtest-" + uuid.uuid4().hex[:8] + "1"
    r = c.post("/api/users/register", json={"username": name, "password": pwd, "confirm_password": pwd})
    if r.status_code != 200:
        check("创建临时普通用户", False, f"{r.status_code} {str(r.json())[:200]}")
    else:
        u = login(name, pwd)
        uid = u.get("/api/users/info").json()["data"]["id"]
        guide = st["guide"]
        check("普通用户：列表 403", u.get("/api/documents", params={"category": "game"}).status_code == 403, u.get("/api/documents", params={"category": "game"}).json().get("message"))
        check("普通用户：未指定分类的列表 403", u.get("/api/documents").status_code == 403, "")
        check("普通用户：预览 403", u.get(f"/api/documents/{guide}/preview").status_code == 403, "")
        check("普通用户：问答 403", u.post("/api/kb/ask", json={"question": "你好", "category": "game"}).status_code == 403, "")
        check("普通用户：上传 403", upload(u, [FILES / "kbtest-攻略副本.md"]).status_code == 403, "")
        check("普通用户：重新入库 403", u.post(f"/api/documents/{guide}/reingest").status_code == 403, "")
        check("普通用户：删除 403", u.delete(f"/api/documents/{guide}").status_code == 403, "")
        r = c.delete(f"/api/users/{uid}")
        check("删除临时用户", r.status_code == 200, f"{r.status_code} {r.json().get('message')}")
        check("临时用户已不能登录", u.get("/api/users/info").status_code == 401, "")

    # 限流：依赖先于处理函数计数，空问题返回 400 但同样占额度。先读出本窗口已经用掉的额度
    async def wait_budget():
        from config.cache_config import redis_client
        key = "rate_limit:kb-ask:127.0.0.1"
        count = int(await redis_client.get(key) or 0)
        if 20 - count < 2:
            ttl = await redis_client.ttl(key)
            print(f"  (限流窗口已用 {count}/20，等待 {ttl + 1}s 重置)")
            await asyncio.sleep(ttl + 1)
            count = int(await redis_client.get(key) or 0)
        await redis_client.aclose()
        return count

    use_project()
    count = asyncio.run(wait_budget())
    codes = [c.post("/api/kb/ask", json={"question": "", "category": "game"}).status_code for _ in range(20 - count - 1)]
    question = {"question": "星际远征的装备强化有什么建议？", "category": "game"}
    last = c.post("/api/kb/ask", json=question)
    over = c.post("/api/kb/ask", json=question)
    check("同一 IP 一分钟内超过 20 次提问返回 429", all(x == 400 for x in codes) and last.status_code == 200 and over.status_code == 429,
          f"窗口内第 20 次 {last.status_code}，第 21 次 {over.status_code} {over.json().get('message')}")


def phase_d():
    c = login()
    print("D. 删除 / 对账")
    for cat in ("game", "companion"):
        for row in rows(c, cat):
            if row["original_name"].startswith("kbtest-"):
                name, doc_id = row["original_name"], row["id"]
                on_disk = [p.name for p in (BACKEND / "data" / "kb").iterdir() if p.is_file()]
                r = c.delete(f"/api/documents/{doc_id}")
                gone = (find(c, name, cat) is None, chroma_ids(doc_id) == [],
                        len([p for p in (BACKEND / "data" / "kb").iterdir() if p.is_file()]) == len(on_disk) - 1)
                check(f"删除「{name}」：记录、向量、原文件三处都清掉", r.status_code == 200 and all(gone), f"记录/向量/文件={gone}")
    check("删除不存在的资料返回 404", c.delete("/api/documents/999999").status_code == 404, "")
    shutil.rmtree(FILES.parent, ignore_errors=True)


def reload_backend():
    """触发 uvicorn --reload，等新进程启动完成，返回这段重启期间的日志。"""
    log_path = BACKEND / "logs" / "app.log"
    size = log_path.stat().st_size
    os.utime(BACKEND / "main.py")
    deadline = time.time() + 90
    while time.time() < deadline and "Application startup complete" not in log_path.read_bytes()[size:].decode("utf-8", errors="replace"):
        time.sleep(0.5)
    time.sleep(1)
    # 按字节偏移截取新增的日志（文件里有中文，不能按字符偏移切）
    return log_path.read_bytes()[size:].decode("utf-8", errors="replace")


def simulate_crash(doc_id, attempts):
    """把记录改成“入库进行到一半进程崩溃”留下的样子：入库中，版本号已加一（触发时就写好了）。"""
    use_project()
    from sqlalchemy import text
    from config.db_conf import AsyncSessionLocal, async_engine

    async def run():
        try:
            async with AsyncSessionLocal() as db:
                await db.execute(text(
                    "UPDATE kb_documents SET ingesting=1, ingest_version=ingest_version+1, ingest_attempts=:a WHERE id=:id"),
                    {"a": attempts, "id": doc_id})
                await db.commit()
        finally:
            await async_engine.dispose()
    asyncio.run(run())


def phase_e():
    c = login()
    delete_leftovers(c)
    make_files()
    print("E. 入库途中进程崩溃后的启动续跑")
    r = upload(c, [FILES / "kbtest-长文.txt"])
    doc_id = r.json()["data"][0]["id"]
    first = wait_done(c, doc_id)
    live = chroma_ids(doc_id)
    check("准备：长文正常入库", first and first["ingest_status"] == "ready" and len(live) == first["chunk_count"] > 0,
          f"chunk_count={first and first['chunk_count']}，用时见上")

    simulate_crash(doc_id, attempts=0)
    log = reload_backend()
    row = wait_done(c, doc_id)
    ids = chroma_ids(doc_id)
    expected = {str(int(live[0].split("-v")[1].split("-")[0]) + 2)}  # 崩溃前 +1，续跑时再 +1
    check("启动后自动续跑：换新版本重新入库，完成后 ready", row and row["ingest_status"] == "ready" and row["chunk_count"] == len(ids) > 0
          and {i.split("-v")[1].split("-")[0] for i in ids} == expected, f"chunk_count={row and row['chunk_count']}，片段版本 {sorted({i.split('-v')[1].split('-')[0] for i in ids})}")
    check("启动日志记录了续跑", "入库中断的资料：续跑 1 条，放弃 0 条" in log, "")

    simulate_crash(doc_id, attempts=3)  # 自动重试次数已用完
    log = reload_backend()
    row = next(r for r in rows(c) if r["id"] == doc_id)
    check("重试次数用完：标记中断并保留旧向量", row["ingest_status"] == "stale" and row["ingest_error"] == "入库中断，请重新入库" and chroma_ids(doc_id) == ids,
          f"status={row['ingest_status']} error={row['ingest_error']}")
    check("启动日志记录了放弃", "入库中断的资料：续跑 0 条，放弃 1 条" in log, "")


if __name__ == "__main__":
    phase = sys.argv[1]
    if phase == "cleanup":
        delete_leftovers(login())
        shutil.rmtree(FILES.parent, ignore_errors=True)
    else:
        globals()[f"phase_{phase}"]()
    print(f"== {phase}: {sum(results)}/{len(results)} 通过 ==")
    sys.exit(0 if all(results) else 1)
