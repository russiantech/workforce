

from flask import Blueprint, request, jsonify, current_app
from flask_login import login_required, current_user
from sqlalchemy import select

from web import csrf, db
from web.apis.utils.resolve_Weights import _resolve_weight
from web.models.task_weight_config import TaskWeightDefault
from web.models.users import User, Role
from web.models.projects import TemporaryTask,TEMP_TASK_PRIORITIES, TEMP_TASK_STATUSES
from web.models.staff_roles import (
    StaffRole, StaffRoleAssignment,
    SYSTEM_ROLES, KPI_HINTS, 
)
from web.models import Notification
from web.utils.user_role import has_role

weight_bp = Blueprint('task_weight_api', __name__)

# ─────────────────────────────────────────────────────────────────────────────
# INTERNAL HELPERS
# ─────────────────────────────────────────────────────────────────────────────

def _dn(user):
    """Display name for a user."""
    if not user:
        return 'Unknown'
    return (user.name or '').strip() or user.username or str(user.id)


def _is_admin(user):
    return has_role(user, ['admin', 'md', 'hr', 'dev'])


def _can_manage(user):
    return has_role(user, ['admin', 'md', 'hr', 'dev', 'manager'])


def _notify(user_id, title, message, path='/roles/my-role'):
    if not user_id or user_id == current_user.id:
        return
    db.session.add(Notification(
        user_id=user_id, title=title, message=message,
        file_path=path, image=current_user.photo or '',
    ))


def _parse_list(data, key):
    """Accept a JSON array or newline/pipe-separated string."""
    val = data.get(key)
    if val is None:
        return None
    if isinstance(val, list):
        return [str(v).strip() for v in val if str(v).strip()]
    import re
    return [s.strip() for s in re.split(r'[\|\n]', str(val)) if s.strip()]


def _get_or_create_role_obj(type_key):
    """
    Return the Role ORM object for the given type key, creating it if needed.
    Role.type is the unique permission key (e.g. 'admin', 'dev').
    """
    obj = Role.query.filter_by(type=type_key).first()
    if not obj:
        obj = Role(type=type_key)
        db.session.add(obj)
        db.session.flush()
    return obj


@weight_bp.route('/task-weight-defaults', methods=['GET'])
@login_required
@csrf.exempt
def list_weight_defaults():
    if not _is_admin(current_user):
        return jsonify({'error': 'Permission denied'}), 403
    rows = TaskWeightDefault.query.all()
    return jsonify({'defaults': [
        {'id': r.id, 'scope': r.scope, 'scope_key': r.scope_key,
         'priority': r.priority, 'weight': r.weight,
         'max_weight': r.max_weight, 'locked_by_default': r.locked_by_default}
        for r in rows
    ]}), 200


@weight_bp.route('/task-weight-defaults', methods=['PUT'])
@login_required
@csrf.exempt
def set_weight_default():
    if not _is_admin(current_user):
        return jsonify({'error': 'Permission denied'}), 403
    data = request.get_json(force=True) or {}
    priority = data.get('priority', 'medium')
    scope = data.get('scope', 'global')
    scope_key = data.get('scope_key') or None

    row = TaskWeightDefault.query.filter_by(
        scope=scope, scope_key=scope_key, priority=priority
    ).first()
    if not row:
        row = TaskWeightDefault(scope=scope, scope_key=scope_key, priority=priority)
        db.session.add(row)

    row.weight = max(1, min(int(data.get('weight', 3)), 10))
    row.max_weight = max(1, min(int(data.get('max_weight', 10)), 10))
    row.locked_by_default = bool(data.get('locked_by_default', False))
    row.created_by = current_user.id

    db.session.commit()
    return jsonify({'message': 'Default updated', 'default': {
        'priority': priority, 'weight': row.weight,
        'max_weight': row.max_weight, 'locked': row.locked_by_default
    }}), 200

# ─────────────────────────────────────────────────────────────────────────────
# PERFORMANCE TRACKING (weights visible, contribution to rating clear)
# ─────────────────────────────────────────────────────────────────────────────

@weight_bp.route('/performance', methods=['GET'])
@login_required
@csrf.exempt
def performance_overview():
    """
    Staff performance overview for admin / MD / manager / HR.
    Returns leaderboard-style rows with weighted task stats so weights
    are never silent in scoring.
    Query: ?days=30&user_id=<optional single staff>
    """
    if not _can_manage(current_user):
        return jsonify({'error': 'Permission denied'}), 403

    from datetime import date, timedelta
    from web.models.projects import Task, TemporaryTask, Assigned_Task, DailyTaskAssignee

    days = request.args.get('days', 30, type=int)
    days = max(1, min(days, 365))
    d_from = date.today() - timedelta(days=days - 1)
    today = date.today()
    filter_uid = request.args.get('user_id', type=int)

    users_q = User.query.filter_by(deleted=False)
    if filter_uid:
        users_q = users_q.filter_by(id=filter_uid)
    users = users_q.order_by(User.name).all()

    rows = []
    for u in users:
        # Collect tasks assigned to this user across sources
        items = []

        # Project tasks
        for t in Task.query.filter(
            Task.deleted == False,
            db.or_(Task.user_id == u.id, Task.assigned_to_id == u.id),
        ).all():
            w = getattr(t, 'weight', 3) or 3
            items.append({
                'id': t.id, 'source': 'project',
                'title': (t.description or '')[:80],
                'status': t.status,
                'priority': getattr(t, 'priority', 'medium') or 'medium',
                'weight': w,
                'weight_locked': bool(getattr(t, 'weight_locked', False)),
                'due_date': t.due_date.isoformat() if t.due_date else None,
                'completed': t.status == 'completed',
                'overdue': bool(t.due_date and t.due_date < today and t.status not in ('completed', 'cancelled')),
            })

        # Daily tasks (per-assignee)
        for a in DailyTaskAssignee.query.filter_by(user_id=u.id, deleted=False).all():
            task = a.task
            if not task or getattr(task, 'deleted', False):
                continue
            w = getattr(task, 'weight', 3) or 3
            items.append({
                'id': task.id, 'source': 'daily',
                'title': task.title or (task.detail or '')[:80],
                'status': a.status,
                'priority': task.priority or 'medium',
                'weight': w,
                'weight_locked': bool(task.weight_locked),
                'due_date': task.due_date.isoformat() if task.due_date else None,
                'completed': a.status == 'completed',
                'overdue': bool(task.due_date and task.due_date < today and a.status not in ('completed', 'cancelled')),
            })

        # Temp tasks
        for tt in TemporaryTask.query.filter_by(assigned_to=u.id, is_deleted=False).all():
            w = getattr(tt, 'weight', 3) or 3
            items.append({
                'id': tt.id, 'source': 'temp',
                'title': tt.title,
                'status': tt.status,
                'priority': tt.priority or 'medium',
                'weight': w,
                'weight_locked': bool(getattr(tt, 'weight_locked', False)),
                'due_date': tt.due_date.isoformat() if tt.due_date else None,
                'completed': tt.status in ('done', 'completed'),
                'overdue': bool(tt.due_date and tt.due_date < today and tt.status not in ('done', 'completed', 'cancelled')),
            })

        total_w = sum(i['weight'] for i in items)
        done_w = sum(i['weight'] for i in items if i['completed'])
        overdue_w = sum(i['weight'] for i in items if i['overdue'])
        done_n = sum(1 for i in items if i['completed'])
        overdue_n = sum(1 for i in items if i['overdue'])

        # Explicit score formula (same as leaderboard): +5 per completed weight unit, -3 per overdue weight unit
        score = done_w * 5 - overdue_w * 3

        rows.append({
            'user_id': u.id,
            'name': _dn(u),
            'username': u.username,
            'photo': u.photo,
            'tasks_total': len(items),
            'tasks_done': done_n,
            'tasks_overdue': overdue_n,
            'weighted_total': total_w,
            'weighted_done': done_w,
            'weighted_overdue': overdue_w,
            'completion_rate': round(done_w / total_w * 100, 1) if total_w else 0,
            'score': max(score, 0),
            'score_formula': f'+{done_w}*5 − {overdue_w}*3',
            'tasks': items if filter_uid else None,  # full task list only when drilling into one user
        })

    rows.sort(key=lambda r: r['score'], reverse=True)
    for i, r in enumerate(rows, 1):
        r['rank'] = i

    return jsonify({
        'days': days,
        'score_legend': {
            'completed_weight_pts': 5,
            'overdue_weight_pts': -3,
            'note': 'Each task carries an explicit weight (1–10). Completed weight units add 5 pts each; overdue weight units subtract 3 pts each.',
        },
        'staff': rows,
    }), 200


@weight_bp.route('/performance/<int:user_id>/tasks', methods=['GET'])
@login_required
@csrf.exempt
def performance_user_tasks(user_id):
    """Tabular task list for one staff member with weights and score contribution."""
    if not _can_manage(current_user) and current_user.id != user_id:
        return jsonify({'error': 'Permission denied'}), 403

    # Reuse overview with user filter
    with current_app.test_request_context(f'/api/performance?user_id={user_id}&days={request.args.get("days", 30)}'):
        pass

    # Inline the same collection for this user
    from datetime import date
    from web.models.projects import Task, TemporaryTask, Assigned_Task, DailyTaskAssignee

    u = User.query.get(user_id)
    if not u or u.deleted:
        return jsonify({'error': 'User not found'}), 404

    today = date.today()
    items = []

    for t in Task.query.filter(
        Task.deleted == False,
        db.or_(Task.user_id == u.id, Task.assigned_to_id == u.id),
    ).all():
        w = getattr(t, 'weight', 3) or 3
        completed = t.status == 'completed'
        overdue = bool(t.due_date and t.due_date < today and t.status not in ('completed', 'cancelled'))
        contrib = (w * 5) if completed else ((-w * 3) if overdue else 0)
        items.append({
            'id': t.id, 'source': 'project',
            'title': (t.description or '')[:120],
            'status': t.status,
            'priority': getattr(t, 'priority', 'medium') or 'medium',
            'weight': w,
            'weight_locked': bool(getattr(t, 'weight_locked', False)),
            'due_date': t.due_date.isoformat() if t.due_date else None,
            'completed': completed,
            'overdue': overdue,
            'score_contribution': contrib,
        })

    for a in DailyTaskAssignee.query.filter_by(user_id=u.id, deleted=False).all():
        task = a.task
        if not task or getattr(task, 'deleted', False):
            continue
        w = getattr(task, 'weight', 3) or 3
        completed = a.status == 'completed'
        overdue = bool(task.due_date and task.due_date < today and a.status not in ('completed', 'cancelled'))
        contrib = (w * 5) if completed else ((-w * 3) if overdue else 0)
        items.append({
            'id': task.id, 'source': 'daily',
            'title': task.title or (task.detail or '')[:120],
            'status': a.status,
            'priority': task.priority or 'medium',
            'weight': w,
            'weight_locked': bool(task.weight_locked),
            'due_date': task.due_date.isoformat() if task.due_date else None,
            'completed': completed,
            'overdue': overdue,
            'score_contribution': contrib,
        })

    for tt in TemporaryTask.query.filter_by(assigned_to=u.id, is_deleted=False).all():
        w = getattr(tt, 'weight', 3) or 3
        completed = tt.status in ('done', 'completed')
        overdue = bool(tt.due_date and tt.due_date < today and tt.status not in ('done', 'completed', 'cancelled'))
        contrib = (w * 5) if completed else ((-w * 3) if overdue else 0)
        items.append({
            'id': tt.id, 'source': 'temp',
            'title': tt.title,
            'status': tt.status,
            'priority': tt.priority or 'medium',
            'weight': w,
            'weight_locked': bool(getattr(tt, 'weight_locked', False)),
            'due_date': tt.due_date.isoformat() if tt.due_date else None,
            'completed': completed,
            'overdue': overdue,
            'score_contribution': contrib,
        })

    items.sort(key=lambda x: (not x['completed'], -x['weight'], x['title'] or ''))

    total_w = sum(i['weight'] for i in items)
    done_w = sum(i['weight'] for i in items if i['completed'])
    overdue_w = sum(i['weight'] for i in items if i['overdue'])
    score = max(done_w * 5 - overdue_w * 3, 0)

    return jsonify({
        'user': {'id': u.id, 'name': _dn(u), 'username': u.username, 'photo': u.photo},
        'summary': {
            'tasks_total': len(items),
            'weighted_total': total_w,
            'weighted_done': done_w,
            'weighted_overdue': overdue_w,
            'score': score,
            'score_formula': f'(completed weight {done_w} × 5) − (overdue weight {overdue_w} × 3)',
        },
        'tasks': items,
    }), 200


@weight_bp.route('/tasks/<source>/<int:task_id>/weight', methods=['PUT'])
@login_required
@csrf.exempt
def update_task_weight(source, task_id):
    """
    Update weight (and optional lock) on any task type.
    source: project | daily | temp
    Body: { weight: int, weight_locked?: bool }
    Staff may change weight only when unlocked; admin/manager may always change and lock.
    """
    data = request.get_json(force=True) or {}
    is_mgr = _can_manage(current_user)

    from web.models.projects import Task, TemporaryTask, Assigned_Task

    task = None
    if source == 'project':
        task = Task.query.filter_by(id=task_id, deleted=False).first()
    elif source == 'daily':
        task = Assigned_Task.query.filter_by(id=task_id, deleted=False).first()
    elif source == 'temp':
        task = TemporaryTask.query.filter_by(id=task_id, is_deleted=False).first()
    else:
        return jsonify({'error': 'Invalid source; use project, daily, or temp'}), 400

    if not task:
        return jsonify({'error': 'Task not found'}), 404

    if getattr(task, 'weight_locked', False) and not is_mgr:
        return jsonify({'error': 'Weight is locked by admin'}), 403

    if 'weight' not in data:
        return jsonify({'error': 'weight is required'}), 400

    try:
        new_w = int(data['weight'])
    except (TypeError, ValueError):
        return jsonify({'error': 'weight must be an integer'}), 400

    priority = getattr(task, 'priority', 'medium') or 'medium'
    _, max_w, _ = TaskWeightDefault.get_weight(priority)
    task.weight = max(1, min(new_w, max_w))

    if is_mgr and 'weight_locked' in data:
        task.weight_locked = bool(data['weight_locked'])

    db.session.commit()
    return jsonify({
        'message': 'Weight updated',
        'weight': task.weight,
        'weight_locked': bool(task.weight_locked),
        'score_if_completed': task.weight * 5,
        'score_if_overdue': -(task.weight * 3),
    }), 200
