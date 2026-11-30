from datetime import datetime, timezone
from database import get_connection


def subscription_allows_access(business_id):
    connection = get_connection()

    try:
        for attempt in range(2):
            subscription = connection.execute("""
                SELECT status, trial_ends_at, current_period_end
                FROM subscriptions
                WHERE business_id = ?
            """, (business_id,)).fetchone()

            if subscription is None:
                return False, "No subscription found."

            now = datetime.now(timezone.utc)
            status = subscription["status"]

            if status == "trialing":
                stored_end_date = subscription["trial_ends_at"]
                expiry_column = "trial_ends_at"
            elif status == "active":
                stored_end_date = subscription["current_period_end"]
                expiry_column = "current_period_end"
            else:
                return False, "Subscription is not active."

            if not stored_end_date:
                return False, "Subscription end date is missing."

            end_date = datetime.fromisoformat(str(stored_end_date))

            if end_date.tzinfo is None:
                end_date = end_date.replace(tzinfo=timezone.utc)

            if end_date > now:
                return True, "Subscription access allowed."

            cursor = connection.execute(f"""
                UPDATE subscriptions
                SET status = 'expired',
                    updated_at = ?
                WHERE business_id = ?
                  AND status = ?
                  AND {expiry_column} = ?
            """, (
                now.isoformat(),
                business_id,
                status,
                stored_end_date
            ))

            if cursor.rowcount == 1:
                connection.commit()
                return False, "Subscription has expired."

            connection.rollback()

        return False, "Subscription changed. Please refresh and try again."

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()

def get_subscription(business_id):
    connection = get_connection()

    try:
        subscription = connection.execute("""
            SELECT *
            FROM subscriptions
            WHERE business_id = ?
        """, (business_id,)).fetchone()

        if subscription is None:
            return None

        return dict(subscription)

    finally:
        connection.close()


def get_subscription_details(business_id):
    connection = get_connection()

    try:
        subscription = connection.execute("""
            SELECT
                subscriptions.*,
                subscription_plans.plan_code,
                subscription_plans.billing_cycle,
                subscription_plans.price,
                subscription_plans.currency,
                subscription_plans.duration_days
            FROM subscriptions
            LEFT JOIN subscription_plans
                ON subscriptions.plan_id = subscription_plans.id
            WHERE subscriptions.business_id = ?
        """, (business_id,)).fetchone()

        return dict(subscription) if subscription else None

    finally:
        connection.close()


def select_subscription_plan(business_id, plan_code):
    connection = get_connection()

    try:
        plan = connection.execute("""
            SELECT id
            FROM subscription_plans
            WHERE plan_code = ? AND is_active = 1
        """, (plan_code,)).fetchone()

        if plan is None:
            return False, "Selected plan is unavailable."

        subscription = connection.execute("""
            SELECT id, status
            FROM subscriptions
            WHERE business_id = ?
        """, (business_id,)).fetchone()

        if subscription is None:
            return False, "No subscription found."

        if subscription["status"] == "active":
            return False, "Your paid subscription is already active."

        return True, "Plan selected successfully. Payment is still required."

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()
