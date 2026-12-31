# web/views/performance.py
"""
Workforce — Performance tracking page (weights + ratings)

Register:
    from web.views.performance import performance_views_bp
    app.register_blueprint(performance_views_bp)

    GET /performance  → performance/index.html  (admin / manager / MD / HR)
"""

from flask import Blueprint, render_template, abort
from flask_login import login_required, current_user

from web.models.users import User
from web.utils.user_role import has_role

performance_views_bp = Blueprint('performance_views', __name__)

MANAGE_ROLES = ['admin', 'hr', 'dev', 'md', 'manager']


@performance_views_bp.route('/performance')
@login_required
def performance_page():
    """Track staff performance with explicit task weights and score contribution."""
    if not has_role(current_user, MANAGE_ROLES):
        abort(403)

    staff = User.query.filter_by(deleted=False).order_by(User.name).all()
    return render_template(
        'performance/index.html',
        staff=staff,
        is_admin=has_role(current_user, ['admin', 'md', 'hr', 'dev']),
    )
