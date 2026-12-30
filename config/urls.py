from django.contrib.auth.views import LogoutView
from django.urls import include, path
from rest_framework.routers import SimpleRouter

from apps.analytics.views import statistics
from apps.accounts.views import WorkspaceLoginView, health, offline, service_worker, workspace
from apps.accounts.views import account_list, account_status, account_password, change_own_password
from apps.clients.views import ClientViewSet
from apps.lessons.views import LessonViewSet
from apps.payments.views import PaymentViewSet, settle
from apps.notifications.views import preferences, subscription

router = SimpleRouter()
router.register("clients", ClientViewSet)
router.register("lessons", LessonViewSet)
router.register("payments", PaymentViewSet)

urlpatterns = [
    path("", workspace, name="workspace"),
    path("login/", WorkspaceLoginView.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("impostazioni/password/", change_own_password, name="change_own_password"),
    path("impostazioni/account/", account_list, name="account_list"),
    path("impostazioni/account/<int:pk>/stato/", account_status, name="account_status"),
    path("impostazioni/account/<int:pk>/password/", account_password, name="account_password"),
    path("health/", health),
    path("sw.js", service_worker),
    path("offline/", offline),
    path("api/statistics/", statistics),
    path("api/notification-preferences/", preferences),
    path("api/push-subscription/", subscription),
    path("api/lessons/<uuid:lesson_id>/settle/", settle),
    path("api/", include(router.urls)),
]


