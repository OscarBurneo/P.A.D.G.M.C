import type { NombreIcono } from "./componentes/Icono";

export type Capitulo = {
  a: string;
  n: string;
  texto: string;
  titulo: string;
  nota: string;
  permiso: string | readonly string[] | null;
  icono: NombreIcono;
  fin?: boolean;
};

export type PaginaExtra = {
  a: string;
  texto: string;
  titulo: string;
  nota: string;
  permiso: string | readonly string[] | null;
  icono: NombreIcono;
};

/** Capítulos del atlas. El número de cada capítulo no cambia al reordenarlos ni si el rol oculta alguno. */
export const CAPITULOS: Capitulo[] = [
  {
    a: "/",
    n: "01",
    texto: "Resumen",
    titulo: "Pulso territorial",
    nota: "Dashboard de inicio: una lectura de los registros por territorio, agencia y periodo.",
    permiso: null,
    icono: "resumen",
    fin: true,
  },
  {
    a: "/mapa",
    n: "02",
    texto: "Mapa geoespacial",
    titulo: "Atlas vivo",
    nota: "Capas de densidad, presencia comercial y focos de expansión sobre el territorio.",
    permiso: "mapas.ver",
    icono: "mapa",
  },
  {
    a: "/registro-socio",
    n: "03",
    texto: "Registrar socio",
    titulo: "Registro de potenciales socios",
    nota: "Ficha de un potencial socio, con la ubicación marcada en el mapa.",
    permiso: null,
    icono: "personas",
  },
  {
    a: "/oportunidades",
    n: "04",
    texto: "Oportunidades",
    titulo: "Escalera de prioridad",
    nota: "Zonas ordenadas por potencial, crecimiento y capacidad de captación.",
    permiso: "mapas.ver",
    icono: "oportunidad",
  },
  {
    a: "/importar",
    n: "05",
    texto: "Importar datos",
    titulo: "Laboratorio CSV",
    nota: "Inspecciona columnas, detecta inconsistencias y prepara lotes para análisis.",
    permiso: "importaciones.cargar",
    icono: "importar",
  },
  {
    a: "/fuentes",
    n: "06",
    texto: "Fuentes de datos",
    titulo: "Trazabilidad",
    nota: "Origen, calidad y transformación de cada conjunto de información.",
    permiso: "importaciones.cargar",
    icono: "fuentes",
  },
  {
    a: "/usuarios",
    n: "07",
    texto: "Usuarios y roles",
    titulo: "Usuarios y roles",
    nota: "Cuentas, roles y permisos en una sola pantalla. Los permisos siguen siendo por rol.",
    permiso: ["usuarios.leer", "roles.leer"],
    icono: "usuarios",
  },
];

export const EXTRAS: PaginaExtra[] = [
  {
    a: "/auditoria",
    texto: "Auditoría",
    titulo: "Registro de acciones",
    nota: "Eventos de solo inserción. La aplicación no puede modificarlos ni borrarlos.",
    permiso: "auditoria.leer",
    icono: "auditoria",
  },
  {
    a: "/parametros",
    texto: "Parámetros",
    titulo: "Configuración",
    nota: "Valores propuestos de sesión, hash y provincias con agencia.",
    permiso: "parametros.leer",
    icono: "config",
  },
  {
    a: "/ayuda",
    texto: "Ayuda",
    titulo: "Centro de ayuda",
    nota: "Cómo recorrer el atlas, la bitácora y la vista de ejemplo.",
    permiso: null,
    icono: "ayuda",
  },
];

export const NOTAS_BITACORA: Record<string, string> = {
  "/": "El ranking usa el índice de concentración de los lotes publicados. El corredor, las señales y el índice de expansión siguen en ejemplo.",
  "/mapa": "La capa de calor agrupa los registros publicados. Sin un lote completado esa capa queda vacía. Las agencias salen de la cobertura configurada.",
  "/oportunidades": "El índice de expansión sigue siendo ilustrativo. El ranking del resumen ya ordena provincias con registros publicados.",
  "/importar": "CSV o XLSX según el contrato propuesto. El flujo es seleccionar, mapear, validar y publicar. También puede sincronizar las vistas de Oracle. Cancelar vale antes de procesar; retirar conserva el archivo.",
  "/fuentes": "Cada lote conserva su archivo. Los límites provinciales tienen ficha de fuente. Oracle se sincroniza desde esta pantalla o desde Importar.",
  "/registro-socio": "El identificador es provisional. La cédula se valida con el dígito verificador y el correo es obligatorio. El barrio es texto libre. El punto se contrasta con la provincia porque no hay contorno de cantón.",
  "/usuarios": "Editar abre la ficha de la cuenta y sus permisos. Un administrador no cambia de rol ni admite un ajuste. La última cuenta administradora activa no se desactiva.",
  "/auditoria": "Las acciones de cuentas, roles, cobertura e importación quedan en este registro inmutable.",
  "/parametros": "La lista de provincias con agencia es configuración real. El resto de valores sigue pendiente de aprobación.",
  "/ayuda": "Esta guía no modifica datos de la cooperativa.",
};
