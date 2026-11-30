"""
Role-Based Access Control (RBAC) utilities.

Defines user roles and permission checks.
"""

from enum import Enum
from fastapi import HTTPException, Depends
from typing import Optional

class UserRole(str, Enum):
    USER = "user"
    COLLEGE_ADMIN = "college_admin"
    ADMIN = "admin"
    SUPERADMIN = "superadmin"


def require_role(*roles: UserRole):
    """Dependency to enforce role requirements on endpoints."""
    from app.core.security import get_current_user

    async def check_role(current_user: dict = Depends(get_current_user)):
        user_role = current_user.get("role", UserRole.USER)
        allowed_roles = {role.value for role in roles}
        if UserRole.ADMIN.value in allowed_roles:
            allowed_roles.add(UserRole.SUPERADMIN.value)
        if user_role not in allowed_roles:
            raise HTTPException(
                status_code=403,
                detail=f"Insufficient permissions. Required roles: {sorted(allowed_roles)}"
            )
        return current_user
    
    return check_role


def has_permission(user_role: str, resource: str, action: str) -> bool:
    """Check if user has permission for resource action."""
    
    permissions = {
        UserRole.ADMIN: {
            "users": ["read", "create", "update", "delete"],
            "colleges": ["read", "create", "update", "delete"],
            "data": ["read", "delete", "approve"],
            "approval_queue": ["read", "approve", "reject"],
            "analytics": ["read"],
            "college_admin_requests": ["read", "approve", "reject"],
        },
        UserRole.COLLEGE_ADMIN: {
            "own_college_data": ["read", "create"],
            "own_analytics": ["read"],
            "data_submissions": ["read", "create"],
            "approval_status": ["read"],
        },
        UserRole.USER: {
            "chat": ["read", "write"],
            "profile": ["read", "update"],
            "admin_request": ["create"],
        },
    }
    
    user_perms = permissions.get(user_role, {})
    resource_perms = user_perms.get(resource, [])
    
    return action in resource_perms


def can_access_college(user: dict, college_id: str) -> bool:
    """Check if user can access a specific college."""
    user_role = user.get("role", UserRole.USER)
    
    if user_role == UserRole.ADMIN:
        return True  # Admins can access all colleges
    
    if user_role == UserRole.COLLEGE_ADMIN:
        return str(user.get("college_id")) == str(college_id)
    
    return False
