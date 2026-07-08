from functools import wraps

def skip_ngrok_warning(view_func):
    @wraps(view_func)
    def wrapped_view(request, *args, **kwargs):
        response = view_func(request, *args, **kwargs)
        response['ngrok-skip-browser-warning'] = 'true'
        return response
    return wrapped_view
