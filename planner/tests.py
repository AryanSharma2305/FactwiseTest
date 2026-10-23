import json
import shutil
import tempfile
from pathlib import Path

from django.test import SimpleTestCase, override_settings

from .boards import ProjectBoardService
from .exceptions import ConflictError, NotFoundError, ValidationError
from .teams import TeamService
from .users import UserService


class BaseTest(SimpleTestCase):
    """Every test runs against a fresh temporary db/ and out/ folder."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.override = override_settings(
            DB_DIR=Path(self.tmp) / "db", OUT_DIR=Path(self.tmp) / "out"
        )
        self.override.enable()
        self.users = UserService()
        self.teams = TeamService()
        self.boards = ProjectBoardService()

    def tearDown(self):
        self.override.disable()
        shutil.rmtree(self.tmp)

    def make_user(self, name="ravi"):
        res = self.users.create_user(json.dumps({"name": name, "display_name": name.title()}))
        return json.loads(res)["id"]

    def make_team(self, admin, name="Alpha"):
        res = self.teams.create_team(json.dumps({"name": name, "description": "d", "admin": admin}))
        return json.loads(res)["id"]


class UserTests(BaseTest):

    def test_create_and_describe(self):
        uid = self.make_user("amit")
        user = json.loads(self.users.describe_user(json.dumps({"id": uid})))
        self.assertEqual(user["name"], "amit")

    def test_duplicate_name(self):
        self.make_user("amit")
        with self.assertRaises(ConflictError):
            self.make_user("AMIT")

    def test_name_too_long(self):
        with self.assertRaises(ValidationError):
            self.users.create_user(json.dumps({"name": "a" * 65, "display_name": "x"}))

    def test_name_cannot_be_updated(self):
        uid = self.make_user("amit")
        with self.assertRaises(ValidationError):
            self.users.update_user(json.dumps({"id": uid, "user": {"name": "new"}}))

    def test_update_display_name(self):
        uid = self.make_user("amit")
        self.users.update_user(json.dumps({"id": uid, "user": {"display_name": "Amit K"}}))
        user = json.loads(self.users.describe_user(json.dumps({"id": uid})))
        self.assertEqual(user["display_name"], "Amit K")

    def test_bad_json(self):
        with self.assertRaises(ValidationError):
            self.users.create_user("not json")

    def test_unknown_user(self):
        with self.assertRaises(NotFoundError):
            self.users.describe_user(json.dumps({"id": "nope"}))


class TeamTests(BaseTest):

    def test_admin_is_member(self):
        uid = self.make_user()
        tid = self.make_team(uid)
        members = json.loads(self.teams.list_team_users(json.dumps({"id": tid})))
        self.assertEqual([m["id"] for m in members], [uid])

    def test_duplicate_team_name(self):
        uid = self.make_user()
        self.make_team(uid, "Alpha")
        with self.assertRaises(ConflictError):
            self.make_team(uid, "alpha")

    def test_add_remove_users(self):
        admin = self.make_user("admin")
        u1 = self.make_user("u1")
        tid = self.make_team(admin)
        self.teams.add_users_to_team(json.dumps({"id": tid, "users": [u1, u1]}))
        self.assertEqual(len(json.loads(self.teams.list_team_users(json.dumps({"id": tid})))), 2)

        teams_of_u1 = json.loads(self.users.get_user_teams(json.dumps({"id": u1})))
        self.assertEqual(teams_of_u1[0]["id"], tid)

        self.teams.remove_users_from_team(json.dumps({"id": tid, "users": [u1]}))
        self.assertEqual(len(json.loads(self.teams.list_team_users(json.dumps({"id": tid})))), 1)

    def test_cannot_remove_admin(self):
        admin = self.make_user()
        tid = self.make_team(admin)
        with self.assertRaises(ValidationError):
            self.teams.remove_users_from_team(json.dumps({"id": tid, "users": [admin]}))

    def test_team_size_limit(self):
        admin = self.make_user("admin")
        tid = self.make_team(admin)
        ids = [self.make_user(f"user{i}") for i in range(50)]
        with self.assertRaises(ValidationError):
            self.teams.add_users_to_team(json.dumps({"id": tid, "users": ids}))

    def test_update_team(self):
        admin = self.make_user()
        tid = self.make_team(admin)
        self.teams.update_team(json.dumps({"id": tid, "team": {"name": "Beta"}}))
        team = json.loads(self.teams.describe_team(json.dumps({"id": tid})))
        self.assertEqual(team["name"], "Beta")


class BoardTests(BaseTest):

    def setUp(self):
        super().setUp()
        self.uid = self.make_user()
        self.tid = self.make_team(self.uid)
        res = self.boards.create_board(json.dumps({"name": "Sprint 1", "description": "", "team_id": self.tid}))
        self.bid = json.loads(res)["id"]

    def add_task(self, title="Login page"):
        res = self.boards.add_task(json.dumps({
            "board_id": self.bid, "title": title, "description": "", "user_id": self.uid
        }))
        return json.loads(res)["id"]

    def test_duplicate_board_name(self):
        with self.assertRaises(ConflictError):
            self.boards.create_board(json.dumps({"name": "sprint 1", "description": "", "team_id": self.tid}))

    def test_duplicate_task_title(self):
        self.add_task("A")
        with self.assertRaises(ConflictError):
            self.add_task("a")

    def test_task_user_must_be_in_team(self):
        outsider = self.make_user("outsider")
        with self.assertRaises(ValidationError):
            self.boards.add_task(json.dumps({
                "board_id": self.bid, "title": "X", "description": "", "user_id": outsider
            }))

    def test_close_board_flow(self):
        task = self.add_task()
        with self.assertRaises(ValidationError):
            self.boards.close_board(json.dumps({"id": self.bid}))

        self.boards.update_task_status(json.dumps({"id": task, "status": "COMPLETE"}))
        self.boards.close_board(json.dumps({"id": self.bid}))

        self.assertEqual(json.loads(self.boards.list_boards(json.dumps({"id": self.tid}))), [])
        with self.assertRaises(ValidationError):
            self.add_task("After close")

    def test_invalid_status(self):
        task = self.add_task()
        with self.assertRaises(ValidationError):
            self.boards.update_task_status(json.dumps({"id": task, "status": "DONE"}))

    def test_export(self):
        self.add_task()
        res = json.loads(self.boards.export_board(json.dumps({"id": self.bid})))
        content = (Path(self.tmp) / "out" / res["out_file"]).read_text()
        self.assertIn("Sprint 1", content)
        self.assertIn("Login page", content)


@override_settings(ROOT_URLCONF="planner_project.urls")
class ApiTests(BaseTest):

    def test_create_user_over_http(self):
        res = self.client.post("/api/users/create", data={"name": "neha", "display_name": "Neha"},
                               content_type="application/json")
        self.assertEqual(res.status_code, 200)
        self.assertIn("id", res.json())

        res = self.client.post("/api/users/create", data={"name": "neha", "display_name": "Neha"},
                               content_type="application/json")
        self.assertEqual(res.status_code, 409)

    def test_list_users_over_http(self):
        self.make_user()
        res = self.client.get("/api/users/list")
        self.assertEqual(len(res.json()), 1)
