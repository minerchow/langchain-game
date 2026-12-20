import { useEffect, useState } from "react";
import Footer from "@/components/Footer";
import Header from "@/components/Header";
import { FireIcon, GamepadIcon } from "@/components/FrontIcons";
import { getFrontGames } from "@/api/gameCategory";
import type { FrontGameItem } from "@/types/gameCategory";
import { FRONT_PRIMARY } from "@/config/front";

// 游戏图标暂用 emoji + 渐变色占位，按序号轮换，与首页热门游戏保持同一套占位风格
type GameCardData = {
  id: number;
  name: string;
  emoji: string;
  bg: string;
  heat: number;
  players: number;
  tags: string[];
  desc: string;
  price: number;
};

const EMOJI_POOL = [
  "👑",
  "⚔️",
  "🗡️",
  "💥",
  "🎖️",
  "🎯",
  "🌸",
  "🪂",
  "🥚",
  "🐱",
  "⛏️",
  "🕯️",
];

const BG_POOL = [
  "linear-gradient(135deg, #3a3d4a, #17181f)",
  "linear-gradient(135deg, #1d5c5c, #0e3232)",
  "linear-gradient(135deg, #6b2433, #2a0d15)",
  "linear-gradient(135deg, #2b5cc4, #12275e)",
  "linear-gradient(135deg, #24473a, #0f241c)",
  "linear-gradient(135deg, #ff6a5e, #d92f2f)",
  "linear-gradient(135deg, #9fd4f7, #6fb3e8)",
  "linear-gradient(135deg, #4a6b3a, #24381c)",
  "linear-gradient(135deg, #ffd98a, #ff9ec7)",
  "linear-gradient(135deg, #ffd76e, #ffab2e)",
  "linear-gradient(135deg, #3d4660, #1a2033)",
  "linear-gradient(135deg, #a7c8ec, #6f9fd4)",
];

const toCard = (game: FrontGameItem, index: number): GameCardData => ({
  id: game.game_id,
  name: game.game_name,
  emoji: EMOJI_POOL[index % EMOJI_POOL.length],
  bg: BG_POOL[index % BG_POOL.length],
  heat: 0, // 热度暂无数据来源，页面后续会删除该节点
  players: game.player_count,
  tags: game.tags ? game.tags.split(",") : [],
  desc: game.description ?? "",
  price: game.min_price,
});

const GameArea = () => {
  // 游戏列表来自免登录聚合接口（noToken）：游戏基本信息 + 陪玩师数 + 最低服务价
  const [games, setGames] = useState<GameCardData[]>([]);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const res = await getFrontGames();
        if (!cancelled && res.code === 200 && res.data) {
          setGames(res.data.map(toCard));
        }
      } catch {
        // 接口异常时保持空列表，展示占位空态
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <div
      style={{
        display: "flex",
        flexDirection: "column",
        minHeight: "100vh",
        background: "#f5f6f8",
        color: "#26282e",
      }}
    >
      <Header />
      <div
        style={{
          flex: 1,
          width: "100%",
          maxWidth: 1200,
          margin: "0 auto",
          padding: "24px 20px 0",
        }}
      >
        {/* 板块标题 */}
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <div
            style={{
              width: 38,
              height: 38,
              borderRadius: 10,
              background: "linear-gradient(135deg, #ff8a2b, #ff7d1d)",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
            }}
          >
            <GamepadIcon size={22} />
          </div>
          <div>
            <h2
              style={{
                margin: 0,
                fontSize: 20,
                fontWeight: 700,
                color: "#26282e",
                lineHeight: "24px",
              }}
            >
              游戏专区
            </h2>
            <p
              style={{
                margin: 0,
                fontSize: 12,
                color: "#9aa1ab",
                marginTop: 4,
              }}
            >
              覆盖主流手游 / 端游 / 主机与语音娱乐，点击进入对应游戏陪玩列表
            </p>
          </div>
        </div>

        {/* 游戏卡片：点击进入对应陪玩列表，页面实现后补充跳转 */}
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(3, 1fr)",
            gap: 16,
            marginTop: 16,
          }}
        >
          {games.map((game) => (
            <div
              key={game.id}
              className="front-hover-card"
              style={{
                background: "#fff",
                borderRadius: 14,
                padding: 16,
                display: "flex",
                flexDirection: "column",
                cursor: "pointer",
              }}
            >
              {/* 图标 + 热度/陪玩师数 */}
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "flex-start",
                }}
              >
                <div
                  style={{
                    width: 48,
                    height: 48,
                    borderRadius: 12,
                    background: game.bg,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    fontSize: 26,
                    flexShrink: 0,
                  }}
                >
                  {game.emoji}
                </div>
                <div style={{ textAlign: "right", fontSize: 12 }}>
                  <div
                    style={{
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "flex-end",
                      gap: 4,
                    }}
                  >
                    <FireIcon size={12} color="#ff4d4f" />
                    <span style={{ color: "#9aa1ab" }}>热度</span>
                    <span style={{ color: "#ff4d4f", fontWeight: 600 }}>
                      {game.heat}
                    </span>
                  </div>
                  <div style={{ color: "#9aa1ab", marginTop: 4 }}>
                    {game.players} 位陪玩师
                  </div>
                </div>
              </div>

              {/* 名称 + 标签 */}
              <div
                style={{
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "space-between",
                  gap: 8,
                  marginTop: 14,
                }}
              >
                <span
                  style={{
                    fontSize: 17,
                    fontWeight: 700,
                    color: "#26282e",
                    whiteSpace: "nowrap",
                    overflow: "hidden",
                    textOverflow: "ellipsis",
                  }}
                >
                  {game.name}
                </span>
                <div style={{ display: "flex", gap: 6, flexShrink: 0 }}>
                  {game.tags.map((tag) => (
                    <span
                      key={tag}
                      style={{
                        padding: "2px 8px",
                        borderRadius: 4,
                        fontSize: 12,
                        color: "#6b7280",
                        background: "#f2f3f5",
                        whiteSpace: "nowrap",
                      }}
                    >
                      {tag}
                    </span>
                  ))}
                </div>
              </div>

              {/* 简介 */}
              <div
                style={{
                  fontSize: 13,
                  color: "#8a9099",
                  marginTop: 8,
                  lineHeight: "20px",
                }}
              >
                {game.desc}
              </div>

              {/* 起步价：贴卡片底部，保证同一行卡片价格对齐 */}
              <div
                style={{
                  marginTop: "auto",
                  paddingTop: 14,
                  borderTop: "1px solid #f0f1f3",
                }}
              >
                <div
                  style={{
                    display: "flex",
                    alignItems: "baseline",
                    gap: 4,
                  }}
                >
                  <span style={{ fontSize: 13, color: "#9aa1ab" }}>低至</span>
                  <span
                    style={{
                      fontSize: 22,
                      fontWeight: 700,
                      color: FRONT_PRIMARY,
                      lineHeight: "26px",
                    }}
                  >
                    <span style={{ fontSize: 14 }}>¥</span>
                    {game.price}
                  </span>
                  <span style={{ fontSize: 12, color: "#9aa1ab" }}>/小时</span>
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>
      <Footer />
    </div>
  );
};

export default GameArea;
