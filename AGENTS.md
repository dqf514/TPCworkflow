# AGENTS.md

IMC Workflow: expense-reimbursement approval platform. Three deployables: `backend/` (Flask + SQLAlchemy + SQLite, port **5320**), `frontend/` (Vue 3 + Vite SPA, port **5321**), `client/` (WPF WebView2 shell reusing the frontend). `CLAUDE.md` has the full architecture map; read it before touching the workflow engine.

## Commands

```bash
# Backend (Windows)
cd backend && .\.venv\Scripts\Activate.ps1
python run.py                      # http://127.0.0.1:5320
python scripts/upgrade_db.py       # THE only schema migration path (no Alembic revisions exist)

# Frontend
cd frontend
npm install --registry=https://registry.npmmirror.com
npm run dev                        # :5321, /api proxied to :5320
npm run build                      # MUST run after any frontend change; Flask serves frontend/dist
```

There is no lint / typecheck / test script on the frontend (`vue-tsc` installed but unwired). `npm run build` is the only verification.

## Tests (backend)

Standalone scripts, not pytest. Run directly:

```bash
cd backend
python scripts/test_workflow_conditions.py
python scripts/test_workflow_fixes.py     # uses an isolated temp DB — copy this pattern for new tests
python scripts/test_engine_review_fixes.py  # isolated temp DB — engine fixes: action whitelist, parallel-end guard, sequential transfer queue, etc.
python scripts/e2e_smoke.py               # full chain: form -> publish -> start -> approve -> end
```

Warning: most `test_*.py` run against the real dev DB `backend/data/tpcworkflow.db` and leave test data behind. New tests must set `DATABASE_URI` to a temp DB like `test_workflow_fixes.py` does. `test_approval_email.py` needs real SMTP.

## Non-obvious gotchas

- **DB fields → `upgrade_db.py`**: startup skips maintenance by default (`create_app` skips `create_all` if tables exist). Any new/changed column must be added to `backend/scripts/upgrade_db.py`'s `_ensure_columns()` or old DBs won't get it.
- **Frontend changes need `npm run build`** — Flask's SPA fallback serves `frontend/dist`, so the backend serves stale UI until you rebuild.
- **No JWT auth**: web = session cookie; desktop client = `Authorization: Bearer <device token>`; email quick-approve uses one-time tokens and is intentionally outside the session. Don't add JWT.
- **RBAC is inline, no decorators**: check `User.is_system_admin` or `app/services/permissions.py` helpers yourself in every new route. Flow roles (`FlowRole`) are approval roles, separate from admin roles.
- **Approver field edits**: only fields marked `edit` in the node's `field_permissions` are writable — enforce server-side via `node_field_requirements.filter_editable_fields`, not just UI disabling.
- **All LLM HTTP calls use `urllib.request`** — `requests` is not installed.
- **No requests library, no pytest** on the backend.
- **New i18n key = three places**: backend seed script (`backend/scripts/seed_i18n_*.py`) + local fallback bundle (`frontend/src/i18n/bundles/*.ts`) + bump `I18N_BUNDLE_CACHE_ID` in the i18n plugin, or users get stale cached dictionaries.
- **JSON columns are `Text`**, serialized with `json.dumps(..., ensure_ascii=False)`.
- **Static file downloads only via `app/api/uploads.py` whitelist** — never write bare `send_from_directory`.
- **`WorkflowEngine._advance` is the single dispatch point for node types** (`start`/`approver`/`handler`/`cc`/`condition`/`parallel`/`end`); adding a node type means editing it.
- **Workflow designer is NOT LogicFlow** — `wfLogicFlowNodes.ts` is dead legacy code. Real chain: `WorkflowDesigner.vue` → `WorkflowVerticalDesigner.vue` → `FlowChainEditor.vue`, model conversion in `utils/workflowFlowGraph.ts`.
- **Notification bodies must be masked** (`app/utils/mask.py`) before persisting — no codes or `token=` URLs in `notification_logs.body`.
- Comments/docstrings/UI copy in Chinese; identifiers in English.
- Orphan files (don't edit, don't follow): `frontend/src/views/admin/FlowRolesAdminView.vue`, `UsersAdminView.vue`, `components/DynamicForm.vue`.

## Git 工作流（用户约定）

- **每次修改完成并验证通过后，必须提交并推送 GitHub**（`origin/main`），不要等用户提醒。
- 提交信息用 Conventional Commits + 中文描述（如 `fix(workflow): ...`、`fix(frontend): ...`），正文分条列出改动。
- 推送前确保 `npm run build`（前端改动）与相关后端测试通过。

## Production notes

- Prod: nginx `wf.imcsh.com`, `BEHIND_PROXY=1`, `FLASK_DEBUG=0`, `TPC_SKIP_STARTUP_MAINTENANCE=1`. After a prod upgrade run `scripts/upgrade_db.py` manually — never at restart.
- Default admin: `admin`/`admin123` (idempotent seed in `backend/scripts/bootstrap.py`).
- `README.md` at root is stale; trust `CLAUDE.md` and the code.
