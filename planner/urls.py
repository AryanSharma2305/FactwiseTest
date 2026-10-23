from django.urls import path

from . import views

urlpatterns = [
    path("users/create", views.create_user),
    path("users/list", views.list_users),
    path("users/describe", views.describe_user),
    path("users/update", views.update_user),
    path("users/teams", views.get_user_teams),

    path("teams/create", views.create_team),
    path("teams/list", views.list_teams),
    path("teams/describe", views.describe_team),
    path("teams/update", views.update_team),
    path("teams/add-users", views.add_users_to_team),
    path("teams/remove-users", views.remove_users_from_team),
    path("teams/users", views.list_team_users),

    path("boards/create", views.create_board),
    path("boards/close", views.close_board),
    path("boards/list", views.list_boards),
    path("boards/export", views.export_board),
    path("tasks/add", views.add_task),
    path("tasks/update-status", views.update_task_status),
]
