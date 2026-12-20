import { useCallback, useEffect, useState } from "react";
import {
  Button,
  Card,
  Form,
  Input,
  InputNumber,
  Modal,
  Select,
  Space,
  Spin,
  Table,
  Tag,
  message,
} from "antd";
import type { ColumnsType, TablePaginationConfig } from "antd/es/table";
import {
  createGameCategory,
  deleteGameCategory,
  getGameCategoryDetail,
  getGameCategoryList,
  updateGameCategory,
} from "@/api/gameCategory";
import type { GameCategoryItem } from "@/types/gameCategory";

// 后端 status 字段：0 启用 1 停用
const STATUS_OPTIONS = [
  { value: 0, label: "启用" },
  { value: 1, label: "停用" },
];

interface GameCategoryFormValues {
  game_id: number;
  game_name: string;
  image?: string;
  tags?: string;
  description?: string;
  status: number;
  game_sort: number;
}

const List = () => {
  const [data, setData] = useState<GameCategoryItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [loading, setLoading] = useState(false);
  // 输入框/下拉的草稿值，点「查询」后才写入已生效的筛选条件
  const [gameNameInput, setGameNameInput] = useState("");
  const [statusInput, setStatusInput] = useState<number | null>(null);
  const [gameName, setGameName] = useState("");
  const [status, setStatus] = useState<number | null>(null);

  const [formOpen, setFormOpen] = useState(false);
  const [editingRecord, setEditingRecord] = useState<GameCategoryItem | null>(
    null
  );
  const [detailLoading, setDetailLoading] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [form] = Form.useForm<GameCategoryFormValues>();

  const fetchList = useCallback(
    async (
      page: number,
      pageSize: number,
      gameName: string,
      status: number | null
    ) => {
      setLoading(true);
      try {
        const res = await getGameCategoryList({
          page,
          page_size: pageSize,
          game_name: gameName || null,
          status,
        });
        if (res.code === 200 && res.data) {
          setData(res.data.items);
          setTotal(res.data.total);
        } else {
          message.error(res.message || "获取游戏分类列表失败");
        }
      } catch (error: any) {
        message.error(error?.response?.data?.message || "获取游戏分类列表失败");
      } finally {
        setLoading(false);
      }
    },
    []
  );

  useEffect(() => {
    fetchList(page, pageSize, gameName, status);
  }, [page, pageSize, gameName, status, fetchList]);

  // 名称与状态两个条件同时提交，由后端 AND 组合查询
  const handleSearch = () => {
    setPage(1);
    setGameName(gameNameInput.trim());
    setStatus(statusInput);
  };

  const handleReset = () => {
    setGameNameInput("");
    setStatusInput(null);
    setPage(1);
    setGameName("");
    setStatus(null);
  };

  const handleTableChange = (pagination: TablePaginationConfig) => {
    setPage(pagination.current || 1);
    setPageSize(pagination.pageSize || 10);
  };

  const openCreateModal = () => {
    setEditingRecord(null);
    setFormOpen(true);
  };

  const openEditModal = (record: GameCategoryItem) => {
    setEditingRecord(record);
    setFormOpen(true);
  };

  // 点「确定」才真正调用删除接口；Modal 关闭时 promise 被取消则不请求
  const handleDelete = async (record: GameCategoryItem) => {
    try {
      const res = await deleteGameCategory(record.game_id);
      if (res.code === 200) {
        message.success("删除游戏分类成功");
        fetchList(page, pageSize, gameName, status);
      } else {
        message.error(res.message || "删除游戏分类失败");
      }
    } catch (error: any) {
      message.error(error?.response?.data?.message || "删除游戏分类失败");
    }
  };

  const confirmDelete = (record: GameCategoryItem) => {
    Modal.confirm({
      title: "是否确定删除",
      content: `确定删除游戏分类「${record.game_name}」吗？删除后不可恢复。`,
      okText: "确定",
      cancelText: "取消",
      okButtonProps: { danger: true },
      onOk: () => handleDelete(record),
    });
  };

  const closeFormModal = () => {
    setFormOpen(false);
    setEditingRecord(null);
  };

  const handleFormSubmit = async () => {
    let values: GameCategoryFormValues;
    try {
      values = await form.validateFields();
    } catch {
      // 表单校验未通过，antd 已在字段上显示错误
      return;
    }

    const payload = {
      game_name: values.game_name.trim(),
      image: values.image?.trim() || null,
      tags: values.tags?.trim() || null,
      description: values.description?.trim() || null,
      status: values.status,
      game_sort: values.game_sort,
    };

    setSubmitting(true);
    try {
      const res = editingRecord
        ? await updateGameCategory(editingRecord.game_id, payload)
        : await createGameCategory(payload);
      if (res.code === 200) {
        message.success(
          editingRecord ? "更新游戏分类成功" : "创建游戏分类成功"
        );
        closeFormModal();
        fetchList(page, pageSize, gameName, status);
      } else {
        message.error(res.message || "保存游戏分类失败");
      }
    } catch (error: any) {
      message.error(error?.response?.data?.message || "保存游戏分类失败");
    } finally {
      setSubmitting(false);
    }
  };

  // 弹窗打开后按 game_id 拉详情回填表单；cancelled 防止快速切换记录时旧响应覆盖新数据
  useEffect(() => {
    if (!formOpen || !editingRecord) return;
    let cancelled = false;

    const fetchDetail = async () => {
      setDetailLoading(true);
      try {
        const res = await getGameCategoryDetail(editingRecord.game_id);
        if (cancelled) return;
        if (res.code === 200 && res.data) {
          form.setFieldsValue({
            game_id: res.data.game_id,
            game_name: res.data.game_name,
            image: res.data.image ?? "",
            tags: res.data.tags ?? "",
            description: res.data.description ?? "",
            status: res.data.status,
            game_sort: res.data.game_sort,
          });
        } else {
          message.error(res.message || "获取游戏分类详情失败");
        }
      } catch (error: any) {
        if (!cancelled) {
          message.error(
            error?.response?.data?.message || "获取游戏分类详情失败"
          );
        }
      } finally {
        if (!cancelled) setDetailLoading(false);
      }
    };

    fetchDetail();
    return () => {
      cancelled = true;
    };
  }, [formOpen, editingRecord, form]);

  const columns: ColumnsType<GameCategoryItem> = [
    {
      title: "游戏ID",
      dataIndex: "game_id",
      width: 80,
    },
    {
      title: "游戏名称",
      dataIndex: "game_name",
      width: 160,
    },
    {
      title: "标签",
      dataIndex: "tags",
      width: 200,
      render: (tags: string | null) =>
        tags ? tags.split(",").map((tag) => <Tag key={tag}>{tag}</Tag>) : "-",
    },
    {
      title: "描述",
      dataIndex: "description",
      ellipsis: true,
      render: (text: string | null) => text || "-",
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
      title: "排序",
      dataIndex: "game_sort",
      width: 80,
    },
    {
      title: "操作",
      width: 140,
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
    <Card
      title="游戏分类"
      extra={
        <Space>
          <Input
            placeholder="游戏名称"
            allowClear
            value={gameNameInput}
            onChange={(e) => setGameNameInput(e.target.value)}
            onPressEnter={handleSearch}
            style={{ width: 200 }}
          />
          <Select
            placeholder="状态"
            allowClear
            options={STATUS_OPTIONS}
            value={statusInput}
            onChange={(value) => setStatusInput(value ?? null)}
            style={{ width: 120 }}
          />
          <Button type="primary" onClick={handleSearch}>
            查询
          </Button>
          <Button onClick={handleReset}>重置</Button>
          <Button type="primary" onClick={openCreateModal}>
            新增
          </Button>
        </Space>
      }
    >
      <Table<GameCategoryItem>
        rowKey="game_id"
        columns={columns}
        dataSource={data}
        loading={loading}
        onChange={handleTableChange}
        pagination={{
          current: page,
          pageSize,
          total,
          showSizeChanger: true,
          showTotal: (t) => `共 ${t} 条`,
        }}
      />
      <Modal
        title={
          editingRecord
            ? `编辑游戏分类 - ${editingRecord.game_name}`
            : "新增游戏分类"
        }
        open={formOpen}
        confirmLoading={submitting}
        onOk={handleFormSubmit}
        onCancel={closeFormModal}
        okText="保存"
        destroyOnClose
      >
        <Spin spinning={detailLoading}>
          <Form
            key={editingRecord?.game_id ?? "new"}
            form={form}
            layout="vertical"
            preserve={false}
            initialValues={{ status: 0, game_sort: 0 }}
          >
            {editingRecord && (
              <Form.Item label="游戏ID" name="game_id">
                <Input disabled />
              </Form.Item>
            )}
            <Form.Item
              label="游戏名称"
              name="game_name"
              rules={[
                { required: true, message: "请输入游戏名称" },
                { max: 50, message: "游戏名称不能超过 50 个字符" },
              ]}
            >
              <Input placeholder="游戏名称" maxLength={50} />
            </Form.Item>
            <Form.Item
              label="图片URL"
              name="image"
              rules={[{ max: 255, message: "图片URL不能超过 255 个字符" }]}
            >
              <Input placeholder="https://..." maxLength={255} />
            </Form.Item>
            <Form.Item
              label="标签"
              name="tags"
              rules={[{ max: 255, message: "标签不能超过 255 个字符" }]}
            >
              <Input placeholder="多个标签用英文逗号分隔" maxLength={255} />
            </Form.Item>
            <Form.Item
              label="描述"
              name="description"
              rules={[{ max: 255, message: "描述不能超过 255 个字符" }]}
            >
              <Input.TextArea placeholder="游戏描述" maxLength={255} rows={3} />
            </Form.Item>
            <Form.Item
              label="状态"
              name="status"
              rules={[{ required: true, message: "请选择状态" }]}
            >
              <Select options={STATUS_OPTIONS} placeholder="状态" />
            </Form.Item>
            <Form.Item
              label="排序"
              name="game_sort"
              rules={[{ required: true, message: "请输入排序值" }]}
            >
              <InputNumber min={0} precision={0} style={{ width: 120 }} />
            </Form.Item>
          </Form>
        </Spin>
      </Modal>
    </Card>
  );
};

export default List;
