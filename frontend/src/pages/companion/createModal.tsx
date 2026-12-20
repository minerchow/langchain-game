import { useEffect, useState } from "react";
import {
  Button,
  Form,
  Image,
  Input,
  InputNumber,
  Modal,
  Radio,
  Select,
  Tag,
  Upload,
  message,
} from "antd";
import type { UploadFile } from "antd/es/upload/interface";
import { createCompanion, updateCompanion } from "@/api/companion";
import { uploadFile } from "@/api/upload";
import { getGameCategoryList } from "@/api/gameCategory";
import { getServiceItemList } from "@/api/serviceItem";
import { getUserList } from "@/api/user";
import { AVATAR_FALLBACK, resolveFileUrl } from "@/config/common";
import type { CompanionItem } from "@/types/companion";
import type { GameCategoryItem } from "@/types/gameCategory";
import type { ServiceItemItem } from "@/types/serviceItem";
import type { UserInfo } from "@/types/user";

// 后端 gender 字段：0 男 1 女
const GENDER_OPTIONS = [
  { value: 0, label: "男" },
  { value: 1, label: "女" },
];
// 后端 certified 字段：0 未认证 1 已认证
const CERTIFIED_OPTIONS = [
  { value: 1, label: "已认证" },
  { value: 0, label: "未认证" },
];
// 后端 status 字段：0 启用 1 停用
const STATUS_OPTIONS = [
  { value: 0, label: "启用" },
  { value: 1, label: "停用" },
];

const AVATAR_ACCEPT = ["image/png", "image/jpeg"];
const AVATAR_MAX_MB = 5;

export interface CompanionGameFormValue {
  game_id: number;
  game_rank?: string;
}

export interface CompanionServiceFormValue {
  service_id: number;
  price?: number;
  description?: string;
}

interface CompanionFormValues {
  nick_name: string;
  user_id?: number;
  gender: number;
  age?: number;
  city?: string;
  voice?: string;
  price?: number;
  certified: number;
  status: number;
  tags?: string;
  intro?: string;
  avatar?: UploadFile[];
  games?: CompanionGameFormValue[];
  services?: CompanionServiceFormValue[];
}

interface CompanionCreateModalProps {
  open: boolean;
  onClose: () => void;
  // 保存（创建/更新）成功后回调（列表页用于刷新列表）
  onSaved?: () => void;
  // 编辑目标；null 表示创建模式
  editing?: CompanionItem | null;
}

// 上传组件受控取值：把 antd 的 onChange 事件转成 fileList
const normFile = (e: { fileList?: UploadFile[] } | UploadFile[]) => {
  if (Array.isArray(e)) return e;
  return e?.fileList;
};

const CreateModal = ({
  open,
  onClose,
  onSaved,
  editing,
}: CompanionCreateModalProps) => {
  const [form] = Form.useForm<CompanionFormValues>();
  // 擅长游戏/服务项目下拉选项，弹窗打开时拉取一次启用的数据
  const [gameOptions, setGameOptions] = useState<GameCategoryItem[]>([]);
  const [serviceOptions, setServiceOptions] = useState<ServiceItemItem[]>([]);
  // 关联账号下拉选项：仅未绑定陪玩师的用户（is_companion=false）
  const [userOptions, setUserOptions] = useState<UserInfo[]>([]);
  const [submitting, setSubmitting] = useState(false);

  // destroyOnClose 只销毁 DOM，useForm store 中的值会残留，
  // 每次打开时重置表单：创建模式回到初始值，编辑模式用列表行数据回填
  useEffect(() => {
    if (!open) return;
    form.resetFields();
    if (!editing) return;
    form.setFieldsValue({
      nick_name: editing.nick_name,
      gender: editing.gender,
      age: editing.age ?? undefined,
      city: editing.city ?? undefined,
      voice: editing.voice ?? undefined,
      price: editing.price ?? undefined,
      certified: editing.certified,
      status: editing.status,
      tags: editing.tags ?? undefined,
      intro: editing.intro ?? undefined,
      user_id: editing.user_id ?? undefined,
      // 已有头像转成 fileList 展示；未上传过则为空。
      // response.url 存库里的原始相对路径：未更换头像时提交沿用该值，
      // 避免生产环境把 resolveFileUrl 拼接出的绝对地址写回数据库
      avatar: editing.avatar
        ? [
            {
              uid: `avatar-${editing.companion_id}`,
              name: editing.avatar.split("/").pop() || "avatar",
              status: "done" as const,
              url: resolveFileUrl(editing.avatar),
              response: { url: editing.avatar },
            },
          ]
        : [],
      games: editing.games.length
        ? editing.games.map((game) => ({
            game_id: game.game_id,
            game_rank: game.game_rank ?? "",
          }))
        : [{}],
      services: editing.services.map((service) => ({
        service_id: service.service_id,
        price: service.price,
        description: service.description ?? "",
      })),
    });
  }, [open, editing, form]);

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    (async () => {
      try {
        const [gameRes, serviceRes, userRes] = await Promise.all([
          getGameCategoryList({ page: 1, page_size: 100 }),
          getServiceItemList({ page: 1, page_size: 100 }),
          getUserList({ page: 1, page_size: 200 }),
        ]);
        if (cancelled) return;
        if (gameRes.code === 200 && gameRes.data) {
          setGameOptions(
            gameRes.data.items.filter((item) => item.status === 0)
          );
        }
        if (serviceRes.code === 200 && serviceRes.data) {
          setServiceOptions(
            serviceRes.data.items.filter((item) => item.status === 0)
          );
        }
        if (userRes.code === 200 && userRes.data) {
          setUserOptions(
            userRes.data.items.filter((item) => !item.is_companion)
          );
        }
      } catch {
        // 下拉选项加载失败不阻塞弹窗，仅下拉为空
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [open]);

  // 上传前本地校验格式与大小；通过后由 customRequest 调用上传接口
  const beforeUpload = (file: UploadFile) => {
    const isAccepted = AVATAR_ACCEPT.includes(file.type || "");
    const isWithinSize = (file.size || 0) / 1024 / 1024 <= AVATAR_MAX_MB;
    if (!isAccepted) {
      message.error("仅支持 png/jpg/jpeg 格式的图片");
      return Upload.LIST_IGNORE;
    }
    if (!isWithinSize) {
      message.error(`图片大小不能超过 ${AVATAR_MAX_MB}MB`);
      return Upload.LIST_IGNORE;
    }
    return true;
  };

  // 自定义上传：调用通用上传接口，成功后把返回的 URL 写入 file.response 供提交时取值
  const handleCustomUpload = (options: {
    file: unknown;
    // 与 antd UploadRequestOption 的 onSuccess/onError 参数保持兼容
    onSuccess?: (body?: any, xhrOrFile?: any) => void;
    onError?: (error?: any) => void;
  }) => {
    const { file, onSuccess, onError } = options;
    uploadFile(file as File)
      .then((res) => {
        if (res.code === 200 && res.data) {
          onSuccess?.(res.data);
        } else {
          message.error(res.message || "上传失败");
          onError?.(new Error(res.message || "上传失败"));
        }
      })
      .catch((error: any) => {
        message.error(error?.response?.data?.message || "上传失败");
        onError?.(error);
      });
  };

  const handleOk = async () => {
    let values: CompanionFormValues;
    try {
      values = await form.validateFields();
    } catch {
      // 表单校验未通过，antd 已在字段上显示错误
      return;
    }

    // 头像取上传接口返回的 URL（customRequest 成功后写入 file.response）；
    // 编辑时未更换头像则用回显时预填的原始相对路径（response.url）
    const payload = {
      nick_name: values.nick_name.trim(),
      gender: values.gender,
      age: values.age ?? null,
      city: values.city?.trim() || null,
      voice: values.voice?.trim() || null,
      price: values.price ?? null,
      certified: values.certified,
      status: values.status,
      tags: values.tags?.trim() || null,
      intro: values.intro?.trim() || null,
      avatar:
        values.avatar?.[0]?.response?.url ?? values.avatar?.[0]?.url ?? null,
      games: (values.games ?? []).map((game) => ({
        game_id: game.game_id,
        game_rank: game.game_rank?.trim() || null,
      })),
      services: (values.services ?? []).map((service) => ({
        service_id: service.service_id,
        price: service.price ?? null,
        description: service.description?.trim() || null,
      })),
    };

    setSubmitting(true);
    try {
      // 编辑模式不提交 user_id：关联账号不可变，后端 CompanionUpdate 也不含该字段
      const res = editing
        ? await updateCompanion(editing.companion_id, payload)
        : await createCompanion({
            ...payload,
            user_id: values.user_id as number,
          });
      if (res.code === 200) {
        message.success(editing ? "更新陪玩师成功" : "创建陪玩师成功");
        onClose();
        onSaved?.();
      } else {
        message.error(
          res.message || (editing ? "更新陪玩师失败" : "创建陪玩师失败")
        );
      }
    } catch (error: any) {
      message.error(
        error?.response?.data?.message ||
          (editing ? "更新陪玩师失败" : "创建陪玩师失败")
      );
    } finally {
      setSubmitting(false);
    }
  };

  // 擅长游戏动态行：游戏分类下拉 + 段位输入 + 删除按钮
  const renderGameRow = (
    field: { key: number; name: number },
    remove: (index: number) => void
  ) => (
    <div
      key={field.key}
      style={{
        display: "flex",
        gap: 8,
        alignItems: "flex-start",
        marginBottom: 8,
      }}
    >
      <Tag style={{ margin: 0, lineHeight: "30px" }}>游戏{field.name + 1}</Tag>
      <Form.Item
        name={[field.name, "game_id"]}
        rules={[{ required: true, message: "请选择游戏" }]}
        wrapperCol={{ span: 24 }}
        style={{ flex: "0 0 220px", marginBottom: 0 }}
      >
        <Select
          placeholder="请选择游戏"
          showSearch
          optionFilterProp="label"
          options={gameOptions.map((game) => ({
            value: game.game_id,
            label: game.game_name,
          }))}
        />
      </Form.Item>
      <Form.Item
        name={[field.name, "game_rank"]}
        wrapperCol={{ span: 24 }}
        style={{ flex: 1, marginBottom: 0 }}
      >
        <Input placeholder="请输入段位（选填）" maxLength={50} />
      </Form.Item>
      <Button
        danger
        type="primary"
        shape="circle"
        onClick={() => remove(field.name)}
      >
        ×
      </Button>
    </div>
  );

  // 服务项目动态行：服务下拉 + 价格（元/时）+ 说明输入 + 删除按钮
  const renderServiceRow = (
    field: { key: number; name: number },
    remove: (index: number) => void
  ) => (
    <div
      key={field.key}
      style={{
        display: "flex",
        gap: 8,
        alignItems: "flex-start",
        marginBottom: 8,
      }}
    >
      <Form.Item
        name={[field.name, "service_id"]}
        rules={[{ required: true, message: "请选择服务" }]}
        wrapperCol={{ span: 24 }}
        style={{ flex: "0 0 180px", marginBottom: 0 }}
      >
        <Select
          placeholder="请选择服务"
          showSearch
          optionFilterProp="label"
          options={serviceOptions.map((service) => ({
            value: service.service_id,
            label: service.service_name,
          }))}
        />
      </Form.Item>
      <Form.Item
        name={[field.name, "price"]}
        wrapperCol={{ span: 24 }}
        style={{ flex: "0 0 190px", marginBottom: 0 }}
      >
        <InputNumber
          min={0}
          precision={0}
          style={{ width: "100%" }}
          suffix="元/时"
          placeholder="价格"
        />
      </Form.Item>
      <Form.Item
        name={[field.name, "description"]}
        wrapperCol={{ span: 24 }}
        style={{ flex: 1, marginBottom: 0 }}
      >
        <Input placeholder="服务说明（选填）" maxLength={255} />
      </Form.Item>
      <Button
        danger
        type="primary"
        shape="circle"
        onClick={() => remove(field.name)}
      >
        ×
      </Button>
    </div>
  );

  // 双栏字段共用的栅格比例
  const columnItemCol = {
    labelCol: { span: 8 },
    wrapperCol: { span: 16 },
  };

  return (
    <>
      <Modal
        title={editing ? "修改陪玩师" : "创建陪玩师"}
        width={760}
        open={open}
        onOk={handleOk}
        onCancel={onClose}
        okText="保存"
        cancelText="取消"
        confirmLoading={submitting}
        maskClosable={false}
        destroyOnClose
        styles={{
          body: { maxHeight: "72vh", overflowY: "auto", overflowX: "hidden" },
        }}
      >
        <Form
          form={form}
          labelAlign="left"
          colon={false}
          labelCol={{ span: 3 }}
          wrapperCol={{ span: 21 }}
          initialValues={{
            gender: 0,
            certified: 1,
            status: 0,
            games: [{}],
            services: [],
          }}
        >
          {/* CSS grid 替代 Row/Col：antd Row 的 gutter 负 margin 会在弹窗滚动容器内产生横向溢出，
              聚焦下拉时触发横向滚动裁掉标签文字 */}
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "1fr 1fr",
              columnGap: 24,
            }}
          >
            <Form.Item
              label="昵称"
              name="nick_name"
              {...columnItemCol}
              rules={[
                { required: true, message: "请输入昵称" },
                { max: 50, message: "昵称不能超过 50 个字符" },
              ]}
            >
              <Input placeholder="请输入昵称" maxLength={50} />
            </Form.Item>
            <Form.Item label="性别" name="gender" {...columnItemCol}>
              <Radio.Group>
                {GENDER_OPTIONS.map((option) => (
                  <Radio key={option.value} value={option.value}>
                    {option.label}
                  </Radio>
                ))}
              </Radio.Group>
            </Form.Item>
            <Form.Item label="年龄" name="age" {...columnItemCol}>
              <InputNumber
                min={0}
                max={120}
                precision={0}
                style={{ width: "100%" }}
                placeholder="请输入年龄"
              />
            </Form.Item>
            <Form.Item
              label="城市"
              name="city"
              {...columnItemCol}
              rules={[{ max: 50, message: "城市不能超过 50 个字符" }]}
            >
              <Input placeholder="请输入城市" maxLength={50} />
            </Form.Item>
            <Form.Item
              label="声线"
              name="voice"
              {...columnItemCol}
              rules={[{ max: 50, message: "声线不能超过 50 个字符" }]}
            >
              <Input placeholder="请输入声线" maxLength={50} />
            </Form.Item>
            <Form.Item label="起步价" name="price" {...columnItemCol}>
              <InputNumber
                min={0}
                precision={0}
                style={{ width: "100%" }}
                suffix="元/时"
                placeholder="请输入起步价"
              />
            </Form.Item>
            <Form.Item label="认证状态" name="certified" {...columnItemCol}>
              <Radio.Group>
                {CERTIFIED_OPTIONS.map((option) => (
                  <Radio key={option.value} value={option.value}>
                    {option.label}
                  </Radio>
                ))}
              </Radio.Group>
            </Form.Item>
            <Form.Item label="状态" name="status" {...columnItemCol}>
              <Radio.Group>
                {STATUS_OPTIONS.map((option) => (
                  <Radio key={option.value} value={option.value}>
                    {option.label}
                  </Radio>
                ))}
              </Radio.Group>
            </Form.Item>
          </div>
          <Form.Item
            label="关联账号"
            name="user_id"
            extra={editing ? "关联账号创建后不可修改" : undefined}
            rules={
              editing ? [] : [{ required: true, message: "请选择关联账号" }]
            }
          >
            <Select
              placeholder="请选择关联账号（用户）"
              showSearch
              optionFilterProp="label"
              // 编辑模式不可修改：仅展示已绑定的账号（历史未绑定数据则为空）
              disabled={!!editing}
              options={
                editing && editing.user_id != null
                  ? [
                      {
                        value: editing.user_id,
                        label: editing.user_name
                          ? `${editing.user_name} (#${editing.user_id})`
                          : `用户 #${editing.user_id}`,
                      },
                    ]
                  : userOptions.map((user) => ({
                      value: user.id,
                      label: user.nickname
                        ? `${user.nickname} (${user.username} #${user.id})`
                        : `${user.username} #${user.id}`,
                    }))
              }
            />
          </Form.Item>
          <Form.Item
            label="标签"
            name="tags"
            rules={[{ max: 200, message: "标签不能超过 200 个字符" }]}
          >
            <Input placeholder="多个标签用英文逗号分隔" maxLength={200} />
          </Form.Item>
          <Form.Item
            label="个人简介"
            name="intro"
            rules={[{ max: 500, message: "个人简介不能超过 500 个字符" }]}
          >
            <Input.TextArea
              rows={3}
              placeholder="请输入个人简介"
              maxLength={500}
            />
          </Form.Item>
          <Form.Item
            label="头像"
            name="avatar"
            valuePropName="fileList"
            getValueFromEvent={normFile}
            extra={
              <span>
                请上传大小不超过 <span style={{ color: "#ff4d4f" }}>5MB</span>{" "}
                格式为 <span style={{ color: "#ff4d4f" }}>png/jpg/jpeg</span>{" "}
                的文件
              </span>
            }
          >
            <Upload
              accept={AVATAR_ACCEPT.join(",")}
              listType="picture-card"
              maxCount={1}
              beforeUpload={beforeUpload}
              customRequest={handleCustomUpload}
              // 回显用 antd Image 渲染：图片加载失败自动切兜底图（Upload 内置 img 无此能力）
              itemRender={(_originNode, file, _fileList, actions) => (
                <div
                  style={{
                    position: "relative",
                    width: "100%",
                    height: "100%",
                    borderRadius: 8,
                    overflow: "hidden",
                    border: "1px solid #d9d9d9",
                    background: "#f5f5f5",
                  }}
                >
                  <Image
                    width="100%"
                    height="100%"
                    src={file.url || file.thumbUrl}
                    fallback={AVATAR_FALLBACK}
                    style={{ objectFit: "cover" }}
                  />
                  <Button
                    type="text"
                    danger
                    size="small"
                    onClick={() => actions.remove()}
                    style={{ position: "absolute", top: 0, right: 0 }}
                  >
                    ×
                  </Button>
                </div>
              )}
            >
              <span style={{ fontSize: 24, color: "#999" }}>+</span>
            </Upload>
          </Form.Item>
          <Form.Item label="擅长游戏" required style={{ marginBottom: 12 }}>
            <Form.List
              name="games"
              rules={[
                {
                  validator: async (_, value) => {
                    if (!value?.length) {
                      throw new Error("请至少添加一个擅长游戏");
                    }
                  },
                },
              ]}
            >
              {(fields, { add, remove }, { errors }) => (
                <>
                  {fields.map((field) => renderGameRow(field, remove))}
                  <Button type="dashed" onClick={() => add({})}>
                    + 添加游戏
                  </Button>
                  <Form.ErrorList errors={errors} />
                </>
              )}
            </Form.List>
          </Form.Item>
          <Form.Item label="服务项目" style={{ marginBottom: 12 }}>
            <Form.List name="services">
              {(fields, { add, remove }) => (
                <>
                  {fields.map((field) => renderServiceRow(field, remove))}
                  <Button type="dashed" onClick={() => add({})}>
                    + 添加服务
                  </Button>
                </>
              )}
            </Form.List>
          </Form.Item>
        </Form>
      </Modal>
    </>
  );
};

export default CreateModal;
