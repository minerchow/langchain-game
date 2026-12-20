import math

from pydantic import BaseModel, Field, field_validator

DEFAULT_PAGE_SIZE = 10
MAX_PAGE_SIZE = 100


class PaginationParams(BaseModel):
    """通用分页参数，作为 FastAPI 依赖使用（page / page_size 走 query 参数）。

    page_size 超过 MAX_PAGE_SIZE 时静默截断为 100，而不是返回 422，
    保证任何情况下单个请求都不会拉取过多数据。
    """

    page: int = Field(default=1, ge=1, description="页码")
    page_size: int = Field(default=DEFAULT_PAGE_SIZE, ge=1, description="每页数量")

    @field_validator("page_size")
    @classmethod
    def _clamp_page_size(cls, value: int) -> int:
        return min(value, MAX_PAGE_SIZE)

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size

    def total_pages(self, total: int) -> int:
        return math.ceil(total / self.page_size) if total > 0 else 0