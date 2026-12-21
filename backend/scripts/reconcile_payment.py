"""Run from backend with the intended environment configured; defaults to dry-run."""
import argparse
import asyncio

# Register all relationships before querying.
import app.models  # noqa: F401
from app.database import AsyncSessionLocal, engine
from app.services.payment_reconciliation import reconcile_recorded_order


async def run(order_id: str, apply: bool) -> str:
    try:
        async with AsyncSessionLocal() as session:
            return await reconcile_recorded_order(session, order_id, apply=apply)
    finally:
        await engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("order_id", help="Existing Razorpay order identifier")
    parser.add_argument("--apply", action="store_true", help="Grant the verified paid plan in the selected database")
    args = parser.parse_args()
    try:
        result = asyncio.run(run(args.order_id, args.apply))
    except Exception as exc:
        # Provider responses and database errors can contain private information.
        print(f"Reconciliation error: {type(exc).__name__}")
        return 1
    print(f"mode={'apply' if args.apply else 'dry-run'} result={result}")
    return 0 if result in {"eligible", "already_completed", "reconciled", "not_captured"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
