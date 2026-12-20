import { ApiResponse } from "@/types/user";
import type { PageData, PageParams } from "@/types/page";
import type {
  CompanionItem,
  CompanionPayload,
  CompanionQuery,
  CompanionUpdatePayload,
  FrontCompanionDetail,
  FrontCompanionItem,
  FrontCompanionQuery,
  FrontFilterData,
} from "@/types/companion";
import { del, get, post } from "@/utils/http";

export const getCompanionList = (
  params: PageParams & CompanionQuery
): Promise<ApiResponse<PageData<CompanionItem>>> =>
  get({ url: "/api/companions", params });

export const createCompanion = (
  data: CompanionPayload
): Promise<ApiResponse<CompanionItem>> =>
  post({ url: "/api/companions", data });

export const updateCompanion = (
  companionId: number,
  data: CompanionUpdatePayload
): Promise<ApiResponse<CompanionItem>> =>
  post({ url: `/api/companions/${companionId}`, data });

export const deleteCompanion = (
  companionId: number
): Promise<ApiResponse<{ companion_id: number }>> =>
  del({ url: `/api/companions/${companionId}` });

// C 端陪玩师列表：免登录，支持筛选/排序参数
export const getFrontCompanions = (
  params: PageParams & FrontCompanionQuery
): Promise<ApiResponse<PageData<FrontCompanionItem>>> =>
  get({ url: "/api/front/companions", params, config: { noToken: true } });

// C 端陪玩师详情：免登录，含擅长游戏/服务项目列表
export const getFrontCompanionDetail = (
  companionId: number
): Promise<ApiResponse<FrontCompanionDetail>> =>
  get({
    url: `/api/front/companion/${companionId}`,
    config: { noToken: true },
  });

// C 端陪玩师筛选区选项（游戏/服务/段位）：免登录
export const getFrontCompanionFilters = (): Promise<
  ApiResponse<FrontFilterData>
> => get({ url: "/api/front/companion/filters", config: { noToken: true } });
