async function refreshCharts() {
  const ageGroupEl = document.getElementById("ageGroup");
  const occupationEl = document.getElementById("occupation");

  if (!ageGroupEl || !occupationEl) return; // no dataset yet

  const params = new URLSearchParams();
  if (ageGroupEl.value) params.set("age_group", ageGroupEl.value);
  if (occupationEl.value) params.set("occupation", occupationEl.value);

  const btn = document.getElementById("applyFilters");
  if (btn) {
    btn.disabled = true;
    btn.textContent = "Updating…";
  }

  try {
    const res = await fetch(`/api/charts/?${params.toString()}`, {
      headers: { "X-Requested-With": "fetch" },
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Failed to update charts.");

    const { metrics, charts } = data;
    document.getElementById("kpiRows").textContent = metrics.rows;
    document.getElementById("kpiStress").textContent = metrics.avg_stress;
    document.getElementById("kpiAnxiety").textContent = metrics.avg_anxiety;

    // Cache-bust with timestamp to avoid browser reusing old chart images
    const bust = `t=${Date.now()}`;
    document.getElementById("chartAvgBar").src = `${charts.avg_bar}?${bust}`;
    document.getElementById("chartStressBox").src = `${charts.stress_box}?${bust}`;
    document.getElementById("chartStressLine").src = `${charts.stress_line}?${bust}`;
    document.getElementById("chartHeatmap").src = `${charts.corr_heatmap}?${bust}`;
  } catch (err) {
    alert(err.message || String(err));
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.textContent = "Apply";
    }
  }
}

document.addEventListener("DOMContentLoaded", () => {
  const btn = document.getElementById("applyFilters");
  if (btn) btn.addEventListener("click", refreshCharts);
});

