from django.urls import path

from . import views

app_name = 'chores'

urlpatterns = [
    path('context/', views.ChoreContextView.as_view(), name='context'),
    path('', views.ChoreListCreateView.as_view(), name='list-create'),
    path('<int:chore_id>/', views.ChoreDetailView.as_view(), name='detail'),
    path(
        'assignments/<int:assignment_id>/complete/',
        views.CompleteAssignmentView.as_view(),
        name='assignment-complete',
    ),
    path(
        'assignments/<int:assignment_id>/swap/',
        views.CreateSwapRequestView.as_view(),
        name='assignment-swap',
    ),
    path('history/', views.ChoreHistoryView.as_view(), name='history'),
    path('reminders/', views.ChoreRemindersView.as_view(), name='reminders'),
    path('swaps/', views.ChoreSwapListView.as_view(), name='swaps'),
    path(
        'swaps/<int:swap_id>/respond/',
        views.RespondSwapRequestView.as_view(),
        name='swap-respond',
    ),
    path('dev/switch-user/', views.DevSwitchUserView.as_view(), name='dev-switch-user'),
]
