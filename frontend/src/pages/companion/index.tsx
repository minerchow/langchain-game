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
import { deleteCompanion, getCompanionList } from "@/api/companion";
import { getGameCategoryList } from "@/api/gameCategory";
import { AVATAR_FALLBACK, resolveFileUrl } from "@/config/common";
import type { CompanionItem } from "@/types/companion";
import type { GameCategoryItem } from "@/types/gameCategory";
import CompanionCreateModal from "./createModal";

// 头像加载失败时的兜底图（public/avatar-fallback.svg）
// 后端 status 字段：0 启用 1 停用
const STATUS_OPTIONS = [
  { value: 0, label: "启用" },
  { value: 1, label: "停用" },
];
// 后端 gender 字段：0 男 1 女
const GENDER_OPTIONS = [
  { value: 0, label: "男" },
  { value: 1, label: "女" },
];
const CERTIFIED_OPTIONS = [
  { value: 0, label: "未认证" },
  { value: 1, label: "已认证" },
];

const List = () => {
  const [data, setData] = useState<CompanionItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [loading, setLoading] = useState(false);
  // 输入框/下拉的草稿值，点「查询」后才写入已生效的筛选条件
  const [nickNameInput, setNickNameInput] = useState("");
  const [cityInput, setCityInput] = useState("");
  const [genderInput, setGenderInput] = useState<number | null>(null);
  const [gameIdInput, setGameIdInput] = useState<number | null>(null);
  const [certifiedInput, setCertifiedInput] = useState<number | null>(null);
  const [statusInput, setStatusInput] = useState<number | null>(null);
  const [nickName, setNickName] = useState("");
  const [city, setCity] = useState("");
  const [gender, setGender] = useState<number | null>(null);
  const [gameId, setGameId] = useState<number | null>(null);
  const [certified, setCertified] = useState<number | null>(null);
  const [status, setStatus] = useState<number | null>(null);
  // 游戏分类过滤下拉的选项
  const [gameOptions, setGameOptions] = useState<GameCategoryItem[]>([]);
  // 创建/编辑陪玩师弹窗；editingRecord 非空表示编辑模式
  const [createOpen, setCreateOpen] = useState(false);
  const [editingRecord, setEditingRecord] = useState<CompanionItem | null>(
    null
  );

  const closeCreateModal = () => {
    setCreateOpen(false);
    setEditingRecord(null);
  };

  const openEditModal = (record: CompanionItem) => {
    setEditingRecord(record);
    setCreateOpen(true);
  };

  // 点「确定」才真正调用删除接口；Modal 关闭时 promise 被取消则不请求
  const handleDelete = async (record: CompanionItem) => {
    try {
      const res = await deleteCompanion(record.companion_id);
      if (res.code === 200) {
        message.success("删除陪玩师成功");
        fetchList(
          page,
          pageSize,
          nickName,
          city,
          gender,
          gameId,
          certified,
          status
        );
      } else {
        message.error(res.message || "删除陪玩师失败");
      }
    } catch (error: any) {
      message.error(error?.response?.data?.message || "删除陪玩师失败");
    }
  };

  const confirmDelete = (record: CompanionItem) => {
    Modal.confirm({
      title: "是否确定删除",
      content: `确定删除陪玩师「${record.nick_name}」吗？删除后不可恢复。`,
      okText: "确定",
      cancelText: "取消",
      okButtonProps: { danger: true },
      onOk: () => handleDelete(record),
    });
  };

  // 过滤下拉只需要一份启用的游戏分类，进页面拉一次
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const res = await getGameCategoryList({ page: 1, page_size: 100 });
        if (!cancelled && res.code === 200 && res.data) {
          setGameOptions(res.data.items.filter((item) => item.status === 0));
        }
      } catch {
        // 下拉选项加载失败不阻塞列表，仅下拉为空
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const fetchList = useCallback(
    async (
      page: number,
      pageSize: number,
      nickName: string,
      city: string,
      gender: number | null,
      gameId: number | null,
      certified: number | null,
      status: number | null
    ) => {
      setLoading(true);
      try {
        const res = await getCompanionList({
          page,
          page_size: pageSize,
          nick_name: nickName || null,
          city: city || null,
          gender,
          game_id: gameId,
          certified,
          status,
        });
        if (res.code === 200 && res.data) {
          setData(res.data.items);
          setTotal(res.data.total);
        } else {
          message.error(res.message || "获取陪玩师列表失败");
        }
      } catch (error: any) {
        message.error(error?.response?.data?.message || "获取陪玩师列表失败");
      } finally {
        setLoading(false);
      }
    },
    []
  );

  useEffect(() => {
    fetchList(
      page,
      pageSize,
      nickName,
      city,
      gender,
      gameId,
      certified,
      status
    );
  }, [
    page,
    pageSize,
    nickName,
    city,
    gender,
    gameId,
    certified,
    status,
    fetchList,
  ]);

  // 所有条件同时提交，由后端 AND 组合查询
  const handleSearch = () => {
    setPage(1);
    setNickName(nickNameInput.trim());
    setCity(cityInput.trim());
    setGender(genderInput);
    setGameId(gameIdInput);
    setCertified(certifiedInput);
    setStatus(statusInput);
  };

  const handleReset = () => {
    setNickNameInput("");
    setCityInput("");
    setGenderInput(null);
    setGameIdInput(null);
    setCertifiedInput(null);
    setStatusInput(null);
    setPage(1);
    setNickName("");
    setCity("");
    setGender(null);
    setGameId(null);
    setCertified(null);
    setStatus(null);
  };

  const handleTableChange = (pagination: TablePaginationConfig) => {
    setPage(pagination.current || 1);
    setPageSize(pagination.pageSize || 10);
  };

  const columns: ColumnsType<CompanionItem> = [
    {
      title: "ID",
      dataIndex: "companion_id",
      width: 70,
    },
    {
      title: "头像",
      dataIndex: "avatar",
      width: 90,
      render: (url: string | null) =>
        url ? (
          <Image
            width={48}
            src={resolveFileUrl(url)}
            fallback={AVATAR_FALLBACK}
          />
        ) : (
          "-"
        ),
    },
    {
      title: "昵称",
      dataIndex: "nick_name",
      width: 120,
    },
    {
      title: "关联账号",
      dataIndex: "user_name",
      width: 120,
      render: (name: string | null, record) =>
        name ? `${name} (#${record.user_id})` : "-",
    },
    {
      title: "性别",
      dataIndex: "gender",
      width: 70,
      render: (gender: number) =>
        gender === 0 ? (
          <Tag color="blue">男</Tag>
        ) : (
          <Tag color="magenta">女</Tag>
        ),
    },
    {
      title: "年龄",
      dataIndex: "age",
      width: 70,
      render: (age: number | null) => age ?? "-",
    },
    {
      title: "城市",
      dataIndex: "city",
      width: 90,
      render: (city: string | null) => city || "-",
    },
    {
      title: "声线",
      dataIndex: "voice",
      width: 110,
      render: (voice: string | null) => voice || "-",
    },
    {
      title: "起步价",
      dataIndex: "price",
      width: 100,
      render: (price: number | null) =>
        price != null ? `¥${price}/小时` : "-",
    },
    {
      title: "主游戏",
      width: 170,
      render: (_, record) => {
        const name = record.main_game_name;
        const rank = record.main_rank;
        if (!name && !rank) return "-";
        return (
          <Tag color="geekblue">{name ? `${name} · ${rank ?? ""}` : rank}</Tag>
        );
      },
    },
    {
      title: "会玩的游戏",
      dataIndex: "games",
      width: 260,
      render: (_, record) => {
        if (!record.games?.length) return "-";
        return record.games.map((game) => (
          <Tag key={game.game_id}>
            {game.game_name}
            {game.game_rank ? ` · ${game.game_rank}` : ""}
          </Tag>
        ));
      },
    },
    {
      title: "服务项目",
      dataIndex: "services",
      width: 240,
      render: (_, record) => {
        if (!record.services?.length) return "-";
        return record.services.map((service) => (
          <div key={service.service_id}>
            {service.service_name}
            <span style={{ marginLeft: 6, color: "#fa8c16" }}>
              ¥{service.price}
            </span>
          </div>
        ));
      },
    },
    {
      title: "标签",
      dataIndex: "tags",
      width: 200,
      render: (tags: string | null) =>
        tags
          ? tags.split(",").map((tag) => <Tag key={tag}>{tag.trim()}</Tag>)
          : "-",
    },
    {
      title: "认证",
      dataIndex: "certified",
      width: 90,
      render: (certified: number) =>
        certified === 1 ? (
          <Tag color="gold">已认证</Tag>
        ) : (
          <Tag color="default">未认证</Tag>
        ),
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
    <Card title="陪玩师列表">
      <Space wrap style={{ marginBottom: 16 }}>
        <Input
          placeholder="昵称"
          allowClear
          value={nickNameInput}
          onChange={(e) => setNickNameInput(e.target.value)}
          onPressEnter={handleSearch}
          style={{ width: 160 }}
        />
        <Input
          placeholder="城市"
          allowClear
          value={cityInput}
          onChange={(e) => setCityInput(e.target.value)}
          onPressEnter={handleSearch}
          style={{ width: 140 }}
        />
        <Select
          placeholder="性别"
          allowClear
          options={GENDER_OPTIONS}
          value={genderInput}
          onChange={(value) => setGenderInput(value ?? null)}
          style={{ width: 100 }}
        />
        <Select
          placeholder="会玩的游戏"
          allowClear
          showSearch
          optionFilterProp="label"
          options={gameOptions.map((game) => ({
            value: game.game_id,
            label: game.game_name,
          }))}
          value={gameIdInput}
          onChange={(value) => setGameIdInput(value ?? null)}
          style={{ width: 150 }}
        />
        <Select
          placeholder="认证"
          allowClear
          options={CERTIFIED_OPTIONS}
          value={certifiedInput}
          onChange={(value) => setCertifiedInput(value ?? null)}
          style={{ width: 110 }}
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
      <Table<CompanionItem>
        rowKey="companion_id"
        columns={columns}
        dataSource={data}
        loading={loading}
        onChange={handleTableChange}
        scroll={{ x: 1600 }}
        pagination={{
          current: page,
          pageSize,
          total,
          showSizeChanger: true,
          showTotal: (t) => `共 ${t} 条`,
        }}
      />
      <CompanionCreateModal
        open={createOpen}
        editing={editingRecord}
        onClose={closeCreateModal}
        onSaved={() =>
          fetchList(
            page,
            pageSize,
            nickName,
            city,
            gender,
            gameId,
            certified,
            status
          )
        }
      />
    </Card>
  );
};

export default List;
