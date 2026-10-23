from user_base import UserBase

from .exceptions import ConflictError, ValidationError
from .storage import teams_table, users_table
from .utils import get_or_404, new_id, now, parse_request, required_str, to_json

NAME_MAX = 64
DISPLAY_NAME_MAX = 64


class UserService(UserBase):

    def create_user(self, request: str) -> str:
        data = parse_request(request)
        name = required_str(data, "name", NAME_MAX)
        display_name = required_str(data, "display_name", DISPLAY_NAME_MAX)

        if self._name_taken(name):
            raise ConflictError(f"User name '{name}' already exists")

        user = {
            "id": new_id(),
            "name": name,
            "display_name": display_name,
            "creation_time": now(),
        }
        users_table.save(user)
        return to_json({"id": user["id"]})

    def list_users(self) -> str:
        users = sorted(users_table.all(), key=lambda u: u["creation_time"])
        return to_json([self._public(u) for u in users])

    def describe_user(self, request: str) -> str:
        data = parse_request(request)
        user = get_or_404(users_table, data.get("id"), "User")
        return to_json(self._public(user))

    def update_user(self, request: str) -> str:
        data = parse_request(request)
        user = get_or_404(users_table, data.get("id"), "User")
        changes = data.get("user")
        if not isinstance(changes, dict):
            raise ValidationError("'user' object is required")

        if "name" in changes and changes["name"] != user["name"]:
            raise ValidationError("User name cannot be updated")
        if "display_name" in changes:
            user["display_name"] = required_str(changes, "display_name", DISPLAY_NAME_MAX)

        users_table.save(user)
        return to_json({"id": user["id"]})

    def get_user_teams(self, request: str) -> str:
        data = parse_request(request)
        user = get_or_404(users_table, data.get("id"), "User")
        teams = [t for t in teams_table.all() if user["id"] in t["members"]]
        return to_json([
            {
                "id": t["id"],
                "name": t["name"],
                "description": t["description"],
                "creation_time": t["creation_time"],
            }
            for t in teams
        ])

    @staticmethod
    def _name_taken(name):
        return any(u["name"].lower() == name.lower() for u in users_table.all())

    @staticmethod
    def _public(user):
        return {
            "id": user["id"],
            "name": user["name"],
            "display_name": user["display_name"],
            "creation_time": user["creation_time"],
        }
