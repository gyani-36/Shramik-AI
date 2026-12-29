from getpass import getpass

from app.core.security import hash_password


def main() -> None:
    account_type = input("Hash for (admin/worker): ").strip().lower()
    if account_type not in {"admin", "worker"}:
        raise SystemExit("Choose either admin or worker.")

    password = getpass("Demo password (minimum 12 characters): ")
    confirmation = getpass("Confirm demo password: ")
    if len(password) < 12:
        raise SystemExit("Password must contain at least 12 characters.")
    if password != confirmation:
        raise SystemExit("Passwords do not match.")

    print(f"DEMO_{account_type.upper()}_PASSWORD_HASH={hash_password(password)}")


if __name__ == "__main__":
    main()
