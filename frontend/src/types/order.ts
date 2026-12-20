// 订单：状态(0待支付 1已支付 2已关闭 3已退款)
export interface OrderItem {
  order_id: number;
  order_no: string;
  booking_id: number;
  booking_no?: string | null;
  user_id: number;
  user_name?: string | null;
  amount: number;
  status: number;
  pay_time?: string | null;
  close_reason?: string | null;
  created_at: string;
  updated_at: string;
}

// 支付流水：状态(0支付中 1成功 2失败)
export interface PaymentItem {
  payment_id: number;
  payment_no: string;
  order_id: number;
  pay_channel: number;
  amount: number;
  status: number;
  callback_data?: string | null;
  paid_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface OrderStats {
  total_paid_amount: number;
  today_paid_amount: number;
  total_paid_orders: number;
  pending_orders: number;
}

// 管理端列表筛选参数（null 表示不过滤）
export interface OrderManageQuery {
  status?: number | null;
  user_id?: number | null;
  order_no?: string | null;
  start_date?: string | null;
  end_date?: string | null;
}
