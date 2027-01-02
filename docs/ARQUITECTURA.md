# Arquitectura (hasta el Sprint 5, HU-86)

Equivalencia de numeración: Sprint 0 del backlog = Sprint 1 de Jira; Sprints 1 y 2 del backlog = Sprint 2 de Jira.

P.A.D.G.M.C es un monolito modular en un solo repositorio. Un proceso FastAPI atiende la API, React muestra las vistas y PostgreSQL 16 con PostGIS guarda los datos. No hay un bus de eventos ni un worker en este sprint: la visión los deja para cuando existan importaciones largas. La predicción queda fuera del MVP.

HU-84 añade un Oracle Free opcional (`COAC_CORE`) para laboratorio. No sustituye a PostGIS. El perfil Compose `oracle` crea 7 tablas y 4 vistas de solo lectura. El script `herramientas/cargar_dataset_coac.py` anonimiza captaciones o genera un padrón sintético, y puede cargar Oracle con `oracledb` en modo thin. HU-85 lee esas vistas con `COAC_LECTURA` y las sincroniza hacia PostGIS de forma idempotente. HU-86 calcula en `/mapa` las capas de Mora (PAR 30) y Accesibilidad a crédito sobre ese corte. HU-88 muestra en el Dashboard los KPI prioritarios de Negocios y de visitas de campo con los mismos filtros del mapa. El detalle está en [`oracle-coac-core.md`](oracle-coac-core.md).

El sistema de referencia propuesto es WGS 84, EPSG:4326 (RNF-30, pendiente de confirmar con la fuente real). En geometría el orden es longitud, latitud (`ST_MakePoint(longitud, latitud)`). En los formularios futuros el orden será latitud, longitud.

## Módulos y contratos

Cada módulo habla con los demás por funciones Python y por las rutas HTTP de abajo. No se importan las rutas de otro módulo para saltarse la autorización.

| Módulo | Contrato público de este sprint | Estado |
| --- | --- | --- |
| `auth` | `POST /api/auth/iniciar-sesion`, `POST /api/auth/cerrar-sesion`, `GET /api/auth/yo` | Entregado |
| `usuarios` | Alta, consulta, edición de nombre, correo y contraseña, desactivación | Entregado |
| `autorizacion` | Catálogo de roles y permisos; cambio de rol; permisos por rol; crear, editar y eliminar roles; ajuste de permisos por cuenta | Entregado. `PATCH /api/roles/{codigo}` (commit `74cdd83`) cambia nombre y descripción |
| `auditoria` | Consulta. No hay edición ni borrado | Entregado. El sprint 2 suma eventos de importación |
| `admin` | Parámetros de negocio y perfil de hash de solo lectura | Entregado |
| `mapas` | Agregado sin posiciones de personas, resumen con índice y `GET /api/mapas/calor` | El calor es una grilla, no un socio |
| `cobertura` | `GET /api/cobertura/provincias`, `PATCH /api/cobertura/provincias/{codigo}` | Límites ADM1 y provincias con agencia |
| `ubicaciones` | Conteo de lo aceptado, `POST /api/ubicaciones` con la validación de HU-05, listado `GET /api/ubicaciones/registros` y detalle `GET /api/ubicaciones/{id}/detalle` | El detalle exige `mapas.detalle` |
| `socios` | `GET /api/socios/catalogo`, `GET /api/socios/provincia`, `GET /api/socios/recientes`, `POST /api/socios` y `DELETE /api/socios/{id}` | Ficha de potencial socio (HU-83). Alta, recientes y baja exigen `registros.crear` |
| `avisos` | `GET /api/avisos` | Avisos de lotes completados, finalizados con errores o cancelados (HU-17). El estado leído se guarda en el navegador |
| `dashboard` | `GET /api/dashboard/resumen`, `GET /api/dashboard/indicadores` y `GET /api/dashboard/mapa` | Indicadores del inicio. Mora y acceso usan el corte COAC (HU-86). HU-88 agrega PAR 30, captaciones, cartera, mujeres y visitas |
| `importaciones` | Carga, mapeo, publicación, cancelación, retiro e historial | Entregado con contrato propuesto |
| `sincronizacion` | `GET/POST /api/sincronizacion/oracle` y consulta del lote | HU-85. Permiso `importaciones.cargar`. No tumba el arranque si Oracle falta |
| `validacion` | `GET /api/validacion` y `GET /api/validacion/{lote_id}` | Informe de encabezados y filas |
| `analitica` | Interfaz `ProcesoAnalitico`, ejemplo, e índice `indice_concentracion` | El ejemplo no cambia. El índice es propuesto |

Esos tres contratos de autenticación no deben cambiar de ruta cuando entre un proceso analítico nuevo. La prueba `test_proceso_de_ejemplo_no_cambia_contratos_de_auth` lo vigila (HU-66, RNF-24, RNF-25). El proceso de ejemplo cuenta registros válidos, hoy cero, y no lee contraseñas.

## Datos

| Tabla | Uso |
| --- | --- |
| `roles`, `permisos`, `rol_permiso` | RBAC por rol |
| `matrices_acceso` | Versión de la matriz. La inicial es `0.1.0-propuesta` |
| `usuarios` | Cuenta. La contraseña solo existe como hash. `permisos_ajuste` (JSONB, migración 0006) guarda el ajuste de permisos de la cuenta; nulo si no hay ajuste |
| `sesiones` | Token aleatorio; en base se guarda su SHA-256 |
| `eventos_auditoria` | Append-only |
| `parametros` | Valores de negocio editables |
| `ubicaciones` | `geometry(Point, 4326)`, `lote_id` y `atributos_socio` al publicar. `cedula` y `correo` (migración 0007), nulos para las filas importadas y obligatorios en la ficha |
| `lotes_importacion`, `intentos_carga`, `informes_validacion` | Carga, intento auditado e informe. El archivo vive en disco. Un lote `oracle` entra al mismo historial |
| `lotes_sincronizacion`, `coac_zonas`, `coac_sucursales`, `coac_socios`, `coac_cartera`, `coac_visitas` | Corte de HU-85. HU-86 agrega PAR 30 y accesibilidad por zona. HU-88 calcula en el Dashboard los KPI de Negocios y de visitas. HU-87 (matriz de 4 cuadrantes) no entra en este corte |
| `catalogos_proceso`, `ejecuciones_analisis`, `resultados_analisis`, `zonas_analisis` | Índice de concentración. Solo entra lo necesario para el ranking |
| `limites_provinciales` | Contorno ADM1 de Ecuador, `geometry(MultiPolygon, 4326)`. Fuente en `backend/app/recursos/geografia/FUENTE.md` |
| `cobertura_provincial` | Provincias con agencia. Se siembra desde `cobertura_inicial.json` y se edita con `parametros.editar` |

## Autenticación

- Algoritmo propuesto: Argon2id. El hash incluye sal, coste de memoria, tiempo y paralelismo. Dos contraseñas iguales producen hashes distintos.
- El perfil por defecto del entorno es tiempo 3, memoria 65536 KiB, paralelismo 2, hash de 32 bytes y sal de 16. Está **pendiente de aprobación** (P-09) y se cambia con variables de entorno, no desde la pantalla de parámetros.
- La cookie `padgmc_sesion` es `HttpOnly`, `SameSite=Lax` y `Secure` cuando `ENTORNO=produccion`.
- Cerrar sesión marca la fila como revocada. Volver a enviar el mismo identificador recibe 401.
- La inactividad propuesta es 30 minutos y la vida máxima, 8 horas, contadas desde la creación. La inactividad se lee en cada solicitud, así que un cambio de parámetro aplica en la siguiente. Ambos valores están **pendientes de aprobación**.
- En producción, `POST /api/auth/iniciar-sesion` rechaza HTTP. Solo acepta el esquema `https` o, si `CONFIAR_PROXY=true`, el encabezado `X-Forwarded-Proto: https`. El Compose de un solo equipo toma `ENTORNO` del `.env` y debe quedarse en `desarrollo` mientras la entrada sea HTTP. El archivo del equipo backend fija `ENTORNO=desarrollo` por encima del `.env`.
- Un fallo de acceso, una cuenta inexistente y una cuenta desactivada responden con el mismo texto: «Credenciales inválidas.» Si la cuenta no existe, igual se calcula un hash señuelo para no acortar el tiempo de respuesta.
- La cuenta inicial sale de `ADMIN_IDENTIFICADOR`, `ADMIN_NOMBRE`, `ADMIN_CORREO` y `ADMIN_CONTRASENA`. El valor `cambiar-esto` no arranca.

## Despliegue y sesión en la red del aula

Hay tres archivos Compose, todos con la especificación que resuelve Compose v2 mediante `-f`. No usan `include` ni un perfil para partir el modo de un solo equipo. Un servicio sin `profiles` arranca en cualquier `up`, y un perfil no puede quitarlo. Si el frontend llevara perfil para poder dejarlo apagado, `docker compose up` dejaría de ser el modo de un solo equipo. Un segundo archivo tampoco puede borrar el `depends_on` de la API ni dejar de publicar un puerto: los puertos se suman. Por eso el corte es otro archivo, no un override.

| Archivo | Qué levanta | Puertos en el anfitrión |
| --- | --- | --- |
| `infra/docker-compose.yml` | Postgres, API y Nginx | 5432 y 8080. La API solo existe en la red de Compose |
| `infra/docker-compose.backend.yml` | Postgres y API | 8000. Postgres no se publica |
| `infra/docker-compose.frontend.yml` | Nginx (`--profile nginx`) o Vite (`--profile vite`) | 8080 o 5173 |

Cada archivo es su propio proyecto (`padgmc`, `padgmc-backend`, `padgmc-frontend`) y por tanto su propio volumen de datos. El paso a paso de la clase, las IP y el firewall están en [`guia-prueba-red.md`](guia-prueba-red.md).

El navegador siempre pide `/api` al mismo origen que sirvió la página. Nginx o Vite reenvían esa ruta a la API. La cookie `padgmc_sesion` no lleva `Domain`: el navegador la asocia al host de la página, no al de la API. Con `SameSite=lax` y sin `Secure` (desarrollo, HTTP), esa cookie viaja en las peticiones del mismo sitio. `frontend/src/api.ts` arma la URL con `VITE_API_BASE ?? ""`. Vacío, la ruta `/api/...` es relativa. Si `VITE_API_BASE` apunta a la IP de otro equipo, la llamada cruza de sitio, el navegador no adjunta la cookie y la sesión se ve como 401. Ampliar `CORS_ORIGENES` no cambia esa regla: CORS autoriza a leer la respuesta, y `SameSite=lax` sigue sin enviar la cookie en ese `fetch`.

`API_UPSTREAM` (Nginx) y `API_PROXY_TARGET` (Vite) son del proceso que hace de proxy, no del navegador. La imagen de Nginx es la oficial: al arrancar, `envsubst` sustituye `${API_UPSTREAM}` en `infra/nginx.conf.template`. El valor por defecto de la imagen y del modo de un solo equipo es `http://api:8000`, sin barra final, para que `/api/salud` siga llegando como `/api/salud`. Cambiar la IP recrea el contenedor y no recompila el frontend. Vite monta `frontend/` y guarda `node_modules` en un volumen, escucha en `0.0.0.0:5173` y, con `CHOKIDAR_USEPOLLING=true`, sondea el disco: en Docker Desktop los avisos de archivo no cruzan el bind mount. Si `HMR_HOST` está vacío, el websocket de recarga usa el mismo host con el que se abrió la página, así que una IP de la LAN funciona. `HMR_CLIENT_PORT` es el puerto que ve el navegador (5173).

`CONFIAR_PROXY=true` hace que la API crea el `X-Forwarded-Proto` que manda Nginx. En desarrollo el inicio de sesión no exige HTTPS, así que el encabezado no decide el login. Con `ENTORNO=produccion` y ese proxy en HTTP, Nginx envía `X-Forwarded-Proto: http` y el login responde 400 (`https_requerido`). Quien llame al puerto 8000 directo y mande `X-Forwarded-Proto: https` haría que la API tratara la petición como HTTPS y marcara la cookie `Secure`, sin que exista TLS. Esta prueba no debe combinar `ENTORNO=produccion` y `CONFIAR_PROXY` sobre HTTP. La cookie, además, viaja en claro por la LAN: quien capture tráfico puede reutilizar `padgmc_sesion`. Sirve para el aula, no para datos reales de la cooperativa.

## Autorización

La matriz propuesta, versión `0.1.0-propuesta`, estado `pendiente_de_aprobacion`:

| Permiso | Administrador | Usuario registrado |
| --- | --- | --- |
| `sesion.cerrar` | sí | sí |
| `usuarios.leer`, `usuarios.crear`, `usuarios.editar`, `usuarios.desactivar` | sí | no |
| `roles.leer`, `roles.asignar`, `permisos.leer`, `permisos.editar` | sí | no |
| `auditoria.leer` | sí | no |
| `mapas.ver`, `ubicaciones.consultar` | sí | sí |
| `mapas.ver_puntos` | sí | no |
| `mapas.detalle` | sí | no |
| `registros.crear` | sí | no |
| `parametros.leer`, `parametros.editar` | sí | no |
| `analitica.ejemplo`, `importaciones.cargar`, `importaciones.publicar`, `importaciones.retirar`, `validacion.consultar` | sí | no |

Cada solicitud protegida vuelve a leer el rol y los permisos. Un cambio de rol o de permiso se nota en la siguiente llamada, sin volver a iniciar sesión.

No se puede quitar `sesion.cerrar` de ningún rol: la propia sesión siempre se puede cerrar. No se pueden quitar del rol administrador los permisos que administran cuentas, roles y permisos. Las dos reglas evitan dejar la plataforma sin gobierno y están **pendientes de aprobación**.

Con la protección activa (valor por defecto), la última cuenta administradora activa no se desactiva ni pasa a otro rol.

Las respuestas de mapa y de ubicaciones no incluyen latitud, longitud ni identificadores de socios. El detalle de mapa exige `mapas.detalle`. Ocultar un campo en React no sustituye este filtro.

## Auditoría

Cada alta o cambio de cuenta, rol, permiso o parámetro, y también el fallo, inserta un evento con identificador, actor (cuenta, servicio `sistema:semilla` o la solicitud con el identificador intentado), fecha, operación, entidad, resultado y, en los cambios, el antes y el después. El saneador descarta cualquier clave que contenga `contrasena`, `token`, `secreto`, `hash` o `cookie`.

Dos disparadores rechazan `UPDATE`, `DELETE` y `TRUNCATE` sobre `eventos_auditoria`. El código de `backend/app` no desactiva esos disparadores ni borra la tabla. Las pruebas sí desactivan el disparador de fila para limpiar la base entre casos; eso no forma parte de la aplicación. No hay ruta HTTP de edición ni de borrado.

La retención y el acceso legal a esos datos siguen pendientes (P-02, RNF-08, RNF-33).

## h3-pg

La agregación por celdas H3 está prevista para los perfiles que no deben ver puntos. La imagen oficial `postgis/postgis:16-3.4` y el paquete `postgresql-16-postgis-3` de Ubuntu 24.04 no traen la extensión `h3`. Compilarla a mano no entra en este sprint: haría falta una imagen propia y el cliente aún no aprueba la resolución ni el umbral de supresión (P-02, P-03).

`/api/salud` expone `h3_disponible` y `h3_habilitada`. Hoy son falsos. El agregado de mapas devuelve `celdas_h3: []` para reservar el contrato. Cuando la extensión exista, el alta será:

```sql
CREATE EXTENSION IF NOT EXISTS h3;
CREATE EXTENSION IF NOT EXISTS h3_postgis CASCADE;
```

## Reglas de este sprint

| Identificador | Regla | Prueba |
| --- | --- | --- |
| RG-AUTH-01 | Longitud mínima configurable, letras y números, distinta del identificador | `test_reglas_contrasena.py` |
| RG-AUTH-02 | El fallo de acceso no revela si la cuenta existe | `test_autenticacion.py` |
| RG-AUTH-03 | El cierre, la inactividad, la caducidad y la desactivación invalidan la sesión en el servidor | `test_autenticacion.py`, `test_cuentas_y_roles.py` |
| RG-AUTH-04 | Hash Argon2id con sal; el texto plano no aparece en base ni en auditoría | `test_autenticacion.py`, `test_auditoria.py` |
| RG-RBAC-01 | Cada celda de la matriz se prueba con una llamada directa | `test_matriz.py` |
| RG-RBAC-02 | El rol y los permisos cambian en la siguiente solicitud | `test_cuentas_y_roles.py` |
| RG-RBAC-03 | Se protege la última cuenta administradora si el parámetro está activo | `test_cuentas_y_roles.py` |
| RG-AUD-01 | Éxito y fallo, con actor, sin secretos, append-only | `test_auditoria.py` |
| RG-GEO-01 | Punto conocido de Loja en EPSG:4326, longitud en X y latitud en Y | `test_geo_y_contratos.py` |
| RG-SEC-01 | El escáner bloquea un secreto ficticio y el árbol versionado pasa limpio | `test_secretos.py` |
| RG-AN-01 | Un proceso de ejemplo usa la interfaz analítica sin mover las rutas de autenticación | `test_geo_y_contratos.py` |

Las reglas de normalización, duplicidad y concentración de este sprint están propuestas y centralizadas (P-01, P-04). No sustituyen el catálogo analítico pendiente (P-05). El umbral extra de cobertura tampoco está aprobado (P-08). La integración continua ejecuta la suite y no deja pasar fallos (RNF-27, en la parte de autenticación y permisos).

## Catálogo de términos de la interfaz

Propuesta pendiente de validación (RNF-19, P-08). Misma palabra en todas las vistas:

| Término | No usar en pantalla |
| --- | --- |
| Cuenta | user, login de negocio |
| Identificador | username |
| Contraseña | password |
| Rol | profile |
| Permiso | grant |
| Sesión | token, en la interfaz |
| Auditoría | log |
| Mapa | canvas, a secas |
| Activa / Desactivada | enabled, deleted |

Los mensajes de error visibles están en español. Los códigos técnicos (`permiso_denegado`, `ultima_cuenta_administradora`) viajan en el campo `codigo` para las pruebas y no sustituyen al texto.

## Secretos

Solo viven en el entorno o en `.env`, que no se versiona. `.env.example` usa `cambiar-esto`. La pantalla de parámetros no muestra la URL de la base ni la contraseña de la cuenta inicial. El escáner de `herramientas/escanear_secretos.py` corre en CI. `herramientas/demostrar_bloqueo_secreto.py` escribe una clave de ejemplo de la documentación de AWS, armada en memoria, y exige que el escáner la rechace. La rotación y el custodio siguen pendientes (P-07).

La contraseña `ClaveSegura123` y la clave `padgmc_prueba` aparecen solo como credenciales de la suite y del servicio de CI. No son secretos de despliegue. El escáner las tiene en una lista corta y explícita.

## Rendimiento

`backend/scripts/carga_autenticacion.py` mide el tiempo entre el envío de las credenciales y la respuesta, en serie, y puede guardar el percentil 95. El objetivo propuesto es menos de 3 segundos (RNF-13). Sin la ficha de hardware, red, volumen, concurrencia y caché (P-06) esa cifra no acepta la historia. El tablero y el mapa de calor todavía no se miden.

## Decisiones que el cliente no ha aprobado

| Id | Qué falta para dar por aceptada la historia |
| --- | --- |
| P-01 | Diccionario e importación CSV/XLSX. Hay una propuesta versionada; falta la reunión con stakeholders |
| P-02 | Matriz de atributos, agregación y base legal |
| P-03 | SRID de la fuente, territorios y método de área |
| P-04 | Duplicados e idempotencia. La regla combinada de este sprint es propuesta |
| P-05 | Reglas analíticas |
| P-06 | Ficha de carga y si se aceptan los objetivos de 3 s y 5 s |
| P-07 | Entorno, copias, custodio y rotación de secretos |
| P-08 | Catálogo de términos, navegadores, resoluciones y cobertura |
| P-09 | Cuentas, roles, hash, inactividad y última cuenta administradora |
| P-10 | Predicción, fuera del MVP |
| P-11 | Prioridades y capacidad |

## Cómo correr las migraciones

Desde `backend/`, con `BASE_DATOS_URL` apuntando a una base donde el usuario pueda crear la extensión PostGIS:

```bash
alembic upgrade head
```

La revisión `0001_esquema_inicial` crea el esquema, la extensión, la tabla geográfica y los disparadores de auditoría. `0002_cobertura_nacional` añade los límites provinciales y la cobertura. `0003_importacion` añade el lote, el intento, el informe, el índice mínimo y `lote_id` en `ubicaciones`. El descenso de `0003` revierte esas tablas y columnas. La semilla carga el GeoJSON si la tabla está vacía.

## Cobertura nacional

Los límites son las 24 provincias de geoBoundaries gbOpen (Ecuador ADM1, identificador `ECU-ADM1-780006`, año representado 2011). La licencia declarada para ese archivo es CC0 1.0. El detalle, la cita y la URL del archivo simplificado están en [`backend/app/recursos/geografia/FUENTE.md`](../backend/app/recursos/geografia/FUENTE.md).

La lista de provincias con agencia no está escrita en las consultas: vive en `cobertura_provincial`. La semilla propone Loja, El Oro, Zamora Chinchipe, Pichincha (incluye el Distrito Metropolitano de Quito), Santo Domingo de los Tsáchilas, Manabí, Chimborazo y Guayas. Quien administra parámetros puede activar o quitar cualquiera de las 24. El mapa encuadra el continente y deja Galápagos en un recuadro.

## Sprint 2: importación y concentración

El contrato de columnas es una propuesta (`0.1.0-propuesto`, P-01) y vive en un solo módulo: `backend/app/modulos/importaciones/contrato.py`. El texto para stakeholders está en [`docs/contrato-columnas.md`](contrato-columnas.md). Cambiar un alias, un tipo o la obligatoriedad no exige tocar la clasificación.

Estados del lote: `pendiente`, `ejecutandose`, `completado`, `finalizado_con_errores`, `cancelado`, `retirado`. Publicar pasa por `ejecutandose` dentro de la misma transacción y confirma `completado` cuando el lote tiene filas aceptadas u observadas. Las observadas quedan en `ubicaciones` con `atributos_socio.clasificacion` y en el informe, pero el mapa y el índice cuentan solo las aceptadas. Si la inserción falla, no queda ninguna ubicación de ese intento. Cancelar solo vale antes de procesar. Retirar deja el archivo en `var/importaciones` (o `IMPORTACIONES_DIRECTORIO`) y el lote sale del índice. El diagrama guarda el hash en `resumen_criptografico` y no el binario: el archivo en disco cubre RF-05-2.

`IntentoCarga.actor_id` apunta a `Usuario`. Una carga con el mismo SHA-256 no crea otro lote: crea un intento y devuelve el anterior.

La regla de duplicados (P-04, lo mínimo de HU-50) también está centralizada. Un identificador repetido en el archivo o en un lote `completado` se rechaza. Dos identificadores distintos en el mismo cantón y en la misma celda de unos 5 m (`TAMANO_METROS`) quedan observados. El total del informe es aceptadas + observadas + rechazadas. `total_rechazadas` no es columna: el diagrama solo tiene procesadas, aceptadas y observadas, y el resto viaja en `observaciones`.

El índice de concentración no es el índice de expansión ni un índice de oportunidad. La densidad por agencia sigue siendo registros aceptados / agencias distintas de la provincia (mínimo 1) y es la que normaliza el índice de 0 a 100 contra la provincia más densa del mismo resultado. La densidad por km² es `registros / (ST_Area(geometria::geography) / 1e6)` y no sustituye a la anterior. `registros_sin_zona` cuenta los aceptados que no intersectan `limites_provinciales`. La etiqueta del resumen es `alta_concentracion`. La tendencia es la diferencia con el resultado vigente anterior y queda vacía si no había lote previo. Se persiste en `ResultadoAnalisis.indicadores` y una `ZonaAnalisis` por provincia con registros. `CapaTerritorial`, `VariableAnalitica` y `UsoVariableEjecucion` no se crearon: la versión de la capa es el identificador geoBoundaries y el índice no tiene variables configurables (P-05). Los campos marcados «Por definir» (`contrato_version`, `entradas`, `parametros`, `zona`, `metrica`) se guardan como texto o JSON.

`/api/mapas/agregado` sigue sin posiciones de personas. `/api/mapas/calor` entrega centroides de una grilla de 0,01 grados sobre las filas aceptadas y un peso, sin identificador de socio. El corredor, las señales y el índice de expansión de la interfaz siguen siendo ejemplo.

La trazabilidad de historias, rutas y pruebas está en [`docs/sprint-2.md`](sprint-2.md).

## Sprint 3 y Sprint 4

- Sprint 3: filtros del mapa de calor, leyenda e indicadores de la selección. La traza está en [sprint-3.md](sprint-3.md).
- Sprint 4 (PR #16, sin fusionar): módulos `socios` y `avisos`, permiso `registros.crear`, ajuste de permisos por cuenta (`usuarios.permisos_ajuste`), cédula y correo del socio, y pestañas Total, Mora y Accesibilidad a crédito en `/mapa`. La traza está en [sprint-4.md](sprint-4.md).
- La cédula de la ficha se valida con el dígito verificador ecuatoriano (módulo 10) en `backend/app/cedula.py`.
- En cada arranque, la semilla añade al rol administrador los permisos del catálogo que le falten y pone `permisos_ajuste` en nulo solo en las cuentas administradoras. El cambio queda en auditoría.
- Roles: `GET /api/roles`, `POST /api/roles` (crear), `PATCH /api/roles/{codigo}` (editar nombre y descripción, commit `74cdd83`), `POST /api/roles/{codigo}/eliminar` y `PUT /api/roles/{codigo}/permisos`. Exigen `permisos.editar` y el rol administrador.
- HU-74 (PDGMC-90) está implementada en el PR #16 (commit `74cdd83`), con crear, editar y eliminar roles. Criterios por conciliar: `__________`. Sprint: `__________`.
- HU-76 (PDGMC-92) está parcial en el PR #16. El commit `74cdd83` no toca las excepciones por cuenta. El PR ya traía el ajuste de permisos por cuenta (`usuarios.permisos_ajuste`, migración 0006; `PUT /api/usuarios/{cuenta_id}/permisos`), pero ese ajuste guarda la lista completa de permisos de la cuenta y sustituye a los del rol, sin distinguir suma y quita. No hay tabla `UsuarioPermiso` ni cálculo (permisos del rol ∪ añadidos) ∖ quitados, la auditoría usa `permisos.ajustar_cuenta` y la matriz sigue declarando `excepciones_por_cuenta: false`. Falta: `__________`.
- Las migraciones llegan hasta `0007_socio_cedula_correo`.
