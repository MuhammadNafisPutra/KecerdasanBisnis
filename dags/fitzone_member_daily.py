from datetime import timedelta

from airflow import DAG
from airflow.decorators import task
from airflow.exceptions import AirflowSkipException
from airflow.models.param import Param

from fitzone_common import DEFAULT_ARGS, START

with DAG(
    dag_id="fitzone_member_daily",
    description="Pipeline harian data member PT FitZone Nusantara",
    schedule="0 2 * * *",
    start_date=START,
    catchup=False,
    max_active_runs=1,
    default_args=DEFAULT_ARGS,
    tags=["fitzone", "member", "etl"],
    params={"paksa": Param(False, type="boolean", description="Proses ulang walau file sumber sama")},
) as dag:

    @task
    def ingest(params=None) -> int:
        from etl import ingest as ing
        try:
            return ing.ingest_member(paksa=bool((params or {}).get("paksa")))
        except ing.SkipBatch as exc:
            raise AirflowSkipException(str(exc))

    @task
    def stage(batch_id: int) -> int:
        from etl import member
        member.stage_member(batch_id)
        return batch_id

    @task(retries=0)
    def transform(batch_id: int) -> int:
        from etl import member
        member.transform_member(batch_id)
        return batch_id

    @task
    def load(batch_id: int) -> int:
        from etl import member
        return member.load_member(batch_id)

    @task(retries=0, execution_timeout=timedelta(minutes=20))
    def train_model(rows_loaded: int) -> str:
        from etl import ml
        hasil = ml.train_model()
        return f"champion {hasil['champion']}, MAE {hasil['mae_improvement_pct']:.1f}% lebih baik dari baseline"

    train_model(load(transform(stage(ingest()))))
