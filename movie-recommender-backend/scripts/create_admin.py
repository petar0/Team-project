"""Give an account administrator rights, creating it if needed.

    python -m scripts.create_admin --email admin@example.com --username admin

The password is asked on the screen, so it never ends up in the terminal history.
"""

import argparse
import sys
from getpass import getpass

from pydantic import ValidationError
from sqlalchemy import select

from app.core.database import SessionLocal
from app.core.errors import AppError
from app.models import User
from app.schemas.user import UserCreate
from app.services.users import register


def main() -> int:
    parser = argparse.ArgumentParser(description="Create or promote an administrator")
    parser.add_argument("--email", required=True)
    parser.add_argument("--username", help="needed only for a new account")
    args = parser.parse_args()

    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == args.email.strip().lower()))
        if user is None:
            if not args.username:
                parser.error("this email is new, so --username is needed")
            try:
                data = UserCreate(
                    email=args.email, username=args.username, password=getpass("Password: ")
                )
                user = register(db, data)
            except ValidationError as exc:
                for error in exc.errors():
                    print(f"{error['loc'][0]}: {error['msg']}", file=sys.stderr)
                return 1
            except AppError as exc:
                print(exc.detail, file=sys.stderr)
                return 1
        user.is_admin = True
        db.commit()
        print(f"{user.email} is now an administrator")
    return 0


if __name__ == "__main__":
    sys.exit(main())
