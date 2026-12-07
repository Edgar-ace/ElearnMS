from .roles import resolve_user_role
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from urllib.parse import urlsplit


def account_roles(request):
    role_info = resolve_user_role(request)
    referer = request.META.get("HTTP_REFERER", "")
    if referer and url_has_allowed_host_and_scheme(
        referer,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ) and urlsplit(referer).path != request.path:
        back_url = referer
    else:
        back_url = reverse("dashboard")
    return {
        "is_admin_role": role_info.is_admin,
        "is_student_account": role_info.is_student,
        "is_instructor_account": role_info.is_instructor,
        "active_role_label": role_info.label,
        "back_url": back_url,
    }
