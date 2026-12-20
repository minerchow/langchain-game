import { ApiResponse } from "@/types/user";
import type { PageData, PageParams } from "@/types/page";
import type {
  FrontGameItem,
  GameCategoryItem,
  GameCategoryPayload,
  GameCategoryQuery,
} from "@/types/gameCategory";
import { del, get, post } from "@/utils/http";

// C 端游戏专区：免登录聚合接口（游戏 + 陪玩师数 + 最低价）
export const getFrontGames = (): Promise<ApiResponse<FrontGameItem[]>> =>
  get({ url: "/api/front/games", config: { noToken: true } });

export const getGameCategoryList = (
  params: PageParams & GameCategoryQuery
): Promise<ApiResponse<PageData<GameCategoryItem>>> =>
  get({ url: "/api/gameCategories", params });

export const getGameCategoryDetail = (
  gameId: number
): Promise<ApiResponse<GameCategoryItem>> =>
  get({ url: `/api/gameCategories/${gameId}` });

export const createGameCategory = (
  data: GameCategoryPayload
): Promise<ApiResponse<GameCategoryItem>> =>
  post({ url: "/api/gameCategories", data });

export const updateGameCategory = (
  gameId: number,
  data: GameCategoryPayload
): Promise<ApiResponse<GameCategoryItem>> =>
  post({ url: `/api/gameCategories/${gameId}`, data });

export const deleteGameCategory = (
  gameId: number
): Promise<ApiResponse<{ game_id: number }>> =>
  del({ url: `/api/gameCategories/${gameId}` });
