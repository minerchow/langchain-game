import { Suspense } from "react";
import { Provider } from "mobx-react";
import { BrowserRouter, useRoutes } from "react-router-dom";
import { Spin } from "antd";
import { routes } from "./routes";
import rootStore from "./store";

const AppRoutes = () => {
  return useRoutes(routes);
};

// 根级 Suspense：/indexPage、/gameList、/login 等顶层 lazy 路由不在
// Index 布局的 Suspense 内，点击导航属于同步更新，无边界挂起会直接抛
// "A component suspended while responding to synchronous input"
const rootFallback = (
  <Spin size="large" style={{ display: "block", margin: "20vh auto" }} />
);

function App() {
  return (
    <Provider rootStore={rootStore}>
      <BrowserRouter>
        <Suspense fallback={rootFallback}>
          <AppRoutes />
        </Suspense>
      </BrowserRouter>
    </Provider>
  );
}

export default App;
