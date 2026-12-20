import { ApiResponse } from "@/types/user";
import type { PageData, PageParams } from "@/types/page";
import type { OrderItem, OrderManageQuery } from "@/types/order";
import { get, put, post } from "@/utils/http";

// 从预约创建订单（幂等：已有未关闭订单时后端直接返回旧单）
export const createOrder = (data: {
  booking_id: number;
}): Promise<ApiResponse<OrderItem>> => post({ url: "/api/orders", data });

// 模拟支付（pay_channel: 0模拟支付 预留1支付宝 2微信）
export const payOrder = (
  orderId: number,
  data: { pay_channel: number }
): Promise<ApiResponse<OrderItem>> =>
  post({ url: `/api/orders/${orderId}/pay`, data });

// 订单详情（收银台进入时先查状态，已支付直接展示成功态）
export const getOrderDetail = (
  orderId: number
): Promise<ApiResponse<OrderItem>> => get({ url: `/api/orders/${orderId}` });

// 我的订单列表
export const getMyOrders = (
  params: PageParams & { status?: number | null }
): Promise<ApiResponse<PageData<OrderItem>>> =>
  get({ url: "/api/orders", params });

// 管理端订单列表（order:manage 权限）
export const getOrderManageList = (
  params: PageParams & OrderManageQuery
): Promise<ApiResponse<PageData<OrderItem>>> =>
  get({ url: "/api/orders/manage", params });

// 管理端统计
export const getOrderStats = (): Promise<
  ApiResponse<{
    total_paid_amount: number;
    today_paid_amount: number;
    total_paid_orders: number;
    pending_orders: number;
  }>
> => get({ url: "/api/orders/stats" });

// 关闭订单（仅待支付可关）
export const closeOrder = (
  orderId: number,
  data: { close_reason: string }
): Promise<ApiResponse<OrderItem>> =>
  put({ url: `/api/orders/${orderId}/close`, data });
