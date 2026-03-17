## Mental Health Trend Analyzer

Web app that lets you upload a mental-health CSV dataset, cleans it with Pandas, computes insights, and generates charts with Matplotlib/Seaborn (saved to `media/`).

### Features
- **CSV Upload**: stores the file + metadata in SQLite (`db.sqlite3`)
- **Analysis**: averages (stress/anxiety), category comparison, correlations (sleep/stress, screen/anxiety, exercise/mental health)
- **Visualizations**: bar, box, line, and correlation heatmap
- **Prediction**: simple linear-regression (least squares) estimate of stress from sleep/screen/exercise
- **Personalized insights**: score + risk classification + suggestions
- **Bonus**: age/occupation filters with dynamic chart refresh

### Expected CSV Columns
Required (case-insensitive; variations supported):
- Stress
- Anxiety
- Sleep Hours
- Screen Time
- Exercise Frequency

Optional:
- Age
- Occupation

### Run the project (Windows / PowerShell)
1. Install dependencies:

```bash
pip install -r requirements.txt
```

2. Apply migrations:

```bash
python manage.py migrate
```

3. Create an admin user (optional but recommended):

```bash
python manage.py createsuperuser
```

4. Start the server:

```bash
python manage.py runserver
```

5. Open:
- Dashboard: `http://127.0.0.1:8000/`
- Admin: `http://127.0.0.1:8000/admin/`
- Upload History (SQLite-backed): `http://127.0.0.1:8000/uploads/`

### SQLite + DB Browser for SQLite
This project uses **SQLite** by default (`db.sqlite3` in the project root).

To view the database using **DB Browser for SQLite**:
1. Install “DB Browser for SQLite”.
2. Open DB Browser → **Open Database** → select `db.sqlite3`.
3. Go to **Browse Data** and pick tables like:
   - `analyzer_datasetupload` (uploaded dataset records)
   - `auth_user`, `django_admin_log`, etc. (Django system tables)
4. You can also run queries in the **Execute SQL** tab (example):

```sql
SELECT id, original_filename, uploaded_at, rows, avg_stress, avg_anxiety
FROM analyzer_datasetupload
ORDER BY uploaded_at DESC;
```

### Notes
- Uploaded CSV files are saved under `media/uploads/`.
- Generated charts are saved under `media/charts/`.
- In production, set `DEBUG=False` and configure `ALLOWED_HOSTS`, static/media hosting, etc.

