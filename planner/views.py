import json

from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from .boards import ProjectBoardService
from .exceptions import PlannerError
from .teams import TeamService
from .users import UserService

user_service = UserService()
team_service = TeamService()
board_service = ProjectBoardService()


def api_view(handler, takes_body=True):
    """
    Wraps a service method as a Django view.
    The request body (JSON) is passed as-is to the service and the
    JSON string it returns is sent back to the client.
    """
    @csrf_exempt
    @require_http_methods(["POST"] if takes_body else ["GET"])
    def view(request):
        try:
            if takes_body:
                result = handler(request.body.decode("utf-8") or "{}")
            else:
                result = handler()
        except PlannerError as e:
            return JsonResponse({"error": str(e)}, status=e.status_code)
        return HttpResponse(result or json.dumps({}), content_type="application/json")

    return view


# users
create_user = api_view(user_service.create_user)
list_users = api_view(user_service.list_users, takes_body=False)
describe_user = api_view(user_service.describe_user)
update_user = api_view(user_service.update_user)
get_user_teams = api_view(user_service.get_user_teams)

# teams
create_team = api_view(team_service.create_team)
list_teams = api_view(team_service.list_teams, takes_body=False)
describe_team = api_view(team_service.describe_team)
update_team = api_view(team_service.update_team)
add_users_to_team = api_view(team_service.add_users_to_team)
remove_users_from_team = api_view(team_service.remove_users_from_team)
list_team_users = api_view(team_service.list_team_users)

# boards and tasks
create_board = api_view(board_service.create_board)
close_board = api_view(board_service.close_board)
add_task = api_view(board_service.add_task)
update_task_status = api_view(board_service.update_task_status)
list_boards = api_view(board_service.list_boards)
export_board = api_view(board_service.export_board)
