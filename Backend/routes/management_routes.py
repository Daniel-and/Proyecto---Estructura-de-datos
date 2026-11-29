from flask import Blueprint, jsonify, request
from datetime import datetime, date
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from threading import RLock
import secrets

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

@management_bp.get('/api/clientes')
@auth_required()
def get_clients():
    rows = clients.all(); q = request.args.get('q','').lower()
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
    try:
        start=date.fromisoformat(d['fecha_inicio']); end=date.fromisoformat(d['fecha_fin']); cap=int(d.get('capacidad',min(s['disponibles'] for s in selected)))
    except (ValueError,TypeError): return err('Revisa las fechas y la capacidad del paquete.')
    if end<start or cap<0: return err('El rango de fechas o la capacidad no son válidos.')
    total=round(sum(float(s['precio']) for s in selected),2)
    rows=packages.all(); item={'id':packages.next_id('PAQ'),'nombre':str(d['nombre']).strip(),'id_destino':d['id_destino'],'servicios':list(dict.fromkeys(ids)),'fecha_inicio':start.isoformat(),'fecha_fin':end.isoformat(),'precio_total':total,'capacidad':cap,'disponibles':cap,'estado':'activo'}
    rows.append(item); packages.save(rows); return jsonify(item),201

@management_bp.route('/api/paquetes/<ident>',methods=['PUT','DELETE'])
@auth_required(admin=True)
def edit_package(ident):
    rows=packages.all(); item=find(rows,ident)
    if not item: return err('Paquete no encontrado.',404)
    if request.method=='DELETE': item['estado']='inactivo'
    else:
        d=body() or {}
        for k in ('nombre','fecha_inicio','fecha_fin','estado'):
            if k in d: item[k]=str(d[k]).strip()
        if 'servicios' in d:
            if not isinstance(d['servicios'],list) or not d['servicios']: return err('Selecciona al menos un servicio.')
            chosen=[s for s in services.all() if s['id'] in d['servicios'] and s['id_destino']==item['id_destino'] and s['estado']=='activo']
            if len(chosen)!=len(set(d['servicios'])): return err('Servicios no válidos para este destino.')
            item['servicios']=d['servicios']; item['precio_total']=round(sum(s['precio'] for s in chosen),2)
        for k in ('capacidad','disponibles'):
            if k in d: item[k]=int(d[k])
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
    rows=reserva_service.lista_espera.obtener_todos()
    return jsonify({'items':rows,'total':len(rows)})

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
    dest[ident]={'nombre':str(d['nombre']).strip(),'ubicacion':str(d['ubicacion']).strip(),'categoria':str(d['categoria']).strip(),'descripcion':str(d['descripcion']).strip(),'precio':price,'disponibles':cap,'estado':'Disponible' if cap else 'Agotado','imagen':str(d.get('imagen','')).strip()}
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
        for k in ('nombre','ubicacion','categoria','descripcion','imagen'):
            if k in d: item[k]=str(d[k]).strip()
        for k in ('precio','disponibles'):
            if k in d:
                try: item[k]=float(d[k]) if k=='precio' else int(d[k])
                except (ValueError,TypeError): return err(f'{k} debe ser numérico.')
        if item.get('precio',0)<0 or item.get('disponibles',0)<0: return err('Precio y cupos no pueden ser negativos.')
        item['estado']='Disponible' if item.get('disponibles',0)>0 else 'Agotado'
    destino_repository.guardar(dest); return jsonify({'id':ident,**item})

@management_bp.get('/api/reservas')
@auth_required()
def get_reservations():
    rows=reserva_service.listar_reservas()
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
    if reserva.get('estado')=='cancelada': return err('La reserva ya estaba cancelada.')
    reserva['estado']='cancelada'
    reserva_service.actualizar_reserva(reserva)
    if reserva.get('id_paquete'):
        packs=packages.all(); pack=find(packs,reserva['id_paquete'])
        if pack: pack['disponibles']=pack.get('disponibles',0)+int(reserva.get('viajeros',1)); packages.save(packs)
    else:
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
    missing=required(d,'id_paquete','cliente','correo','telefono','fecha_viaje')
    if missing: return err('Completa los datos de la reserva: '+', '.join(missing))
    try: travelers=int(d.get('viajeros',1))
    except (TypeError,ValueError): return err('La cantidad de viajeros no es válida.')
    if travelers<1 or travelers>20: return err('La cantidad de viajeros debe estar entre 1 y 20.')
    rows=packages.all(); pack=find(rows,d['id_paquete'])
    if not pack or pack.get('estado')!='activo': return err('Paquete no disponible.',404)
    if pack.get('disponibles',0)>=travelers:
        reserva=reserva_service.crear_reserva(str(d['cliente']).strip(),pack['nombre'],travelers,clean_email(d['correo']),str(d['telefono']).strip(),d['fecha_viaje'])
        reserva['id_paquete']=pack['id']; reserva['importe_total']=round(pack['precio_total']*travelers,2)
        reserva_service.actualizar_reserva(reserva); pack['disponibles']-=travelers; packages.save(rows)
        return jsonify({'status':'confirmada','mensaje':'Reserva de paquete confirmada.','reserva':reserva}),201
    prioridad={'vip':1,'frecuente':2,'regular':3}.get(str(d.get('tipo_cliente','regular')).lower(),3)
    solicitud=reserva_service.agregar_lista_espera(str(d['cliente']).strip(),pack['nombre'],prioridad,clean_email(d['correo']),str(d['telefono']).strip(),d['fecha_viaje'],travelers)
    solicitud['id_paquete']=pack['id']; lista_espera_repository=None
    from repositories.lista_espera_repository import lista_espera_repository as wait_repo
    wait_repo.guardar(reserva_service.lista_espera.obtener_todos())
    return jsonify({'status':'espera','mensaje':'No hay capacidad suficiente. Se añadió a la lista de espera.','solicitud':solicitud}),200
