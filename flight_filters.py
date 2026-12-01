from datetime import datetime, timedelta
from sqlalchemy import and_
from models import Flight, STATUS_LOOKUP, VALID_FLIGHT_STATUSES

# Supported date/datetime input formats from HTML forms or API query strings
DATETIME_FORMATS = (
    "%Y-%m-%dT%H:%M",      # HTML <input type="datetime-local">
    "%Y-%m-%d %H:%M",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%d %H:%M:%S",
)
DATE_FORMAT = "%Y-%m-%d"   # HTML <input type="date">

DEFAULT_PER_PAGE = 50
MAX_PER_PAGE = 100


def _parse_datetime(value: str, param_name: str) -> datetime:
    """Parse an ISO or space-separated datetime string, or date-only string."""
    cleaned = value.strip()
    for fmt in DATETIME_FORMATS:
        try:
            return datetime.strptime(cleaned, fmt)
        except ValueError:
            continue
    try:
        return datetime.strptime(cleaned, DATE_FORMAT)
    except ValueError as exc:
        raise ValueError(
            f"Invalid '{param_name}' value '{value}'. Use YYYY-MM-DD or YYYY-MM-DD HH:MM."
        ) from exc


def _escape_like(value: str) -> str:
    """Treat %, _ and \\ typed by users as literal characters in ILIKE."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _parse_positive_int(raw_value, default: int, max_value: int | None = None) -> int:
    """Safely parse pagination integers with sensible bounds."""
    if raw_value is None or str(raw_value).strip() == "":
        return default
    try:
        parsed = int(raw_value)
    except (TypeError, ValueError):
        return default
    if parsed < 1:
        return default
    if max_value is not None and parsed > max_value:
        return max_value
    return parsed


def build_flight_filter_query(params):
    """
    Build a dynamic SQLAlchemy query on Flight from Flask request.args or a dict.

    Supported simultaneous query parameters (FR 02):
      - flight_number : exact or prefix match (e.g., KN-101 or KN)
      - destination   : case-insensitive match (e.g., New York or JFK)
      - date          : full-day range on departure_time (YYYY-MM-DD)
      - start_time    : lower bound on departure_time (YYYY-MM-DD or YYYY-MM-DD HH:MM)
      - end_time      : upper bound on departure_time (YYYY-MM-DD or YYYY-MM-DD HH:MM)
      - status        : standardized flight status (On Time, Delayed, Departing,
                        In Flight, Arriving, Landed)

    Returns:
        tuple[Query, dict]: (filtered SQLAlchemy query, dict of applied filters)
    Raises:
        ValueError: if a date/time or status parameter is malformed.
    """
    conditions = []
    applied_filters = {}

    # 1. Flight number filter
    flight_number = (params.get("flight_number") or "").strip()
    if flight_number:
        conditions.append(Flight.flight_number.ilike(f"{_escape_like(flight_number)}%", escape="\\"))
        applied_filters["flight_number"] = flight_number

    # 2. Destination filter
    destination = (params.get("destination") or "").strip()
    if destination:
        # Note for WBS 2.1.2: leading wildcard '%...%' works for partial city/code
        # searches; switch to prefix or add a pg_trgm index if load testing requires it.
        conditions.append(Flight.destination.ilike(f"%{_escape_like(destination)}%", escape="\\"))
        applied_filters["destination"] = destination

    # 3. Date / Time range filter (index-friendly range predicate on departure_time)
    date_str = (params.get("date") or "").strip()
    start_str = (params.get("start_time") or "").strip()
    end_str = (params.get("end_time") or "").strip()

    if date_str:
        try:
            day_start = datetime.strptime(date_str, DATE_FORMAT)
        except ValueError as exc:
            raise ValueError(
                f"Invalid 'date' value '{date_str}'. Expected YYYY-MM-DD."
            ) from exc
        day_end = day_start + timedelta(days=1)
        conditions.append(Flight.departure_time >= day_start)
        conditions.append(Flight.departure_time < day_end)
        applied_filters["date"] = date_str
    else:
        start_dt = _parse_datetime(start_str, "start_time") if start_str else None
        end_dt = _parse_datetime(end_str, "end_time") if end_str else None

        if start_dt and end_dt and start_dt > end_dt:
            raise ValueError("'start_time' must be earlier than or equal to 'end_time'.")

        if start_dt:
            conditions.append(Flight.departure_time >= start_dt)
            applied_filters["start_time"] = start_str
        if end_dt:
            # If user passed a date-only end_time, include that entire day
            if len(end_str) == 10:
                conditions.append(Flight.departure_time < end_dt + timedelta(days=1))
            else:
                conditions.append(Flight.departure_time <= end_dt)
            applied_filters["end_time"] = end_str

    # 4. Status filter (exact match against canonical value to use B-Tree index)
    raw_status = (params.get("status") or "").strip()
    if raw_status:
        canonical_status = STATUS_LOOKUP.get(raw_status.lower())
        if not canonical_status:
            valid_list = ", ".join(VALID_FLIGHT_STATUSES)
            raise ValueError(
                f"Invalid 'status' value '{raw_status}'. Valid options: {valid_list}."
            )
        conditions.append(Flight.status == canonical_status)
        applied_filters["status"] = canonical_status

    query = Flight.query
    if conditions:
        query = query.filter(and_(*conditions))

    query = query.order_by(Flight.departure_time.asc(), Flight.id.asc())
    return query, applied_filters


def search_flights(params):
    """
    Execute the dynamic flight search with pagination for API and template routes.

    Returns:
        dict containing flight ORM objects, pagination metadata, and applied filters.
    """
    page = _parse_positive_int(params.get("page"), default=1)
    per_page = _parse_positive_int(
        params.get("per_page") or params.get("limit"),
        default=DEFAULT_PER_PAGE,
        max_value=MAX_PER_PAGE,
    )

    query, applied_filters = build_flight_filter_query(params)
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)

    return {
        "items": pagination.items,
        "total": pagination.total,
        "page": pagination.page,
        "per_page": pagination.per_page,
        "total_pages": pagination.pages,
        "applied_filters": applied_filters,
    }