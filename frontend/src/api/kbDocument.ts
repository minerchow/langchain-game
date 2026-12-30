import { baseUrl } from "@/config/common";
import { getAccessToken } from "@/utils/auth";
import { ContentType, del, get, post } from "@/utils/http";

// 资料分类：game 游戏资料 / companion 陪玩师资料
export type KbCategory = "game" | "companion";

// 入库状态：indexing 后台入库中 / ready 已入库 / stale 已入库但最近一次重新入库失败 / failed 入库失败
export type KbIngestStatus = "indexing" | "ready" | "stale" | "failed";

// 单次上传的文件数上限，与后端 services/doc_rag_service.py 的 MAX_FILES_PER_BATCH 一致
export const MAX_FILES_PER_BATCH = 20;

export interface KbDocumentItem {
  id: number;
  original_name: string;
  size: number;
  ext: string;
  category: KbCategory;
  ingested: boolean;
  ingest_status: KbIngestStatus;
  ingest_error: string | null; // 最近一次入库失败的原因，没有失败的入库时为空
  chunk_count?: number | null; // 最近一次成功入库写入的片段数
  created_at?: string;
}

export interface KbDocumentPreview {
  id: number;
  original_name: string;
  ext: string;
  text: string; // 抽取出的纯文本；超过上限时只有开头部分
  char_count: number;
  truncated: boolean; // text 是否因过长被截断
}

export interface KbAskResult {
  answer: string;
  sources: string[];
}

// 按分类获取资料列表；category 为空时返回有权限查看的全部分类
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

// 资料问答流式版：SSE 依次推送 sources / delta / done / error
export const askKbStream = async (
  question: string,
  category: KbCategory,
  handlers: {
    onSources: (sources: string[]) => void;
    onDelta: (text: string) => void;
  }
): Promise<void> => {
  const token = getAccessToken();
  const response = await fetch(`${baseUrl()}/api/kb/ask/stream`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify({ question, category }),
  });
  if (!response.ok || !response.body) {
    const body = await response.json().catch(() => null);
    throw new Error(body?.message || "问答失败");
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  const handleEvent = (raw: string) => {
    const line = raw.split("\n").find((l) => l.startsWith("data: "));
    if (!line) return;
    const event = JSON.parse(line.slice(6));
    if (event.type === "sources") handlers.onSources(event.sources);
    else if (event.type === "delta") handlers.onDelta(event.text);
    else if (event.type === "error")
      throw new Error(event.message || "问答失败");
  };

  let done = false;
  while (!done) {
    const result = await reader.read();
    done = Boolean(result.done);
    if (done) break;
    buffer += decoder.decode(result.value, { stream: true });
    const events = buffer.split("\n\n");
    buffer = events.pop() || "";
    for (const raw of events) handleEvent(raw);
  }
  if (buffer.trim()) handleEvent(buffer);
};
