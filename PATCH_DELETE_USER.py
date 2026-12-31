# PATCH_DELETE_USER.py
# Run ONCE on the Windows server from the project root (C:\_\workforcev2):
#
#   venv\Scripts\python.exe PATCH_DELETE_USER.py
#
# Then RESTART the Workforce app process / Windows service.

from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
AUTH = ROOT / "web" / "auth" / "routes.py"
MAIN = ROOT / "web" / "main" / "routes.py"
USERS = ROOT / "web" / "models" / "users.py"

NEW_DELETE = '''
def delete_user(username):
    """
    Soft-delete a user with a Core UPDATE only.
    Never call db.session.delete(user) — that nullifies attendance.user_id.
    """
    try:
        if not any(r.type in ('admin', 'hr', 'md', 'dev') for r in current_user.roles):
            return jsonify({'success': False, 'error': 'Insufficient privileges'}), 403

        user = db.session.scalar(sa.select(User).where(User.username == username))
        if not user:
            return jsonify({'success': False, 'error': 'User not found'}), 404
        if user.deleted:
            return jsonify({'success': False, 'error': 'User already deleted'}), 409
        if user.id == current_user.id:
            return jsonify({'success': False, 'error': 'You cannot delete your own account'}), 400

        uid = int(user.id)
        display = user.name or user.username

        db.session.execute(
            sa.text("UPDATE user SET deleted = 1 WHERE id = :id"),
            {"id": uid},
        )
        db.session.commit()

        current_app.logger.info("User %s soft-deleted by %s", username, current_user.username)
        return jsonify({
            'success': True,
            'message': f'{display} deactivated successfully',
        })
    except Exception as e:
        db.session.rollback()
        current_app.logger.exception("Error deleting user %s: %s", username, e)
        return jsonify({'success': False, 'error': 'Server error'}), 500
'''


def replace_function(path: Path, func_name: str, new_body: str, next_markers):
    text = path.read_text(encoding="utf-8", errors="replace")
    start = text.find(f"def {func_name}(")
    if start < 0:
        print(f"[SKIP] {func_name} not found in {path}")
        return False
    end = len(text)
    for marker in next_markers:
        idx = text.find(marker, start + 10)
        if idx > start and idx < end:
            end = idx
    path.write_text(
        text[:start] + new_body.rstrip() + "\n\n" + text[end:].lstrip(),
        encoding="utf-8",
    )
    print(f"[OK] Patched {func_name} in {path}")
    return True


def main():
    if not AUTH.exists():
        print(f"[ERROR] Not found: {AUTH}")
        print("Run this script from C:\\_\\workforcev2 (project root).")
        return 1

    replace_function(
        AUTH,
        "delete_user",
        NEW_DELETE,
        next_markers=[
            "#->for unverified",
            '@auth.route("/unverified"',
            "@auth.route('/unverified'",
        ],
    )

    if MAIN.exists():
        t = MAIN.read_text(encoding="utf-8", errors="replace")
        changed = False
        if "db.session.delete(user)" in t:
            t = t.replace("db.session.delete(user)", "pass  # hard-delete disabled")
            changed = True
        # Ensure soft-delete SQL runs in the del branch
        if "action == 'del'" in t and "UPDATE user SET deleted" not in t:
            t = t.replace(
                "pass  # hard-delete disabled",
                "db.session.execute(__import__('sqlalchemy').text("
                "'UPDATE user SET deleted = 1 WHERE id = :id'), {'id': user.id})",
            )
            # Also replace ORM soft-delete if present without SQL
            t = re.sub(
                r"user\.deleted\s*=\s*True\s*\n(?:\s*if hasattr\(user, 'online'\):.*?\n(?:\s*user\.online\s*=\s*False\s*\n)?)?",
                "db.session.execute(__import__('sqlalchemy').text("
                "'UPDATE user SET deleted = 1 WHERE id = :id'), {'id': user.id})\n",
                t,
                count=1,
            )
            changed = True
        if changed:
            MAIN.write_text(t, encoding="utf-8")
            print(f"[OK] Patched {MAIN}")
        else:
            print(f"[OK] {MAIN} already safe or no hard-delete found")

    if USERS.exists():
        t = USERS.read_text(encoding="utf-8", errors="replace")
        old = "cascade='all, delete-orphan', passive_deletes=True"
        new = "cascade='save-update, merge', passive_deletes=True"
        if old in t:
            USERS.write_text(t.replace(old, new), encoding="utf-8")
            print("[OK] User.attendance cascade softened")
        else:
            print("[INFO] attendance cascade already fixed or pattern differs")

    # Verify auth patch
    auth_txt = AUTH.read_text(encoding="utf-8", errors="replace")
    chunk_start = auth_txt.find("def delete_user")
    chunk = auth_txt[chunk_start : chunk_start + 900]
    if "UPDATE user SET deleted" in chunk and "exception(...)" not in chunk:
        print("\n[VERIFY OK] delete_user uses pure SQL soft-delete.")
    else:
        print("\n[VERIFY WARN] Open web\\auth\\routes.py and confirm delete_user body.")

    print("\n=== NEXT STEPS ===")
    print("1. Restart the Workforce Windows service / process completely.")
    print("2. Confirm the running code: search routes.py for 'UPDATE user SET deleted'.")
    print("3. If the app will not open, run:  venv\\Scripts\\python.exe app.py")
    print("   and read the console / errors.log for the real startup error.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
