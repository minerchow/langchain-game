import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { Button, message, Spin } from "antd";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import { FRONT_PRIMARY } from "@/config/front";
import rootStore from "@/store";
import { createOrder, getOrderDetail, payOrder } from "@/api/order";
import type { OrderItem } from "@/types/order";

// 支付渠道：0模拟支付，1支付宝/2微信留图标与置灰位
const PAY_CHANNELS = [
  {
    key: 0,
    name: "模拟支付",
    desc: "演示环境虚拟支付，不产生真实扣款",
    enabled: true,
  },
  { key: 1, name: "支付宝", desc: "即将开通", enabled: false },
  { key: 2, name: "微信支付", desc: "即将开通", enabled: false },
];

const STATUS_TEXT: Record<number, string> = {
  0: "待支付",
  1: "已支付",
  2: "已关闭",
  3: "已退款",
};

const Pay = () => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const bookingId = Number(searchParams.get("booking_id") || 0);
  const orderIdFromQuery = Number(searchParams.get("order_id") || 0);

  const [order, setOrder] = useState<OrderItem | null>(null);
  const [loading, setLoading] = useState(true);
  const [channel, setChannel] = useState(0);
  const [paying, setPaying] = useState(false);
  // 防 StrictMode 双调用：建单请求只发一次，避免并发重复订单
  const loadCalledRef = useRef(false);

  const isLogin = rootStore.userStore.isLogin;

  useEffect(() => {
    if (!isLogin) {
      message.warning("请先登录后再支付");
      navigate("/login");
    }
  }, [isLogin, navigate]);

  // 收银台数据加载：优先 order_id 直接查单；否则用 booking_id 幂等建单（已有未关闭单时后端返回旧单）
  const loadOrder = useCallback(async () => {
    if (loadCalledRef.current) return;
    loadCalledRef.current = true;
    setLoading(true);
    try {
      let res;
      if (orderIdFromQuery) {
        res = await getOrderDetail(orderIdFromQuery);
      } else if (bookingId) {
        res = await createOrder({ booking_id: bookingId });
      } else {
        message.error("缺少订单信息");
        navigate("/findCompanion");
        return;
      }
      if (res.code === 200 && res.data) {
        setOrder(res.data);
      } else {
        message.error(res.message || "获取订单失败");
      }
    } catch (error: any) {
      message.error(error?.response?.data?.message || "获取订单失败");
    } finally {
      setLoading(false);
    }
  }, [bookingId, orderIdFromQuery, navigate]);

  useEffect(() => {
    loadOrder();
  }, [loadOrder]);

  const handlePay = async () => {
    if (!order) return;
    setPaying(true);
    try {
      const res = await payOrder(order.order_id, { pay_channel: channel });
      if (res.code === 200 && res.data) {
        setOrder(res.data);
        message.success("支付成功");
      } else {
        message.error(res.message || "支付失败");
      }
    } catch (error: any) {
      message.error(error?.response?.data?.message || "支付失败，请稍后重试");
    } finally {
      setPaying(false);
    }
  };

  const paid = order?.status === 1;

  return (
    <div
      style={{ display: "flex", flexDirection: "column", minHeight: "100vh" }}
    >
      <Header />
      <div style={{ flex: 1, background: "#f6f7f9", padding: "40px 16px" }}>
        <div style={{ maxWidth: 640, margin: "0 auto" }}>
          <Spin spinning={loading}>
            {order && (
              <div
                style={{ background: "#fff", borderRadius: 12, padding: 32 }}
              >
                {/* 顶部结果态 */}
                <div style={{ textAlign: "center", marginBottom: 24 }}>
                  <div
                    style={{
                      width: 64,
                      height: 64,
                      borderRadius: "50%",
                      margin: "0 auto 12px",
                      background: paid ? "#e6f7ef" : "#fff7e6",
                      color: paid ? "#52c41a" : "#faad14",
                      fontSize: 32,
                      lineHeight: "64px",
                    }}
                  >
                    {paid ? "✓" : "⏳"}
                  </div>
                  <div style={{ fontSize: 20, fontWeight: 600 }}>
                    {paid ? "支付成功" : "收银台"}
                  </div>
                  {!paid && (
                    <div style={{ color: "#9aa1ab", marginTop: 4 }}>
                      请在规定时间内完成支付，超时订单可手动关闭
                    </div>
                  )}
                </div>

                {/* 订单信息 */}
                <div
                  style={{
                    background: "#fafafa",
                    borderRadius: 8,
                    padding: "16px 20px",
                    marginBottom: 24,
                    lineHeight: 2,
                  }}
                >
                  <div
                    style={{ display: "flex", justifyContent: "space-between" }}
                  >
                    <span style={{ color: "#6b7280" }}>订单号</span>
                    <span>{order.order_no}</span>
                  </div>
                  <div
                    style={{ display: "flex", justifyContent: "space-between" }}
                  >
                    <span style={{ color: "#6b7280" }}>关联预约</span>
                    <span>{order.booking_no || `#${order.booking_id}`}</span>
                  </div>
                  <div
                    style={{ display: "flex", justifyContent: "space-between" }}
                  >
                    <span style={{ color: "#6b7280" }}>订单状态</span>
                    <span>{STATUS_TEXT[order.status] ?? order.status}</span>
                  </div>
                  {order.pay_time && (
                    <div
                      style={{
                        display: "flex",
                        justifyContent: "space-between",
                      }}
                    >
                      <span style={{ color: "#6b7280" }}>支付时间</span>
                      <span>
                        {order.pay_time.replace("T", " ").slice(0, 19)}
                      </span>
                    </div>
                  )}
                  <div
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      borderTop: "1px dashed #e5e7eb",
                      marginTop: 8,
                      paddingTop: 8,
                    }}
                  >
                    <span style={{ color: "#6b7280" }}>应付金额</span>
                    <span
                      style={{
                        color: FRONT_PRIMARY,
                        fontSize: 24,
                        fontWeight: 700,
                      }}
                    >
                      ¥{order.amount}
                    </span>
                  </div>
                </div>

                {/* 支付方式选择：仅待支付时展示 */}
                {!paid && (
                  <div style={{ marginBottom: 24 }}>
                    <div style={{ fontWeight: 600, marginBottom: 8 }}>
                      支付方式
                    </div>
                    {PAY_CHANNELS.map((c) => (
                      <div
                        key={c.key}
                        onClick={() => c.enabled && setChannel(c.key)}
                        style={{
                          display: "flex",
                          justifyContent: "space-between",
                          alignItems: "center",
                          border: `1px solid ${channel === c.key ? FRONT_PRIMARY : "#e5e7eb"}`,
                          borderRadius: 8,
                          padding: "12px 16px",
                          marginBottom: 8,
                          cursor: c.enabled ? "pointer" : "not-allowed",
                          opacity: c.enabled ? 1 : 0.5,
                        }}
                      >
                        <div>
                          <div style={{ fontWeight: 500 }}>{c.name}</div>
                          <div style={{ fontSize: 12, color: "#9aa1ab" }}>
                            {c.desc}
                          </div>
                        </div>
                        <div
                          style={{
                            width: 18,
                            height: 18,
                            borderRadius: "50%",
                            border: `2px solid ${channel === c.key ? FRONT_PRIMARY : "#d1d5db"}`,
                            background:
                              channel === c.key ? FRONT_PRIMARY : "#fff",
                          }}
                        />
                      </div>
                    ))}
                  </div>
                )}

                {/* 操作区 */}
                <div style={{ display: "flex", gap: 12 }}>
                  {paid ? (
                    <>
                      <Button
                        type="primary"
                        block
                        onClick={() => navigate("/myOrders")}
                      >
                        查看我的订单
                      </Button>
                      <Button block onClick={() => navigate("/findCompanion")}>
                        返回首页
                      </Button>
                    </>
                  ) : (
                    <>
                      <Button
                        type="primary"
                        block
                        loading={paying}
                        disabled={order.status !== 0}
                        onClick={handlePay}
                      >
                        立即支付 ¥{order.amount}
                      </Button>
                      <Button block onClick={() => navigate("/indexPage")}>
                        稍后支付
                      </Button>
                    </>
                  )}
                </div>
              </div>
            )}
          </Spin>
        </div>
      </div>
      <Footer />
    </div>
  );
};

export default Pay;
