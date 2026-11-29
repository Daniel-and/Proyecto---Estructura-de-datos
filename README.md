# Qhapaq Travel

Sistema académico de gestión de destinos y reservas turísticas. Se conserva la interfaz original: paleta verde oscuro, detalles dorados, tipografías, fotografías y distribución visual. Se amplió la gestión interna sin reemplazar el modelo visual existente.

## Requisitos
- Python 3.10 o superior.
- Navegador actualizado.

## Instalación y ejecución

1. Abre una terminal en la carpeta `Backend`.
2. Instala las dependencias:

   ```bash
   python -m pip install -r requirements.txt
   ```

3. Inicia el servidor:

   ```bash
   python app.py
   ```

4. Abre `Frontend/index.html` en el navegador. Si frontend y backend están en equipos o túneles distintos, define antes de cargar la página:

   ```js
   window.QHAPAQ_API_URL = "https://URL-PUBLICA-DEL-BACKEND";
   ```

   La dirección local predeterminada es `http://127.0.0.1:5000`.

## Acceso inicial de administrador
- Correo: `admin@qhapaqtravel.pe`
- Contraseña inicial: `QhapaqAdmin2026!`

Cambia la contraseña después de la primera entrada. El primer inicio convierte la clave inicial en un hash seguro almacenado en `Data/usuarios.json`. No publiques estas credenciales en un despliegue real.

## Módulos y operaciones
- **Acceso:** registro de cuenta, inicio y cierre de sesión, contraseñas con hash y roles `admin`, `agente` y `cliente`.
- **Clientes:** alta, búsqueda, edición lógica, desactivación y validación de documento duplicado.
- **Destinos:** alta, edición y desactivación; conserva los registros y las imágenes existentes.
- **Servicios:** alta, edición y desactivación de vuelos, hoteles, traslados y tours asociados a un destino.
- **Paquetes:** combinación de servicios activos del mismo destino, fechas, precio calculado y capacidad.
- **Reservas:** consulta, búsqueda, confirmación mediante el flujo público y cancelación con restitución de cupos.
- **Lista de espera:** prioridad VIP y orden de llegada como criterio de desempate; permite consultar y atender solicitudes cuando exista capacidad.
- **Reportes:** resumen de reservas por destino y periodo.
- **Usuarios:** alta, edición, desactivación y control de roles para administración.

## Endpoints principales

| Recurso | Operaciones |
|---|---|
| `/api/auth/registro`, `/api/auth/login`, `/api/auth/logout` | Registro y autenticación |
| `/api/clientes` | GET, POST; `/api/clientes/{id}` PUT, DELETE |
| `/api/destinos` | GET por dashboard, POST; `/api/destinos/{id}` PUT, DELETE |
| `/api/servicios` | GET, POST; `/api/servicios/{id}` PUT, DELETE |
| `/api/paquetes` | GET, POST; `/api/paquetes/{id}` PUT, DELETE |
| `/api/reservas` | GET, POST; `/api/reservas/paquete` POST; `/api/reservas/{id}/cancelar` POST |
| `/api/lista-espera` | GET; `/api/lista-espera/{indice}/atender` POST |
| `/api/usuarios` | GET, POST; `/api/usuarios/{id}` PUT, DELETE |
| `/api/reportes` | GET con filtros opcionales `desde` y `hasta` |
| `/api/dashboard`, `/api/health` | Indicadores y estado del servidor |

Las rutas protegidas requieren `Authorization: Bearer <token>`. Las operaciones de catálogo y administración requieren rol administrador.

## Estructuras de datos del curso
- `data_structures/linked_list.py`: lista enlazada para mantener y recorrer las reservas.
- `data_structures/priority_queue.py`: cola de prioridad (heap) para ordenar la lista de espera. Prioridad numérica menor se atiende primero; VIP usa prioridad 1 y regular prioridad 2. El contador interno conserva FIFO cuando la prioridad coincide.

## Persistencia y alcance
La persistencia de esta versión se realiza mediante archivos JSON dentro de `Data/`. No se presenta como una base de datos SQL. Los repositorios guardan los cambios en disco y las contraseñas se almacenan mediante hash. El token de sesión se mantiene en memoria del servidor; al reiniciar Flask, los usuarios deben iniciar sesión nuevamente.

Los pagos que aparecen en la interfaz son simulados: no se procesa dinero ni se conecta con una pasarela real. La aplicación es una entrega académica y debe desplegarse detrás de HTTPS, con credenciales propias, copias de seguridad y configuración de seguridad adicional antes de utilizarse en producción.


## Navegación por vistas y actores del negocio

La interfaz ahora trabaja como un sitio con apartados independientes: Inicio, destinos, información institucional, beneficios, promociones, reservas, mis reservas, cuenta, pago, actores del negocio y contacto. El menú lateral y los enlaces superiores cambian de vista sin mostrar todos los módulos juntos.

### Actores contemplados
- Visitante: consulta destinos e información pública.
- Cliente: crea una cuenta e inicia sesión para consultar su experiencia y reservas.
- Agente de ventas: actor interno que apoya la atención y las operaciones.
- Administrador: administra los catálogos y la operación interna.

El acceso posterior al inicio de sesión depende del `rol` devuelto por el backend (`cliente`, `agente` o `admin`), no de comparar el correo con una dirección escrita en el frontend. Para asignar un correo a un actor interno, el administrador debe crear la cuenta con el rol correspondiente desde la administración.

### Ubicación GPS de destinos
Cada tarjeta de destino incorpora un acceso a Google Maps que realiza una búsqueda usando el nombre y la información textual del destino. Es una ubicación orientativa; para coordenadas GPS exactas, cada registro debe incluir latitud y longitud verificadas.

### Contacto
El formulario de contacto de esta versión guarda las consultas en el almacenamiento local del navegador para la demostración. No envía correos ni crea un ticket remoto.

### Nota de evaluación
La navegación por vistas y los accesos a mapas son mejoras de interfaz. Las consultas de contacto y el pago siguen siendo demostrativos. No presentar esos dos procesos como integraciones reales externas.


## Ajustes de la versión 4

- Se retiraron los símbolos decorativos del menú lateral y se dejó una navegación textual más sobria.
- La portada principal se mantiene en Inicio; los apartados internos conservan sus propios títulos y contenido.
- Para registrar reservas se exige una sesión válida. El backend valida el token y asocia la reserva al usuario autenticado.
- El correo de registro se normaliza y se valida contra los usuarios existentes; un correo repetido devuelve HTTP 409.
- El teléfono de contacto de reserva valida nueve dígitos y exige que el celular peruano empiece por 9.
- La fecha de reserva se elige desde las fechas que provienen de paquetes activos del destino. Si no aparecen fechas, el administrador debe publicar primero un paquete con fechas y cupos.
- La reserva valida que el paquete corresponda al destino y que la fecha pertenezca al rango del paquete; al confirmar, descuenta capacidad del paquete y del destino.
- La cuenta administrativa inicial es `admin@qhapaqtravel.pe` con contraseña `QhapaqAdmin2026!`. El primer acceso inicializa el hash de contraseña en el archivo de usuarios. Cambiarla antes de cualquier despliegue real.

### Actores y acceso
- Visitante: consulta la información pública.
- Cliente: crea cuenta, inicia sesión y solicita reservas.
- Agente de ventas: usuario interno que registra y atiende operaciones según sus permisos.
- Administrador: gestiona usuarios, destinos, servicios, paquetes y reportes.

### Nota sobre fechas
El calendario libre fue sustituido por una lista de fechas calculada a partir de los paquetes activos. No se inventan fechas: si no hay paquetes publicados o sus rangos ya vencieron, la lista queda vacía y el sistema informa que se requiere configurar disponibilidad desde Administración.

### Alcance académico y demostrativo
El pago sigue siendo una simulación, no procesa cobros reales. El formulario de contacto conserva el registro local del navegador si no se configura un servicio de correo. Antes de producción se requiere persistencia robusta, gestión de sesiones persistentes y despliegue seguro.


## Actualización de módulos administrativos

Se añadieron vistas de administración para clientes, reservas, lista de espera, reportes y usuarios, conservando la identidad visual de la versión anterior. Las acciones usan los endpoints autenticados del backend. La cola de prioridad usa VIP=1, frecuente=2 y regular=3; en empates mantiene FIFO. La lista enlazada incorpora referencia a cola para inserción O(1).

## Alcance técnico pendiente de validar

Este incremento conserva el almacenamiento JSON del prototipo. Por tanto, no debe presentarse como una base de datos relacional con claves foráneas: el RNF-06 del informe requiere migrar los repositorios a SQLite/MySQL y ejecutar pruebas de integridad. La disponibilidad mensual del 99 %, el rendimiento con 5,000 registros y la compatibilidad entre navegadores requieren pruebas en el entorno de despliegue. El pago mostrado en la interfaz es una simulación, no procesa cobros reales.

Para copias diarias, configurar una tarea programada del sistema operativo que ejecute `python Backend/backup.py` desde la carpeta del proyecto.


## Acceso por roles (v15)
- `admin`: accede al panel privado de administración.
- `agente`: accede al panel privado de ventas, con Clientes, Reservas y Lista de espera.
- `cliente`: accede al portal de viajes y a sus reservas.
- El menú público y las secciones de cliente quedan fuera de la navegación del personal autenticado.
- Los módulos administrativos de destinos, servicios, paquetes, usuarios y reportes permanecen reservados al administrador. Las rutas protegidas del backend siguen validando el rol.


## Fichas dinámicas de destinos

Desde el catálogo, el botón **Explorar este lugar** abre `Frontend/destino.html` en una pestaña nueva. La ficha muestra portada, descripción, galería, experiencias, servicios, mapa GPS y formulario de solicitud de reserva. El contenido de presentación se encuentra en `Frontend/destinos-detalle.json`. La reserva utiliza `POST /api/reservas` y requiere que el backend Flask esté activo. Los precios son referenciales y la página no procesa pagos.

Los actores del negocio descritos en la página pública son visitante, cliente, agente de ventas y administrador, con responsabilidades diferenciadas.


## Acceso de administrador para demostración

- Correo: `admin@qhapaqtravel.pe`
- Contraseña inicial: `QhapaqAdmin2026!`

El inicio de sesión se valida mediante `POST /api/auth/login`; por eso el backend Flask debe estar iniciado y el frontend debe apuntar a la URL correcta de la API. En el primer inicio de sesión, el backend guarda el hash de la contraseña inicial en `Data/usuarios.json`. Esta cuenta es únicamente para demostración académica.


## Ejecución integrada en Google Colab (sin Cloudflare)

La versión Colab utiliza un servidor puente en el puerto 8005: sirve los archivos del Frontend y reenvía las rutas `/api/*` al backend Flask local del puerto 5000. El navegador usa rutas del mismo origen, por lo que no necesita enlaces públicos de Cloudflare. En el panel del personal se puede volver al menú público con el botón `Menú principal`. Los usuarios se guardan en `Data/usuarios.json`.


## Corrección Colab v20 (puerto 5000)

Esta versión libera el puerto 5000 antes de iniciar Flask para evitar que un proceso anterior quede atendiendo las solicitudes del servidor puente. Al iniciar, imprime las rutas API registradas. Para verificar desde el navegador/puente, consulta `/api/diagnostico/rutas`: deben aparecer `/api/usuarios`, `/api/dashboard` y `/api/administracion/resumen`, y `faltantes` debe estar vacío. En Colab, vuelve a subir y extraer este ZIP antes de ejecutar la celda que inicia Flask; después reinicia el servidor puente si sigue activo.
