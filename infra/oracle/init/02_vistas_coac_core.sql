-- HU-84 / PDGMC-101. Vistas de solo lectura para HU-85.
-- El conector posterior lee únicamente estas cuatro vistas; no escribe en Oracle.

ALTER SESSION SET CONTAINER = FREEPDB1;

CREATE OR REPLACE VIEW COAC_CORE.V_SOCIOS_CAPTACIONES AS
SELECT
  s.numero_socio,
  s.codigo_zona,
  z.provincia,
  z.canton,
  z.parroquia,
  z.poblacion_inec,
  z.hogares_negocios_inec,
  s.latitud,
  s.longitud,
  s.genero,
  s.fecha_nacimiento,
  s.etnia,
  s.nivel_instruccion,
  s.cabeza_hogar,
  s.recibio_capacitacion,
  NVL(a.saldo_ahorros, 0) AS saldo_ahorros,
  NVL(d.monto_dpf, 0) AS monto_dpf,
  CASE WHEN NVL(a.cuentas_activas, 0) > 0 THEN 'S' ELSE 'N' END AS tiene_ahorro_activo,
  CASE WHEN NVL(d.dpf_activos, 0) > 0 THEN 'S' ELSE 'N' END AS tiene_dpf_activo,
  CASE WHEN NVL(c.creditos_vigentes, 0) > 0 THEN 'S' ELSE 'N' END AS tiene_credito_vigente
FROM COAC_CORE.SOCIOS s
JOIN COAC_CORE.ZONAS_GEOGRAFICAS z ON z.codigo_zona = s.codigo_zona
LEFT JOIN (
  SELECT numero_socio,
         SUM(saldo_contable) AS saldo_ahorros,
         SUM(CASE WHEN estado_cuenta = 'ACTIVA' THEN 1 ELSE 0 END) AS cuentas_activas
  FROM COAC_CORE.CUENTAS_AHORRO
  GROUP BY numero_socio
) a ON a.numero_socio = s.numero_socio
LEFT JOIN (
  SELECT numero_socio,
         SUM(monto) AS monto_dpf,
         SUM(CASE WHEN estado = 'VIGENTE' THEN 1 ELSE 0 END) AS dpf_activos
  FROM COAC_CORE.DPF
  GROUP BY numero_socio
) d ON d.numero_socio = s.numero_socio
LEFT JOIN (
  SELECT numero_socio,
         SUM(CASE WHEN estado_credito = 'VIGENTE' THEN 1 ELSE 0 END) AS creditos_vigentes
  FROM COAC_CORE.CARTERA_CREDITO
  GROUP BY numero_socio
) c ON c.numero_socio = s.numero_socio;

CREATE OR REPLACE VIEW COAC_CORE.V_CARTERA_CREDITO AS
SELECT
  c.id_credito,
  c.numero_socio,
  c.csucursal,
  s.codigo_zona,
  z.provincia,
  z.canton,
  z.parroquia,
  s.latitud,
  s.longitud,
  c.tipo_credito,
  c.saldo_cartera,
  c.saldo_vencido,
  c.saldo_ndi,
  c.dias_mora,
  c.provision,
  c.estado_credito,
  c.fecha_corte
FROM COAC_CORE.CARTERA_CREDITO c
JOIN COAC_CORE.SOCIOS s ON s.numero_socio = c.numero_socio
JOIN COAC_CORE.ZONAS_GEOGRAFICAS z ON z.codigo_zona = s.codigo_zona;

CREATE OR REPLACE VIEW COAC_CORE.V_SUCURSALES AS
SELECT
  u.csucursal,
  u.nombre_agencia,
  u.codigo_zona,
  z.provincia,
  z.canton,
  z.parroquia,
  u.latitud,
  u.longitud,
  z.poblacion_inec,
  z.hogares_negocios_inec,
  z.latitud_centroide,
  z.longitud_centroide
FROM COAC_CORE.SUCURSALES u
JOIN COAC_CORE.ZONAS_GEOGRAFICAS z ON z.codigo_zona = u.codigo_zona;

CREATE OR REPLACE VIEW COAC_CORE.V_VISITAS_CAMPO AS
SELECT
  v.id_visita,
  v.numero_socio,
  v.csucursal,
  s.codigo_zona,
  z.provincia,
  z.canton,
  z.parroquia,
  s.latitud,
  s.longitud,
  v.codigo_oficial,
  v.fecha_visita,
  v.resultado,
  v.monto_colocado
FROM COAC_CORE.VISITAS_CAMPO v
JOIN COAC_CORE.SOCIOS s ON s.numero_socio = v.numero_socio
JOIN COAC_CORE.ZONAS_GEOGRAFICAS z ON z.codigo_zona = s.codigo_zona;

COMMENT ON TABLE COAC_CORE.V_SOCIOS_CAPTACIONES IS 'Vista de solo lectura: socios y captaciones';
COMMENT ON TABLE COAC_CORE.V_CARTERA_CREDITO IS 'Vista de solo lectura: cartera y componentes de PAR 30';
COMMENT ON TABLE COAC_CORE.V_SUCURSALES IS 'Vista de solo lectura: sucursales y zona INEC';
COMMENT ON TABLE COAC_CORE.V_VISITAS_CAMPO IS 'Vista de solo lectura: visitas de campo';
