import argparse
import time

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.asset import Asset
from app.analytics.risk_engine import evaluate_asset


def run_once():

    with SessionLocal() as db:

        asset_ids = db.scalars(
            select(Asset.id).where(
                Asset.status != "RETIRED"
            )
        ).all()

    errors = 0

    for asset_id in asset_ids:

        with SessionLocal() as db:

            try:

                result = evaluate_asset(db, asset_id)

                if result:

                    print(
                        "Asset:", asset_id,
                        "Risk:", result.risk_level,
                        "Factors:", len(result.reasons)
                    )

            except Exception as error:

                db.rollback()

                errors += 1

                print(
                    "Assessment failed:",
                    asset_id,
                    type(error).__name__
                )

    return errors


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--once",
        action="store_true"
    )

    args = parser.parse_args()

    if args.once:

        raise SystemExit(1 if run_once() else 0)

    while True:

        run_once()
        time.sleep(60)


if __name__ == "__main__":
    main()
