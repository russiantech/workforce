from web.models.task_weight_config import TaskWeightDefault


def _resolve_weight(data, task=None, department=None, is_manager=False):
    """
    Returns (weight, locked) for a task being created or updated.

    Rules
    -----
    - Weight is always explicit (never silent): caller may pass data['weight'],
      otherwise the priority-based default from TaskWeightDefault is used.
    - Weight is clamped to [1, max_weight] for the priority/department.
    - If the existing task is locked and the caller is not a manager, the
      existing weight is preserved (cannot be changed by staff).
    - Managers/admins may set weight_locked to freeze further staff edits.
    """
    priority = (data.get('priority') or (task.priority if task else None) or 'medium')
    default_w, max_w, locked_default = TaskWeightDefault.get_weight(priority, department)

    # Lock state
    if is_manager and 'weight_locked' in data:
        locked = bool(data['weight_locked'])
    elif task is not None:
        locked = bool(task.weight_locked)
    else:
        locked = bool(locked_default)

    # Requested weight
    if 'weight' in data and data['weight'] is not None and str(data['weight']).strip() != '':
        try:
            requested = int(data['weight'])
        except (ValueError, TypeError):
            requested = default_w
    elif task is not None:
        requested = task.weight
    else:
        requested = default_w

    weight = min(max(requested, 1), max_w)

    # Locked task: non-managers cannot change weight
    if task is not None and task.weight_locked and not is_manager:
        weight = task.weight

    return weight, locked
