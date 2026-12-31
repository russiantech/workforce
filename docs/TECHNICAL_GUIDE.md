# Workforce — Technical Guide

**Audience:** Developers, DevOps, and technical admins deploying or extending the app.

---

## 1. Stack

| Layer | Technology |
|-------|------------|
| Language | Python 3.10+ |
| Framework | Flask |
| ORM | SQLAlchemy + Flask-SQLAlchemy |
| Migrations | Alembic / Flask-Migrate |
| Auth | Flask-Login, roles on `user` ↔ `role` |
| DB | MySQL (production); SQLite possible for local |
| Front-end | Jinja2 templates, Bootstrap-style UI, vanilla JS |

App factory: `web/__init__.py` → `create_app()`.  
Entry: `app.py`.

---

## 2. Project layout (relevant parts)

```
web/
  __init__.py              # create_app, blueprint registration
  confiq.py                # config
  auth/routes.py           # signup, signin, delete_user, …
  main/routes.py           # dashboard index, users list/deactivate
  models/
    users.py               # User, Role, Query
    attendance.py          # Attendance (user_id NOT NULL, FK CASCADE)
    projects.py            # Task, Assigned_Task, TemporaryTask, …
    task_weight_config.py  # TaskWeightDefault
    notifications.py
    staff_roles.py
  apis/
    dashboard_api.py       # overview, leaderboard, my-stats (weighted)
    tasks/
      daily_tasks.py       # daily duty CRUD + weight
      task_weights.py      # defaults + /api/performance + weight PUT
    attendance_api.py
    projects/
  views/
    daily_tasks.py         # GET /daily-tasks
    performance.py         # GET /performance
    attendance.py
    projects.py
    staff_roles.py
  templates/
    daily_tasks/board.html
    performance/index.html
    dashboard/
  apis/utils/resolve_Weights.py
docs/
  USER_GUIDE.md
  TECHNICAL_GUIDE.md
```

---

## 3. Blueprint registration (must be present)

In `web/__init__.py` `create_app()`:

```python
from web.apis.tasks.daily_tasks import daily_task_bp
app.register_blueprint(daily_task_bp, url_prefix='/api')

from web.apis.tasks.task_weights import weight_bp
app.register_blueprint(weight_bp, url_prefix='/api')

from web.views.daily_tasks import daily_task_views_bp
app.register_blueprint(daily_task_views_bp)

from web.views.performance import performance_views_bp
app.register_blueprint(performance_views_bp)
```

**Performance page 404 checklist**

1. Files exist on the server:
   - `web/views/performance.py`
   - `web/templates/performance/index.html`
2. The two lines above are in `create_app()` (no silent import error).
3. Process restarted after deploy (Gunicorn/uWSGI/IIS/waitress).
4. You are logged in as a role in `admin | hr | dev | md | manager`.  
   Wrong role → **403**, not 404. Pure 404 means the route is not registered.
5. Quick check after start:  
   `flask routes | findstr performance` (Windows) or  
   `flask routes | grep performance` (Linux).

---

## 4. Task weights model

Columns on `task`, `assigned_task`, and `temporary_task`:

| Column | Type | Notes |
|--------|------|--------|
| `weight` | Integer NOT NULL, default 3 | Explicit 1–10 |
| `weight_locked` | Boolean NOT NULL, default False | Staff cannot change when True |

Defaults table `task_weight_default`:

| scope | scope_key | priority | weight | max_weight | locked_by_default |
|-------|-----------|----------|--------|------------|-------------------|
| global | NULL | low/medium/high/critical | … | … | … |

Seed script: `web/scripts/seed_weights.py` (run inside app context).

Resolver: `web.apis.utils.resolve_Weights._resolve_weight(data, task=, department=, is_manager=)`:

- Uses priority defaults, clamps to max_weight.
- Respects lock for non-managers.
- **Bug fixed:** locked non-manager path must preserve `task.weight`, never assign the boolean `weight_locked` into `weight`.

All `get_summary()` methods expose `weight` and `weight_locked`.

---

## 5. Performance scoring (single formula)

Used by leaderboard and `/api/performance`:

```
score = (sum of weights of completed tasks) * 5
      - (sum of weights of overdue tasks) * 3
      + (attendance_days * 2)          # leaderboard only
      + (project_memberships * 1)      # leaderboard only
```

Overdue = `due_date < today` and status not in completed/cancelled (or done for temp tasks).

Sources unified where possible:

1. Project `Task`  
2. Daily `Assigned_Task` + `DailyTaskAssignee` (per-assignee status)  
3. `TemporaryTask`

---

## 6. Key HTTP APIs

| Method | Path | Role | Purpose |
|--------|------|------|---------|
| GET | `/api/daily-tasks` | staff+ | List duties |
| POST | `/api/daily-tasks` | staff+ | Create (managers may multi-assign) |
| PUT | `/api/daily-tasks/<id>` | staff+ | Update fields / own status / weight if unlocked |
| GET | `/api/daily-tasks/summary` | staff+ | Counts + `weighted_counts` |
| GET | `/api/task-weight-defaults` | admin+ | List priority defaults |
| PUT | `/api/task-weight-defaults` | admin+ | Set default weight / max / lock-by-default |
| GET | `/api/performance?days=30&user_id=` | manager+ | Staff ranking + weights |
| GET | `/api/performance/<user_id>/tasks` | manager+ or self | Task-level contributions |
| PUT | `/api/tasks/<project\|daily\|temp>/<id>/weight` | staff if unlocked; manager always | Update weight / lock |
| GET | `/api/dashboard/leaderboard` | admin/manager | Composite ranking |
| GET | `/api/dashboard/my-stats` | self | Personal weighted stats |

Pages:

| Path | Blueprint | Roles |
|------|-----------|--------|
| `/daily-tasks` | `daily_task_views` | authenticated |
| `/performance` | `performance_views` | admin, hr, dev, md, manager |

---

## 7. User delete — IntegrityError fix

**Symptom**

```
IntegrityError: Column 'user_id' cannot be null
SQL: UPDATE attendance SET user_id=%(user_id)s WHERE attendance.id = …
```

**Cause**

Hard `db.session.delete(user)` with relationship  
`cascade='all, delete-orphan'` on `User.attendance` makes SQLAlchemy **nullify** FKs on related rows still in the session.  
`attendance.user_id` is `nullable=False` → MySQL rejects the UPDATE.

Bulk `query.delete(synchronize_session=False)` does not remove instances from the identity map, so the subsequent `delete(user)` still tries to nullify.

**Fix (applied in two places)**

1. `web/auth/routes.py` → `delete_user`  
2. `web/main/routes.py` → `users` action=`del`

Both now **soft-delete** only:

```python
user.deleted = True
if hasattr(user, 'online'):
    user.online = False
db.session.commit()
# Do NOT call db.session.delete(user)
```

History (attendance, tasks, scores) remains for audit. Active lists already filter `User.deleted == False` / `deleted == 0`.

If you ever need a true hard delete, delete dependent rows with Core deletes, `session.expire_all()`, then delete the user—or rely on DB `ON DELETE CASCADE` with `passive_deletes=True` and no loaded children in the session.

---

## 8. Deploy checklist (Windows path example `C:\_\workforcev2`)

1. Copy updated tree (especially):
   - `web/auth/routes.py`
   - `web/main/routes.py`
   - `web/views/performance.py`
   - `web/templates/performance/`
   - `web/apis/tasks/task_weights.py`
   - `web/apis/utils/resolve_Weights.py`
   - `web/models/projects.py` (summaries)
   - `web/__init__.py`
2. Activate venv; install deps if needed: `pip install -r requirements.txt`
3. Migrations (if weight columns not yet applied):

   ```bat
   set FLASK_APP=app.py
   flask db upgrade
   ```

   Or run `web/scripts/seed_weights.py` inside app context after tables exist.
4. Restart the app process (IIS site / NSSM service / `waitress` / `gunicorn`).
5. Verify:

   ```bat
   flask routes | findstr performance
   flask routes | findstr daily-tasks
   ```

6. Login as admin → open `/performance` and `/daily-tasks`.  
7. Deactivate a test user and confirm no IntegrityError in `errors.log`.

---

## 9. Configuration notes

- `web/confiq.py` / `.env`: DB URI, secret key, mail, OAuth.  
- Logging writes to `errors.log` (RotatingFileHandler).  
- CSRF: many APIs use `@csrf.exempt` for JSON clients; browser forms still use CSRF tokens where applicable.

---

## 10. Extending weights

- Change global defaults via `PUT /api/task-weight-defaults` or seed script.  
- Department-scoped defaults: set `scope='department'`, `scope_key=<dept name>`.  
- Score coefficients (5 and 3) live in `dashboard_api` leaderboard and `task_weights.performance_*`—keep them in sync if you change policy.

---

## 11. Common failures

| Symptom | Likely cause | Action |
|---------|--------------|--------|
| `/performance` 404 | Blueprint not registered or files missing on server | Deploy files; restart; `flask routes` |
| `/performance` 403 | User lacks manage roles | Assign `manager`/`hr`/`admin`/… |
| Weight always 3 | UI not sending `weight`; old `get_summary` | Deploy board.html + model summaries |
| IntegrityError on delete | Hard delete still deployed | Deploy soft-delete routes |
| Leaderboard ignores daily tasks | Old dashboard_api | Deploy unified `_unified_tasks_for_user` version |

---

## 12. Security notes

- Soft-deleted users must stay excluded from login and staff pickers (`deleted` filter).  
- Weight lock is enforced server-side in `_resolve_weight` and `PUT .../weight`.  
- Performance APIs require manage roles (or self for own task list).
