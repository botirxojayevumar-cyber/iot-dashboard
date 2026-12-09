Add threshold alerts to the dashboard: if temperature > 30 °C or distance < 100 mm,
the corresponding card gets a red border and /api/sensors returns "alert": true for that sensor.
Thresholds must be configurable in dashboard/config.py. Add unit tests for the alert logic.
