"""Create an admin, or set a new password for one, from the terminal (run from backend\\):

    .\\.venv\\Scripts\\python.exe -m app.auth.create_admin

Asks for the username and the password (typed hidden). Use it when sign-in fails or the password is forgotten.
If the terminal will not take hidden typing (some VS Code terminals), add --visible and run `cls` afterwards.
"""
import getpass
import sys

from app.auth import service
from app.auth.passwords import check_strength, hash_password
from app.core import db


def ask(prompt: str) -> str:
    return input(prompt) if "--visible" in sys.argv else getpass.getpass(prompt)


def main() -> None:
    with db.tx() as conn:  # make sure the users table exists even before the first backend start
        conn.execute(service.BACKEND_SQL.read_text())
    name = (input("Admin username [admin]: ").strip() or "admin").lower()
    password = ask("New password (8+ characters, letters with numbers or symbols): ")
    check_strength(password)
    if ask("Type it again: ") != password:
        raise SystemExit("The two passwords differ; nothing changed.")
    user = db.fetch_one("SELECT id FROM app.users WHERE username = %s", (name,))
    if user:
        db.execute("UPDATE app.users SET password_hash = %s, role = 'admin', active = true WHERE id = %s",
                   (hash_password(password), user["id"]))
        db.execute("DELETE FROM app.sessions WHERE user_id = %s", (user["id"],))
        print(f"Password reset: {name} is an active admin.")
    else:
        service.create_user(name, password, "admin")
        print(f"Created admin {name}.")


if __name__ == "__main__":
    try:
        main()
    except ValueError as exc:
        raise SystemExit(f"Not changed: {exc}") from None
