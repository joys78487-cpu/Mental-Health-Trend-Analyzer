from django import forms


class UploadCSVForm(forms.Form):
    file = forms.FileField(
        label="Upload CSV dataset",
        help_text="Upload a CSV with columns like Stress, Anxiety, Sleep, Screen Time, Exercise, Age, Occupation.",
    )

    def clean_file(self):
        f = self.cleaned_data["file"]
        name = (f.name or "").lower()
        if not name.endswith(".csv"):
            raise forms.ValidationError("Only .csv files are supported.")
        return f


class PersonalInsightsForm(forms.Form):
    sleep_hours = forms.FloatField(min_value=0, max_value=24, initial=7, label="Sleep hours (per day)")
    screen_time_hours = forms.FloatField(min_value=0, max_value=24, initial=4, label="Screen time (hours/day)")
    exercise_frequency = forms.FloatField(min_value=0, max_value=14, initial=3, label="Exercise frequency (per week)")
    stress_level = forms.FloatField(min_value=0, max_value=10, initial=5, label="Stress level (0-10)")
    anxiety_level = forms.FloatField(min_value=0, max_value=10, initial=5, label="Anxiety level (0-10)")

