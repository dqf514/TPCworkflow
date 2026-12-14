# -*- coding: utf-8 -*-
"""工作流引擎评审修复验证（独立临时库，不污染开发数据）。

覆盖：
1. complete_task action 白名单（非法 action 不得写脏实例状态）
2. complete_task 半途抛错后的脏 session 回滚契约（批量处理的前提）
3. 离职审批人「转交接替」只补位、不替换全部在职审批人
4. 依次审批节点转交：排队信息必须继承给接替人任务
5. 并行分支：先结束的分支不得提前终结整个实例
6. 会签节点老实例（无人数记录且解析不到人）不再永久卡死
7. display_no 超过 9999 单/天时按数值取最大序号
8. require_comment_on_reject 独立开关生效

运行：python scripts/test_engine_review_fixes.py
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

_TMP_DB = os.path.join(tempfile.gettempdir(), 'tpc_test_engine_review_fixes.db').replace('\\', '/')
if os.path.exists(_TMP_DB):
    os.remove(_TMP_DB)
os.environ['DATABASE_URI'] = f'sqlite:///{_TMP_DB}'

from app import create_app  # noqa: E402
from app.extensions import db  # noqa: E402
from app.models import TaskInstance, User, WorkflowDefinition, WorkflowInstance  # noqa: E402
from app.services.workflow_engine import WorkflowEngine  # noqa: E402
from app.services.workflow_settings import merge_settings  # noqa: E402
from scripts.bootstrap import ensure_bootstrap  # noqa: E402

_SCHEMA_TWO_INPUTS = json.dumps({
    'sections': [{
        'fields': [
            {'key': 'amount', 'label': '金额', 'type': 'input', 'visible': True},
            {'key': 'note', 'label': '备注', 'type': 'input', 'visible': True},
        ],
    }],
}, ensure_ascii=False)


def _create_def(
    key: str,
    graph: dict,
    settings: dict | None = None,
    form_schema: str | None = None,
) -> WorkflowDefinition:
    key = f'{key}_{int(time.time() * 1000)}'
    s = merge_settings(json.dumps(settings or {}))
    d = WorkflowDefinition(
        key=key,
        name=key,
        version=1,
        status='published',
        scope_type='global',
        process_graph=json.dumps(graph, ensure_ascii=False),
        settings=json.dumps(s, ensure_ascii=False),
        form_schema=form_schema or json.dumps({'fields': []}, ensure_ascii=False),
    )
    db.session.add(d)
    db.session.flush()
    return d


def _users(n: int = 6) -> tuple[list[User], int, int | None]:
    ensure_bootstrap()
    existing = User.query.count()
    for i in range(max(0, n - existing)):
        suffix = f'{int(time.time() * 1000)}_{i}'
        new_u = User(
            username=f'test_rev_{suffix}',
            display_name=f'评审测试用户{i + 1}',
            email=f'test_rev_{suffix}@local',
            is_active=True,
        )
        new_u.password_hash = 'x'
        db.session.add(new_u)
        db.session.commit()
    users = User.query.order_by(User.id).limit(n).all()
    m = users[0].org_memberships[0] if users[0].org_memberships else None
    company_id = m.company_id if m else 1
    dept_id = m.department_id if m else None
    return users, company_id, dept_id


def _approver_node(nid: str, user_ids: list[int], apv_rel: str = 'or') -> dict:
    return {
        'id': nid,
        'type': 'approver',
        'config': {
            'assignee_type': 'fixed_users',
            'user_ids': user_ids,
            'apv_rel': apv_rel,
        },
    }


def test_action_whitelist():
    """非法 action 必须被拒绝，实例/任务状态不得被写脏。"""
    engine = WorkflowEngine()
    users, cid, did = _users()
    a = users[0]
    d = _create_def('rev_whitelist', {
        'nodes': [
            {'id': 'start', 'type': 'start'},
            _approver_node('ap1', [a.id]),
            {'id': 'end', 'type': 'end'},
        ],
        'edges': [
            {'source': 'start', 'target': 'ap1'},
            {'source': 'ap1', 'target': 'end'},
        ],
    })
    inst = engine.start(d, a.id, company_id=cid, department_id=did)
    task = inst.tasks.filter_by(status='pending').first()
    try:
        engine.complete_task(task, 'hack_status', a.id, comment='x')
    except ValueError as exc:
        assert '无效' in str(exc), str(exc)
    else:
        raise AssertionError('非法 action 应被拒绝')
    db.session.rollback()
    inst = WorkflowInstance.query.get(inst.id)
    task = TaskInstance.query.get(task.id)
    assert inst.status == 'running', f'实例状态被写脏：{inst.status}'
    assert task.status == 'pending', f'任务状态被写脏：{task.status}'
    print('OK test_action_whitelist')


def test_failed_action_leaves_no_dirty_commit():
    """契约：complete_task 半途抛错后必须能整体回滚，
    否则批量处理（batch-complete）时下一条的 commit 会把失败任务的脏改动一并提交。
    这里验证引擎抛错后 session 可通过 rollback 完全恢复。"""
    engine = WorkflowEngine()
    users, cid, did = _users()
    a, b = users[0], users[1]
    d = _create_def('rev_dirty_session', {
        'nodes': [
            {'id': 'start', 'type': 'start'},
            {
                'id': 'ap1',
                'type': 'approver',
                'config': {
                    'assignee_type': 'fixed_users',
                    'user_ids': [a.id],
                    'apv_rel': 'or',
                    'field_permissions': {'amount': 'edit', 'note': 'edit'},
                    'field_node_required': {'amount': True},
                },
            },
            _approver_node('ap2', [b.id]),
            {'id': 'end', 'type': 'end'},
        ],
        'edges': [
            {'source': 'start', 'target': 'ap1'},
            {'source': 'ap1', 'target': 'ap2'},
            {'source': 'ap2', 'target': 'end'},
        ],
    }, {'require_comment': False}, form_schema=_SCHEMA_TWO_INPUTS)
    inst = engine.start(d, a.id, company_id=cid, department_id=did)
    variables = json.loads(inst.variables or '{}')
    variables['form'] = {'amount': '', 'note': ''}
    inst.variables = json.dumps(variables, ensure_ascii=False)
    db.session.commit()

    task1 = inst.tasks.filter_by(node_id='ap1', status='pending').first()
    # 提交 form_update 会先改写 inst.variables（脏改动），
    # 再因 amount 必填校验抛错 —— 此时 session 必须可被回滚
    raised = False
    try:
        engine.complete_task(
            task1, 'approve', a.id, comment='同意',
            form_update={'amount': '', 'note': 'changed'},
        )
    except ValueError:
        raised = True
    assert raised, 'amount 必填校验应拦截'

    db.session.rollback()
    inst = WorkflowInstance.query.get(inst.id)
    form = (json.loads(inst.variables or '{}') or {}).get('form') or {}
    assert form.get('note') == '', f'失败任务的脏改动未回滚：{form}'
    task1 = TaskInstance.query.get(task1.id)
    assert task1.status == 'pending', f'失败任务状态不应变化：{task1.status}'
    print('OK test_failed_action_leaves_no_dirty_commit')


def test_resigned_replacement_only_adds_backfill():
    """离职审批人配置了接替人时，只能补位接替人，不得替换掉在职审批人。"""
    engine = WorkflowEngine()
    users, cid, did = _users()
    a, b, repl = users[0], users[1], users[2]
    resigned = User(
        username=f'test_rev_resigned_{int(time.time() * 1000)}',
        display_name='已离职用户',
        email=f'test_rev_resigned_{int(time.time() * 1000)}@local',
        is_active=False,
    )
    resigned.password_hash = 'x'
    db.session.add(resigned)
    db.session.commit()

    d = _create_def('rev_resigned', {
        'nodes': [
            {'id': 'start', 'type': 'start'},
            _approver_node('ap1', [a.id, b.id, resigned.id]),
            {'id': 'end', 'type': 'end'},
        ],
        'edges': [
            {'source': 'start', 'target': 'ap1'},
            {'source': 'ap1', 'target': 'end'},
        ],
    }, {
        'approver_resigned_action': 'auto_transfer',
        'approver_resigned_transfer_user_id': repl.id,
    })
    inst = engine.start(d, a.id, company_id=cid, department_id=did)
    pending_ids = {t.assignee_id for t in inst.tasks.filter_by(status='pending').all()}
    assert a.id in pending_ids, f'在职审批人被替换丢了：{pending_ids}'
    assert b.id in pending_ids, f'在职审批人被替换丢了：{pending_ids}'
    assert repl.id in pending_ids, f'接替人未补位：{pending_ids}'
    assert resigned.id not in pending_ids, '离职审批人不应产生待办'
    print('OK test_resigned_replacement_only_adds_backfill')


def test_sequential_transfer_keeps_queue():
    """依次审批节点转交后，接替人同意应继续叫号下一位，而不是跳过剩余队列。"""
    engine = WorkflowEngine()
    users, cid, did = _users()
    a, b, c, d_user = users[0], users[1], users[2], users[3]
    d = _create_def('rev_seq_transfer', {
        'nodes': [
            {'id': 'start', 'type': 'start'},
            _approver_node('seq1', [a.id, b.id, c.id], apv_rel='sequential'),
            {'id': 'end', 'type': 'end'},
        ],
        'edges': [
            {'source': 'start', 'target': 'seq1'},
            {'source': 'seq1', 'target': 'end'},
        ],
    }, {'require_comment': False})
    inst = engine.start(d, a.id, company_id=cid, department_id=did)
    task_a = inst.tasks.filter_by(node_id='seq1', assignee_id=a.id, status='pending').first()
    assert task_a is not None

    # a 转交给 d_user
    engine.complete_task(
        task_a, 'transfer', a.id,
        action_meta={'target_user_id': d_user.id, 'reason': '出差'},
    )
    task_a = TaskInstance.query.get(task_a.id)
    assert task_a.status == 'transfer', task_a.status
    task_d = inst.tasks.filter_by(node_id='seq1', assignee_id=d_user.id, status='pending').first()
    assert task_d is not None, '转交后应生成新待办'

    # 接替人 d_user 同意后，应叫号队列中的下一位 b（而不是直接结束节点）
    engine.complete_task(task_d, 'approve', d_user.id, comment='同意')
    inst = WorkflowInstance.query.get(inst.id)
    assert inst.status == 'running', f'实例不应提前结束：{inst.status}'
    task_b = inst.tasks.filter_by(node_id='seq1', assignee_id=b.id, status='pending').first()
    assert task_b is not None, '转交后依次审批队列丢失，下一位未被叫号'
    print('OK test_sequential_transfer_keeps_queue')


def test_transfer_target_validation():
    """转交对象必须存在且在职，非法对象不得产生待办或 500。"""
    engine = WorkflowEngine()
    users, cid, did = _users()
    a = users[0]
    d = _create_def('rev_transfer_target', {
        'nodes': [
            {'id': 'start', 'type': 'start'},
            _approver_node('ap1', [a.id]),
            {'id': 'end', 'type': 'end'},
        ],
        'edges': [
            {'source': 'start', 'target': 'ap1'},
            {'source': 'ap1', 'target': 'end'},
        ],
    }, {'require_comment': False})
    inst = engine.start(d, a.id, company_id=cid, department_id=did)
    task = inst.tasks.filter_by(status='pending').first()
    try:
        engine.complete_task(task, 'transfer', a.id, action_meta={'target_user_id': 999999})
    except ValueError as exc:
        assert '转交对象' in str(exc), str(exc)
    else:
        raise AssertionError('不存在的转交对象应被拒绝')
    db.session.rollback()
    inst = WorkflowInstance.query.get(inst.id)
    assert inst.tasks.filter_by(status='pending').count() == 1
    print('OK test_transfer_target_validation')


def test_parallel_branch_end_not_finish_instance_early():
    """并行分支：先审批完的分支走到 end，不得把仍有待办的实例判定为通过。"""
    engine = WorkflowEngine()
    users, cid, did = _users()
    a, b = users[0], users[1]
    graph = {
        'nodes': [
            {'id': 'start', 'type': 'start'},
            {'id': 'par', 'type': 'parallel', 'branches': [['apA'], ['apB']]},
            _approver_node('apA', [a.id]),
            _approver_node('apB', [b.id]),
            {'id': 'endA', 'type': 'end'},
            {'id': 'endB', 'type': 'end'},
        ],
        'edges': [
            {'source': 'start', 'target': 'par'},
            {'source': 'apA', 'target': 'endA'},
            {'source': 'apB', 'target': 'endB'},
        ],
    }
    d = _create_def('rev_parallel', graph, {'require_comment': False})
    inst = engine.start(d, a.id, company_id=cid, department_id=did)
    task_a = inst.tasks.filter_by(node_id='apA', status='pending').first()
    task_b = inst.tasks.filter_by(node_id='apB', status='pending').first()
    assert task_a and task_b, '并行分支应同时创建两条待办'

    engine.complete_task(task_a, 'approve', a.id, comment='同意')
    inst = WorkflowInstance.query.get(inst.id)
    assert inst.status == 'running', f'另一分支仍有待办，实例不应结束：{inst.status}'

    engine.complete_task(task_b, 'approve', b.id, comment='同意')
    inst = WorkflowInstance.query.get(inst.id)
    assert inst.status == 'approved', f'所有分支结束后应通过：{inst.status}'
    print('OK test_parallel_branch_end_not_finish_instance_early')


def test_and_node_legacy_no_expected_count_not_stuck():
    """会签老实例：无人数记录且解析不到审批人时，已有通过记录即放行，不再永久卡死。"""
    engine = WorkflowEngine()
    users, cid, did = _users()
    a = users[0]
    graph = {
        'nodes': [
            {'id': 'start', 'type': 'start'},
            _approver_node('ap1', [], apv_rel='and'),
            {'id': 'end', 'type': 'end'},
        ],
        'edges': [
            {'source': 'start', 'target': 'ap1'},
            {'source': 'ap1', 'target': 'end'},
        ],
    }
    d = _create_def('rev_and_legacy', graph, {'require_comment': False})
    inst = engine.start(d, a.id, company_id=cid, department_id=did)
    # 空审批人节点会走自动通过兜底；这里直接构造「老实例」状态：
    # 节点上有一条通过记录、无人数记录、无待办
    for t in inst.tasks.all():
        db.session.delete(t)
    db.session.flush()
    variables = json.loads(inst.variables or '{}')
    variables.pop('_engine', None)
    inst.variables = json.dumps(variables, ensure_ascii=False)
    inst.status = 'running'
    inst.finished_at = None
    db.session.commit()

    node = next(n for n in graph['nodes'] if n['id'] == 'ap1')
    db.session.add(TaskInstance(
        instance_id=inst.id, node_id='ap1', node_type='approver',
        assignee_id=a.id, status='approved',
    ))
    db.session.flush()
    assert engine._node_approved(graph, node, inst, 'ap1') is True, \
        '老实例有通过记录时应放行，否则永久卡死'
    print('OK test_and_node_legacy_no_expected_count_not_stuck')


def test_display_no_numeric_max():
    """display_no 超过 9999 单/天时按数值取最大，不得回绕撞唯一约束。"""
    from app.services.instance_number import allocate_workflow_display_no

    today = datetime.now().strftime('%Y-%m-%d')
    # 构造字典序会排错位的两条记录：字符串比较 '9999' > '10000'
    for no in (f'{today}-9999', f'{today}-10000'):
        db.session.add(WorkflowInstance(
            definition_id=1, initiator_id=1, company_id=1,
            status='cancelled', display_no=no,
        ))
    db.session.flush()
    got = allocate_workflow_display_no()
    assert got == f'{today}-10001', f'序号计算错误：{got}'
    print('OK test_display_no_numeric_max')


def test_require_comment_on_reject_toggle():
    """驳回意见独立开关：require_comment=False 时驳回应按 require_comment_on_reject 校验。"""
    engine = WorkflowEngine()
    users, cid, did = _users()
    a = users[0]
    d = _create_def('rev_reject_comment', {
        'nodes': [
            {'id': 'start', 'type': 'start'},
            _approver_node('ap1', [a.id]),
            {'id': 'end', 'type': 'end'},
        ],
        'edges': [
            {'source': 'start', 'target': 'ap1'},
            {'source': 'ap1', 'target': 'end'},
        ],
    }, {'require_comment': False, 'require_comment_on_reject': True})
    inst = engine.start(d, a.id, company_id=cid, department_id=did)
    task = inst.tasks.filter_by(status='pending').first()
    try:
        engine.complete_task(task, 'reject', a.id, comment='')
    except ValueError as exc:
        assert '审批意见' in str(exc), str(exc)
    else:
        raise AssertionError('require_comment_on_reject=True 时驳回应要求意见')
    db.session.rollback()
    print('OK test_require_comment_on_reject_toggle')


if __name__ == '__main__':
    app = create_app()
    with app.app_context():
        db.create_all()
        test_action_whitelist()
        test_failed_action_leaves_no_dirty_commit()
        test_resigned_replacement_only_adds_backfill()
        test_sequential_transfer_keeps_queue()
        test_transfer_target_validation()
        test_parallel_branch_end_not_finish_instance_early()
        test_and_node_legacy_no_expected_count_not_stuck()
        test_display_no_numeric_max()
        test_require_comment_on_reject_toggle()
    if os.path.exists(_TMP_DB):
        try:
            os.remove(_TMP_DB)
        except OSError:
            pass
    print('ALL ENGINE REVIEW FIX TESTS PASSED')
