import type { ReactNode } from "react";
import { useEffect, useMemo, useState } from "react";
import { Image, Spin, message } from "antd";
import { useNavigate, useSearchParams } from "react-router-dom";
import Footer from "@/components/Footer";
import Header from "@/components/Header";
import { getFrontCompanionDetail, getFrontCompanions } from "@/api/companion";
import { createBooking, getBookedSlots } from "@/api/booking";
import type { BookedSlotItem } from "@/types/booking";
import type {
  FrontCompanionDetail,
  FrontCompanionItem,
} from "@/types/companion";
import rootStore from "@/store";
import {
  BookIcon,
  CalendarIcon,
  ChatIcon,
  ChevronLeftIcon,
  ClockIcon,
  FemaleIcon,
  LocationIcon,
  MaleIcon,
  MoonIcon,
  RocketIcon,
  ShieldCheckIcon,
  StarIcon,
  UsersIcon,
} from "@/components/FrontIcons";
import { FRONT_PRIMARY } from "@/config/front";
import { AVATAR_FALLBACK, resolveFileUrl } from "@/config/common";
import "./indexPage.scss";

// 服务图标/游戏封面暂无数据源，按顺序取占位（与列表页占位风格一致）
const SERVICE_ICONS: ReactNode[] = [
  <RocketIcon key="rocket" size={20} />,
  <UsersIcon key="users" size={20} />,
  <MoonIcon key="moon" size={20} />,
  <BookIcon key="book" size={20} />,
];

const GAME_COVER_BG = "linear-gradient(135deg, #d7dbe2, #aab2bf)";

// 可约时段：每天固定 9 个整点档，占用情况由后端 booked-slots 接口反推
const TIME_SLOTS = [
  "10:00",
  "12:00",
  "14:00",
  "16:00",
  "18:00",
  "19:00",
  "20:00",
  "21:00",
  "22:00",
];

const WEEKDAY_LABELS = ["周日", "周一", "周二", "周三", "周四", "周五", "周六"];

const pad = (value: number) => String(value).padStart(2, "0");

// 时间表以进入页面当天为「今天」，往后排 7 天
const DAYS = Array.from({ length: 7 }, (_, index) => {
  const date = new Date();
  date.setDate(date.getDate() + index);
  return {
    label:
      index === 0
        ? "今天"
        : index === 1
          ? "明天"
          : WEEKDAY_LABELS[date.getDay()],
    shortDate: `${date.getMonth() + 1}/${date.getDate()}`,
    fullDate: `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(
      date.getDate()
    )}`,
  };
});

// "HH:mm" / "HH:mm:ss" / "24:00" 统一转分钟数，用于区间重叠判断
const toMinutes = (text: string) => {
  const [hour, minute] = text.split(":").map(Number);
  return hour * 60 + minute;
};

const SectionCard = ({
  title,
  extra,
  children,
}: {
  title: string;
  extra?: ReactNode;
  children: ReactNode;
}) => (
  <div
    style={{
      background: "#fff",
      borderRadius: 14,
      padding: "20px 24px",
      marginTop: 20,
    }}
  >
    <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
      <h3 style={{ margin: 0, fontSize: 17, fontWeight: 700 }}>{title}</h3>
      {extra ? (
        <span style={{ fontSize: 13, color: "#9aa1ab" }}>{extra}</span>
      ) : null}
    </div>
    <div style={{ marginTop: 16 }}>{children}</div>
  </div>
);

const StatCell = ({
  value,
  label,
  divided,
}: {
  value: ReactNode;
  label: string;
  divided?: boolean;
}) => (
  <div
    style={{
      flex: 1,
      textAlign: "center",
      borderLeft: divided ? "1px solid #f0f1f3" : undefined,
    }}
  >
    <div
      style={{
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        gap: 4,
        fontSize: 20,
        fontWeight: 700,
        color: "#26282e",
      }}
    >
      {value}
    </div>
    <div style={{ fontSize: 13, color: "#9aa1ab", marginTop: 6 }}>{label}</div>
  </div>
);

const EmptyText = ({ text }: { text: string }) => (
  <div
    style={{
      padding: "24px 0",
      textAlign: "center",
      color: "#9aa1ab",
      fontSize: 13,
    }}
  >
    {text}
  </div>
);

const CompanionDetail = () => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const companionId = Number(searchParams.get("companion_id"));

  const [detail, setDetail] = useState<FrontCompanionDetail | null>(null);
  const [similarList, setSimilarList] = useState<FrontCompanionItem[]>([]);
  const [serviceId, setServiceId] = useState<number | null>(null);
  const [slot, setSlot] = useState<{ day: number; time: number } | null>(null);
  const [occupied, setOccupied] = useState<BookedSlotItem[]>([]);
  const [slotsVersion, setSlotsVersion] = useState(0);
  const [submitting, setSubmitting] = useState(false);

  const validId = Number.isInteger(companionId) && companionId > 0;

  // 详情随 companion_id 加载；缺失/无效/不存在回列表页
  useEffect(() => {
    if (!validId) {
      message.error("缺少陪玩师ID");
      navigate("/findCompanion", { replace: true });
      return;
    }
    let cancelled = false;
    setDetail(null);
    setSimilarList([]);
    setServiceId(null);
    setSlot(null);
    (async () => {
      try {
        const res = await getFrontCompanionDetail(companionId);
        if (cancelled) return;
        if (res.code === 200 && res.data) {
          setDetail(res.data);
        } else {
          message.error(res.message || "陪玩师不存在");
          navigate("/findCompanion", { replace: true });
        }
      } catch (error) {
        console.error("获取陪玩师详情失败:", error);
        if (!cancelled) {
          message.error("陪玩师不存在");
          navigate("/findCompanion", { replace: true });
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [companionId, validId, navigate]);

  // 相似推荐复用列表接口：同主游戏，排除自身取 4 条
  useEffect(() => {
    const selfId = detail?.companion_id;
    const gameId = detail?.main_game_id;
    if (!selfId || !gameId) return;
    let cancelled = false;
    (async () => {
      try {
        const res = await getFrontCompanions({
          page: 1,
          page_size: 8,
          game_id: gameId,
        });
        if (!cancelled && res.code === 200 && res.data?.items) {
          setSimilarList(
            res.data.items
              .filter((item) => item.companion_id !== selfId)
              .slice(0, 4)
          );
        }
      } catch (error) {
        console.error("获取相似推荐失败:", error);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [detail?.companion_id, detail?.main_game_id]);

  // 被占时段：整周活跃预约一次拉取；下单成功后 slotsVersion 递增触发重载
  useEffect(() => {
    if (!validId) return;
    let cancelled = false;
    (async () => {
      try {
        const res = await getBookedSlots(companionId, {
          date: DAYS[0].fullDate,
          days: DAYS.length,
        });
        if (!cancelled && res.code === 200 && res.data) {
          setOccupied(res.data.items);
        }
      } catch (error) {
        console.error("获取可约时段失败:", error);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [companionId, validId, slotsVersion]);

  // 档期可约判定：当天已过去的档不可约；与占档区间相交显示「满」
  const isSlotAvailable = (dayIndex: number, slotIndex: number) => {
    if (dayIndex === 0) {
      const now = new Date();
      if (
        toMinutes(TIME_SLOTS[slotIndex]) <=
        now.getHours() * 60 + now.getMinutes()
      ) {
        return false;
      }
    }
    const start = toMinutes(TIME_SLOTS[slotIndex]);
    const end = start + 60;
    const fullDate = DAYS[dayIndex].fullDate;
    return !occupied.some(
      (item) =>
        item.booking_date === fullDate &&
        toMinutes(item.start_time) < end &&
        start < toMinutes(item.end_time)
    );
  };

  // 擅长游戏为空时回退主游戏
  const gameSkills = useMemo(() => {
    if (!detail) return [];
    if (detail.games.length > 0) return detail.games;
    if (detail.main_game_name) {
      return [
        {
          game_id: detail.main_game_id ?? 0,
          game_name: detail.main_game_name,
          game_rank: detail.main_rank,
        },
      ];
    }
    return [];
  }, [detail]);

  const services = detail?.services ?? [];
  const currentService =
    services.find((item) => item.service_id === serviceId) ?? null;

  const tags = detail?.tags ? detail.tags.split(",").filter(Boolean) : [];
  const joinedAt = detail ? detail.created_at.slice(0, 10) : "";

  // 右侧预约卡：选中服务后需在时间表选时段，未选时展示提示文案
  const slotText = slot
    ? `${DAYS[slot.day].fullDate} ${TIME_SLOTS[slot.time]} 起`
    : "请在下方时间表选择时段";

  const handleBook = async () => {
    if (!detail || !currentService) {
      message.warning("该陪玩师暂未提供服务项目");
      return;
    }
    if (!slot) {
      message.warning("请先在下方时间表选择可约时段");
      return;
    }
    if (!rootStore.userStore.isLogin) {
      message.warning("请先登录后再预约");
      navigate("/login");
      return;
    }
    setSubmitting(true);
    try {
      const res = await createBooking({
        companion_id: detail.companion_id,
        service_id: currentService.service_id,
        hours: 1,
        booking_date: DAYS[slot.day].fullDate,
        start_time: TIME_SLOTS[slot.time],
      });
      if (res.code === 200 && res.data) {
        message.success(
          `预约成功，单号 ${res.data.booking_no}，即将前往收银台`
        );
        setSlot(null);
        setSlotsVersion((version) => version + 1);
        // 幂等建单并直达收银台（已有未关闭订单时后端返回旧单）
        navigate(`/pay?booking_id=${res.data.booking_id}`);
      } else {
        message.error(res.message || "预约失败");
      }
    } catch (error: any) {
      const reason =
        error?.response?.data?.message ||
        error?.response?.data?.detail ||
        "预约失败，请稍后重试";
      message.error(reason);
      // 时段可能刚被他人占掉，失败后刷新占档数据
      setSlotsVersion((version) => version + 1);
    } finally {
      setSubmitting(false);
    }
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
        {/* 面包屑：返回与「找陪玩」都回列表页 */}
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 8,
            fontSize: 13,
            color: "#9aa1ab",
          }}
        >
          <span
            className="front-link"
            onClick={() => navigate("/findCompanion")}
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: 4,
              cursor: "pointer",
            }}
          >
            <ChevronLeftIcon size={13} />
            返回
          </span>
          <span>/</span>
          <span
            className="front-link"
            onClick={() => navigate("/findCompanion")}
            style={{ cursor: "pointer" }}
          >
            找陪玩
          </span>
          <span>/</span>
          <span style={{ color: "#3d4350" }}>{detail?.nick_name ?? "..."}</span>
        </div>

        {!detail ? (
          <div
            style={{
              display: "flex",
              justifyContent: "center",
              padding: "120px 0",
            }}
          >
            <Spin size="large" />
          </div>
        ) : (
          <div style={{ display: "flex", alignItems: "flex-start", gap: 20 }}>
            {/* 左栏：资料 + 擅长游戏 + 服务项目 + 可约时间 + 相似推荐 */}
            <div style={{ flex: 1, minWidth: 0 }}>
              <div
                style={{
                  background: "#fff",
                  borderRadius: 14,
                  padding: "24px 24px 20px",
                  marginTop: 16,
                }}
              >
                <div
                  style={{ display: "flex", gap: 18, alignItems: "flex-start" }}
                >
                  <div style={{ position: "relative", flexShrink: 0 }}>
                    <div
                      style={{
                        width: 78,
                        height: 78,
                        borderRadius: "50%",
                        background: "#eef1f5",
                        border: "2px solid #fff",
                        boxShadow: "0 2px 10px rgba(31,35,41,0.08)",
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "center",
                        overflow: "hidden",
                      }}
                    >
                      {detail.avatar ? (
                        <Image
                          width={78}
                          height={78}
                          style={{ objectFit: "cover" }}
                          src={resolveFileUrl(detail.avatar)}
                          fallback={AVATAR_FALLBACK}
                        />
                      ) : null}
                    </div>
                    <span style={{ position: "absolute", right: 0, bottom: 2 }}>
                      {detail.gender === 1 ? (
                        <FemaleIcon size={20} />
                      ) : (
                        <MaleIcon size={20} />
                      )}
                    </span>
                  </div>

                  <div style={{ minWidth: 0, flex: 1 }}>
                    <div
                      style={{
                        display: "flex",
                        alignItems: "center",
                        gap: 10,
                        flexWrap: "wrap",
                      }}
                    >
                      <h2
                        style={{
                          margin: 0,
                          fontSize: 24,
                          fontWeight: 700,
                          lineHeight: "30px",
                        }}
                      >
                        {detail.nick_name}
                      </h2>
                      {detail.certified === 1 && (
                        <span
                          style={{
                            display: "inline-flex",
                            alignItems: "center",
                            gap: 4,
                            padding: "3px 10px",
                            borderRadius: 6,
                            fontSize: 12,
                            color: FRONT_PRIMARY,
                            background: "#fff3e2",
                          }}
                        >
                          <ShieldCheckIcon size={13} color={FRONT_PRIMARY} />
                          平台认证
                        </span>
                      )}
                    </div>

                    <div
                      style={{
                        display: "flex",
                        alignItems: "center",
                        gap: 5,
                        fontSize: 14,
                        color: "#8a9099",
                        marginTop: 10,
                      }}
                    >
                      <LocationIcon size={14} />
                      <span>
                        {detail.city} · {detail.age ?? "-"}岁 · 声线:{" "}
                        {detail.voice || "-"} · 入驻于 {joinedAt}
                      </span>
                    </div>

                    {tags.length > 0 && (
                      <div
                        style={{
                          display: "flex",
                          gap: 8,
                          marginTop: 14,
                          flexWrap: "wrap",
                        }}
                      >
                        {tags.map((tag) => (
                          <span
                            key={tag}
                            style={{
                              padding: "4px 10px",
                              borderRadius: 6,
                              fontSize: 13,
                              color: FRONT_PRIMARY,
                              background: "#fff3e2",
                            }}
                          >
                            {tag}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                </div>

                {/* 评分/接单/粉丝暂无数据表，固定显示 0（与列表页处理一致） */}
                <div
                  style={{
                    display: "flex",
                    marginTop: 20,
                    paddingTop: 16,
                    borderTop: "1px solid #f0f1f3",
                  }}
                >
                  <StatCell
                    value={
                      <>
                        <StarIcon size={16} />0
                      </>
                    }
                    label="综合评分"
                  />
                  <StatCell value={0} label="累计接单" divided />
                  <StatCell value={0} label="粉丝关注" divided />
                  <StatCell
                    value={
                      <span style={{ color: FRONT_PRIMARY }}>
                        ¥{detail.price ?? 0}
                        <span style={{ fontSize: 13, fontWeight: 400 }}>
                          起/时
                        </span>
                      </span>
                    }
                    label="服务价格"
                    divided
                  />
                </div>
              </div>

              <SectionCard title="擅长游戏">
                {gameSkills.length > 0 ? (
                  <div
                    style={{
                      display: "grid",
                      gridTemplateColumns: "repeat(3, 1fr)",
                      gap: 16,
                    }}
                  >
                    {gameSkills.map((game) => (
                      <div
                        key={game.game_id}
                        style={{
                          display: "flex",
                          alignItems: "center",
                          gap: 12,
                          padding: 14,
                          borderRadius: 12,
                          background: "#f7f8fa",
                        }}
                      >
                        <div
                          style={{
                            width: 44,
                            height: 44,
                            borderRadius: 10,
                            background: GAME_COVER_BG,
                            display: "flex",
                            alignItems: "center",
                            justifyContent: "center",
                            fontSize: 22,
                            flexShrink: 0,
                          }}
                        />
                        <div style={{ minWidth: 0 }}>
                          <div style={{ fontSize: 15, fontWeight: 600 }}>
                            {game.game_name}
                          </div>
                          <div
                            style={{
                              fontSize: 12,
                              color: "#9aa1ab",
                              marginTop: 4,
                              whiteSpace: "nowrap",
                              overflow: "hidden",
                              textOverflow: "ellipsis",
                            }}
                          >
                            {game.game_rank}
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <EmptyText text="暂无擅长游戏" />
                )}
              </SectionCard>

              <SectionCard title="服务项目">
                {services.length > 0 ? (
                  <div
                    style={{
                      display: "flex",
                      flexDirection: "column",
                      gap: 14,
                    }}
                  >
                    {services.map((service, index) => {
                      const active = service.service_id === serviceId;
                      return (
                        <div
                          key={service.service_id}
                          onClick={() => setServiceId(service.service_id)}
                          style={{
                            display: "flex",
                            alignItems: "center",
                            gap: 14,
                            padding: "16px 18px",
                            borderRadius: 12,
                            cursor: "pointer",
                            background: active ? "#fff7ee" : "#fff",
                            border: active
                              ? `1px solid ${FRONT_PRIMARY}`
                              : "1px solid #f0f1f3",
                            transition:
                              "background 0.2s ease, border 0.2s ease",
                          }}
                        >
                          <div
                            style={{
                              width: 40,
                              height: 40,
                              borderRadius: 10,
                              background: "#fff3e2",
                              display: "flex",
                              alignItems: "center",
                              justifyContent: "center",
                              flexShrink: 0,
                            }}
                          >
                            {SERVICE_ICONS[index % SERVICE_ICONS.length]}
                          </div>
                          <div style={{ flex: 1, minWidth: 0 }}>
                            <div style={{ fontSize: 15, fontWeight: 600 }}>
                              {service.service_name}
                            </div>
                            <div
                              style={{
                                fontSize: 13,
                                color: "#9aa1ab",
                                marginTop: 4,
                              }}
                            >
                              {service.description}
                            </div>
                          </div>
                          <div
                            style={{
                              textAlign: "right",
                              flexShrink: 0,
                            }}
                          >
                            <div>
                              <span
                                style={{
                                  fontSize: 18,
                                  fontWeight: 700,
                                  color: FRONT_PRIMARY,
                                }}
                              >
                                ¥{service.price}
                              </span>
                              <span style={{ fontSize: 12, color: "#9aa1ab" }}>
                                /小时
                              </span>
                            </div>
                            <button
                              className="front-btn"
                              onClick={(event) => {
                                event.stopPropagation();
                                setServiceId(service.service_id);
                              }}
                              style={{
                                marginTop: 8,
                                height: 28,
                                padding: "0 14px",
                                borderRadius: 6,
                                fontSize: 13,
                              }}
                            >
                              立即预约
                            </button>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                ) : (
                  <EmptyText text="该陪玩师暂未提供服务项目" />
                )}
              </SectionCard>

              <SectionCard title="可约时间" extra="点击选择时段，橙色为可预约">
                <div
                  style={{
                    display: "grid",
                    gridTemplateColumns: "70px repeat(7, 1fr)",
                    gap: 10,
                    alignItems: "center",
                  }}
                >
                  <span style={{ fontSize: 13, color: "#9aa1ab" }}>时段</span>
                  {DAYS.map((day) => (
                    <div key={day.fullDate} style={{ textAlign: "center" }}>
                      <div style={{ fontSize: 14, fontWeight: 600 }}>
                        {day.label}
                      </div>
                      <div
                        style={{ fontSize: 12, color: "#9aa1ab", marginTop: 2 }}
                      >
                        {day.shortDate}
                      </div>
                    </div>
                  ))}

                  {TIME_SLOTS.map((time, timeIndex) => (
                    <div key={time} style={{ display: "contents" }}>
                      <span style={{ fontSize: 13, color: "#5a6270" }}>
                        {time}
                      </span>
                      {DAYS.map((day, dayIndex) => {
                        const available = isSlotAvailable(dayIndex, timeIndex);
                        const active =
                          !!slot &&
                          slot.day === dayIndex &&
                          slot.time === timeIndex;
                        return (
                          <span
                            key={day.fullDate + time}
                            onClick={
                              available
                                ? () =>
                                    setSlot(
                                      active
                                        ? null
                                        : { day: dayIndex, time: timeIndex }
                                    )
                                : undefined
                            }
                            style={{
                              display: "block",
                              margin: "0 auto",
                              width: 52,
                              padding: "5px 0",
                              borderRadius: 8,
                              textAlign: "center",
                              fontSize: 13,
                              cursor: available ? "pointer" : "default",
                              color: active
                                ? "#fff"
                                : available
                                  ? FRONT_PRIMARY
                                  : "#b6bbc4",
                              background: active
                                ? FRONT_PRIMARY
                                : available
                                  ? "#fff3e2"
                                  : "#f2f3f5",
                            }}
                          >
                            {available ? "可约" : "满"}
                          </span>
                        );
                      })}
                    </div>
                  ))}
                </div>
              </SectionCard>

              {similarList.length > 0 && (
                <SectionCard title="相似推荐">
                  <div
                    style={{
                      display: "grid",
                      gridTemplateColumns: "repeat(4, 1fr)",
                      gap: 16,
                    }}
                  >
                    {similarList.map((item) => (
                      <div
                        key={item.companion_id}
                        className="front-hover-card"
                        onClick={() =>
                          navigate(
                            `/companionDetail?companion_id=${item.companion_id}`
                          )
                        }
                        style={{
                          display: "flex",
                          alignItems: "center",
                          gap: 10,
                          padding: 12,
                          borderRadius: 12,
                          background: "#f7f8fa",
                          cursor: "pointer",
                        }}
                      >
                        <div
                          style={{
                            width: 40,
                            height: 40,
                            borderRadius: "50%",
                            background: "#eef1f5",
                            display: "flex",
                            alignItems: "center",
                            justifyContent: "center",
                            fontSize: 20,
                            flexShrink: 0,
                            overflow: "hidden",
                          }}
                        >
                          {item.avatar ? (
                            <Image
                              width={40}
                              height={40}
                              style={{ objectFit: "cover" }}
                              src={resolveFileUrl(item.avatar)}
                              fallback={AVATAR_FALLBACK}
                            />
                          ) : null}
                        </div>
                        <div style={{ minWidth: 0 }}>
                          <div
                            style={{
                              fontSize: 14,
                              fontWeight: 600,
                              whiteSpace: "nowrap",
                              overflow: "hidden",
                              textOverflow: "ellipsis",
                            }}
                          >
                            {item.nick_name}
                          </div>
                          <div
                            style={{
                              fontSize: 12,
                              color: "#9aa1ab",
                              marginTop: 4,
                              whiteSpace: "nowrap",
                            }}
                          >
                            <span style={{ color: FRONT_PRIMARY }}>
                              ¥{item.price ?? 0}
                            </span>{" "}
                            /小时
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                </SectionCard>
              )}
            </div>

            {/* 右栏：预约卡，随页面滚动吸顶 */}
            <div
              style={{
                width: 320,
                flexShrink: 0,
                position: "sticky",
                top: 84,
                alignSelf: "flex-start",
                background: "#fff",
                borderRadius: 14,
                padding: "18px 18px 20px",
                marginTop: 16,
              }}
            >
              <div
                style={{
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "space-between",
                  gap: 10,
                  padding: "14px 16px",
                  borderRadius: 10,
                  background: "#fff3e2",
                }}
              >
                <div style={{ minWidth: 0 }}>
                  <div style={{ fontSize: 15, fontWeight: 600 }}>
                    {currentService?.service_name ?? "暂未选择服务"}
                  </div>
                  <div
                    style={{
                      fontSize: 12,
                      color: "#9aa1ab",
                      marginTop: 4,
                    }}
                  >
                    {slotText}
                  </div>
                </div>
                <span
                  style={{
                    fontSize: 20,
                    fontWeight: 700,
                    color: FRONT_PRIMARY,
                    flexShrink: 0,
                  }}
                >
                  {currentService ? `¥${currentService.price}` : "-"}
                </span>
              </div>

              <button
                className="front-btn"
                onClick={handleBook}
                disabled={submitting}
                style={{
                  width: "100%",
                  height: 48,
                  marginTop: 16,
                  borderRadius: 10,
                  fontSize: 15,
                  fontWeight: 600,
                  display: "inline-flex",
                  alignItems: "center",
                  justifyContent: "center",
                  gap: 8,
                  opacity: submitting ? 0.6 : 1,
                  cursor: submitting ? "default" : "pointer",
                }}
              >
                <CalendarIcon size={16} />
                {submitting ? "提交中..." : "立即预约"}
              </button>
              <button
                onClick={() => message.info("聊天功能开发中")}
                style={{
                  width: "100%",
                  height: 44,
                  marginTop: 12,
                  borderRadius: 10,
                  fontSize: 14,
                  color: "#5a6270",
                  background: "#fff",
                  border: "1px solid #e5e7eb",
                  cursor: "pointer",
                  display: "inline-flex",
                  alignItems: "center",
                  justifyContent: "center",
                  gap: 8,
                }}
              >
                <ChatIcon size={16} />
                聊一聊
              </button>

              <div
                style={{
                  marginTop: 18,
                  paddingTop: 16,
                  borderTop: "1px solid #f0f1f3",
                  display: "flex",
                  flexDirection: "column",
                  gap: 10,
                }}
              >
                <div
                  style={{
                    display: "flex",
                    alignItems: "center",
                    gap: 8,
                    fontSize: 13,
                    color: "#8a9099",
                  }}
                >
                  <ShieldCheckIcon size={15} />
                  平台担保交易，服务不满意可退款
                </div>
                <div
                  style={{
                    display: "flex",
                    alignItems: "center",
                    gap: 8,
                    fontSize: 13,
                    color: "#8a9099",
                  }}
                >
                  <ClockIcon size={15} />
                  迟到 10 分钟无理由全额退款
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
      <Footer />
    </div>
  );
};

export default CompanionDetail;
