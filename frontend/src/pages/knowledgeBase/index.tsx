import { useCallback, useEffect, useRef, useState } from "react";
import {
  Alert,
  Button,
  Card,
  Input,
  Modal,
  Space,
  Spin,
  Table,
  Tabs,
  Tag,
  Tooltip,
  Typography,
  Upload,
  message,
} from "antd";
import type { ColumnsType } from "antd/es/table";
import type { UploadFile } from "antd/es/upload/interface";
import {
  askKb,
  deleteKbDocument,
  getKbDocuments,
  previewKbDocument,
  reingestKbDocument,
  uploadKbDocuments,
  type KbCategory,
  type KbDocumentItem,
  type KbDocumentPreview,
  type KbIngestStatus,
} from "@/api/kbDocument";

const CATEGORY_TABS: { key: KbCategory; label: string }[] = [
  { key: "game", label: "游戏资料" },
  { key: "companion", label: "陪玩师资料" },
];

// 后台入库结果的轮询：间隔与最长等待时间
const POLL_INTERVAL = 2000;
const POLL_TIMEOUT = 10 * 60 * 1000;

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

const formatSize = (n: number) => {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / 1024 / 1024).toFixed(1)} MB`;
};

const formatTime = (value?: string) =>
  (value || "").replace("T", " ").slice(0, 19);

const KnowledgeBase = () => {
  const [category, setCategory] = useState<KbCategory>("game");
  const [data, setData] = useState<KbDocumentItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [fileList, setFileList] = useState<UploadFile[]>([]);
  const [uploading, setUploading] = useState(false);
  const [preview, setPreview] = useState<KbDocumentPreview | null>(null);
  const [previewOpen, setPreviewOpen] = useState(false);

  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [sources, setSources] = useState<string[]>([]);
  const [asking, setAsking] = useState(false);

  // 当前选中的分类：轮询结果只在仍停留在该分类时才刷新表格
  const categoryRef = useRef(category);
  categoryRef.current = category;

  const fetchRows = useCallback(async (cat: KbCategory) => {
    const res = await getKbDocuments(cat);
    if (res.code !== 200) {
      throw new Error(res.message || "获取资料列表失败");
    }
    return res.data;
  }, []);

  const fetchList = useCallback(
    async (cat: KbCategory) => {
      setLoading(true);
      try {
        const rows = await fetchRows(cat);
        if (categoryRef.current === cat) {
          setData(rows);
          setPage(1);
        }
      } catch (error: any) {
        message.error(error?.response?.data?.message || "获取资料列表失败");
      } finally {
        setLoading(false);
      }
    },
    [fetchRows]
  );

  // 等待指定资料结束“入库中”：定时刷新列表，返回这些资料结束后的状态
  const waitUntilIndexed = useCallback(
    async (ids: number[], cat: KbCategory) => {
      const deadline = Date.now() + POLL_TIMEOUT;
      for (;;) {
        await sleep(POLL_INTERVAL);
        let rows: KbDocumentItem[] = [];
        try {
          rows = await fetchRows(cat);
        } catch {
          if (Date.now() > deadline) {
            return [];
          }
          continue; // 轮询失败不打扰用户，下一轮重试
        }
        if (categoryRef.current === cat) {
          setData(rows);
        }
        const watched = rows.filter((row) => ids.includes(row.id));
        const stillIndexing = watched.some(
          (row) => row.ingest_status === "indexing"
        );
        if (!stillIndexing || Date.now() > deadline) {
          return watched;
        }
      }
    },
    [fetchRows]
  );

  // 入库结束后汇总提示：成功的列出文件名，失败的带上原因
  const notifyIndexResult = (rows: KbDocumentItem[]) => {
    const ready = rows.filter((row) => row.ingest_status === "ready");
    const failed = rows.filter((row) => row.ingest_status === "failed");
    if (ready.length) {
      message.success(
        `${ready.map((row) => `「${row.original_name}」`).join("、")} 已入库`
      );
    }
    failed.forEach((row) =>
      message.error(
        `「${row.original_name}」入库失败：${row.ingest_error || "请稍后重新入库"}`,
        8
      )
    );
  };

  useEffect(() => {
    fetchList(category);
  }, [category, fetchList]);

  const handleUpload = async () => {
    const files = fileList
      .map((f) => f.originFileObj)
      .filter(Boolean) as File[];
    if (!files.length || uploading) return;
    const target = category; // 上传期间切换分类时，仍按上传时的分类轮询
    setUploading(true);
    try {
      const res = await uploadKbDocuments(files, target);
      if (res.code === 200) {
        setFileList([]);
        await fetchList(target);
        message.info("上传成功，正在后台入库");
        notifyIndexResult(
          await waitUntilIndexed(
            res.data.map((row) => row.id),
            target
          )
        );
      } else {
        message.error(res.message || "上传失败");
      }
    } catch (error: any) {
      message.error(error?.response?.data?.message || "上传失败");
    } finally {
      setUploading(false);
    }
  };

  const confirmDelete = (record: KbDocumentItem) => {
    Modal.confirm({
      title: "确认删除",
      content: `确定删除「${record.original_name}」及其原文件和向量片段吗？`,
      okText: "确定",
      cancelText: "取消",
      okButtonProps: { danger: true },
      onOk: async () => {
        try {
          const res = await deleteKbDocument(record.id);
          if (res.code === 200) {
            message.success("删除成功");
            fetchList(category);
          } else {
            message.error(res.message || "删除失败");
          }
        } catch (error: any) {
          message.error(error?.response?.data?.message || "删除失败");
        }
      },
    });
  };

  const handleReingest = async (record: KbDocumentItem) => {
    try {
      const res = await reingestKbDocument(record.id);
      if (res.code === 200) {
        message.info(`「${record.original_name}」正在重新入库`);
        notifyIndexResult(await waitUntilIndexed([record.id], record.category));
      } else {
        message.error(res.message || "重新入库失败");
      }
    } catch (error: any) {
      message.error(error?.response?.data?.message || "重新入库失败");
    }
  };

  const openPreview = async (record: KbDocumentItem) => {
    setPreviewOpen(true);
    setPreview(null);
    try {
      const res = await previewKbDocument(record.id);
      if (res.code === 200) {
        setPreview(res.data);
      } else {
        message.error(res.message || "预览失败");
      }
    } catch (error: any) {
      message.error(error?.response?.data?.message || "预览失败");
    }
  };

  const handleAsk = async () => {
    const text = question.trim();
    if (!text || asking) return;
    setAsking(true);
    setAnswer("");
    setSources([]);
    try {
      const res = await askKb(text, category);
      if (res.code === 200) {
        setAnswer(res.data.answer);
        setSources(res.data.sources);
      } else {
        message.error(res.message || "问答失败");
      }
    } catch (error: any) {
      message.error(error?.response?.data?.message || "问答失败");
    } finally {
      setAsking(false);
    }
  };

  const columns: ColumnsType<KbDocumentItem> = [
    {
      title: "文件名",
      dataIndex: "original_name",
      ellipsis: true,
    },
    {
      title: "大小",
      dataIndex: "size",
      width: 100,
      render: (size: number) => formatSize(size),
    },
    { title: "类型", dataIndex: "ext", width: 80 },
    {
      title: "创建时间",
      dataIndex: "created_at",
      width: 180,
      render: (v: string) => formatTime(v),
    },
    {
      title: "状态",
      dataIndex: "ingest_status",
      width: 100,
      render: (status: KbIngestStatus, record) => {
        if (status === "ready") return <Tag color="success">已入库</Tag>;
        if (status === "indexing") return <Tag color="processing">入库中</Tag>;
        return (
          <Tooltip title={record.ingest_error || "入库失败"}>
            <Tag color="error">失败</Tag>
          </Tooltip>
        );
      },
    },
    {
      title: "操作",
      key: "action",
      width: 260,
      render: (_, record) => (
        <Space>
          <Button size="small" type="link" onClick={() => openPreview(record)}>
            预览
          </Button>
          <Button
            size="small"
            type="link"
            disabled={record.ingest_status === "indexing"}
            onClick={() => handleReingest(record)}
          >
            重新入库
          </Button>
          <Button
            size="small"
            type="link"
            danger
            onClick={() => confirmDelete(record)}
          >
            删除
          </Button>
        </Space>
      ),
    },
  ];

  const pageData = data.slice((page - 1) * pageSize, page * pageSize);

  return (
    <div style={{ padding: 24 }}>
      <Card title="资料库" style={{ marginBottom: 16 }}>
        <Tabs
          activeKey={category}
          items={CATEGORY_TABS.map((t) => ({ key: t.key, label: t.label }))}
          onChange={(key) => setCategory(key as KbCategory)}
        />
        <Upload
          multiple
          beforeUpload={() => false}
          fileList={fileList}
          onChange={({ fileList: fl }) => setFileList(fl)}
          accept=".txt,.md,.pdf,.docx"
        >
          <Button loading={uploading}>选择文件</Button>
        </Upload>
        <Space style={{ marginTop: 8 }}>
          <Button
            type="primary"
            loading={uploading}
            disabled={!fileList.length}
            onClick={handleUpload}
          >
            上传到「{CATEGORY_TABS.find((t) => t.key === category)?.label}」
          </Button>
        </Space>
        <Typography.Paragraph
          type="secondary"
          style={{ marginTop: 8, marginBottom: 0, fontSize: 12 }}
        >
          支持 .txt / .md / .pdf / .docx，单个文件不超过 100
          MiB。同名不可重复；扫描版 PDF
          可能抽不出文字。上传后向量入库在后台进行，结果见列表的入库状态。
        </Typography.Paragraph>
        <Table
          style={{ marginTop: 16 }}
          rowKey="id"
          loading={loading}
          columns={columns}
          dataSource={pageData}
          scroll={{ x: true }}
          pagination={{
            current: page,
            pageSize,
            total: data.length,
            showTotal: (t) => `共 ${t} 条`,
            onChange: (p, ps) => {
              setPage(p);
              setPageSize(ps);
            },
          }}
        />
      </Card>

      <Card
        title={`资料问答 · ${CATEGORY_TABS.find((t) => t.key === category)?.label}`}
      >
        <Space direction="vertical" style={{ width: "100%" }} size={12}>
          {answer && (
            <Alert
              type="info"
              description={
                <>
                  <Typography.Paragraph
                    style={{ whiteSpace: "pre-wrap", marginBottom: 8 }}
                  >
                    {answer}
                  </Typography.Paragraph>
                  {sources.map((s) => (
                    <Tag key={s} style={{ marginRight: 6 }}>
                      {s}
                    </Tag>
                  ))}
                </>
              }
            />
          )}
          <Space.Compact style={{ width: "100%" }}>
            <Input
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              onPressEnter={handleAsk}
              placeholder="例如：这个游戏的带队规则是什么？"
              disabled={asking}
            />
            <Button type="primary" loading={asking} onClick={handleAsk}>
              提问
            </Button>
          </Space.Compact>
          {asking && <Spin size="small" />}
        </Space>
      </Card>

      <Modal
        title={preview ? `预览：${preview.original_name}` : "预览"}
        open={previewOpen}
        onCancel={() => setPreviewOpen(false)}
        footer={null}
        width={720}
      >
        {preview ? (
          <>
            <Typography.Paragraph type="secondary">
              已抽取纯文本，共 {preview.char_count} 个字符
            </Typography.Paragraph>
            <pre
              style={{
                maxHeight: "60vh",
                overflow: "auto",
                whiteSpace: "pre-wrap",
                wordBreak: "break-word",
                background: "#f5f5f5",
                padding: 12,
                borderRadius: 4,
                fontSize: 13,
              }}
            >
              {preview.text}
            </pre>
          </>
        ) : (
          <Spin />
        )}
      </Modal>
    </div>
  );
};

export default KnowledgeBase;
