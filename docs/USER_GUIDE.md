# Workforce — User Guide (Non-Technical)

**Who this is for:** Staff, managers, HR, MD, and admins who use the app day to day.

---

## 1. What is Workforce?

Workforce is your organisation’s staff operations system. It helps you:

- Track **attendance** (sign-in / sign-out)
- Manage **daily duties** and **project tasks**
- Assign clear **weights** to work so performance is fair and transparent
- See **who is performing well** and where support is needed
- Manage **roles**, staff profiles, and notifications

Nothing important is scored “in secret”: every task shows its weight, and performance scores are built from those weights.

---

## 2. Signing in

1. Open the Workforce URL provided by your organisation.
2. Enter your **username** (or email) and **password**.
3. If your account is not verified yet, follow the email link or ask HR to resend verification.

If you forget your password, use **Forgot password** on the sign-in page and check your email.

---

## 3. Home / Dashboard

After login you land on the **dashboard**. Depending on your role you may see:

- Your recent tasks and assigned duties  
- Attendance summary  
- Project health  
- Personal performance stats  

Managers and admins also see organisation-wide numbers and a path to the **Performance** page.

---

## 4. Attendance

- **Sign in** when you start work; **sign out** when you finish (if your organisation uses that flow).
- HR and managers can review attendance history, filters, and reports.
- Attendance contributes a small, fixed part of the performance score (see Performance below).

---

## 5. Daily tasks (duties)

Go to **Daily Tasks** (menu or `/daily-tasks`).

### For everyone

- See tasks in columns: **Pending → In Progress → Completed → Missed**
- Open a task to:
  - Update **your** progress status  
  - **Log what you did** (work log)  
- Each card shows:
  - Title and description  
  - **Weight** (e.g. `W3`) — how much this task counts toward performance  
  - Priority and due date  
  - How many assignees have finished  

### Creating or editing a task

- Staff can create a task for **themselves**.
- Managers can **assign** to one or more staff members.

When you create or edit a task you set:

| Field | Meaning |
|--------|---------|
| Title / Description | What needs to be done |
| Priority | Low / Medium / High / Critical |
| **Weight (1–10)** | How heavily this task counts in performance |
| Due date | When it should be finished |
| **Lock weight** (managers only) | Prevents staff from changing the weight later |

**Weight rubric (suggested defaults):**

| Priority  | Typical weight |
|-----------|----------------|
| Low       | 2              |
| Medium    | 3              |
| High      | 5              |
| Critical  | 8              |

You can adjust the number; managers may **lock** it so it cannot be changed by staff.

**How weight affects your score**

- When the task is **completed**: you gain **5 points × weight**  
- When it is **overdue** (past due and not completed): you lose **3 points × weight**  

So a weight-5 completed task is worth +25; the same task overdue costs −15.

---

## 6. Performance page (managers, HR, MD, admin)

Open **Performance** from Daily Tasks (Performance button) or go to `/performance`.

### Staff ranking table

For each person you see:

- Rank  
- Number of tasks, done, overdue  
- **Weight done / total weight**  
- Completion %  
- **Score** (from the formula above)  

Click a row or **Tasks** to open that person’s breakdown.

### Task breakdown table

For one staff member:

| Column | Meaning |
|--------|---------|
| Task | Title |
| Source | Project, daily duty, or temporary |
| Status | Pending / in progress / completed / … |
| Priority | Low → Critical |
| **Weight** | Explicit weight (lock icon if locked) |
| Due | Due date |
| **Score contribution** | Points this task is adding or subtracting right now |

Admins can **edit weight** and **lock** from this table without opening each task.

### Score legend (always visible on the page)

> Each task has a weight (1–10).  
> **+5 × weight** when completed · **−3 × weight** when overdue.  
> Admin can lock a weight so staff cannot change it.

---

## 7. Projects & project tasks

If your organisation uses projects:

- Managers create projects and milestones.  
- Tasks on a project also carry **weight** and **lock**, same rules as daily duties.  
- Completing project tasks feeds the **same** performance score as daily and temporary tasks.

---

## 8. Roles & permissions (plain language)

| Role | Typical access |
|------|----------------|
| **Staff** | Own tasks, own attendance, update progress, set weight only if unlocked |
| **Manager** | Assign tasks, see team performance, set/lock weights |
| **HR** | Staff accounts, roles, attendance oversight, performance |
| **MD / Admin / Dev** | Full access including weight defaults and system settings |

If a page returns **403**, you are signed in but not allowed for that action.  
If it returns **404**, the link may be wrong or the feature is not deployed—contact your admin.

---

## 9. Notifications

- New assignments, status changes, and important updates appear in the **notification bell**.  
- Many updates also send an **email** with a link back to the task.

---

## 10. Deactivating a staff account

Only **HR / admin / MD / dev** can deactivate a user.

- Deactivation is a **soft delete**: the person no longer appears in active staff lists.  
- Attendance and task history are **kept** for audit and past performance.  
- You cannot deactivate your own account.

---

## 11. Quick tips

1. Always set a sensible **weight** when creating a task—don’t leave scoring to chance.  
2. Use **priority** first; weight will often follow the rubric automatically.  
3. **Lock** critical weights so they stay fair across the team.  
4. Log work on daily tasks so managers see progress, not only status.  
5. Check **Performance** weekly if you manage people—weights make the ranking explainable.

---

## 12. Getting help

- Technical issues (login errors, blank pages): contact your system administrator.  
- Process questions (how weights should be set in your department): ask your manager or HR.  
- Product behaviour is described further in the **Technical Guide** for implementers.
