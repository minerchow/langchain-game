import { useEffect, useState } from "react";
import { Image, Input, Pagination } from "antd";
import { useNavigate } from "react-router-dom";
import Footer from "@/components/Footer";
import Header from "@/components/Header";
import { getFrontCompanionFilters, getFrontCompanions } from "@/api/companion";
import type { FrontCompanionItem } from "@/types/companion";
import {
  ClipboardIcon,
  FemaleIcon,
  LocationIcon,
  MaleIcon,
  SearchIcon,
  StarIcon,
  VerifiedIcon,
} from "@/components/FrontIcons";
import { FRONT_PRIMARY } from "@/config/front";
import { AVATAR_FALLBACK, resolveFileUrl } from "@/config/common";
import "./indexPage.scss";

type RankTier = "peak" | "king" | "master" | "diamond" | "gold";

type Companion = {
  id: number;
  name: string;
  gender: "female" | "male";
  age: number;
  city: string;
  voice: string;
  game: string;
  rankText: string;
  rankTier: RankTier;
  services: string[];
  tags: string[];
  rating: number;
  orders: number;
  price: number;
  avatar: string;
  avatarBg: string;
  coverEmoji: string;
  coverBg: string;
};

// 筛选项：value 为 null 表示「全部」
type Option = { label: string; value: string | null };

// 段位档位 -> 主段位匹配关键词（与后端 RANK_TIER_KEYWORDS 保持一致）
const RANK_TIER_KEYWORDS: Record<string, string[]> = {
  peak: ["巅峰王者"],
  king: ["最强王者", "王者"],
  master: ["大师", "宗师"],
  diamond: ["钻石", "铂金"],
  gold: ["黄金", "白银", "青铜"],
};

// 后端只支持段位档位筛选，将实际段位文本映射为档位；无匹配时返回 undefined
const toRankTier = (rankText: string): string | undefined =>
  Object.entries(RANK_TIER_KEYWORDS).find(([, keywords]) =>
    keywords.some((kw) => rankText.includes(kw))
  )?.[0];

const GENDER_OPTIONS: Option[] = [
  { label: "女生", value: "female" },
  { label: "男生", value: "male" },
];

type PriceRange = { label: string; value: string; min: number; max: number };

const PRICE_OPTIONS: PriceRange[] = [
  { label: "¥20以下", value: "0-20", min: 0, max: 20 },
  { label: "¥20-40", value: "20-40", min: 20, max: 40 },
  { label: "¥40-60", value: "40-60", min: 40, max: 60 },
  { label: "¥60以上", value: "60-", min: 60, max: Infinity },
];

const SORT_OPTIONS = [
  { label: "综合排序", value: "default" },
  { label: "价格最低", value: "priceAsc" },
  { label: "价格最高", value: "priceDesc" },
] as const;

type SortKey = (typeof SORT_OPTIONS)[number]["value"];

const FilterChip = ({
  active,
  label,
  onClick,
}: {
  active: boolean;
  label: string;
  onClick: () => void;
}) => (
  <span
    onClick={onClick}
    style={{
      padding: "5px 13px",
      borderRadius: 8,
      fontSize: 13,
      lineHeight: "18px",
      whiteSpace: "nowrap",
      cursor: "pointer",
      color: active ? "#fff" : "#5a6270",
      background: active ? FRONT_PRIMARY : "#f2f3f5",
      transition: "background 0.2s ease, color 0.2s ease",
    }}
  >
    {label}
  </span>
);

const FilterRow = ({
  label,
  options,
  value,
  onChange,
}: {
  label: string;
  options: Option[];
  value: string | null;
  onChange: (next: string | null) => void;
}) => (
  <div style={{ display: "flex", alignItems: "flex-start", gap: 12 }}>
    <span
      style={{
        width: 34,
        flexShrink: 0,
        fontSize: 13,
        color: "#9aa1ab",
        lineHeight: "28px",
      }}
    >
      {label}
    </span>
    <div
      style={{
        flex: 1,
        display: "flex",
        flexWrap: "wrap",
        gap: 10,
        rowGap: 12,
        minWidth: 0,
      }}
    >
      <FilterChip
        active={value === null}
        label="全部"
        onClick={() => onChange(null)}
      />
      {options.map((option) => (
        <FilterChip
          key={option.label}
          active={value === option.value}
          label={option.label}
          onClick={() => onChange(option.value)}
        />
      ))}
    </div>
  </div>
);

const CompanionCard = ({
  companion,
  onOpen,
}: {
  companion: Companion;
  onOpen: () => void;
}) => (
  <div
    className="front-hover-card"
    onClick={onOpen}
    style={{
      background: "#fff",
      borderRadius: 14,
      overflow: "hidden",
      cursor: "pointer",
      display: "flex",
      flexDirection: "column",
    }}
  >
    {/* 封面：暂用 emoji + 渐变色占位，与首页精选陪玩保持同一套占位风格 */}
    <div
      style={{
        height: 118,
        background: companion.coverBg,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        fontSize: 46,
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
          marginTop: -24,
        }}
      >
        <div style={{ position: "relative", flexShrink: 0 }}>
          <div
            style={{
              width: 48,
              height: 48,
              borderRadius: "50%",
              background: companion.avatarBg,
              border: "2px solid #fff",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              overflow: "hidden",
            }}
          >
            {companion.avatar ? (
              <Image
                width={48}
                height={48}
                style={{ objectFit: "cover" }}
                src={resolveFileUrl(companion.avatar)}
                fallback={AVATAR_FALLBACK}
              />
            ) : null}
          </div>
          <span style={{ position: "absolute", right: -2, bottom: -2 }}>
            {companion.gender === "female" ? (
              <FemaleIcon size={15} />
            ) : (
              <MaleIcon size={15} />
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
              fontSize: 16,
              fontWeight: 700,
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

      <div
        style={{
          display: "flex",
          alignItems: "center",
          gap: 4,
          fontSize: 12,
          color: "#9aa1ab",
          marginTop: 8,
        }}
      >
        <LocationIcon size={12} />
        <span>
          {companion.age}岁 · {companion.city} · {companion.voice}
        </span>
      </div>

      {/* 段位 + 所属游戏 */}
      <div style={{ display: "flex", gap: 6, marginTop: 10, flexWrap: "wrap" }}>
        <span
          style={{
            padding: "3px 8px",
            borderRadius: 6,
            fontSize: 12,
            color: FRONT_PRIMARY,
            background: "#fff3e2",
            whiteSpace: "nowrap",
          }}
        >
          {companion.rankText}
        </span>
        <span
          style={{
            padding: "3px 8px",
            borderRadius: 6,
            fontSize: 12,
            color: "#4d8dff",
            background: "#eaf1ff",
            whiteSpace: "nowrap",
          }}
        >
          {companion.game}
        </span>
      </div>

      {/* 个性化标签 */}
      <div style={{ display: "flex", gap: 6, marginTop: 8, flexWrap: "wrap" }}>
        {companion.tags.map((tag) => (
          <span
            key={tag}
            style={{
              padding: "3px 8px",
              borderRadius: 6,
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

      {/* 评分 / 接单数 / 价格 */}
      {/* 价格；评分/成单数接口未提供，暂不展示 */}
      <div
        style={{
          marginTop: 12,
          paddingTop: 10,
          borderTop: "1px solid #f0f1f3",
          display: "flex",
          alignItems: "center",
          gap: 12,
        }}
      >
        {companion.rating > 0 && (
          <span
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: 4,
              fontSize: 13,
              color: "#3d4350",
            }}
          >
            <StarIcon size={13} />
            {companion.rating}
          </span>
        )}
        {companion.orders > 0 && (
          <span
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: 4,
              fontSize: 13,
              color: "#3d4350",
            }}
          >
            <ClipboardIcon size={13} />
            {companion.orders}单
          </span>
        )}
        <span
          style={{
            marginLeft: "auto",
            display: "inline-flex",
            alignItems: "baseline",
          }}
        >
          <span style={{ fontSize: 20, fontWeight: 700, color: FRONT_PRIMARY }}>
            <span style={{ fontSize: 13 }}>¥</span>
            {companion.price}
          </span>
          <span style={{ fontSize: 12, color: "#9aa1ab" }}>/小时</span>
        </span>
      </div>
    </div>
  </div>
);

// 接口只提供真实数据，卡片上的 emoji 头像/封面渐变为纯展示占位，头像无图则留空
const toCard = (item: FrontCompanionItem): Companion => {
  return {
    id: item.companion_id,
    name: item.nick_name,
    gender: item.gender === 1 ? "female" : "male",
    age: item.age ?? 0,
    city: item.city ?? "",
    voice: item.voice ?? "",
    game: item.main_game_name ?? "",
    rankText: item.main_rank ?? "",
    rankTier: "gold",
    services: [],
    tags: item.tags ? item.tags.split(",").filter(Boolean) : [],
    rating: 0,
    orders: 0,
    price: item.price ?? 0,
    avatar: item.avatar ?? "",
    avatarBg: "#eef1f5",
    coverEmoji: "",
    coverBg: "linear-gradient(135deg, #d7dbe2, #aab2bf)",
  };
};

// 段位档位展示名（与后端 RANK_TIER_KEYWORDS 的档位一一对应）
const RANK_TIER_LABELS: Record<string, string> = {
  peak: "巅峰王者",
  king: "最强王者",
  master: "大师宗师",
  diamond: "钻石铂金",
  gold: "黄金以下",
};

const FindCompanion = () => {
  const navigate = useNavigate();
  const [keywordInput, setKeywordInput] = useState("");
  const [keyword, setKeyword] = useState("");
  const [game, setGame] = useState<string | null>(null);
  const [gender, setGender] = useState<string | null>(null);
  const [service, setService] = useState<string | null>(null);
  const [rank, setRank] = useState<string | null>(null);
  const [price, setPrice] = useState<string | null>(null);
  const [sort, setSort] = useState<SortKey>("default");
  const [page, setPage] = useState(1);

  // 筛选区选项来自免登录接口，性别/价格档位为固定枚举
  const [gameOptions, setGameOptions] = useState<Option[]>([]);
  const [serviceOptions, setServiceOptions] = useState<Option[]>([]);
  const [rankOptions, setRankOptions] = useState<Option[]>([]);

  // 陪玩师列表来自免登录接口：companion 关联 game_category 返回主游戏名
  const [companionList, setCompanionList] = useState<Companion[]>([]);
  const [total, setTotal] = useState(0);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const res = await getFrontCompanionFilters();
        if (!cancelled && res.code === 200 && res.data) {
          const { games, services, ranks } = res.data;
          setGameOptions(
            (games ?? []).map((g) => ({ label: g.name, value: String(g.id) }))
          );
          setServiceOptions(
            (services ?? []).map((s) => ({
              label: s.name,
              value: String(s.id),
            }))
          );
          // 实际段位文本 -> 档位去重，保证与后端 rank_tier 参数语义一致
          const tiers = new Set<string>();
          (ranks ?? []).forEach((text) => {
            const tier = toRankTier(text);
            if (tier) tiers.add(tier);
          });
          setRankOptions(
            Object.keys(RANK_TIER_LABELS)
              .filter((tier) => tiers.has(tier))
              .map((tier) => ({
                label: RANK_TIER_LABELS[tier],
                value: tier,
              }))
          );
        }
      } catch (error) {
        console.error("获取筛选项失败:", error);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    let cancelled = false;
    const range = PRICE_OPTIONS.find((item) => item.value === price);
    (async () => {
      try {
        const res = await getFrontCompanions({
          page,
          page_size: 12,
          keyword: keyword.trim() || undefined,
          game_id: game ? Number(game) : undefined,
          gender: gender ? (gender === "female" ? 1 : 0) : undefined,
          service_id: service ? Number(service) : undefined,
          rank_tier: rank ?? undefined,
          price_min: range ? range.min : undefined,
          price_max: range && range.max !== Infinity ? range.max : undefined,
          sort,
        });
        if (!cancelled && res.code === 200 && res.data?.items) {
          setCompanionList(res.data.items.map(toCard));
          setTotal(res.data.total ?? 0);
        }
      } catch (error) {
        console.error("获取陪玩师列表失败:", error);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [keyword, game, gender, service, rank, price, sort, page]);

  const resultList = companionList;

  // 搜索按关键词独立查询，其余筛选项全部重置为「全部」
  const handleSearch = () => {
    setKeyword(keywordInput);
    setGame(null);
    setGender(null);
    setService(null);
    setRank(null);
    setPrice(null);
    setPage(1);
  };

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
        {/* 筛选区 */}
        <div
          style={{
            background: "#fff",
            borderRadius: 14,
            padding: "20px 24px",
            display: "flex",
            flexDirection: "column",
            gap: 16,
          }}
        >
          <div style={{ display: "flex", gap: 12 }}>
            <div
              style={{
                flex: 1,
                display: "flex",
                alignItems: "center",
                gap: 8,
                height: 44,
                padding: "0 16px",
                borderRadius: 10,
                background: "#f7f8fa",
                border: "1px solid #eef0f3",
              }}
            >
              <SearchIcon size={16} />
              <Input
                variant="borderless"
                placeholder="搜索陪玩师昵称 / 段位 / 标签"
                value={keywordInput}
                onChange={(e) => setKeywordInput(e.target.value)}
                onPressEnter={handleSearch}
                style={{ flex: 1, fontSize: 14 }}
              />
            </div>
            <button
              className="front-btn"
              onClick={handleSearch}
              style={{
                width: 96,
                height: 44,
                borderRadius: 10,
                fontSize: 15,
                fontWeight: 600,
              }}
            >
              搜索
            </button>
          </div>

          <FilterRow
            label="游戏"
            options={gameOptions}
            value={game}
            onChange={(next) => {
              setGame(next);
              setPage(1);
            }}
          />

          <FilterRow
            label="性别"
            options={GENDER_OPTIONS}
            value={gender}
            onChange={(next) => {
              setGender(next);
              setPage(1);
            }}
          />

          <FilterRow
            label="服务"
            options={serviceOptions}
            value={service}
            onChange={(next) => {
              setService(next);
              setPage(1);
            }}
          />

          <FilterRow
            label="段位"
            options={rankOptions}
            value={rank}
            onChange={(next) => {
              setRank(next);
              setPage(1);
            }}
          />

          <FilterRow
            label="价格"
            options={PRICE_OPTIONS}
            value={price}
            onChange={(next) => {
              setPrice(next);
              setPage(1);
            }}
          />
        </div>

        {/* 结果数 + 排序 */}
        <div
          style={{
            marginTop: 20,
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 16,
            flexWrap: "wrap",
          }}
        >
          <div style={{ fontSize: 14, color: "#5a6270" }}>
            共找到{" "}
            <span style={{ color: FRONT_PRIMARY, fontWeight: 700 }}>
              {total}
            </span>{" "}
            位陪玩师
          </div>
          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: 4,
              background: "#fff",
              borderRadius: 10,
              padding: 4,
            }}
          >
            {SORT_OPTIONS.map((option) => {
              const active = sort === option.value;
              return (
                <span
                  key={option.value}
                  onClick={() => {
                    setSort(option.value);
                    setPage(1);
                  }}
                  style={{
                    padding: "5px 12px",
                    borderRadius: 8,
                    fontSize: 13,
                    cursor: "pointer",
                    whiteSpace: "nowrap",
                    color: active ? FRONT_PRIMARY : "#5a6270",
                    background: active ? "#fff3e2" : "transparent",
                    fontWeight: active ? 600 : 400,
                  }}
                >
                  {option.label}
                </span>
              );
            })}
          </div>
        </div>

        {/* 陪玩卡片 */}
        {resultList.length > 0 ? (
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(4, 1fr)",
              gap: 16,
              marginTop: 16,
            }}
          >
            {resultList.map((companion) => (
              <CompanionCard
                key={companion.id}
                companion={companion}
                onOpen={() =>
                  navigate(`/companionDetail?companion_id=${companion.id}`)
                }
              />
            ))}
          </div>
        ) : (
          <div
            style={{
              marginTop: 16,
              padding: "60px 0",
              textAlign: "center",
              color: "#9aa1ab",
              fontSize: 14,
              background: "#fff",
              borderRadius: 14,
            }}
          >
            没有符合条件的陪玩师，试试放宽筛选条件
          </div>
        )}

        {/* 分页 */}
        <div
          style={{ display: "flex", justifyContent: "center", marginTop: 24 }}
        >
          <Pagination
            current={page}
            pageSize={12}
            total={total}
            onChange={(next) => setPage(next)}
            hideOnSinglePage
            showSizeChanger={false}
          />
        </div>
      </div>
      <Footer />
    </div>
  );
};

export default FindCompanion;
