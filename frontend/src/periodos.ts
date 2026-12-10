export const PERIODOS = [
  { codigo: "hoy", etiqueta: "Hoy" },
  { codigo: "semana", etiqueta: "Última semana" },
  { codigo: "mes", etiqueta: "Último mes" },
  { codigo: "trimestre", etiqueta: "Último trimestre" },
  { codigo: "anio", etiqueta: "Último año" },
] as const;

export type CodigoPeriodo = (typeof PERIODOS)[number]["codigo"];

function isoLocal(fecha: Date): string {
  const mes = String(fecha.getMonth() + 1).padStart(2, "0");
  const dia = String(fecha.getDate()).padStart(2, "0");
  return `${fecha.getFullYear()}-${mes}-${dia}`;
}

export function rangoPeriodo(codigo: string, hoy = new Date()): { desde: string; hasta: string } {
  const desde = new Date(hoy.getFullYear(), hoy.getMonth(), hoy.getDate());
  const hasta = new Date(desde);
  if (codigo === "semana") {
    desde.setDate(desde.getDate() - 6);
  } else if (codigo === "mes") {
    desde.setMonth(desde.getMonth() - 1);
  } else if (codigo === "trimestre") {
    desde.setMonth(desde.getMonth() - 3);
  } else if (codigo === "anio") {
    desde.setFullYear(desde.getFullYear() - 1);
  }
  return { desde: isoLocal(desde), hasta: isoLocal(hasta) };
}
