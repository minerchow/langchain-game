import { useCallback, useEffect, useState } from "react";
import {
  Button,
  Card,
  Col,
  DatePicker,
  Input,
  InputNumber,
  Row,
  Select,
  Space,
  Table,
  Tag,
  message,
} from "antd";
import type { ColumnsType, TablePaginationConfig } from "antd/es/table";
import { getOrderManageList, getOrderStats } from "@/api/order";
import type { OrderItem, OrderStats } from "@/types/order";

// 后端 status：0待支付 1已支付 2已关闭 3已退款
const STATUS_OPTIONS = [
  { value: 0, label: "待支付" },
  { value: 1, label: "已支付" },
  { value: 2, label: "已关闭" },
  { value: 3, label: "已退款" },
];

const STATUS_TAG: Record<number, { color: string; text: string }> = {
  0: { color: "processing", text: "待支付" },
  1: { color: "success", text: "已支付" },
  2: { color: "default", text: "已关闭" },
  3: { color: "error", text: "已退款" },
};

interface FilterState {
  order_no: string;
  status: number | null;
  user_id: number | null;
  start_date: string | null;
  end_date: string | null;
}

const OrderList = () => {
  const [data, setData] = useState<OrderItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [loading, setLoading] = useState(false);
  const [stats, setStats] = useState<OrderStats | null>(null);

  // 草稿值与已生效筛选条件分离，点「查询」才提交
  const [orderNoInput, setOrderNoInput] = useState("");
  const [statusInput, setStatusInput] = useState<number | null>(null);
  const [userInput, setUserInput] = useState<number | null>(null);
  // 非受控 RangePicker：只取 dateStrings，重置时靠 key 重挂载清空
  const [rangeStrings, setRangeStrings] = useState<[string, string]>(["", ""]);
  const [pickerKey, setPickerKey] = useState(0);
  const [filters, setFilters] = useState<FilterState>({
    order_no: "",
    status: null,
    user_id: null,
    start_date: null,
    end_date: null,
  });

  const fetchList = useCallback(
    async (page: number, pageSize: number, filters: FilterState) => {
      setLoading(true);
      try {
        const res = await getOrderManageList({
          page,
          page_size: pageSize,
          order_no: filters.order_no || null,
          status: filters.status,
          user_id: filters.user_id,
          start_date: filters.start_date,
          end_date: filters.end_date,
        });
        if (res.code === 200 && res.data) {
          setData(res.data.items);
          setTotal(res.data.total);
        } else {
          message.error(res.message || "获取订单列表失败");
        }
      } catch (error: any) {
        message.error(error?.response?.data?.message || "获取订单列表失败");
      } finally {
        setLoading(false);
      }
    },
    []
  );

  const fetchStats = useCallback(async () => {
    try {
      const res = await getOrderStats();
      if (res.code === 200 && res.data) {
        setStats(res.data);
      }
    } catch {
      // 统计失败不阻塞列表
    }
  }, []);

  useEffect(() => {
    fetchList(page, pageSize, filters);
  }, [page, pageSize, filters, fetchList]);

  useEffect(() => {
    fetchStats();
  }, [fetchStats]);

  const handleSearch = () => {
    setPage(1);
    setFilters({
      order_no: orderNoInput.trim(),
      status: statusInput,
      user_id: userInput,
      start_date: rangeStrings[0] || null,
      end_date: rangeStrings[1] || null,
    });
  };

  const handleReset = () => {
    setOrderNoInput("");
    setStatusInput(null);
    setUserInput(null);
    setRangeStrings(["", ""]);
    setPickerKey((key) => key + 1);
    setPage(1);
    setFilters({
      order_no: "",
      status: null,
      user_id: null,
      start_date: null,
      end_date: null,
    });
  };

  const handleTableChange = (pagination: TablePaginationConfig) => {
    setPage(pagination.current || 1);
    setPageSize(pagination.pageSize || 10);
  };

  const columns: ColumnsType<OrderItem> = [
    { title: "订单号", dataIndex: "order_no", width: 220 },
    {
      title: "下单用户",
      dataIndex: "user_name",
      width: 120,
      render: (text: string | null, record) => text || `#${record.user_id}`,
    },
    {
      title: "关联预约",
      dataIndex: "booking_no",
      width: 190,
      render: (text: string | null, record) => text || `#${record.booking_id}`,
    },
    { title: "金额(元)", dataIndex: "amount", width: 100 },
    {
      title: "状态",
      dataIndex: "status",
      width: 90,
      render: (status: number) => {
        const tag = STATUS_TAG[status] || {
          color: "default",
          text: String(status),
        };
        return <Tag color={tag.color}>{tag.text}</Tag>;
      },
    },
    {
      title: "支付时间",
      dataIndex: "pay_time",
      width: 170,
      render: (text: string | null) => text || "-",
    },
    {
      title: "创建时间",
      dataIndex: "created_at",
      width: 170,
      render: (text: string) => text?.replace("T", " ").slice(0, 19),
    },
    {
      title: "关闭原因",
      dataIndex: "close_reason",
      width: 180,
      render: (text: string | null) =>
        text ? (
          <span style={{ color: "#9aa1ab", fontSize: 12 }}>{text}</span>
        ) : (
          "-"
        ),
    },
  ];

  return (
    <div style={{ padding: 24 }}>
      <Row gutter={16} style={{ marginBottom: 16 }}>
        <Col span={6}>
          <Card size="small" title="累计支付金额">
            {stats ? `${stats.total_paid_amount} 元` : "-"}
          </Card>
        </Col>
        <Col span={6}>
          <Card size="small" title="今日支付金额">
            {stats ? `${stats.today_paid_amount} 元` : "-"}
          </Card>
        </Col>
        <Col span={6}>
          <Card size="small" title="累计支付订单">
            {stats?.total_paid_orders ?? "-"} 单
          </Card>
        </Col>
        <Col span={6}>
          <Card size="small" title="待支付订单">
            {stats?.pending_orders ?? "-"} 单
          </Card>
        </Col>
      </Row>

      <Card>
        <Space wrap style={{ marginBottom: 16 }}>
          <Input
            placeholder="订单号"
            value={orderNoInput}
            onChange={(e) => setOrderNoInput(e.target.value)}
            style={{ width: 200 }}
            allowClear
          />
          <Select
            placeholder="状态"
            value={statusInput}
            onChange={(v) => setStatusInput(v)}
            options={STATUS_OPTIONS}
            allowClear
            style={{ width: 120 }}
          />
          <InputNumber
            placeholder="下单用户ID"
            value={userInput}
            onChange={(v) => setUserInput(v ?? null)}
            min={1}
            style={{ width: 140 }}
          />
          <DatePicker.RangePicker
            key={pickerKey}
            onChange={(_, dateStrings) =>
              setRangeStrings(dateStrings as [string, string])
            }
          />
          <Button type="primary" onClick={handleSearch}>
            查询
          </Button>
          <Button onClick={handleReset}>重置</Button>
        </Space>

        <Table
          rowKey="order_id"
          columns={columns}
          dataSource={data}
          loading={loading}
          pagination={{
            current: page,
            pageSize,
            total,
            showSizeChanger: true,
            showTotal: (t) => `共 ${t} 条`,
          }}
          onChange={handleTableChange}
          scroll={{ x: 1100 }}
        />
      </Card>
    </div>
  );
};

export default OrderList;
