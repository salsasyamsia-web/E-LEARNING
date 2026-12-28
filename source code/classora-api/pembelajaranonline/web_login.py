"""Login lewat browser (tombol Log in di /api/), memakai tabel users."""
from django.db.models import Q
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from rest_framework.authentication import SessionAuthentication

from .models import Users


class SesiUsers(SessionAuthentication):
    def authenticate(self, request):
        sesi = request._request.session
        user = Users.objects.filter(pk=sesi.get('uid')).first()
        if not user or sesi.get('ver') != user.password[-16:]:
            return None
        self.enforce_csrf(request)
        return (user, None)


def masuk(request):
    pesan = ''
    if request.method == 'POST':
        ident = request.POST.get('username', '').strip()
        user = Users.objects.filter(Q(username=ident) | Q(email=ident)).first()
        if user and user.check_password(request.POST.get('password', '')):
            request.session.cycle_key()
            request.session['uid'] = user.pk
            request.session['ver'] = user.password[-16:]
            tujuan = request.GET.get('next', '')
            aman = url_has_allowed_host_and_scheme(tujuan, {request.get_host()}, request.is_secure())
            return redirect(tujuan if aman else '/api/')
        pesan = 'Username atau password salah.'
    return render(request, 'masuk.html', {'pesan': pesan})


@require_POST
def keluar(request):
    request.session.flush()
    return redirect('/api/')
