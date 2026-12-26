import logging

# 失败路径的测试会故意触发错误日志，关闭日志输出以免干扰测试结果
logging.disable(logging.CRITICAL)
