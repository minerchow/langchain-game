import { useEffect, useState } from "react";
import type { ReactNode } from "react";
import { Carousel, Input } from "antd";
import { useNavigate } from "react-router-dom";
import Footer from "@/components/Footer";
import Header from "@/components/Header";
import {
  ChevronRightIcon,
  FireIcon,
  FemaleIcon,
  IconCoupon,
  IconFindPlayer,
  IconGameZone,
  IconHelp,
  IconOrder,
  MaleIcon,
  SearchIcon,
  StarIcon,
  VerifiedIcon,
} from "@/components/FrontIcons";
import { FRONT_PRIMARY } from "@/config/front";
import { getPublicBanners } from "@/api/banner";
import { resolveFileUrl } from "@/config/common";
import type { BannerItem } from "@/types/banner";
import "./indexPage.scss";

// ===== 以下均为前端写死的演示数据，对应模块接入后端时整体替换 =====

// 主视觉搜索框下方的热门标签
const HOT_TAGS = ["王者荣耀", "英雄联盟", "哩啤", "永劫无间", "上分", "原神"];

// 快捷入口：图标写死，跳转路径等页面实现后补充
const QUICK_NAVS: { key: string; label: string; icon: ReactNode }[] = [
  { key: "find", label: "找陪玩", icon: <IconFindPlayer size={34} /> },
  { key: "zone", label: "游戏专区", icon: <IconGameZone size={34} /> },
  { key: "coupon", label: "领券中心", icon: <IconCoupon size={34} /> },
  { key: "order", label: "我的订单", icon: <IconOrder size={34} /> },
  { key: "help", label: "帮助中心", icon: <IconHelp size={34} /> },
];

// 热门游戏：图片暂用 emoji + 渐变色占位
const HOT_GAMES: {
  id: number;
  name: string;
  count: number;
  price: number;
  emoji: string;
  bg: string;
}[] = [
  {
    id: 1,
    name: "金铲铲之战",
    count: 11,
    price: 15,
    emoji: "🐱",
    bg: "linear-gradient(135deg, #ffd76e, #ffab2e)",
  },
  {
    id: 2,
    name: "英雄联盟",
    count: 10,
    price: 15,
    emoji: "⚔️",
    bg: "linear-gradient(135deg, #2b4a6f, #16283f)",
  },
  {
    id: 3,
    name: "永劫无间",
    count: 9,
    price: 34,
    emoji: "🗡️",
    bg: "linear-gradient(135deg, #6b2433, #2a0d15)",
  },
  {
    id: 4,
    name: "原神",
    count: 9,
    price: 18,
    emoji: "🌸",
    bg: "linear-gradient(135deg, #9fd4f7, #6fb3e8)",
  },
  {
    id: 5,
    name: "无畏契约",
    count: 8,
    price: 41,
    emoji: "🎯",
    bg: "linear-gradient(135deg, #ff6a5e, #d92f2f)",
  },
  {
    id: 6,
    name: "蛋仔派对",
    count: 8,
    price: 12,
    emoji: "🥚",
    bg: "linear-gradient(135deg, #ffd98a, #ff9ec7)",
  },
];

// 精选陪玩：封面/头像暂用 emoji + 渐变色占位
type CompanionTag = { text: string; highlight?: boolean };
const FEATURED_COMPANIONS: {
  id: number;
  name: string;
  gender: "female" | "male";
  info: string;
  avatar: string;
  avatarBg: string;
  coverEmoji: string;
  coverBg: string;
  tags: CompanionTag[];
}[] = [
  {
    id: 1,
    name: "软软兔",
    gender: "female",
    info: "22岁 · 长沙 · 汐致甜音",
    avatar: "🐰",
    avatarBg: "#ffe3ec",
    coverEmoji: "👑",
    coverBg: "linear-gradient(135deg, #c39a3a, #7a5a1f)",
    tags: [{ text: "巅峰赛 1800 分", highlight: true }, { text: "王者荣耀" }],
  },
  {
    id: 2,
    name: "北城以北",
    gender: "male",
    info: "25岁 · 成都 · 倔着炮",
    avatar: "🐺",
    avatarBg: "#dbe7ff",
    coverEmoji: "⚔️",
    coverBg: "linear-gradient(135deg, #1d5c5c, #0e3232)",
    tags: [{ text: "最强王者", highlight: true }, { text: "英雄联盟" }],
  },
  {
    id: 3,
    name: "糖糖酱",
    gender: "female",
    info: "21岁 · 上海 · 少女音",
    avatar: "🍬",
    avatarBg: "#ffe9d6",
    coverEmoji: "🌸",
    coverBg: "linear-gradient(135deg, #a5d8f5, #7cb8ea)",
    tags: [{ text: "深渊 12 层满星", highlight: true }, { text: "原神" }],
  },
  {
    id: 4,
    name: "山风与雾",
    gender: "male",
    info: "24岁 · 杭州 · 青叔音",
    avatar: "🍃",
    avatarBg: "#e2f5ea",
    coverEmoji: "🗡️",
    coverBg: "linear-gradient(135deg, #6b2433, #2a0d15)",
    tags: [{ text: "不朽一阶", highlight: true }, { text: "永劫无间" }],
  },
  {
    id: 5,
    name: "小鹿乱撞",
    gender: "female",
    info: "23岁 · 武汉 · 甜妹音",
    avatar: "🦌",
    avatarBg: "#fff1d6",
    coverEmoji: "🦌",
    coverBg: "linear-gradient(135deg, #d3a55a, #9a7030)",
    tags: [{ text: "王者 20 星", highlight: true }, { text: "王者荣耀" }],
  },
];

// 轮播接口为空或失败时的兜底数据，保证右侧活动卡不空白
const FALLBACK_BANNER: BannerItem = {
  banner_id: -1,
  title: "新用户专享礼",
  subtitle: "注册即送 3 张优惠券，首单立减 5 元",
  tag: "限时活动",
  image: null,
  bg_color: null,
  fg_color: null,
  link_text: "去领券",
  link_url: null,
  status: 1,
  banner_sort: 0,
  created_at: "",
  updated_at: "",
};

const BANNER_HEIGHT = 250;
const BANNER_DEFAULT_BG = "linear-gradient(120deg, #fff6ea, #ffedd6)";

// 左侧主视觉：文案写死，搜索接口待接入
const HeroCard = () => {
  const [keyword, setKeyword] = useState("");

  // 搜索/标签跳转后续接入后端，目前仅做展示交互
  const handleSearch = () => {};

  return (
    <div
      style={{
        // flex-basis 置 0：避免轮播等内容自身宽度把左栏挤压变形
        flex: "1.4 1 0%",
        minWidth: 0,
        height: BANNER_HEIGHT,
        borderRadius: 14,
        padding: "0 36px",
        display: "flex",
        flexDirection: "column",
        justifyContent: "center",
        gap: 16,
        background: "linear-gradient(120deg, #fff4e6, #ffe8cd)",
        overflow: "hidden",
      }}
    >
      <h2
        style={{ margin: 0, fontSize: 30, fontWeight: 700, color: "#26282e" }}
      >
        找到你的
        <span style={{ color: FRONT_PRIMARY }}>专属陪玩搭子</span>
      </h2>
      <p style={{ margin: 0, fontSize: 14, color: "#8a7a68" }}>
        认证陪玩师在线接单 · 平台担保交易 · 不满意可退款
      </p>
      <div style={{ display: "flex", gap: 12 }}>
        <div
          style={{
            flex: 1,
            display: "flex",
            alignItems: "center",
            gap: 8,
            height: 48,
            padding: "0 16px",
            background: "#fff",
            borderRadius: 12,
          }}
        >
          <SearchIcon size={16} />
          <Input
            variant="borderless"
            placeholder="搜索昵称 / 游戏 / 标签，例如：王者荣耀"
            value={keyword}
            onChange={(e) => setKeyword(e.target.value)}
            onPressEnter={handleSearch}
            style={{ flex: 1, fontSize: 14 }}
          />
        </div>
        <button
          className="front-btn"
          onClick={handleSearch}
          style={{
            height: 48,
            padding: "0 28px",
            borderRadius: 12,
            fontSize: 15,
            fontWeight: 600,
          }}
        >
          搜 索
        </button>
      </div>
      <div
        style={{
          display: "flex",
          alignItems: "center",
          gap: 8,
          flexWrap: "wrap",
        }}
      >
        <span
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: 4,
            fontSize: 13,
            color: "#b06a3c",
          }}
        >
          <FireIcon size={14} />
          热门：
        </span>
        {HOT_TAGS.map((tag) => (
          <span key={tag} className="front-tag" onClick={() => setKeyword(tag)}>
            {tag}
          </span>
        ))}
      </div>
    </div>
  );
};

// 右侧活动轮播的单帧：数据仍来自轮播接口，样式按设计稿渲染
const ActivitySlide = ({
  banner,
  onOpen,
}: {
  banner: BannerItem;
  onOpen: (banner: BannerItem) => void;
}) => {
  const hasImage = !!banner.image;

  return (
    <div
      style={{
        position: "relative",
        height: BANNER_HEIGHT,
        borderRadius: 14,
        overflow: "hidden",
        background: banner.bg_color || BANNER_DEFAULT_BG,
      }}
    >
      {banner.image ? (
        <img
          src={resolveFileUrl(banner.image)}
          alt={banner.title}
          style={{
            position: "absolute",
            inset: 0,
            width: "100%",
            height: "100%",
            objectFit: "cover",
          }}
        />
      ) : null}
      {/* 文案浮层：有图时压在图上，无图时直接落在背景色上 */}
      <div
        style={{
          position: "relative",
          zIndex: 1,
          height: "100%",
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          gap: 10,
          padding: "0 28px",
          color: hasImage ? "#fff" : "#26282e",
          background: hasImage
            ? "linear-gradient(90deg, rgba(0,0,0,0.4) 0%, rgba(0,0,0,0) 65%)"
            : "transparent",
        }}
      >
        {banner.tag ? (
          <span
            style={{
              alignSelf: "flex-start",
              padding: "3px 12px",
              borderRadius: 999,
              fontSize: 12,
              fontWeight: 600,
              color: FRONT_PRIMARY,
              background: "#fff",
            }}
          >
            {banner.tag}
          </span>
        ) : null}
        <h3 style={{ margin: 0, fontSize: 26, fontWeight: 700 }}>
          {banner.title}
        </h3>
        {banner.subtitle ? (
          <p
            style={{
              margin: 0,
              fontSize: 13,
              color: hasImage ? "rgba(255,255,255,0.92)" : "#ff8a3c",
            }}
          >
            {banner.subtitle}
          </p>
        ) : null}
        {banner.link_text ? (
          <button
            className="front-btn"
            onClick={() => onOpen(banner)}
            style={{
              alignSelf: "flex-start",
              marginTop: 2,
              height: 36,
              padding: "0 18px",
              borderRadius: 999,
              fontSize: 13,
              fontWeight: 600,
              display: "inline-flex",
              alignItems: "center",
              gap: 2,
            }}
          >
            {banner.link_text}
            <ChevronRightIcon size={12} />
          </button>
        ) : null}
      </div>
    </div>
  );
};

// 板块标题：左侧图标 + 标题/副标题，右侧跳转链接（页面待实现，先不跳转）
const SectionHeader = ({
  icon,
  title,
  subtitle,
  action,
}: {
  icon: ReactNode;
  title: string;
  subtitle: string;
  action: string;
}) => (
  <div
    style={{
      display: "flex",
      alignItems: "center",
      justifyContent: "space-between",
    }}
  >
    <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
      <div
        style={{
          width: 38,
          height: 38,
          borderRadius: 10,
          background: "#fff1e2",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
        }}
      >
        {icon}
      </div>
      <div>
        <h3
          style={{
            margin: 0,
            fontSize: 20,
            fontWeight: 700,
            color: "#26282e",
            lineHeight: "24px",
          }}
        >
          {title}
        </h3>
        <p style={{ margin: 0, fontSize: 12, color: "#9aa1ab", marginTop: 4 }}>
          {subtitle}
        </p>
      </div>
    </div>
    <span
      className="front-link"
      style={{
        display: "inline-flex",
        alignItems: "center",
        gap: 2,
        fontSize: 13,
        cursor: "pointer",
      }}
    >
      {action}
      <ChevronRightIcon size={12} />
    </span>
  </div>
);

const IndexPage = () => {
  const navigate = useNavigate();
  const [banners, setBanners] = useState<BannerItem[]>([]);

  // 轮播数据来自免登录接口（noToken），联调方式保持不变
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const res = await getPublicBanners();
        if (!cancelled && res.code === 200 && res.data) {
          setBanners(res.data);
        }
      } catch {
        // 轮播加载失败时走兜底数据，不阻塞首页
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  // 跳转地址是站内路由：用 react-router 导航避免整页刷新
  const handleOpen = (banner: BannerItem) => {
    if (banner.link_url) {
      navigate(banner.link_url);
    }
  };

  const bannerList = banners.length > 0 ? banners : [FALLBACK_BANNER];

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
          padding: "20px 20px 0",
        }}
      >
        {/* 顶部 banner：左侧主视觉写死，右侧轮播保持接口联调 */}
        <div style={{ display: "flex", gap: 20 }}>
          <HeroCard />
          {/* 右侧活动轮播：antd Carousel 组件，指示点配色见 indexPage.scss */}
          <div style={{ flex: "1 1 0%", minWidth: 0 }}>
            <Carousel
              autoplay
              autoplaySpeed={4000}
              infinite
              dots={{ className: "front-banner-dots" }}
            >
              {bannerList.map((banner) => (
                <ActivitySlide
                  key={banner.banner_id}
                  banner={banner}
                  onOpen={handleOpen}
                />
              ))}
            </Carousel>
          </div>
        </div>

        {/* 快捷入口 */}
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(5, 1fr)",
            gap: 16,
            marginTop: 20,
          }}
        >
          {QUICK_NAVS.map((nav) => (
            <div
              key={nav.key}
              className="front-hover-card"
              style={{
                background: "#fff",
                borderRadius: 14,
                padding: "20px 0 16px",
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                gap: 8,
                cursor: "pointer",
              }}
            >
              {nav.icon}
              <span style={{ fontSize: 14, color: "#3d4350" }}>
                {nav.label}
              </span>
            </div>
          ))}
        </div>

        {/* 热门游戏 */}
        <div style={{ marginTop: 28 }}>
          <SectionHeader
            icon={<FireIcon size={18} />}
            title="热门游戏"
            subtitle="按游戏找陪玩，快速匹配园区大神"
            action="全部游戏"
          />
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(6, 1fr)",
              gap: 16,
              marginTop: 16,
            }}
          >
            {HOT_GAMES.map((game) => (
              <div
                key={game.id}
                className="front-hover-card"
                style={{
                  background: "#fff",
                  borderRadius: 14,
                  padding: 14,
                  display: "flex",
                  alignItems: "center",
                  gap: 10,
                  cursor: "pointer",
                }}
              >
                <div
                  style={{
                    width: 46,
                    height: 46,
                    borderRadius: 12,
                    background: game.bg,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    fontSize: 24,
                    flexShrink: 0,
                  }}
                >
                  {game.emoji}
                </div>
                <div style={{ minWidth: 0 }}>
                  <div
                    style={{
                      fontSize: 15,
                      fontWeight: 600,
                      color: "#26282e",
                      whiteSpace: "nowrap",
                      overflow: "hidden",
                      textOverflow: "ellipsis",
                    }}
                  >
                    {game.name}
                  </div>
                  <div
                    style={{
                      fontSize: 12,
                      color: "#9aa1ab",
                      marginTop: 4,
                      whiteSpace: "nowrap",
                    }}
                  >
                    {game.count} 位陪玩师 · ¥{game.price}起
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* 精选陪玩 */}
        <div style={{ marginTop: 28 }}>
          <SectionHeader
            icon={<StarIcon size={18} />}
            title="精选陪玩"
            subtitle="高分好评陪玩师，平台精选"
            action="找陪玩"
          />
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(5, 1fr)",
              gap: 16,
              marginTop: 16,
            }}
          >
            {FEATURED_COMPANIONS.map((companion) => (
              <div
                key={companion.id}
                className="front-hover-card"
                style={{
                  background: "#fff",
                  borderRadius: 14,
                  overflow: "hidden",
                  cursor: "pointer",
                }}
              >
                <div
                  style={{
                    height: 104,
                    background: companion.coverBg,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    fontSize: 40,
                  }}
                >
                  {companion.coverEmoji}
                </div>
                <div style={{ padding: "0 14px 14px" }}>
                  <div
                    style={{
                      display: "flex",
                      alignItems: "center",
                      gap: 10,
                      marginTop: -22,
                    }}
                  >
                    <div style={{ position: "relative", flexShrink: 0 }}>
                      <div
                        style={{
                          width: 44,
                          height: 44,
                          borderRadius: "50%",
                          background: companion.avatarBg,
                          border: "2px solid #fff",
                          display: "flex",
                          alignItems: "center",
                          justifyContent: "center",
                          fontSize: 22,
                        }}
                      >
                        {companion.avatar}
                      </div>
                      {/* 性别角标 */}
                      <span
                        style={{ position: "absolute", right: -2, bottom: -2 }}
                      >
                        {companion.gender === "female" ? (
                          <FemaleIcon size={14} />
                        ) : (
                          <MaleIcon size={14} />
                        )}
                      </span>
                    </div>
                    <div
                      style={{
                        display: "flex",
                        alignItems: "center",
                        gap: 4,
                        minWidth: 0,
                      }}
                    >
                      <span
                        style={{
                          fontSize: 15,
                          fontWeight: 600,
                          color: "#26282e",
                          whiteSpace: "nowrap",
                          overflow: "hidden",
                          textOverflow: "ellipsis",
                        }}
                      >
                        {companion.name}
                      </span>
                      <VerifiedIcon size={14} style={{ flexShrink: 0 }} />
                    </div>
                  </div>
                  <div style={{ fontSize: 12, color: "#9aa1ab", marginTop: 8 }}>
                    {companion.info}
                  </div>
                  <div style={{ display: "flex", gap: 6, marginTop: 10 }}>
                    {companion.tags.map((tag) => (
                      <span
                        key={tag.text}
                        style={{
                          padding: "3px 8px",
                          borderRadius: 6,
                          fontSize: 12,
                          background: tag.highlight ? "#fff3e2" : "#f2f3f5",
                          color: tag.highlight ? FRONT_PRIMARY : "#6b7280",
                          whiteSpace: "nowrap",
                        }}
                      >
                        {tag.text}
                      </span>
                    ))}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
      <Footer />
    </div>
  );
};

export default IndexPage;
