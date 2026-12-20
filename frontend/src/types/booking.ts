// 预约单：状态(0待确认 1已确认 2已完成 3已取消 4已拒绝)
export interface BookingCreatePayload {
  companion_id: number;
  service_id: number;
  hours: number;
  booking_date: string; // YYYY-MM-DD
  start_time: string; // HH:mm
  remark?: string;
}

export interface BookingItem {
  booking_id: number;
  booking_no: string;
  user_id: number;
  user_name?: string | null;
  companion_id: number;
  companion_name?: string | null;
  service_id: number;
  service_name: string;
  price: number;
  hours: number;
  total_amount: number;
  booking_date: string;
  start_time: string;
  status: number;
  cancel_reason?: string | null;
  remark?: string | null;
  created_at: string;
  updated_at: string;
}

// 被占时段：end_time 收尾可为 "24:00"
export interface BookedSlotItem {
  booking_id: number;
  booking_date: string;
  start_time: string;
  end_time: string;
  hours: number;
}

export interface BookedSlotsData {
  companion_id: number;
  start_date: string;
  days: number;
  items: BookedSlotItem[];
}

// 管理/接单列表筛选参数（null 表示不过滤）
export interface BookingManageQuery {
  status?: number | null;
  user_id?: number | null;
  companion_id?: number | null;
  booking_no?: string | null;
  start_date?: string | null;
  end_date?: string | null;
}
