import hashlib
from django.contrib.auth import authenticate
from django.core.cache import cache
from rest_framework import generics, status
from rest_framework.exceptions import AuthenticationFailed, Throttled
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView

from common.tenancy import ShopScopedQuerysetMixin
from .models import User
from .serializers import LoginSerializer, UserSerializer


class LoginIPThrottle(AnonRateThrottle):
    scope = "login_ip"


class RefreshIPThrottle(AnonRateThrottle):
    scope = "token_refresh"


LOCKOUT_SECONDS = 300
MAX_FAILURES = 5


def _failure_key(email):
    return "auth:fail:" + hashlib.sha256(email.encode()).hexdigest()


class LoginView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [LoginIPThrottle]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]
        key = _failure_key(email)
        if cache.get(key, 0) >= MAX_FAILURES:
            raise Throttled(wait=LOCKOUT_SECONDS)
        user = authenticate(request, email=email, password=serializer.validated_data["password"])
        if not user or not user.is_active:
            # add/incr maintains the original timeout on the local cache.
            if not cache.add(key, 1, LOCKOUT_SECONDS):
                try:
                    cache.incr(key)
                except ValueError:
                    cache.add(key, 1, LOCKOUT_SECONDS)
            raise AuthenticationFailed("Invalid email or password.")
        cache.delete(key)
        refresh = RefreshToken.for_user(user)
        return Response({
            "access": str(refresh.access_token),
            "refresh": str(refresh),
            "user": UserSerializer(user).data,
        })


class RefreshView(TokenRefreshView):
    throttle_classes = [RefreshIPThrottle]


class MeView(ShopScopedQuerysetMixin, generics.RetrieveAPIView):
    queryset = User.objects.select_related("shop")
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.get_queryset().get(pk=self.request.user.pk)


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        raw = request.data.get("refresh")
        if not isinstance(raw, str) or not raw or len(raw) > 8192:
            return Response({"detail": "Invalid refresh token."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            refresh = RefreshToken(raw)
            # An authenticated Shop A user must never revoke Shop B's session.
            if str(refresh.get("user_id")) != str(request.user.pk):
                return Response(status=status.HTTP_403_FORBIDDEN)
            refresh.blacklist()
        except TokenError:
            return Response({"detail": "Invalid refresh token."}, status=status.HTTP_400_BAD_REQUEST)
        return Response(status=status.HTTP_204_NO_CONTENT)
