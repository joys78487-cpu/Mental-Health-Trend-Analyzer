from __future__ import annotations

from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_POST

from .forms import PersonalInsightsForm, UploadCSVForm
from .models import DatasetUpload
from .services import (
    AnalysisError,
    build_dashboard_context,
    ensure_dataset_in_session,
    generate_dashboard_payload,
    get_dataset_path_from_session,
)


def dashboard(request):
    upload_form = UploadCSVForm()
    insights_form = PersonalInsightsForm(request.POST or None)

    data_path = get_dataset_path_from_session(request)
    context = {
        "upload_form": upload_form,
        "insights_form": insights_form,
        "has_dataset": bool(data_path),
        "dataset": DatasetUpload.objects.filter(id=request.session.get("dataset_id")).first(),
    }

    if data_path:
        try:
            context.update(build_dashboard_context(data_path=data_path))
        except AnalysisError as exc:
            messages.error(request, str(exc))
            request.session.pop("dataset_id", None)
            context["has_dataset"] = False

    # Personalized insights + simple prediction
    if request.method == "POST" and request.POST.get("action") == "personal_insights":
        if insights_form.is_valid():
            try:
                score_result = generate_dashboard_payload.personal_score(
                    sleep=float(insights_form.cleaned_data["sleep_hours"]),
                    exercise=float(insights_form.cleaned_data["exercise_frequency"]),
                    stress=float(insights_form.cleaned_data["stress_level"]),
                    anxiety=float(insights_form.cleaned_data["anxiety_level"]),
                    screen_time=float(insights_form.cleaned_data["screen_time_hours"]),
                )
                context["personal_result"] = score_result

                pred = generate_dashboard_payload.predict_stress(
                    sleep=float(insights_form.cleaned_data["sleep_hours"]),
                    screen_time=float(insights_form.cleaned_data["screen_time_hours"]),
                    exercise=float(insights_form.cleaned_data["exercise_frequency"]),
                    data_path=data_path,
                )
                context["predicted_stress"] = pred
            except Exception as exc:  # noqa: BLE001 - show friendly message
                messages.error(request, f"Could not compute personalized insights: {exc}")
        else:
            messages.error(request, "Please correct the highlighted fields.")

    return render(request, "analyzer/dashboard.html", context)


@require_POST
def upload_csv(request):
    form = UploadCSVForm(request.POST, request.FILES)
    if not form.is_valid():
        messages.error(request, "Please upload a valid CSV file.")
        return redirect("analyzer:dashboard")

    try:
        ensure_dataset_in_session(request, uploaded_file=form.cleaned_data["file"])
        messages.success(request, "Dataset uploaded successfully.")
    except AnalysisError as exc:
        messages.error(request, str(exc))

    return redirect("analyzer:dashboard")


@require_GET
def api_charts(request):
    """
    Returns updated metrics and chart URLs for the current dataset + filters.
    Used by the frontend for dynamic chart refresh (no full page reload).
    """
    data_path = get_dataset_path_from_session(request)
    if not data_path:
        return JsonResponse({"error": "No dataset uploaded."}, status=400)

    age_group = request.GET.get("age_group") or None
    occupation = request.GET.get("occupation") or None

    try:
        payload = generate_dashboard_payload(
            data_path=data_path,
            age_group=age_group,
            occupation=occupation,
        )
    except AnalysisError as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    return JsonResponse(payload)


@require_GET
def upload_history(request):
    uploads = DatasetUpload.objects.order_by("-uploaded_at")[:50]
    return render(request, "analyzer/uploads.html", {"uploads": uploads})
