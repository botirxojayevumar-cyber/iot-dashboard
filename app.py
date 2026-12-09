"""Entry point: python app.py"""
import logging

from dashboard import config
from dashboard.web import create_app

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

app = create_app()

if __name__ == "__main__":
    # threaded=True: several browser tabs can poll the API at the same time.
    # use_reloader=False: the reloader would start a second MQTT client.
    app.run(host=config.HTTP_HOST, port=config.HTTP_PORT, threaded=True, use_reloader=False)
