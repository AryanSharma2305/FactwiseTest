# Team Project Planner

A small Django app that implements the APIs in `user_base.py`, `team_base.py` and `project_board_base.py`.
Data is stored as JSON files in the `db/` folder and boards are exported as text files in `out/`.

## Setup

```bash
python -m venv venv
venv\Scripts\activate        # Windows  (Linux/Mac: source venv/bin/activate)
pip install -r requirements.txt

python manage.py runserver   # start the API server on http://127.0.0.1:8000
python manage.py test planner   # run the tests
```

## Project structure

```
planner_project/      Django settings and root urls
planner/
  storage.py          JsonTable - small helper to read/write one JSON file per entity
  utils.py            request parsing, field validation, id/time helpers
  exceptions.py       ValidationError (400), NotFoundError (404), ConflictError (409)
  users.py            UserService(UserBase)
  teams.py            TeamService(TeamBase)
  boards.py           ProjectBoardService(ProjectBoardBase) + BoardTextExporter
  views.py            maps each service method to a Django endpoint
  urls.py             API routes
  tests.py            unit + API tests
db/                   JSON data files (created at runtime)
out/                  exported boards
```

## APIs

All endpoints accept and return JSON. Write/lookup APIs are `POST` with the JSON body described in the base
class docstrings. List APIs without input are `GET`.

| Method | URL | Service method |
|---|---|---|
| POST | /api/users/create | create_user |
| GET  | /api/users/list | list_users |
| POST | /api/users/describe | describe_user |
| POST | /api/users/update | update_user |
| POST | /api/users/teams | get_user_teams |
| POST | /api/teams/create | create_team |
| GET  | /api/teams/list | list_teams |
| POST | /api/teams/describe | describe_team |
| POST | /api/teams/update | update_team |
| POST | /api/teams/add-users | add_users_to_team |
| POST | /api/teams/remove-users | remove_users_from_team |
| POST | /api/teams/users | list_team_users |
| POST | /api/boards/create | create_board |
| POST | /api/boards/close | close_board |
| POST | /api/boards/list | list_boards |
| POST | /api/boards/export | export_board |
| POST | /api/tasks/add | add_task |
| POST | /api/tasks/update-status | update_task_status |

Example:

```bash
curl -X POST http://127.0.0.1:8000/api/users/create -H "Content-Type: application/json" -d "{\"name\": \"ravi\", \"display_name\": \"Ravi Kumar\"}"
```

Errors come back as `{"error": "<message>"}` with status 400, 404 or 409.

## Design choices

- **Services separate from Django.** Each base class is implemented by a plain Python service that takes and
  returns JSON strings, exactly as the base classes describe. Django views are a thin wrapper around them.
  This keeps the business rules testable without HTTP and keeps the views very small.
- **JSON file storage.** One file per entity (`users.json`, `teams.json`, `boards.json`, `tasks.json`).
  Records are stored as a dict keyed by id, so lookup by id is O(1). JSON was chosen because it is readable,
  needs no extra library, and fits the small data size of this tool. Writes go to a temp file first and are
  then renamed, so a crash never leaves a broken file. A lock protects concurrent requests in one process.
  Django's own database/ORM is not used, as the problem asks for local file storage.
- **Exceptions with HTTP codes.** Each custom exception carries its status code, so the view only needs one
  `except` block.
- **Readable ids.** Short 12 char hex ids from uuid4.

## Assumptions

- `add_task` needs a `board_id` in the request (the docstring does not mention one, but a task must belong to a board).
- A task can only be assigned to a user who is a member of the board's team.
- The team admin is automatically added as a team member and cannot be removed (change admin first).
- A team can have at most 50 members in total, and one add/remove request can have at most 50 user ids.
- Removing a user who is not in the team is an error. Adding a user who is already in the team is ignored.
- Names are unique case-insensitively (`Alpha` and `alpha` are the same) and are trimmed.
- Display name is max 64 characters on both create and update (docstrings say 64 and 128, kept it consistent).
- `description` fields are optional and may be empty.
- `creation_time` for boards and tasks is taken from the request if given, otherwise the server time (UTC) is used.
- Task status can not be changed once its board is CLOSED. Closing an already closed board is an error.
- `list_boards` returns only OPEN boards, as written in the base class comment.

## Board export

`export_board` writes `out/<board_name>_<board_id>.txt` with the board details, a progress bar and tasks grouped
by status:

```
======================================================================
  BOARD : Sprint 1                                        [OPEN]
======================================================================
  Team        : Backend
  Description : First release
  Created     : 2026-10-23 07:20:25
  Closed      : -

  Progress    : [###############---------------] 50%  (1/2 done)
  OPEN: 1  IN_PROGRESS: 0  COMPLETE: 1

----------------------------------------------------------------------
  OPEN (1)
----------------------------------------------------------------------
  1. Signup API
     Assigned to: Ravi Kumar  |  Created: 2026-10-23 07:20:25
...
```

## Possible improvements

- Swap `JsonTable` with SQLite or a real database without touching the services.
- Pagination for list APIs, and a delete API for users/teams/boards.
