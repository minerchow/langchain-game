import { useCallback, useEffect, useState } from "react";
import {
  Button,
  Card,
  Image,
  Input,
  Modal,
  Select,
  Space,
  Table,
  Tag,
  message,
} from "antd";
import type { ColumnsType, TablePaginationConfig } from "antd/es/table";
import { deleteBanner, getBannerList } from "@/api/banner";
import { AVATAR_FALLBACK, resolveFileUrl } from "@/config/common";
import type { BannerItem } from "@/types/banner";
import BannerCreateModal from "./createModal";

// 后端 status 字段：0 启用 1 停用
const STATUS_OPTIONS = [
  { value: 0, label: "启用" },
  { value: 1, label: "停用" },
];

const List = () => {
  const [data, setData] = useState<BannerItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [loading, setLoading] = useState(false);
  // 输入框/下拉的草稿值，点「查询」后才写入已生效的筛选条件
  const [titleInput, setTitleInput] = useState("");
  const [statusInput, setStatusInput] = useState<number | null>(null);
  const [title, setTitle] = useState("");
  const [status, setStatus] = useState<number | null>(null);
  // 创建/编辑轮播图弹窗；editingRecord 非空表示编辑模式
  const [createOpen, setCreateOpen] = useState(false);
  const [editingRecord, setEditingRecord] = useState<BannerItem | null>(null);

  const closeCreateModal = () => {
    setCreateOpen(false);
    setEditingRecord(null);
  };

  const openEditModal = (record: BannerItem) => {
    setEditingRecord(record);
    setCreateOpen(true);
  };

  // 点「确定」才真正调用删除接口；Modal 关闭时 promise 被取消则不请求
  const handleDelete = async (record: BannerItem) => {
    try {
      const res = await deleteBanner(record.banner_id);
      if (res.code === 200) {
        message.success("删除轮播图成功");
        fetchList(page, pageSize, title, status);
      } else {
        message.error(res.message || "删除轮播图失败");
      }
    } catch (error: any) {
      message.error(error?.response?.data?.message || "删除轮播图失败");
    }
  };

  const confirmDelete = (record: BannerItem) => {
    Modal.confirm({
      title: "是否确定删除",
      content: `确定删除轮播图「${record.title}」吗？删除后不可恢复。`,
      okText: "确定",
      cancelText: "取消",
      okButtonProps: { danger: true },
      onOk: () => handleDelete(record),
    });
  };

  const fetchList = useCallback(
    async (
      page: number,
      pageSize: number,
      title: string,
      status: number | null
    ) => {
      setLoading(true);
      try {
        const res = await getBannerList({
          page,
          page_size: pageSize,
          title: title || null,
          status,
        });
        if (res.code === 200 && res.data) {
          setData(res.data.items);
          setTotal(res.data.total);
        } else {
          message.error(res.message || "获取轮播图列表失败");
        }
      } catch (error: any) {
        message.error(error?.response?.data?.message || "获取轮播图列表失败");
      } finally {
        setLoading(false);
      }
    },
    []
  );

  useEffect(() => {
    fetchList(page, pageSize, title, status);
  }, [page, pageSize, title, status, fetchList]);

  // 所有条件同时提交，由后端 AND 组合查询
  const handleSearch = () => {
    setPage(1);
    setTitle(titleInput.trim());
    setStatus(statusInput);
  };

  const handleReset = () => {
    setTitleInput("");
    setStatusInput(null);
    setPage(1);
    setTitle("");
    setStatus(null);
  };

  const handleTableChange = (pagination: TablePaginationConfig) => {
    setPage(pagination.current || 1);
    setPageSize(pagination.pageSize || 10);
  };

  const columns: ColumnsType<BannerItem> = [
    {
      title: "ID",
      dataIndex: "banner_id",
      width: 70,
    },
    {
      title: "图片",
      dataIndex: "image",
      width: 130,
      render: (url: string | null, record) =>
        url ? (
          <Image
            width={96}
            height={48}
            src={resolveFileUrl(url)}
            fallback={AVATAR_FALLBACK}
            style={{ objectFit: "cover" }}
          />
        ) : (
          // 未上传图片时按后台配置的回退背景色示意
          <div
            style={{
              width: 96,
              height: 48,
              borderRadius: 4,
              background: record.bg_color || "#f5f5f5",
            }}
          />
        ),
    },
    {
      title: "标题",
      dataIndex: "title",
      width: 160,
    },
    {
      title: "副标题",
      dataIndex: "subtitle",
      width: 200,
      render: (text: string | null) => text || "-",
    },
    {
      title: "标签角标",
      dataIndex: "tag",
      width: 110,
      render: (tag: string | null) =>
        tag ? <Tag color="orange">{tag}</Tag> : "-",
    },
    {
      title: "跳转",
      width: 200,
      render: (_, record) => {
        if (!record.link_text && !record.link_url) return "-";
        return (
          <div>
            {record.link_text || "-"}
            {record.link_url ? (
              <div style={{ color: "#999", fontSize: 12 }}>
                {record.link_url}
              </div>
            ) : null}
          </div>
        );
      },
    },
    {
      title: "排序",
      dataIndex: "banner_sort",
      width: 80,
    },
    {
      title: "状态",
      dataIndex: "status",
      width: 80,
      render: (status: number) =>
        status === 0 ? (
          <Tag color="success">启用</Tag>
        ) : (
          <Tag color="default">停用</Tag>
        ),
    },
    {
      title: "创建时间",
      dataIndex: "created_at",
      width: 180,
      render: (text: string | null) =>
        text ? new Date(text).toLocaleString() : "-",
    },
    {
      title: "操作",
      width: 130,
      fixed: "right",
      render: (_, record) => (
        <>
          <Button
            type="link"
            size="small"
            onClick={() => openEditModal(record)}
          >
            编辑
          </Button>
          <Button
            type="link"
            size="small"
            danger
            onClick={() => confirmDelete(record)}
          >
            删除
          </Button>
        </>
      ),
    },
  ];

  return (
    <Card title="轮播图列表">
      <Space wrap style={{ marginBottom: 16 }}>
        <Input
          placeholder="标题"
          allowClear
          value={titleInput}
          onChange={(e) => setTitleInput(e.target.value)}
          onPressEnter={handleSearch}
          style={{ width: 180 }}
        />
        <Select
          placeholder="状态"
          allowClear
          options={STATUS_OPTIONS}
          value={statusInput}
          onChange={(value) => setStatusInput(value ?? null)}
          style={{ width: 100 }}
        />
        <Button type="primary" onClick={handleSearch}>
          查询
        </Button>
        <Button onClick={handleReset}>重置</Button>
        <Button type="primary" onClick={() => setCreateOpen(true)}>
          创建
        </Button>
      </Space>
      <Table<BannerItem>
        rowKey="banner_id"
        columns={columns}
        dataSource={data}
        loading={loading}
        onChange={handleTableChange}
        scroll={{ x: 1300 }}
        pagination={{
          current: page,
          pageSize,
          total,
          showSizeChanger: true,
          showTotal: (t) => `共 ${t} 条`,
        }}
      />
      <BannerCreateModal
        open={createOpen}
        editing={editingRecord}
        onClose={closeCreateModal}
        onSaved={() => fetchList(page, pageSize, title, status)}
      />
    </Card>
  );
};

export default List;
