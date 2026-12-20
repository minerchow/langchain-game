export interface ServiceItemItem {
  service_id: number;
  service_name: string;
  image: string | null;
  description: string | null;
  status: number;
  service_sort: number;
  created_at: string;
  updated_at: string;
}

export interface ServiceItemQuery {
  service_name?: string | null;
  status?: number | null;
}

export interface ServiceItemPayload {
  service_name: string;
  image: string | null;
  description: string | null;
  status: number;
  service_sort: number;
}
