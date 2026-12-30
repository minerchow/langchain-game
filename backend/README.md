# FastAPI Init

一个基于 FastAPI 的项目脚手架，集成了 SQLAlchemy 2.0 异步 ORM、Redis 缓存、JWT 认证、RBAC 权限管理等功能。

## 技术栈

| 层级 | 技术 |
|------|------|
| 框架 | FastAPI (async) |
| ORM | SQLAlchemy 2.0 (async, MySQL via aiomysql) |
| 迁移 | Alembic |
| 认证 | JWT (access + refresh token) |
| 密码 | bcrypt via passlib |
| 缓存 | Redis (async) |
| 权限 | RBAC (角色-权限模型) |
| 包管理 | uv |

## 快速启动

```bash
# 1. 安装依赖
uv sync

# 2. 配置环境变量（见 .env 文件）

# 3. 初始化数据库（导入快照 + 迁移 + 基础数据，详见「数据库初始化」一节，顺序不能乱）
mysql -u root -p < app_db.sql
PYTHONPATH=. uv run python -m alembic upgrade head
PYTHONPATH=. uv run python scripts/init_rbac.py
PYTHONPATH=. uv run python scripts/init_menus.py

# 4. 创建/接管第一个管理员（快照里的 xiaoming 没有可用密码，用它顺手设密码并确认 admin 绑定）
PYTHONPATH=. uv run python scripts/create_admin.py xiaoming

# 5. 启动服务
uv run python -m uvicorn main:app --reload
```

启动后访问：
- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`

## AI 助手（LangChain Agent + MCP + Chroma）

前台 `/aiAssistant` 页面对话链路依赖三个服务，除主服务外还需启动 MCP 与 Chroma：

**一键启停**（backend 目录下，双击或命令行执行均可）：

```bat
start_all.bat   :: 依次拉起 Chroma(8002) → MCP(8003) → 主服务(8000)，各占一个控制台窗口
stop_all.bat    :: 按端口(8000/8002/8003)找到 PID 强制结束，并兜底清理 chroma.exe
```

| 服务 | 端口 | 启动命令 | 说明 |
|------|------|----------|------|
| 主服务 | 8000 | `uv run python -m uvicorn main:app --reload` | 接口 `/api/ai/chat`（JWT 鉴权） |
| MCP 服务 | 8003 | `uv run python -m mcp_server` | FastMCP Streamable HTTP（`:8003/mcp`），查库工具 |
| Chroma 向量库 | 8002 | `uv run chroma run --path ./chroma_data --port 8002` | 陪玩师资料语义检索、资料库问答（RAG） |

> 注意：三个命令都在 `backend/` 目录下执行。Chroma 监听的是 `localhost`（IPv6），`.env` 中 `CHROMA_HOST` 需保持为 `localhost` 而非 `127.0.0.1`。

MCP 工具一览（均为只读，用户身份从透传的 JWT 解析，模型不能指定查询对象）：

| 工具 | 数据来源 | 典型问题 |
|------|----------|----------|
| `get_companion_games(name)` | companion + companion_game | "陪玩师大司马会玩哪些游戏" |
| `search_companions(game)` | 同上 + game_category | "有哪些会玩英雄联盟的陪玩师" |
| `get_companion_detail(name)` | companion | "大司马的评分/简介/价格" |
| `search_companion_docs(query)` | Chroma 向量库 | "擅长 MOBA 且风格搞笑的陪玩师" |

对话系统提示词要求模型：查询必须走工具、只按查询结果回答、工具返回 error ≠ 没有数据。新增/修改陪玩师资料后，重跑向量化脚本同步检索结果（幂等，按 companion_id 覆盖）：

```bash
.venv/Scripts/python.exe -m scripts.build_companion_index
```

## 资料库（上传 → 向量化 → 问答）

后台 `/knowledgeBase` 页面，接口为 `/api/documents`（上传 / 列表 / 预览 / 重新入库 / 删除）与 `/api/kb/ask`（问答）。
链路：提取文本 → 分块 → Embedding → 写入 Chroma 的 `KB_COLLECTION` 集合（cosine 度量）；问答时按分类检索片段，再交给模型作答。

- **入库在后台进行**：上传接口只同步保存文件并校验能否切分（任一文件有问题则整批撤销，返回 400 及原因），返回的记录状态为「入库中」，前端轮询列表直到变为「已入库」或「失败」（`ingest_status` / `ingest_error`）。服务重启时，停在「入库中」的资料会被标记为「入库中断」，重新入库即可。
- **切分**：Markdown / DOCX 先按标题切成章节（表格保留在原位，超长章节再按句子切），TXT / PDF 按中文句末标点切；PDF 按页提取，片段带页码。文本文件按 UTF-8 读取，失败时自动识别编码（兼容 GBK）。
- **检索**：取相似度最高的 `KB_TOP_K` 个片段，相似度低于 `KB_MIN_SIMILARITY` 的视为不相关，直接返回「未检索到」而不调用模型。每次检索会在日志里打印各片段的相似度，可据此调整阈值。

| 环境变量 | 默认值 | 说明 |
|------|------|------|
| `KB_COLLECTION` | `kb_docs` | Chroma 集合名 |
| `KB_TOP_K` | `3` | 每次检索取回的片段数 |
| `KB_MIN_SIMILARITY` | `0.45` | cosine 相似度低于该值视为不相关 |
| `KB_MAX_CHUNKS` | `5000` | 单份资料的片段数上限，超出拒绝入库 |
| `KB_EMBEDDING_WORKERS` | `4` | 向量化时并发请求 Embedding 服务的批数 |

更换 `EMBEDDING_MODEL`，或把旧的 L2 度量集合迁移到 cosine 之后，需要重建索引（先写入临时集合，全部成功才替换原集合；任一资料失败则保持原集合不变）：

```bat
:: 先启动 Chroma；执行前停止主服务，或执行后重启主服务
.venv\Scripts\python.exe -m scripts.rebuild_kb_index
```

实现细节见文末「模块实现思路：kbDocument（资料库）」。

> `kb_documents.ingest_error` 列由迁移 `f4a1c6d2e8b3` 添加，入库版本相关的列（`ingesting` / `ingest_version` / `ingest_attempts` / `chunk_count` / `content_hash`）由迁移 `a7c3e9f1b5d2` 添加；更新代码后先执行 `PYTHONPATH=. uv run python -m alembic upgrade head`。

## 权限模型

项目采用 RBAC（基于角色的访问控制）模型：

```
用户(User) -- N:N --> 角色(Role) -- N:N --> 权限(Permission)
```

### 预置角色

| 角色 | 说明 |
|------|------|
| `admin` | 管理员，可管理所有资源和用户 |
| `author` | 作者，可创建/编辑自己的文章 |
| `user` | 普通用户，可查看文章 |
| `reader` | 读者，仅可查看文章 |

### 权限控制方式

路由层使用以下依赖注入进行权限检查：

```python
from utils.permissions import require_role, require_any_role, require_permission

# 需要指定角色
@router.get("/admin-only")
async def admin_only(user = Depends(require_role("admin"))):
    ...

# 需要任意一个角色
@router.post("/articles")
async def create_article(user = Depends(require_any_role("author", "admin"))):
    ...

# 需要指定权限
@router.delete("/items/{id}")
async def delete_item(user = Depends(require_permission("article:delete"))):
    ...
```

---

## 接口文档

### 统一响应格式

```json
{
  "code": 200,
  "message": "操作成功",
  "data": { ... }
}
```

### 认证方式

需要认证的接口在请求头中携带 JWT Token：

```
Authorization: Bearer <access_token>
```

---

### 1. 健康检查

| 方法 | 路径 | 认证 | 说明 |
|------|------|------|------|
| GET | `/health` | 无 | 服务健康检查 |

---

### 2. 用户模块 (`/api/users`)

| 方法 | 路径 | 权限 | 说明 |
|------|------|------|------|
| POST | `/api/users/register` | 无 | 用户注册 |
| POST | `/api/users/login` | 无 | 用户登录 |
| POST | `/api/users/refresh` | 无 | 刷新 Token |
| GET | `/api/users/info` | 登录用户 | 获取当前用户信息 |
| GET | `/api/users/{user_id}` | admin | 查看指定用户信息 |
| PUT | `/api/users/{user_id}/roles` | admin | 修改用户角色 |
| DELETE | `/api/users/{user_id}` | admin | 删除用户（软删除） |

#### POST `/api/users/register` — 用户注册

**请求体：**
```json
{
  "username": "string (必填, max 50)",
  "password": "string (必填, min 6)"
}
```

**响应：**
```json
{
  "code": 200,
  "message": "注册成功",
  "data": {
    "id": 1,
    "username": "xiaoming",
    "nickname": null,
    "avatar": null,
    "roles": []
  }
}
```

#### POST `/api/users/login` — 用户登录

**请求体：**
```json
{
  "username": "string (必填)",
  "password": "string (必填)"
}
```

**响应：**
```json
{
  "code": 200,
  "message": "登录成功",
  "data": {
    "user": {
      "id": 1,
      "username": "xiaoming",
      "nickname": null,
      "avatar": null,
      "roles": [{"id": 1, "name": "admin"}]
    },
    "token": {
      "access_token": "eyJ...",
      "refresh_token": "eyJ...",
      "token_type": "bearer",
      "expires_in": 1800
    }
  }
}
```

#### POST `/api/users/refresh` — 刷新 Token

**请求头：** 无需 Authorization

**请求体：**
```json
{
  "refresh_token": "string (必填)"
}
```

**响应：**
```json
{
  "code": 200,
  "message": "Token刷新成功",
  "data": {
    "access_token": "eyJ...",
    "refresh_token": "eyJ...",
    "token_type": "bearer",
    "expires_in": 1800
  }
}
```

#### GET `/api/users/info` — 获取当前用户信息

**请求头：** `Authorization: Bearer <access_token>`

**响应：**
```json
{
  "code": 200,
  "message": "获取用户信息成功",
  "data": {
    "id": 1,
    "username": "xiaoming",
    "nickname": null,
    "avatar": null,
    "roles": [{"id": 1, "name": "admin"}]
  }
}
```

#### GET `/api/users/{user_id}` — 查看指定用户（admin）

**请求头：** `Authorization: Bearer <admin_token>`

**路径参数：** `user_id` — 用户ID

**响应：** 同上 `UserResponse` 格式

#### PUT `/api/users/{user_id}/roles` — 修改用户角色（admin）

**请求头：** `Authorization: Bearer <admin_token>`

**路径参数：** `user_id` — 用户ID

**请求体：**
```json
{
  "role_ids": [1, 2, 3]
}
```

**响应：**
```json
{
  "code": 200,
  "message": "修改用户角色成功",
  "data": {
    "id": 2,
    "username": "xiaoming2",
    "nickname": null,
    "avatar": null,
    "roles": [{"id": 1, "name": "admin"}, {"id": 3, "name": "reader"}]
  }
}
```

#### DELETE `/api/users/{user_id}` — 删除用户（admin）

**请求头：** `Authorization: Bearer <admin_token>`

**路径参数：** `user_id` — 用户ID

**响应：**
```json
{
  "code": 200,
  "message": "删除用户成功"
}
```

---

### 3. 文章模块 (`/api/articles`)

| 方法 | 路径 | 权限 | 说明 |
|------|------|------|------|
| GET | `/api/articles` | 无 | 文章列表（公开） |
| GET | `/api/articles/{article_id}` | user/author/admin | 文章详情 |
| POST | `/api/articles` | author/admin | 创建文章 |
| PUT | `/api/articles/{article_id}` | author/admin | 更新文章（仅作者） |
| DELETE | `/api/articles/{article_id}` | admin | 删除文章 |

#### GET `/api/articles` — 文章列表（公开）

**查询参数：**
| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `page` | int | 1 | 页码 (≥1) |
| `page_size` | int | 10 | 每页数量 (1-100) |

**响应：**
```json
{
  "code": 200,
  "message": "获取文章列表成功",
  "data": {
    "items": [
      {
        "id": 1,
        "title": "文章标题",
        "content": "文章内容",
        "user_id": 1,
        "user_name": "xiaoming",
        "created_at": "2024-01-01T00:00:00",
        "updated_at": "2024-01-01T00:00:00"
      }
    ],
    "total": 25,
    "page": 1,
    "page_size": 10,
    "total_pages": 3
  }
}
```

#### GET `/api/articles/{article_id}` — 文章详情

**请求头：** `Authorization: Bearer <token>`

**路径参数：** `article_id` — 文章ID

**响应：**
```json
{
  "code": 200,
  "message": "获取文章详情成功",
  "data": {
    "id": 1,
    "title": "文章标题",
    "content": "文章内容",
    "user_id": 1,
    "user_name": "xiaoming",
    "created_at": "2024-01-01T00:00:00",
    "updated_at": "2024-01-01T00:00:00"
  }
}
```

#### POST `/api/articles` — 创建文章

**请求头：** `Authorization: Bearer <author/admin_token>`

**请求体：**
```json
{
  "title": "string (必填, max 255)",
  "content": "string (可选)"
}
```

**响应：** 返回创建后的 `ArticleResponse`

#### PUT `/api/articles/{article_id}` — 更新文章

**请求头：** `Authorization: Bearer <author/admin_token>`

**路径参数：** `article_id` — 文章ID

**请求体（部分更新）：**
```json
{
  "title": "新的标题 (可选)",
  "content": "新的内容 (可选)"
}
```

**注意：** 只能更新自己的文章，否则返回 `403`

**响应：** 返回更新后的 `ArticleResponse`

#### DELETE `/api/articles/{article_id}` — 删除文章

**请求头：** `Authorization: Bearer <admin_token>`

**路径参数：** `article_id` — 文章ID

**响应：**
```json
{
  "code": 200,
  "message": "删除文章成功"
}
```

---

### 4. 角色管理 (`/api/roles`)

> 所有角色管理接口均需要 admin 权限

| 方法 | 路径 | 权限 | 说明 |
|------|------|------|------|
| GET | `/api/roles` | admin | 角色列表（分页） |
| GET | `/api/roles/all` | admin | 所有角色（不分页） |
| GET | `/api/roles/{role_id}` | admin | 角色详情 |
| POST | `/api/roles` | admin | 创建角色 |
| PUT | `/api/roles/{role_id}` | admin | 更新角色 |
| DELETE | `/api/roles/{role_id}` | admin | 删除角色 |

#### GET `/api/roles` — 角色列表

**查询参数：**
| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `page` | int | 1 | 页码 |
| `page_size` | int | 10 | 每页数量 |

**响应：**
```json
{
  "code": 200,
  "message": "获取角色列表成功",
  "data": {
    "items": [
      {
        "id": 1,
        "name": "admin",
        "description": "管理员",
        "permissions": [{"id": 1, "code": "user:manage", "name": "用户管理"}]
      }
    ],
    "total": 4,
    "page": 1,
    "page_size": 10,
    "total_pages": 1
  }
}
```

#### POST `/api/roles` — 创建角色

**请求体：**
```json
{
  "name": "string (必填)",
  "description": "string (可选)"
}
```

**响应：** 返回创建后的 `RoleResponse`

#### PUT `/api/roles/{role_id}` — 更新角色

**请求体（部分更新）：**
```json
{
  "name": "string (可选)",
  "description": "string (可选)"
}
```

#### DELETE `/api/roles/{role_id}` — 删除角色

**响应：**
```json
{
  "code": 200,
  "message": "删除角色成功"
}
```

---

### 5. 权限管理 (`/api/permissions`)

> 所有权限管理接口均需要 admin 权限

| 方法 | 路径 | 权限 | 说明 |
|------|------|------|------|
| GET | `/api/permissions` | admin | 权限列表（分页） |
| GET | `/api/permissions/all` | admin | 所有权限（不分页） |
| GET | `/api/permissions/{permission_id}` | admin | 权限详情 |
| POST | `/api/permissions` | admin | 创建权限 |
| PUT | `/api/permissions/{permission_id}` | admin | 更新权限 |
| DELETE | `/api/permissions/{permission_id}` | admin | 删除权限 |

#### GET `/api/permissions` — 权限列表

**查询参数：**
| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `page` | int | 1 | 页码 |
| `page_size` | int | 10 | 每页数量 |

**响应：**
```json
{
  "code": 200,
  "message": "获取权限列表成功",
  "data": {
    "items": [
      {
        "id": 1,
        "code": "user:manage",
        "name": "用户管理",
        "description": "管理用户账号和角色"
      }
    ],
    "total": 10,
    "page": 1,
    "page_size": 10,
    "total_pages": 1
  }
}
```

#### POST `/api/permissions` — 创建权限

**请求体：**
```json
{
  "code": "string (必填, 如 article:create)",
  "name": "string (必填, 如 创建文章)",
  "description": "string (可选)"
}
```

#### PUT `/api/permissions/{permission_id}` — 更新权限

**请求体（部分更新）：**
```json
{
  "code": "string (可选)",
  "name": "string (可选)",
  "description": "string (可选)"
}
```

#### DELETE `/api/permissions/{permission_id}` — 删除权限

**响应：**
```json
{
  "code": 200,
  "message": "删除权限成功"
}
```

---

## 项目结构

```
fastapi-init/
├── main.py                  # 应用入口
├── config/                  # 配置层
│   ├── db_conf.py           #   数据库引擎 & 会话工厂
│   ├── jwt_config.py        #   JWT 配置
│   └── cache_config.py      #   Redis 客户端
├── models/                  # ORM 模型层
│   ├── base.py              #   Base 基类 (UTC 时间戳)
│   ├── user.py              #   User 模型 (多对多 Role)
│   ├── article.py           #   Article 模型
│   ├── role.py              #   Role 模型 & 关联表
│   └── permission.py        #   Permission 模型
├── schemas/                 # Pydantic 序列化层
│   ├── user.py              #   用户请求/响应模型
│   ├── article.py           #   文章请求/响应模型
│   ├── role.py              #   角色请求/响应模型
│   └── permission.py        #   权限请求/响应模型
├── crud/                    # 数据操作层
│   ├── user.py              #   用户 CRUD
│   ├── article.py           #   文章 CRUD
│   └── role.py              #   角色/权限 CRUD
├── routers/                 # API 路由层
│   ├── health.py            #   健康检查
│   ├── user.py              #   用户接口
│   ├── article.py           #   文章接口
│   └── role.py              #   角色/权限管理接口
├── utils/                   # 工具层
│   ├── auth.py              #   JWT 创建 & 解码
│   ├── security.py          #   密码哈希
│   ├── permissions.py       #   RBAC 权限依赖注入
│   ├── enums.py             #   枚举定义
│   ├── response.py          #   统一响应格式
│   └── exception_handlers.py#   全局异常处理
├── cache/                   # 缓存层
│   └── base_cache.py        #   Redis 缓存基类
├── alembic/                 # 数据库迁移
│   └── versions/            #   迁移脚本
├── scripts/                 # 初始化脚本（均为幂等，可重复执行）
│   ├── init_rbac.py         #   种权限码与角色
│   ├── init_menus.py        #   种左侧菜单树
│   └── create_admin.py      #   创建第一个管理员并绑定 admin 角色
├── .env                     # 开发环境变量
├── .env.test                # 测试环境变量
├── .env.production          # 生产环境变量
├── pyproject.toml           # 依赖配置
├── alembic.ini              # Alembic 配置
└── README.md                # 本文档
```

## 默认账号

| 用户名 | 密码 | 角色 |
|--------|------|------|
| xiaoming | 需要自行设置 | admin |
| xiaoming2 | 需要自行设置 | author |

设密码用 `PYTHONPATH=. uv run python scripts/create_admin.py xiaoming`（幂等：已存在则重置密码并确保绑定 admin，不存在则创建）。生产空库引导见「数据库初始化」一节。

## 多环境配置

| 环境 | 配置文件 | 启动命令 |
|------|----------|----------|
| 开发 | `.env` | `APP_ENV=development uv run fastapi dev main.py` |
| 测试 | `.env.test` | `APP_ENV=test uv run fastapi dev main.py` |
| 生产 | `.env.production` | `APP_ENV=production uv run fastapi run main.py` |

## 数据库初始化与迁移

### 全新环境的初始化顺序

`app_db.sql` 是 Navicat 手工导出的**快照**（含开发数据、`alembic_version` 停在 `b7e1a2c3d4f5`），它本身不含 `menu` 表也不含 `menu:*` 权限码，因此导入后必须再走三步：

```bash
cd D:/work/fastapi-init

# 1) 导入快照（建库建表；已有库可跳过，直接看下一步）
mysql -u root -p < app_db.sql

# 2) 应用迁移到最新结构（当前 head = d3a9f6c1b842，建 menu 表）
set PYTHONPATH=. uv run python -m alembic upgrade head

# 3) 种权限码与角色（admin 获得全部权限码）
set PYTHONPATH=. && uv run python scripts\init_rbac.py

# 4) 种左侧菜单树（叶子按 code 反查 permission.id 做权限绑定）
set PYTHONPATH=. && uv run python scripts\init_menus.py

# 5)增加一个管理员账号
set PYTHONPATH=. && uv run python scripts\create_admin.py
```

**顺序不能颠倒，且第 3 步不是可选的。** 两个原因：

- `init_menus.py` 按权限 `code` 反查 id，码不存在时直接 `RuntimeError` 回滚，不会静默跳过绑定。
- 本项目**没有 superuser 短路**，`admin` 能过守卫纯粹因为它恰好持有全部权限码，而它的权限集是 `init_rbac.py` 里 `[p["code"] for p in PERMISSIONS]` 算出来的。只跑迁移不跑这个脚本，admin 访问 `/api/menus/*` 会全部 403。

`init_rbac.py` 与 `init_menus.py` 都是幂等的：前者按 `permission.code` / `role.name` upsert，后者按 `menu.path`（命中已软删除的同路径行会复活并同步字段）。重复执行只会打印「已存在」，不会产生重复数据。

### 生产空库引导（第一个管理员）

空库直接发布时存在一个**引导死锁**：`POST /api/users/register` 创建的用户不带任何角色，而绑角色的 `PUT /api/users/{user_id}/roles` 需要 `user:assign_role` 权限；本项目又没有 superuser 短路，所以第一个管理员无法通过 API 自己授权，必须走离线脚本。

不导入开发快照（`app_db.sql` 含开发数据，生产不建议用），完整引导四步：

```bash
# 1) 建表（纯 DDL，无任何数据）
PYTHONPATH=. uv run python -m alembic upgrade head

# 2) 种 20 个权限码 + admin/author/user 三个角色
PYTHONPATH=. uv run python scripts/init_rbac.py

# 3) 种左侧菜单树
PYTHONPATH=. uv run python scripts/init_menus.py

# 4) 创建第一个用户并绑定 admin 角色（省略密码参数则交互式输入，不落 shell 历史）
PYTHONPATH=. uv run python scripts/create_admin.py <用户名>
```

`create_admin.py` 依赖第 2 步的 admin 角色，不存在会直接报错退出；对已有用户（含软删）幂等：复活并重置密码、确保 admin 绑定，不会产生重复数据。跑完之后即可用该账号登录，在前端「用户管理」页正常建号、给其他人分配 author/user 角色。JWT 里只存 user_id、权限每次请求实时查库，绑定立即生效，无需重启服务。

### 校验当前状态

```bash
PYTHONPATH=. uv run python -m alembic current   # 应输出 head 的 revision
```

> **Windows 注意**：`uv run alembic ...` 会报 `error: uv trampoline failed to canonicalize script path`（uv 无法解析 venv 里的入口脚本 shim）。改用 `uv run python -m alembic ...`，或直接调用 `.venv/Scripts/python.exe -m alembic ...`，两者都绕开了那个 shim。

### 模型改动后新增迁移

```bash
# 生成（记得先确认新模型已在 models/__init__.py 里导出，否则 env.py 看不见）
PYTHONPATH=. uv run python -m alembic revision --autogenerate -m "描述"

# 应用 / 回滚一步
PYTHONPATH=. uv run python -m alembic upgrade head
PYTHONPATH=. uv run python -m alembic downgrade -1
```

**autogenerate 的结果必须人工过一遍**，它在本项目有两个已成事实的偏差：会按 ORM 声明生成 `ForeignKeyConstraint`（项目硬性禁止 DB 级外键，见 `AGENTS.md`），且会把 `is_deleted` 建成 `Integer`（`782f2e8edc1b` → 后来由 `b7e1a2c3d4f5` 改回 `Boolean`）。`d3a9f6c1b842_add_menu_table.py` 是手写的，可作为新增表的模板：不写 `ForeignKeyConstraint`、不写 `server_default`（时间戳与布尔默认都留在 Python 侧）。

### 生产风格迁移流程（手写迁移，推荐用于生产发布）

autogenerate 只适合开发环境快速迭代。生产发布的标准做法是**手写迁移脚本 → 生成 SQL 人工审核 → 在目标环境执行**，每一步变更都明确、可 review、可回滚：

**Step 1：修改模型**（`models/<module>.py`），确认新模型已在 `models/__init__.py` 导出。

**Step 2：确认当前迁移 head**（只查看，不连库）：

```bash
PYTHONPATH=. uv run python -m alembic heads
```

新迁移的 `down_revision` 必须接到这个 head 上。

**Step 3：手写迁移文件**。新建 `alembic/versions/<revision_id>_<描述>.py`，以给 `article` 加 `tags` 列为例：

```python
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'a1b2c3d4e5f6'                      # 唯一即可
down_revision: Union[str, Sequence[str], None] = 'd3a9f6c1b842'  # 上一步查到的 head
branch_labels = None
depends_on = None

def upgrade() -> None:
    # 可空 + 无默认值：MySQL 8 走 INSTANT DDL，不锁表，生产安全
    op.add_column('article', sa.Column('tags', sa.String(255), nullable=True))

def downgrade() -> None:
    op.drop_column('article', 'tags')
```

**Step 4：验证迁移链**：

```bash
PYTHONPATH=. uv run python -m alembic heads
```

应显示新 revision 为 `(head)`；若报 `Can't locate revision` 说明 `down_revision` 写错。

**Step 5：离线生成 SQL 预览**（不连库，生产上给 DBA 审核的一步）：

```bash
PYTHONPATH=. uv run python -m alembic upgrade <旧head>:<新revision> --sql
```

**Step 6：应用到数据库**：

```bash
PYTHONPATH=. uv run python -m alembic upgrade head
```

**Step 7：验证结果**：

```bash
PYTHONPATH=. uv run python -m alembic current   # 应输出新 revision (head)
```

**Step 8（可选）：演练回滚**：

```bash
PYTHONPATH=. uv run python -m alembic downgrade -1   # 撤销本次变更
PYTHONPATH=. uv run python -m alembic upgrade head   # 再应用回来
```

**生产迁移原则：**

- **迁移文件一旦合并进主干，永不修改、永不删除**——删除会导致数据库 `alembic_version` 指向不存在的 revision（版本漂移），届时 `upgrade`/`downgrade`/`stamp` 全部报 `Can't locate revision`，只能手工 UPDATE `alembic_version` 修复
- 大表加列用「可空 + 无默认值」（MySQL 8 INSTANT DDL 不锁表）；需要默认值时分三步上线：先加可空列 → 回填数据 → 再收紧约束，每步可独立回滚
- 生产执行前先在预发环境跑一遍，并用 `--sql` 预览实际 DDL
- 回滚预案就是 `downgrade()`，必须与 `upgrade()` 成对认真写

---

## 模块实现思路：gameCategory（游戏分类）

以游戏分类模块为例，说明本项目一个标准业务模块从建表到接口的完整分层套路（service_item、banner 等模块同构）。

### 分层总览

| 分层 | 文件 | 职责 |
|------|------|------|
| 建表 | `game.sql` | MySQL `game_category` 表 |
| Model | `models/gameCategory.py` | SQLAlchemy ORM 实体 |
| Schema | `schemas/gameCategory.py` | Pydantic 入参/出参校验 |
| CRUD | `crud/gameCategory.py` | 数据库读写，只操作 session |
| Router | `routers/gameCategory.py` | HTTP 接口 + 业务规则 |

依赖方向单向：`router → crud → model`，schema 在 router 与 crud 之间传递数据，crud 不感知 HTTP，router 不写 SQL。

### 1. 建表思路

```sql
CREATE TABLE `game_category` (
  `game_id`     int(11) NOT NULL AUTO_INCREMENT COMMENT '游戏ID',
  `game_name`   varchar(50)  NOT NULL COMMENT '游戏名称',
  `image`       varchar(255) NULL COMMENT '游戏图片URL',
  `tags`        varchar(255) NULL COMMENT '标签(逗号分隔)',
  `description` varchar(255) NULL COMMENT '描述',
  `status`      int(11) NOT NULL DEFAULT 0 COMMENT '状态(0启用 1停用)',
  `game_sort`   int(11) NOT NULL DEFAULT 0 COMMENT '排序',
  `created_at`  datetime DEFAULT CURRENT_TIMESTAMP,
  `updated_at`  datetime DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`game_id`),
  UNIQUE INDEX `uk_game_name`(`game_name`)
) ENGINE=InnoDB ...
```

- `game_name` 加唯一索引 `uk_game_name`，数据库层兜底防重名；
- 状态用 0/1 整型而非 boolean，与 banner、service_item 等表风格统一；
- `tags` 用逗号分隔字符串而非关联表，轻量化设计；
- 时间戳由数据库默认值维护（`CURRENT_TIMESTAMP` / `ON UPDATE CURRENT_TIMESTAMP`）；
- 注意：这张表没有对应 Alembic 迁移，是手工建表导入的，与 RBAC 系列表走 Alembic 的方式不同。

### 2. Model 层思路

SQLAlchemy 2.0 写法（`Mapped` + `mapped_column`，带类型注解）：

```python
class GameCategory(Base):
    __tablename__ = 'game_category'

    game_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    game_name: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    image: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    tags: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    status: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    game_sort: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
```

关键在父类 `models/base.py` 的 `Base`：

```python
class Base(DeclarativeBase):
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now_beijing)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_now_beijing, onupdate=_now_beijing)
```

- 所有业务表继承 `Base`，自动获得 `created_at` / `updated_at` 两列，不重复声明；
- 时间统一用北京时间（UTC+8）由 Python 端生成，`onupdate` 保证 UPDATE 时自动刷新，与数据库端的 `ON UPDATE CURRENT_TIMESTAMP` 双保险；
- `Base` 下另有 `BaseNoTimestamp` 抽象类，供 `companion_game` / `companion_service` 等纯关联表移除时间戳列。

### 3. Schema 层思路

四段式继承结构，入参与出参分离：

```
GameCategoryBase        公共字段 + 校验规则
├── GameCategoryCreate  创建用（直接继承，必填/默认值按 Base）
├── GameCategoryUpdate  更新用（全字段 Optional，支持部分更新）
└── GameCategoryResponse 响应用（多 game_id + 时间戳，开 from_attributes）
```

- 校验规则与 DB 列严格对齐：`max_length=50` 对应 `varchar(50)`，`status` 用 `ge=0, le=1` 约束取值；
- `GameCategoryResponse` 的 `ConfigDict(from_attributes=True)` 允许直接 `GameCategoryResponse.model_validate(orm对象)`，替代旧版 Pydantic 的 `orm_mode`。

### 4. CRUD 层思路

全异步（`AsyncSession` + 2.0 风格 `select()`），只负责数据访问，**不 commit**：

- **单个查询**：`get_game_category_by_game_id` / `get_game_category_by_name`（后者供唯一性预检查）；
- **创建**：`GameCategory(**category_data.model_dump())` 铺开 Pydantic 字段 → `db.add` + `flush`（拿自增主键）+ `refresh`（刷回数据库生成的时间戳）；
- **更新**：`model_dump(exclude_unset=True)` + `setattr` 循环，只更新请求里实际传了的字段（PATCH 语义）；
- **删除**：`db.delete` 硬删除（本表无 `is_deleted` 软删字段，与 article/user 不同）；
- **分页列表**：动态拼 `conditions`（`game_name` 模糊 `like`、`status` 精确），**先 `func.count()` 后查页**，返回 `(categories, total)`；排序 `game_sort asc, game_id asc`，与前台查询顺序一致。

**事务边界**：CRUD 只有 `flush` 没有 `commit`。commit/rollback 由 `config/db_conf.py` 的 `get_db` 依赖统一处理——请求正常结束 commit，抛异常 rollback。即**一个请求 = 一个事务**，业务代码不管理事务。

### 5. Router 层思路

`prefix="/api/gameCategories"`，5 个接口：

| 方法 | 路径 | 功能 |
|------|------|------|
| GET | `/api/gameCategories` | 分页列表（game_name 模糊 / status 过滤） |
| GET | `/api/gameCategories/{game_id}` | 详情 |
| POST | `/api/gameCategories` | 创建 |
| POST | `/api/gameCategories/{game_id}` | 更新（POST 而非 PUT，前后端约定） |
| DELETE | `/api/gameCategories/{game_id}` | 删除 |

- 每个接口统一挂 `Depends(get_db)`（会话 + 请求级事务）与 `Depends(get_current_user)`（JWT 登录校验）；本模块只要求登录，未接细粒度权限；
- **业务规则放 router 层**：创建/改名前用 `get_game_category_by_name` 查重返回 400，资源不存在统一 404；
- 响应统一走 `utils/response.py` 的 `success_response` 包装成 `{code, message, data}`；列表 data 带 `items / total / page / page_size / total_pages`；
- 分页参数由 `utils/pagination.py` 的 `PaginationParams` 依赖提供，`page_size` 超过 100 自动截断，防止单请求拉取过多数据；
- 注册链路：`routers/__init__.py` 导出 → `main.py` 中 `app.include_router(...)`。

### 6. 请求全流程（以创建为例）

```
POST /api/gameCategories
→ CORS 中间件
→ get_current_user：解析 JWT → 校验 token 类型/有效性 → 查出 user
→ Pydantic 校验 body（game_name 必填、≤50 字符、status ∈ {0,1}）
→ router 查重（400）→ crud.create（add + flush）
→ 请求正常结束，get_db 里 commit
→ GameCategoryResponse.model_validate(orm对象).model_dump()
→ success_response 包装为 {code, message, data}
```

### 7. 已知注意点

- **鉴权粒度只到登录**：未接 `require_permission` 细粒度权限，任何登录用户都能增删改游戏分类，如作为管理端接口建议补权限码校验；
- **查重存在并发竞态**：「先查再插」在并发下可能同时通过检查，靠 DB 唯一索引兜底，`IntegrityError` 由全局异常处理器转义，不会裸 500；
- **删除无引用检查**：`companion.main_game_id`、`companion_game.game_id` 均引用本表，删除分类不校验占用，会留下悬挂引用；
- C 端 `crud/frontGame.py` 以本表为主表聚合陪玩师数与最低价（仅 `status=0`），删除分类会导致前台对应专区消失。

### 8. Python / FastAPI 学习知识点对照

> 本模块虽小，但覆盖了 Python 类型系统、FastAPI 依赖注入、Pydantic v2、SQLAlchemy 2.0 四套核心机制。上面讲的是"每层做什么"，这一节把代码里"用到了但没展开解释"的语言/框架知识点逐一对照，适合以学 Python/FastAPI 为目的的阅读。

#### FastAPI 框架侧

| 代码位置 | 写法 | 知识点 |
|---|---|---|
| routers/gameCategory.py | `@router.get("")` | **装饰器注册路由**：`router.get(path)` 返回装饰器，把函数与（HTTP 方法, 路径）绑进路由表。装饰器本质是"接收函数、返回函数"的高阶语法 |
| 同上 | `game_name: str \| None = Query(None, description=...)` | **类型注解即校验**：FastAPI 按注解自动判断参数来源（路径/查询/请求体）、自动类型转换、自动生成 Swagger 文档。`str \| None` 是 Python 3.10+ 联合类型新语法，与 models 层用的 `Optional[str]` 等价（本项目两种风格并存） |
| 同上 | `pagination: PaginationParams = Depends()` | **类作为依赖**：`Depends()` 不传参时用类型注解本身当依赖；PaginationParams 是 Pydantic 模型，FastAPI 自动把 `page`/`page_size` 查询参数填进去（含 `@field_validator` 的超 100 截断） |
| 同上 | `db: AsyncSession = Depends(get_db)` | **yield 依赖**：`get_db` 是带 `yield` 的 async 生成器——yield 之前是"准备"（开会话），yield 出去的值注入接口函数，接口结束后再执行 yield 之后的代码（commit/rollback）。这是 FastAPI 版的 setup/teardown |
| 同上 | `user: User = Depends(get_current_user)` | **依赖嵌套与缓存**：`get_current_user` 内部自己也 `Depends(get_db)`，依赖可形成树；同一请求内相同依赖默认缓存复用，所以 db 会话全请求只开一次 |
| 同上 | `raise HTTPException(status_code=404, ...)` | **异常即响应**：抛出后由 FastAPI 转 JSON 错误响应；项目自定义异常（如 `IntegrityError`）统一在 `utils/exception_handlers.py` 用 `add_exception_handler` 注册全局处理器 |
| 同上 | 接口未声明 `response_model` | **两种序列化路线**：本项目手动 `model_validate().model_dump()` + `success_response` 包装统一信封；FastAPI 原生路线是 `response_model=GameCategoryResponse` 自动过滤字段并生成响应文档。手动换来了统一 `{code, message, data}`，代价是丢掉自动响应文档 |
| 同上 | 请求体不匹配 Schema | **自动 422**：Pydantic 校验失败时 FastAPI 自动返回 422 + 字段级错误明细，不需要手写校验分支 |
| main.py | `@asynccontextmanager async def lifespan(app)` | **应用生命周期钩子**：yield 前 = 启动时执行，yield 后 = 关停时执行（这里 dispose 数据库引擎、关 Redis）。与 `Depends(get_db)` 的 yield 依赖是同一个生成器思想 |
| main.py | `app.add_middleware(CORSMiddleware, ...)` | **ASGI 中间件**：洋葱结构包在所有路由外层，这里处理浏览器跨域预检 |

#### Python 语言侧

| 代码位置 | 写法 | 知识点 |
|---|---|---|
| crud/gameCategory.py | `GameCategory(**category_data.model_dump())` | **`**` 字典解包为关键字实参**：`model_dump()` 把 Pydantic 对象转 dict，`**` 再摊成 `GameCategory(game_name=..., status=...)` |
| 同上 | `select(...).where(*conditions)` | **`*` 列表解包为位置实参**：条件列表摊开传入；列表为空时 `where()` 不加任何条件——动态拼接查询的惯用法 |
| 同上 | `for field, value in update_data.items(): setattr(category, field, value)` | **`setattr` 反射赋值**：按字符串属性名动态设值，配合 `exclude_unset=True` 实现"只改传入字段" |
| 同上 | `tuple[list[GameCategory], int]` 返回注解 | **泛型内建类型**：Python 3.9+ 直接用 `list`/`dict`/`tuple` 标注，不必再 `typing.List` |
| 同上 | `await db.execute(query)` | **async/await**：协程在等 DB IO 时让出事件循环，不阻塞其他请求——全异步栈的根基。注意 `async def` 接口里若写同步阻塞调用（如 `time.sleep`）会卡住整个事件循环 |
| models/base.py | `Mapped[int]` / `mapped_column(...)` | **声明式映射**：SQLAlchemy 2.0 在类创建时按属性注解收集列信息；`Optional[datetime] = None` 在子类里把继承列"覆盖为不存在"，是 `BaseNoTimestamp` 去掉时间戳的技巧 |
| models/gameCategory.py | `def __repr__(self): return f"<...>"` | **f-string + repr 协议**：print ORM 对象时输出可读调试信息 |
| schemas/gameCategory.py | `class GameCategoryCreate(GameCategoryBase): pass` | **纯继承扩展**：子类不加字段只改语义，Pydantic 分组常用手法 |
| utils/pagination.py | `@field_validator("page_size")` | **Pydantic 字段校验器**：字段级钩子，校验时机在模型构造时，这里做静默截断 |
| utils/response.py | `jsonable_encoder(content)` | **JSON 安全化**：把 `datetime` 等对象转成可 JSON 序列化的类型，作为 `model_dump` 之外的兜底 |

#### SQLAlchemy 会话生命周期（新手最容易懵的点）

```
AsyncSessionLocal()    开会话（get_db 里，async with 自动关）
db.execute(select())   执行查询
db.add(obj)            新对象放进会话——还没发 INSERT
db.flush()             发 SQL 但不提交：拿到自增主键、触发数据库默认值，事务内可见
db.refresh(obj)        把数据库生成的值（如时间戳）刷回对象属性
db.commit()            提交事务（在 get_db 的 yield 之后统一做）
db.rollback()          出异常时回滚（get_db 的 except 分支）
```

`flush` 与 `commit` 的区分是本项目事务设计的关键：flush 让同事务内后续查询能看到刚才的写入，而 commit 推迟到请求出口——一个请求天然一个事务，业务代码完全不管事务。

#### 建议读码顺序与练手

1. 先读 `schemas/gameCategory.py`（纯 Pydantic，无框架耦合）→ 理解"数据的形状"；
2. 再读 `models/gameCategory.py` + `models/base.py` → 对照 game.sql 建表语句理解 ORM 映射；
3. 然后 `crud/gameCategory.py` → 掌握 async 会话与 `select()` 用法；
4. 最后 `routers/gameCategory.py` → 看 FastAPI 如何把三层串成 HTTP 接口；
5. 启动服务打开 `http://127.0.0.1:8000/docs`，对照 Swagger 手动调接口，观察 422（校验失败）/404（不存在）/400（重名）分别怎么触发。

练手建议（由浅入深）：

- 给列表接口加一个"按 game_id 列表过滤"的参数（练 Query 参数 + 动态 conditions）；
- 把更新接口从 POST 改成 PATCH，并想清楚前端要不要同步改（练 HTTP 方法语义）；
- 给删除接口补"被 companion 引用时禁止删除"校验（练跨 model 查询 + 事务内预检查）；
- 用 `response_model` 重写详情接口，对比手动序列化与自动序列化在 Swagger 文档里的差异。

---

## 模块实现思路：serviceItem（服务项目）

服务项目模块与 gameCategory 完全同构，是"平台可售卖的陪玩服务类目"（如"英雄联盟-大乱斗娱乐"），通过 `companion_service` 关联表与陪玩师绑定价格，是下单链路（booking）的定价来源之一。以下按建表 → Model → Schema → CRUD → Router 的顺序说明实现思路，与 gameCategory 重复的公共套路简写，重点讲差异。

### 分层总览

| 分层 | 文件 | 职责 |
|------|------|------|
| 建表 | `game.sql` | MySQL `service_item` 表 |
| Model | `models/serviceItem.py` | SQLAlchemy ORM 实体 |
| Schema | `schemas/serviceItem.py` | Pydantic 入参/出参校验 |
| CRUD | `crud/serviceItem.py` | 数据库读写，只操作 session |
| Router | `routers/serviceItem.py` | HTTP 接口 + 业务规则 |

依赖方向同样是单向的 `router → crud → model`，schema 在中间传数据。

### 1. 建表思路

```sql
CREATE TABLE `service_item` (
  `service_id`   int(11) NOT NULL AUTO_INCREMENT COMMENT '服务项目id',
  `service_name` varchar(50) NOT NULL COMMENT '服务名称',
  `image`        varchar(255) NULL COMMENT '服务图片URL',
  `description`  varchar(255) NULL COMMENT '描述',
  `status`       int(11) NOT NULL DEFAULT 0 COMMENT '状态(0启用 1停用)',
  `service_sort` int(11) NOT NULL DEFAULT 0 COMMENT '排序',
  `created_at`   datetime DEFAULT CURRENT_TIMESTAMP,
  `updated_at`   datetime DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`service_id`),
  UNIQUE INDEX `uk_service_name`(`service_name`)
) ENGINE=InnoDB ...
```

- 与 `game_category` 的列结构几乎一致（名称/图片/描述/状态/排序 + 双时间戳），差别只在没有 `tags` 列——服务项目不需要标签；
- `service_name` 唯一索引 `uk_service_name` 数据库层兜底防重名；
- 状态 0 启用 / 1 停用整型枚举，排序字段 `service_sort` 决定前台筛选区与列表的展示顺序；
- 同样是 `game.sql` 快照手工建表，无 Alembic 迁移。

### 2. Model 层思路

```python
class ServiceItem(Base):
    __tablename__ = 'service_item'

    service_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, comment='服务项目id')
    service_name: Mapped[str] = mapped_column(String(50), nullable=False, unique=True, comment='服务名称')
    image: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, comment='服务图片URL')
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, comment='描述')
    status: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment='状态(0启用 1停用)')
    service_sort: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment='排序')
```

- SQLAlchemy 2.0 写法（`Mapped` + `mapped_column`），每个列带 `comment=` 与建表 SQL 注释一一对应，`service_name` 在 ORM 层再标一次 `unique=True` 与 DB 唯一索引双保险；
- 继承公共 `Base`，自动获得 `created_at` / `updated_at`（北京时间，`onupdate` 自动刷新），不重复声明。

### 3. Schema 层思路

与 gameCategory 相同的四段式结构：

```
ServiceItemBase          公共字段 + 校验规则
├── ServiceItemCreate    创建用（直接继承）
├── ServiceItemUpdate    更新用（全字段 Optional，支持部分更新）
└── ServiceItemResponse  响应用（多 service_id + 时间戳，开 from_attributes）

ServiceItemListResponse  分页包装 {items, total, page, page_size, total_pages}
```

- 校验与 DB 列严格对齐：`max_length=50/255` 对应 varchar，`status` 限 `ge=0, le=1`，`service_sort` 限非负；
- `ServiceItemResponse` 开 `ConfigDict(from_attributes=True)`，router 里直接 `model_validate(orm对象)`。

### 4. CRUD 层思路

全异步（`AsyncSession` + 2.0 风格 `select()`），只flush不commit，与 gameCategory 一字不差的套路：

- **单个查询**：`get_service_item_by_service_id` / `get_service_item_by_name`（后者供重名预检查）；
- **创建**：`ServiceItem(**item_data.model_dump())` → `add` + `flush`（拿自增主键）+ `refresh`（刷回时间戳）；
- **更新**：`model_dump(exclude_unset=True)` + `setattr` 循环，PATCH 语义只改传入字段；
- **删除**：`db.delete` 硬删除，本表无软删字段；
- **分页列表**：动态拼 `conditions`（`service_name` 模糊 `like`、`status` 精确），先 `func.count()` 后查页，排序 `service_sort asc, service_id asc`，返回 `(items, total)`。

**事务边界**同样在 `config/db_conf.py` 的 `get_db`：请求正常结束 commit，抛异常 rollback，一个请求一个事务。

### 5. Router 层思路

`prefix="/api/serviceItems"`，5 个接口：

| 方法 | 路径 | 功能 |
|------|------|------|
| GET | `/api/serviceItems` | 分页列表（service_name 模糊 / status 过滤） |
| GET | `/api/serviceItems/{service_id}` | 详情 |
| POST | `/api/serviceItems` | 创建 |
| POST | `/api/serviceItems/{service_id}` | 更新（POST 而非 PUT，前后端约定） |
| DELETE | `/api/serviceItems/{service_id}` | 删除 |

- 每个接口统一挂 `Depends(get_db)` 与 `Depends(get_current_user)`；与 gameCategory 一样只要求登录，未接细粒度权限；
- **业务规则放 router 层**：创建前查重名返回 400；更新时若改名（`service_name` 传入且 ≠ 当前值）也查重，且资源不存在统一 404；
- 响应统一 `success_response` 包装成 `{code, message, data}`；列表 data 为 `ServiceItemListResponse` 结构；
- 分页参数由 `utils/pagination.py` 的 `PaginationParams` 依赖提供；
- 注册链路：`crud/__init__.py` 导出 → `routers/__init__.py` 导出 → `main.py` 中 `app.include_router(...)`。

### 6. 与其他模块的关系（本模块特有）

这是 serviceItem 区别于 gameCategory 的核心：**它是有"下游"的维表**。

- **`companion_service` 关联表**：`(companion_id, service_id)` 联合主键 + `price`（元/小时）+ 服务说明。陪玩师上架哪些服务、每小时多少钱都挂在这张表；`crud/companion.py` 的 `_validate_service_ids` 在创建/更新陪玩师前校验 service_id 存在且不重复；
- **`booking` 预约表**：`booking.service_id` 引用本表（无 DB 级外键），下单时 `crud/booking.py` 通过 `joinedload(CompanionService.service)` 预加载 service_item 取服务名等信息，引用完整性靠 `routers/booking.py` 下单前的显式校验；
- **C 端筛选区**：`crud/frontCompanion.py` 的 `get_front_filters` 取 `status=0` 且**实际有陪玩师上架**（EXISTS 子查询）的服务项作为筛选项，按 `service_sort` 排序——即服务项目是否出现在前台，取决于有没有陪玩师挂它。

### 7. 请求全流程（以更新为例）

```
POST /api/serviceItems/{service_id}
→ CORS 中间件
→ get_current_user：解析 JWT → 校验 token → 查出 user
→ Pydantic 校验 body（全 Optional，status ∈ {0,1}）
→ router：按 service_id 查 404 → 改名时查重 400
→ crud.update（exclude_unset + setattr + flush）
→ 请求正常结束，get_db 里 commit
→ ServiceItemResponse.model_validate(orm对象).model_dump()
→ success_response 包装为 {code, message, data}
```

### 8. 已知注意点

- **鉴权粒度只到登录**：未接 `require_permission` 细粒度权限，任何登录用户都能增删改服务项目，作为管理端接口建议补权限码校验；
- **查重存在并发竞态**：「先查再插」在并发下可能同时通过检查，靠 `uk_service_name` 唯一索引兜底；
- **删除无引用检查**：`companion_service.service_id`、`booking.service_id` 均引用本表，删除服务项目不校验占用，会留下悬挂引用——下单链路取不到对应 service_item 时依赖 booking 路由的显式校验挡住；
- 停用（`status=1`）只是让该项从 C 端筛选区消失（`get_front_filters` 只取 `status=0`），已挂在陪玩师身上的 `companion_service` 行不受影响；
- 列表接口默认不过滤 status，管理端需要传 `status` 参数区分启用/停用项。

---

## 模块实现思路：companion（陪玩师）

陪玩师模块是本项目最复杂的标准业务模块：它不是单表 CRUD，而是「**一主表 + 两张纯关联表**」的聚合写入——`companion` 主表存陪玩师档案，`companion_game`（会玩的游戏+段位）、`companion_service`（提供的服务+价格）两张关联表跟随主表一起创建、整体替换、级联删除。前两张表（gameCategory/serviceItem）都是它引用的"字典表"。

### 分层总览

| 分层 | 文件 | 职责 |
|------|------|------|
| 建表 | `game.sql` | MySQL `companion` + `companion_game` + `companion_service` 三张表 |
| Model | `models/companion.py` + `models/companionGame.py` + `models/companionService.py` | 主表实体 + 两张关联表实体 + relationship |
| Schema | `schemas/companion.py` | 嵌套结构的入参/出参校验 |
| CRUD | `crud/companion.py` | 聚合读写：校验、级联创建/替换/删除、预加载查询 |
| Router | `routers/companion.py` | HTTP 接口 + 业务规则（查重、异常转译） |

依赖方向仍是 `router → crud → model`，但 crud 额外横向引用了 `GameCategory` / `ServiceItem` / `User` 三个模型做存在性校验。

### 1. 建表思路

主表 `companion`：

```sql
CREATE TABLE `companion` (
  `companion_id` int(11) NOT NULL AUTO_INCREMENT COMMENT '陪玩师ID',
  `user_id`      int(11) NULL COMMENT '关联用户ID(user表)',
  `nick_name`    varchar(50)  NOT NULL COMMENT '昵称',
  `gender`       int(11) NOT NULL DEFAULT 0 COMMENT '性别(0男 1女)',
  `age`          int(11) NULL COMMENT '年龄',
  `city`         varchar(50) NULL COMMENT '城市',
  `avatar`       varchar(255) NULL COMMENT '头像URL',
  `voice`        varchar(50) NULL COMMENT '声线',
  `price`        int(11) NULL COMMENT '起步价(元/小时)',
  `intro`        varchar(500) NULL COMMENT '个人简介',
  `tags`         varchar(255) NULL COMMENT '标签(逗号分隔)',
  `certified`    int(11) NOT NULL DEFAULT 0 COMMENT '认证状态(0未认证 1已认证)',
  `status`       int(11) NOT NULL DEFAULT 0 COMMENT '状态(0启用 1停用)',
  `main_game_id` int(11) NULL COMMENT '主游戏ID(game_category)',
  `main_rank`    varchar(50) NULL COMMENT '主游戏段位',
  `created_at` / `updated_at` datetime,
  PRIMARY KEY (`companion_id`),
  UNIQUE INDEX `uk_nick_name`(`nick_name`),
  INDEX `idx_user_id`(`user_id`)
) ENGINE=InnoDB ...
```

两张关联表 `companion_game`（companion_id + game_id 联合主键 + 段位）、`companion_service`（companion_id + service_id 联合主键 + 价格 + 说明）：

- **全库无 DB 级外键**（与 Alembic 迁移注释里的约定一致）：引用完整性全部由应用层显式校验承担；
- `nick_name` 唯一索引 `uk_nick_name` 兜底防重名；`user_id` 加普通索引，且可空（允许无绑定账号的陪玩师）；
- 主表冗余了 `main_game_id` / `main_rank` 两列，作为"擅长游戏的第一项"的快照，列表页不用 join 关联表就能展示主游戏；
- `companion_game` / `companion_service` 是纯关联表，没有时间戳列（对应 ORM 的 `BaseNoTimestamp`）。

### 2. Model 层思路

主表 `models/companion.py` 继承 `Base`（自动获得双时间戳），两张关联表 `models/companionGame.py` / `companionService.py` 继承 `BaseNoTimestamp`（去掉时间列）。核心在 relationship 的组织方式：

```python
# 主表侧
user: Mapped[Optional["User"]] = relationship("User", ...backref="companions")
main_game: Mapped[Optional["GameCategory"]] = relationship("GameCategory", ...)

# 关联表侧（companionGame.py / companionService.py 同构）
companion: Mapped["Companion"] = relationship(
    "Companion", ...,
    backref=backref("games", cascade="all, delete-orphan"),
)
game: Mapped[Optional["GameCategory"]] = relationship("GameCategory", ...)
```

- **ORM 级联替代 DB 级联**：级联删除挂在关联表的 `backref(..., cascade="all, delete-orphan")` 上——删除 Companion 时，ORM 负责同步清掉 `companion_game` / `companion_service` 行（替代原 DB 级 `ON DELETE CASCADE`，与全库禁外键约定配套）；
- **主游戏冗余列 + relationship 双轨**：`main_game_id` 是真实列，`main_game` 是同目标的 relationship，另有 `main_game_name` / `user_name` 等 `@property` 快捷取值（供 Response 的 `from_attributes` 直接读取）；
- 全库禁止 DB 外键，所以 relationship 只做查询路径（`primaryjoin` 显式指定），不产生约束。

### 3. Schema 层思路

因为带两张关联表，schema 从"四段式"扩展为**嵌套结构**：

```
入参：
CompanionGameCreate{game_id, game_rank}      擅长游戏项
CompanionServiceCreate{service_id, price, description}  服务项
CompanionCreate{基本字段 + games: list + services: list}   创建（user_id 必填）
CompanionUpdate{全字段 Optional，games/services 传则整体替换}  编辑（无 user_id！）

出参：
CompanionGameItem{game_id, game_rank, game_name}     含字典表名称
CompanionServiceItem{service_id, price, description, service_name}
CompanionResponse{基本字段 + main_game_name/user_name + games/services 嵌套列表 + 时间戳}
```

- **`CompanionUpdate` 刻意去掉 `user_id`**：关联账号创建后不允许换绑，请求里即使携带也会被忽略；
- 入参嵌套项**不带名称**（game_name/service_name 由后端按 ID 查出），出参嵌套项**带名称**（from_attributes 直接读关联表的 `@property`）；
- `games` / `services` 在 Update 里是 `Optional[list]` 而非"逐项增删"：不传不动，传了就整体替换，接口语义简单可预测。

### 4. CRUD 层思路

全异步，只 flush 不 commit。相比单表模块多了三类能力：

**① 显式存在性校验（替代外键）**：`_validate_game_ids` / `_validate_service_ids` / `_validate_user_id` 三个私有函数，检查 ID 存在、去重、user 未软删且未被其他陪玩师绑定，失败抛 `ValueError`（文案即用户提示），由 router 统一转 400。

**② 聚合写入**：

- **创建** `create_companion`：先批量校验 → 插主表（`flush` 拿自增 ID）→ 循环 `db.add` 两类关联行 → 再 `flush` → 最后**用 `get_companion_with_relations` 重新预加载取回**——最后这步是关键：async 会话下懒加载会炸，写完必须显式预加载才能安全序列化嵌套关系；主游戏取擅长游戏的第一项（`game_ids[0]`），与列表页约定一致；
- **更新** `update_companion`：`model_dump(exclude_unset=True)` 后**先 `pop` 掉 games/services**，普通字段走 `setattr`；关联列表传了就给 relationship 赋新列表（旧行由 delete-orphan 级联清理），并同步刷新 `main_game_id` / `main_rank` 冗余列；同样以预加载方式取回；
- **删除** `delete_companion`：`db.delete(companion)` 一行，关联行交给 ORM 级联；绑定的 user 账号不受影响（`is_companion` 是动态计算的，删除后自动消失）。

**③ 预加载 + 子查询的分页列表** `get_companions`：

- 6 个可选过滤条件：昵称/城市模糊 `like`，gender/certified/status 精确，`game_id` 用 **IN 子查询**（`companion_id in (select ...)`）而非 join，避免一对多 join 行数膨胀；
- 排序 `created_at desc, companion_id desc`（最新的在前），先 count 后查页；
- 查询统一挂 `.options(joinedload(user), joinedload(main_game), selectinload(games).selectinload(game), selectinload(services).selectinload(service))`——多对一用 joinedload，一对多再嵌套一对多用 selectinload，`result.scalars().unique()` 去掉 join 展开——保证一次查询拿全嵌套数据。

### 5. Router 层思路

`prefix="/api/companions"`，4 个接口（比前两个模块少一个 GET 详情）：

| 方法 | 路径 | 功能 |
|------|------|------|
| GET | `/api/companions` | 分页列表（昵称/城市模糊，gender/certified/status/game_id 过滤），预加载嵌套关系 |
| POST | `/api/companions` | 创建（嵌套 games/services 一次提交） |
| POST | `/api/companions/{companion_id}` | 更新（关联账号不可变；games/services 整体替换） |
| DELETE | `/api/companions/{companion_id}` | 删除（ORM 级联清关联行） |

- 每个接口统一挂 `Depends(get_db)` 与 `Depends(get_current_user)`；与另两个模块一样只要求登录，未接细粒度权限；
- **异常转译是本 router 的特色**：`ValueError`（校验失败，文案可读）→ 400；`IntegrityError`（并发下撞唯一索引等）→ 400 兜底文案，不裸 500；
- 昵称查重与 gameCategory/serviceItem 同套路：创建前查、更新时改名才查，不存在统一 404；
- 响应统一 `success_response`；列表 data 直接构造 dict（items/total/page/page_size/total_pages），因为 `CompanionResponse` 的嵌套列表由 `model_validate` 填充，不再需要单独的 ListResponse schema。

### 6. 与其他模块的关系

- **user**：`user_id` 绑定后台账号，一人一陪玩师（`_validate_user_id` 查重）；用户的是否陪玩师标识（`is_companion`）按本表动态计算，删除陪玩师不影响账号本身；
- **gameCategory / serviceItem**：两张字典表分别通过 `companion_game` / `companion_service` 被引用，创建/编辑陪玩师是这两个字典表 ID 的主要"消费方"之一；
- **booking**：预约单的 `companion_id` 引用本表，下单校验在 `routers/booking.py`；陪玩师删除后预约单靠自己的冗余字段（booking_no、service_name 等）仍可读；
- **frontCompanion（C 端）**：以本表为主表做多条件筛选（关键词/游戏/性别/服务/段位/价格区间），筛选区选项 `get_front_filters` 只取 `status=0` 且实际有陪玩师的字典项——即停用陪玩师不出现在前台。

### 7. 请求全流程（以创建为例）

```
POST /api/companions
→ CORS 中间件
→ get_current_user：解析 JWT → 校验 token → 查出 user
→ Pydantic 校验 body（嵌套 games/services 列表、user_id 必填）
→ router 昵称查重（400）
→ crud.create：
    _validate_game_ids / _validate_service_ids / _validate_user_id（ValueError→400）
    → 插主表 flush 拿 ID → 批量插两表关联行 → flush
    → get_companion_with_relations 预加载取回
→ get_db commit（一个请求一个事务）
→ CompanionResponse.model_validate(orm对象).model_dump()
→ success_response 包装为 {code, message, data}
```

### 8. 已知注意点

- **鉴权粒度只到登录**：未接 `require_permission` 细粒度权限，任何登录用户都能增删改陪玩师；
- **昵称查重存在并发竞态**：靠 `uk_nick_name` 唯一索引兜底，`IntegrityError` 在 router 显式转 400，不会裸 500；
- **主游戏冗余列靠代码维护**：`main_game_id`/`main_rank` 是"第一项快照"，CRUD 里已保证同步，但绕过本模块直接改 `companion_game` 会造成不一致；
- **整体替换语义**：更新时传 `games`/`services` 会清空重建关联行，行上的自增序号虽无、但 booking 等下游若按行引用需注意（目前下游只引 `service_id`/`companion_id`，不受影响）；
- **删除陪玩师不校验 booking 占用**：历史预约单不会随删除而失效，依赖 booking 自身的冗余字段与状态流转兜底；
- **响应体积**：列表接口每行都带完整嵌套的 games/services，列表页数据量偏大，如出现性能问题可考虑列表瘦身为汇总字段、详情页才给嵌套结构。

---

## 模块实现思路：banner（首页轮播图）

轮播图模块是本项目标准业务模块中最简单的单表 CRUD——纯运营展示型数据，没有关联表、没有被其他模块引用，与 gameCategory / serviceItem 的结构高度同构。它的特色在两处：**表结构为前端渲染做了"视觉降级"设计**（图片缺失时的纯色回退），以及 **router 里有一个免登录的 `/public` C 端接口**（本套后台接口中少数不挂鉴权的例外）。

### 分层总览

| 分层 | 文件 | 职责 |
|------|------|------|
| 建表 | `game.sql` | MySQL `banner` 表 |
| Model | `models/banner.py` | SQLAlchemy ORM 实体 |
| Schema | `schemas/banner.py` | Pydantic 入参/出参校验 |
| CRUD | `crud/banner.py` | 数据库读写，只操作 session |
| Router | `routers/banner.py` | HTTP 接口 + 业务规则 |

依赖方向仍是单向的 `router → crud → model`，且 banner 不引用任何字典表、也不被引用，是独立的"叶子表"。

### 1. 建表思路

```sql
CREATE TABLE `banner` (
  `banner_id`   int(11) NOT NULL AUTO_INCREMENT COMMENT '轮播图ID',
  `title`       varchar(50)  NOT NULL COMMENT '标题',
  `subtitle`    varchar(100) NULL COMMENT '副标题',
  `tag`         varchar(20)  NULL COMMENT '标签角标文字',
  `image`       varchar(255) NULL COMMENT '轮播图片URL(/profile/upload/..)',
  `bg_color`    varchar(10)  NULL COMMENT '回退背景色(图片缺失时, 如 #fff3e8)',
  `fg_color`    varchar(10)  NULL COMMENT '回退前景色(标签/按钮色)',
  `link_text`   varchar(20)  NULL COMMENT '按钮文字',
  `link_url`    varchar(255) NULL COMMENT '跳转地址(站内路由)',
  `status`      int(11) NOT NULL DEFAULT 0 COMMENT '状态(0启用 1停用)',
  `banner_sort` int(11) NOT NULL DEFAULT 0 COMMENT '排序(小的在前)',
  `created_at` / `updated_at` datetime,
  PRIMARY KEY (`banner_id`)
) ENGINE=InnoDB ...
```

- 与 gameCategory/serviceItem 同款骨架：`status`（0启用 1停用）+ `banner_sort`（小的在前）+ 双时间戳；
- 差异点一：**没有任何唯一索引**——`title` 允许重复，运营上两条活动轮播同标题是合理的，因此模块里不需要查重逻辑；
- 差异点二：**为前端渲染做了视觉降级设计**——`image` 可空，图片缺失时前端用 `bg_color`/`fg_color` 画一张纯色卡片兜底；`link_text`/`link_url` 让按钮文案与跳转完全由运营数据驱动，`link_url` 存站内路由而非外链；
- 除 `title`/`status`/`banner_sort` 外全部可空，最宽松的运营表；
- 同样是 `game.sql` 快照手工建表，无 Alembic 迁移。

### 2. Model 层思路

```python
class Banner(Base):
    __tablename__ = 'banner'

    banner_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(50), nullable=False)
    ...
    status: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    banner_sort: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
```

- SQLAlchemy 2.0 写法，列注释与建表 SQL 一一对应；无 relationship（无关联），继承公共 `Base` 自动获得北京时间双时间戳。是三个内容模块里最"薄"的一个。

### 3. Schema 层思路

与 gameCategory/serviceItem 完全相同的四段式：

```
BannerBase          公共字段 + 校验规则
├── BannerCreate    创建用（直接继承）
├── BannerUpdate    更新用（全字段 Optional，支持部分更新）
└── BannerResponse  响应用（多 banner_id + 时间戳，开 from_attributes）

BannerListResponse  分页包装 {items, total, page, page_size, total_pages}
```

- 校验与 DB 列严格对齐：`max_length=50/100/20/255/10` 分别对应各 varchar 长度，`status` 限 `ge=0, le=1`，`banner_sort` 限非负；
- 无嵌套结构（单表），也没有名称回填字段，是标准四段式的最简形态。

### 4. CRUD 层思路

五个函数与前两个模块的套路一字不差（只 flush 不 commit、`exclude_unset` 部分更新、先 count 后查页、`banner_sort asc, banner_id asc` 排序），**外加一个专属查询**：

```python
async def get_enabled_banners(db: AsyncSession) -> list[Banner]:
    """C 端首页轮播：仅启用状态，按排序升序（不分页）。"""
```

- 只取 `status=0` 的项，按排序全量返回——轮播图总量是个位数，不需要分页；
- 这是本模块区别于前两个模块的唯一新增 CRUD 能力：管理端用分页的 `get_banners`，C 端用全量的 `get_enabled_banners`，读写分离在同一 crud 文件里。

### 5. Router 层思路

`prefix="/api/banners"`，6 个接口（比标准模块多一个 public）：

| 方法 | 路径 | 鉴权 | 功能 |
|------|------|------|------|
| GET | `/api/banners/public` | **免登录** | C 端首页轮播（仅启用项，全量，不分页） |
| GET | `/api/banners` | 登录 | 管理端分页列表（title 模糊 / status 过滤） |
| GET | `/api/banners/{banner_id}` | 登录 | 详情 |
| POST | `/api/banners` | 登录 | 创建 |
| POST | `/api/banners/{banner_id}` | 登录 | 更新（POST 而非 PUT，前后端约定） |
| DELETE | `/api/banners/{banner_id}` | 登录 | 删除 |

两个本模块特有的设计：

- **`/public` 免登录接口**：没有 `Depends(get_current_user)`，是游客可访问的首页数据源；前端 `frontend/src/api/banner.ts` 的 `getPublicBanners` 还显式传 `noToken: true` 跳过 Authorization 头，保证未登录也能调；
- **路由声明顺序即正确性**：`/public` 必须声明在 `/{banner_id}` 之前——FastAPI 按注册顺序匹配，若顺序颠倒，`GET /api/banners/public` 会被 `/{banner_id}` 以路径参数吞掉并因 `banner_id: int` 解析失败返回 422。代码里用注释显式标注了这一约定。

其余同构：404 统一、`success_response` 包装、`PaginationParams` 分页、无细粒度权限。与 gameCategory/serviceItem 不同，**没有查重逻辑**（title 无唯一约束，业务允许重复）。

### 6. 与其他模块的关系

- **无下游引用**：banner 是纯展示表，没有 booking/companion 之类的消费方，删除无悬挂引用风险；
- **消费方是前端首页**：C 端首页轮播直接调 `/api/banners/public`；`image` 缺失时前端按 `bg_color`/`fg_color` 渲染纯色卡片，`link_url` 走站内路由跳转——展示效果完全由这条表的运营数据驱动；
- **图片上传**：`image` 存 `/profile/upload/..` 形式的站内路径，依赖项目统一的静态文件/上传能力，本模块自身不处理文件。

### 7. 请求全流程（以 C 端获取轮播为例）

```
GET /api/banners/public
→ CORS 中间件
→ （无 get_current_user，游客直接通过）
→ crud.get_enabled_banners：where status=0，order by banner_sort asc
→ [BannerResponse.model_validate(b).model_dump() for b in banners]
→ success_response 包装为 {code, message, data: [...]}
```

管理端的创建/更新流程与 gameCategory/serviceItem 完全一致：JWT 校验 → Pydantic 校验 → crud 写入 → get_db commit → Response 序列化 → success_response 包装。

### 8. 已知注意点

- **`/public` 接口无鉴权无频控**：游客可无限制拉取，数据本身是公开运营内容所以无泄露风险，但如后续加入敏感运营位需注意；
- **title 无查重、无唯一索引**：是刻意的设计而非遗漏，管理端重复标题需运营自行辨别（靠列表排序/时间区分）；
- **路由顺序约定依赖人工维护**：`/public` 在 `/{banner_id}` 之前是隐式契约，后续往该 router 加新的固定路径段（如 `/export`）同样要放在路径参数路由之前；
- **颜色字段无格式校验**：`bg_color`/`fg_color` 只是 `max_length=10` 的字符串，未校验 HEX 格式，填错只会导致前端回退样式异常，不会报错——建表注释里的示例值 `#07c2a`（5 位）就是一次无校验的笔误，实际生效时应为 6 位 HEX；
- 停用（`status=1`）即从 C 端轮播消失，管理端列表需自行传 `status` 区分，与 serviceItem 的停用语义一致。

---

## 模块实现思路：booking（预约单）

预约模块是交易链路的入口：用户选陪玩师的服务 → 占时段下预约单 → 陪玩师确认/拒绝 → 支付后自动确认。与前面四个模块不同，它涉及**并发占档、状态机流转、多方权限、跨模块联动**，是本项目第一个大量出现"业务规则"而不仅是 CRUD 的模块。

### 分层总览

| 分层 | 文件 | 职责 |
|------|------|------|
| 建表 | `alembic/versions/a1c4e7f92b06_add_booking_table.py`（表也在 `game.sql` 快照中） | MySQL `booking` 表 |
| Model | `models/booking.py` | ORM 实体 + 三个 relationship + 快照字段 |
| Schema | `schemas/booking.py` | 下单/状态流转/取消入参 + 响应 + 时段查询 |
| CRUD | `crud/booking.py` | 数据访问，含 `FOR UPDATE` 锁定查询 |
| Router | `routers/booking.py` | 下单校验、状态机、权限判定、跨模块联动 |

### 1. 建表思路

```sql
CREATE TABLE `booking` (
  `booking_id`    int(11) NOT NULL AUTO_INCREMENT,
  `booking_no`    varchar(32) NOT NULL COMMENT '业务单号',
  `user_id`       int(11) NOT NULL COMMENT '预约用户ID',
  `companion_id`  int(11) NOT NULL COMMENT '陪玩师ID',
  `service_id`    int(11) NOT NULL COMMENT '服务项目ID',
  `service_name`  varchar(50) NOT NULL COMMENT '服务名称快照',
  `price`         int(11) NOT NULL COMMENT '单价快照(元/小时)',
  `hours`         int(11) NOT NULL COMMENT '预约时长(小时)',
  `total_amount`  int(11) NOT NULL COMMENT '总金额(元)',
  `booking_date`  date NOT NULL,
  `start_time`    time NOT NULL,
  `status`        int(11) NOT NULL DEFAULT 0 COMMENT '0待确认 1已确认 2已完成 3已取消 4已拒绝',
  `cancel_reason` varchar(255) NULL,
  `remark`        varchar(255) NULL,
  `created_at` / `updated_at` datetime,
  PRIMARY KEY (`booking_id`),
  UNIQUE INDEX `booking_no`(`booking_no`),
  INDEX `idx_user_id`(`user_id`), INDEX `idx_companion_id`(`companion_id`),
  INDEX `idx_booking_date`(`booking_date`)   -- 迁移脚本里为 (companion_id, booking_date) 复合索引
) ENGINE=InnoDB ...
```

- **无 DB 级外键**：user_id / companion_id / service_id 均为普通 Integer + 索引，引用完整性由 `routers/booking.py` 下单前的显式校验负责（迁移脚本注释里写明是刻意手写而非 autogenerate）；
- **快照字段**：`service_name` 与 `price` 在下单时从 `companion_service` / `service_item` 复制进单子——后续服务改名/调价不影响历史预约，`total_amount = price × hours` 一次算好；
- **无 `is_deleted` 列**：取消是状态流转（status=3），被取消/拒绝的单仍需可查，这是对全库软删除规范的有意偏差（`crud/booking.py` 模块注释里写明）；
- `(companion_id, booking_date)` 复合索引同时服务下单冲突检测与可约时段查询两个高频场景。

### 2. Model 层思路

- 继承 `Base`（双时间戳）；`booking_date`/`start_time` 用 SQLAlchemy 的 `Date`/`Time` 类型分别建模日期与整点开始时间，时段 = `start_time + hours`，不存结束时间（避免冗余不一致）；
- 三个 relationship（user / companion / service）全部无 DB 外键，仅 `primaryjoin` 显式指定查询路径；另有 `user_name` / `companion_name` 两个 `@property` 供 Response 的 `from_attributes` 读取——与 companion 模块同款手法。

### 3. Schema 层思路

Schema 按用例拆分而非四段式（本模块没有"随便编辑"的场景，只有定点操作）：

- `BookingCreate`：用户能填的只有 `companion_id / service_id / hours / booking_date / start_time / remark`——**金额、单号、状态都不由前端提交**；带 `field_validator` 强制 `start_time` 为整点（分秒必须为 0），`hours` 限 1~4 小时；
- `BookingStatusUpdate`：目标状态限 1/2/4（确认/完成/拒绝），**取消被拆到独立接口**，避免状态机被一个万能接口打穿；
- `BookingCancel`：仅一个可选 `cancel_reason`；
- `BookingResponse` / `BookingListResponse`：响应带三方名称回填（user_name / companion_name）+ 快照字段原样输出；
- `BookedSlotsResponse` / `BookedSlotItem`：C 端时间表专用，`end_time` 是计算出来的字符串，跨零点收尾显示为 `24:00`。

### 4. CRUD 层思路

全异步、只 flush 不 commit，特色是**两个锁定查询**：

- `get_booking_by_id(..., for_update=True)`：`with_for_update()` 行锁，供订单模块"查预约+建订单"串行化，防并发重复建单；
- `get_active_bookings_for_update(companion_id, date)`：锁住某陪玩某日的**活跃单**（`ACTIVE_STATUSES = (0, 1)` 待确认/已确认），是下单时段冲突检测的基础——被取消/完成的单不占档；
- `get_active_bookings_in_range`：同口径的区间查询（不加锁），供 C 端可约时段计算；
- `get_companion_service`：单价来源——注意下单取的是 **`companion_service.price`（该陪玩对该服务的定价）**而非服务项目原价，预加载 `service` 取名称快照；
- `get_companion_ids_by_user`：查当前登录用户绑定的陪玩师 ID 列表，供 `/manage` 接单视角的数据范围过滤；
- `create_booking`：`**data.model_dump()` + 路由层算好的 user_id / booking_no / 快照字段 / total_amount 一并落库；
- `update_booking_status`：裸赋值 status + 可选 cancel_reason，状态合法性检查在路由层（状态机不放 CRUD）。

### 5. Router 层思路

`prefix="/api/bookings"` + 一个 C 端 `slot_router`（`/api/front/companions`），7 个接口：

| 方法 | 路径 | 鉴权 | 功能 |
|------|------|------|------|
| POST | `/api/bookings` | `require_permission(BOOKING_CREATE)` | 下单（校验 + 占档 + 建单） |
| GET | `/api/bookings` | 登录 | 我的预约列表（按 user_id 收敛） |
| GET | `/api/bookings/manage` | 登录 | 接单/管理列表（数据范围见下） |
| GET | `/api/bookings/{booking_id}` | 登录 | 详情（仅订单相关方，否则 403） |
| PUT | `/api/bookings/{booking_id}/status` | 登录 | 确认/完成/拒绝（陪玩本人或 admin） |
| PUT | `/api/bookings/{booking_id}/cancel` | 登录 | 取消（区分待确认/已确认两套权限） |
| GET | `/api/front/companions/{companion_id}/booked-slots` | **免登录** | 被占时段表（供前端时间选择） |

本模块 router 层是全项目业务密度最高的，四个关键设计：

- **下单校验链**（POST）：陪玩存在且启用 → 不能预约自己 → 该陪玩确有此服务且服务启用 → 日期不早于今天 → 时段不跨零点 → `FOR UPDATE` 锁活跃单做**区间重叠检测**（`bs < end_min and start_min < be`），冲突返回 409；
- **显式状态机**：`_ALLOWED_TRANSITIONS = {(0,1), (0,4), (1,2)}`，`/status` 接口只允许确认/完成/拒绝，取消走 `/cancel`——非法流转直接 400 并报出 `不允许的状态流转: x -> y`；
- **多方权限模型**（首次在标准模块里出现细粒度权限）：下单/管理用 `require_permission(BOOKING_*)` 权限码；`/manage` 列表 admin 全量可见，陪玩师本人只能看到自己绑定的 companion_ids（无绑定时返回空页而非报错）；详情/操作按"下单人 / 陪玩本人 / 有权限的 admin"三方向判定，`_is_companion_side` 用 relationship 的 `booking.companion.user_id == user.id` 判断；
- **取消联动订单**：取消预约时查 `get_active_order_by_booking`，已支付单调 `order.refund_order`（置已退款），待支付单调 `close_order`（置已关闭）——预约与订单的终态由预约侧统一收口。

### 6. 与其他模块的关系

- **companion / service_item / companion_service**：下单的三方字典来源；金额取 `companion_service.price`，名称快照取 `service_item.service_name`；
- **order**：一笔预约对应至多一笔活跃订单；取消预约联动关单/退款，支付订单联动确认预约（见 order 章节），两者互为状态机的另一半；
- **user**：预约人即登录用户；陪玩师视角通过 `companion.user_id` 反查。

### 7. 请求全流程（以创建预约为例）

```
POST /api/bookings
→ CORS 中间件
→ require_permission(BOOKING_CREATE)：JWT + 权限码校验
→ Pydantic 校验（hours 1~4、start_time 整点）
→ router 校验链：陪玩启用 → 非自己 → 服务有效 → 日期/时段合法
→ get_active_bookings_for_update 行锁 → 时段重叠检测（409）
→ create_booking（快照 + total_amount 落库，flush）
→ get_db commit → 预加载取回 → BookingResponse 序列化
→ success_response 包装为 {code, message, data}
```

### 8. 已知注意点

- **时段冲突检测是应用层比较**而非 DB 约束：靠 `FOR UPDATE` + 同事务串行化保证正确，若未来改成读写分离或加缓存需重新评估并发安全；
- **booking_no 含随机段**：时间戳(UTC)+4 位随机，理论上同秒并发可撞号，靠唯一索引兜底（撞号报 500 由全局异常处理器转义）；
- **状态流转权限依赖 relationship 加载**：`_is_companion_side` 读 `booking.companion`，查询必须带 joinedload，否则 async 懒加载报错——`get_booking_by_id` 已默认预加载，绕开它手写查询会踩坑；
- **取消已确认单要求填原因**（0→3 不要求），前端需按状态区分表单；
- 联动退款只是状态置位（模拟环境），真实资金流需接入支付渠道后补充。

---

## 模块实现思路：order（支付订单）

订单模块是交易链路的另一半：预约单确定后，用户为它创建支付订单并（模拟）支付。模型文件 `models/order.py` 里同时定义了 `Order`（`pay_order` 表）与 `Payment`（`payment` 流水表）——**订单管状态，流水管过程**，是典型的电商式两表结构。与 booking 一样：无 DB 外键、无软删除（关闭/退款是状态流转）、有 Alembic 迁移（`c5b27c85a20a`，表同时在 `game.sql` 快照中）。

### 分层总览

| 分层 | 文件 | 职责 |
|------|------|------|
| 建表 | `game.sql` + `alembic/versions/c5b27c85a20a_add_order_and_payment_tables.py` | `pay_order` + `payment` 两张表 |
| Model | `models/order.py` | Order + Payment 两个实体 |
| Schema | `schemas/order.py` | 下单/支付/关单入参 + 响应 + 管理端统计 |
| CRUD | `crud/order.py` | 数据访问 + 状态置位函数 |
| Router | `routers/order.py` | 幂等建单、模拟支付、状态联动 |

### 1. 建表思路

```sql
CREATE TABLE `pay_order` (
  `order_id`     int(11) NOT NULL AUTO_INCREMENT,
  `order_no`     varchar(32) NOT NULL COMMENT '订单号(OP+时间戳+随机)',
  `booking_id`   int(11) NOT NULL COMMENT '关联预约ID',
  `user_id`      int(11) NOT NULL COMMENT '下单用户ID',
  `amount`       int(11) NOT NULL COMMENT '应付金额(元), 下单时从booking.total_amount快照',
  `status`       int(11) NOT NULL DEFAULT 0 COMMENT '0待支付 1已支付 2已关闭 3已退款',
  `pay_time`     datetime NULL COMMENT '支付完成时间',
  `close_reason` varchar(255) NULL COMMENT '关闭原因',
  `created_at` / `updated_at` datetime NOT NULL,
  PRIMARY KEY (`order_id`),
  UNIQUE INDEX `order_no`(`order_no`),
  INDEX `ix_pay_order_booking_id`(`booking_id`), INDEX `ix_pay_order_user_id`(`user_id`)
) ...

CREATE TABLE `payment` (
  `payment_id`    int(11) NOT NULL AUTO_INCREMENT,
  `payment_no`    varchar(64) NOT NULL UNIQUE COMMENT '支付流水号(PM+时间戳+随机)',
  `order_id`      int(11) NOT NULL COMMENT '订单ID',
  `pay_channel`   int(11) NOT NULL DEFAULT 0 COMMENT '支付渠道(0模拟支付 预留1支付宝 2微信)',
  `amount`        int(11) NOT NULL COMMENT '支付金额(元), 与订单金额一致性校验用',
  `status`        int(11) NOT NULL DEFAULT 0 COMMENT '0支付中 1成功 2失败',
  `callback_data` varchar(255) NULL COMMENT '回调/模拟回调附加数据',
  `paid_at`       datetime NULL COMMENT '成功时间',
  PRIMARY KEY (`payment_id`), INDEX `ix_payment_order_id`(`order_id`)
) ...
```

- **订单/流水分离**：`pay_order` 是状态容器（一个预约同一时刻至多一笔活跃单），`payment` 是每次支付动作的流水（一单可多次尝试支付），渠道字段预留支付宝/微信，当前只实现模拟支付；
- **金额快照**：`amount` 下单时从 `booking.total_amount` 复制，与预约的 `price` 快照同一思路——层层快照保证历史单金额不被上游改动污染；
- 无 DB 外键，`booking_id`/`user_id`/`order_id` 都是普通索引；两表同样无 `is_deleted`（终态即"删"）。

### 2. Model 层思路

- `Order` 与 `Payment` 同文件定义；`Order` 挂 user / booking 两个 relationship，`Payment` 挂 order 一个，全部 `primaryjoin` 显式指定、无 DB 约束；
- `@property` 回填 `user_name` / `booking_no`，供 `OrderResponse` 的 `from_attributes` 直接读取——与 booking/companion 同款；
- 时间戳由 `Base` 统一管理；`crud/order.py` 内部另置了北京时区的 `_now_beijing()` 用于 `pay_time` / `paid_at`，与全库时区约定一致。

### 3. Schema 层思路

按用例拆分，入参极薄：

- `OrderCreate{booking_id}`：创建订单只带一个预约 ID，金额/单号全部后端生成；
- `OrderPay{pay_channel}`：渠道默认 0（模拟），预留 1/2；
- `OrderClose{close_reason}`：关闭必须写原因（与预约取消的"可选原因"不同）；
- `OrderResponse` / `OrderListResponse`：带 `booking_no` / `user_name` 回填；`PaymentResponse` 对应流水；
- `OrderStatsResponse`：管理端营收概况（累计/今日支付金额、支付单数、待支付数），由 `/stats` 接口聚合返回。

### 4. CRUD 层思路

与 booking 同款套路外加支付语义的状态置位：

- `get_order_by_id`：预加载 user/booking 的详情查询；
- `get_active_order_by_booking`：取预约的未终态订单（`ACTIVE_ORDER_STATUSES = (0, 1)`），**建单幂等校验**与取消联动两处使用；
- `get_orders`：动态条件分页（user_id / 单号模糊 / status / 创建日期区间，日期用 `func.date(created_at)` 截断比较），先 count 后查页，joinedload 预加载；
- `create_order` / `create_payment`：纯插入 + flush + refresh；
- **状态置位三函数**：`mark_order_paid`（流水置成功 + 订单置已支付 + 写 `pay_time`）、`close_order`（置已关闭 + 原因）、`refund_order`（置已退款 + 原因，模拟环境直接置位，真实渠道留接入时补充）——"流水与订单同事务置位"在 CRUD 完成，与预约的联动由路由层负责；
- `get_order_stats`：三条聚合查询（sum/count 组合 + 今日 sum + 待支付 count），`func.coalesce` 兜空表。

### 5. Router 层思路

`prefix="/api/orders"`，7 个接口，权限码贯穿（ORDER_CREATE / ORDER_READ / ORDER_MANAGE）：

| 方法 | 路径 | 鉴权 | 功能 |
|------|------|------|------|
| POST | `/api/orders` | `require_permission(ORDER_CREATE)` | 从预约创建订单 |
| GET | `/api/orders` | 登录 | 我的订单列表 |
| GET | `/api/orders/manage` | `ORDER_MANAGE` | 管理端列表（用户/单号/状态/日期区间筛选） |
| GET | `/api/orders/stats` | `ORDER_MANAGE` | 营收统计 |
| GET | `/api/orders/{order_id}` | 登录 | 详情（本人或 ORDER_READ） |
| POST | `/api/orders/{order_id}/pay` | `ORDER_CREATE` | 模拟支付 |
| PUT | `/api/orders/{order_id}/close` | 登录 | 关闭订单（仅本人、仅待支付） |
| GET | `/api/orders/{order_id}/payments` | 登录 | 支付流水（本人或 ORDER_READ） |

三个关键设计：

- **建单幂等 + 并发防护**（POST）：先 `get_booking_by_id(for_update=True)` 行锁预约行，串行化"查重+建单"；再查 `get_active_order_by_booking`，已有未关闭订单则**直接返回已有单**（message="订单已存在"）而非报错——重复点单是幂等的；
- **模拟支付联动预约自动确认**（`/pay`）：校验本人 + 未终态 + 关联预约仍可支付（幂等：已支付直接返回成功）→ 写一笔 `payment` 流水 → `mark_order_paid` 同事务置位 → **若预约还是待确认（0），自动置为已确认（1）**——支付完成即预约生效，一气呵成在一个请求事务里；
- **关单联动取消预约**（`/close`）：仅本人、仅待支付单；关单后反查关联预约，若还在 0/1 状态则联动取消（原因带 `订单关闭联动取消:` 前缀），**释放被占的时段**——与 booking 取消联动关单/退款形成双向闭环：

```
预约取消(3) → 活跃订单：已支付→退款(3) / 待支付→关闭(2)
订单关闭(2) → 活跃预约：0/1 → 取消(3)
支付成功(1) → 待确认预约 → 自动确认(1)
```

### 6. 与其他模块的关系

- **booking**：`booking_id` 引用预约单，金额从 `booking.total_amount` 快照；双向状态联动（支付↔确认、取消/关闭互推），是全项目耦合最深的一对模块；
- **user**：订单归属下单用户，管理端按 user_id 筛选；
- **payment**：一次支付动作一笔流水，订单状态由路由层在流水置成功的同一事务内推进。

### 7. 请求全流程（以模拟支付为例）

```
POST /api/orders/{order_id}/pay
→ CORS 中间件
→ require_permission(ORDER_CREATE)
→ router：订单存在 → 本人 → 幂等(已支付直接返回) → 待支付 → 关联预约仍可支付
→ create_payment（PM 单号，状态 0 支付中）
→ mark_order_paid：流水置成功 + 订单置已支付 + pay_time
→ update_booking_status：预约 0→1 自动确认
→ get_db commit（一个请求一个事务）
→ OrderResponse 序列化 → success_response
```

### 8. 已知注意点

- **支付是模拟实现**：`/pay` 同事务直接置成功，没有异步回调、渠道验签、对账；接入真实渠道时 `pay_channel`/`callback_data`/`payment.status` 的中间态都已预留，但回调入口、金额一致性校验（payment.amount vs order.amount）需重新设计；
- **幂等返回而非报错**：建单与支付对重复请求都返回成功（带"已存在/已支付"提示），前端可安全重试；但这不是标准幂等键方案，极端并发下仍靠行锁串行化兜底；
- **`/close` 仅本人可调**：管理端没有直接关单入口，关单只能通过取消预约联动——防止 admin 绕过预约状态机直接动钱；
- **统计口径**：`/stats` 的"今日"按北京时间 `pay_time` 截断（`func.date`），与 `created_at` 快照的存储时区一致（北京）；
- **booking_no / order_no 撞号**：与 booking 同款"时间戳+随机"方案，靠唯一索引兜底；
- 两张表无软删、无 DB 外键，历史数据完整性依赖"只流转不删除"的使用纪律——清理脚本切勿物理删单。

---

## 模块实现思路：AI 助手（agent + MCP + RAG 全链路）

前台 `/aiAssistant` 页面背后的完整 AI 对话实现。整体分三层：**前端 useChat 渲染 → 主服务 agent 编排 → MCP 工具查库/检索**，流式协议贯穿始终。

### 架构总览

```
前端 /aiAssistant（@ai-sdk/react useChat）
  │  POST /api/ai/chat（SSE，JWT 鉴权）
  ▼
主服务 8000（routers/ai.py → services/agent_service.py）
  │  LangChain create_agent + ChatOpenAI（.env 的 LLM_* 配置）
  │  astream_events 流式编排
  ▼
MCP 服务 :8003/mcp（mcp_server.py，FastMCP Streamable HTTP）
  ├── get_companion_games    → SQLAlchemy 直查 MySQL
  ├── search_companions      → SQLAlchemy 直查 MySQL
  ├── get_companion_detail   → SQLAlchemy 直查 MySQL
  └── search_companion_docs  → Chroma 向量库（:8002，RAG）
```

职责边界：**agent 只负责推理与选工具，业务数据全部由 MCP 工具查询**；用户身份由前端透传的 JWT 解析，模型参数无法指定查询对象（防越权）。流式响应格式为 AI SDK 的 UI Message Stream——每条 chunk 一行 `data: {json}\n\n`（SSE），`Content-Type: text/event-stream`。

### 后端实现

**1. agent 编排（`services/agent_service.py`）**

- `_build_model()`：`ChatOpenAI` 读 `.env` 的 `LLM_BASE_URL / LLM_API_KEY / LLM_MODEL_NAME`，`temperature=0.3`（低随机性，按查询结果组织回答），`thinking: disabled` 关闭思考模式；
- `_load_mcp_tools(authorization)`：`MultiServerMCPClient` 以 `streamable_http` 连接 `:8003/mcp`，**把用户 JWT 放进请求头**，MCP 服务端据此确定查询身份；
- `stream_ask()`：`agent.astream_events(version="v2")` 把 LangChain 事件映射为 UI Message chunk：

| LangChain 事件 | UI Message chunk | 前端效果 |
|---|---|---|
| （请求开始） | `start` + `start-step` | 建立消息容器 |
| `on_tool_start` | `tool-input-available`（toolName） | 🔍 工具状态卡"查询中…" |
| `on_tool_end` | `tool-output-available` | 状态卡变✅"完成" |
| `on_chat_model_stream` | `text-start`（首次）+ `text-delta` | 打字机流式正文 |
| （流结束） | `text-end` + `finish-step` + `finish` | 收尾 |
| 异常（含 GraphRecursionError） | `error`（errorText） | 前端红色错误提示 |

**2. MCP 工具层（`mcp_server.py`）**

四个只读工具，工具内部异常**不抛出而是返回 `{"error": ...}`**——让模型如实告知用户"查询失败"，而不是误读成"没有数据"（防幻觉规则写进了系统提示词）。查询实现上有一个关键坑：`_companion_brief` 里访问 `Companion.main_game_name` 会触发 relationship 的**同步 lazy-load**，在 async 会话中抛 `MissingGreenlet`，因此所有 Companion 查询都必须 `selectinload(Companion.main_game)` 预加载。

**3. RAG（`services/rag_service.py` + `scripts/build_companion_index.py`）**

- 结构化查询（昵称/游戏名明确）不走向量库；**模糊描述类**（"擅长 MOBA 且搞笑的"）才用 `search_companion_docs` 语义检索——这个分流规则同样写在系统提示词里，由模型自行判断；
- 向量化：脚本从库中读启用状态的陪玩师，把昵称/年龄/城市/价格/游戏/段位/标签/简介拼成自然语言文本，用 `EMBEDDING_MODEL`（bge-m3，OpenAI 兼容接口）向量化写入 Chroma；
- **幂等入库**：向量 ID 固定为 `companion-{companion_id}`，重复执行覆盖旧片段，数据更新后重跑脚本即可同步；
- 同步阻塞的 chroma/langchain 调用通过 `anyio.to_thread.run_sync` 丢线程池，避免卡住 MCP 服务的事件循环。

**4. 鉴权链路**

前端每次请求带 `Authorization: Bearer <accessToken>` → 主服务 `get_current_user` 校验 → 原样透传给 MCP → MCP 工具内 `decode_token` + `check_token_valid`（Redis 黑名单 + active jti 轮换校验）→ 解析出 user_id。三层都在同一套 JWT 体系内，token 过期/被顶替在任何一层都会 401。

### 前端实现（`frontend/src/pages/aiAssistant.tsx`）

**流式接入**：`useChat`（`@ai-sdk/react`）+ `DefaultChatTransport`，接口地址 `/api/ai/chat`（经 rsbuild 代理到 8000）。token 通过 **headers 函数**传入——每次请求实时从 cookie 读最新 accessToken，而不是构建时固定：

```tsx
transport: new DefaultChatTransport({
  api: "/api/ai/chat",
  headers: (): Record<string, string> => {
    const token = getAccessToken();
    return token ? { Authorization: `Bearer ${token}` } : {};
  },
})
```

**chunk 类型 → UI 的渲染映射**：

| chunk / part 类型 | 渲染效果 |
|---|---|
| `text-delta` | 正文流式追加（打字机效果） |
| `tool-*` part（input-available → output-available） | 工具状态卡：🔍"查询陪玩师游戏 查询中…" → ✅ 完成（工具名映射为中文） |
| `message-metadata` | assistant 消息内的蓝色状态标签（如"正在加载陪玩师查询工具"） |
| `error` | 红色错误行（含 errorText 原文） |
| `status === "submitted"` | "正在思考…"占位（工具还没开始调用的空窗期） |

### 前端性能优化

**1. `MessageItem` 组件 + `React.memo`（关键优化）**

最初版本在顶层组件里直接 `messages.map` 渲染——流式期间**每个 text-delta 到达都会让整个组件树重渲染一次**，历史气泡全部陪跑 diff，对话越长越卡。优化后：

- 消息项抽成独立的 `MessageItem`，用 `React.memo` 包裹；
- 流式更新时只有**正在生成的那条消息**的对象引用变化触发重渲染，历史消息的 props 引用不变，React 直接跳过 diff；
- 打字机本身不做人工延迟——数据到达即渲染，真实流式的"打字"节奏由后端 token 间隔决定。

**2. 贴底才自动滚动**

- 之前：每个 token 无条件 `scrollIntoView()`——既强行把上翻查看历史的用户拉回底部，又高频触发强制同步布局；
- 现在：`onScroll` 检测距底是否 < 40px（`pinnedRef`），只有贴底状态才滚动；上翻查看历史不被打断，发送新消息时重置回贴底。

**3. 渲染粒度**

正文用 `<span>` 逐段追加而非 `dangerouslySetInnerHTML`/整体字符串替换；空文本 part 过滤掉（`part.text.trim()` 为真才渲染），减少空节点。

### 提问示例（按功能分类）

**① 按昵称查游戏（`get_companion_games`）**

- "陪玩师大司马会玩哪些游戏？"
- "小舟陪玩都会玩什么？段位怎么样？"

**② 按游戏筛选陪玩师（`search_companions`）**

- "有哪些陪玩师会玩云顶之弈？"
- "现在平台上都有哪些陪玩师？"（不传游戏参数，返回列表）

**③ 查陪玩师详情（`get_companion_detail`）**

- "大司马的详细介绍，包括价格和段位"
- "桃桃乌龙是认证陪玩师吗？每小时多少钱？"

**④ 语义模糊检索（`search_companion_docs`，Chroma RAG）**

- "想找个擅长 MOBA 类、风格搞笑、能带妹上分的陪玩师"
- "有没有声音甜、会聊天、适合放松解压的陪玩师？"

**⑤ 闲聊（不走工具，直接回答）**

- "你好，你是谁？"
- "你能帮我做什么？"

**⑥ 混合类（agent 自动串联多个工具）**

- "大司马和小舟陪玩谁更便宜？"——连续调详情/游戏查询做对比
- "找个像大司马一样搞笑的陪玩师，然后告诉我他的价格"——语义检索 + 详情查询

经验规律：**昵称/游戏名明确**的结构化问题走 ①②③（最快、零向量检索开销）；**描述性需求**走 ④；分流判断由系统提示词约束模型自行完成。

### 已知坑与注意点

- **`pywin32` 必装**：`mcp 1.30.0` 在 Windows 上导入 `mcp.client.stdio` 需要真正的 `pywintypes`（`pywin32-ctypes` 这个轻量替代包不够），缺失时报 `ModuleNotFoundError: No module named 'pywintypes'`，主服务启动即挂；
- **fastmcp 版本兼容**：`fastmcp 4.x` 会拉 `mcp 2.x`，与 `langchain-mcp-adapters 0.3.x` 不兼容（`RequestContext` 导入失败），必须锁 `fastmcp>=2.0.0,<4.0.0`（当前 mcp 1.30.0）；
- **async 会话禁同步 lazy-load**：MCP 工具里访问 ORM relationship（如 `companion.main_game_name`）必须 `selectinload` 预加载，否则 `MissingGreenlet`；
- **Chroma 监听 localhost（IPv6）**：`.env` 的 `CHROMA_HOST` 必须是 `localhost` 而非 `127.0.0.1`，否则连接被拒；
- **端口分配**：8000 主服务 / 8002 Chroma / 8003 MCP，8002 与 8003 不要混用；
- **agent 步数上限**：`AGENT_RECURSION_LIMIT`（.env，默认 14）控制单轮最大编排步数，达到上限返回 `GraphRecursionError` 的友好提示而非挂死；
- **token 过期边界**：对话中途 accessToken 过期会 401 并显示错误，axios 的自动刷新逻辑没有覆盖 `useChat` 的 fetch；需要时给 transport 换自定义 `fetch` 复用刷新逻辑。

---

## 模块实现思路：kbDocument（资料库）

后台 `/knowledgeBase` 页面背后的资料库模块：管理员上传资料 → 提取文本、切分、向量化后写入 Chroma → 用户提问时先检索片段，再让模型按片段作答（RAG）。与前面的 CRUD 模块相比，它多了两样东西：

- **第五层 `services`**：主要工作量不在增删改查，而在一条外部处理链路（提取 → 切分 → Embedding → 向量库），所以在四层之外加了 `services/doc_rag_service.py`；
- **两份数据**：MySQL 的 `kb_documents` 是事实来源（有哪些资料、入库到哪一步），Chroma 里的向量只是由原文件推导出来的数据，可以随时重建。两者之间没有事务，模块的大部分设计都在回答"两边对不上怎么办"。

### 分层总览

| 分层 | 文件 | 职责 |
|------|------|------|
| 建表 | `alembic/versions/e2f3a4b5c6d7_add_kb_documents_table.py`、`f4a1c6d2e8b3_add_kb_documents_ingest_error.py`（表也在 `game.sql` 快照中） | MySQL `kb_documents` 表 |
| Model | `models/kbDocument.py` | ORM 实体 + 计算属性 `ingest_status` |
| Schema | `schemas/kbDocument.py` | 资料记录 / 预览 / 问答的入参与响应 |
| CRUD | `crud/kbDocument.py` | 数据访问、上传撤销、入库的触发与回写、启动续跑 |
| Service | `services/doc_rag_service.py` | 文本提取、切分、带版本的向量写入与清理、检索、集合校验与重建、路径安全解析 |
| Router | `routers/document.py`、`routers/kbAsk.py` | 上传编排、后台入库、问答 |
| 脚本 | `scripts/rebuild_kb_index.py` | 重建整个向量集合；`--check` 只对账不重建 |
| 端到端测试 | `scripts/e2e_kb.py` | 针对运行中的服务做端到端测试（a 上传校验 / b 入库状态 / c 问答权限限流 / e 启动续跑 / d 清理），密码经环境变量 `KB_E2E_PASSWORD` 传入 |
| 测试 | `tests/test_doc_rag_service.py`、`tests/test_kb_ingest_flow.py` | 切分 / 编码 / 路径边界 / 片段清理，入库编排的版本、回写与超时 |
| 前端 | `frontend/src/api/kbDocument.ts`、`frontend/src/pages/knowledgeBase/index.tsx` | 列表、上传、状态轮询、问答 |

### 1. 建表思路

```sql
CREATE TABLE `kb_documents` (
  `id`             int(11) NOT NULL AUTO_INCREMENT,
  `original_name`  varchar(255) NOT NULL COMMENT '原始文件名',
  `disk_name`      varchar(255) NOT NULL COMMENT '磁盘文件名',
  `rel_path`       varchar(512) NOT NULL COMMENT '相对 data/kb 的路径',
  `size`           int(11)      NOT NULL COMMENT '字节数',
  `ext`            varchar(20)  NOT NULL COMMENT '扩展名',
  `category`       varchar(20)  NOT NULL DEFAULT 'game' COMMENT '资料分类：game 游戏资料 / companion 陪玩师资料',
  `ingested`       tinyint(1)   NOT NULL COMMENT '是否有可检索的向量；重新入库期间和失败后保持不变',
  `ingesting`      tinyint(1)   NOT NULL DEFAULT 0 COMMENT '是否有入库任务正在进行',
  `ingest_version` int(11)      NOT NULL DEFAULT 0 COMMENT '入库版本号：每次入库加 1，片段 ID 带着它以区别新旧版本',
  `ingest_attempts` int(11)     NOT NULL DEFAULT 0 COMMENT '启动时自动续跑的次数，手动触发入库时清零',
  `chunk_count`    int(11)      NULL COMMENT '最近一次成功入库写入的片段数',
  `ingest_error`   varchar(500) NULL COMMENT '最近一次入库失败的原因；没有失败的入库时为空',
  `content_hash`   varchar(64)  NULL COMMENT '文件内容的 SHA-256，用于内容去重',
  `created_at` / `updated_at` datetime,
  PRIMARY KEY (`id`),
  UNIQUE INDEX `uq_kb_documents_original_name`(`original_name`(191)),
  UNIQUE INDEX `uq_kb_documents_content_hash`(`content_hash`)
) ENGINE=MyISAM ...
```

`ingest_error` 由迁移 `f4a1c6d2e8b3` 追加，其余入库相关的列由迁移 `a7c3e9f1b5d2` 追加；冲突治理字段（`is_active` / `priority` / `superseded_by`）与 `kb_conflicts` 表由迁移 `1b28a02d5392` 追加，`game.sql` 快照里都没有。

- **表里不存正文和向量**：原文件落在 `data/kb/`，向量在 Chroma，表只管"元数据 + 入库状态"。原文件是唯一能重新生成向量的东西，所以删除资料时三处一起删；
- **`original_name` 与 `disk_name` 分离**：磁盘文件名用 `uuid4().hex + 扩展名`，重名、中文、非法字符都不会出问题；原名只用于展示和查重；
- **查重是"先查再插" + 唯一索引兜底**：与 gameCategory 同款，并发下靠索引保证不出现两条同名记录（撞索引由全局 `IntegrityError` 处理器转成 400）。文件内容的 SHA-256 存进 `content_hash`，同样建了唯一索引：换个文件名上传同一份内容会被拒绝，避免同一段内容在检索结果里重复出现。旧资料这一列是空的，不参与比对；
- **四种入库状态由三个字段表达**，不单独加 status 列：`ingesting=True` 是入库中（此时旧向量仍然可检索）；否则看 `ingested`，为 True 表示有可检索的向量，此时 `ingest_error` 为空是已入库、非空是"最近一次重新入库失败，仍在用旧向量"（`stale`）；`ingested=False` 是失败，原因写在 `ingest_error` 里；
- **入库带版本号**：每次入库 `ingest_version` 加 1，片段 ID 里带着它。重新入库写的是新版本的片段，成功后才清理旧版本；失败只清理这一次写的，旧版本不受影响；
- **无 DB 外键、硬删除**：资料记录没有"软删除后保留"的业务价值，删除即物理删除；
- **表引擎是 MyISAM，不支持事务**：迁移脚本没有指定引擎，表沿用 MySQL 服务器的默认引擎（项目里经 Alembic 建立的表都是如此）。这意味着 `db.rollback()` 撤销不了已经插入的行，所以上传失败时的"整批撤销"是回滚之后再显式删除，而不是只靠回滚（见 Router 层）。

### 2. Model 层思路

- 继承 `Base`（双时间戳），字段与建表语句一一对应；
- `ingest_status` 是 `@property` **计算属性，不落库**——派生状态只在一处定义，不会和真实字段打架。`KbDocumentResponse` 开了 `from_attributes`，序列化时按属性名直接读到它：

```python
@property
def ingest_status(self) -> str:
    """入库状态：indexing 入库中 / ready 已入库 / stale 已入库但最近一次重新入库失败 / failed 入库失败。"""
    if self.ingesting:
        return "indexing"
    if not self.ingested:
        return "failed"
    return "stale" if self.ingest_error else "ready"
```

### 3. Schema 层思路

按用例拆分，没有沿用 `*Base / *Create / *Update` 四段式（上传不需要 Create，治理字段用单独的 `KbDocumentUpdate`）：

- `KbDocumentResponse`：资料记录 + `ingest_status` / `ingest_error` / `chunk_count` + 治理字段 `is_active` / `priority` / `superseded_by`，上传结果和列表共用一份（新增字段向后兼容）。不返回 `disk_name` / `rel_path`：页面用不到，也没必要把服务器上的存储路径暴露出去；
- `KbDocumentUpdate`：治理字段全 Optional，供 `PATCH /api/documents/{doc_id}` 做局部更新；`priority` 只能是 `0` 普通 / `1` 重要 / `2` 权威，`superseded_by` 须为存在的其他资料；
- `KbDocumentPreviewResponse`：预览文本 + `char_count`（抽取出的总字符数，不是字节数）+ `truncated`（超过 2 万字时只返回开头，此时 `text` 不是全文）；
- `KbAskRequest{question, category}`：字段类型保持 `str`，"非空 / 长度 / 分类取值"这类带业务含义的校验放在路由里做。原因是**错误信封**：路由里抛 `HTTPException(400, "问题不能为空")`，经全局处理器变成 `{code, message, data}`；写成 Pydantic 约束则返回 FastAPI 默认的 422 `{"detail": [...]}`，和其他接口对不上；
- `KbAskResponse{answer, sources}`：`sources` 是去重后的出处标签，例如 `游戏资料.md（四、第五人格）`。

### 4. CRUD 层思路

全异步、只操作 session。查询、新增、删除是常规写法（`delete_kb_documents_by_ids` 供上传失败时撤销本批记录，`get_kb_document_by_hash` 供上传前按内容去重），特色在这三个函数。它们都是**条件更新**：把前置条件写进 `WHERE`，用 `rowcount` 判断有没有生效，相当于一次轻量的乐观锁。

- `begin_reingest(db, doc)`：触发重新入库。只有"不在入库中、且版本号没变"才生效，生效时版本号加 1 并返回新版本号，否则返回 0。并发点两次"重新入库"时只有一个请求能成功，另一个拿到 400。不加这道条件的话，两个后台任务先后回写，后一个会以为记录已被删除而清空全部片段：

```python
version = doc.ingest_version + 1
result = await db.execute(
    update(KbDocument)
    .where(
        KbDocument.id == doc.id,
        KbDocument.ingesting.is_(False),
        KbDocument.ingest_version == doc.ingest_version,
    )
    .values(ingesting=True, ingest_version=version, ingest_error=None, ingest_attempts=0)
    .execution_options(synchronize_session=False)
)
return version if result.rowcount == 1 else 0
```

- `finish_ingest(db, doc_id, version, *, error, chunk_count)`：后台入库结束时回写，只更新"仍在进行这一次入库"（`ingesting` 为真且版本号一致）的记录。入库期间记录被删除、或被新的入库取代时不做任何改动，由调用方清理这次写入的片段。失败时不动 `ingested`，旧版本的片段继续可检索；
- `recover_interrupted_documents(db, max_attempts)`：启动时处理停在"入库中"的记录。自动重试次数（`ingest_attempts`）没用完的保持入库中、版本号加 1，交给调用方重新排队；用完的标记为"入库中断，请重新入库"。两种情况都把要清理片段的版本号返回给调用方。

`document_path(rel_path)`（把相对路径还原成绝对路径，`resolve()` 之后用 `is_relative_to(KB_DIR)` 挡住 `../../.env` 这类目录穿越）放在 `services/doc_rag_service.py`：它依赖 service 里的 `KB_DIR`，放进 CRUD 会让数据访问层反向依赖业务服务。`rel_path` 虽然只由服务端写入，但它是"路径"而不是普通字符串，从数据库读出来再拼路径之前必须校验边界。

### 5. Service 层思路（`services/doc_rag_service.py`）

模块的核心，分五段。

**① 读取：四种格式先变成同一种中间结构**

- 中间结构是 LangChain 的 `Document(page_content, metadata)` 列表，由 `extract_document_blocks` 产出：PDF 一页一块（`metadata["page"]` 记页码），其余格式整篇一块；`metadata["structured"]=True` 表示内容带 Markdown 标题；
- **DOCX 转成 Markdown**：用 `Document.iter_inner_content()` 按文档顺序拿到段落和表格。如果直接用 `doc.paragraphs` + `doc.tables`，所有表格会被挪到文末、脱离原来的上下文。标题样式（`Heading N` 或中文的 `标题 N`，`Title` 视为一级；自定义样式会沿 `base_style` 向上找 3 层）转成 `#`，表格转成 Markdown 表格，横向合并的单元格按底层 XML 节点去重；
- **PDF 按页提取**：没有文字层的页（扫描件）跳过；加密且空口令打不开时直接报"PDF 已加密"；
- **文本编码**：先按 UTF-8，失败后用 `charset-normalizer` 识别，并回退到 GB18030（兼容 GBK）。自动识别对很短的内容不可靠——4 字节的"你好"（GBK）会被认成 Big5——所以不足 512 字节时优先按 GB18030 解；
- `extract_document_text`（预览用）和入库走同一套提取逻辑，保证"预览看到的"就是"入库用的"。

**② 切分：先按结构，再按长度**

- 带标题的内容（`.md` / `.docx`）用自己写的 `_split_markdown_sections` 按 `#` 切章节，**一节一个片段**；超过 500 字的章节只切正文，每个片段前面补上标题路径（`王者荣耀攻略 > 一、打野思路 > 1.2 控龙`），脱离章节开头也知道在讲什么；
- 三个容易踩的细节：代码块里的 `# 注释` 不是标题（要跟踪代码围栏的状态）；只有标题、没有正文的空章节不单独成段，直接并入下一节，否则会切出只有一行标题的片段；没有用现成的 `MarkdownHeaderTextSplitter`，因为它对每一行都做 `strip()`（代码块里的缩进会丢），段落之间用硬换行拼接（段落间的空行会丢）；
- 纯文本（`.txt` / PDF）用 `RecursiveCharacterTextSplitter`，在默认分隔符 `["\n\n", "\n", " ", ""]` 后面加中文句末标点 `。！？；，`，并设 `keep_separator="end"` 让片段以完整句子结束。默认分隔符遇到没有空格的长中文段落会一路退到逐字切，把句子切断；
- 每个片段的 metadata 统一为 `source / doc_id / category / chunk_index`，另有可选的 `section`（章节标题）、`page`（页码）。检索结果靠它们标出处，`category` 用于按分类过滤，`doc_id` 用于按资料整体删除；
- 两道上限：`KB_MAX_CHUNKS`（默认 5000）限制单份资料的片段数，先按字符数粗判、切完再精确判，超限直接拒绝。100 MiB 的纯文本能切出上万到十万级片段，光靠文件大小上限拦不住。

**③ 向量库连接：客户端复用，集合只校验一次**

- `chromadb.HttpClient` 构造时就会向服务端请求 identity、tenant、database；`OpenAIEmbeddings` 构造时会新建连接池。如果每次请求都新建，一次检索要多出好几个往返和一次 TLS 握手，所以两者都做成**进程内单例**，用"双重检查锁"保证多线程下只创建一次（代码有删减）：

```python
_embeddings: Optional[OpenAIEmbeddings] = None

def get_embeddings() -> OpenAIEmbeddings:
    global _embeddings
    if _embeddings is None:                 # 先无锁读一次，命中就直接返回
        with _client_lock:
            if _embeddings is None:         # 拿到锁后再查一次
                _embeddings = OpenAIEmbeddings(...)
    return _embeddings
```

- `_check_collection` 在首次使用时创建集合，并记录两件事：距离度量用 **cosine**（Chroma 默认是 l2），以及建库时的 `EMBEDDING_MODEL`。之后结果缓存在 `_collection_spaces` 里，不再重复请求；
- **向量模型校验**：集合记录的模型与当前 `.env` 不一致时直接报错。否则新旧模型的向量混在一个索引里，检索结果会悄悄变差而不是报错。改造前建的旧集合没有这项 metadata，会跳过校验；
- **集合句柄每次重新取**（一次轻量请求），不缓存。集合会被重建脚本整体替换，缓存句柄会指向已经不存在的旧集合；取句柄失败时清掉缓存重试，集合被外部清空后也能自动重建；
- 度量只能在**创建时**指定（metadata 里的 `hnsw:space`），已存在的集合改不了——这正是需要 `rebuild_kb_index` 脚本的原因。

**④ 写入：带版本的固定 ID，失败不留痕迹**

- 片段 ID 固定为 `kb-doc-{doc_id}-v{版本号}-chunk-{序号}`。同一版本重复写入会覆盖（`add_texts` 底层是 upsert），不同版本互不影响；
- `write_chunks` 只负责写本次版本，**失败时不留下这次写入的任何片段**：任何一批出错，等正在执行的批结束后再按 ID 清理（先清理再等的话，清理完还可能有片段写进来）；
- 旧版本不在这里动。入库成功后由路由层调用 `delete_stale_chunks(doc_id, keep_ids)`，删掉该文档不在新 ID 集合里的片段。顺序是"写新版本 → 清理旧版本 → 回写状态"，回写之后才允许触发下一次入库，所以清理不会误伤更新的版本；重新入库失败时旧版本原封不动，仍然可检索；
- **超时与放弃**：路由层用 `anyio.fail_after(KB_INDEX_TIMEOUT)` 给单份资料的入库设总时长上限，到点后不再等待（`abandon_on_cancel=True`），并通过 `cancel` 事件通知 `write_chunks`：还没开始的批不再执行，已写入的片段在退出前清理。chromadb 1.5.9 的 `HttpClient` 没有超时参数（底层是 `httpx.Client(timeout=None)`），所以创建客户端后直接给底层会话设置超时；Embedding 请求同样设了超时和重试次数。不这样做的话，两个挂起的任务就能占满 `Semaphore(2)` 的名额，之后的入库永远排队；
- **并发**：每批 `KB_EMBEDDING_BATCH`（默认 32）个片段，`ThreadPoolExecutor` 同时跑 `KB_EMBEDDING_WORKERS`（默认 4）批，每批一次 Embedding 请求加一次 Chroma 写入。`future.result()` 让任何一批的异常在调用线程重新抛出，`cancel_futures=True` 取消还没开始的批。

**⑤ 检索：带分数，并设相关性阈值**

- 最多取回 `KB_TOP_K`（默认 3）个片段。`similarity_search_with_score` 返回距离；cosine 集合里距离 = 1 − 相似度。低于 `KB_MIN_SIMILARITY`（默认 0.45）的片段视为不相关直接丢弃，全部被丢弃时返回空列表，问答接口直接回复固定文案，不再调用模型；
- 阈值只对 cosine 集合生效：l2 距离换算不成相似度，在旧的 L2 集合上过滤会误伤。集合不是 cosine 时，首次使用会打一条告警；
- 每次检索都在日志里打印各片段的相似度（`资料检索 category=… question=… scores=[…]`），阈值就靠它来校准。
- 检索有总时长上限 `KB_SEARCH_TIMEOUT`（默认 60 秒）：到点后不再等待线程，按检索失败返回，不让一次挂起的检索一直占着线程池。
- **启用资料过滤与优先级加权**（冲突治理）：问答先从数据库取该分类启用中的资料构造 `DocSignal(doc_id, priority, uploaded_at)` 传给 `search_docs`，`doc_signals` 为空时直接返回空、不查向量库；Chroma 过滤条件用 `{"$and": [{"category": {"$eq": category}}, {"doc_id": {"$in": active_ids}}]}`（无 category 时只留 `doc_id $in`）。原始相似度仍按 `KB_MIN_SIMILARITY` 过滤，排序分改为 `rank_score = relevance + KB_PRIORITY_BONUS * priority`（默认 0.1，配 rerank 时 relevance 用 rerank 分数，否则用 cosine 相似度）。优先级/上传时间只存 DB，不写进向量片段 metadata，改治理字段无需重新入库；

### 6. Router 层思路

三个 router，8 个接口。权限码在 `utils/permissions.py`：

| 方法 | 路径 | 鉴权 | 功能 |
|------|------|------|------|
| GET | `/api/documents` | 分类读权限 | 资料列表（可按分类筛选），带入库状态与治理字段；未指定分类时只返回有权限看的分类 |
| POST | `/api/documents` | `kb:manage` + 分类读权限 | 批量上传（单次最多 20 个）：同步保存并校验，向量入库转后台 |
| PATCH | `/api/documents/{doc_id}` | `kb:manage` + 分类读权限 | 更新 `is_active` / `priority` / `superseded_by`；作废时自动把涉及该资料的待处理冲突标记为已处理 |
| GET | `/api/documents/{doc_id}/preview` | 分类读权限 | 预览提取出的文本（最多 2 万字） |
| POST | `/api/documents/{doc_id}/reingest` | `kb:manage` + 分类读权限 | 重新入库（后台执行，成功后触发冲突检测） |
| DELETE | `/api/documents/{doc_id}` | `kb:manage` + 分类读权限 | 删除记录、向量片段和原文件 |
| POST | `/api/kb/ask`、`/api/kb/ask/stream` | 分类读权限；同一 IP 每分钟 20 次 | 按分类检索启用资料并作答（`/ask/stream` 以 SSE 逐 token 返回 `sources` / `delta` / `done` / `error`） |
| GET / POST | `/api/kb-conflicts`、`/api/kb-conflicts/{id}/resolve` | `kb:manage` | 冲突记录查询（按 `status` / `doc_id` 过滤）与标记已处理 |

游戏资料的读权限是 `kb:read`，陪玩师资料是 `kb:read:companion`（`check_kb_category` 按分类检查）。

本模块 router 层的关键设计：

- **上传拆成"同步校验 + 异步入库"两段**。同步段做确定性的事：校验文件名 / 扩展名 / 重名 → 异步写盘（超过 100 MiB 中止）→ 建记录（`ingested=False`）→ 提取并切分；全部通过才 `commit`。此时还没写任何向量，所以失败时不需要清理向量库。文件损坏、空白、编码不对这类错误当场反馈给用户，整批撤销；
- **不信任客户端上传的文件名**：只取 `Path(upload.filename).name`（文件名部分），长度不超过 255；落盘用的名字由服务端生成（`uuid4().hex + 扩展名`），客户端传什么路径都影响不到保存位置。重名检查同时查数据库和本批已用过的名字（批内两个同名文件也会被拦下）。写盘的同时计算文件内容的 SHA-256，查到内容相同的资料就拒绝：换个文件名再传同一份内容没有意义，只会在检索结果里重复出现。单次最多 `MAX_FILES_PER_BATCH`（20）个文件——整批在请求内同步解析，批太大响应会被反向代理的超时掐断，用户看到失败，服务端其实还在处理；
- **整批撤销 = 回滚 + 显式删除**。`kb_documents` 是 MyISAM，`rollback()` 撤销不了已插入的行，所以回滚之后还要按本批记录的 ID 删一次；InnoDB 下这些行已经被回滚，这次删除影响 0 行，两种引擎结果一致。清理过程出任何错都只记日志，不掩盖原始错误。本批记录的 ID 在建记录时就记进 `row_ids`——回滚后 ORM 实例会被 expire，异步环境下再读 `row.id` 会报错：

```python
async def _discard_upload(db: AsyncSession, row_ids: List[int], paths: List[Path]) -> None:
    try:
        await db.rollback()
        if row_ids:
            # 表可能是非事务引擎（如 MyISAM）：rollback 撤销不了已插入的记录，需要显式删除
            await crud.delete_kb_documents_by_ids(db, row_ids)
            await db.commit()
    except Exception:
        logger.exception("撤销上传记录失败，doc_ids=%s", row_ids)
    for path in paths:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass
```

- **慢且可能失败的外部调用交给 `BackgroundTasks`**：响应发出后再执行 `_index_documents`，把已经切好的片段直接传过去，不必重新解析文件。请求的数据库事务只包住同步段；后台任务另开会话，入库期间占用的连接数不超过 `INDEX_CONCURRENCY`（2）。请求立即返回，也不受代理超时影响；
- **后台任务用独立会话 + 条件回写**。请求结束时 `get_db` 的会话已经关闭，任务里用 `AsyncSessionLocal()` 新开一个；`asyncio.Semaphore(2)` 限制同时进行的入库任务数。写完先清理旧版本，再按版本号回写：没更新到说明记录已被删除或被新的入库取代，清掉这次写的片段；失败时只清这次写的，旧版本不动（代码有删减）：

```python
async def _index_document(doc_id: int, version: int, chunks: Optional[List[Document]] = None) -> None:
    async with _index_semaphore:
        cancel = threading.Event()
        async with AsyncSessionLocal() as db:          # 独立会话
            doc = await crud.get_kb_document_by_id(db, doc_id)
            if doc is None:                            # 入库期间已被删除
                return
            try:
                if chunks is None:                     # 重新入库：从原文件重新提取
                    chunks = await anyio.to_thread.run_sync(load_chunks, ...)
                with anyio.fail_after(KB_INDEX_TIMEOUT):
                    await anyio.to_thread.run_sync(
                        partial(write_chunks, chunks, doc.id, version, cancel=cancel),
                        abandon_on_cancel=True)
            except Exception as exc:
                cancel.set()                           # 通知线程停止，它退出前会自己清理
                await _quietly(delete_version_chunks, doc.id, version)
                await crud.finish_ingest(db, doc.id, version, error=...)
                await db.commit()
                return
            await _quietly(delete_stale_chunks, doc.id, chunk_ids(doc.id, version, len(chunks)))
            updated = await crud.finish_ingest(db, doc.id, version, chunk_count=len(chunks))
            await db.commit()
        if not updated:                                # 记录已不在，清掉这次写的片段
            await _quietly(delete_version_chunks, doc.id, version)
```

- **批量入库逐个兜底**：`_index_documents` 逐个调用 `_index_document`，每个都包在 `try/except` 里——回写状态时数据库出错只影响这一份，后面的资料照常入库；
- **触发重新入库用条件更新**：接口先 `get_kb_document_by_id` 做 404 和分类权限检查，再用 `begin_reingest` 抢"入库中"的名额（见 CRUD 层），抢不到返回 400；
- **重新入库不先删旧片段**：接口只把记录标记为"入库中"并立即返回，后台写的是新版本，写完再清理旧版本。入库期间和重新入库失败后，旧片段都仍可检索；
- **删除可以在入库过程中进行**：先删向量、再删记录、最后删文件；后台任务结束时发现记录不在了会自己收尾；
- **启动续跑**：`main.py` 的 `lifespan` 调用 `recover_interrupted_documents()`。开发时 `--reload` 存盘即重启、发版也会重启，正在进行的入库任务随进程消失。入库是幂等的，所以启动时直接重新排队（换一个新版本号）；只有自动重试超过 `KB_MAX_AUTO_RESUME_ATTEMPTS`（默认 3）次的才标记为"入库中断，请重新入库"，上限是为了防止某份资料每次启动都把进程打崩。恢复失败只记日志，不影响服务启动；
- **问答（`routers/kbAsk.py`）**：限流（同一 IP 每分钟 20 次，复用 `utils/rate_limit.py`）→ 校验问题（非空、不超过 500 字、分类合法且有该分类的读权限、已配置模型密钥）→ 从 DB 取启用资料构造 `doc_signals` → `search_docs` 检索 → 检索本身出错时如实返回 500，不让模型在没有资料的情况下凭空作答 → 没有片段则直接回复"资料库中暂未检索到与问题相关的内容，请先上传相关资料。"（不调模型）→ 有片段则把每段连同出处、上传时间、管理员设定的优先级拼进提示词 → `ChatOpenAI.ainvoke`（`temperature=0.3`，客户端同样进程内复用）。提示词要求模型"按优先级高 > 上传时间晚"裁决冲突，无法裁决时如实并列分歧并标注出处、不擅自调和；`sources` 按片段出现顺序去重后返回。`/api/kb/ask/stream` 复用同一套检索与提示词，用 `ChatOpenAI.astream` 逐 token 推 SSE，前端 `pages/knowledgeBase` 按 `delta` 追加渲染；
- **入库后冲突检测（best-effort）**：`_index_document` 在 `finish_ingest` + commit 成功后调用 `_check_conflicts_after_ingest`（独立会话、限时 `KB_CONFLICT_CHECK_TIMEOUT`、异常只记日志），由 `services/kb_conflict_service.py` 做高相似片段配对（`KB_CONFLICT_SIMILARITY` 默认 0.8，去重后最多 `KB_CONFLICT_MAX_PAIRS` 默认 20 对）并调 `temperature=0` 的模型判定 JSON，确认冲突的写入 `kb_conflicts`（软删除表，无外键）。受 `KB_CONFLICT_CHECK`（默认 1，未配 LLM 密钥自动跳过）控制，检测失败不影响入库与 `ingest_status`；管理员用 `GET /api/kb-conflicts` 查看、用 `POST /{id}/resolve` 或作废资料处理。

### 7. 前端思路（`frontend/src/pages/knowledgeBase/index.tsx`）

- **错误提示读 `message`**：后端错误信封是 `{code, message, data}`，没有 `detail` 字段；读 `detail` 的结果永远是 `undefined`，用户只能看到兜底文案；
- **状态列**：`ingest_status` 映射为 已入库 / 入库中 / 更新失败 / 失败 四个 `Tag`，后两种用 `Tooltip` 显示 `ingest_error`；入库中的资料禁用"重新入库"；
- **轮询由状态驱动**：只要表格里有"入库中"的资料，或还有上传 / 重新入库的结果没等到，就每 2 秒拉一次列表（页面切到后台时暂停）。所以上传请求一返回就解锁按钮，不用等后台入库跑完才能传下一批；刷新页面后"入库中"的行也会自己刷新。`notifyFinished` 把等到的结果统一提示：成功、失败（带原因）、等了超过 12 分钟仍在入库中；
- 三个细节：轮询走不触发 loading、不重置分页的 `refreshRows`，删除资料后也停留在当前页；用 `categoryRef` 记录用户当前所在的分类，列表结果只在与它一致时才写进表格——否则用户切到另一个分类后，会被旧分类的轮询结果刷掉；组件卸载后停止轮询、不再弹提示。切换分类时会清掉上一个分类的问答结果。

### 8. 与其他模块的关系

- **Chroma**：与陪玩师检索共用同一个服务（`:8002`），但用独立集合 `KB_COLLECTION`（`kb_docs`），互不影响。两者共用 `.env` 的 `EMBEDDING_*` 配置，`rag_service.py` 里另有一份功能相同的 Embedding 客户端代码（`_embeddings()`），尚未合并；
- **AI 助手（`services/rag_service.py`）**：项目里有两条 RAG 链路。陪玩师资料由脚本离线向量化，经 MCP 工具供 agent 调用；资料库由管理员上传、后台自动入库，供 `/api/kb/ask` 直接检索；
- **user / RBAC**：权限码在 `utils/permissions.py`——`kb:read`（游戏资料的列表、预览、问答）、`kb:read:companion`（陪玩师资料）、`kb:manage`（上传、重新入库、删除，另需所操作分类的读权限）。新增权限码后要重新执行 `scripts/init_rbac.py`（它会重置四个预设角色的权限绑定），或在角色管理里手动勾选；在这之前只有已授权的角色能打开资料库；
- **main.py**：`lifespan` 启动时调用本模块的恢复函数；
- **rebuild_kb_index 脚本**：读出所有"已入库"的资料记录，调用 `rebuild_collection`——先写入临时集合 `kb_docs_rebuild`，全部成功后删除原集合并把临时集合改名为 `kb_docs`；任一资料失败则删除临时集合、原集合保持不变。没有已入库资料时直接删除集合，把残留片段清掉。加 `--check` 只对账不重建：列出片段数与记录不符的资料、没有记录的孤儿片段、磁盘上的孤儿文件和丢失的原文件。

### 9. 请求全流程

**① 上传资料**

```
POST /api/documents（multipart：files + category）
→ require_permission("kb:manage") + 分类读权限
→ 同步段（逐个文件）：
    校验文件名 / 扩展名 / 重名 / 单批不超过 20 个
    → anyio.open_file 异步写盘（同时计算 SHA-256，按内容查重）
    → create_kb_document（flush 取 ID，ingesting=True，版本 1）
    → 线程池 load_chunks：提取文本 → 切分
    （任一步失败 → _discard_upload：回滚 + 按 ID 删除记录 + 删文件 → 400）
→ db.commit()（记录落库，状态=入库中）
→ 响应 200，记录为“入库中”
→ BackgroundTasks：_index_documents
    → _index_document（独立会话，Semaphore 限流，fail_after 限时）
    → 线程池 write_chunks：并发 Embedding + 写入新版本（失败则清理本次片段）
    → delete_stale_chunks：清理旧版本
    → finish_ingest：按版本号条件回写（ingested=True、chunk_count）
```

**② 资料问答**

```
POST /api/kb/ask
→ 限流（同一 IP 每分钟 20 次）→ get_current_user
→ router：问题非空 / 不超过 500 字 / 分类合法且有读权限 → 已配置 LLM_API_KEY → 从 DB 取启用资料构造 doc_signals
→ search_docs（线程池，限时 KB_SEARCH_TIMEOUT）：Embedding 问题 → Chroma 查询（按 category + 启用 doc_id 过滤，取 KB_TOP_K 个）→ 相似度阈值 → 按 rank_score = relevance + KB_PRIORITY_BONUS * priority 排序
   （检索本身出错 → 500，不让模型在没有资料时作答）
→ 无片段：直接返回固定文案“资料库中暂未检索到相关内容”，不调用模型
→ 有片段：_build_context（每段带出处、上传时间与优先级）→ ChatOpenAI.ainvoke（冲突裁决 / 如实并列分歧）
→ KbAskResponse(answer, sources) → success_response
```

### 10. 已知注意点

- **`kb_documents` 是 MyISAM，没有事务**：迁移没有指定引擎，沿用服务器默认。本模块不依赖事务——撤销靠显式删除，状态回写是单条 `UPDATE`，两种引擎下都正确。但项目里其他经 Alembic 建立的表（`booking`、`pay_order`、`article` 等）同样是 MyISAM，那些模块里如果有多步写入靠 `rollback()` 保证一致，需要单独检查。想让回滚真正生效可以把表转成 InnoDB：`ALTER TABLE kb_documents ENGINE = InnoDB;`；
- **`BackgroundTasks` 不是任务队列**：任务在发出响应的同一个进程里执行，没有持久化和重试，进程一重启就丢——所以才需要"启动续跑"。入库量变大（资料多、Embedding 慢）时，应换成独立的任务队列（如 Celery、ARQ）；
- **MySQL 与 Chroma 之间没有事务**：一致性靠"状态字段 + 条件回写 + 启动续跑"收敛。仍有极小的窗口（例如进程恰好在删除记录与后台任务清理之间崩溃）会留下没有记录的向量，用重建脚本清理；
- **相关性阈值需要按真实数据校准**：0.45 是经验起始值，不是实测结果。阈值过高会把相关的问题判成"未检索到"；设为 `0` 即关闭过滤；
- **`kb_docs` 建库早于这次改造，度量仍是 L2**：需要执行一次重建脚本才是 cosine，在那之前阈值不生效；
- **重建脚本执行期间要停主服务**（或确保没人访问资料库接口）：脚本会先删除原集合、再给临时集合改名。主服务若恰好在中间处理了一次请求，会自动新建一个空的 `kb_docs`，脚本就在最后一步改名失败；
- **多进程部署时启动续跑会打断别的进程**：别的进程正在入库的资料会被当作中断，由新启动的进程换一个版本重新入库。对方完成时发现版本已被取代，会清理自己写的片段，不会留下脏数据，但做了重复的工作。单进程（当前的 `--reload` 方式）没有这个问题；
- **旧资料没有 `content_hash` 和 `chunk_count`**：改造前上传的记录这两列是空的，不参与内容去重，`--check` 也无法比对它们的片段数；重新入库一次就会补上。旧片段用的是不带版本号的 ID，下次入库成功时会被当作旧版本清理；
- **`.env` 里留空等于没配**：资料库的环境变量按"空值回退默认值"读取，`CHROMA_PORT=` 这种空值不会再导致启动崩溃。可调项（切分、召回、超时、重试）都列在 `.env.example` 里；
- **HNSW 是近似检索**：向量彼此几乎完全相同（例如同一段文字重复几百遍）且占比很高时，索引的近邻图可能不连通，导致其他资料检索不到——测试中用重复文本复现过，真实资料的相似度一般到不了这个程度。入库正常却搜不到某份资料时可以先怀疑这一点，去掉或拆分重复内容过多的资料后重新入库；
- **扫描版 PDF 没有文字层**，只能提取到空内容并报"未能抽取到文本"；没有接 OCR；
- **预览与入库的文本一致，但与原始文件的排版不同**：DOCX 显示为带 `#` 和 Markdown 表格的文本，PDF 页与页之间空一行。

### 11. Python / FastAPI 学习知识点对照

**FastAPI 框架侧**

| 代码位置 | 写法 | 知识点 |
|---|---|---|
| `routers/document.py` `upload_documents` | `background_tasks: BackgroundTasks` + `add_task(fn, args)` | **后台任务**：响应发送完成后、在同一个请求周期里执行；适合"先回复用户、再慢慢收尾"；任务里的异常不影响已发出的响应 |
| 同上 | `files: List[UploadFile] = File(...)`、`category: str = Form("game")` | **文件上传参数**：`File` / `Form` 对应 `multipart/form-data`；`await upload.read(n)` 分块读取，大文件不会一次性进内存 |
| 同上 `_save_upload` | `async with await anyio.open_file(path, "xb")` | **异步文件 IO**：`async def` 里直接 `open().write()` 会卡住整个事件循环；`xb` = 文件已存在则报错，天然防覆盖 |
| `services/doc_rag_service.py` `search_docs` | `await anyio.to_thread.run_sync(fn, *args)` | **同步代码进线程池**：chromadb、各类 document loader 都只有同步接口 |
| `routers/kbAsk.py` `ask` | `body: KbAskRequest` | **请求体模型**：按 Pydantic 模型解析 JSON，类型不对自动 422 |
| `main.py` `lifespan` | 在 `yield` 之前调用恢复函数 | **启动钩子**：`yield` 之前的部分在服务启动时执行一次 |

**Python 语言侧**

| 代码位置 | 写法 | 知识点 |
|---|---|---|
| `get_embeddings` / `_get_chroma_client` | `if _x is None:` → `with lock:` → `if _x is None:` | **双重检查锁**：先无锁读（快），拿到锁后再读一次（安全），多线程下只创建一个实例 |
| `write_chunks` | `pool.submit(fn, *args)` → `future.result()` | **线程池与 Future**：`submit` 立刻返回 Future；`result()` 等待结果，线程里抛的异常会在这里重新抛出 |
| 同上 | `pool.shutdown(wait=True, cancel_futures=True)` | **优雅收尾**：等已开始的批结束，取消还在排队的批 |
| `routers/document.py` | `asyncio.Semaphore(2)` + `async with _index_semaphore` | **信号量限流**：同时进入临界区的协程数有上限，这里是限制同时进行的入库任务 |
| `routers/document.py` `_index_document` | `anyio.fail_after(秒数)` + `run_sync(..., abandon_on_cancel=True)` | **带超时地等待线程**：到点后不再等线程结束，先释放信号量、回写状态；`cancel` 事件负责让线程自己收尾 |
| `crud/kbDocument.py` `begin_reingest` / `finish_ingest` | `update(...).where(...)` + `result.rowcount` | **条件更新**：把前置条件写进 `WHERE`，用影响行数判断是否生效，相当于一次轻量的乐观锁 |
| `services/doc_rag_service.py` | `class DocumentError(ValueError)` + `except DocumentError: raise` | **自定义异常划定边界**：只放行"自己故意抛的、文案能给用户看"的错误。`UnicodeDecodeError` 也是 `ValueError` 的子类，直接 `except ValueError` 会把它误放行 |
| `_detect_encoding` | `data.decode("utf-8-sig")`、`charset_normalizer.from_bytes(data).best()` | **字节与字符串**：文件读出来是 bytes，先识别编码再传给 `TextLoader`；`utf-8-sig` 自动去掉 BOM |
| `_rerank_documents` | `httpx.post(..., "/rerank")` + `sorted(zip(candidates, relevance), reverse=True)` | **检索精排**：候选与分数 zip 后按分数重排；调用失败返回 None 由调用方回退 |
| `_split_markdown_sections` | `re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")`、`match(line).group(1)` | **正则分组**：括号捕获分组，`group(n)` 取第 n 组；`^…$` 锚定整行 |
| `models/kbDocument.py` | `@property def ingest_status(self)` | **计算属性**：派生状态不落库，读取时按已有字段计算 |
| `services/doc_rag_service.py` `document_path` | `(KB_DIR / rel_path).resolve()` + `path.is_relative_to(KB_DIR.resolve())` | **路径边界检查**：`resolve()` 展开 `..` 和符号链接之后再判断是否仍在目录内；直接判断字符串前缀会被 `../` 绕过 |
| `routers/kbAsk.py` `ask` | `list(dict.fromkeys(values))` | **保序去重**：`dict` 的键不重复且保留插入顺序，转回 list 就是去重后的原顺序（换成 `set` 会打乱顺序） |
| `routers/document.py` `_index_document` | `error[:500]` | **切片截断**：写入前限制长度，避免超过列宽 `VARCHAR(500)` 被数据库拒绝 |
| 同上 `_discard_upload` | `path.unlink(missing_ok=True)` | **删除文件**：`missing_ok=True` 表示文件本来就不存在也不报错，撤销逻辑不必先判断再删 |
| `services/doc_rag_service.py` `chunk_ids` | `[f"kb-doc-{doc_id}-v{version}-chunk-{i}" for i in range(n)]` | **列表推导式 + f-string**：按位置批量生成带版本号的确定性 ID |
| `routers/document.py` `_save_upload` | `hashlib.sha256()` + `digest.update(chunk)` | **流式哈希**：边写盘边算摘要，不用把文件再读一遍 |

**向量库（Chroma）概念**

| 概念 | 说明 |
|---|---|
| Collection | 一张"向量表"，有独立的索引和配置；本项目知识库用 `kb_docs`，陪玩师资料用 `CHROMA_COLLECTION` |
| 距离度量 | `cosine` / `l2` / `ip`。Chroma 默认 `l2`，只能在**创建时**通过 metadata 的 `hnsw:space` 指定，之后不能改——所以迁移度量要"写临时集合再替换" |
| metadata 过滤 | 写入时每个向量带一个 dict，查询时 `where={"category": "game"}` 先过滤再算相似度 |
| upsert | 相同 ID 再次写入即覆盖；ID 由调用方指定时，重复执行就是幂等 |
| HNSW | 近似最近邻索引：每个点只保留少量近邻连边，查询沿图走。速度快，但结果是近似的 |

**建议读码顺序**

1. `models/kbDocument.py` + `schemas/kbDocument.py`——先看入库状态是怎么表达的；
2. `crud/kbDocument.py`——重点看 `begin_reingest` / `finish_ingest` 的条件更新；
3. `services/doc_rag_service.py`——顺着 `load_chunks` → `write_chunks` → `_search_docs_sync` 读一遍数据流；
4. `routers/document.py`——看上传的两段式和后台任务；
5. `routers/kbAsk.py` + 前端页面——把问答和轮询串起来。

