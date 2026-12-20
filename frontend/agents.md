# AGENTS.md

FastAPI 后端配套的前端，**同一仓库两套 UI**：后台管理（`/` 下 `Index` 侧边栏外壳，子路由全在 `home/*`）与前台 C 端（与 `/` 平级的顶层独立页，无外壳）。

## 技术栈

- **构建**: Rsbuild（Rspack 内核）+ React 18.3 + TypeScript 5.7（strict）；已启用 `pluginEslint` + `pluginTypeCheck` → **构建期就会跑 eslint 和 tsc**，不是只有 `npm run lint` 才检
- **UI**: Ant Design 5 + Sass（`@rsbuild/plugin-sass`）
- **状态管理**: MobX 6（`makeAutoObservable`）+ `mobx-react` Provider
- **路由**: react-router-dom 6.28，全部页面 `lazy()`
- **请求**: axios 封装（`src/utils/http.ts`）
- **流式对话**: `@ai-sdk/react` + `ai`（`pages/aiAssistant.tsx` 用 `DefaultChatTransport` 打 `/api/ai/chat`）
- **React Compiler**: `rsbuild.config.js` 的 `tools.babel.plugins` 接入
- 包管理：pnpm 与 npm 的 lock 文件并存

## 常用命令

```bash
npm run dev          # 开发服务器（CROSS_ENV=dev），/api 代理到 http://127.0.0.1:8000
npm run build:test   # 测试环境构建（CROSS_ENV=test）；build:uat 内容与它完全相同
npm run build:prod   # 生产构建（CROSS_ENV=production，removeConsole 生效）
npm run type-check   # tsc --noEmit
npm run lint         # eslint --ext .ts,.tsx src
npm run check        # type-check + lint + build:test，提交前跑这个
npm run format       # prettier --write .
```

没有单元测试框架：`npm test` 只是 `check` 的别名，别去写 jest/vitest 用例。

## 目录结构

```
src/
├── index.tsx        # 入口：ReactDOM.createRoot + StrictMode
├── App.tsx          # Provider(rootStore) + BrowserRouter + useRoutes
├── routes.tsx       # 路由表（全 lazy），后台外壳 `/` 与前台顶层页并列
├── pages/
│   ├── Index.tsx    # 后台 Layout：Sider 菜单（读 MenuStore）+ Content，按 nav 白名单准入
│   ├── users/ menus/ roles/ permissions/ order/ booking/ companion/ banner/ gameCategory/ serviceItem/ home/   # 后台管理页
│   ├── indexPage.tsx gameArea.tsx findCompanion.tsx compaionDetail.tsx myOrders/ pay/ aiAssistant.tsx knowledgeBase/   # 前台 C 端
│   └── Login.tsx Register.tsx about.tsx contract.tsx count.tsx
├── components/      # NoPermission.tsx（后台兜底）、count/；Header.tsx Footer.tsx FrontIcons.tsx（前台外壳）
├── api/             # 接口层：按模块组织，只调 utils/http 的 get/post/put
├── store/           # MobX：RootStore 聚合 countStore/userStore/menuStore，单例导出（store/index.ts）
├── types/           # TS 类型：base.ts 定义 ApiResponse/分页等通用响应结构
├── utils/           # http.ts（axios 封装）、auth.ts（token 管理）、cookie.ts
└── config/          # common.ts（baseUrl）、front.ts（前台主题色）、routePaths.ts、permissionGroup.ts
```

## 核心架构约定

### 请求层（src/utils/http.ts）

- 统一 axios 实例，`baseURL` 由 `config/common.ts` 的 `baseUrl()` 决定；dev/test 环境返回空串走 dev 代理。
- 响应拦截器直接返回 `response.data`，因此 API 层拿到的就是后端 JSON 体（`ApiResponse<T>`：`{ code, message, data }`）。后端 `utils/response.py` 发的字段是 **`message`**；`types/base.ts` 里的 `msg?` 是冗余声明，新代码读 `message`。
- **Token 机制**：access/refresh token 存 cookie（`utils/auth.ts`，`REFRESH_THRESHOLD_SECONDS = 5*60`）；JWT payload 解析 `exp`，请求前 accessToken 距过期 < 5 分钟自动用 refreshToken 刷新，并发请求共享同一次刷新（`refreshPromise` 单飞）。401 时置 `__isRetry` 用新 token 重试一次。
- **不要"修好"踢登录逻辑**：只有 cookie 里缺 refreshToken 才 `redirectToLogin()`（logout + 跳 `/login`）；刷新失败（网络/5xx/业务码非 200）只 reject。`http.ts` 里另外两处强跳是**刻意注释掉的**，避免误踢用户。
- 免登录接口在 api 层传 `config: { noToken: true }`（请求拦截器会在发出前删掉该字段）。
- 新增接口：在 `src/api/` 按模块添加函数，入参/返回类型放 `src/types/`，不要直接 import axios。

### 状态管理（src/store/）

- `RootStore` 聚合各子 store，`App.tsx` 用 `mobx-react` 的 `Provider` 注入；组件用 `@inject`/`observer` 或 `useStore()` hook 访问。
- 登录用户信息持久化在 `sessionStorage`，token 在 cookie（见 auth.ts）。

### 路由与权限

- 路由集中在 `src/routes.tsx`，均需 `lazy()`。
- 左侧菜单由后端驱动：`store/menu.ts` 的 `MenuStore` 拉 `GET /api/menus/nav`（按当前用户权限裁剪过的树），`pages/Index.tsx` 渲染它。页面准入是**路径精确匹配白名单**（不做前缀匹配：nav 是裁剪过的树，「子节点被裁光的父节点」看起来像叶子，前缀匹配会放大权限），不在白名单的路由渲染 `NoPermission`。
- 菜单行在「菜单管理」页（`/home/system/menu`）维护，`icon` 字段暂未接前端。新增受控页面需两步：`routes.tsx` 加路由 + 菜单管理页加一行（路径下拉的候选由 `config/routePaths.ts` 遍历 `routes.tsx` 导出算出，是唯一真源，不要再建常量表）。

### 前台 C 端（`src/pages/` 顶层页）

- 路由是**与 `/` 平级的独立顶层项**（`/indexPage`、`/gameList`、`/findCompanion`、`/companionDetail`、`/pay`、`/myOrders`、`/aiAssistant`），不在 `Index` 的 children 里 → **不受菜单白名单管控**。新增前台页只在 `routes.tsx` 加一条顶层路由，**不要去「菜单管理」加行**（`routePaths.ts` 只收集有 children 的那棵树，顶层页不进候选）。
- 路由 path 与文件名不一一对应：`/gameList` → `gameArea.tsx`；`/companionDetail` → **`compaionDetail.tsx`（文件名拼错，少个 n；grep `companionDetail` 搜不到实现）**。
- 外壳是 `components/Header.tsx` + `Footer.tsx` + `FrontIcons.tsx`，样式在 `indexPage.scss` / `aiAssistant.scss`。主题色 `config/front.ts` 的 `FRONT_PRIMARY` / `FRONT_PRIMARY_HOVER` 与 `indexPage.scss` 里的 hover 色值**必须手工同步**（无构建期校验）。
- 接口前缀：前台/公开走 `/api/front/*`、`/api/banners/public`；管理端走 `/api/<资源>` 与 `/api/<资源>/manage`。未登录即可访问的接口在 api 层传 `noToken: true`（`indexPage.tsx`、`gameArea.tsx` 有现成用法）。
- `aiAssistant.tsx` 走 `@ai-sdk/react` 的 `DefaultChatTransport` 直连 `/api/ai/chat`，**不经过 `utils/http.ts`**（没有 token 拦截器和 `response.data` 解包），别用 axios 那套去改它。

### 路径别名

- `@` → `src/`（tsconfig paths + rsbuild alias），新代码统一用 `@/xxx` 导入。

## 代码风格

- Prettier 格式化 + ESLint（react-hooks、typescript-eslint），提交时 lint-staged 自动处理。
- 组件函数式写法；业务注释多为中文。
- 环境区分靠 `process.env.CROSS_ENV`（rsbuild `source.define` 注入），不要引入 `.env` 方案。

## 注意事项

- `config/common.ts` 与 `api/kpi-report.ts` 中存在占位 URL（`xxx`），属未完成配置，改动时保持空串/占位逻辑由用户确认。
- 后端为 FastAPI（默认 8000 端口），接口前缀 `/api`；登录相关接口：`/api/users/login|register|refresh|info`。
