from flask import Blueprint, abort, jsonify, url_for

from auth import get_current_user_id as _get_current_user_id
from models import Notification, db

notifications_bp = Blueprint("notifications", __name__, url_prefix="/api/notifications")


@notifications_bp.get("")
def list_unread():
    user_id = _get_current_user_id()
    if user_id is None:
        abort(401)

    alerts = (
        Notification.query.filter_by(user_id=user_id, is_read=False)
        .order_by(Notification.created_at.asc(), Notification.id.asc())
        .all()
    )
    response = jsonify(
        notifications=[
            {
                "id": alert.id,
                "message": alert.message,
                "dismiss_url": url_for("notifications.dismiss", notification_id=alert.id),
            }
            for alert in alerts
        ]
    )
    response.headers["Cache-Control"] = "no-store"
    return response


@notifications_bp.patch("/<int:notification_id>")
def dismiss(notification_id):
    user_id = _get_current_user_id()
    if user_id is None:
        abort(401)

    alert = Notification.query.filter_by(id=notification_id, user_id=user_id).first_or_404()
    if not alert.is_read:
        alert.is_read = True
        db.session.commit()
    return "", 204
