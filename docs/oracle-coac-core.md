# Oracle simulado `COAC_CORE` (HU-84 / PDGMC-101)

La cooperativa no entregará más extractos. Este corte levanta una base Oracle Free de laboratorio, crea el esquema `COAC_CORE` y carga un dataset limpio: captaciones anonimizadas cuando hay Excel locales, o un padrón sintético reproducible cuando no los hay. Cartera y visitas se generan con semilla fija. No se versionan cédulas, RUC, nombres reales ni los Excel de la COAC.

La sincronización hacia PostGIS es HU-85 (PDGMC-102) y lee solo las cuatro vistas.

## Levantar el perfil `oracle`

El arranque normal de Compose **no** inicia Oracle. El perfil `oracle` es opcional.

```bash
cp .env.example .env
```

Oracle Free rechaza `cambiar-esto`: la clave de SYS y la de `COAC_CORE` necesitan mayúscula, minúscula y dígito. Defina `ORACLE_PASSWORD`, `COAC_CORE_PASSWORD` y `COAC_LECTURA_PASSWORD` en `.env`. No suba ese archivo.

```bash
docker compose --env-file .env -f infra/docker-compose.yml --profile oracle up --build
```

El servicio publica el puerto 1521. El PDB es `FREEPDB1`. En el primer arranque, los scripts de [`infra/oracle/init/`](../infra/oracle/init/) crean:

- las 7 tablas del E-R: `ZONAS_GEOGRAFICAS`, `SUCURSALES`, `SOCIOS`, `CUENTAS_AHORRO`, `DPF`, `CARTERA_CREDITO`, `VISITAS_CAMPO`
- las 4 vistas: `V_SOCIOS_CAPTACIONES`, `V_CARTERA_CREDITO`, `V_SUCURSALES`, `V_VISITAS_CAMPO`
- el usuario `COAC_LECTURA`, con `SELECT` solo sobre esas vistas

Los scripts de inicialización corren una sola vez por volumen. Si cambia el DDL, borre el volumen `datos_oracle` y vuelva a levantar el perfil.

Para detener solo Oracle, sin tumbar Postgres ni la API:

```bash
docker compose --env-file .env -f infra/docker-compose.yml --profile oracle stop oracle
```

## Dataset: modo autocontenido

Sin Excel privados, cualquiera puede generar 5.000 socios con semilla fija `20261225`:

```bash
pip install -e "./backend[dev]"
pip install oracledb
python herramientas/cargar_dataset_coac.py --exportar datos/coac_core/salida
```

`datos/coac_core/salida/` está en `.gitignore`. Volver a ejecutar el mismo comando produce el mismo CSV y el mismo SQL.

Los socios y las sucursales caen en parroquias y cantones reales de Loja, El Oro y Zamora Chinchipe. La población es la del Censo INEC 2022; los hogares se prorratean desde el total provincial. El detalle está en [`datos/coac_core/FUENTE.md`](../datos/coac_core/FUENTE.md).

## Dataset: modo híbrido

Pase los Excel de Ahorros y, si lo tiene, de DPF. Esos archivos no se copian al repositorio.

```bash
python herramientas/cargar_dataset_coac.py \
  --ahorros /ruta/local/ahorros.xlsx \
  --dpf /ruta/local/dpf.xlsx \
  --socios 5000 \
  --exportar datos/coac_core/salida
```

El script reconoce alias habituales (`cedula`, `ruc`, `identificacion`, `saldo`, `monto`, `estado`, `agencia`). Sustituye cada cédula, RUC o identificador personal por `SOC-XXXXXX` y descarta nombres. El modo híbrido trabaja con 5.000 a 10.000 socios cuando el archivo alcanza ese tamaño. Cartera (`CARTERA_CREDITO`) y visitas (`VISITAS_CAMPO`) se simulan con la misma semilla: la COAC no entregó esos cortes.

PAR 30 se calcula como `(saldo_vencido + saldo_ndi) / saldo_cartera`. El generador garantiza `saldo_vencido + saldo_ndi <= saldo_cartera`.

## Cargar Oracle

Con el perfil `oracle` sano:

```bash
python herramientas/cargar_dataset_coac.py --socios 5000 --cargar-oracle
```

La conexión usa `oracledb` en modo thin (`localhost:1521/FREEPDB1`), sin Instant Client. El usuario de carga es `COAC_CORE`. La clave se lee de `COAC_CORE_PASSWORD` en el entorno, o de `--clave`. `--dsn` y `--usuario` permiten otro destino.

## Consultar las vistas

Con SQL*Plus, SQLcl o cualquier cliente thin, entre como `COAC_LECTURA`:

```sql
SELECT COUNT(*) FROM COAC_CORE.V_SOCIOS_CAPTACIONES;
SELECT provincia, SUM(saldo_vencido + saldo_ndi) / NULLIF(SUM(saldo_cartera), 0) AS par_30
  FROM COAC_CORE.V_CARTERA_CREDITO
 GROUP BY provincia;
SELECT * FROM COAC_CORE.V_SUCURSALES;
SELECT resultado, COUNT(*) FROM COAC_CORE.V_VISITAS_CAMPO GROUP BY resultado;
```

`COAC_LECTURA` no tiene `SELECT` sobre las tablas base. Las vistas no exponen cédula, RUC ni nombre: `SOCIOS.numero_socio` ya es el identificador anónimo.

## Pruebas

```bash
cd backend
pytest tests/test_hu84_coac_core.py
```

Cubren anonimización, determinismo, integridad referencial de las 7 tablas, PAR 30, coordenadas dentro de la zona de influencia y la existencia del DDL y de las vistas.

## Sincronizar hacia PostGIS (HU-85)

La API lee las cuatro vistas con el usuario `COAC_LECTURA` y `oracledb` en modo thin, sin Instant Client. No escribe en Oracle. Si faltan `ORACLE_DSN`, `COAC_LECTURA` o `COAC_LECTURA_PASSWORD`, la API arranca igual y la sincronización responde en español que Oracle no está configurado.

En el equipo local:

```bash
# En .env, además de las claves de HU-84:
# ORACLE_DSN=localhost:1521/FREEPDB1
# COAC_LECTURA=COAC_LECTURA
# COAC_LECTURA_PASSWORD=...
```

Si la API corre dentro de Compose, el DSN tiene que apuntar al servicio `oracle`, no a `localhost`:

```bash
# ORACLE_DSN_API=oracle:1521/FREEPDB1
docker compose --env-file .env -f infra/docker-compose.yml --profile oracle up --build
```

Con la API en marcha y una sesión de administrador:

1. Abra **Importar datos** o **Fuentes de datos**.
2. Pulse **Sincronizar desde Oracle**.
3. Revise el resumen: socios nuevos, socios actualizados, cartera y visitas.

También puede dispararla por API:

```bash
curl -c cookies.txt -X POST http://localhost:8000/api/auth/iniciar-sesion \
  -H 'Content-Type: application/json' \
  -d '{"identificador":"admin","contrasena":"su-clave"}'
curl -b cookies.txt -X POST http://localhost:8000/api/sincronizacion/oracle
curl -b cookies.txt http://localhost:8000/api/sincronizacion/oracle
```

Cada corrida deja un lote en el historial de fuentes (`formato` `oracle`) y un evento `sincronizacion.oracle` en auditoría, con actor, fecha, conteos y estado. Volver a sincronizar actualiza el mismo `numero_socio`; no duplica el punto del mapa. La carga por CSV o XLSX no cambia.

Las pruebas de este corte no necesitan Oracle: usan un lector simulado.

```bash
cd backend
pytest tests/test_hu85_sincronizacion.py
```

## Capas de Mora y Accesibilidad (HU-86)

`/mapa` deja el calor sintético de Mora y de Accesibilidad a crédito. Las dos capas leen el corte de PostGIS y se agregan por `codigo_zona` (parroquia). `GET /api/dashboard/mapa?indicador=mora|acceso` no devuelve número de socio, cédula ni RUC.

**Mora (PAR 30).** Por zona: `(suma saldo_vencido + suma saldo_ndi) / suma saldo_cartera`, en porcentaje. Si la cartera total es cero o no hay créditos, `valor` es `null` y la etiqueta es «Sin dato». Un 0 % solo aparece cuando hay cartera y el numerador es cero.

**Accesibilidad a crédito.** Índice de 0 a 100. Cada componente se normaliza a 0–1 y el índice es `100 × (C1 + C2 + C3) / 3`:

1. `C1` captación sin crédito: socios con ahorro o DPF activo y sin crédito vigente, dividido para los socios de la zona.
2. `C2` brecha de penetración: `1 − min(1, socios / población INEC 2022)`.
3. `C3` distancia a agencia: `min(1, km a la sucursal más cercana / 15)`.

Un índice alto indica más oportunidad de colocar crédito. Si falta un componente, la zona es «Sin dato». La capa Total y la importación CSV/XLSX no cambian.

```bash
cd backend
pytest tests/test_hu86_capas.py
```

## KPI del Dashboard (HU-88)

`GET /api/dashboard/indicadores` usa los mismos filtros que `/mapa` (`zona`, `provincia`, `canton`, `agencia`, `fecha_desde`, `fecha_hasta`) y lee el corte sincronizado. No incluye cédula, RUC ni número de socio.

| KPI | Fórmula | Sin dato |
| --- | --- | --- |
| PAR 30 (3.4) | `(Vencido + NDI) / Cartera Total`, la misma función `par_30` de HU-86 | Sin créditos o cartera total ≤ 0 |
| Captaciones ahorros (3.6) | Suma de `saldo_ahorros` | Sin socios en el filtro |
| Captaciones DPF (3.6) | Suma de `monto_dpf` | Sin socios en el filtro |
| Cartera Total (3.1) | Suma de `saldo_cartera` | Sin créditos |
| Microcrédito (3.2–3.3) | Suma de `saldo_cartera` con `tipo_credito` Microcrédito | Sin créditos. Si hay cartera y no hay microcrédito, el valor es 0 |
| Mujeres con crédito (3.8) | Socias (`genero` F / femenino / mujer) con `tiene_credito_vigente = S` | Sin socios o sin género informado |
| Mujeres con capacitación (3.8) | Socias con `recibio_capacitacion = S` | Sin socios, sin género o sin datos de capacitación. No se inventan valores |
| Cumplimiento de visitas | Visitas con `resultado` distinto de `No ubicado` / total de visitas | Sin visitas |
| Conversión de visitas | Visitas con `resultado` `Colocación` o `Colocado`, o `monto_colocado > 0`, / total de visitas | Sin visitas |
| Días desde la última visita | Fecha de referencia − máxima `fecha_visita` | Sin visitas |

Un cero real (hay base de cálculo y el numerador es cero) se muestra como 0, no como «Sin dato».

```bash
cd backend
pytest tests/test_hu88_indicadores.py
```
