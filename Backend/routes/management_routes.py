from flask import Blueprint, jsonify, request
from datetime import datetime, date
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from threading import RLock
import secrets
import os
import json
import urllib.parse
import urllib.request
from pathlib import Path
from uuid import uuid4
from werkzeug.utils import secure_filename

from repositories.json_repository import JSONRepository
from services.destino_service import listar_destinos, obtener_destinos
from services.reserva_service import reserva_service

management_bp = Blueprint('management', __name__)
clients = JSONRepository('clientes.json')
services = JSONRepository('servicios.json')
packages = JSONRepository('paquetes.json')
users = JSONRepository('usuarios.json', [])
payments = JSONRepository('pagos.json')
TOKENS = {}
_TOKEN_LOCK = RLock()


def err(message, code=400): return jsonify({'ok': False, 'error': message}), code
def body():
    value = request.get_json(silent=True)
    return value if isinstance(value, dict) else None

def required(data, *keys):
    return [key for key in keys if data.get(key) is None or str(data.get(key)).strip() == '']

def auth_required(admin=False):
    def deco(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            token = request.headers.get('Authorization', '').replace('Bearer ', '').strip()
            user = TOKENS.get(token)
            if not user: return err('Inicia sesión para continuar.', 401)
            if admin and user.get('rol') != 'admin': return err('Esta operación requiere permisos de administrador.', 403)
            request.current_user = user
            return fn(*args, **kwargs)
        return wrapped
    return deco

def find(rows, ident): return next((x for x in rows if x.get('id') == ident), None)
def clean_email(value): return str(value or '').strip().lower()

DESTINATION_IMAGE_EXTENSIONS = {'jpg', 'jpeg', 'png', 'webp', 'gif'}
DESTINATION_IMAGE_MAX_BYTES = 5 * 1024 * 1024
DESTINATION_UPLOAD_ROOT = Path(__file__).resolve().parents[2] / 'Frontend' / 'uploads' / 'destinos'

def _destination_text(value):
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    return str(value or '').strip()

def _destination_coordinates(data, current=None):
    current = current or {}
    has_lat = 'latitud' in data or 'lat' in data
    has_lng = 'longitud' in data or 'lng' in data
    if not has_lat and not has_lng:
        return current.get('latitud'), current.get('longitud')
    raw_lat = data.get('latitud', data.get('lat'))
    raw_lng = data.get('longitud', data.get('lng'))
    if raw_lat in (None, '') and raw_lng in (None, ''):
        return None, None
    try:
        lat, lng = float(raw_lat), float(raw_lng)
    except (TypeError, ValueError):
        raise ValueError('La latitud y longitud deben ser numéricas.')
    if not -90 <= lat <= 90 or not -180 <= lng <= 180:
        raise ValueError('La latitud debe estar entre -90 y 90 y la longitud entre -180 y 180.')
    return lat, lng

def _safe_image_url(ident, filename):
    return f'/uploads/destinos/{ident}/{filename}'

def _auto_gallery_for_destination(item, ident):
    """Try the configured image search provider once at create/edit time."""
    if isinstance(item.get('galeria'), list) and item['galeria']:
        return
    if item.get('galeria_auto_intento'):
        return
    item['galeria_auto_intento'] = True
    provider = os.environ.get('QHAPAQ_IMAGE_PROVIDER', '').strip().lower()
    api_key = os.environ.get('QHAPAQ_IMAGE_API_KEY', '').strip()
    if not provider or not api_key:
        item['galeria_auto_estado'] = 'no_configurado'
        return
    query = ' '.join(filter(None, [str(item.get('nombre', '')).strip(), str(item.get('ubicacion', '')).strip()]))
    try:
        if provider == 'pexels':
            url = 'https://api.pexels.com/v1/search?' + urllib.parse.urlencode({'query': query, 'per_page': 3, 'locale': 'es-ES'})
            req = urllib.request.Request(url, headers={'Authorization': api_key, 'User-Agent': 'QhapaqTravel/20'})
            data = json.loads(urllib.request.urlopen(req, timeout=8).read().decode('utf-8'))
            photos = data.get('photos', [])
            gallery = []
            for position, photo in enumerate(photos[:3]):
                source = (photo.get('src') or {}).get('large2x') or (photo.get('src') or {}).get('large')
                if source:
                    gallery.append({'filename': f'auto-pexels-{photo.get("id", position)}', 'url': source, 'orden': position, 'portada': position == 0, 'fuente': 'pexels'})
            item['galeria'] = gallery
            item['galeria_auto_estado'] = 'completada' if gallery else 'sin_resultados'
            return
        if provider == 'unsplash':
            url = 'https://api.unsplash.com/search/photos?' + urllib.parse.urlencode({'query': query, 'per_page': 3, 'lang': 'es'})
            req = urllib.request.Request(url, headers={'Authorization': f'Client-ID {api_key}', 'User-Agent': 'QhapaqTravel/20'})
            data = json.loads(urllib.request.urlopen(req, timeout=8).read().decode('utf-8'))
            results = data.get('results', [])
            gallery = []
            for position, photo in enumerate(results[:3]):
                source = (photo.get('urls') or {}).get('regular')
                if source:
                    gallery.append({'filename': f'auto-unsplash-{photo.get("id", position)}', 'url': source, 'orden': position, 'portada': position == 0, 'fuente': 'unsplash'})
            item['galeria'] = gallery
            item['galeria_auto_estado'] = 'completada' if gallery else 'sin_resultados'
            return
        item['galeria_auto_estado'] = 'proveedor_no_soportado'
    except Exception:
        item['galeria_auto_estado'] = 'error'

def validar_fechas_paquete(fecha_inicio, fecha_fin):
    try:
        inicio = date.fromisoformat(str(fecha_inicio))
        fin = date.fromisoformat(str(fecha_fin))
    except (TypeError, ValueError):
        return None, None, 'Las fechas del paquete deben tener formato YYYY-MM-DD.'
    if fin <= inicio:
        return None, None, 'La fecha de retorno debe ser posterior a la fecha de salida.'
    if inicio < date.today():
        return None, None, 'La fecha de salida no puede estar en el pasado.'
    return inicio, fin, None

@management_bp.get('/api/clientes')
@auth_required()
def get_clients():
    rows = clients.all()
    linked_emails = {clean_email(x.get('correo')) for x in rows if x.get('correo')}
    for user in users.all():
        email = clean_email(user.get('correo'))
        if user.get('rol') == 'cliente' and email not in linked_emails:
            rows.append({'id': user.get('id'), 'id_usuario': user.get('id'), 'nombre': user.get('nombre', ''), 'documento': '—', 'telefono': user.get('telefono', '—'), 'correo': email, 'tipo': 'regular', 'activo': bool(user.get('activo', False)), 'origen': 'usuario'})
    q = request.args.get('q','').lower()
    if q: rows = [x for x in rows if q in x.get('nombre','').lower() or q in x.get('documento','').lower() or q in x.get('correo','').lower()]
    return jsonify({'items': rows, 'total': len(rows)})

@management_bp.post('/api/clientes')
@auth_required()
def create_client():
    d=body()
    if not d: return err('Envía un objeto JSON válido.')
    missing=required(d,'nombre','documento','correo','telefono')
    if missing: return err('Completa los campos: '+', '.join(missing))
    rows=clients.all(); doc=str(d['documento']).strip()
    if any(x.get('documento')==doc for x in rows): return err('Ya existe un cliente con ese documento.',409)
    email=clean_email(d['correo'])
    if any(clean_email(u.get('correo')) == email and u.get('rol') == 'cliente' for u in users.all()): return err('Ya existe un usuario cliente con ese correo; no se crearÃ¡ un registro duplicado.',409)
    if '@' not in clean_email(d['correo']): return err('El correo no tiene un formato válido.')
    item={'id':clients.next_id('CLI'),'nombre':str(d['nombre']).strip(),'documento':doc,'telefono':str(d['telefono']).strip(),'correo':clean_email(d['correo']),'tipo':d.get('tipo','regular').lower(),'activo':True,'fecha_registro':datetime.now().isoformat(timespec='seconds')}
    if item['tipo'] not in ('regular','frecuente','vip'): return err('Tipo de cliente no válido.')
    rows.append(item); clients.save(rows); return jsonify(item),201

@management_bp.route('/api/clientes/<ident>', methods=['PUT','DELETE'])
@auth_required()
def edit_client(ident):
    rows=clients.all(); item=find(rows,ident)
    if not item: return err('Cliente no encontrado.',404)
    if request.method=='DELETE': item['activo']=False
    else:
        d=body() or {}
        for key in ('nombre','documento','telefono','correo','tipo'):
            if key in d: item[key]=clean_email(d[key]) if key=='correo' else str(d[key]).strip()
        if any(x.get('documento')==item.get('documento') and x.get('id')!=ident for x in rows): return err('El documento ya está registrado.',409)
        if any(clean_email(x.get('correo'))==clean_email(item.get('correo')) and x.get('id')!=ident for x in rows): return err('El correo ya está registrado para otro cliente.',409)
        if item.get('tipo') not in ('regular','frecuente','vip'): return err('Tipo de cliente no válido.')
        if not __import__('re').fullmatch(r'9[0-9]{8}',str(item.get('telefono',''))): return err('El celular peruano debe tener 9 dígitos y empezar por 9.')
    clients.save(rows); return jsonify(item)

@management_bp.get('/api/clientes/<ident>/reservas')
@auth_required()
def client_reservations(ident):
    client=find(clients.all(), ident)
    if client:
        user_id=client.get('id_usuario')
        email=clean_email(client.get('correo'))
    else:
        user=find(users.all(), ident)
        if not user or user.get('rol') != 'cliente': return err('Cliente no encontrado.',404)
        user_id=user.get('id'); email=clean_email(user.get('correo'))
    rows=[r for r in reserva_service.listar_reservas() if (user_id and str(r.get('id_usuario')) == str(user_id)) or (email and clean_email(r.get('correo')) == email)]
    return jsonify({'items':rows,'total':len(rows)})

@management_bp.get('/api/servicios')
def get_services():
    rows=services.all(); dest=request.args.get('destino')
    if dest: rows=[x for x in rows if x.get('id_destino')==dest]
    return jsonify({'items':rows,'total':len(rows)})

@management_bp.post('/api/servicios')
@auth_required(admin=True)
def create_service():
    d=body()
    if not d: return err('Envía un objeto JSON válido.')
    missing=required(d,'nombre','tipo','id_destino','precio','capacidad')
    if missing: return err('Completa los campos: '+', '.join(missing))
    if d['id_destino'] not in obtener_destinos(): return err('El destino asociado no existe.',404)
    try: price=float(d['precio']); capacity=int(d['capacidad'])
    except (TypeError,ValueError): return err('Precio y capacidad deben ser numéricos.')
    if price<0 or capacity<0: return err('Precio y capacidad no pueden ser negativos.')
    rows=services.all(); item={'id':services.next_id('SER'),'nombre':str(d['nombre']).strip(),'tipo':str(d['tipo']).lower(),'id_destino':d['id_destino'],'precio':round(price,2),'capacidad':capacity,'disponibles':capacity,'estado':'activo'}
    if item['tipo'] not in ('vuelo','hotel','traslado','tour','otro'): return err('Tipo de servicio no válido.')
    rows.append(item); services.save(rows); return jsonify(item),201

@management_bp.route('/api/servicios/<ident>', methods=['PUT','DELETE'])
@auth_required(admin=True)
def edit_service(ident):
    rows=services.all(); item=find(rows,ident)
    if not item: return err('Servicio no encontrado.',404)
    if request.method=='DELETE': item['estado']='inactivo'
    else:
        d=body() or {}
        for k in ('nombre','tipo','id_destino','estado'):
            if k in d: item[k]=str(d[k]).strip().lower() if k in ('tipo','estado') else str(d[k]).strip()
        for k in ('precio','capacidad','disponibles'):
            if k in d:
                try: item[k]=float(d[k]) if k=='precio' else int(d[k])
                except (ValueError,TypeError): return err(f'{k} debe ser numérico.')
        if item.get('id_destino') not in obtener_destinos(): return err('El destino asociado no existe.')
    services.save(rows); return jsonify(item)

@management_bp.get('/api/paquetes')
def get_packages():
    rows=packages.all()
    for p in rows:
        p['servicios_detalle']=[s for s in services.all() if s['id'] in p.get('servicios',[])]
        try:
            p['duracion_dias']=(date.fromisoformat(p['fecha_fin'])-date.fromisoformat(p['fecha_inicio'])).days+1
            p['vigente']=date.fromisoformat(p['fecha_fin']) >= date.today()
        except (KeyError,TypeError,ValueError):
            p['duracion_dias']=p.get('duracion_dias'); p['vigente']=False
    return jsonify({'items':rows,'total':len(rows)})

@management_bp.post('/api/paquetes')
@auth_required(admin=True)
def create_package():
    d=body()
    if not d: return err('Envía un objeto JSON válido.')
    missing=required(d,'nombre','id_destino','fecha_inicio','fecha_fin')
    if missing: return err('Completa los campos: '+', '.join(missing))
    if d['id_destino'] not in obtener_destinos(): return err('Destino no encontrado.',404)
    ids=d.get('servicios')
    if not isinstance(ids,list) or not ids: return err('Selecciona al menos un servicio.')
    rows_s=services.all(); selected=[s for s in rows_s if s['id'] in ids and s['id_destino']==d['id_destino'] and s.get('estado')=='activo']
    if len(selected)!=len(set(ids)): return err('Todos los servicios deben estar activos y pertenecer al destino elegido.')
    start,end,fecha_error=validar_fechas_paquete(d['fecha_inicio'],d['fecha_fin'])
    if fecha_error: return err(fecha_error)
    try: cap=int(d.get('capacidad',min(s['disponibles'] for s in selected)))
    except (ValueError,TypeError): return err('La capacidad del paquete debe ser numérica.')
    if cap<1: return err('La capacidad del paquete debe ser un nÃºmero positivo.')
    total=round(sum(float(s['precio']) for s in selected),2)
    rows=packages.all(); item={'id':packages.next_id('PAQ'),'nombre':str(d['nombre']).strip(),'id_destino':d['id_destino'],'servicios':list(dict.fromkeys(ids)),'fecha_inicio':start.isoformat(),'fecha_fin':end.isoformat(),'duracion_dias':(end-start).days+1,'precio_total':total,'capacidad':cap,'disponibles':cap,'estado':'activo'}
    for key in ('imagen','itinerario','servicios_no_incluidos','recomendaciones','condiciones_reserva','transporte','alojamiento','alimentacion'):
        if key in d: item[key]=str(d[key]).strip()
    rows.append(item); packages.save(rows); return jsonify(item),201

@management_bp.route('/api/paquetes/<ident>',methods=['PUT','DELETE'])
@auth_required(admin=True)
def edit_package(ident):
    rows=packages.all(); item=find(rows,ident)
    if not item: return err('Paquete no encontrado.',404)
    if request.method=='DELETE': item['estado']='inactivo'
    else:
        d=body() or {}
        if 'fecha_inicio' in d or 'fecha_fin' in d:
            start,end,fecha_error=validar_fechas_paquete(d.get('fecha_inicio',item.get('fecha_inicio')),d.get('fecha_fin',item.get('fecha_fin')))
            if fecha_error: return err(fecha_error)
            item['fecha_inicio']=start.isoformat(); item['fecha_fin']=end.isoformat(); item['duracion_dias']=(end-start).days+1
        for k in ('nombre','estado'):
            if k in d: item[k]=str(d[k]).strip()
        for key in ('imagen','itinerario','servicios_no_incluidos','recomendaciones','condiciones_reserva','transporte','alojamiento','alimentacion'):
            if key in d: item[key]=str(d[key]).strip()
        if 'servicios' in d:
            if not isinstance(d['servicios'],list) or not d['servicios']: return err('Selecciona al menos un servicio.')
            chosen=[s for s in services.all() if s['id'] in d['servicios'] and s['id_destino']==item['id_destino'] and s['estado']=='activo']
            if len(chosen)!=len(set(d['servicios'])): return err('Servicios no válidos para este destino.')
            item['servicios']=d['servicios']; item['precio_total']=round(sum(s['precio'] for s in chosen),2)
        for k in ('capacidad','disponibles'):
            if k in d: item[k]=int(d[k])
        if item.get('capacidad', 0) < 1 or item.get('disponibles', 0) < 0:
            return err('La capacidad debe ser positiva y los cupos disponibles no pueden ser negativos.')
    packages.save(rows); return jsonify(item)



@management_bp.get('/api/fechas-disponibles')
def available_dates():
    destination_id = request.args.get('destino', '').strip()
    if not destination_id:
        return jsonify({'fechas': []})
    today = date.today()
    result = []
    for package in packages.all():
        if package.get('id_destino') != destination_id or package.get('estado') != 'activo':
            continue
        if int(package.get('disponibles', 0)) <= 0:
            continue
        try:
            start = date.fromisoformat(package.get('fecha_inicio', ''))
            end = date.fromisoformat(package.get('fecha_fin', ''))
        except ValueError:
            continue
        current = max(start, today)
        while current <= end:
            result.append({'fecha': current.isoformat(), 'paquete': package.get('nombre'), 'id_paquete': package.get('id')})
            current = date.fromordinal(current.toordinal() + 1)
    unique = {x['fecha']: x for x in result}
    return jsonify({'fechas': [unique[k] for k in sorted(unique)]})

@management_bp.post('/api/auth/registro')
def register():
    d=body()
    if not d: return err('Datos inválidos.')
    missing=required(d,'nombre','correo','clave')
    if missing: return err('Completa todos los campos.')
    if len(str(d['clave']))<8: return err('La contraseña debe tener al menos 8 caracteres.')
    if not __import__('re').fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', clean_email(d['correo'])): return err('Ingresa un correo electrónico válido.')
    rows=users.all(); email=clean_email(d['correo'])
    if any(u['correo']==email for u in rows): return err('Ese correo ya tiene una cuenta.',409)
    item={'id':users.next_id('USR'),'nombre':str(d['nombre']).strip(),'correo':email,'password_hash':generate_password_hash(d['clave']),'rol':'cliente','activo':True}
    rows.append(item); users.save(rows); return jsonify({'mensaje':'Cuenta creada. Ya puedes iniciar sesión.','usuario':{k:item[k] for k in ('id','nombre','correo','rol')}}),201

@management_bp.post('/api/auth/login')
def login():
    d=body()
    if not d: return err('Datos inválidos.')
    email=clean_email(d.get('correo')); clave=str(d.get('clave',''))
    user=next((u for u in users.all() if u.get('correo')==email and u.get('activo')),None)
    # Cuenta inicial para evaluación local; se fuerza cambio de clave en README.
    if user and not user.get('password_hash') and email=='admin@qhapaqtravel.pe' and clave=='QhapaqAdmin2026!':
        user['password_hash']=generate_password_hash(clave); rows=users.all(); users.save(rows)
    if not user or not user.get('password_hash') or not check_password_hash(user['password_hash'],clave): return err('Correo o contraseña incorrectos.',401)
    token=secrets.token_urlsafe(32)
    with _TOKEN_LOCK: TOKENS[token]={k:user[k] for k in ('id','nombre','correo','rol')}
    return jsonify({'token':token,'usuario':TOKENS[token]})

@management_bp.post('/api/auth/logout')
@auth_required()
def logout():
    token=request.headers.get('Authorization','').replace('Bearer ','').strip(); TOKENS.pop(token,None)
    return jsonify({'mensaje':'Sesión cerrada.'})

@management_bp.get('/api/auth/session')
@auth_required()
def current_session():
    return jsonify({'usuario': request.current_user})

@management_bp.get('/api/usuarios')
@auth_required(admin=True)
def get_users():
    # Leer siempre el JSON persistido en disco y evitar respuestas GET cacheadas.
    rows = users.all()
    response = jsonify({
        'items': [
            {k: u.get(k) for k in ('id', 'nombre', 'correo', 'rol', 'activo')}
            for u in rows
        ],
        'total': len(rows)
    })
    response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
    response.headers['Pragma'] = 'no-cache'
    return response

@management_bp.post('/api/usuarios')
@auth_required(admin=True)
def create_user():
    d=body()
    if not d or required(d,'nombre','correo','clave','rol'): return err('Completa nombre, correo, contraseña y rol.')
    if d['rol'] not in ('admin','agente'): return err('El rol debe ser admin o agente.')
    if len(str(d['clave']))<8: return err('La contraseña debe tener al menos 8 caracteres.')
    rows=users.all(); email=clean_email(d['correo'])
    if any(u['correo']==email for u in rows): return err('El correo ya está registrado.',409)
    item={'id':users.next_id('USR'),'nombre':d['nombre'].strip(),'correo':email,'password_hash':generate_password_hash(d['clave']),'rol':d['rol'],'activo':True}; rows.append(item); users.save(rows)
    return jsonify({k:item[k] for k in ('id','nombre','correo','rol','activo')}),201

@management_bp.route('/api/usuarios/<ident>',methods=['PUT','DELETE'])
@auth_required(admin=True)
def edit_user(ident):
    rows=users.all(); item=find(rows,ident)
    if not item: return err('Usuario no encontrado.',404)
    if request.method=='DELETE':
        if item['id']==request.current_user['id']: return err('No puedes desactivar tu propia cuenta.')
        item['activo']=False
    else:
        d=body() or {}
        for k in ('nombre','rol'):
            if k in d: item[k]=str(d[k]).strip()
        if 'clave' in d and d['clave']: item['password_hash']=generate_password_hash(str(d['clave']))
    users.save(rows); return jsonify({k:item.get(k) for k in ('id','nombre','correo','rol','activo')})

@management_bp.get('/api/lista-espera')
@auth_required()
def get_waitlist():
    rows=[]
    for indice, solicitud in enumerate(reserva_service.lista_espera.obtener_todos()):
        item=dict(solicitud)
        item.setdefault('indice', indice)
        item.setdefault('paquete', item.get('destino') or 'No especificado')
        item.setdefault('fecha_registro', item.get('fecha_solicitud'))
        item.setdefault('estado', 'pendiente')
        item.setdefault('viajeros', 1)
        rows.append(item)
    return jsonify({'items':rows,'total':len(rows)})

@management_bp.post('/api/lista-espera/<int:indice>/estado')
@auth_required(admin=True)
def update_waitlist_status(indice):
    d=body() or {}
    estado=str(d.get('estado','')).strip().lower()
    if estado not in ('pendiente','atendida','cancelada'):
        return err('El estado debe ser pendiente, atendida o cancelada.')
    solicitud=reserva_service.actualizar_solicitud_lista(indice, estado)
    if not solicitud: return err('Solicitud no encontrada.',404)
    return jsonify({'solicitud':solicitud})

@management_bp.post('/api/lista-espera/<int:indice>/atender')
@auth_required(admin=True)
def promote_waitlist(indice):
    rows=reserva_service.lista_espera.obtener_todos()
    if indice<0 or indice>=len(rows): return err('Solicitud no encontrada.',404)
    if indice != 0: return err('La atención debe respetar el orden de prioridad de la cola.')
    solicitud=rows[indice]
    destino=next((d for d in obtener_destinos().values() if d['nombre']==solicitud.get('destino')),None)
    if not destino or destino.get('disponibles',0)<solicitud.get('viajeros',1): return err('Todavía no hay capacidad suficiente.')
    solicitud=reserva_service.atender_lista_espera()
    reserva=reserva_service.crear_reserva(solicitud['cliente'],solicitud['destino'],solicitud.get('viajeros',1),solicitud.get('correo'),solicitud.get('telefono'),solicitud.get('fecha_viaje'))
    destino['disponibles']-=solicitud.get('viajeros',1); from repositories.destino_repository import destino_repository; destino_repository.guardar(obtener_destinos())
    return jsonify({'solicitud':solicitud,'reserva':reserva})

@management_bp.get('/api/reportes')
@auth_required(admin=True)
def reports():
    reservas=reserva_service.listar_reservas(); dest=obtener_destinos()
    desde=request.args.get('desde'); hasta=request.args.get('hasta')
    def in_range(r):
        f=r.get('fecha_viaje')
        return (not desde or (f and f>=desde)) and (not hasta or (f and f<=hasta))
    filtered=[r for r in reservas if in_range(r)]
    by_dest={}
    for r in filtered:
        k=r.get('destino','Sin destino'); by_dest[k]=by_dest.get(k,0)+1
    return jsonify({'periodo':{'desde':desde,'hasta':hasta},'total_reservas':len(filtered),'confirmadas':sum(r.get('estado')=='confirmada' for r in filtered),'por_destino':by_dest,'destinos':len(dest),'clientes':len(clients.all()),'servicios':len(services.all()),'paquetes':len(packages.all()),'en_espera':len(reserva_service.lista_espera)})

@management_bp.get('/api/administracion/resumen')
@auth_required(admin=True)
def admin_summary():
    return jsonify({'destinos':len(obtener_destinos()),'servicios':len(services.all()),'paquetes':len(packages.all()),'clientes':len(clients.all()),'reservas':len(reserva_service.listar_reservas()),'usuarios':len(users.all()),'espera':len(reserva_service.lista_espera)})

@management_bp.get('/api/destinos')
def get_destinations_public():
    rows = listar_destinos()
    response = jsonify({'destinos': rows, 'total': len(rows)})
    response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
    return response


@management_bp.route('/api/destinos', methods=['POST'])
@auth_required(admin=True)
def create_destination():
    d=body()
    if not d: return err('Envía un objeto JSON válido.')
    if required(d,'nombre','ubicacion','categoria','descripcion'): return err('Completa nombre, ubicación, categoría y descripción.')
    dest=obtener_destinos()
    if any(x['nombre'].lower()==str(d['nombre']).strip().lower() for x in dest.values()): return err('Ya existe un destino con ese nombre.',409)
    from repositories.destino_repository import destino_repository
    ident='DST-%03d'%(max([int(k.split('-')[-1]) for k in dest]+[0])+1)
    try: cap=int(d.get('disponibles',0)); price=float(d.get('precio',0))
    except (ValueError,TypeError): return err('Precio y cupos deben ser numéricos.')
    if cap<0 or price<0: return err('Precio y cupos no pueden ser negativos.')
    try: lat, lng = _destination_coordinates(d)
    except ValueError as error: return err(str(error))
    dest[ident]={'nombre':str(d['nombre']).strip(),'ubicacion':str(d['ubicacion']).strip(),'categoria':str(d['categoria']).strip(),'descripcion':str(d['descripcion']).strip(),'precio':price,'disponibles':cap,'estado':'Disponible' if cap else 'Agotado','imagen':str(d.get('imagen','')).strip(),'pais':_destination_text(d.get('pais')),'departamento':_destination_text(d.get('departamento')),'provincia':_destination_text(d.get('provincia')),'distrito':_destination_text(d.get('distrito')),'atractivos':_destination_text(d.get('atractivos')),'experiencias':_destination_text(d.get('experiencias')),'galeria':[],'latitud':lat,'longitud':lng}
    _auto_gallery_for_destination(dest[ident], ident)
    destino_repository.guardar(dest); return jsonify({'id':ident,**dest[ident]}),201

@management_bp.route('/api/destinos/<ident>',methods=['PUT','DELETE'])
@auth_required(admin=True)
def edit_destination(ident):
    from repositories.destino_repository import destino_repository
    dest=obtener_destinos(); item=dest.get(ident)
    if not item: return err('Destino no encontrado.',404)
    if request.method=='DELETE': item['estado']='Inactivo'
    else:
        d=body() or {}
        for k in ('nombre','ubicacion','categoria','descripcion','imagen','pais','departamento','provincia','distrito','atractivos','experiencias'):
            if k in d: item[k]=str(d[k]).strip()
        for k in ('precio','disponibles'):
            if k in d:
                try: item[k]=float(d[k]) if k=='precio' else int(d[k])
                except (ValueError,TypeError): return err(f'{k} debe ser numérico.')
        if item.get('precio',0)<0 or item.get('disponibles',0)<0: return err('Precio y cupos no pueden ser negativos.')
        try: item['latitud'], item['longitud'] = _destination_coordinates(d, item)
        except ValueError as error: return err(str(error))
        if isinstance(d.get('galeria'), list):
            current = item.get('galeria') if isinstance(item.get('galeria'), list) else []
            metadata = [x for x in d['galeria'] if isinstance(x, dict) and x.get('filename')]
            known = {x.get('filename') for x in metadata}
            item['galeria'] = [x for x in current if x.get('filename') in known]
            for position, incoming in enumerate(metadata):
                found = next((x for x in item['galeria'] if x.get('filename') == incoming['filename']), None)
                if found: found.update({'orden': position, 'portada': bool(incoming.get('portada'))})
        _auto_gallery_for_destination(item, ident)
        item['estado']='Disponible' if item.get('disponibles',0)>0 else 'Agotado'
    destino_repository.guardar(dest); return jsonify({'id':ident,**item})

@management_bp.post('/api/destinos/<ident>/imagenes')
@auth_required(admin=True)
def upload_destination_images(ident):
    dest=obtener_destinos(); item=dest.get(ident)
    if not item: return err('Destino no encontrado.',404)
    files=request.files.getlist('imagenes') or request.files.getlist('files')
    if not files: return err('Selecciona al menos una imagen.')
    folder=DESTINATION_UPLOAD_ROOT / secure_filename(ident); folder.mkdir(parents=True, exist_ok=True)
    gallery=item.get('galeria') if isinstance(item.get('galeria'),list) else []
    portada=request.form.get('portada')
    for uploaded in files:
        original=secure_filename(uploaded.filename or ''); suffix=Path(original).suffix.lower().lstrip('.')
        if not original or suffix not in DESTINATION_IMAGE_EXTENSIONS: return err('Formato de imagen no permitido. Usa JPG, PNG, WEBP o GIF.')
        uploaded.stream.seek(0, os.SEEK_END); size=uploaded.stream.tell(); uploaded.stream.seek(0)
        if size>DESTINATION_IMAGE_MAX_BYTES: return err('Cada imagen debe pesar como máximo 5 MB.')
        filename=f'{uuid4().hex}.{suffix}'; uploaded.save(folder / filename)
        gallery.append({'filename':filename,'url':_safe_image_url(ident,filename),'orden':len(gallery),'portada':False})
    if gallery and not any(x.get('portada') for x in gallery): gallery[0]['portada']=True
    if portada:
        for image in gallery: image['portada']=image.get('filename')==portada
    item['galeria']=gallery
    item['galeria_auto_intento']=True
    item['galeria_auto_estado']='manual'
    from repositories.destino_repository import destino_repository
    destino_repository.guardar(dest)
    return jsonify({'id':ident,'galeria':gallery})

@management_bp.delete('/api/destinos/<ident>/imagenes/<filename>')
@auth_required(admin=True)
def delete_destination_image(ident,filename):
    dest=obtener_destinos(); item=dest.get(ident)
    if not item: return err('Destino no encontrado.',404)
    safe=secure_filename(filename); gallery=item.get('galeria') if isinstance(item.get('galeria'),list) else []
    if not any(x.get('filename')==safe for x in gallery): return err('Imagen no encontrada.',404)
    root=(DESTINATION_UPLOAD_ROOT/secure_filename(ident)).resolve(); target=(root/safe).resolve()
    if root not in target.parents: return err('Ruta de imagen no válida.',400)
    if target.exists(): target.unlink()
    item['galeria']=[x for x in gallery if x.get('filename')!=safe]
    if item['galeria'] and not any(x.get('portada') for x in item['galeria']): item['galeria'][0]['portada']=True
    from repositories.destino_repository import destino_repository
    destino_repository.guardar(dest)
    return jsonify({'id':ident,'galeria':item['galeria']})

@management_bp.post('/api/destinos/<ident>/imagenes/ia')
@auth_required(admin=True)
def generate_destination_images(ident):
    return err('La generación de imágenes con IA todavía no está configurada. Puedes continuar subiendo fotografías manualmente.',503)

@management_bp.get('/api/reservas')
@auth_required()
def get_reservations():
    rows=reserva_service.listar_reservas()
    usuario=request.current_user
    if usuario.get('rol') not in ('admin','agente'):
        rows=[r for r in rows if str(r.get('id_usuario')) == str(usuario.get('id'))]
    estado=request.args.get('estado')
    if estado: rows=[r for r in rows if r.get('estado')==estado]
    q=request.args.get('q','').lower()
    if q: rows=[r for r in rows if q in r.get('cliente','').lower() or q in r.get('destino','').lower() or q in str(r.get('id','')).lower()]
    return jsonify({'items':rows,'total':len(rows)})

@management_bp.post('/api/reservas/<int:reserva_id>/cancelar')
@auth_required()
def cancel_reservation(reserva_id):
    reserva=reserva_service.buscar_reserva(reserva_id)
    if not reserva: return err('Reserva no encontrada.',404)
    usuario=request.current_user
    if usuario.get('rol') not in ('admin','agente') and str(reserva.get('id_usuario')) != str(usuario.get('id')):
        return err('No tienes permisos para cancelar esta reserva.',403)
    if reserva.get('estado')=='cancelada': return err('La reserva ya estaba cancelada.')
    reserva['estado']='cancelada'
    reserva_service.actualizar_reserva(reserva)
    if reserva.get('id_paquete') and reserva.get('cupos_descontados'):
        packs=packages.all(); pack=find(packs,reserva['id_paquete'])
        if pack: pack['disponibles']=pack.get('disponibles',0)+int(reserva.get('viajeros',1)); packages.save(packs)
        dest=obtener_destinos(); target=dest.get(reserva.get('id_destino'))
        if target:
            target['disponibles']=target.get('disponibles',0)+int(reserva.get('viajeros',1)); target['estado']='Disponible'
            from repositories.destino_repository import destino_repository; destino_repository.guardar(dest)
    elif not reserva.get('id_paquete'):
        dest=obtener_destinos(); target=next((d for d in dest.values() if d['nombre']==reserva.get('destino')),None)
        if target:
            target['disponibles']=target.get('disponibles',0)+int(reserva.get('viajeros',1)); target['estado']='Disponible'
            from repositories.destino_repository import destino_repository; destino_repository.guardar(dest)
    return jsonify({'mensaje':'Reserva cancelada y capacidad restituida.','reserva':reserva})


@management_bp.post('/api/reservas/paquete')
@auth_required()
def reserve_package():
    d=body()
    if not d: return err('Envía datos JSON válidos.')
    missing=required(d,'id_paquete','telefono','fecha_viaje')
    if missing: return err('Completa los datos de la reserva: '+', '.join(missing))
    try: travelers=int(d.get('viajeros',1))
    except (TypeError,ValueError): return err('La cantidad de viajeros no es válida.')
    if travelers<1 or travelers>20: return err('La cantidad de viajeros debe estar entre 1 y 20.')
    rows=packages.all(); pack=find(rows,d['id_paquete'])
    if not pack or pack.get('estado')!='activo': return err('Paquete no disponible.',404)
    destino=obtener_destinos().get(pack.get('id_destino'))
    if pack.get('disponibles',0)>=travelers and destino and destino.get('disponibles',0)>=travelers:
        usuario=request.current_user
        reserva=reserva_service.crear_reserva(usuario.get('nombre',''),pack['nombre'],travelers,clean_email(usuario.get('correo')),str(d['telefono']).strip(),d['fecha_viaje'],estado='pendiente_pago')
        reserva.update({'id_usuario':usuario.get('id'),'id_paquete':pack['id'],'id_destino':pack.get('id_destino'),'paquete':pack['nombre'],'importe_total':round(float(pack['precio_total'])*travelers,2),'pago_estado':'pendiente','cupos_descontados':False})
        reserva_service.actualizar_reserva(reserva)
        return jsonify({'status':'pendiente_pago','mensaje':'Solicitud creada. Selecciona un método de pago para continuar.','reserva':reserva,'pago_configurado':True}),201
    prioridad={'vip':1,'frecuente':2,'regular':3}.get(str(d.get('tipo_cliente','regular')).lower(),3)
    usuario=request.current_user
    for existente in reserva_service.lista_espera.obtener_todos():
        if (existente.get('id_usuario') == usuario.get('id') and
                existente.get('id_paquete') == pack.get('id') and
                existente.get('fecha_viaje') == d['fecha_viaje'] and
                existente.get('estado', 'pendiente') == 'pendiente'):
            return err('Ya existe una solicitud activa para ese cliente, paquete y fecha.',409)
    solicitud=reserva_service.agregar_lista_espera(usuario.get('nombre',''),pack['nombre'],prioridad,clean_email(usuario.get('correo')),str(d['telefono']).strip(),d['fecha_viaje'],travelers)
    solicitud['id_usuario']=usuario.get('id'); solicitud['id_paquete']=pack['id']; lista_espera_repository=None
    from repositories.lista_espera_repository import lista_espera_repository as wait_repo
    wait_repo.guardar(reserva_service.lista_espera.obtener_todos())
    return jsonify({'status':'espera','mensaje':'No hay capacidad suficiente. Se añadió a la lista de espera.','solicitud':solicitud}),200
