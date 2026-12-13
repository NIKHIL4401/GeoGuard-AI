import json
import os
from threading import Lock

import ee


PROJECT_ID = "geoguard-ai-517216"

_initialized = False
_lock = Lock()


def initialize_earth_engine():
    """
    Initialize Earth Engine once per backend process.

    Render:
        Reads service-account JSON from EE_SERVICE_ACCOUNT_JSON.

    Local development:
        Uses the existing Google credentials available to the environment.
    """
    global _initialized

    if _initialized:
        return

    with _lock:
        if _initialized:
            return

        service_account_json = os.getenv("EE_SERVICE_ACCOUNT_JSON")

        if service_account_json:
            try:
                service_account_info = json.loads(service_account_json)
                email = service_account_info.get("client_email")

                if not email:
                    raise ValueError(
                        "Service-account JSON is missing client_email."
                    )

                credentials = ee.ServiceAccountCredentials(
                    email,
                    key_data=service_account_json
                )

                ee.Initialize(
                    credentials=credentials,
                    project=PROJECT_ID
                )

            except Exception as exc:
                raise RuntimeError(
                    "Earth Engine service-account initialization failed. "
                    "Check EE_SERVICE_ACCOUNT_JSON and project permissions."
                ) from exc

        else:
            ee.Initialize(project=PROJECT_ID)

        _initialized = True
        print("Google Earth Engine initialized successfully.")
