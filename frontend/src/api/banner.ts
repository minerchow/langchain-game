import { ApiResponse } from "@/types/user";
import type { PageData, PageParams } from "@/types/page";
import type { BannerItem, BannerPayload, BannerQuery } from "@/types/banner";
import { del, get, post } from "@/utils/http";

export const getBannerList = (
  params: PageParams & BannerQuery
): Promise<ApiResponse<PageData<BannerItem>>> =>
  get({ url: "/api/banners", params });

export const getBannerDetail = (
  bannerId: number
): Promise<ApiResponse<BannerItem>> => get({ url: `/api/banners/${bannerId}` });

export const createBanner = (
  data: BannerPayload
): Promise<ApiResponse<BannerItem>> => post({ url: "/api/banners", data });

export const updateBanner = (
  bannerId: number,
  data: BannerPayload
): Promise<ApiResponse<BannerItem>> =>
  post({ url: `/api/banners/${bannerId}`, data });

export const deleteBanner = (
  bannerId: number
): Promise<ApiResponse<{ banner_id: number }>> =>
  del({ url: `/api/banners/${bannerId}` });

// C 端首页轮播：免登录接口，noToken 跳过 Authorization 头（见 utils/http.ts 请求拦截器）
export const getPublicBanners = (): Promise<ApiResponse<BannerItem[]>> =>
  get({ url: "/api/banners/public", config: { noToken: true } });
