"""材料文本解析器。"""


class DocumentError(ValueError):
    """允许跨进程返回给用户的文档错误，不含解析库原始信息。"""
