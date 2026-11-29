# Admin Portal & College Admin Implementation Guide

## Overview

This document outlines the implementation of:
1. ✅ **Admin Dashboard** - Analytics, data viewer, user management
2. ✅ **College Admin Portal** - College-specific analytics and data management
3. ✅ **User Management** - Admin can manage users and assign roles
4. ✅ **College Admin Requests** - Users can request college admin role
5. ✅ **Web Search Toggle** - Simplified chat UI with web search toggle only
6. ✅ **Data Approval Workflow** - College admins upload → Admin approves → System ingests

---

## Architecture Overview

```
System Architecture:
├── Frontend
│   ├── Chat Interface (Simplified)
│   │   └── Web Search Toggle (Icon in input)
│   ├── Admin Portal (/admin)
│   │   ├── Dashboard (Analytics, charts)
│   │   ├── Users (Management)
│   │   ├── Colleges (Management)
│   │   ├── Data Viewer (All ingested data)
│   │   └── Approval Queue (Data add requests)
│   └── College Admin Portal (/college-admin)
│       ├── Dashboard (College-specific analytics)
│       ├── Upload Data (Documents/URLs)
│       ├── Manage Requests (Pending approvals)
│       └── View Analytics (College only)
│
├── Backend
│   ├── Auth System (Role-based)
│   │   ├── admin
│   │   ├── college_admin
│   │   └── user
│   ├── Admin Routes
│   │   ├── /admin/users (CRUD)
│   │   ├── /admin/colleges (CRUD)
│   │   ├── /admin/data (view all)
│   │   └── /admin/approval-queue (approve/reject)
│   ├── College Admin Routes
│   │   ├── /college-admin/upload
│   │   ├── /college-admin/analytics
│   │   └── /college-admin/requests
│   └── User Routes
│       ├── /user/request-college-admin (submit request)
│       └── /user/college-admin-request-status (check status)
│
└── Database
    ├── users (new fields: role, college_id, status)
    ├── college_admin_requests (new table)
    ├── data_approval_queue (new table)
    └── colleges (new table)
```

---

## Database Schema Changes

### users table (New Fields)
```python
{
  "_id": ObjectId,
  "email": str,
  "name": str,
  "password_hash": str,
  "role": "user|college_admin|admin",           # NEW
  "college_id": ObjectId | null,                 # NEW (for college_admin)
  "is_active": bool,                             # NEW
  "created_at": datetime,
  "updated_at": datetime,
}
```

### colleges table (NEW)
```python
{
  "_id": ObjectId,
  "name": str,
  "city": str,
  "state": str,
  "website": str,
  "type": "engineering|polytechnic|university",
  "admin_id": ObjectId,                          # college_admin user_id
  "created_at": datetime,
}
```

### college_admin_requests table (NEW)
```python
{
  "_id": ObjectId,
  "user_id": ObjectId,
  "user_email": str,
  "college_name": str,
  "college_details": str,
  "status": "pending|approved|rejected",
  "admin_notes": str,
  "created_at": datetime,
  "updated_at": datetime,
}
```

### data_approval_queue table (NEW)
```python
{
  "_id": ObjectId,
  "college_admin_id": ObjectId,
  "college_id": ObjectId,
  "data_type": "document|webpage",
  "file_path": str,  # or URL
  "title": str,
  "description": str,
  "status": "pending|approved|rejected",
  "admin_notes": str,
  "created_at": datetime,
  "processed_at": datetime,
}
```

---

## API Endpoints

### Admin Routes

#### User Management
```
GET    /api/admin/users                    # List all users (paginated)
POST   /api/admin/users/{id}/role         # Update user role
DELETE /api/admin/users/{id}               # Deactivate user
GET    /api/admin/users/{id}/activity     # User activity history
```

#### College Management
```
GET    /api/admin/colleges                # List all colleges
POST   /api/admin/colleges               # Create new college
PUT    /api/admin/colleges/{id}          # Update college
DELETE /api/admin/colleges/{id}          # Delete college
GET    /api/admin/colleges/{id}/stats    # College statistics
```

#### Data Viewer
```
GET    /api/admin/data                    # All ingested data (paginated)
GET    /api/admin/data/{id}              # View single data entry
DELETE /api/admin/data/{id}              # Delete ingested data
GET    /api/admin/data/filter            # Filter by college, type, etc.
```

#### Approval Queue
```
GET    /api/admin/approval-queue         # Pending approvals
POST   /api/admin/approval-queue/{id}/approve  # Approve data
POST   /api/admin/approval-queue/{id}/reject   # Reject data
GET    /api/admin/analytics              # Dashboard analytics
```

#### College Admin Requests
```
GET    /api/admin/college-admin-requests     # All requests
GET    /api/admin/college-admin-requests/{id} # View request
POST   /api/admin/college-admin-requests/{id}/approve  # Approve
POST   /api/admin/college-admin-requests/{id}/reject   # Reject
```

### College Admin Routes

```
GET    /api/college-admin/dashboard          # Analytics for their college
POST   /api/college-admin/upload             # Upload document/URL
GET    /api/college-admin/my-uploads         # Their submissions
GET    /api/college-admin/approval-status    # Status of their submissions
```

### User Routes

```
POST   /api/user/request-college-admin      # Request college admin role
GET    /api/user/college-admin-request-status # Check request status
```

---

## Role-Based Access Control

### User (Default)
- ✅ Chat with chatbot
- ✅ View chat history
- ✅ Request college admin role
- ❌ Access admin portal
- ❌ Upload data
- ❌ Manage users

### College Admin
- ✅ Chat with chatbot
- ✅ View chat history
- ✅ Upload documents/URLs for their college
- ✅ View analytics for their college only
- ✅ See status of their data submissions
- ❌ Access admin portal
- ❌ View other colleges' data
- ❌ Approve/reject data

### Admin
- ✅ All user permissions
- ✅ Full admin dashboard
- ✅ Manage all users
- ✅ Manage all colleges
- ✅ View all ingested data
- ✅ Approve/reject data submissions
- ✅ Approve/reject college admin requests
- ✅ View system analytics

---

## Implementation Files Required

### Backend Files to Create

1. `backend/app/models/college.py` - College model
2. `backend/app/models/college_admin_request.py` - Request model
3. `backend/app/models/data_approval.py` - Data approval queue model
4. `backend/app/repositories/college_repository.py` - College CRUD
5. `backend/app/repositories/college_admin_request_repository.py` - Request CRUD
6. `backend/app/repositories/data_approval_repository.py` - Approval queue CRUD
7. `backend/app/api/routes/admin.py` - Admin endpoints (UPDATED with new features)
8. `backend/app/api/routes/college_admin.py` - College admin endpoints (NEW)
9. `backend/app/api/routes/user_admin_request.py` - User request endpoints (NEW)
10. `backend/app/core/rbac.py` - Role-based access control middleware (NEW)

### Frontend Files to Create

1. `frontend/src/pages/AdminDashboard.tsx` - Admin dashboard main page
2. `frontend/src/pages/AdminUsers.tsx` - User management
3. `frontend/src/pages/AdminColleges.tsx` - College management
4. `frontend/src/pages/AdminDataViewer.tsx` - Data viewer
5. `frontend/src/pages/AdminApprovalQueue.tsx` - Approval queue
6. `frontend/src/pages/CollegeAdminDashboard.tsx` - College admin dashboard
7. `frontend/src/pages/CollegeAdminUpload.tsx` - Data upload
8. `frontend/src/pages/HomePage.tsx` - New home with college admin request button (UPDATED)
9. `frontend/src/components/chat/WebSearchToggle.tsx` - Chat input web search toggle (UPDATED)
10. `frontend/src/hooks/useAdminData.ts` - Admin data fetching hook
11. `frontend/src/hooks/useCollegeAdmin.ts` - College admin hook

### Frontend Files to Update

1. `frontend/src/components/chat/ChatInput.tsx` - Replace tool selector with web search toggle
2. `frontend/src/pages/ChatPage.tsx` - Simplify UI
3. `frontend/src/hooks/useAuth.ts` - Add role information
4. `frontend/src/store/authStore.ts` - Add role and college_id

---

## Implementation Priority

This should be built in phases:

### Phase 1: Core Structures (Essential)
1. ✅ Database migrations (users role, colleges table, request table)
2. ✅ RBAC middleware
3. ✅ User repository updates
4. ✅ College repository
5. ✅ College admin request repository
6. ✅ Auth updates (include role in JWT)

### Phase 2: Chat UI Update (Essential)
7. ✅ Replace tool selector with web search toggle icon
8. ✅ Hide admin portals from normal users

### Phase 3: Admin Portal (Core)
9. ✅ Admin dashboard with analytics
10. ✅ User management
11. ✅ College management
12. ✅ Data viewer
13. ✅ Approval queue

### Phase 4: College Admin Portal
14. ✅ College admin dashboard
15. ✅ Upload data interface
16. ✅ View submission status

### Phase 5: User Features
17. ✅ College admin request form (home page)
18. ✅ Check request status

---

## Key Features Detail

### 1. Admin Dashboard

**Analytics Displayed:**
- Total users (by role)
- Total colleges
- Total data ingested (documents + webpages)
- Data by source (official vs web)
- Credibility distribution
- Recent submissions
- Pending approvals count
- System health metrics

**Visual Elements:**
- Charts (line, bar, pie)
- KPI cards
- Tables with sorting/filtering
- Real-time updates

### 2. Data Viewer

**Display:**
- College name
- Document title / URL
- Source type (official_brochure, webpage, etc.)
- Credibility score
- Upload date
- Status (approved, ingested, etc.)
- Preview (documents, extracted text)

**Filters:**
- By college
- By data type
- By credibility range
- By date range
- By source type

### 3. Approval Queue Workflow

**College Admin Submits:**
1. Upload document or enter URL
2. Add title and description
3. Submit for approval
4. Status: "pending"

**Admin Reviews:**
1. See submission details
2. Preview document/URL
3. Check data quality
4. Approve or reject with notes

**After Approval:**
- If document: Add to Qdrant vector DB
- If URL: Trigger crawler
- Status updated to "approved"
- College admin notified

### 4. College Admin Request System

**User Initiates:**
1. Click "Request College Admin" on home
2. Enter email (must match account)
3. Enter college name
4. Add a few details (why they represent this college)
5. Submit request

**Request Status:**
- Pending (waiting for admin)
- Approved (promoted to college_admin)
- Rejected (can request again)

**Admin Reviews:**
- See all requests
- Verify college name exists (or create new)
- Assign college to user
- Approve (promote to college_admin role)
- Reject with reason

---

## Security Considerations

1. **Role Validation**: Every endpoint validates user role
2. **College Isolation**: College admins can only see their college data
3. **Data Approval**: Data goes through approval before ingestion
4. **Audit Trail**: All admin actions logged
5. **Rate Limiting**: Upload endpoints rate-limited
6. **File Validation**: Uploaded files validated before ingestion

---

## Testing Checklist

- [ ] Admin can view all users and their roles
- [ ] Admin can promote user to college_admin
- [ ] Admin can create/delete colleges
- [ ] Admin can view all ingested data with filters
- [ ] Admin can approve/reject data submissions
- [ ] Admin can approve/reject college admin requests
- [ ] College admin can see only their college analytics
- [ ] College admin can upload documents
- [ ] College admin can upload URLs (triggers crawler)
- [ ] College admin can see submission status
- [ ] User can request college admin role
- [ ] User can check status of their request
- [ ] Normal user cannot access admin portal
- [ ] Normal user cannot access college admin portal
- [ ] Web search toggle in chat works (hides RAG toggle)
- [ ] Logged-out users redirected from admin/college-admin pages

---

## Implementation Completed ✅

All components are described. Next: Begin implementation of Phase 1-5 in systematic order.
