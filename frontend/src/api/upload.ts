import { ApiResponse } from "@/types/user";
import { ContentType, post } from "@/utils/http";

export interface UploadResult {
  /** 文件访问地址（相对路径，如 /uploads/20261122/xxx.png） */
  url: string;
  /** 原始文件名 */
  file_name: string;
  /** 文件大小(字节) */
  size: number;
}

export const uploadFile = (file: File): Promise<ApiResponse<UploadResult>> => {
  const formData = new FormData();
  formData.append("file", file);
  return post({
    url: "/api/uploads",
    data: formData as unknown as Record<string, any>,
    contentType: ContentType.FORM_DATA,
  });
};
