# CHECK_STARTUP.py
# Diagnose why the app won't open on the Windows server.
# Run from C:\_\workforcev2:
#   venv\Scripts\python.exe CHECK_STARTUP.py

import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

print("=== Workforce startup check ===")
print("Root:", ROOT)
print("Python:", sys.version)

# 1. Config / env
print("\n[1] Config")
try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / "web" / ".env")
    print("  .env loaded (if present)")
except Exception as e:
    print("  dotenv:", e)

# 2. Import app factory
print("\n[2] Import create_app")
try:
    from web import create_app
    print("  OK")
except Exception:
    traceback.print_exc()
    print("\nFAILED importing web.create_app — fix the error above.")
    sys.exit(1)

# 3. Create app
print("\n[3] create_app()")
try:
    app = create_app()
    print("  OK")
except Exception:
    traceback.print_exc()
    print("\nFAILED create_app — fix the error above (DB URI, missing module, etc.).")
    sys.exit(1)

# 4. List critical routes
print("\n[4] Routes")
with app.app_context():
    rules = sorted({r.rule for r in app.url_map.iter_rules()})
    for want in ("/performance", "/daily-tasks", "/api/performance", "/"):
        status = "FOUND" if want in rules or any(want in r for r in rules) else "MISSING"
        print(f"  {status}: {want}")

# 5. DB ping
print("\n[5] Database")
try:
    from web.models import db
    with app.app_context():
        db.session.execute(db.text("SELECT 1"))
        print("  DB connection OK")
except Exception:
    traceback.print_exc()
    print("  DB FAILED — check confiq.py / .env SQLALCHEMY_DATABASE_URI")

# 6. delete_user source check
print("\n[6] delete_user source")
routes = ROOT / "web" / "auth" / "routes.py"
txt = routes.read_text(encoding="utf-8", errors="replace")
start = txt.find("def delete_user")
chunk = txt[start : start + 800] if start >= 0 else ""
if "UPDATE user SET deleted" in chunk:
    print("  SAFE: pure SQL soft-delete is present")
elif "db.session.delete(user)" in chunk:
    print("  UNSAFE: still hard-deletes — run PATCH_DELETE_USER.py")
elif "user.deleted = True" in chunk:
    print("  PARTIAL: ORM soft-delete (better than hard delete)")
else:
    print("  UNKNOWN: open web/auth/routes.py and inspect delete_user")
if "exception(...)" in chunk:
    print("  WARNING: still has logger.exception(...) — OLD file on disk")

print("\n=== Done ===")
print("If create_app OK, start with:")
print("  venv\\Scripts\\python.exe app.py")
print("Or your Windows service command. Check errors.log for runtime errors.")
