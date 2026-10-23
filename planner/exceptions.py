class PlannerError(Exception):
    """Base error for all planner APIs."""
    status_code = 400


class ValidationError(PlannerError):
    status_code = 400


class NotFoundError(PlannerError):
    status_code = 404


class ConflictError(PlannerError):
    """Raised when a unique constraint (like a name) is violated."""
    status_code = 409
