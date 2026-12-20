import { ApiResponse } from "@/types/user";
import type { PageData, PageParams } from "@/types/page";
import type {
  BookedSlotsData,
  BookingCreatePayload,
  BookingItem,
  BookingManageQuery,
} from "@/types/booking";
import { get, post, put } from "@/utils/http";

// 下单预约：需登录
export const createBooking = (
  data: BookingCreatePayload
): Promise<ApiResponse<BookingItem>> => post({ url: "/api/bookings", data });

// C 端被占时段：免登录，一次拉多天供时间表渲染
export const getBookedSlots = (
  companionId: number,
  params: { date: string; days?: number }
): Promise<ApiResponse<BookedSlotsData>> =>
  get({
    url: `/api/front/companions/${companionId}/booked-slots`,
    params,
    config: { noToken: true },
  });

// 管理/接单列表：admin 见全部，陪玩见自己收到的单
export const getBookingManageList = (
  params: PageParams & BookingManageQuery
): Promise<ApiResponse<PageData<BookingItem>>> =>
  get({ url: "/api/bookings/manage", params });

// 状态流转：确认(1)/完成(2)/拒绝(4)
export const updateBookingStatus = (
  bookingId: number,
  data: { status: number; cancel_reason?: string }
): Promise<ApiResponse<BookingItem>> =>
  put({ url: `/api/bookings/${bookingId}/status`, data });

// 代取消
export const cancelBooking = (
  bookingId: number,
  data: { cancel_reason?: string }
): Promise<ApiResponse<BookingItem>> =>
  put({ url: `/api/bookings/${bookingId}/cancel`, data });
