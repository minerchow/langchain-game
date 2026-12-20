import { ContentType, del, get, post } from "@/utils/http";

// 资料分类：game 游戏资料 / companion 陪玩师资料
export type KbCategory = "game" | "companion";

// 入库状态：indexing 后台入库中 / ready 已入库 / failed 入库失败
export type KbIngestStatus = "indexing" | "ready" | "failed";

export interface KbDocumentItem {
  id: number;
  original_name: string;
  disk_name: string;
  rel_path: string;
  size: number;
  ext: string;
  category: KbCategory;
  ingested: boolean;
  ingest_status: KbIngestStatus;
  ingest_error: string | null; // 最近一次入库失败的原因，入库中或成功时为空
  created_at?: string;
}

export interface KbDocumentPreview {
  id: number;
  original_name: string;
  ext: string;
  text: string;
  char_count: number;
}

export interface KbAskResult {
  answer: string;
  sources: string[];
}

// 按分类获取资料列表；category 为空时返回全部分类
export const getKbDocuments = (category?: KbCategory) =>
  get({
    url: "/api/documents",
    params: category ? { category } : undefined,
    config: { timeout: 0 },
  }) as Promise<{ code: number; message: string; data: KbDocumentItem[] }>;

// 上传资料到指定分类入口；向量入库在后台进行，返回的记录为“入库中”状态
export const uploadKbDocuments = (files: File[], category: KbCategory) => {
  const formData = new FormData();
  for (const file of files) {
    formData.append("files", file);
  }
  formData.append("category", category);
  return post({
    url: "/api/documents",
    data: formData as unknown as Record<string, any>,
    contentType: ContentType.FORM_DATA,
    config: { timeout: 0 },
  }) as Promise<{ code: number; message: string; data: KbDocumentItem[] }>;
};

// 预览资料中抽取的纯文本
export const previewKbDocument = (id: number) =>
  get({
    url: `/api/documents/${id}/preview`,
  }) as Promise<{ code: number; message: string; data: KbDocumentPreview }>;

// 重新提取、分块并入库（后台执行，接口立即返回，记录变为“入库中”）
export const reingestKbDocument = (id: number) =>
  post({
    url: `/api/documents/${id}/reingest`,
    config: { timeout: 0 },
  }) as Promise<{ code: number; message: string; data: KbDocumentItem }>;

// 删除资料记录、向量片段和原文件
export const deleteKbDocument = (id: number) =>
  del({ url: `/api/documents/${id}` }) as Promise<{
    code: number;
    message: string;
    data: any;
  }>;

// 资料问答：在指定分类的上传资料中检索并回答
export const askKb = (question: string, category: KbCategory) =>
  post({
    url: "/api/kb/ask",
    data: { question, category },
    config: { timeout: 0 },
  }) as Promise<{ code: number; message: string; data: KbAskResult }>;
