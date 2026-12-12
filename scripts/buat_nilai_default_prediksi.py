import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from etl import db
from etl.ml import SQL_TRAINING

KELUAR = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dashboard" / "assets" / "nilai_default_prediksi.json"
MEDIAN = ["workout_frequency_days_week", "water_intake_liters", "max_bpm", "avg_bpm", "resting_bpm"]
RENTANG = ["age", "height_m", "weight_kg", "session_duration_hours", "workout_frequency_days_week",
           "calories_burned", "water_intake_liters", "max_bpm", "avg_bpm", "resting_bpm", "fat_percentage"]


def main():
    df = db.read_df(SQL_TRAINING)
    df["kkal_per_jam"] = df.calories_burned / df.session_duration_hours
    grup = {}
    for (gender, level), g in df.groupby(["gender", "experience_level"]):
        nilai = {c: round(float(g[c].median()), 2) for c in MEDIAN}
        nilai["kkal_per_jam"] = round(float(g.kkal_per_jam.median()), 1)
        nilai["workout_type"] = g.workout_type.mode().iloc[0]
        nilai["n_member"] = int(len(g))
        grup[f"{gender}|{int(level)}"] = nilai
    hasil = {
        "keterangan": "Median per jenis kelamin dan level dari data latih model (SQL_TRAINING).",
        "n_member": int(len(df)),
        "data_batch_id": int(df.data_batch_id.max()),
        "grup": grup,
        "rentang": {c: [float(df[c].min()), float(df[c].max())] for c in RENTANG},
        "jenis_latihan": sorted(df.workout_type.unique().tolist()),
    }
    KELUAR.write_text(json.dumps(hasil, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Tersimpan: {KELUAR} ({len(grup)} grup, {len(df)} member)")


if __name__ == "__main__":
    main()
