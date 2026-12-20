import { useCallback, useEffect, useState } from "react";
import {
  Button,
  Card,
  Form,
  Image,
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
import { resolveFileUrl } from "@/config/common";
import {
  createServiceItem,
  deleteServiceItem,
  getServiceItemDetail,
  getServiceItemList,
  updateServiceItem,
} from "@/api/serviceItem";
import type { ServiceItemItem } from "@/types/serviceItem";

// 后端 status 字段：0 启用 1 停用
const STATUS_OPTIONS = [
  { value: 0, label: "启用" },
  { value: 1, label: "停用" },
];

interface ServiceItemFormValues {
  service_id: number;
  service_name: string;
  image?: string;
  description?: string;
  status: number;
  service_sort: number;
}

const List = () => {
  const [data, setData] = useState<ServiceItemItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [loading, setLoading] = useState(false);
  // 输入框/下拉的草稿值，点「查询」后才写入已生效的筛选条件
  const [serviceNameInput, setServiceNameInput] = useState("");
  const [statusInput, setStatusInput] = useState<number | null>(null);
  const [serviceName, setServiceName] = useState("");
  const [status, setStatus] = useState<number | null>(null);

  const [formOpen, setFormOpen] = useState(false);
  const [editingRecord, setEditingRecord] = useState<ServiceItemItem | null>(
    null
  );
  const [detailLoading, setDetailLoading] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [form] = Form.useForm<ServiceItemFormValues>();

  const fetchList = useCallback(
    async (
      page: number,
      pageSize: number,
      serviceName: string,
      status: number | null
    ) => {
      setLoading(true);
      try {
        const res = await getServiceItemList({
          page,
          page_size: pageSize,
          service_name: serviceName || null,
          status,
        });
        if (res.code === 200 && res.data) {
          setData(res.data.items);
          setTotal(res.data.total);
        } else {
          message.error(res.message || "获取服务项目列表失败");
        }
      } catch (error: any) {
        message.error(error?.response?.data?.message || "获取服务项目列表失败");
      } finally {
        setLoading(false);
      }
    },
    []
  );

  useEffect(() => {
    fetchList(page, pageSize, serviceName, status);
  }, [page, pageSize, serviceName, status, fetchList]);

  // 名称与状态两个条件同时提交，由后端 AND 组合查询
  const handleSearch = () => {
    setPage(1);
    setServiceName(serviceNameInput.trim());
    setStatus(statusInput);
  };

  const handleReset = () => {
    setServiceNameInput("");
    setStatusInput(null);
    setPage(1);
    setServiceName("");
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

  const openEditModal = (record: ServiceItemItem) => {
    setEditingRecord(record);
    setFormOpen(true);
  };

  // 点「确定」才真正调用删除接口；Modal 关闭时 promise 被取消则不请求
  const handleDelete = async (record: ServiceItemItem) => {
    try {
      const res = await deleteServiceItem(record.service_id);
      if (res.code === 200) {
        message.success("删除服务项目成功");
        fetchList(page, pageSize, serviceName, status);
      } else {
        message.error(res.message || "删除服务项目失败");
      }
    } catch (error: any) {
      message.error(error?.response?.data?.message || "删除服务项目失败");
    }
  };

  const confirmDelete = (record: ServiceItemItem) => {
    Modal.confirm({
      title: "是否确定删除",
      content: `确定删除服务项目「${record.service_name}」吗？删除后不可恢复。`,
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
    let values: ServiceItemFormValues;
    try {
      values = await form.validateFields();
    } catch {
      // 表单校验未通过，antd 已在字段上显示错误
      return;
    }

    const payload = {
      service_name: values.service_name.trim(),
      image: values.image?.trim() || null,
      description: values.description?.trim() || null,
      status: values.status,
      service_sort: values.service_sort,
    };

    setSubmitting(true);
    try {
      const res = editingRecord
        ? await updateServiceItem(editingRecord.service_id, payload)
        : await createServiceItem(payload);
      if (res.code === 200) {
        message.success(
          editingRecord ? "更新服务项目成功" : "创建服务项目成功"
        );
        closeFormModal();
        fetchList(page, pageSize, serviceName, status);
      } else {
        message.error(res.message || "保存服务项目失败");
      }
    } catch (error: any) {
      message.error(error?.response?.data?.message || "保存服务项目失败");
    } finally {
      setSubmitting(false);
    }
  };

  // 弹窗打开后按 service_id 拉详情回填表单；cancelled 防止快速切换记录时旧响应覆盖新数据
  useEffect(() => {
    if (!formOpen || !editingRecord) return;
    let cancelled = false;

    const fetchDetail = async () => {
      setDetailLoading(true);
      try {
        const res = await getServiceItemDetail(editingRecord.service_id);
        if (cancelled) return;
        if (res.code === 200 && res.data) {
          form.setFieldsValue({
            service_id: res.data.service_id,
            service_name: res.data.service_name,
            image: res.data.image ?? "",
            description: res.data.description ?? "",
            status: res.data.status,
            service_sort: res.data.service_sort,
          });
        } else {
          message.error(res.message || "获取服务项目详情失败");
        }
      } catch (error: any) {
        if (!cancelled) {
          message.error(
            error?.response?.data?.message || "获取服务项目详情失败"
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

  const columns: ColumnsType<ServiceItemItem> = [
    {
      title: "服务ID",
      dataIndex: "service_id",
      width: 80,
    },
    {
      title: "图片",
      dataIndex: "image",
      width: 90,
      render: (url: string | null) =>
        url ? <Image width={48} src={resolveFileUrl(url)} /> : "-",
    },
    {
      title: "服务名称",
      dataIndex: "service_name",
      width: 160,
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
      dataIndex: "service_sort",
      width: 80,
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
      title="服务项目"
      extra={
        <Space>
          <Input
            placeholder="服务名称"
            allowClear
            value={serviceNameInput}
            onChange={(e) => setServiceNameInput(e.target.value)}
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
      <Table<ServiceItemItem>
        rowKey="service_id"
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
            ? `编辑服务项目 - ${editingRecord.service_name}`
            : "新增服务项目"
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
            key={editingRecord?.service_id ?? "new"}
            form={form}
            layout="vertical"
            preserve={false}
            initialValues={{ status: 0, service_sort: 0 }}
          >
            {editingRecord && (
              <Form.Item label="服务ID" name="service_id">
                <Input disabled />
              </Form.Item>
            )}
            <Form.Item
              label="服务名称"
              name="service_name"
              rules={[
                { required: true, message: "请输入服务名称" },
                { max: 50, message: "服务名称不能超过 50 个字符" },
              ]}
            >
              <Input placeholder="服务名称" maxLength={50} />
            </Form.Item>
            <Form.Item
              label="图片URL"
              name="image"
              rules={[{ max: 255, message: "图片URL不能超过 255 个字符" }]}
            >
              <Input placeholder="https://..." maxLength={255} />
            </Form.Item>
            <Form.Item
              label="描述"
              name="description"
              rules={[{ max: 255, message: "描述不能超过 255 个字符" }]}
            >
              <Input.TextArea placeholder="服务描述" maxLength={255} rows={3} />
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
              name="service_sort"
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
