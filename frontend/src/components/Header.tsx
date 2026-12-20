import { useEffect, useState } from "react";
import { Dropdown, Form, Input, Modal, Button, message } from "antd";
import { useLocation, useNavigate } from "react-router-dom";
import { FRONT_PRIMARY } from "@/config/front";
import { CaretDownIcon, GamepadIcon, UserIcon } from "@/components/FrontIcons";
import { checkLogin, setTokens } from "@/utils/auth";
import { getUserInfo, login } from "@/api/user";
import type { UserInfo, LoginParams } from "@/types/user";

// 前台顶部导航：按设计稿实现白底样式；除“消息/帮助中心”外其余栏目均已接页面，
// 菜单数据先写死，等对应页面就绪后补跳转路径
type NavItem = {
  key: string;
  label: string;
  path: string;
  // 二级页（如陪玩详情）不单独占栏目，用 activePaths 归到所属栏目上
  activePaths?: string[];
};

const NAV_ITEMS: NavItem[] = [
  { key: "home", label: "首页", path: "/indexPage" },
  {
    key: "find",
    label: "找陪玩",
    path: "/findCompanion",
    activePaths: ["/findCompanion", "/companionDetail"],
  },
  { key: "zone", label: "游戏专区", path: "/gameList" },
  { key: "ai", label: "ai助手", path: "/aiAssistant" },
  { key: "msg", label: "消息", path: "" },
  { key: "help", label: "帮助中心", path: "" },
];

const USER_MENU_ITEMS = [
  { key: "profile", label: "个人中心" },
  { key: "orders", label: "我的订单" },
  { type: "divider" as const },
  { key: "logout", label: "退出登录" },
];

export default function Header() {
  const navigate = useNavigate();
  const location = useLocation();
  const [user, setUser] = useState<UserInfo | null>(null);
  const [loginOpen, setLoginOpen] = useState(false);
  const [loginLoading, setLoginLoading] = useState(false);
  const [form] = Form.useForm<LoginParams>();

  // 登录态校验：checkLogin 通过则拉取姓名/头像，否则展示登录按钮
  useEffect(() => {
    let cancelled = false;
    (async () => {
      if (!(await checkLogin())) {
        if (!cancelled) setUser(null);
        return;
      }
      try {
        const res = await getUserInfo();
        if (!cancelled && res?.code === 200) {
          setUser(res.data);
        }
      } catch {
        if (!cancelled) setUser(null);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  // 按当前路由高亮导航项，未匹配到路径时默认高亮“首页”
  const activeKey =
    NAV_ITEMS.find((item) =>
      (item.activePaths ?? [item.path]).includes(location.pathname)
    )?.key ?? "home";

  const handleNav = (path: string) => {
    // 暂无路径的栏目先不跳转，等页面实现后补齐
    if (path) {
      navigate(path);
    }
  };

  const handleUserMenu = ({ key }: { key: string }) => {
    // 退出登录暂时只做跳转演示，登录态清理待接入后端
    if (key === "logout") {
      navigate("/login");
    } else if (key === "orders") {
      navigate("/myOrders");
    }
  };

  // 弹窗内用户名密码登录，成功后写入 token 并更新头部用户信息
  const handleLoginFinish = async (values: LoginParams) => {
    setLoginLoading(true);
    try {
      const res = await login(values);
      if (res.code === 200 && res.data) {
        setTokens(res.data.token);
        setUser(res.data.user);
        setLoginOpen(false);
        form.resetFields();
        message.success(res.message || "登录成功");
      } else {
        message.error(res.message || "登录失败");
      }
    } catch (error: any) {
      message.error(error?.response?.data?.message || "登录失败，请稍后重试");
    } finally {
      setLoginLoading(false);
    }
  };

  const openLoginModal = () => {
    form.resetFields();
    setLoginOpen(true);
  };

  return (
    <header
      style={{
        position: "sticky",
        top: 0,
        zIndex: 20,
        background: "#fff",
        borderBottom: "1px solid #f0f1f3",
      }}
    >
      <div
        style={{
          maxWidth: 1200,
          margin: "0 auto",
          padding: "0 20px",
          height: 64,
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
        }}
      >
        {/* 站点标识：点击回首页 */}
        <div
          onClick={() => handleNav("/indexPage")}
          style={{
            display: "flex",
            alignItems: "center",
            gap: 10,
            cursor: "pointer",
          }}
        >
          <span
            style={{
              width: 34,
              height: 34,
              borderRadius: 10,
              background: `linear-gradient(135deg, #ff8a2b, ${FRONT_PRIMARY})`,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
            }}
          >
            <GamepadIcon size={22} />
          </span>
          <span
            style={{
              fontSize: 20,
              fontWeight: 700,
              color: FRONT_PRIMARY,
              letterSpacing: 1,
            }}
          >
            一起开黑吧
          </span>
        </div>

        {/* 主导航 */}
        <nav style={{ display: "flex", alignItems: "center", gap: 40 }}>
          {NAV_ITEMS.map((item) => {
            const active = item.key === activeKey;
            return (
              <span
                key={item.key}
                className={
                  active ? "front-nav-item front-nav-active" : "front-nav-item"
                }
                onClick={() => handleNav(item.path)}
                style={{
                  position: "relative",
                  height: 64,
                  display: "inline-flex",
                  alignItems: "center",
                  fontSize: 16,
                  cursor: "pointer",
                }}
              >
                {item.label}
                {active ? (
                  <i
                    style={{
                      position: "absolute",
                      left: "50%",
                      transform: "translateX(-50%)",
                      bottom: 6,
                      width: 24,
                      height: 3,
                      borderRadius: 2,
                      background: FRONT_PRIMARY,
                    }}
                  />
                ) : null}
              </span>
            );
          })}
        </nav>

        {/* 用户信息：已登录展示姓名/头像，未登录展示登录按钮 */}
        {user ? (
          <Dropdown
            menu={{ items: USER_MENU_ITEMS, onClick: handleUserMenu }}
            trigger={["click"]}
          >
            <div
              style={{
                display: "flex",
                alignItems: "center",
                gap: 8,
                cursor: "pointer",
              }}
            >
              {user.avatar ? (
                <img
                  src={user.avatar}
                  alt={user.nickname || user.username}
                  style={{
                    width: 32,
                    height: 32,
                    borderRadius: "50%",
                    objectFit: "cover",
                  }}
                />
              ) : (
                <span
                  style={{
                    width: 32,
                    height: 32,
                    borderRadius: "50%",
                    background: "linear-gradient(135deg, #4cd08d, #2fae6e)",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                  }}
                >
                  <UserIcon size={20} />
                </span>
              )}
              <span style={{ fontSize: 15, color: "#3d4350" }}>
                {user.nickname || user.username}
              </span>
              <CaretDownIcon size={14} style={{ color: "#9aa1ab" }} />
            </div>
          </Dropdown>
        ) : (
          <span
            onClick={openLoginModal}
            style={{
              fontSize: 15,
              color: "#fff",
              background: `linear-gradient(135deg, #ff8a2b, ${FRONT_PRIMARY})`,
              padding: "6px 20px",
              borderRadius: 17,
              cursor: "pointer",
            }}
          >
            登录
          </span>
        )}
      </div>

      {/* 登录弹窗：用户名密码登录，成功后头部直接更新为用户信息 */}
      <Modal
        title="登录"
        open={loginOpen}
        onCancel={() => setLoginOpen(false)}
        footer={null}
        destroyOnHidden
        width={360}
      >
        <Form<LoginParams>
          form={form}
          name="headerLogin"
          onFinish={handleLoginFinish}
          size="large"
          style={{ marginTop: 16 }}
        >
          <Form.Item
            name="username"
            rules={[
              { required: true, message: "请输入用户名" },
              { max: 50, message: "用户名不能超过50个字符" },
            ]}
          >
            <Input placeholder="用户名" autoComplete="username" />
          </Form.Item>
          <Form.Item
            name="password"
            rules={[
              { required: true, message: "请输入密码" },
              { min: 6, message: "密码至少6位" },
            ]}
          >
            <Input.Password
              placeholder="密码"
              autoComplete="current-password"
            />
          </Form.Item>
          <Form.Item style={{ marginBottom: 0 }}>
            <Button
              type="primary"
              htmlType="submit"
              block
              loading={loginLoading}
            >
              登录
            </Button>
          </Form.Item>
        </Form>
      </Modal>
    </header>
  );
}
