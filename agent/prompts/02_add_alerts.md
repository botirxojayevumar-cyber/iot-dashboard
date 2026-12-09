Context files: dashboard/config.py, dashboard/web.py, tests/test_web.py

Add threshold alerts to the JSON API:
1. In dashboard/config.py add ALERT_THRESHOLDS = {"thermo": {"temperature": {"max": 30}},
   "distance": {"distance": {"min": 100}}}.
2. In dashboard/web.py, in the /api/sensors route, set entry["alert"] = True for a sensor when
   one of its values is above "max" or below "min", otherwise False (also False when there is no data).
3. In tests/test_web.py add two tests: temperature 35 gives "alert": true for thermo,
   temperature 20 gives "alert": false.
Change only these three files and keep all existing code and tests.
