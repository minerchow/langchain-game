export interface GameCategoryItem {
  game_id: number;
  game_name: string;
  image: string | null;
  tags: string | null;
  description: string | null;
  status: number;
  game_sort: number;
  created_at: string;
  updated_at: string;
}

export interface GameCategoryQuery {
  game_name?: string | null;
  status?: number | null;
}

export interface GameCategoryPayload {
  game_name: string;
  image: string | null;
  tags: string | null;
  description: string | null;
  status: number;
  game_sort: number;
}

// C 端游戏专区列表项（/api/front/games，免登录聚合接口）
export interface FrontGameItem {
  game_id: number;
  game_name: string;
  image: string | null;
  tags: string | null;
  description: string | null;
  player_count: number;
  min_price: number;
}
