from threading import local

_db_name = local()

def get_db_name():
    return getattr(_db_name, 'value', 'default')

class SubdomainMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        origin = request.META.get('HTTP_ORIGIN') or request.META.get('HTTP_REFERER', '')
        
        if origin:
            # Intenta extraer el subdominio
            try:
                host = origin.split('//')[-1].split('/')[0].split(':')[0] # Extrae el host limpio
                if host == 'lorena':
                    _db_name.value = 'lorena'
                else:
                    _db_name.value = 'default'
            except Exception:
                _db_name.value = 'default'
        else:
            _db_name.value = 'default'
            
        response = self.get_response(request)
        return response