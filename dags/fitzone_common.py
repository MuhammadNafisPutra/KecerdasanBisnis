from datetime import timedelta

import pendulum

from etl import notify

TZ = pendulum.timezone("Asia/Jakarta")
START = pendulum.datetime(2026, 11, 1, tz=TZ)


def on_failure(context):
    ti = context["task_instance"]
    notify.send_alert(
        f"{ti.dag_id}.{ti.task_id} GAGAL",
        f"Run: {context.get('run_id')}\nPercobaan: {ti.try_number}\n"
        f"Error: {context.get('exception')}\nLog: {ti.log_url}")


def on_retry(context):
    ti = context["task_instance"]
    notify.send_alert(f"{ti.dag_id}.{ti.task_id} dicoba ulang",
                      f"Percobaan {ti.try_number} gagal: {context.get('exception')}")


DEFAULT_ARGS = {
    "owner": "tim_bi",
    "retries": 3,
    "retry_delay": timedelta(minutes=5),
    "on_failure_callback": on_failure,
    "on_retry_callback": on_retry,
    "execution_timeout": timedelta(minutes=30),
}
