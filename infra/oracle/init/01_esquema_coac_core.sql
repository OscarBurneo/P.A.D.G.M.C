-- HU-84 / PDGMC-101. Esquema simulado COAC_CORE en Oracle Free.
-- Los scripts de /container-entrypoint-initdb.d corren como SYS en CDB$ROOT.
-- APP_USER=COAC_CORE crea el usuario de aplicación en FREEPDB1.

ALTER SESSION SET CONTAINER = FREEPDB1;

GRANT CONNECT, RESOURCE, CREATE VIEW, CREATE SESSION TO COAC_CORE;
ALTER USER COAC_CORE QUOTA UNLIMITED ON USERS;
ALTER USER COAC_CORE DEFAULT TABLESPACE USERS;

CREATE TABLE COAC_CORE.ZONAS_GEOGRAFICAS (
  codigo_zona            VARCHAR2(16)  NOT NULL,
  provincia              VARCHAR2(80)  NOT NULL,
  canton                 VARCHAR2(80)  NOT NULL,
  parroquia              VARCHAR2(80)  NOT NULL,
  poblacion_inec         NUMBER(10)    NOT NULL,
  hogares_negocios_inec  NUMBER(10)    NOT NULL,
  latitud_centroide      NUMBER(10,6)  NOT NULL,
  longitud_centroide     NUMBER(10,6)  NOT NULL,
  CONSTRAINT pk_zonas_geograficas PRIMARY KEY (codigo_zona)
);

CREATE TABLE COAC_CORE.SUCURSALES (
  csucursal       VARCHAR2(16)  NOT NULL,
  nombre_agencia  VARCHAR2(120) NOT NULL,
  codigo_zona     VARCHAR2(16)  NOT NULL,
  latitud         NUMBER(10,6)  NOT NULL,
  longitud        NUMBER(10,6)  NOT NULL,
  CONSTRAINT pk_sucursales PRIMARY KEY (csucursal),
  CONSTRAINT fk_sucursales_zona FOREIGN KEY (codigo_zona)
    REFERENCES COAC_CORE.ZONAS_GEOGRAFICAS (codigo_zona)
);

CREATE TABLE COAC_CORE.SOCIOS (
  numero_socio          VARCHAR2(16)  NOT NULL,
  codigo_zona           VARCHAR2(16)  NOT NULL,
  latitud               NUMBER(10,6)  NOT NULL,
  longitud              NUMBER(10,6)  NOT NULL,
  genero                VARCHAR2(16)  NOT NULL,
  fecha_nacimiento      DATE          NOT NULL,
  etnia                 VARCHAR2(40)  NOT NULL,
  nivel_instruccion     VARCHAR2(40)  NOT NULL,
  cabeza_hogar          CHAR(1)       NOT NULL,
  recibio_capacitacion  CHAR(1)       NOT NULL,
  CONSTRAINT pk_socios PRIMARY KEY (numero_socio),
  CONSTRAINT fk_socios_zona FOREIGN KEY (codigo_zona)
    REFERENCES COAC_CORE.ZONAS_GEOGRAFICAS (codigo_zona),
  CONSTRAINT ck_socios_cabeza CHECK (cabeza_hogar IN ('S', 'N')),
  CONSTRAINT ck_socios_capacitacion CHECK (recibio_capacitacion IN ('S', 'N'))
);

CREATE TABLE COAC_CORE.CUENTAS_AHORRO (
  id_cuenta       VARCHAR2(20)  NOT NULL,
  numero_socio    VARCHAR2(16)  NOT NULL,
  csucursal       VARCHAR2(16)  NOT NULL,
  estado_cuenta   VARCHAR2(20)  NOT NULL,
  saldo_contable  NUMBER(14,2)  NOT NULL,
  fecha_corte     DATE          NOT NULL,
  CONSTRAINT pk_cuentas_ahorro PRIMARY KEY (id_cuenta),
  CONSTRAINT fk_ahorros_socio FOREIGN KEY (numero_socio)
    REFERENCES COAC_CORE.SOCIOS (numero_socio),
  CONSTRAINT fk_ahorros_sucursal FOREIGN KEY (csucursal)
    REFERENCES COAC_CORE.SUCURSALES (csucursal)
);

CREATE TABLE COAC_CORE.DPF (
  id_dpf       VARCHAR2(20)  NOT NULL,
  numero_socio VARCHAR2(16)  NOT NULL,
  csucursal    VARCHAR2(16)  NOT NULL,
  monto        NUMBER(14,2)  NOT NULL,
  estado       VARCHAR2(20)  NOT NULL,
  fecha_corte  DATE          NOT NULL,
  CONSTRAINT pk_dpf PRIMARY KEY (id_dpf),
  CONSTRAINT fk_dpf_socio FOREIGN KEY (numero_socio)
    REFERENCES COAC_CORE.SOCIOS (numero_socio),
  CONSTRAINT fk_dpf_sucursal FOREIGN KEY (csucursal)
    REFERENCES COAC_CORE.SUCURSALES (csucursal)
);

CREATE TABLE COAC_CORE.CARTERA_CREDITO (
  id_credito      VARCHAR2(20)  NOT NULL,
  numero_socio    VARCHAR2(16)  NOT NULL,
  csucursal       VARCHAR2(16)  NOT NULL,
  tipo_credito    VARCHAR2(40)  NOT NULL,
  saldo_cartera   NUMBER(14,2)  NOT NULL,
  saldo_vencido   NUMBER(14,2)  NOT NULL,
  saldo_ndi       NUMBER(14,2)  NOT NULL,
  dias_mora       NUMBER(6)     NOT NULL,
  provision       NUMBER(14,2)  NOT NULL,
  estado_credito  VARCHAR2(20)  NOT NULL,
  fecha_corte     DATE          NOT NULL,
  CONSTRAINT pk_cartera_credito PRIMARY KEY (id_credito),
  CONSTRAINT fk_cartera_socio FOREIGN KEY (numero_socio)
    REFERENCES COAC_CORE.SOCIOS (numero_socio),
  CONSTRAINT fk_cartera_sucursal FOREIGN KEY (csucursal)
    REFERENCES COAC_CORE.SUCURSALES (csucursal),
  CONSTRAINT ck_cartera_saldos CHECK (
    saldo_cartera >= 0 AND saldo_vencido >= 0 AND saldo_ndi >= 0
    AND saldo_vencido + saldo_ndi <= saldo_cartera
  )
);

CREATE TABLE COAC_CORE.VISITAS_CAMPO (
  id_visita       VARCHAR2(20)  NOT NULL,
  numero_socio    VARCHAR2(16)  NOT NULL,
  csucursal       VARCHAR2(16)  NOT NULL,
  codigo_oficial  VARCHAR2(16)  NOT NULL,
  fecha_visita    DATE          NOT NULL,
  resultado       VARCHAR2(40)  NOT NULL,
  monto_colocado  NUMBER(14,2)  NOT NULL,
  CONSTRAINT pk_visitas_campo PRIMARY KEY (id_visita),
  CONSTRAINT fk_visitas_socio FOREIGN KEY (numero_socio)
    REFERENCES COAC_CORE.SOCIOS (numero_socio),
  CONSTRAINT fk_visitas_sucursal FOREIGN KEY (csucursal)
    REFERENCES COAC_CORE.SUCURSALES (csucursal)
);

CREATE INDEX COAC_CORE.ix_socios_zona ON COAC_CORE.SOCIOS (codigo_zona);
CREATE INDEX COAC_CORE.ix_ahorros_socio ON COAC_CORE.CUENTAS_AHORRO (numero_socio);
CREATE INDEX COAC_CORE.ix_dpf_socio ON COAC_CORE.DPF (numero_socio);
CREATE INDEX COAC_CORE.ix_cartera_socio ON COAC_CORE.CARTERA_CREDITO (numero_socio);
CREATE INDEX COAC_CORE.ix_visitas_socio ON COAC_CORE.VISITAS_CAMPO (numero_socio);
