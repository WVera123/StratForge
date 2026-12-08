import argparse
import getpass
import sys
from pathlib import Path

from sqlalchemy import text

BACKEND_ROOT = Path(__file__).resolve().parents[1]

if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from database import engine  # noqa: E402
from modules.auth.config import PASSWORD_MIN_LENGTH  # noqa: E402
from modules.auth.errors import PasswordPolicyError  # noqa: E402
from modules.auth.services.auth_service import normalize_email  # noqa: E402
from modules.auth.services.password_service import hash_password, validate_new_password  # noqa: E402

# Gives an account a login from the command line. With --claim-user-id an
# existing user without a login (such as the old test user 1) keeps its id,
# strategies, backtests and paper-trading sessions. 2FA is set up at the first
# login in the browser, because it is mandatory.
#
# Run from the project root:
#     uv run python src/tradingplatform/backend/scripts/create_user.py --claim-user-id 1


def ask_password(email: str, name: str) -> str:
    while True:
        password = getpass.getpass(f"Password (at least {PASSWORD_MIN_LENGTH} characters): ")

        try:
            validate_new_password(password, email=email, name=name)
        except PasswordPolicyError as error:
            print(error.message)
            continue

        if getpass.getpass("Repeat password: ") == password:
            return password

        print("The passwords do not match.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a StratForge login.")
    parser.add_argument("--email")
    parser.add_argument("--name")
    parser.add_argument("--claim-user-id", type=int, help="Existing user without a login to attach the login to.")
    args = parser.parse_args()

    email = normalize_email(args.email or input("Email: "))
    name = (args.name or input("Name: ")).strip()

    if "@" not in email or not name:
        sys.exit("A valid email address and a name are required.")

    password_hash = hash_password(ask_password(email, name))

    with engine.begin() as connection:
        if connection.execute(text("SELECT 1 FROM users WHERE email = :email"), {"email": email}).first():
            sys.exit("An account with this email address already exists.")

        if args.claim_user_id is not None:
            row = connection.execute(text("""
                UPDATE users SET email = :email, name = :name, password_hash = :password_hash
                WHERE id = :user_id AND email IS NULL
                RETURNING id
            """), {"email": email, "name": name, "password_hash": password_hash, "user_id": args.claim_user_id}).first()

            if row is None:
                sys.exit(f"User {args.claim_user_id} does not exist or already has a login.")
        else:
            row = connection.execute(text("""
                INSERT INTO users (name, email, password_hash)
                VALUES (:name, :email, :password_hash)
                RETURNING id
            """), {"email": email, "name": name, "password_hash": password_hash}).first()

    print(f"Login created for user {row.id} ({email}).")


if __name__ == "__main__":
    main()
