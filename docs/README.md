# Workforce documentation

| Document | Audience | Contents |
|----------|----------|----------|
| [USER_GUIDE.md](USER_GUIDE.md) | Staff, managers, HR, MD | How to use attendance, daily tasks, weights, performance |
| [TECHNICAL_GUIDE.md](TECHNICAL_GUIDE.md) | Developers & DevOps | Architecture, APIs, deploy, delete-user fix, performance route |

## Critical fixes in this release

1. **User delete IntegrityError** — soft-delete only (no `db.session.delete(user)`), so MySQL never receives `UPDATE attendance SET user_id=NULL`.
2. **Performance page** — route `GET /performance` via `performance_views` blueprint; ensure files are on the server and the process is restarted.
3. **Task weights** — explicit on create, visible on cards, editable when unlocked, lockable by admin; scoring formula documented in both guides.
