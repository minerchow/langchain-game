import { useCallback, useEffect, useState } from "react";
import {
  Button,
  Card,
  DatePicker,
  Input,
  InputNumber,
  Modal,
  Select,
  Space,
  Table,
  Tag,
  message,
} from "antd";
import type { ColumnsType, TablePaginationConfig } from "antd/es/table";
import {
  cancelBooking,
  getBookingManageList,
  updateBookingStatus,
} from "@/api/booking";
import type { BookingItem } from "@/types/booking";

// 后端 status：0待确认 1已确认 2已完成 3已取消 4已拒绝
const STATUS_OPTIONS = [
  { value: 0, label: "待确认" },
  { value: 1, label: "已确认" },
  { value: 2, label: "已完成" },
  { value: 3, label: "已取消" },
  { value: 4, label: "已拒绝" },
];

const STATUS_TAG: Record<number, { color: string; text: string }> = {
  0: { color: "processing", text: "待确认" },
  1: { color: "success", text: "已确认" },
  2: { color: "green", text: "已完成" },
  3: { color: "default", text: "已取消" },
  4: { color: "error", text: "已拒绝" },
};

// 需要填写原因的弹内动作：拒绝 / 取消
interface ReasonAction {
  title: string;
  requireReason: boolean;
  run: (reason: string | null) => Promise<{ code: number; message: string }>;
}

interface FilterState {
  booking_no: string;
  status: number | null;
  companion_id: number | null;
  start_date: string | null;
  end_date: string | null;
}

const List = () => {
  const [data, setData] = useState<BookingItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [loading, setLoading] = useState(false);

  // 草稿值与已生效筛选条件分离，点「查询」才提交
  const [bookingNoInput, setBookingNoInput] = useState("");
  const [statusInput, setStatusInput] = useState<number | null>(null);
  const [companionInput, setCompanionInput] = useState<number | null>(null);
  // 非受控 RangePicker：只取 dateStrings，重置时靠 key 重挂载清空
  const [rangeStrings, setRangeStrings] = useState<[string, string]>(["", ""]);
  const [pickerKey, setPickerKey] = useState(0);
  const [filters, setFilters] = useState<FilterState>({
    booking_no: "",
    status: null,
    companion_id: null,
    start_date: null,
    end_date: null,
  });

  const [reasonAction, setReasonAction] = useState<ReasonAction | null>(null);
  const [reason, setReason] = useState("");
  const [acting, setActing] = useState(false);

  const fetchList = useCallback(
    async (page: number, pageSize: number, filters: FilterState) => {
      setLoading(true);
      try {
        const res = await getBookingManageList({
          page,
          page_size: pageSize,
          booking_no: filters.booking_no || null,
          status: filters.status,
          companion_id: filters.companion_id,
          start_date: filters.start_date,
          end_date: filters.end_date,
        });
        if (res.code === 200 && res.data) {
          setData(res.data.items);
          setTotal(res.data.total);
        } else {
          message.error(res.message || "获取预约列表失败");
        }
      } catch (error: any) {
        message.error(error?.response?.data?.message || "获取预约列表失败");
      } finally {
        setLoading(false);
      }
    },
    []
  );

  useEffect(() => {
    fetchList(page, pageSize, filters);
  }, [page, pageSize, filters, fetchList]);

  const handleSearch = () => {
    setPage(1);
    setFilters({
      booking_no: bookingNoInput.trim(),
      status: statusInput,
      companion_id: companionInput,
      start_date: rangeStrings[0] || null,
      end_date: rangeStrings[1] || null,
    });
  };

  const handleReset = () => {
    setBookingNoInput("");
    setStatusInput(null);
    setCompanionInput(null);
    setRangeStrings(["", ""]);
    setPickerKey((key) => key + 1);
    setPage(1);
    setFilters({
      booking_no: "",
      status: null,
      companion_id: null,
      start_date: null,
      end_date: null,
    });
  };

  const handleTableChange = (pagination: TablePaginationConfig) => {
    setPage(pagination.current || 1);
    setPageSize(pagination.pageSize || 10);
  };

  const runAction = async (
    action: string,
    run: () => Promise<{ code: number; message: string }>
  ) => {
    setActing(true);
    try {
      const res = await run();
      if (res.code === 200) {
        message.success(`${action}成功`);
        fetchList(page, pageSize, filters);
      } else {
        message.error(res.message || `${action}失败`);
      }
    } catch (error: any) {
      message.error(error?.response?.data?.message || `${action}失败`);
    } finally {
      setActing(false);
    }
  };

  // 确认/完成直接执行；拒绝/取消先弹原因框
  const handleConfirm = (record: BookingItem) =>
    runAction("确认", () =>
      updateBookingStatus(record.booking_id, { status: 1 })
    );

  const handleComplete = (record: BookingItem) =>
    runAction("完成", () =>
      updateBookingStatus(record.booking_id, { status: 2 })
    );

  const openReject = (record: BookingItem) => {
    setReason("");
    setReasonAction({
      title: `拒绝预约 - ${record.booking_no}`,
      requireReason: true,
      run: (r) =>
        updateBookingStatus(record.booking_id, {
          status: 4,
          cancel_reason: r ?? undefined,
        }),
    });
  };

  const openCancel = (record: BookingItem) => {
    setReason("");
    setReasonAction({
      title: `取消预约 - ${record.booking_no}`,
      // 已确认单取消必填原因（与后端校验一致）
      requireReason: record.status === 1,
      run: (r) =>
        cancelBooking(record.booking_id, { cancel_reason: r ?? undefined }),
    });
  };

  const handleReasonOk = async () => {
    if (!reasonAction) return;
    const text = reason.trim();
    if (reasonAction.requireReason && !text) {
      message.warning("请填写原因");
      return;
    }
    const action = reasonAction;
    setActing(true);
    try {
      const res = await action.run(text || null);
      if (res.code === 200) {
        message.success("操作成功");
        setReasonAction(null);
        fetchList(page, pageSize, filters);
      } else {
        message.error(res.message || "操作失败");
      }
    } catch (error: any) {
      message.error(error?.response?.data?.message || "操作失败");
    } finally {
      setActing(false);
    }
  };

  const columns: ColumnsType<BookingItem> = [
    { title: "单号", dataIndex: "booking_no", width: 170 },
    {
      title: "下单用户",
      dataIndex: "user_name",
      width: 120,
      render: (text: string | null, record) => text || `#${record.user_id}`,
    },
    {
      title: "陪玩师",
      dataIndex: "companion_name",
      width: 120,
      render: (text: string | null, record) => (
        <span>
          {text || `#${record.companion_id}`}
          <span style={{ color: "#9aa1ab", fontSize: 12 }}>
            （服务#{record.service_id}）
          </span>
        </span>
      ),
    },
    { title: "服务", dataIndex: "service_name", width: 120 },
    {
      title: "预约时间",
      width: 190,
      render: (_, record) =>
        `${record.booking_date} ${record.start_time.slice(0, 5)} 起 ${record.hours}小时`,
    },
    {
      title: "金额(元)",
      dataIndex: "total_amount",
      width: 90,
      render: (value: number) => `¥${value}`,
    },
    {
      title: "状态",
      dataIndex: "status",
      width: 90,
      render: (status: number) => {
        const tag = STATUS_TAG[status];
        return <Tag color={tag?.color}>{tag?.text ?? status}</Tag>;
      },
    },
    {
      title: "取消/拒绝原因",
      dataIndex: "cancel_reason",
      width: 160,
      ellipsis: true,
      render: (text: string | null) => text || "-",
    },
    {
      title: "创建时间",
      dataIndex: "created_at",
      width: 170,
      render: (text: string) => new Date(text).toLocaleString(),
    },
    {
      title: "操作",
      width: 190,
      render: (_, record) => (
        <>
          {record.status === 0 && (
            <>
              <Button
                type="link"
                size="small"
                loading={acting}
                onClick={() => handleConfirm(record)}
              >
                确认
              </Button>
              <Button
                type="link"
                size="small"
                danger
                onClick={() => openReject(record)}
              >
                拒绝
              </Button>
              <Button
                type="link"
                size="small"
                onClick={() => openCancel(record)}
              >
                取消
              </Button>
            </>
          )}
          {record.status === 1 && (
            <>
              <Button
                type="link"
                size="small"
                loading={acting}
                onClick={() => handleComplete(record)}
              >
                完成
              </Button>
              <Button
                type="link"
                size="small"
                danger
                onClick={() => openCancel(record)}
              >
                取消
              </Button>
            </>
          )}
        </>
      ),
    },
  ];

  return (
    <Card
      title="预约管理"
      extra={
        <Space wrap>
          <Input
            placeholder="单号"
            allowClear
            value={bookingNoInput}
            onChange={(e) => setBookingNoInput(e.target.value)}
            onPressEnter={handleSearch}
            style={{ width: 170 }}
          />
          <Select
            placeholder="状态"
            allowClear
            options={STATUS_OPTIONS}
            value={statusInput}
            onChange={(value) => setStatusInput(value ?? null)}
            style={{ width: 110 }}
          />
          <InputNumber
            placeholder="陪玩师ID"
            min={1}
            precision={0}
            value={companionInput}
            onChange={(value) => setCompanionInput(value ?? null)}
            style={{ width: 110 }}
          />
          <DatePicker.RangePicker
            key={pickerKey}
            allowEmpty={[true, true]}
            onChange={(_, dateStrings) =>
              setRangeStrings([dateStrings[0], dateStrings[1]])
            }
          />
          <Button type="primary" onClick={handleSearch}>
            查询
          </Button>
          <Button onClick={handleReset}>重置</Button>
        </Space>
      }
    >
      <Table<BookingItem>
        rowKey="booking_id"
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
        scroll={{ x: 1300 }}
      />
      <Modal
        title={reasonAction?.title}
        open={!!reasonAction}
        confirmLoading={acting}
        onOk={handleReasonOk}
        onCancel={() => setReasonAction(null)}
        okText="确定"
        destroyOnClose
      >
        <Input.TextArea
          rows={3}
          maxLength={255}
          showCount
          placeholder={
            reasonAction?.requireReason ? "原因（必填）" : "原因（选填）"
          }
          value={reason}
          onChange={(e) => setReason(e.target.value)}
        />
      </Modal>
    </Card>
  );
};

export default List;
