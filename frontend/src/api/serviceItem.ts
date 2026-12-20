import { ApiResponse } from "@/types/user";
import type { PageData, PageParams } from "@/types/page";
import type {
  ServiceItemItem,
  ServiceItemPayload,
  ServiceItemQuery,
} from "@/types/serviceItem";
import { del, get, post } from "@/utils/http";

export const getServiceItemList = (
  params: PageParams & ServiceItemQuery
): Promise<ApiResponse<PageData<ServiceItemItem>>> =>
  get({ url: "/api/serviceItems", params });

export const getServiceItemDetail = (
  serviceId: number
): Promise<ApiResponse<ServiceItemItem>> =>
  get({ url: `/api/serviceItems/${serviceId}` });

export const createServiceItem = (
  data: ServiceItemPayload
): Promise<ApiResponse<ServiceItemItem>> =>
  post({ url: "/api/serviceItems", data });

export const updateServiceItem = (
  serviceId: number,
  data: ServiceItemPayload
): Promise<ApiResponse<ServiceItemItem>> =>
  post({ url: `/api/serviceItems/${serviceId}`, data });

export const deleteServiceItem = (
  serviceId: number
): Promise<ApiResponse<{ service_id: number }>> =>
  del({ url: `/api/serviceItems/${serviceId}` });
