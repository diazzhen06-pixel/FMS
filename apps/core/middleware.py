import time

from django.conf import settings
from django.contrib.auth import logout
from django.shortcuts import redirect
from django.urls import reverse


class SecureSessionMiddleware:
    """Enforce idle expiry and prevent protected pages being restored from cache."""

    def __init__(self, get_response):
        self.get_response = get_response
        self.timeout = getattr(settings, 'SESSION_IDLE_TIMEOUT', 1800)

    def __call__(self, request):
        login_path = reverse('core:login')
        now = int(time.time())
        if request.user.is_authenticated:
            last_activity = request.session.get('last_activity')
            if last_activity and now - last_activity > self.timeout:
                logout(request)
                response = redirect(f'{login_path}?expired=1')
                self._secure(response)
                return response
            request.session['last_activity'] = now

        response = self.get_response(request)
        if request.user.is_authenticated or request.path == login_path:
            self._secure(response)
        return response

    @staticmethod
    def _secure(response):
        response['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0, private'
        response['Pragma'] = 'no-cache'
        response['Expires'] = '0'
