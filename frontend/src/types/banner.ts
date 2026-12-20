export interface BannerItem {
  banner_id: number;
  title: string;
  subtitle: string | null;
  tag: string | null;
  image: string | null;
  bg_color: string | null;
  fg_color: string | null;
  link_text: string | null;
  link_url: string | null;
  status: number;
  banner_sort: number;
  created_at: string;
  updated_at: string;
}

export interface BannerQuery {
  title?: string | null;
  status?: number | null;
}

export interface BannerPayload {
  title: string;
  subtitle: string | null;
  tag: string | null;
  image: string | null;
  bg_color: string | null;
  fg_color: string | null;
  link_text: string | null;
  link_url: string | null;
  status: number;
  banner_sort: number;
}
