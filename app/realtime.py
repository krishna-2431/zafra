import threading
import time
import weakref
from flask import current_app, has_request_context, session
from flask_login import current_user
from flask_socketio import emit, join_room, leave_room
from app.extensions import db, socketio
from app.models import Address, Order, Restaurant, RestaurantOwner, User
from app.services import geo_service
from app.utils.formatting import utcnow

_ACTIVE_SIMULATIONS: set[int] = set()
_SIM_LOCK = threading.Lock()
_REGISTERED_SERVERS: weakref.WeakSet = weakref.WeakSet()


RIDER_SESSION_KEY = "rider_order_ids"


def session_has_rider_access(order_id: int) -> bool:
    if not has_request_context():
        return False
    allowed = session.get(RIDER_SESSION_KEY, [])
    return isinstance(allowed, list) and int(order_id) in allowed


def grant_rider_access(order_id: int) -> None:
    allowed = list(session.get(RIDER_SESSION_KEY, []))
    oid = int(order_id)
    if oid not in allowed:
        allowed.append(oid)
    session[RIDER_SESSION_KEY] = allowed[-20:]
    session.modified = True


def user_can_access_order(user, order: Order) -> bool:
    if order is None:
        return False
    if session_has_rider_access(order.id):
        return True
    if not user or not getattr(user, "is_authenticated", False):
        return False
    if user.role == "admin":
        return True
    if order.user_id == user.id:
        return True
    if user.role == "owner" and order.restaurant_id:
        link = RestaurantOwner.query.filter_by(user_id=user.id, restaurant_id=order.restaurant_id).first()
        return link is not None
    return False


def user_can_push_rider_location(user, order: Order) -> bool:
    if order is None:
        return False
    if session_has_rider_access(order.id):
        return True
    if not user or not getattr(user, "is_authenticated", False):
        return False
    if user.role == "admin":
        return True
    if user.role == "owner" and order.restaurant_id:
        link = RestaurantOwner.query.filter_by(user_id=user.id, restaurant_id=order.restaurant_id).first()
        return link is not None
    return False


def get_order_geo_context(order: Order) -> dict:
    rest = db.session.get(Restaurant, order.restaurant_id) if order.restaurant_id else None
    if rest and rest.latitude is not None and rest.longitude is not None:
        rest_coords = (rest.latitude, rest.longitude)
    else:
        rest_coords = geo_service.coords_for_area(rest.area if rest else "Indiranagar", order.restaurant_id or 1)

    addr = db.session.get(Address, order.address_id) if order.address_id else None
    if addr and addr.latitude is not None and addr.longitude is not None:
        dest_coords = (addr.latitude, addr.longitude)
    else:
        dest_coords = (round(rest_coords[0] - 0.0185, 6), round(rest_coords[1] - 0.0145, 6))

    rider = None
    distance_km = None
    if order.rider_lat is not None and order.rider_lng is not None:
        rider = {
            "lat": order.rider_lat,
            "lng": order.rider_lng,
            "heading": order.rider_heading or 0.0,
            "updated_at": order.rider_updated_at.isoformat() if order.rider_updated_at else None,
        }
        distance_km = geo_service.haversine_km(order.rider_lat, order.rider_lng, dest_coords[0], dest_coords[1])
    else:
        distance_km = geo_service.haversine_km(rest_coords[0], rest_coords[1], dest_coords[0], dest_coords[1])

    return {
        "restaurant": {"lat": rest_coords[0], "lng": rest_coords[1], "name": order.restaurant_name},
        "destination": {"lat": dest_coords[0], "lng": dest_coords[1], "label": order.recipient_name},
        "rider": rider,
        "distance_km": distance_km,
        "ola_maps_api_key": current_app.config.get("OLA_MAPS_API_KEY", ""),
    }


def emit_order_status_update(order: Order) -> None:
    room = f"order_{order.id}"
    payload = {
        "order_id": order.id,
        "status": order.status,
        "payment_status": order.payment_status,
        "status_history": [h.to_dict() for h in order.status_history],
        "geo": get_order_geo_context(order),
    }
    socketio.emit("order_update", payload, room=room)


def emit_rider_location(order: Order) -> None:
    room = f"order_{order.id}"
    geo = get_order_geo_context(order)
    socketio.emit(
        "rider_location_update",
        {
            "order_id": order.id,
            "rider": geo["rider"],
            "distance_km": geo["distance_km"],
            "eta_mins": max(1, round(geo["distance_km"] * 4.2)) if geo["distance_km"] is not None else order.estimated_minutes,
        },
        room=room,
    )


def start_route_simulation(order_id: int) -> bool:
    with _SIM_LOCK:
        if order_id in _ACTIVE_SIMULATIONS:
            return False
        _ACTIVE_SIMULATIONS.add(order_id)

    app = current_app._get_current_object()

    def _run():
        try:
            with app.app_context():
                order = db.session.get(Order, order_id)
                if order is None or order.status == "cancelled":
                    return
                geo = get_order_geo_context(order)
                start = (geo["restaurant"]["lat"], geo["restaurant"]["lng"])
                end = (geo["destination"]["lat"], geo["destination"]["lng"])
                route = geo_service.get_route_with_fallback(start, end, current_app.config.get("OLA_MAPS_API_KEY", ""))
                raw_pts = route["points"]
                if len(raw_pts) > 22:
                    step = (len(raw_pts) - 1) / 21
                    waypoints = [raw_pts[round(i * step)] for i in range(22)]
                else:
                    waypoints = raw_pts
                for lat, lng, heading in waypoints:
                    order = db.session.get(Order, order_id)
                    if order is None or order.status == "cancelled":
                        break
                    order.rider_lat = lat
                    order.rider_lng = lng
                    order.rider_heading = heading
                    order.rider_updated_at = utcnow()
                    db.session.commit()
                    emit_rider_location(order)
                    time.sleep(1.5)
        finally:
            with _SIM_LOCK:
                _ACTIVE_SIMULATIONS.discard(order_id)

    t = threading.Thread(target=_run, daemon=True)
    t.start()
    return True


def _socket_session_user():
    raw_id = session.get("_user_id")
    if raw_id and str(raw_id).isdigit():
        user = db.session.get(User, int(raw_id))
        if user and user.is_active:
            return user
    return None


def register_socket_events() -> None:
    if socketio.server is None or socketio.server in _REGISTERED_SERVERS:
        return
    _REGISTERED_SERVERS.add(socketio.server)

    @socketio.on("join_order")
    def handle_join_order(data):
        order_id = None
        if isinstance(data, dict):
            raw = data.get("order_id")
            if isinstance(raw, int) or (isinstance(raw, str) and raw.isdigit()):
                order_id = int(raw)
        if order_id is None:
            emit("tracking_error", {"message": "Invalid order ID."})
            return
        order = db.session.get(Order, order_id)
        ws_user = _socket_session_user()
        if order is None or not user_can_access_order(ws_user, order):
            emit("tracking_error", {"message": "Unauthorized or order not found."})
            return
        join_room(f"order_{order.id}")
        emit(
            "order_update",
            {
                "order_id": order.id,
                "status": order.status,
                "payment_status": order.payment_status,
                "status_history": [h.to_dict() for h in order.status_history],
                "geo": get_order_geo_context(order),
            },
        )

    @socketio.on("leave_order")
    def handle_leave_order(data):
        if isinstance(data, dict) and str(data.get("order_id", "")).isdigit():
            leave_room(f"order_{int(data['order_id'])}")
