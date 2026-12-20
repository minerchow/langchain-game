export interface CompanionGameItem {
  game_id: number;
  game_rank: string | null;
  game_name: string | null;
}

export interface CompanionServiceItem {
  service_id: number;
  price: number;
  description: string | null;
  service_name: string | null;
}

export interface CompanionItem {
  companion_id: number;
  user_id: number | null;
  user_name: string | null;
  nick_name: string;
  gender: number;
  age: number | null;
  city: string | null;
  avatar: string | null;
  voice: string | null;
  price: number | null;
  intro: string | null;
  tags: string | null;
  certified: number;
  status: number;
  main_game_id: number | null;
  main_rank: string | null;
  main_game_name: string | null;
  created_at: string;
  updated_at: string;
  games: CompanionGameItem[];
  services: CompanionServiceItem[];
}

export interface CompanionGamePayload {
  game_id: number;
  game_rank: string | null;
}

export interface CompanionServicePayload {
  service_id: number;
  price: number | null;
  description: string | null;
}

export interface CompanionPayload {
  nick_name: string;
  user_id: number;
  gender: number;
  age: number | null;
  city: string | null;
  voice: string | null;
  price: number | null;
  certified: number;
  status: number;
  tags: string | null;
  intro: string | null;
  avatar: string | null;
  games: CompanionGamePayload[];
  services: CompanionServicePayload[];
}

export interface CompanionUpdatePayload {
  nick_name?: string;
  /** 关联账号不可变，编辑提交时不包含该字段 */
  gender?: number;
  age?: number | null;
  city?: string | null;
  voice?: string | null;
  price?: number | null;
  certified?: number;
  status?: number;
  tags?: string | null;
  intro?: string | null;
  avatar?: string | null;
  games?: CompanionGamePayload[];
  services?: CompanionServicePayload[];
}

export interface CompanionQuery {
  nick_name?: string | null;
  gender?: number | null;
  city?: string | null;
  game_id?: number | null;
  certified?: number | null;
  status?: number | null;
}

// C 端陪玩师列表项（/api/front/companions，免登录）
export interface FrontCompanionItem {
  companion_id: number;
  nick_name: string;
  gender: number;
  age: number | null;
  city: string | null;
  avatar: string | null;
  voice: string | null;
  price: number | null;
  tags: string | null;
  certified: number;
  main_rank: string | null;
  main_game_id: number | null;
  main_game_name: string | null;
}

// C 端陪玩师详情（/api/front/companion/{id}，免登录）
export interface FrontCompanionDetail {
  companion_id: number;
  nick_name: string;
  gender: number;
  age: number | null;
  city: string | null;
  avatar: string | null;
  voice: string | null;
  price: number | null;
  intro: string | null;
  tags: string | null;
  certified: number;
  main_game_id: number | null;
  main_rank: string | null;
  main_game_name: string | null;
  created_at: string;
  games: CompanionGameItem[];
  services: CompanionServiceItem[];
}

// C 端筛选区选项（/api/front/companion/filters，免登录）
export interface FrontFilterOption {
  id: number;
  name: string;
}

export interface FrontFilterData {
  games: FrontFilterOption[];
  services: FrontFilterOption[];
  ranks: string[];
}

// C 端列表筛选参数（对应后端 GET /api/front/companions query）
export interface FrontCompanionQuery {
  keyword?: string;
  game_id?: number;
  gender?: number;
  service_id?: number;
  rank_tier?: string;
  price_min?: number;
  price_max?: number;
  sort?: string;
}
