"""Entry point for running the Polaris Flask backend server."""

import os
from backend.app import create_app
from backend.app.extensions import db


app = create_app(os.getenv("FLASK_ENV", "development"))

with app.app_context():
    db.create_all()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")))
