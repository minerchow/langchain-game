# backend — FastAPI 项目架构与新增模块指南

给 AI agent 看的。新建业务模块请**照抄 `article` 模块**（`models/article.py` + `schemas/article.py` + `crud/article.py` + `routers/article.py`，就是标准范例，直接读这四个文件）。不要照抄 `user`（含注册/登录/改密等特例）。

## 技术栈

FastAPI(异步) · SQLAlchemy 2.0 async + MySQL(aiomysql) · Alembic · JWT(access+refresh) · passlib/bcrypt · Redis(异步，可选) · python-dotenv · uv

## 目录

```
main.py        # 建 app(lifespan)、CORS、注册全部路由、挂载 /uploads 静态目录
config/        # db_conf.py(get_db/AsyncSessionLocal/async_engine)、jwt_config.py、cache_config.py
models/        # 第1层 ORM。base.py: Base / BaseNoTimestamp
schemas/       # 第2层 Pydantic
crud/          # 第3层 DB 操作，无 HTTP 逻辑
routers/       # 第4层端点。__init__.py 导出，main.py include
utils/         # auth security permissions pagination response exception(_handlers) logger enums
cache/         # base_cache.py: BaseCache（Redis 读缓存）
services/      # rag_service / doc_rag_service / agent_service（向量检索与智能体，不走 4 层 CRUD）
scripts/       # init_rbac.py init_menus.py create_admin.py build_companion_index.py rebuild_kb_index.py
alembic/       # 唯一迁移入口；根目录 migrations/*.sql 是遗留脚本，勿用
tests/         # unittest 单元测试，在 backend 下运行：.venv/Scripts/python.exe -m unittest discover -s tests -t .
```

## 4 层依赖方向

`routers → crud → models/schemas/utils`；`crud → models/schemas`；`schemas`、`models` 不反向依赖项目内部。禁止 crud 引 router、model 引 schema。

## 硬性约定（读代码推不出来，必须遵守）

1. **禁止数据库层外键**：不用 `ForeignKey` / `ForeignKeyConstraint` / 任何 DB-level FK。关联字段用普通 `Integer`（按需 `index=True`），关系只靠 ORM `relationship()` 显式声明 `foreign_keys` / `primaryjoin`（见 `models/article.py`）。
2. **一律软删除**：`is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)`。所有查询都要带 `is_deleted == False`；delete 只置位，绝不物理删。
3. **时间戳是北京时间 UTC+8，不是 UTC**：`Base` 的 `created_at`/`updated_at` 由 `models/base.py` 的 `_now_beijing()` 填充（`DateTime` 无时区）。纯关联表（如 `companion_game`/`companion_service`）继承 `BaseNoTimestamp` 以去掉这两列。
4. **CRUD 用 `flush()` 不用 `commit()`**：`get_db` 在 yield 成功后统一 commit、异常 rollback。
5. **分页只走依赖**：`pagination: PaginationParams = Depends()`（`utils/pagination.py`），禁止在路由里手写 `page`/`page_size` Query。`page_size` 上限 100，超出**静默截断**而非 422。
6. **准入一律用权限码常量**，禁止硬编码角色名（角色只是权限集合，改配置即可改准入）。用 `require_permission` / `require_any_permission`，常量在 `utils/permissions.py`。`require_role`/`require_any_role` 只留给"角色本身即资源"的场景（用户-角色绑定，`routers/role.py`，前缀 `/api`）。旧的 `allow_user`/`allow_author`/`allow_admin` 已废弃。
7. **新增权限码必须同步 `scripts/init_rbac.py` 并重新执行该脚本**，否则线上查不到该权限。预置角色：`admin` / `author` / `user`。
8. **属主校验两步走**：依赖写 `require_any_permission(X, X_OWN)`，函数体内再 `check_own_or_permission(user, X, obj.user_id)`——有跨属主的 `X` 直接放行，否则要求本人，不然 403。
9. **响应统一** `success_response(message=, data=)` / `error_response()`（`utils/response.py`），体为 `{code, message, data}`；错误直接 `raise HTTPException`，由 `register_exception_handlers(app)` 统一格式化。序列化用 `XResponse.model_validate(obj)`，分页用 `XListResponse(...).model_dump()`。
10. **入参存在性校验放路由层**（如 create 前查 user 是否存在），不放 CRUD。update/delete 的 CRUD 接收 ORM 对象而非 id，因此属主检查是调用方的责任。

## 命名与结构约定

- **schemas 五件套**：`XBase` → `XCreate(XBase)`；`XUpdate` 平铺 BaseModel、字段全 Optional（配 `exclude_unset=True` 做局部更新）；`XResponse(XBase)` 加 `id`/时间戳/计算字段 + `model_config = ConfigDict(from_attributes=True)`；`XListResponse`(`items/total/page/page_size/total_pages`)。`Field(description=)` 中文可选。
- **CRUD 函数签名**：`get_x_by_id(db, x_id) -> X | None`（`result.scalars().unique().one_or_none()`）、`get_xs(db, page, page_size) -> tuple[list[X], int]`（自算 offset，返回 items+total）、`create_x(db, data, user_id)`（`X(**data.model_dump(), user_id=...)` → add → flush → refresh）、`update_x(db, obj, data)`、`delete_x(db, obj)`。全部 async，首参 `db: AsyncSession`。读查询按需 `joinedload()`。
- **路由**：`APIRouter(prefix="/api/<复数>", tags=["<复数>"])`。历史遗留有 camelCase 前缀（`/api/gameCategories`、`/api/serviceItems`）；新增 RESTful 资源用 `/api/<小写复数>`。前端页面另走 `/api/front/*`。
- **模型**：继承 `Base`；计算字段用 `@property`（如 `user_name`）；写 `__repr__` 便于调试。

## 新增模块步骤

1. `models/<m>.py` → 2. `schemas/<m>.py` → 3. `crud/<m>.py` → 4. `routers/<m>.py`
5. `uv run alembic revision --autogenerate -m "add_<m>"` → `uv run alembic upgrade head`
6. 注册路由：`routers/__init__.py`（import + `__all__`）**和** `main.py`（`from routers import ...` + `include_router`），两处都要改
7. 有新权限码 → 改 `scripts/init_rbac.py` 并重跑

## 鉴权

`POST /api/users/register|login|refresh`、`GET /api/users/info`；token 走 `Authorization: Bearer <token>`。access/refresh 默认 30min / 7d，由 env `ACCESS_TOKEN_EXPIRE_MINUTES` / `REFRESH_TOKEN_EXPIRE_DAYS` 覆盖。`JWT_SECRET_KEY` 为占位值时只允许 development 启动。`get_current_user`（`utils/auth.py`）解 JWT 返回 User ORM 对象；"登录可选"场景用 `utils/permissions.get_current_user_optional`。

## 环境与配置

`APP_ENV` 决定加载哪个 env 文件：development → `.env`，其余 → `.env.<APP_ENV>`（`.env.test` / `.env.production`）。`config/db_conf.py` 内含各环境 DB_CONFIG 字典，默认库名 development=`game`、test=`app_db_test`。

## 缓存（可选）

读多写少的接口用 `cache/base_cache.py` 的 `BaseCache(prefix=..., default_expire=...)`：先 `await cache.get_json(key)` 命中即返回，回源后 `await cache.set(key, value)`。非默认要求，按需引入。

<!-- CODEGRAPH_START -->
## CodeGraph

In repositories indexed by CodeGraph (a `.codegraph/` directory exists at the repo root), reach for it BEFORE grep/find or reading files when you need to understand or locate code:

- **MCP tool** (when available): `codegraph_explore` answers most code questions in one call — the relevant symbols' verbatim source plus the call paths between them, including dynamic-dispatch hops grep can't follow. Name a file or symbol in the query to read its current line-numbered source. If it's listed but deferred, load it by name via tool search.
- **Shell** (always works): `codegraph explore "<symbol names or question>"` prints the same output.

If there is no `.codegraph/` directory, skip CodeGraph entirely — indexing is the user's decision.
<!-- CODEGRAPH_END -->
