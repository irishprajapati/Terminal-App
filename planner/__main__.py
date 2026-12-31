import sys
import argparse
from pathlib import Path
import time
from . import auth

DB_PATH = Path.home() / ".daily-planner" / "data" / "app.db"
SESSION_FILE = Path.home() / ".daily-planner" / "session"

def main():
    parser = argparse.ArgumentParser(prog="planner")
    subparsers = parser.add_subparsers(dest="command")

    subparsers.add_parser("login")
    subparsers.add_parser("logout")
    subparsers.add_parser("whoami")

    # Placeholder subparsers for future milestones
    plan_parser = subparsers.add_parser("plan")
    plan_parser.add_argument("--date", help="YYYY-MM-DD")

    review_parser = subparsers.add_parser("review")
    review_parser.add_argument("--date", help="YYYY-MM-DD")

    recap_parser = subparsers.add_parser("recap")
    recap_parser.add_argument("period", choices=["week", "month"])
    recap_parser.add_argument("--date", help="YYYY-MM-DD")

    args = parser.parse_args()

    now = int(time.time())

    if args.command == "login":
        client_secret = Path("client_secret.json")
        try:
            auth.login(client_secret, DB_PATH, SESSION_FILE, now)
        except auth.AuthError as e:
            print(f"Login failed: {e}")
        except Exception as e:
            print(f"An unexpected error occurred: {e}")

    elif args.command == "logout":
        auth.logout(DB_PATH, SESSION_FILE)
        print("Logged out.")

    elif args.command == "whoami":
        user_id = auth.current_user(DB_PATH, SESSION_FILE, now)
        if user_id:
            print(f"Logged in as user ID: {user_id}")
        else:
            print("Not logged in.")

    else:
        parser.print_help()

if __name__ == "__main__":
    main()
