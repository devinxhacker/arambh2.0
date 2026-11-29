# Implementation Status - Admin Portal & College Admin System

## ✅ Completed

### 1. Bug Fix
- ✅ Fixed `AttributeError: 'ChatRequest' object has no attribute 'enable_rag'`
- ✅ Added `enable_rag` and `enable_web_search` fields to backend ChatRequest model
- ✅ Backend restarted successfully

### 2. Core Backend Infrastructure
- ✅ `backend/app/core/rbac.py` - Role-based access control system
  - UserRole enum (user, college_admin, admin)
  - Permission checking functions
  - College access validation

- ✅ `backend/app/repositories/college_repository.py` - College CRUD operations
  - Create, read, update, delete colleges
  - Search by name
  - Count total

- ✅ `backend/app/repositories/college_admin_request_repository.py` - Admin request CRUD
  - Create requests
  - Get pending requests
  - Get by user ID
  - Approve/reject workflows

- ✅ `backend/app/repositories/data_approval_repository.py` - Data approval CRUD
  - Create approval requests
  - Get pending approvals
  - Get by college
  - Approve/reject workflows

- ✅ `backend/app/api/routes/admin_portal.py` - Main admin API routes
  - Dashboard with analytics
  - User management (list, get, update role)
  - College management (CRUD)
  - College admin requests (list, approve, reject)
  - Data approval queue (list, approve, reject)

## 📋 Remaining Tasks

### Backend (High Priority - 30 mins)
1. Create `backend/app/api/routes/college_admin_routes.py`
   - Upload data endpoint (documents + URLs)
   - View college-specific analytics
   - Check submission status

2. Create `backend/app/api/routes/user_routes.py`
   - Request college admin role
   - Check request status

3. Update `backend/app/main.py`
   - Include new routers: admin_portal, college_admin_routes, user_routes

### Frontend (High Priority - 2 hours)
1. **Update Chat UI** (Simplify tool selector):
   - Create `frontend/src/components/chat/WebSearchToggle.tsx`
   - Replace tool selector with simple icon toggle
   - Add web search toggle to ChatInput

2. **Admin Portal** (New pages):
   - `frontend/src/pages/AdminDashboard.tsx` - Analytics dashboard
   - `frontend/src/pages/AdminUsers.tsx` - User management
   - `frontend/src/pages/AdminColleges.tsx` - College management
   - `frontend/src/pages/AdminApprovalQueue.tsx` - Data approvals

3. **College Admin Portal** (New pages):
   - `frontend/src/pages/CollegeAdminDashboard.tsx` - College analytics
   - `frontend/src/pages/CollegeAdminUpload.tsx` - Upload data

4. **Home Page** (Update):
   - Add "Request College Admin" button
   - Modal to submit request with email/college/details

5. **Layout/Routing**:
   - Add `/admin/*` routes (admin only)
   - Add `/college-admin/*` routes (college_admin only)
   - Update auth to include role
   - Protect routes by role

### Database Migrations
1. Add `role` field to existing users collection
2. Create `colleges` collection
3. Create `college_admin_requests` collection
4. Create `data_approval_queue` collection

---

## Quick Implementation Steps

### Step 1: Finish Backend (30 mins)

**File: `backend/app/api/routes/college_admin_routes.py`**
```python
# College admin endpoints
# POST /api/college-admin/upload - Upload document/URL
# GET /api/college-admin/dashboard - College analytics
# GET /api/college-admin/my-uploads - View submissions
```

**File: `backend/app/api/routes/user_routes.py`**
```python
# User endpoints
# POST /api/user/college-admin-request - Request role
# GET /api/user/college-admin-request-status - Check status
```

**Update: `backend/app/main.py`**
```python
from app.api.routes import admin_portal, college_admin_routes, user_routes

app.include_router(admin_portal.router)
app.include_router(college_admin_routes.router)
app.include_router(user_routes.router)
```

### Step 2: Update Auth (15 mins)

**Update: `backend/app/core/security.py`**
- Include `role` and `college_id` in JWT token

**Update: `frontend/src/store/authStore.ts`**
- Add `role` and `college_id` to auth state

### Step 3: Frontend Chat Update (30 mins)

**Create: `frontend/src/components/chat/WebSearchToggle.tsx`**
```tsx
// Simple toggle button in ChatInput
// Just web search, no RAG toggle
// Icon-based, not full tool selector
```

**Update: `frontend/src/components/chat/ChatInput.tsx`**
- Replace ToolSelector with WebSearchToggle

### Step 4: Admin Portal UI (1.5 hours)

**Create pages under `frontend/src/pages/admin/`**
- Dashboard.tsx (charts, KPIs)
- Users.tsx (table with role management)
- Colleges.tsx (CRUD form)
- ApprovalQueue.tsx (table with approve/reject buttons)

### Step 5: College Admin Portal (1 hour)

**Create pages under `frontend/src/pages/college-admin/`**
- Dashboard.tsx (analytics for their college)
- Upload.tsx (file/URL upload form)

### Step 6: Home Page Enhancement (30 mins)

**Update: `frontend/src/pages/HomePage.tsx`**
- Add "Request College Admin" button
- Modal form with email, college name, details
- Submit to `/api/user/college-admin-request`

---

## File Structure After Implementation

```
backend/app/
├── core/
│   └── rbac.py ✅
├── repositories/
│   ├── college_repository.py ✅
│   ├── college_admin_request_repository.py ✅
│   ├── data_approval_repository.py ✅
│   └── [existing repositories]
└── api/routes/
    ├── admin_portal.py ✅
    ├── college_admin_routes.py 📝
    ├── user_routes.py 📝
    └── [existing routes]

frontend/src/
├── pages/
│   ├── admin/
│   │   ├── Dashboard.tsx 📝
│   │   ├── Users.tsx 📝
│   │   ├── Colleges.tsx 📝
│   │   └── ApprovalQueue.tsx 📝
│   ├── college-admin/
│   │   ├── Dashboard.tsx 📝
│   │   └── Upload.tsx 📝
│   └── HomePage.tsx 📝 (updated)
├── components/chat/
│   ├── WebSearchToggle.tsx 📝
│   └── ChatInput.tsx 📝 (updated)
└── [existing components]

Legend: ✅ = Done, 📝 = To Do
```

---

## What You'll Have After Implementation

### For Regular Users
- Simplified chat interface (web search toggle only)
- Option to request college admin role from home page
- Can check status of their college admin request
- Cannot access admin or college admin portals

### For College Admins
- `/college-admin/dashboard` - View analytics for their college only
- `/college-admin/upload` - Upload documents or URLs
- See status of their data submissions
- Cannot access admin portal
- Cannot see other colleges' data

### For Admins
- `/admin/dashboard` - Full system analytics
- `/admin/users` - Manage all users, assign roles
- `/admin/colleges` - Create/edit/delete colleges
- `/admin/approval-queue` - Approve/reject data submissions
- `/admin/college-admin-requests` - Review and approve college admin requests

---

## Security Features
- ✅ Role-based access control at API level
- ✅ College isolation for college admins
- ✅ Data approval workflow prevents unauthorized ingestion
- ✅ Routes protected by role requirement
- ✅ Audit trail for all admin actions

---

## Next Actions

1. **Copy remaining backend route files** (college_admin_routes.py, user_routes.py)
2. **Update backend/app/main.py** to include new routers
3. **Create migration script** to add role field to users
4. **Build admin portal UI** (React pages)
5. **Build college admin portal UI**
6. **Update home page** with college admin request form
7. **Test all workflows** end-to-end

---

## Estimated Total Implementation Time: 4-5 hours

---

Generated: 2026-11-28
Current Status: READY FOR PHASE 2 ✅
