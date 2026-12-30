import { memo, useCallback, useEffect, useRef, useState } from "react";
import { useChat } from "@ai-sdk/react";
import { DefaultChatTransport } from "ai";
import type { UIMessage } from "ai";
import { Button, Input, Popconfirm, Typography, message } from "antd";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import { getAccessToken } from "@/utils/auth";
import {
  ChatConversationItem,
  clearConversations,
  createConversation,
  deleteConversation,
  getConversationMessages,
  getConversations,
} from "@/api/chat";
import "./aiAssistant.scss";

const { Text } = Typography;

// 工具名 → 中文展示名
const TOOL_LABELS: Record<string, string> = {
  get_companion_games: "查询陪玩师游戏",
  search_companions: "检索陪玩师列表",
  get_companion_detail: "查询陪玩师详情",
  search_companion_docs: "语义检索陪玩师资料",
};

interface ToolUIPart {
  type: string;
  state?: string;
  toolName?: string;
}

/** 单条消息：memo 隔离，流式更新时只有正在生成的那条会重渲染 */
const MessageItem = memo(function MessageItem({
  message,
}: {
  message: UIMessage;
}) {
  const meta = message.metadata as { status?: string } | undefined;

  return (
    <div
      className={`ai-assistant__bubble ai-assistant__bubble--${message.role}`}
    >
      <div className="ai-assistant__role">
        {message.role === "user" ? "我" : "AI 助手"}
      </div>
      {/* message-metadata：后端透传的处理状态（如"正在加载陪玩师查询工具"） */}
      {message.role === "assistant" && meta?.status && (
        <div className="ai-assistant__meta">{meta.status}</div>
      )}
      <div className="ai-assistant__content">
        {message.parts?.map((part, i) => {
          if (part.type === "text") {
            // 空白保留，流式输出与换行都能正常展示
            return <span key={i}>{part.text}</span>;
          }
          // 工具调用：tool-<name> 形式的 part，展示"查询中 → 完成"状态卡
          if (part.type.startsWith("tool-")) {
            const tool = part as ToolUIPart;
            const toolName = tool.toolName ?? part.type.slice(5);
            const done = tool.state === "output-available";
            return (
              <div
                key={i}
                className={`ai-assistant__tool${done ? " ai-assistant__tool--done" : ""}`}
              >
                <span className="ai-assistant__tool-icon">
                  {done ? "🔎" : "🔍"}
                </span>
                {TOOL_LABELS[toolName] ?? toolName}
                <span className="ai-assistant__tool-state">
                  {done ? "完成" : "查询中…"}
                </span>
              </div>
            );
          }
          return null;
        })}
      </div>
    </div>
  );
});

const AiAssistant = () => {
  const [conversations, setConversations] = useState<ChatConversationItem[]>(
    []
  );
  const [currentId, setCurrentId] = useState<number | null>(null);
  const [input, setInput] = useState("");
  const [loadingList, setLoadingList] = useState(false);
  const conversationIdRef = useRef<number | null>(null);
  const messagesRef = useRef<HTMLDivElement>(null);
  const bottomRef = useRef<HTMLDivElement>(null);
  // 用户是否停留在底部：贴底时新内容自动滚动，上翻查看历史时不打扰
  const pinnedRef = useRef(true);

  const { messages, sendMessage, setMessages, status, error } = useChat({
    // 后端流式接口（data stream protocol），经 rsbuild 代理转发；
    // headers 用函数形式，每次请求读取最新的 accessToken；
    // prepareSendMessagesRequest 每次发送时携带当前会话 id（新会话为 null）
    transport: new DefaultChatTransport({
      api: "/api/ai/chat",
      headers: (): Record<string, string> => {
        const token = getAccessToken();
        return token ? { Authorization: `Bearer ${token}` } : {};
      },
      prepareSendMessagesRequest: ({ messages: msgs }) => ({
        body: {
          messages: msgs.map((m) => ({ role: m.role, parts: m.parts })),
          conversation_id: conversationIdRef.current,
        },
      }),
    }),
  });

  const isLoading = status === "submitted" || status === "streaming";

  // 会话列表：仅拉一次，之后在轮次结束/删除/清空时刷新
  const loadConversations = useCallback(async () => {
    setLoadingList(true);
    try {
      const res = await getConversations();
      setConversations(res.data?.items ?? []);
    } catch {
      // 未登录或网络失败时静默，不影响聊天本身
    } finally {
      setLoadingList(false);
    }
  }, []);

  useEffect(() => {
    loadConversations();
  }, [loadConversations]);

  // 一轮流式结束后刷新列表（标题、最近活动时间会变化）
  useEffect(() => {
    if (status === "ready" || status === "error") {
      loadConversations();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [status]);

  const handleScroll = useCallback(() => {
    const el = messagesRef.current;
    if (!el) return;
    pinnedRef.current = el.scrollHeight - el.scrollTop - el.clientHeight < 40;
  }, []);

  // 只在消息数组变化时触发一次，且仅在贴底状态滚动
  useEffect(() => {
    if (pinnedRef.current) {
      bottomRef.current?.scrollIntoView();
    }
  }, [messages]);

  // 切换会话：拉取历史消息并回填到 useChat
  const handleSelectConversation = async (id: number) => {
    if (isLoading || id === conversationIdRef.current) return;
    try {
      const res = await getConversationMessages(id);
      const history: UIMessage[] = (res.data?.items ?? []).map((m) => ({
        id: `db-${m.id}`,
        role: m.role,
        parts: [{ type: "text" as const, text: m.content ?? "" }],
      }));
      setMessages(history);
      conversationIdRef.current = id;
      setCurrentId(id);
      pinnedRef.current = true;
    } catch {
      message.error("加载会话记录失败");
    }
  };

  // 新建会话：清空当前消息区，下一轮发送时再落库创建
  const handleNewConversation = () => {
    if (isLoading) return;
    conversationIdRef.current = null;
    setCurrentId(null);
    setMessages([]);
    setInput("");
  };

  // 删除单个会话；删除的是当前会话时切回新建状态
  const handleDeleteConversation = async (id: number) => {
    try {
      await deleteConversation(id);
      if (conversationIdRef.current === id) {
        conversationIdRef.current = null;
        setCurrentId(null);
        setMessages([]);
      }
      await loadConversations();
    } catch {
      message.error("删除会话失败");
    }
  };

  // 清空全部会话记录
  const handleClearConversations = async () => {
    try {
      await clearConversations();
      conversationIdRef.current = null;
      setCurrentId(null);
      setMessages([]);
      await loadConversations();
      message.success("会话记录已清空");
    } catch {
      message.error("清空会话记录失败");
    }
  };

  const handleSend = async () => {
    const text = input.trim();
    if (!text || isLoading) return;
    setInput("");
    pinnedRef.current = true;
    try {
      // 首条消息时先创建会话，标题取首句前 20 字
      if (conversationIdRef.current === null) {
        const res = await createConversation(text.slice(0, 20));
        conversationIdRef.current = res.data.id;
        setCurrentId(res.data.id);
        await loadConversations();
      }
      sendMessage({ text });
    } catch {
      message.error("会话创建失败，请重试");
    }
  };

  const renderConversations = () => (
    <div className="ai-assistant__list">
      {conversations.map((c) => (
        <div
          key={c.id}
          className={`ai-assistant__list-item${c.id === currentId ? " ai-assistant__list-item--active" : ""}`}
          onClick={() => handleSelectConversation(c.id)}
        >
          <span className="ai-assistant__list-title">{c.title}</span>
          <Popconfirm
            title="删除该会话？"
            onConfirm={(e) => {
              e?.stopPropagation();
              handleDeleteConversation(c.id);
            }}
            onCancel={(e) => e?.stopPropagation()}
          >
            <Button
              type="text"
              size="small"
              className="ai-assistant__list-delete"
              onClick={(e) => e.stopPropagation()}
            >
              ✕
            </Button>
          </Popconfirm>
        </div>
      ))}
      {conversations.length === 0 && !loadingList && (
        <div className="ai-assistant__list-empty">暂无历史会话</div>
      )}
    </div>
  );

  return (
    <div className="ai-assistant">
      <Header />
      <main className="ai-assistant__main">
        <aside className="ai-assistant__sidebar">
          <Button type="primary" block onClick={handleNewConversation}>
            新建会话
          </Button>
          {renderConversations()}
          <Popconfirm
            title="确定清空全部会话记录？"
            onConfirm={handleClearConversations}
            okText="清空"
            cancelText="取消"
          >
            <Button danger block disabled={conversations.length === 0}>
              清空会话记录
            </Button>
          </Popconfirm>
        </aside>

        <div className="ai-assistant__panel">
          <div className="ai-assistant__header">
            <h2>AI 助手</h2>
            <Text type="secondary">有什么可以帮你？</Text>
          </div>

          <div
            className="ai-assistant__messages"
            ref={messagesRef}
            onScroll={handleScroll}
          >
            {messages.length === 0 && (
              <div className="ai-assistant__empty">
                <Text type="secondary">
                  你好，我是 AI 助手，请输入问题开始对话～
                </Text>
              </div>
            )}
            {messages.map((message) => (
              <MessageItem key={message.id} message={message} />
            ))}
            {status === "submitted" && (
              <div className="ai-assistant__bubble ai-assistant__bubble--assistant">
                <div className="ai-assistant__role">AI 助手</div>
                <div className="ai-assistant__content ai-assistant__content--loading">
                  正在思考…
                </div>
              </div>
            )}
            {error && (
              <div className="ai-assistant__error">
                <Text type="danger">请求出错：{error.message}</Text>
              </div>
            )}
            <div ref={bottomRef} />
          </div>

          <div className="ai-assistant__input">
            <Input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onPressEnter={() => handleSend()}
              placeholder="输入你的问题，Enter 发送"
              disabled={isLoading}
            />
            <Button
              type="primary"
              onClick={() => handleSend()}
              loading={isLoading}
            >
              发送
            </Button>
          </div>
        </div>
      </main>
      <Footer />
    </div>
  );
};

export default AiAssistant;
