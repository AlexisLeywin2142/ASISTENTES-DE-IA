import os, django, json, sys
from datetime import date
os.environ.setdefault('DJANGO_SETTINGS_MODULE','venin_web_new1.settings')
sys.path.insert(0, os.getcwd())
django.setup()
from django.conf import settings
if 'testserver' not in settings.ALLOWED_HOSTS: settings.ALLOWED_HOSTS += ['testserver','localhost','127.0.0.1']
from django.contrib.auth import get_user_model
from django.test import Client
from django.test.utils import setup_test_environment
setup_test_environment()
User=get_user_model()
u=User.objects.filter(is_active=True).order_by('-is_superuser','id').first()
c=Client(); c.force_login(u)

def post(msg):
    r=c.post('/api/asistente/consultar/', {'pregunta':msg}, content_type='application/json')
    assert r.status_code==200, r.status_code
    return r.json()

fails=[]

# Issue 3: titulo no debe quedar truncado en "por"
d = post('como nos fue en septiembre')
titulo = d.get('titulo') or ''
if titulo.endswith(' por') or titulo.endswith(' por '):
    fails.append(('ISSUE3', 'titulo truncado', titulo))
elif titulo != 'Ventas de septiembre 2026':
    # aceptar variantes razonables pero no truncadas
    if 'septiembre' not in titulo.lower():
        fails.append(('ISSUE3', 'titulo inesperado', titulo))
else:
    print('OK ISSUE3 titulo=', titulo)

# Issue 1: comparacion mes en curso opcion B -> pregunta por solo dias comparados
r1 = post('como nos fue este mes')
r2 = post('y comparado con diciembre del año pasado')
resp = (r2.get('respuesta') or r2.get('texto') or '')
if 'solo los d' not in resp.lower() or 'comparad' not in resp.lower():
    fails.append(('ISSUE1', 'no ofrece solo dias comparados', resp[-200:]))
else:
    # debe ser UNA pregunta final orientada a eso
    print('OK ISSUE1 pregunta solo dias presente')
    print('  tail=', repr(resp[-140:]))

# Issue 2: responder "solo los días comparados" => opcion A (solo_dias True, sin nota, fin alineado)
r3 = post('solo los días comparados')
solo = r3.get('solo_dias')
fin_a = str(r3.get('fin_a') or '')
fin_b = str(r3.get('fin_b') or '')
resp3 = (r3.get('respuesta') or r3.get('texto') or '')
hoy = date.today()
corte = hoy.strftime('%Y-%m-%d')
ok2 = True
if not solo:
    fails.append(('ISSUE2', 'solo_dias no True', solo)); ok2=False
if fin_a != corte or fin_b != corte:
    fails.append(('ISSUE2', f'fin no alineado a hoy {corte}', (fin_a,fin_b))); ok2=False
if 'días del mes en curso' in resp3.lower() or 'dias del mes en curso' in resp3.lower():
    fails.append(('ISSUE2', 'sigue mostrando nota mes en curso', resp3[:200])); ok2=False
if 'hoy (' in resp3.lower():
    fails.append(('ISSUE2', 'muestra linea Hoy', resp3[:200])); ok2=False
if ok2:
    print('OK ISSUE2 solo_dias=', solo, 'fin_a=', fin_a, 'fin_b=', fin_b)

# Issue 2b: tambien con "si" después de option B
r1b = post('como nos fue este mes')
r2b = post('y comparado con diciembre del año pasado')
r3b = post('si')
solo_b = r3b.get('solo_dias')
fin_ab = str(r3b.get('fin_a') or '')
fin_bb = str(r3b.get('fin_b') or '')
if not solo_b or fin_ab != corte or fin_bb != corte:
    fails.append(('ISSUE2B', 'si no activa solo_dias', {'solo_dias':solo_b,'fin_a':fin_ab,'fin_b':fin_bb}))
else:
    print('OK ISSUE2B si => solo_dias=', solo_b)

# Issue 4: compara 2025 con 2026 - backend da granularidad año y fin_b al dia de hoy
r4 = post('compara las ventas de 2025 con 2026')
gran = r4.get('granularidad')
fin_b4 = str(r4.get('fin_b') or '')
fin_a4 = str(r4.get('fin_a') or '')
if gran != 'año' and gran != 'anio':
    fails.append(('ISSUE4', 'granularidad no anual', gran))
elif fin_b4 != corte or fin_a4 != corte.replace(str(hoy.year), str(hoy.year-1)):
    fails.append(('ISSUE4', 'fin no es corte actual', (fin_a4, fin_b4, corte)))
else:
    print('OK ISSUE4 granularidad=', gran, 'fin_a=', fin_a4, 'fin_b=', fin_b4)

print('FAILS=', fails)
sys.exit(1 if fails else 0)
