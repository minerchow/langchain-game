import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Button, Empty, message, Spin, Tag } from "antd";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import { getMyOrders } from "@/api/order";
import type { OrderItem } from "@/types/order";

// 后端 status：0待支付 1已支付 2已关闭 3已退款
const STATUS_TAG: Record<number, { color: string; text: string }> = {
  0: { color: "processing", text: "待支付" },
  1: { color: "success", text: "已支付" },
  2: { color: "default", text: "已关闭" },
  3: { color: "error", text: "已退款" },
};

const MyOrders = () => {
  const navigate = useNavigate();
  const [data, setData] = useState<OrderItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);

  const fetchList = useCallback(async () => {
    setLoading(true);
    try {
      const res = await getMyOrders({ page, page_size: 10 });
      if (res.code === 200 && res.data) {
        setData(res.data.items);
        setTotal(res.data.total);
      } else {
        message.error(res.message || "获取订单列表失败");
      }
    } catch (error: any) {
      message.error(error?.response?.data?.message || "获取订单列表失败");
    } finally {
      setLoading(false);
    }
  }, [page]);

  useEffect(() => {
    fetchList();
  }, [fetchList]);

  const totalPages = Math.ceil(total / 10);

  return (
    <div
      style={{ display: "flex", flexDirection: "column", minHeight: "100vh" }}
    >
      <Header />
      <div style={{ flex: 1, background: "#f6f7f9", padding: "40px 16px" }}>
        <div style={{ maxWidth: 800, margin: "0 auto" }}>
          <div
            style={{
              marginBottom: 16,
              display: "flex",
              justifyContent: "space-between",
              alignItems: "baseline",
            }}
          >
            <span style={{ fontSize: 22, fontWeight: 700 }}>我的订单</span>
            <span style={{ color: "#9aa1ab", fontSize: 13 }}>
              共 {total} 笔
            </span>
          </div>
          <Spin spinning={loading}>
            {data.length === 0 && !loading ? (
              <div
                style={{ background: "#fff", borderRadius: 12, padding: 48 }}
              >
                <Empty description="暂无订单，快去预约陪玩吧">
                  <Button
                    type="primary"
                    onClick={() => navigate("/findCompanion")}
                  >
                    去预约
                  </Button>
                </Empty>
              </div>
            ) : (
              <div
                style={{ display: "flex", flexDirection: "column", gap: 12 }}
              >
                {data.map((order) => {
                  const tag = STATUS_TAG[order.status] || {
                    color: "default",
                    text: String(order.status),
                  };
                  return (
                    <div
                      key={order.order_id}
                      style={{
                        background: "#fff",
                        borderRadius: 12,
                        padding: "16px 20px",
                        display: "flex",
                        justifyContent: "space-between",
                        alignItems: "center",
                        gap: 12,
                      }}
                    >
                      <div style={{ flex: 1, minWidth: 0 }}>
                        <div
                          style={{
                            display: "flex",
                            alignItems: "center",
                            gap: 8,
                          }}
                        >
                          <span style={{ fontWeight: 600 }}>
                            {order.amount} 元
                          </span>
                          <Tag color={tag.color}>{tag.text}</Tag>
                        </div>
                        <div
                          style={{
                            color: "#6b7280",
                            fontSize: 13,
                            marginTop: 4,
                          }}
                        >
                          订单号 {order.order_no}
                        </div>
                        <div
                          style={{
                            color: "#9aa1ab",
                            fontSize: 12,
                            marginTop: 2,
                          }}
                        >
                          预约单 {order.booking_no || `#${order.booking_id}`} ·
                          创建于{" "}
                          {order.created_at.replace("T", " ").slice(0, 19)}
                          {order.pay_time
                            ? ` · 支付于 ${order.pay_time.replace("T", " ").slice(0, 19)}`
                            : ""}
                        </div>
                      </div>
                      {order.status === 0 && (
                        <Button
                          type="primary"
                          onClick={() =>
                            navigate(`/pay?order_id=${order.order_id}`)
                          }
                        >
                          去支付
                        </Button>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </Spin>
          {totalPages > 1 && (
            <div style={{ textAlign: "center", marginTop: 16 }}>
              <Button
                disabled={page <= 1}
                onClick={() => setPage((p) => p - 1)}
                style={{ marginRight: 8 }}
              >
                上一页
              </Button>
              <span style={{ color: "#6b7280" }}>
                {page} / {totalPages}
              </span>
              <Button
                disabled={page >= totalPages}
                onClick={() => setPage((p) => p + 1)}
                style={{ marginLeft: 8 }}
              >
                下一页
              </Button>
            </div>
          )}
        </div>
      </div>
      <Footer />
    </div>
  );
};

export default MyOrders;
