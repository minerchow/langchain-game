import { useEffect, useState } from "react";
import {
  Button,
  Form,
  Image,
  Input,
  InputNumber,
  Modal,
  Radio,
  Upload,
  message,
} from "antd";
import type { UploadFile } from "antd/es/upload/interface";
import { createBanner, updateBanner } from "@/api/banner";
import { uploadFile } from "@/api/upload";
import { AVATAR_FALLBACK, resolveFileUrl } from "@/config/common";
import type { BannerItem } from "@/types/banner";

// 后端 status 字段：0 启用 1 停用
const STATUS_OPTIONS = [
  { value: 0, label: "启用" },
  { value: 1, label: "停用" },
];

const IMAGE_ACCEPT = ["image/png", "image/jpeg", "image/webp"];
const IMAGE_MAX_MB = 5;

// 颜色输入的轻校验：允许留空，填了必须是 #fff / #fff3e8 这类十六进制色值
const COLOR_PATTERN = /^#[0-9a-fA-F]{3,8}$/;

interface BannerFormValues {
  title: string;
  subtitle?: string;
  tag?: string;
  image?: UploadFile[];
  bg_color?: string;
  fg_color?: string;
  link_text?: string;
  link_url?: string;
  status: number;
  banner_sort: number;
}

interface BannerCreateModalProps {
  open: boolean;
  onClose: () => void;
  // 保存（创建/更新）成功后回调（列表页用于刷新列表）
  onSaved?: () => void;
  // 编辑目标；null 表示创建模式
  editing?: BannerItem | null;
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
}: BannerCreateModalProps) => {
  const [form] = Form.useForm<BannerFormValues>();
  const [submitting, setSubmitting] = useState(false);

  // destroyOnClose 只销毁 DOM，useForm store 中的值会残留，
  // 每次打开时重置表单：创建模式回到初始值，编辑模式用列表行数据回填
  useEffect(() => {
    if (!open) return;
    form.resetFields();
    if (!editing) return;
    form.setFieldsValue({
      title: editing.title,
      subtitle: editing.subtitle ?? undefined,
      tag: editing.tag ?? undefined,
      bg_color: editing.bg_color ?? undefined,
      fg_color: editing.fg_color ?? undefined,
      link_text: editing.link_text ?? undefined,
      link_url: editing.link_url ?? undefined,
      status: editing.status,
      banner_sort: editing.banner_sort,
      // 已有图片转成 fileList 展示；未上传过则为空。
      // response.url 存库里的原始相对路径：未更换图片时提交沿用该值，
      // 避免生产环境把 resolveFileUrl 拼接出的绝对地址写回数据库
      image: editing.image
        ? [
            {
              uid: `banner-${editing.banner_id}`,
              name: editing.image.split("/").pop() || "banner",
              status: "done" as const,
              url: resolveFileUrl(editing.image),
              response: { url: editing.image },
            },
          ]
        : [],
    });
  }, [open, editing, form]);

  // 上传前本地校验格式与大小；通过后由 customRequest 调用上传接口
  const beforeUpload = (file: UploadFile) => {
    const isAccepted = IMAGE_ACCEPT.includes(file.type || "");
    const isWithinSize = (file.size || 0) / 1024 / 1024 <= IMAGE_MAX_MB;
    if (!isAccepted) {
      message.error("仅支持 png/jpg/jpeg/webp 格式的图片");
      return Upload.LIST_IGNORE;
    }
    if (!isWithinSize) {
      message.error(`图片大小不能超过 ${IMAGE_MAX_MB}MB`);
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
    let values: BannerFormValues;
    try {
      values = await form.validateFields();
    } catch {
      // 表单校验未通过，antd 已在字段上显示错误
      return;
    }

    // 图片取上传接口返回的 URL（customRequest 成功后写入 file.response）；
    // 编辑时未更换图片则用回显时预填的原始相对路径（response.url）
    const payload = {
      title: values.title.trim(),
      subtitle: values.subtitle?.trim() || null,
      tag: values.tag?.trim() || null,
      image: values.image?.[0]?.response?.url ?? values.image?.[0]?.url ?? null,
      bg_color: values.bg_color?.trim() || null,
      fg_color: values.fg_color?.trim() || null,
      link_text: values.link_text?.trim() || null,
      link_url: values.link_url?.trim() || null,
      status: values.status,
      banner_sort: values.banner_sort,
    };

    setSubmitting(true);
    try {
      const res = editing
        ? await updateBanner(editing.banner_id, payload)
        : await createBanner(payload);
      if (res.code === 200) {
        message.success(editing ? "更新轮播图成功" : "创建轮播图成功");
        onClose();
        onSaved?.();
      } else {
        message.error(
          res.message || (editing ? "更新轮播图失败" : "创建轮播图失败")
        );
      }
    } catch (error: any) {
      message.error(
        error?.response?.data?.message ||
          (editing ? "更新轮播图失败" : "创建轮播图失败")
      );
    } finally {
      setSubmitting(false);
    }
  };

  // 颜色字段共用的校验规则
  const colorRules = [
    {
      pattern: COLOR_PATTERN,
      message: "请输入十六进制色值，如 #fff3e8",
    },
  ];

  // 双栏字段共用的栅格比例
  const columnItemCol = {
    labelCol: { span: 8 },
    wrapperCol: { span: 16 },
  };

  return (
    <>
      <Modal
        title={editing ? "修改轮播图" : "创建轮播图"}
        width={680}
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
          initialValues={{ status: 0, banner_sort: 0 }}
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
              label="标题"
              name="title"
              {...columnItemCol}
              rules={[
                { required: true, message: "请输入标题" },
                { max: 50, message: "标题不能超过 50 个字符" },
              ]}
            >
              <Input placeholder="请输入标题" maxLength={50} />
            </Form.Item>
            <Form.Item
              label="副标题"
              name="subtitle"
              {...columnItemCol}
              rules={[{ max: 100, message: "副标题不能超过 100 个字符" }]}
            >
              <Input placeholder="请输入副标题（选填）" maxLength={100} />
            </Form.Item>
            <Form.Item
              label="标签角标"
              name="tag"
              {...columnItemCol}
              rules={[{ max: 20, message: "标签角标不能超过 20 个字符" }]}
            >
              <Input placeholder="如 NEW / 限时（选填）" maxLength={20} />
            </Form.Item>
            <Form.Item label="排序" name="banner_sort" {...columnItemCol}>
              <InputNumber
                min={0}
                precision={0}
                style={{ width: "100%" }}
                placeholder="小的在前"
              />
            </Form.Item>
            <Form.Item
              label="背景色"
              name="bg_color"
              {...columnItemCol}
              rules={colorRules}
              extra="图片缺失时的回退背景色，如 #fff3e8"
            >
              <Input placeholder="#fff3e8" maxLength={10} />
            </Form.Item>
            <Form.Item
              label="前景色"
              name="fg_color"
              {...columnItemCol}
              rules={colorRules}
              extra="标签/按钮色，如 #07c2a5"
            >
              <Input placeholder="#07c2a5" maxLength={10} />
            </Form.Item>
            <Form.Item
              label="按钮文字"
              name="link_text"
              {...columnItemCol}
              rules={[{ max: 20, message: "按钮文字不能超过 20 个字符" }]}
            >
              <Input placeholder="如 立即查看（选填）" maxLength={20} />
            </Form.Item>
            <Form.Item
              label="跳转地址"
              name="link_url"
              {...columnItemCol}
              rules={[{ max: 255, message: "跳转地址不能超过 255 个字符" }]}
            >
              <Input
                placeholder="站内路由，如 /activity/gift"
                maxLength={255}
              />
            </Form.Item>
          </div>
          <Form.Item label="状态" name="status">
            <Radio.Group>
              {STATUS_OPTIONS.map((option) => (
                <Radio key={option.value} value={option.value}>
                  {option.label}
                </Radio>
              ))}
            </Radio.Group>
          </Form.Item>
          <Form.Item
            label="图片"
            name="image"
            valuePropName="fileList"
            getValueFromEvent={normFile}
            extra={
              <span>
                请上传大小不超过 <span style={{ color: "#ff4d4f" }}>5MB</span>{" "}
                格式为{" "}
                <span style={{ color: "#ff4d4f" }}>png/jpg/jpeg/webp</span>{" "}
                的文件；未上传时前台用背景色兜底渲染
              </span>
            }
          >
            <Upload
              accept={IMAGE_ACCEPT.join(",")}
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
        </Form>
      </Modal>
    </>
  );
};

export default CreateModal;
