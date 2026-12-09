# Sprint 4 — privacidad, ficha, avisos y reglas

Los PR #12 y #13 ya estaban fusionados en `main`. Esta rama sale de ese `main`.

| Historia | Jira | Qué hace | Prueba |
| --- | --- | --- | --- |
| HU-05 | PDGMC-22 | `POST /api/ubicaciones` valida con el contrato de 8 columnas antes de guardar. 201 o 422 por campo. | `test_hu05.py` |
| HU-06 | PDGMC-23 | `GET /api/ubicaciones/registros` lista paginada y filtrable, sin nombre ni identificador. | `test_listado_paginado_no_trae_datos_personales` |
| HU-17 | PDGMC-33 | `GET /api/avisos` y la campana muestran el fin o el fallo de una importación. | `test_avisos_y_mapa_sintetico` |
| HU-18 | PDGMC-34 | El resumen de importación muestra aceptadas, observadas, rechazadas y el conteo por regla. | `Importar.tsx`, informe de validación |
| HU-21 | PDGMC-37 | `GET /api/ubicaciones/{id}/detalle` exige `mapas.detalle`. El nombre y el identificador solo salen ahí. | `test_ficha_solo_para_el_detalle_autorizado` |
| HU-53 | PDGMC-66 | `GET /api/mapas/puntos` exige `mapas.ver_puntos`, solo del administrador. El calor sigue con `mapas.ver`. | `test_puntos_exige_permiso_y_el_calor_sigue_con_mapas_ver`, `Mapa.test.tsx` |
| HU-59 | PDGMC-72 | DD-01: las pestañas Total, Mora y Accesibilidad a crédito están en `/mapa`, encima del mapa geográfico. Comparten los filtros. Total es el calor vigente. Mora y acceso dicen `no configurado` y dibujan calor sintético, etiquetado como ejemplo. El inicio no lleva esas pestañas. | `test_avisos_y_mapa_sintetico`, `Mapa.test.tsx`, `Dashboard.test.tsx` |
| HU-64 | PDGMC-77 | Cada respuesta lleva `Server-Timing`. `herramientas/medir_rendimiento.py` imprime p50 y p95. El volumen no fijado por el cliente es `__________`. | cabecera en `test_avisos_y_mapa_sintetico` |
| HU-67 | PDGMC-80 | Esta tabla relaciona cada regla con su historia y su prueba. | este documento |
| HU-73 | PDGMC-89 | Una pantalla con pestañas. El administrador crea roles, elimina otros con contraseña y ajusta permisos de una cuenta sin cambiar su rol. El rol administrador no se elimina. Un ajuste no puede dejar a una cuenta administradora sin `permisos.editar` ni sin los permisos irrevocables; en la pantalla ese botón no sale en esas cuentas. | `UsuariosRoles.test.tsx`, `test_roles_protegidos_y_ajuste_por_cuenta`, `Usuarios.test.tsx` |
| HU-83 | PDGMC-100 | Ficha en `/registro-socio`. Identificador generado, nombre (máx. 60), actividad económica tomada de la columna `agencia` del contrato, provincia y cantón del catálogo existente, barrio en texto libre. El punto se valida contra la provincia: no hay geometría de cantón. «Usar mi ubicación» lee el navegador, dibuja el punto del usuario y, si cae en una provincia, la preselecciona. Guardar reutiliza HU-50 y HU-51. Permiso `registros.crear`. | `test_ficha_socio.py`, `RegistroSocio.test.tsx`, `geolocalizacion.test.ts` |

## Reglas que siguen pendientes de aprobación

- DD-01: las pestañas Total, Mora y Accesibilidad a crédito viven en la página del mapa, no en el inicio. La regla de mora y la de accesibilidad siguen en `no configurado`. Su calor es sintético y se etiqueta como ejemplo.
- El catálogo de filtros y la matriz de permisos siguen en versión propuesta.
- El volumen de la medición de rendimiento: `__________` registros.
- HU-83: no hay contorno cantonal. El clic de la ficha se acepta si cae en la provincia elegida (`provincia_no_coincide`). El barrio es texto libre; no hay catálogo de parroquias ni de barrios. La actividad económica es la lista de valores de la columna `agencia` del contrato, más el ejemplo `Agencia Centro`. La fecha del alta la pone el sistema. El flujo para solicitar autorización queda sin definir. La ubicación del navegador se pide solo al pulsar el control del mapa o «Usar mi ubicación»; el cantón no se rellena porque no hay geometría de cantones.
