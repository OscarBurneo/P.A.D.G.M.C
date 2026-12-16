# Sprint 4 — privacidad, ficha, avisos y reglas

Los PR #12 y #13 ya estaban fusionados en `main`. Esta rama sale de ese `main`.

| Historia | Jira | Qué hace | Prueba |
| --- | --- | --- | --- |
| HU-05 | PDGMC-22 | `POST /api/ubicaciones` valida con el contrato de 8 columnas antes de guardar. 201 o 422 por campo. | `test_hu05.py` |
| HU-06 | PDGMC-23 | `GET /api/ubicaciones/registros` lista paginada y filtrable, sin nombre ni identificador. | `test_listado_paginado_no_trae_datos_personales` |
| HU-17 | PDGMC-33 | `GET /api/avisos` devuelve título, mensaje, fecha y tipo. La campana muestra cada aviso en una tarjeta. El estado leída se guarda en el navegador. La persistencia en el servidor es `__________`. | `test_avisos_y_mapa_sintetico`, `avisos.test.tsx` |
| HU-18 | PDGMC-34 | El resumen de importación muestra aceptadas, observadas, rechazadas y el conteo por regla. | `Importar.tsx`, informe de validación |
| HU-21 | PDGMC-37 | `GET /api/ubicaciones/{id}/detalle` exige `mapas.detalle`. El nombre y el identificador solo salen ahí. | `test_ficha_solo_para_el_detalle_autorizado` |
| HU-53 | PDGMC-66 | `GET /api/mapas/puntos` exige `mapas.ver_puntos`, solo del administrador. El calor sigue con `mapas.ver`. | `test_puntos_exige_permiso_y_el_calor_sigue_con_mapas_ver`, `Mapa.test.tsx` |
| HU-59 | PDGMC-72 | DD-01: las pestañas Total, Mora y Accesibilidad a crédito están en `/mapa`, encima del mapa geográfico. Comparten los filtros. Total es el calor vigente. Mora y acceso dicen `no configurado` y dibujan calor sintético, etiquetado como ejemplo. El inicio no lleva esas pestañas. | `test_avisos_y_mapa_sintetico`, `Mapa.test.tsx`, `Dashboard.test.tsx` |
| HU-64 | PDGMC-77 | Cada respuesta lleva `Server-Timing`. `herramientas/medir_rendimiento.py` imprime p50 y p95. El volumen no fijado por el cliente es `__________`. | cabecera en `test_avisos_y_mapa_sintetico` |
| HU-67 | PDGMC-80 | Esta tabla relaciona cada regla con su historia y su prueba. | este documento |
| HU-73 | PDGMC-89 | Una pantalla con pestañas. Solo el rol administrador entra a usuarios, roles y permisos, aunque otro rol tenga el permiso por ajuste. Editar abre un modal con la cuenta y la lista de permisos. Guardar deja auditoría de quién, a quién, permisos añadidos o quitados y datos. Una cuenta administradora no cambia de rol, no admite ajuste y no se desactiva si es la última activa. | `UsuariosRoles.test.tsx`, `test_gobierno_cuentas.py`, `Usuarios.test.tsx` |
| HU-83 | PDGMC-100 | Ficha en `/registro-socio`. El identificador `PS-` es provisional: el de la COAC es `__________`. Nombre (máx. 60), cédula con dígito verificador ecuatoriano, correo obligatorio, actividad económica tomada de la columna `agencia` del contrato, provincia y cantón del catálogo existente, barrio en texto libre. El detalle de un registro reciente se abre debajo de esa fila. El punto se valida contra la provincia: no hay geometría de cantón. «Usar mi ubicación» lee el navegador. Guardar reutiliza HU-50 y HU-51. Permiso `registros.crear`. | `test_ficha_socio.py`, `test_cedula.py`, `RegistroSocio.test.tsx`, `cedula.test.ts` |

## Reglas que siguen pendientes de aprobación

- DD-01: las pestañas Total, Mora y Accesibilidad a crédito viven en la página del mapa, no en el inicio. La regla de mora y la de accesibilidad siguen en `no configurado`. Su calor es sintético y se etiqueta como ejemplo.
- El catálogo de filtros y la matriz de permisos siguen en versión propuesta.
- El volumen de la medición de rendimiento: `__________` registros.
- El inicio filtra sus indicadores con Hoy, Última semana, Último mes, Último trimestre y Último año. Esos botones escriben `fecha_desde` y `fecha_hasta`, que el resumen ya interpreta.
- HU-83: no hay contorno cantonal. El clic de la ficha se acepta si cae en la provincia elegida (`provincia_no_coincide`). El barrio es texto libre; no hay catálogo de parroquias ni de barrios. La actividad económica es la lista de valores de la columna `agencia` del contrato, más el ejemplo `Agencia Centro`. La fecha del alta la pone el sistema. El flujo para solicitar autorización queda sin definir. La ubicación del navegador se pide solo al pulsar el control del mapa o «Usar mi ubicación»; el cantón no se rellena porque no hay geometría de cantones. El identificador `PS-` es provisional; el identificador de la COAC es `__________`. Cédula y correo viven en columnas nulas: las filas importadas con el contrato de 8 columnas no las traen. La ficha nueva las exige. La cédula usa el módulo 10 (provincia 01-24 o 30, tercer dígito menor que 6, coeficientes 2,1,2,1,2,1,2,1,2).
- El estado leída de un aviso se guarda en el navegador. La persistencia en el servidor es `__________`.
- Los roles distintos de administrador no tenían `usuarios.*`, `roles.*` ni `permisos.*` en la semilla. El servidor igual responde 403 `rol_no_administrador` si esos permisos llegan por un ajuste.
- Cada arranque añade al rol administrador los permisos de `PERMISOS_ADMINISTRADOR` que le falten y pone `permisos_ajuste` en NULL solo en esas cuentas. Otros roles conservan su ajuste. Prueba: `test_semilla_admin.py`.

## Mejoras de interfaz del Sprint 4

- **Fuentes: tabla de lotes importados.** Mejora de interfaz, sin historia propia en Jira (decisión de Oscar del 15/12/2026). Usa el listado existente `GET /api/importaciones`. Muestra identificador corto, fecha, estado con las etiquetas del servidor, filas válidas, observadas y rechazadas, y si el lote cuenta en el análisis, del más reciente al más antiguo. La tabla se abre y se cierra con la flecha de la tarjeta «Registros de socios», empieza cerrada y la flecha no aparece si no hay lotes o falta el permiso `importaciones.cargar`. «Ver detalle» lleva a `/importar?lote=…` y abre ese lote. Commits `4de76dc`, `a69c90d` y `6e64653`. Prueba: `Fuentes.test.tsx`.

## Roles y permisos por cuenta

| Historia | Jira | Estado | Qué hace | Prueba |
| --- | --- | --- | --- | --- |
| HU-74 | PDGMC-90 | Implementada en el PR #16 (commit `74cdd83`), con crear, editar y eliminar roles. Criterios por conciliar: `__________`. Sprint: `__________`. | `POST /api/roles` crea un rol. `PATCH /api/roles/{codigo}` cambia nombre (obligatorio, máximo 120) y descripción (opcional, máximo 500); rechaza un nombre repetido (409) y no cambia el código. `POST /api/roles/{codigo}/eliminar` elimina un rol pidiendo la contraseña del administrador. `PUT /api/roles/{codigo}/permisos` mantiene los permisos del rol. Las cuatro operaciones exigen `permisos.editar` y el rol administrador, y quedan en auditoría (`roles.crear`, `roles.editar`, `roles.eliminar`, `permisos.editar`). En Roles, la edición se hace en un formulario de la pantalla con botones ámbar. | `test_editar_rol.py`, `Roles.test.tsx`, `test_cuentas_y_roles.py` |
| HU-76 | PDGMC-92 | Parcial en el PR #16. | El commit `74cdd83` no toca las excepciones por cuenta. El PR ya traía el ajuste de permisos por cuenta (`usuarios.permisos_ajuste`, migración 0006; `PUT /api/usuarios/{cuenta_id}/permisos`), pero ese ajuste guarda la lista completa de permisos de la cuenta y sustituye a los del rol, sin distinguir suma y quita. No hay tabla `UsuarioPermiso` ni cálculo (permisos del rol ∪ añadidos) ∖ quitados, la auditoría usa `permisos.ajustar_cuenta` y la matriz sigue declarando `excepciones_por_cuenta: false`. Falta: `__________`. | `test_gobierno_cuentas.py` |

## Otros cambios del commit 74cdd83

- Botones ámbar en Roles.
- Componente `AvisoCerrable` para avisos que se pueden cerrar.
- Se quitó el aviso P-09 de Usuarios.
- La columna Actor de Auditoría se muestra en dos líneas.
