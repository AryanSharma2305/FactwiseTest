import re
from pathlib import Path

from django.conf import settings

from project_board_base import ProjectBoardBase

from .exceptions import ConflictError, ValidationError
from .storage import boards_table, tasks_table, teams_table, users_table
from .utils import get_or_404, new_id, now, parse_request, required_str, to_json

NAME_MAX = 64
DESCRIPTION_MAX = 128

BOARD_OPEN = "OPEN"
BOARD_CLOSED = "CLOSED"

TASK_STATUSES = ["OPEN", "IN_PROGRESS", "COMPLETE"]


class ProjectBoardService(ProjectBoardBase):

    def create_board(self, request: str):
        data = parse_request(request)
        name = required_str(data, "name", NAME_MAX)
        description = required_str(data, "description", DESCRIPTION_MAX, allow_empty=True)
        team = get_or_404(teams_table, data.get("team_id"), "Team")

        for board in boards_table.find(team_id=team["id"]):
            if board["name"].lower() == name.lower():
                raise ConflictError(f"Board '{name}' already exists for this team")

        board = {
            "id": new_id(),
            "name": name,
            "description": description,
            "team_id": team["id"],
            "status": BOARD_OPEN,
            "creation_time": data.get("creation_time") or now(),
            "end_time": None,
        }
        boards_table.save(board)
        return to_json({"id": board["id"]})

    def close_board(self, request: str) -> str:
        data = parse_request(request)
        board = get_or_404(boards_table, data.get("id"), "Board")
        if board["status"] == BOARD_CLOSED:
            raise ValidationError("Board is already closed")

        pending = [t for t in tasks_table.find(board_id=board["id"]) if t["status"] != "COMPLETE"]
        if pending:
            raise ValidationError(f"Cannot close board, {len(pending)} task(s) are not COMPLETE")

        board["status"] = BOARD_CLOSED
        board["end_time"] = now()
        boards_table.save(board)
        return to_json({"id": board["id"], "status": BOARD_CLOSED})

    def add_task(self, request: str) -> str:
        data = parse_request(request)
        title = required_str(data, "title", NAME_MAX)
        description = required_str(data, "description", DESCRIPTION_MAX, allow_empty=True)
        board = get_or_404(boards_table, data.get("board_id"), "Board")
        user = get_or_404(users_table, data.get("user_id"), "User")

        if board["status"] != BOARD_OPEN:
            raise ValidationError("Tasks can only be added to an OPEN board")

        team = teams_table.get(board["team_id"])
        if team and user["id"] not in team["members"]:
            raise ValidationError("Task can only be assigned to a member of the board's team")

        for task in tasks_table.find(board_id=board["id"]):
            if task["title"].lower() == title.lower():
                raise ConflictError(f"Task '{title}' already exists on this board")

        task = {
            "id": new_id(),
            "board_id": board["id"],
            "title": title,
            "description": description,
            "user_id": user["id"],
            "status": "OPEN",
            "creation_time": data.get("creation_time") or now(),
        }
        tasks_table.save(task)
        return to_json({"id": task["id"]})

    def update_task_status(self, request: str):
        data = parse_request(request)
        task = get_or_404(tasks_table, data.get("id"), "Task")
        status = data.get("status")
        if status not in TASK_STATUSES:
            raise ValidationError(f"Status must be one of {', '.join(TASK_STATUSES)}")

        board = boards_table.get(task["board_id"])
        if board and board["status"] == BOARD_CLOSED:
            raise ValidationError("Cannot update tasks of a closed board")

        task["status"] = status
        tasks_table.save(task)
        return to_json({"id": task["id"], "status": status})

    def list_boards(self, request: str) -> str:
        data = parse_request(request)
        team = get_or_404(teams_table, data.get("id"), "Team")
        boards = boards_table.find(team_id=team["id"], status=BOARD_OPEN)
        boards.sort(key=lambda b: b["creation_time"])
        return to_json([{"id": b["id"], "name": b["name"]} for b in boards])

    def export_board(self, request: str) -> str:
        data = parse_request(request)
        board = get_or_404(boards_table, data.get("id"), "Board")
        team = teams_table.get(board["team_id"]) or {}
        tasks = tasks_table.find(board_id=board["id"])

        text = BoardTextExporter(board, team, tasks).render()

        out_dir = Path(settings.OUT_DIR)
        out_dir.mkdir(parents=True, exist_ok=True)
        safe_name = re.sub(r"[^A-Za-z0-9_-]+", "_", board["name"]).strip("_") or "board"
        file_name = f"{safe_name}_{board['id']}.txt"
        (out_dir / file_name).write_text(text, encoding="utf-8")

        return to_json({"out_file": file_name})


class BoardTextExporter:
    """Builds a plain text view of a board, grouped by task status."""

    WIDTH = 70

    def __init__(self, board, team, tasks):
        self.board = board
        self.team = team
        self.tasks = sorted(tasks, key=lambda t: t["creation_time"])

    def render(self):
        lines = []
        lines += self._header()
        lines += self._summary()
        for status in TASK_STATUSES:
            lines += self._section(status)
        lines.append("=" * self.WIDTH)
        lines.append(f"Exported on {now()} UTC")
        return "\n".join(lines) + "\n"

    def _header(self):
        b = self.board
        return [
            "=" * self.WIDTH,
            f"  BOARD : {b['name']}".ljust(self.WIDTH - 12) + f"[{b['status']}]",
            "=" * self.WIDTH,
            f"  Team        : {self.team.get('name', '-')}",
            f"  Description : {b['description'] or '-'}",
            f"  Created     : {b['creation_time']}",
            f"  Closed      : {b['end_time'] or '-'}",
            "",
        ]

    def _summary(self):
        total = len(self.tasks)
        done = sum(1 for t in self.tasks if t["status"] == "COMPLETE")
        percent = int(done * 100 / total) if total else 0
        bar_len = 30
        filled = int(bar_len * percent / 100)
        bar = "#" * filled + "-" * (bar_len - filled)

        counts = "  ".join(
            f"{s}: {sum(1 for t in self.tasks if t['status'] == s)}" for s in TASK_STATUSES
        )
        return [
            f"  Progress    : [{bar}] {percent}%  ({done}/{total} done)",
            f"  {counts}",
            "",
        ]

    def _section(self, status):
        tasks = [t for t in self.tasks if t["status"] == status]
        lines = ["-" * self.WIDTH, f"  {status.replace('_', ' ')} ({len(tasks)})", "-" * self.WIDTH]
        if not tasks:
            lines.append("    (no tasks)")
        for i, task in enumerate(tasks, start=1):
            user = users_table.get(task["user_id"]) or {}
            lines.append(f"  {i}. {task['title']}")
            if task["description"]:
                lines.append(f"     {task['description']}")
            lines.append(f"     Assigned to: {user.get('display_name', 'unknown')}  |  Created: {task['creation_time']}")
        lines.append("")
        return lines
