from __future__ import annotations

import os
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, Optional, Tuple

import matplotlib
import numpy as np
import pandas as pd
import seaborn as sns
from django.conf import settings
from django.core.files.storage import FileSystemStorage

from .models import DatasetUpload

matplotlib.use("Agg")  # server-side image generation
import matplotlib.pyplot as plt  # noqa: E402  (after Agg)


class AnalysisError(Exception):
    pass


def _norm(s: str) -> str:
    return (
        (s or "")
        .strip()
        .lower()
        .replace("-", " ")
        .replace("_", " ")
        .replace("/", " ")
    )


def _find_col(df: pd.DataFrame, candidates: Iterable[str]) -> Optional[str]:
    norm_map = {_norm(c): c for c in df.columns}
    for cand in candidates:
        key = _norm(cand)
        if key in norm_map:
            return norm_map[key]
    return None


@dataclass(frozen=True)
class CanonicalColumns:
    age: Optional[str]
    occupation: Optional[str]
    stress: Optional[str]
    anxiety: Optional[str]
    sleep: Optional[str]
    screen: Optional[str]
    exercise: Optional[str]


def detect_columns(df: pd.DataFrame) -> CanonicalColumns:
    return CanonicalColumns(
        age=_find_col(df, ["age", "age_years", "participant_age"]),
        occupation=_find_col(df, ["occupation", "role", "category", "group", "segment"]),
        stress=_find_col(df, ["stress", "stress_level", "stress score"]),
        anxiety=_find_col(df, ["anxiety", "anxiety_level", "anxiety score"]),
        sleep=_find_col(df, ["sleep", "sleep_hours", "sleep hrs", "sleep duration"]),
        screen=_find_col(df, ["screen time", "screen_time", "screen_time_hours", "screentime"]),
        exercise=_find_col(df, ["exercise", "exercise_frequency", "workout_frequency", "exercise per week"]),
    )


def load_dataset(path: str) -> Tuple[pd.DataFrame, CanonicalColumns]:
    try:
        df = pd.read_csv(path)
    except Exception as exc:  # noqa: BLE001
        raise AnalysisError(f"Could not read CSV: {exc}") from exc

    if df.empty:
        raise AnalysisError("The uploaded CSV is empty.")

    cols = detect_columns(df)
    missing = [k for k, v in cols.__dict__.items() if k in {"stress", "anxiety", "sleep", "screen", "exercise"} and v is None]
    if missing:
        raise AnalysisError(
            "Missing required columns. Please include columns for: "
            "Stress, Anxiety, Sleep Hours, Screen Time, Exercise Frequency."
        )
    return df, cols


def clean_dataset(df: pd.DataFrame, cols: CanonicalColumns) -> pd.DataFrame:
    df = df.copy()
    df.columns = [c.strip() for c in df.columns]
    df = df.drop_duplicates()

    # Coerce numeric columns
    for col in [cols.age, cols.stress, cols.anxiety, cols.sleep, cols.screen, cols.exercise]:
        if col and col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # Fill numeric NaNs with median
    numeric_cols = [c for c in [cols.age, cols.stress, cols.anxiety, cols.sleep, cols.screen, cols.exercise] if c]
    for col in numeric_cols:
        med = df[col].median()
        if pd.isna(med):
            med = 0
        df[col] = df[col].fillna(med)

    # Occupation
    if cols.occupation and cols.occupation in df.columns:
        df[cols.occupation] = df[cols.occupation].astype(str).str.strip()
        df[cols.occupation] = df[cols.occupation].replace({"": "Unknown", "nan": "Unknown"})
    else:
        df["Occupation"] = "Unknown"
        cols = CanonicalColumns(
            age=cols.age,
            occupation="Occupation",
            stress=cols.stress,
            anxiety=cols.anxiety,
            sleep=cols.sleep,
            screen=cols.screen,
            exercise=cols.exercise,
        )

    # Age group (bonus filter)
    if cols.age and cols.age in df.columns:
        bins = [0, 17, 24, 34, 44, 54, 64, 200]
        labels = ["<18", "18-24", "25-34", "35-44", "45-54", "55-64", "65+"]
        df["Age Group"] = pd.cut(df[cols.age], bins=bins, labels=labels, include_lowest=True)
    else:
        df["Age Group"] = "Unknown"

    return df


def _filter_df(df: pd.DataFrame, age_group: Optional[str], occupation: Optional[str], cols: CanonicalColumns) -> pd.DataFrame:
    out = df
    if age_group and "Age Group" in out.columns:
        out = out[out["Age Group"].astype(str) == str(age_group)]
    if occupation and cols.occupation and cols.occupation in out.columns:
        out = out[out[cols.occupation].astype(str) == str(occupation)]
    return out


def compute_metrics(df: pd.DataFrame, cols: CanonicalColumns) -> Dict[str, Any]:
    avg_stress = float(df[cols.stress].mean())
    avg_anxiety = float(df[cols.anxiety].mean())
    return {
        "avg_stress": round(avg_stress, 2),
        "avg_anxiety": round(avg_anxiety, 2),
        "rows": int(len(df)),
    }


def correlation_matrix(df: pd.DataFrame, cols: CanonicalColumns) -> pd.DataFrame:
    corr_cols = {
        "Sleep": cols.sleep,
        "Stress": cols.stress,
        "Screen Time": cols.screen,
        "Anxiety": cols.anxiety,
        "Exercise": cols.exercise,
    }
    data = pd.DataFrame({k: df[v] for k, v in corr_cols.items() if v and v in df.columns})
    return data.corr(numeric_only=True)


def _ensure_dir(p: Path) -> None:
    p.mkdir(parents=True, exist_ok=True)


def _save_fig(fig: plt.Figure, name: str) -> str:
    charts_dir = Path(settings.MEDIA_ROOT) / "charts"
    _ensure_dir(charts_dir)

    filename = f"{name}_{uuid.uuid4().hex[:10]}.png"
    out_path = charts_dir / filename
    fig.savefig(out_path, dpi=160, bbox_inches="tight")
    plt.close(fig)
    return f"{settings.MEDIA_URL}charts/{filename}"


def generate_charts(df: pd.DataFrame, cols: CanonicalColumns) -> Dict[str, str]:
    sns.set_theme(style="whitegrid")
    charts: Dict[str, str] = {}

    # Bar: average stress/anxiety
    fig, ax = plt.subplots(figsize=(5.5, 3.5))
    ax.bar(["Stress", "Anxiety"], [df[cols.stress].mean(), df[cols.anxiety].mean()], color=["#2563eb", "#ef4444"])
    ax.set_title("Average Stress & Anxiety")
    ax.set_ylabel("Average level")
    charts["avg_bar"] = _save_fig(fig, "avg_bar")

    # Box: stress by occupation (top 10 categories)
    occ = cols.occupation
    fig, ax = plt.subplots(figsize=(8, 4.2))
    try:
        top = df[occ].value_counts().head(10).index
        plot_df = df[df[occ].isin(top)].copy()
        plot_df = plot_df[[occ, cols.stress]].dropna()

        if plot_df.empty or plot_df[occ].nunique() < 1:
            raise ValueError("Not enough data for occupation box plot.")

        sns.boxplot(data=plot_df, x=occ, y=cols.stress, ax=ax, palette="Blues")
        ax.set_title("Stress Distribution by Occupation (Top 10)")
        ax.set_xlabel("Occupation")
        ax.set_ylabel("Stress level")
        ax.tick_params(axis="x", rotation=25)
    except Exception:
        ax.axis("off")
        ax.text(
            0.5,
            0.5,
            "Not enough valid data to plot\nStress by Occupation.",
            ha="center",
            va="center",
            fontsize=12,
            color="#a8b3cf",
            transform=ax.transAxes,
        )
    charts["stress_box"] = _save_fig(fig, "stress_box")

    # Line: stress trend across age group (or by index if age missing)
    fig, ax = plt.subplots(figsize=(7.5, 3.6))
    if "Age Group" in df.columns and df["Age Group"].nunique() > 1:
        g = df.groupby("Age Group", observed=True)[cols.stress].mean().reset_index()
        sns.lineplot(data=g, x="Age Group", y=cols.stress, marker="o", ax=ax, color="#0f766e")
        ax.set_title("Average Stress by Age Group")
        ax.set_xlabel("Age group")
        ax.set_ylabel("Avg stress")
        ax.tick_params(axis="x", rotation=0)
    else:
        rolling = df[cols.stress].rolling(window=max(3, min(15, len(df) // 10 + 1))).mean()
        ax.plot(rolling.index, rolling.values, color="#0f766e")
        ax.set_title("Stress Trend (rolling average)")
        ax.set_xlabel("Record index")
        ax.set_ylabel("Stress")
    charts["stress_line"] = _save_fig(fig, "stress_line")

    # Heatmap: correlation matrix
    corr = correlation_matrix(df, cols)
    fig, ax = plt.subplots(figsize=(6.2, 4.6))
    sns.heatmap(corr, annot=True, fmt=".2f", cmap="RdYlBu_r", ax=ax, vmin=-1, vmax=1)
    ax.set_title("Correlation Heatmap")
    charts["corr_heatmap"] = _save_fig(fig, "corr_heatmap")

    return charts


def fit_or_predict_stress(df: pd.DataFrame, cols: CanonicalColumns, sleep: float, screen_time: float, exercise: float) -> float:
    """
    Simple regression-based predictor.
    - If the dataset contains stress + predictors, fit a linear regression via least squares.
    - Otherwise fall back to a small heuristic.
    """
    try:
        X = df[[cols.sleep, cols.screen, cols.exercise]].to_numpy(dtype=float)
        y = df[cols.stress].to_numpy(dtype=float)
        X = np.column_stack([np.ones(len(X)), X])
        beta, *_ = np.linalg.lstsq(X, y, rcond=None)
        pred = float(beta[0] + beta[1] * sleep + beta[2] * screen_time + beta[3] * exercise)
    except Exception:
        pred = 5.0 + 0.55 * screen_time - 0.65 * sleep - 0.35 * exercise

    return float(np.clip(pred, 0, 10))


@dataclass(frozen=True)
class PersonalScoreResult:
    score: float
    risk_level: str
    suggestions: Tuple[str, ...]


def personal_score(*, sleep: float, exercise: float, stress: float, anxiety: float, screen_time: float) -> PersonalScoreResult:
    score = (sleep * 2 + exercise * 2) - (stress + anxiety + screen_time)

    # Thresholds tuned for typical input scales (sleep 0-24, stress/anxiety 0-10, screen 0-24).
    if score >= 10:
        risk = "Low Risk"
        suggestions = (
            "Keep a consistent sleep schedule and protect your sleep window.",
            "Maintain regular movement—short sessions still count.",
            "Continue limiting late-night screen exposure where possible.",
        )
    elif score >= 0:
        risk = "Moderate Risk"
        suggestions = (
            "Aim for 7–9 hours of sleep and reduce screen time before bed.",
            "Add 2–3 exercise sessions per week (walks are great).",
            "Try a simple stress routine: breathing + short breaks during the day.",
        )
    else:
        risk = "High Risk"
        suggestions = (
            "Prioritize sleep hygiene and consider a wind-down routine.",
            "Reduce screen time in long blocks; schedule breaks.",
            "If stress/anxiety is persistent, consider speaking with a professional.",
        )

    return PersonalScoreResult(score=round(float(score), 2), risk_level=risk, suggestions=suggestions)


def ensure_dataset_in_session(request, uploaded_file) -> str:
    storage = FileSystemStorage(location=Path(settings.MEDIA_ROOT) / "uploads")
    Path(storage.location).mkdir(parents=True, exist_ok=True)

    # Ensure a unique filename while keeping original extension.
    ext = os.path.splitext(uploaded_file.name)[1].lower() or ".csv"
    name = f"dataset_{uuid.uuid4().hex[:12]}{ext}"
    saved_name = storage.save(name, uploaded_file)
    full_path = str(Path(storage.location) / saved_name)

    # Validate we can load/clean it (fail fast)
    df, cols = load_dataset(full_path)
    cleaned = clean_dataset(df, cols)
    metrics = compute_metrics(cleaned, cols)

    upload = DatasetUpload.objects.create(
        file=f"uploads/{saved_name}",
        original_filename=getattr(uploaded_file, "name", "") or "",
        rows=metrics["rows"],
        avg_stress=metrics["avg_stress"],
        avg_anxiety=metrics["avg_anxiety"],
        detected_columns={
            "age": cols.age,
            "occupation": cols.occupation,
            "stress": cols.stress,
            "anxiety": cols.anxiety,
            "sleep": cols.sleep,
            "screen_time": cols.screen,
            "exercise": cols.exercise,
        },
    )

    request.session["dataset_id"] = upload.id
    return full_path


def get_dataset_path_from_session(request) -> Optional[str]:
    dataset_id = request.session.get("dataset_id")
    if not dataset_id:
        return None
    try:
        upload = DatasetUpload.objects.get(id=dataset_id)
    except DatasetUpload.DoesNotExist:
        return None
    return upload.file.path


def build_dashboard_context(*, data_path: str) -> Dict[str, Any]:
    df, cols = load_dataset(data_path)
    df = clean_dataset(df, cols)

    occupations = sorted(df[cols.occupation].astype(str).unique().tolist()) if cols.occupation else []
    age_groups = sorted(df["Age Group"].astype(str).unique().tolist()) if "Age Group" in df.columns else []

    metrics = compute_metrics(df, cols)
    charts = generate_charts(df, cols)

    return {
        "metrics": metrics,
        "charts": charts,
        "filters": {
            "age_groups": [g for g in age_groups if g and g != "nan"],
            "occupations": [o for o in occupations if o and o != "nan"],
        },
    }


def generate_dashboard_payload(*, data_path: str, age_group: Optional[str], occupation: Optional[str]) -> Dict[str, Any]:
    df, cols = load_dataset(data_path)
    df = clean_dataset(df, cols)
    df = _filter_df(df, age_group=age_group, occupation=occupation, cols=cols)
    if df.empty:
        raise AnalysisError("No rows match the selected filters.")

    metrics = compute_metrics(df, cols)
    charts = generate_charts(df, cols)

    return {"metrics": metrics, "charts": charts}


def _predict_stress_from_any_dataset(sleep: float, screen_time: float, exercise: float, data_path: Optional[str]) -> float:
    if data_path:
        df, cols = load_dataset(data_path)
        df = clean_dataset(df, cols)
        return round(fit_or_predict_stress(df, cols, sleep=sleep, screen_time=screen_time, exercise=exercise), 2)
    pred = 5.0 + 0.55 * screen_time - 0.65 * sleep - 0.35 * exercise
    return round(float(np.clip(pred, 0, 10)), 2)


def _personal_score_wrapper(sleep: float, exercise: float, stress: float, anxiety: float, screen_time: float) -> Dict[str, Any]:
    res = personal_score(sleep=sleep, exercise=exercise, stress=stress, anxiety=anxiety, screen_time=screen_time)
    return {"score": res.score, "risk_level": res.risk_level, "suggestions": list(res.suggestions)}


# Patch helpers used by views (kept here to keep views slim).
generate_dashboard_payload.personal_score = staticmethod(_personal_score_wrapper)  # type: ignore[attr-defined]


generate_dashboard_payload.predict_stress = staticmethod(  # type: ignore[attr-defined]
    lambda *, sleep, screen_time, exercise, data_path=None: _predict_stress_from_any_dataset(
        sleep=sleep,
        screen_time=screen_time,
        exercise=exercise,
        data_path=data_path,
    )
)

