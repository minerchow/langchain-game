// 前台尾部：浅色页脚，品牌信息与版权占位
export default function Footer() {
  return (
    <footer
      style={{
        marginTop: 48,
        padding: "24px 20px",
        background: "#fff",
        borderTop: "1px solid #f0f1f3",
        textAlign: "center",
        color: "#9aa1ab",
        fontSize: 13,
        lineHeight: "24px",
      }}
    >
      <div style={{ fontWeight: 600, color: "#5a6270" }}>
        一起开黑吧 · 让每一局都有神队友
      </div>
      <div>
        © {new Date().getFullYear()} 一起开黑吧 Demo · 页面数据为前端演示数据
      </div>
    </footer>
  );
}
