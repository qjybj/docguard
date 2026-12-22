"""规则包：每条规则一个模块，统一在 zh.py / structure.py / reference.py 中注册。"""

from .base import Rule, mask_code, pos_to_line_col

__all__ = ["Rule", "mask_code", "pos_to_line_col"]
