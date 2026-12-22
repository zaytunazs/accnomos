"""Set up plan payments in the business's own Stripe and PayPal accounts, and save the ids in the server's .env.

    uv run --all-packages --env-file .env python tools/plan_payments_setup.py stripe paypal --write .env [--live]

Without `--live` it uses the shared test keys (STRIPE_SECRET_KEY sk_test_…, PayPal's sandbox); with it, only the live
keys in PLANS_STRIPE_SECRET_KEY and PLANS_PAYPAL_… . Either way the .env then holds the ids of that one mode, so run it
again with `--live` after a trial. It takes no money, does not turn payments on (PAYMENTS_PROVIDER, PAYMENTS_LIVE) and
restarts nothing. It prints the names it saved, never a secret.

Stripe: the products and prices missing from the account (their ids go into the accounts registry, as Admin > Plans >
"Sync prices to Stripe" does, so SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are needed), the webhook endpoint
(STRIPE_WEBHOOK_SECRET) and the Customer Portal settings (STRIPE_PORTAL_CONFIG). PayPal: the product
and twelve plans, each with and without a first-year price for discount codes (PAYPAL_PRODUCT_ID, PAYPAL_PLAN_…,
PAYPAL_PLAN_…_INTRO), at the registry's prices with PAYPAL_VAT_PERCENT (20) added on top by PayPal, and
the webhook (PAYPAL_WEBHOOK_ID).

Running it again keeps what is already there. Stripe shows a webhook's secret only when it is made: `--new-webhook`
replaces the endpoint, for when the saved secret is lost or belongs to the other mode. After a price changes, run it
with `--new-plans` too, so PayPal gets new plans (a PayPal plan keeps its price for its subscribers).
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "services" / "runtime"))

from app.billing import admin, paypal_api, stripe_api  # noqa: E402
from app.billing.registry import Registry, registry  # noqa: E402

LIVE_KEYS = ("sk_live_", "rk_live_")


class Refused(Exception):
    pass


def save(path: Path, values: dict[str, str]) -> None:
    """Replace only these lines, in one step, readable by the owner alone."""
    kept = [line for line in path.read_text().splitlines() if line.partition("=")[0] not in values]
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f"{path.name}.")  # mkstemp makes it 0600
    try:
        with os.fdopen(fd, "w") as f:
            f.write("\n".join([*kept, *(f"{k}={v}" for k, v in values.items())]) + "\n")
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


async def stripe(reg: Registry, *, live: bool, api: str, new_webhook: bool) -> dict[str, str]:
    cfg = stripe_api.settings()
    if not cfg.configured or cfg.secret_key.startswith(LIVE_KEYS) != live:
        raise Refused(f"no {'live key in PLANS_STRIPE_SECRET_KEY' if live else 'test key in STRIPE_SECRET_KEY'}")
    client = stripe_api.StripeBilling(cfg)
    await admin.make_prices(reg, client)
    products: dict[str, list[str]] = {}
    for plan in await reg.list_plans():
        for interval in ("month", "year"):
            price = await client.retrieve_price(str(plan[f"stripe_price_{interval}"]))
            products.setdefault(str(price["product"]), []).append(str(price["id"]))

    out: dict[str, str] = {}
    url = f"{api}/billing/stripe/webhook"
    endpoint = await client.webhook_endpoint(url)
    if endpoint and new_webhook:
        await client.delete_webhook_endpoint(endpoint)
        endpoint = None
    if endpoint is None:
        out["STRIPE_WEBHOOK_SECRET"] = await client.create_webhook_endpoint(url)
    elif not cfg.webhook_secret:
        raise Refused("Stripe already has this webhook but its secret is not saved: run again with --new-webhook")
    try:
        out["STRIPE_PORTAL_CONFIG"] = await client.save_portal(products, cfg.portal_config)
    except stripe_api.StripeError as exc:
        if exc.status != 404 or not cfg.portal_config:  # 404: the saved one belongs to the other mode
            raise
        out["STRIPE_PORTAL_CONFIG"] = await client.save_portal(products)
    return out


async def paypal(reg: Registry, *, live: bool, api: str, new_plans: bool) -> dict[str, str]:
    cfg = paypal_api.settings()
    if not cfg.configured or cfg.sandbox == live:
        raise Refused(f"no {'live PLANS_PAYPAL_… settings' if live else 'sandbox PAYPAL_… settings'}")
    client = paypal_api.PayPalBilling(cfg)
    out: dict[str, str] = {}
    wanted = []
    for plan in await reg.list_plans():
        for interval in ("month", "year"):
            for intro in (False, True):
                saved = paypal_api.env_plan(plan["code"], interval, intro)
                if new_plans or not saved or not await client.has_plan(saved):
                    wanted.append((plan, interval, intro))
    if wanted:
        product = await client.create_product()
        out["PAYPAL_PRODUCT_ID"] = product
        for plan, interval, intro in wanted:
            out[paypal_api.plan_env(plan["code"], interval, intro)] = await client.create_plan(
                product=product,
                plan_code=plan["code"],
                name=plan["name"],
                interval=interval,
                pence=int(plan[f"price_{interval}_pence"]),
                intro=intro,
            )
    out["PAYPAL_WEBHOOK_ID"] = await client.webhook(f"{api}/billing/paypal/webhook")
    return out


async def run(args: argparse.Namespace) -> int:
    os.environ["PAYMENTS_LIVE"] = "1" if args.live else ""  # which keys settings() picks, in this process only
    reg = registry()
    if reg is None:
        print("Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY first: the plans live there.", file=sys.stderr)
        return 2
    failed = 0
    for name in args.providers:
        try:
            if name == "stripe":
                values = await stripe(reg, live=args.live, api=args.api, new_webhook=args.new_webhook)
            else:
                values = await paypal(reg, live=args.live, api=args.api, new_plans=args.new_plans)
        except (Refused, stripe_api.StripeError, paypal_api.PayPalError) as exc:
            print(f"{name}: stopped, nothing saved: {exc}", file=sys.stderr)
            failed = 1
            continue
        save(args.write, values)
        print(f"{name} ({'live' if args.live else 'test'}): saved {', '.join(values)}")
    return failed


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=(__doc__ or "").partition("\n")[0])
    p.add_argument("providers", nargs="+", choices=["stripe", "paypal"])
    p.add_argument("--write", type=Path, required=True, help="the server's .env")
    p.add_argument("--live", action="store_true")
    p.add_argument("--new-webhook", action="store_true")
    p.add_argument("--new-plans", action="store_true")
    p.add_argument("--api", default="https://api.accnomos.com")
    args = p.parse_args(argv)
    if not args.write.is_file():
        p.error(f"{args.write} not found")
    return asyncio.run(run(args))


if __name__ == "__main__":
    raise SystemExit(main())
