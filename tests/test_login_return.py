"""Full-site sign-in behind a proxy, with a temporary DB and local SMS codes."""
from urllib.parse import parse_qs, urlencode, urlsplit

import pytest
from werkzeug.security import generate_password_hash

from models import Invite, User, get_session
from tests.test_legal import add_sms_and_invite, registration_data

UPSTREAM = "http://127.0.0.1:443"


@pytest.fixture(params=["password", "sms"])
def credentials(client, request):
    s = get_session()
    member = s.get(User, "member-a")
    member.phone = "13800005678"
    member.password_hash = generate_password_hash("test-only-password")
    s.commit()
    data = {"login_mode": request.param, "phone": member.phone}
    if request.param == "sms":
        response = client.post("/api/sms-code", json={"phone": data["phone"], "purpose": "login"})
        data["code"] = response.json["dev_code"]
    else:
        data["password"] = "test-only-password"
    return data


def test_anonymous_family_redirect_ignores_upstream_host(client):
    result = client.get("/f/2daab4ad/more", base_url=UPSTREAM)
    assert result.status_code == 302
    assert result.location == "/login?next=/f/2daab4ad/more"


def test_proxy_login_round_trip_preserves_query_and_session(client, credentials):
    target = "/f/a/more?from=one%26two&tag=%E5%AE%B6&tag=2"
    gate = client.get(target, base_url=UPSTREAM)
    assert parse_qs(urlsplit(gate.location).query) == {"next": [target]}
    result = client.post(gate.location, base_url=UPSTREAM, data=credentials)
    assert result.location == target
    page = client.get(result.location, base_url=UPSTREAM)
    assert page.status_code == 200 and "Alpha Family" in page.text


def test_old_proxy_login_link_returns_to_original_family_on_public_site(client, credentials):
    result = client.post("/login?next=http://127.0.0.1:443/f/a/more", data=credentials)
    assert result.location == "/f/a/more"
    assert client.get(result.location).status_code == 200
    assert client.get("/f/b/more").status_code == 404


def test_published_origin_is_reduced_to_local_path(app, client, credentials):
    app.config["PUBLIC_BASE_URL"] = "https://public.example"
    result = client.post("/login?next=https://public.example/account?family_id=a", data=credentials)
    assert result.location == "/account?family_id=a"


def test_invitation_return_preserves_confirmation_page(client, credentials):
    add_sms_and_invite()
    s = get_session()
    s.get(Invite, "invite-test").family_id = "b"
    s.commit()
    result = client.post("/login?next=/join/legal-test-invite", data=credentials)
    assert result.location == "/join/legal-test-invite"
    assert "确认加入" in client.get(result.location).text


def test_foreign_return_never_leaves_site_after_authentication(client, credentials):
    result = client.post("/login?next=https://outside.invalid/f/a/more", data=credentials)
    assert result.location == "/"
    assert client.get("/f/a/more").status_code == 200


@pytest.mark.parametrize("target", [
    "https://outside.invalid/f/a/more", "//outside.invalid", "///outside.invalid",
    "/\\outside.invalid", "/%2foutside.invalid", "/\n/outside.invalid",
    "http://127.0.0.1:443//outside.invalid", "http://[", "/login", "/logout",
    "/register", "/f/a/story/public-a/comment", "/missing",
])
def test_unusable_returns_fall_back_to_home(app, target):
    from navigation import login_return
    with app.test_request_context("/login"):
        assert login_return(target) == "/"


def test_registration_filters_return_too(client):
    add_sms_and_invite()
    result = client.post("/register?" + urlencode({"next": "//outside.invalid"}), data=registration_data())
    assert result.location == "/"
