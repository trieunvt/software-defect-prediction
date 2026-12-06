"""Local setup and the Data Scientist's offline training workflow."""
import argparse
import getpass
import pickle
from pathlib import Path

from . import auth, ml, storage as db


def main():
    parser = argparse.ArgumentParser(description="ModuleScope workspace management")
    commands = parser.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init", help="Create an initial administrator and train JM1")
    init.add_argument("--demo", action="store_true", help="Provision three explicit demonstration accounts")
    train = commands.add_parser("train", help="Train in the DS workspace and export a .pkl bundle")
    train.add_argument("--output", type=Path, default=db.ROOT / "models" / "candidate.pkl")
    train.add_argument("--feedback", type=Path, help="Reviewed feedbacks.csv exported from the web")
    train.add_argument("--trees", type=int, default=220)
    train.add_argument("--activate", action="store_true", help="Activate locally (restart a running web server afterwards)")
    args = parser.parse_args()
    if args.command == "init":
        if auth.accounts():
            print("Accounts already exist; they have been preserved.")
        elif args.demo:
            examples = [
                ("Workspace Administrator", "admin@modulescope.local", "Admin", "ModuleScope-admin-2026"),
                ("Research Analyst", "scientist@modulescope.local", "Data Scientist", "ModuleScope-scientist-2026"),
                ("Module Reviewer", "user@modulescope.local", "User", "ModuleScope-user-2026"),
            ]
            for name, email, role, password in examples:
                auth.create_account(name, email, password, role)
                print(f"{role}: {email} / {password}")
        else:
            email = input("Admin email: ").strip()
            password = getpass.getpass("Admin password (10+ characters): ")
            auth.create_account("Administrator", email, password, "Admin")
        if not ml.ACTIVE.exists():
            bundle = ml.train_bundle()
            result = ml.activate(pickle.dumps(bundle, protocol=4), "initial-jm1.pkl")
            print("Active JM1 model:", result["version"])
        print("Ready: python -m uvicorn app.main:app --host 127.0.0.1 --port 8000")
    else:
        if not 10 <= args.trees <= 1000:
            parser.error("--trees must be between 10 and 1000")
        bundle = ml.train_bundle(args.feedback, trees=args.trees)
        content = pickle.dumps(bundle, protocol=4)
        db.atomic_bytes(args.output, content)
        print("Exported:", args.output)
        print("Holdout evaluation:", bundle["metadata"]["evaluation"])
        if args.activate:
            print("Activated:", ml.activate(content, args.output.name)["version"])
        else:
            print("Upload this bundle in the Data Scientist Model page to update the running web service.")


if __name__ == "__main__":
    main()
