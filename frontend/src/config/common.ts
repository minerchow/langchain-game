export const baseUrl = () => {
  console.log("CROSS_ENV:", process.env.CROSS_ENV);
  if (process.env.CROSS_ENV === "dev" || process.env.CROSS_ENV === "test") {
    // 开发环境走 rsbuild dev 代理，见 rsbuild.config.js server.proxy
    return "";
  }
  return "xxx";
};

/**
 * 头像类图片加载失败时的兜底图（public/avatar-fallback.svg）。
 * 列表 Image 的 fallback 和编辑弹窗上传回显共用。
 */
export const AVATAR_FALLBACK = "/avatar-fallback.svg";

/**
 * 上传文件的展示地址：库里只存相对路径（如 /uploads/202611/xxx.png），
 * 展示时拼接 baseUrl —— dev/test 下 baseUrl 为空（走代理），生产环境为后端地址。
 * 绝对地址（历史外链）原样返回。
 */
export const resolveFileUrl = (url?: string | null) => {
  if (!url) return undefined;
  return url.startsWith("/") ? `${baseUrl()}${url}` : url;
};
