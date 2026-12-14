from app.auth.guard import required_role
from app.auth.passwords import check_strength, hash_password, verify_password


def test_password_hash_round_trip_and_salt():
    stored = hash_password("ReviewMe-2026")
    assert stored.startswith("scrypt$") and stored != hash_password("ReviewMe-2026")
    assert verify_password("ReviewMe-2026", stored)
    assert not verify_password("reviewme-2026", stored)
    assert not verify_password("anything", "not-a-hash")


def test_weak_passwords_are_refused():
    for weak in ("short1", "onlyletters", "1234567890"):
        try:
            check_strength(weak)
        except ValueError:
            continue
        raise AssertionError(f"{weak} was accepted")
    check_strength("letters-and-123")


def test_roles_per_request():
    assert required_role("GET", "/api/investigations") == "viewer"
    assert required_role("POST", "/api/assistant/chat") == "viewer"
    assert required_role("POST", "/api/investigations/inv-1/fixes/f1/approve") == "reviewer"
    assert required_role("POST", "/api/custom-pipelines/uploads/3/decide") == "reviewer"
    assert required_role("POST", "/api/sources/2/activate") == "reviewer"
    assert required_role("POST", "/api/sources") == "admin"
    assert required_role("PUT", "/api/settings") == "admin"
    assert required_role("GET", "/api/users") == "admin"
