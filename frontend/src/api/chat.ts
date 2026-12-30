import { del, get, post } from "@/utils/http";

export interface ChatConversationItem {
  id: number;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface ChatMessageItem {
  id: number;
  conversation_id: number;
  role: "user" | "assistant";
  content: string | null;
  created_at: string;
}

// 我的会话列表（最近会话在前）
export const getConversations = (page = 1, page_size = 100) =>
  get({
    url: "/api/chat/conversations",
    params: { page, page_size },
  }) as Promise<{
    code: number;
    message: string;
    data: { items: ChatConversationItem[]; total: number };
  }>;

export const createConversation = (title: string) =>
  post({
    url: "/api/chat/conversations",
    data: { title },
  }) as Promise<{ code: number; message: string; data: ChatConversationItem }>;

export const getConversationMessages = (conversationId: number) =>
  get({
    url: `/api/chat/conversations/${conversationId}/messages`,
  }) as Promise<{
    code: number;
    message: string;
    data: { items: ChatMessageItem[]; total: number };
  }>;

export const deleteConversation = (conversationId: number) =>
  del({
    url: `/api/chat/conversations/${conversationId}`,
  }) as Promise<{ code: number; message: string; data: unknown }>;

export const clearConversations = () =>
  del({
    url: "/api/chat/conversations",
  }) as Promise<{ code: number; message: string; data: unknown }>;
