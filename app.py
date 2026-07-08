import logging
import os

from dotenv import load_dotenv
from flask import Flask
from flask_socketio import SocketIO

from config import Config
from models import init_db, seed_admin
from routes import bp

# Load environment variables from .env file
load_dotenv()


def create_app():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    app = Flask(__name__)
    app.config.from_object(Config)
    app.register_blueprint(bp)

    socketio = SocketIO(app, cors_allowed_origins="*")
    app.extensions["socketio"] = socketio

    @socketio.on("connect")
    def handle_connect():
        socketio.emit("connected", {"message": "Live SeaGuard feed connected"})

    with app.app_context():
        init_db()
        seed_admin()

    return app


app = create_app()


if __name__ == "__main__":
    app.run(debug=os.getenv("DEBUG", "False").lower() == "true", host="0.0.0.0", port=5000)
