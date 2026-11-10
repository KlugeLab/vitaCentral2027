def nav_context(request):
    return {'central_username': request.session.get('central_username', ''),
            'central_logged_in': bool(request.session.get('central_sessionid'))}
