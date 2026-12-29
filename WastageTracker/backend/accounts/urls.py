from django.urls import path
from .views import LoginView, LogoutView, MeView, RefreshView
from .onboarding import SignupView, VerifyEmailView, ResendEmailView

from .account_actions import ForgotPassword, ResetPassword, ChangePassword, CloseAccount
from .legal import LegalView

urlpatterns = [
    path("legal/", LegalView.as_view()),
    path("forgot-password/", ForgotPassword.as_view()),
    path("reset-password/", ResetPassword.as_view()),
    path("change-password/", ChangePassword.as_view()),
    path("close-account/", CloseAccount.as_view()),
    path("signup/", SignupView.as_view()),
    path("verify-email/", VerifyEmailView.as_view()),
    path("resend-verification/", ResendEmailView.as_view()),
    path("login/", LoginView.as_view(), name="login"),
    path("refresh/", RefreshView.as_view(), name="refresh"),
    path("me/", MeView.as_view(), name="me"),
    path("logout/", LogoutView.as_view(), name="logout"),
]
