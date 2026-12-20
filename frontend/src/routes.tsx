import { lazy } from "react";
import { Navigate } from "react-router-dom";
import type { RouteObject } from "react-router-dom";

// 使用React.lazy()懒加载所有组件
const Index = lazy(() => import("./pages/Index"));
const Login = lazy(() => import("./pages/Login"));
const Register = lazy(() => import("./pages/Register"));
const UserList = lazy(() => import("./pages/users/list"));
const UserAdd = lazy(() => import("./pages/users/add"));
const RoleList = lazy(() => import("./pages/roles/list"));
const PermissionList = lazy(() => import("./pages/permissions/list"));
const MenuList = lazy(() => import("./pages/menus/list"));
const GameCategoryList = lazy(() => import("./pages/gameCategory"));
const ServiceItemList = lazy(() => import("./pages/serviceItem"));
const CompanionList = lazy(() => import("./pages/companion"));
const BannerList = lazy(() => import("./pages/banner"));
const BookingList = lazy(() => import("./pages/booking"));
const OrderList = lazy(() => import("./pages/order"));
const NoPermission = lazy(() => import("./components/NoPermission"));
const Home = lazy(() => import("./pages/home"));
const Count = lazy(() => import("./pages/count"));
// 前台首页，独立于后台布局（/ 下嵌套的 Index），与 / 平级
const IndexPage = lazy(() => import("./pages/indexPage"));
// 前台游戏专区页面
const GameArea = lazy(() => import("./pages/gameArea"));
// 前台找陪玩页面
const FindCompanion = lazy(() => import("./pages/findCompanion"));
// 前台陪玩师详情页
const CompanionDetail = lazy(() => import("./pages/compaionDetail"));
const Pay = lazy(() => import("./pages/pay"));
const MyOrders = lazy(() => import("./pages/myOrders"));
// 前台 AI 助手（@ai-sdk/react 流式对话）
const AiAssistant = lazy(() => import("./pages/aiAssistant"));
// 资料库：游戏资料 / 陪玩师资料上传入库与 AI 问答
const KnowledgeBase = lazy(() => import("./pages/knowledgeBase"));
export const routes: RouteObject[] = [
  {
    path: "/",
    element: <Index />,
    children: [
      {
        path: "", // 根路径重定向到首页
        element: <Navigate to="/home" replace />,
      },
      {
        path: "home", // 对应/home路径
        element: <Home />,
      },
      // 用户列表路由
      {
        path: "home/user/list",
        element: <UserList />,
      },
      // 添加用户路由
      {
        path: "home/user/add",
        element: <UserAdd />,
      },
      // 角色管理路由
      {
        path: "home/system/role",
        element: <RoleList />,
      },
      // 权限管理路由
      {
        path: "home/system/permission",
        element: <PermissionList />,
      },
      // 菜单管理路由
      {
        path: "home/system/menu",
        element: <MenuList />,
      },
      // 游戏分类一级目录：纯分组菜单，不承载页面，仅给菜单管理提供虚拟路径；
      // 手动访问时重定向回首页，避免渲染出空白 Outlet
      {
        path: "home/game",
        element: <Navigate to="/home" replace />,
      },
      // 游戏分类路由
      {
        path: "home/system/gameCategory/list",
        element: <GameCategoryList />,
      },
      // 服务项目路由
      {
        path: "home/system/serviceItem/list",
        element: <ServiceItemList />,
      },
      // 陪玩师路由
      {
        path: "home/companion/list",
        element: <CompanionList />,
      },
      // 轮播图路由
      {
        path: "home/banner/list",
        element: <BannerList />,
      },
      // 预约管理路由
      {
        path: "home/booking/list",
        element: <BookingList />,
      },
      // 订单管理路由
      {
        path: "home/order/list",
        element: <OrderList />,
      },
      // 资料库路由：游戏资料 / 陪玩师资料上传入库与 AI 问答
      {
        path: "home/knowledge-base",
        element: <KnowledgeBase />,
      },
      // 添加通配符路由，处理未定义的路径
      {
        path: "*",
        element: <NoPermission />,
      },
    ],
  },
  {
    // 前台首页路由，与 / 平级（不带侧边栏外壳的独立页）
    path: "/indexPage",
    element: <IndexPage />,
  },
  {
    // 前台游戏专区路由
    path: "/gameList",
    element: <GameArea />,
  },
  {
    // 前台找陪玩路由
    path: "/findCompanion",
    element: <FindCompanion />,
  },
  {
    // 前台陪玩师详情路由
    path: "/companionDetail",
    element: <CompanionDetail />,
  },
  {
    // 前台收银台：?booking_id= 或 ?order_id=
    path: "/pay",
    element: <Pay />,
  },
  {
    // 前台我的订单
    path: "/myOrders",
    element: <MyOrders />,
  },
  {
    // 前台 AI 助手：@ai-sdk/react 流式对话
    path: "/aiAssistant",
    element: <AiAssistant />,
  },
  {
    path: "/count",
    element: <Count />,
  },
  {
    path: "/login",
    element: <Login />,
  },
  {
    path: "/register",
    element: <Register />,
  },
];
