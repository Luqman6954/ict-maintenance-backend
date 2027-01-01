from getpass import getpass

from email_validator import validate_email
from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.user import User


def main():
    full_name = input("Full name: ").strip()

    email = validate_email(
        input("Email: ").strip(),
        check_deliverability=False
    ).normalized.lower()

    password = getpass("Password: ")
    confirmation = getpass("Confirm password: ")

    if not full_name or len(full_name) > 150:
        print("Enter a valid full name.")
        return

    if password != confirmation:
        print("Passwords do not match.")
        return

    if not 12 <= len(password) <= 128:
        print("Password must contain 12–128 characters.")
        return

    with SessionLocal() as db:
        existing = db.scalar(
            select(User).where(User.email == email)
        )

        if existing:
            print("User already exists.")
            return

        admin = User(
            full_name=full_name,
            email=email,
            password_hash=hash_password(password),
            role="ADMIN",
            is_active=True
        )

        db.add(admin)
        db.commit()

        print("Administrator created successfully.")
        print("Role:", admin.role)


if __name__ == "__main__":
    main()
