// 前台页面用到的小图标：统一内联 SVG，避免为几个图标额外引入图标库
import type { CSSProperties } from "react";

type IconProps = {
  size?: number;
  style?: CSSProperties;
};

const svgProps = (size: number, style?: CSSProperties) => ({
  width: size,
  height: size,
  viewBox: "0 0 24 24",
  style,
  "aria-hidden": true as const,
});

// 游戏手柄：logo 处为橙色底 + 白色手柄；游戏专区处为绿色手柄
export const GamepadIcon = ({
  size = 20,
  style,
  fill = "#fff",
  detail = "#ff7d1d",
}: IconProps & { fill?: string; detail?: string }) => (
  <svg {...svgProps(size, style)}>
    <path
      d="M7.8 6.5h8.4a5.3 5.3 0 0 1 5.2 6.4l-.8 3.9a2.9 2.9 0 0 1-4.9 1.4l-1.5-1.7a3 3 0 0 0-2.2-1h-2a3 3 0 0 0-2.2 1l-1.5 1.7a2.9 2.9 0 0 1-4.9-1.4l-.8-3.9A5.3 5.3 0 0 1 7.8 6.5z"
      fill={fill}
    />
    <path
      d="M8.6 9.6v4M6.6 11.6h4"
      stroke={detail}
      strokeWidth="1.5"
      strokeLinecap="round"
      fill="none"
    />
    <circle cx="15.4" cy="10.6" r="1.05" fill={detail} />
    <circle cx="17.6" cy="12.8" r="1.05" fill={detail} />
  </svg>
);

export const SearchIcon = ({
  size = 16,
  style,
  color = "#9aa1ab",
}: IconProps & { color?: string }) => (
  <svg {...svgProps(size, style)}>
    <circle
      cx="10.5"
      cy="10.5"
      r="6"
      stroke={color}
      strokeWidth="2"
      fill="none"
    />
    <path
      d="M15.2 15.2 19.5 19.5"
      stroke={color}
      strokeWidth="2"
      strokeLinecap="round"
    />
  </svg>
);

export const FireIcon = ({
  size = 16,
  style,
  color = "#ff7d1d",
}: IconProps & { color?: string }) => (
  <svg {...svgProps(size, style)}>
    <path
      d="M12.6 2.6c.5 2.9-.6 4.5-2 6.1C9.1 10.3 7.5 12.2 7.5 14.9a4.9 4.9 0 0 0 9.8 0c0-1.9-.8-3.4-1.8-4.7-.8 1.2-1.7 1.8-2.7 2.1.9-3 .8-6.3-.2-9.7z"
      fill={color}
    />
  </svg>
);

export const StarIcon = ({ size = 16, style }: IconProps) => (
  <svg {...svgProps(size, style)}>
    <path
      d="m12 3.4 2.4 5 5.4.7-4 3.8 1 5.4-4.8-2.6-4.8 2.6 1-5.4-4-3.8 5.4-.7z"
      fill="#ffa02e"
    />
  </svg>
);

export const ChevronRightIcon = ({ size = 12, style }: IconProps) => (
  <svg {...svgProps(size, style)}>
    <path
      d="m9 5 7 7-7 7"
      stroke="currentColor"
      strokeWidth="2"
      fill="none"
      strokeLinecap="round"
      strokeLinejoin="round"
    />
  </svg>
);

export const CaretDownIcon = ({ size = 14, style }: IconProps) => (
  <svg {...svgProps(size, style)}>
    <path
      d="m6.5 9.5 5.5 5.5 5.5-5.5"
      stroke="currentColor"
      strokeWidth="2"
      fill="none"
      strokeLinecap="round"
      strokeLinejoin="round"
    />
  </svg>
);

// 认证小徽标：昵称后的橙色对勾
export const VerifiedIcon = ({ size = 14, style }: IconProps) => (
  <svg {...svgProps(size, style)}>
    <circle cx="12" cy="12" r="9.5" fill="#ffa02e" />
    <path
      d="m7.6 12.4 3 3 5.8-6.2"
      stroke="#fff"
      strokeWidth="2.4"
      fill="none"
      strokeLinecap="round"
      strokeLinejoin="round"
    />
  </svg>
);

// 头像角标：粉色女 / 蓝色男
export const FemaleIcon = ({ size = 14, style }: IconProps) => (
  <svg {...svgProps(size, style)}>
    <circle cx="12" cy="12" r="10" fill="#ff8ab8" />
    <circle
      cx="12"
      cy="9.2"
      r="3.6"
      stroke="#fff"
      strokeWidth="1.7"
      fill="none"
    />
    <path
      d="M12 12.8v5.8M9.4 16h5.2"
      stroke="#fff"
      strokeWidth="1.7"
      strokeLinecap="round"
    />
  </svg>
);

export const MaleIcon = ({ size = 14, style }: IconProps) => (
  <svg {...svgProps(size, style)}>
    <circle cx="12" cy="12" r="10" fill="#6aa9ff" />
    <circle
      cx="9.8"
      cy="14.2"
      r="3.6"
      stroke="#fff"
      strokeWidth="1.7"
      fill="none"
    />
    <path
      d="m12.4 11.6 4-4M13.2 7.2h3.6v3.6"
      stroke="#fff"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
    />
  </svg>
);

// 头像占位（白色人形剪影，放在绿色渐变圆里）
export const UserIcon = ({ size = 18, style }: IconProps) => (
  <svg {...svgProps(size, style)}>
    <circle cx="12" cy="8.4" r="3.8" fill="#fff" />
    <path d="M4.8 20.2a7.4 7.4 0 0 1 14.4 0z" fill="#fff" />
  </svg>
);

// 定位图钉：陪玩卡片上的城市信息前缀
export const LocationIcon = ({
  size = 12,
  style,
  color = "#f5576c",
}: IconProps & { color?: string }) => (
  <svg {...svgProps(size, style)}>
    <path
      d="M12 2.6a6.6 6.6 0 0 1 6.6 6.6c0 4.4-4.5 8.7-6 10.4a.9.9 0 0 1-1.4 0c-1.5-1.7-5.8-6-5.8-10.4A6.6 6.6 0 0 1 12 2.6z"
      fill={color}
    />
    <circle cx="12" cy="9.2" r="2.4" fill="#fff" />
  </svg>
);

// 订单单据：卡片底部的接单数
export const ClipboardIcon = ({
  size = 13,
  style,
  color = "#9aa1ab",
}: IconProps & { color?: string }) => (
  <svg {...svgProps(size, style)}>
    <rect
      x="5"
      y="4.5"
      width="14"
      height="16"
      rx="2.2"
      stroke={color}
      strokeWidth="1.7"
      fill="none"
    />
    <path
      d="M8.4 10h7.2M8.4 14h7.2M8.4 17.4h4.4"
      stroke={color}
      strokeWidth="1.7"
      strokeLinecap="round"
    />
  </svg>
);

// 返回箭头：详情页面包屑
export const ChevronLeftIcon = ({ size = 14, style }: IconProps) => (
  <svg {...svgProps(size, style)}>
    <path
      d="m15 5-7 7 7 7"
      stroke="currentColor"
      strokeWidth="2"
      fill="none"
      strokeLinecap="round"
      strokeLinejoin="round"
    />
  </svg>
);

// 日历：预约按钮
export const CalendarIcon = ({
  size = 16,
  style,
  color = "#fff",
}: IconProps & { color?: string }) => (
  <svg {...svgProps(size, style)}>
    <rect
      x="3.5"
      y="5.5"
      width="17"
      height="15"
      rx="2.4"
      stroke={color}
      strokeWidth="1.8"
      fill="none"
    />
    <path
      d="M3.5 10.5h17M8 3.5v4M16 3.5v4"
      stroke={color}
      strokeWidth="1.8"
      strokeLinecap="round"
    />
  </svg>
);

// 气泡：聊一聊
export const ChatIcon = ({
  size = 16,
  style,
  color = "#5a6270",
}: IconProps & { color?: string }) => (
  <svg {...svgProps(size, style)}>
    <path
      d="M4 6.4a2.4 2.4 0 0 1 2.4-2.4h11.2A2.4 2.4 0 0 1 20 6.4v7.6a2.4 2.4 0 0 1-2.4 2.4H9.6L5 20.4v-4H4z"
      stroke={color}
      strokeWidth="1.8"
      fill="none"
      strokeLinejoin="round"
    />
    <path
      d="M8 8.6h8M8 12h5.4"
      stroke={color}
      strokeWidth="1.8"
      strokeLinecap="round"
    />
  </svg>
);

// 盾牌对勾：平台认证 / 平台担保
export const ShieldCheckIcon = ({
  size = 16,
  style,
  color = "#2fb59f",
}: IconProps & { color?: string }) => (
  <svg {...svgProps(size, style)}>
    <path
      d="M12 2.8 19 5.4v6.1c0 4.3-2.9 7.6-7 9.7-4.1-2.1-7-5.4-7-9.7V5.4z"
      stroke={color}
      strokeWidth="1.8"
      fill="none"
      strokeLinejoin="round"
    />
    <path
      d="m8.8 12 2.4 2.4 4.2-4.6"
      stroke={color}
      strokeWidth="1.8"
      fill="none"
      strokeLinecap="round"
      strokeLinejoin="round"
    />
  </svg>
);

// 时钟：迟到退款说明
export const ClockIcon = ({
  size = 16,
  style,
  color = "#2fb59f",
}: IconProps & { color?: string }) => (
  <svg {...svgProps(size, style)}>
    <circle
      cx="12"
      cy="12"
      r="8.6"
      stroke={color}
      strokeWidth="1.8"
      fill="none"
    />
    <path
      d="M12 7.4V12l3.2 2"
      stroke={color}
      strokeWidth="1.8"
      strokeLinecap="round"
    />
  </svg>
);

// ===== 服务项目图标 =====

export const RocketIcon = ({ size = 20, style }: IconProps) => (
  <svg {...svgProps(size, style)}>
    <path
      d="M13.6 4.2c3.2-1.2 6-1 6.2-.8.2.2.4 3-.8 6.2l-5.4 5.4-5.6-5.6z"
      fill="#ff7d1d"
    />
    <path
      d="m8 10-3 1.4 2 2-1.6 4.2 4.2-1.6 2 2L13 15"
      stroke="#ff7d1d"
      strokeWidth="1.7"
      fill="none"
      strokeLinecap="round"
      strokeLinejoin="round"
    />
    <circle cx="14.6" cy="9.4" r="1.6" fill="#fff" />
  </svg>
);

export const UsersIcon = ({ size = 20, style }: IconProps) => (
  <svg {...svgProps(size, style)}>
    <circle cx="9" cy="8.4" r="3.2" fill="#ff7d1d" />
    <path d="M3.4 19a5.6 5.6 0 0 1 11.2 0z" fill="#ff7d1d" />
    <circle cx="17" cy="9.4" r="2.4" fill="#ffb27a" />
    <path
      d="M15 19a5 5 0 0 1 5.6-4.4"
      stroke="#ffb27a"
      strokeWidth="1.8"
      fill="none"
      strokeLinecap="round"
    />
  </svg>
);

export const MoonIcon = ({ size = 20, style }: IconProps) => (
  <svg {...svgProps(size, style)}>
    <path
      d="M19 14.4A8 8 0 0 1 9.2 4.6 7.6 7.6 0 1 0 19 14.4z"
      fill="#ff7d1d"
    />
  </svg>
);

export const BookIcon = ({ size = 20, style }: IconProps) => (
  <svg {...svgProps(size, style)}>
    <path
      d="M4 5.4A1.4 1.4 0 0 1 5.4 4H11v16H5.4A1.4 1.4 0 0 1 4 18.6z"
      fill="#ff7d1d"
    />
    <path
      d="M20 5.4A1.4 1.4 0 0 0 18.6 4H13v16h5.6A1.4 1.4 0 0 0 20 18.6z"
      fill="#ffb27a"
    />
  </svg>
);

// ===== 快捷入口的功能图标（多彩，贴合设计稿） =====

// 找陪玩：橙色放大镜
export const IconFindPlayer = ({ size = 34, style }: IconProps) => (
  <svg {...svgProps(size, style)}>
    <circle
      cx="10.5"
      cy="10.5"
      r="6.5"
      stroke="#ff7d1d"
      strokeWidth="2.4"
      fill="none"
    />
    <path
      d="M15.6 15.6 20 20"
      stroke="#ff7d1d"
      strokeWidth="2.4"
      strokeLinecap="round"
    />
    <circle cx="10.5" cy="10.5" r="2" fill="#ffd6b0" />
  </svg>
);

// 游戏专区：绿色手柄
export const IconGameZone = ({ size = 34, style }: IconProps) => (
  <svg {...svgProps(size, style)}>
    <GamepadBody fill="#3ec07f" />
    <path
      d="M9 10v3.4M7.3 11.7h3.4"
      stroke="#fff"
      strokeWidth="1.5"
      strokeLinecap="round"
      fill="none"
    />
    <circle cx="15.2" cy="10.9" r="1" fill="#fff" />
    <circle cx="17.4" cy="12.9" r="1" fill="#fff" />
  </svg>
);

const GamepadBody = ({ fill }: { fill: string }) => (
  <path
    d="M7.8 7h8.4a5.3 5.3 0 0 1 5.2 6.4l-.8 3.9a2.9 2.9 0 0 1-4.9 1.4l-1.5-1.7a3 3 0 0 0-2.2-1h-2a3 3 0 0 0-2.2 1l-1.5 1.7a2.9 2.9 0 0 1-4.9-1.4l-.8-3.9A5.3 5.3 0 0 1 7.8 7z"
    fill={fill}
  />
);

// 领券中心：红色票券
export const IconCoupon = ({ size = 34, style }: IconProps) => (
  <svg {...svgProps(size, style)}>
    <rect x="3.5" y="6" width="17" height="12" rx="2.2" fill="#f5576c" />
    <path
      d="M15.5 6.5v11"
      stroke="#fff"
      strokeWidth="1.3"
      strokeDasharray="2.2 2"
      opacity="0.9"
    />
    <circle cx="8.6" cy="10.2" r="1.3" fill="#fff" />
    <circle cx="11.9" cy="13.8" r="1.3" fill="#fff" />
    <path
      d="M12.4 9.6 8.3 14.4"
      stroke="#fff"
      strokeWidth="1.3"
      strokeLinecap="round"
    />
  </svg>
);

// 我的订单：蓝色单据
export const IconOrder = ({ size = 34, style }: IconProps) => (
  <svg {...svgProps(size, style)}>
    <rect x="4.5" y="4.5" width="15" height="16.5" rx="2.4" fill="#4d8dff" />
    <rect x="9" y="2.8" width="6" height="3.4" rx="1.4" fill="#2f6fe4" />
    <path
      d="M8.3 10h7.4M8.3 13h7.4M8.3 16h4.6"
      stroke="#fff"
      strokeWidth="1.5"
      strokeLinecap="round"
    />
  </svg>
);

// 帮助中心：青色耳麦
export const IconHelp = ({ size = 34, style }: IconProps) => (
  <svg {...svgProps(size, style)}>
    <path
      d="M4.5 13.5a7.5 7.5 0 0 1 15 0"
      stroke="#2fb59f"
      strokeWidth="2.2"
      fill="none"
      strokeLinecap="round"
    />
    <rect x="3" y="12.5" width="4.4" height="6.6" rx="2.2" fill="#2fb59f" />
    <rect x="16.6" y="12.5" width="4.4" height="6.6" rx="2.2" fill="#2fb59f" />
    <path
      d="M19 19.5v.7a2 2 0 0 1-2 2h-3.4"
      stroke="#2fb59f"
      strokeWidth="1.7"
      fill="none"
      strokeLinecap="round"
    />
  </svg>
);
