Sistema de autenticación — módulo autocontenido en auth/. Se integra al proyecto agregando solo 6 líneas en app/main.py sin modificar la lógica existente. Usa FastAPI + SQLAlchemy asíncrono + JWT + bcrypt. Base de datos independiente (sn_usuarios.db) para no interferir con los datos del sitio.
Y listar los endpoints:
Endpoint	                Método	        Descripción
/auth/registro	            POST	        Crear cuenta (nombre, email, password, whatsapp, ubicación)
/auth/login	                POST	        Iniciar sesión, devuelve JWT
/auth/verificar/{token}	    GET	            Verificar email desde el correo
/auth/logout	            POST	        Cerrar sesión
/auth/perfil	            GET	            Datos del usuario autenticado
/auth/usuarios/{id}/baja	POST	        Dar de baja (baja lógica con fecha_baja)
/login	                    GET	            Página de inicio de sesión
/registro	                GET	            Página de registro