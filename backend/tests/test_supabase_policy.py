import pytest
from fastapi import HTTPException
from app.models.user import UserRole
from app.services.supabase_auth import enforce_session_policy

@pytest.mark.parametrize("role,methods,aal,allowed", [
    (UserRole.TENANT, ["oauth"], "aal1", True),
    (UserRole.LANDLORD, ["password"], "aal1", True),
    (UserRole.LANDLORD, ["otp"], "aal1", False),
    (UserRole.TENANT, ["otp"], "aal1", False),
    (UserRole.TENANT, ["password"], "aal1", True),
    (UserRole.ADMIN, ["otp", "totp"], "aal2", False),
    (UserRole.LANDLORD, ["oauth"], "aal1", True),
    (UserRole.FIELD_AGENT, ["oauth"], "aal1", False),
    (UserRole.LANDLORD, ["oauth", "otp"], "aal1", False),
    (UserRole.FIELD_AGENT, ["otp"], "aal1", False),
    (UserRole.FIELD_AGENT, ["password"], "aal1", True),
    (UserRole.ADMIN, ["password"], "aal1", False),
    (UserRole.ADMIN, ["password", "totp"], "aal2", True),
    (UserRole.ADMIN, ["oauth", "totp"], "aal2", False),
    (UserRole.ADMIN, ["password"], "aal2", False),
])
def test_policy(role, methods, aal, allowed):
    claims = {"amr": [{"method": method} for method in methods], "aal": aal}
    if allowed:
        enforce_session_policy(role, claims)
    else:
        with pytest.raises(HTTPException) as exc:
            enforce_session_policy(role, claims)
        assert exc.value.status_code == 403
