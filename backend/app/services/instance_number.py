# -*- coding: utf-8 -*-
"""流程实例对外编号：YYYY-MM-DD-0001（按自然日递增）。"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import Integer, func

from app.extensions import db
from app.models import WorkflowInstance


def allocate_workflow_display_no() -> str:
    today = datetime.now().strftime('%Y-%m-%d')
    prefix = f'{today}-'
    # 按序号「数值」取最大再 +1：
    # 原来用 display_no 字符串倒序取第一条，超过 9999 单/天时
    # '10000' < '9999'（字典序）会取错最大值，导致编号重复撞唯一约束。
    # 说明：substr/CAST 为 SQLite 方言（本项目唯一支持的数据库），
    # 非数字后缀 CAST 后为 0，不会影响 max 结果。
    seq_expr = func.cast(
        func.substr(WorkflowInstance.display_no, len(prefix) + 1),
        Integer,
    )
    row = (
        db.session.query(func.max(seq_expr))
        .filter(WorkflowInstance.display_no.like(f'{prefix}%'))
        .scalar()
    )
    seq = 1
    if row is not None:
        try:
            seq = int(row) + 1
        except (TypeError, ValueError):
            seq = 1
    return f'{prefix}{seq:04d}'
