from team_base import TeamBase

from .exceptions import ConflictError, ValidationError
from .storage import teams_table, users_table
from .utils import get_or_404, new_id, now, parse_request, required_str, to_json

NAME_MAX = 64
DESCRIPTION_MAX = 128
MAX_TEAM_USERS = 50


class TeamService(TeamBase):

    def create_team(self, request: str) -> str:
        data = parse_request(request)
        name = required_str(data, "name", NAME_MAX)
        description = required_str(data, "description", DESCRIPTION_MAX, allow_empty=True)
        admin = get_or_404(users_table, data.get("admin"), "Admin user")

        if self._name_taken(name):
            raise ConflictError(f"Team name '{name}' already exists")

        team = {
            "id": new_id(),
            "name": name,
            "description": description,
            "admin": admin["id"],
            "members": [admin["id"]],  # admin is always part of the team
            "creation_time": now(),
        }
        teams_table.save(team)
        return to_json({"id": team["id"]})

    def list_teams(self) -> str:
        teams = sorted(teams_table.all(), key=lambda t: t["creation_time"])
        return to_json([self._public(t) for t in teams])

    def describe_team(self, request: str) -> str:
        data = parse_request(request)
        team = get_or_404(teams_table, data.get("id"), "Team")
        return to_json(self._public(team))

    def update_team(self, request: str) -> str:
        data = parse_request(request)
        team = get_or_404(teams_table, data.get("id"), "Team")
        changes = data.get("team")
        if not isinstance(changes, dict):
            raise ValidationError("'team' object is required")

        if "name" in changes:
            name = required_str(changes, "name", NAME_MAX)
            if name.lower() != team["name"].lower() and self._name_taken(name):
                raise ConflictError(f"Team name '{name}' already exists")
            team["name"] = name

        if "description" in changes:
            team["description"] = required_str(changes, "description", DESCRIPTION_MAX, allow_empty=True)

        if "admin" in changes:
            admin = get_or_404(users_table, changes.get("admin"), "Admin user")
            if admin["id"] not in team["members"]:
                if len(team["members"]) >= MAX_TEAM_USERS:
                    raise ValidationError(f"A team can have max {MAX_TEAM_USERS} users")
                team["members"].append(admin["id"])
            team["admin"] = admin["id"]

        teams_table.save(team)
        return to_json({"id": team["id"]})

    def add_users_to_team(self, request: str):
        data = parse_request(request)
        team = get_or_404(teams_table, data.get("id"), "Team")
        user_ids = self._user_list(data)

        for user_id in user_ids:
            get_or_404(users_table, user_id, "User")

        new_members = [u for u in user_ids if u not in team["members"]]
        if len(team["members"]) + len(new_members) > MAX_TEAM_USERS:
            raise ValidationError(f"A team can have max {MAX_TEAM_USERS} users")

        team["members"].extend(new_members)
        teams_table.save(team)
        return to_json({"id": team["id"], "added": len(new_members)})

    def remove_users_from_team(self, request: str):
        data = parse_request(request)
        team = get_or_404(teams_table, data.get("id"), "Team")
        user_ids = self._user_list(data)

        if team["admin"] in user_ids:
            raise ValidationError("Team admin cannot be removed. Change the admin first")
        not_members = [u for u in user_ids if u not in team["members"]]
        if not_members:
            raise ValidationError(f"Users not in team: {', '.join(not_members)}")

        team["members"] = [m for m in team["members"] if m not in user_ids]
        teams_table.save(team)
        return to_json({"id": team["id"], "removed": len(user_ids)})

    def list_team_users(self, request: str):
        data = parse_request(request)
        team = get_or_404(teams_table, data.get("id"), "Team")
        result = []
        for user_id in team["members"]:
            user = users_table.get(user_id)
            if user:
                result.append({
                    "id": user["id"],
                    "name": user["name"],
                    "display_name": user["display_name"],
                })
        return to_json(result)

    @staticmethod
    def _user_list(data):
        users = data.get("users")
        if not isinstance(users, list) or not users:
            raise ValidationError("'users' must be a non empty list")
        if len(users) > MAX_TEAM_USERS:
            raise ValidationError(f"Max {MAX_TEAM_USERS} users allowed in one request")
        if not all(isinstance(u, str) for u in users):
            raise ValidationError("User ids must be strings")
        return list(dict.fromkeys(users))  # remove duplicates, keep order

    @staticmethod
    def _name_taken(name):
        return any(t["name"].lower() == name.lower() for t in teams_table.all())

    @staticmethod
    def _public(team):
        return {
            "id": team["id"],
            "name": team["name"],
            "description": team["description"],
            "creation_time": team["creation_time"],
            "admin": team["admin"],
        }
