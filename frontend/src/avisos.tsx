import { Icono, type NombreIcono } from "./componentes/Icono";

export type Aviso = {
  id: string;
  nivel: string;
  texto: string;
  titulo: string;
  mensaje: string;
  fecha: string;
  tipo: string;
  leida: boolean;
};

const CLAVE = "padgmc-avisos-leidos";

export function leerLeidos(): Set<string> {
  try {
    const crudo = localStorage.getItem(CLAVE);
    const lista: unknown = crudo ? JSON.parse(crudo) : [];
    if (!Array.isArray(lista)) {
      return new Set();
    }
    return new Set(lista.filter((item): item is string => typeof item === "string"));
  } catch {
    return new Set();
  }
}

export function guardarLeido(id: string, leida: boolean) {
  const actual = leerLeidos();
  if (leida) {
    actual.add(id);
  } else {
    actual.delete(id);
  }
  localStorage.setItem(CLAVE, JSON.stringify([...actual]));
}

export function iconoDeAviso(tipo: string): NombreIcono {
  if (tipo === "error") {
    return "calidad";
  }
  if (tipo === "exito") {
    return "check";
  }
  return "campana";
}

export function aplicarLeidas(avisos: Aviso[]): Aviso[] {
  const leidos = leerLeidos();
  return avisos.map((aviso) => ({ ...aviso, leida: leidos.has(aviso.id) }));
}

function fechaLegible(iso: string): string {
  const fecha = new Date(iso);
  if (Number.isNaN(fecha.getTime())) {
    return iso;
  }
  return fecha.toLocaleString("es-EC", { dateStyle: "medium", timeStyle: "short" });
}

export function TarjetaAviso({ aviso, onLeida }: { aviso: Aviso; onLeida: (id: string, leida: boolean) => void }) {
  return (
    <button
      type="button"
      className={aviso.leida ? "tarjeta-aviso leida" : "tarjeta-aviso"}
      aria-pressed={aviso.leida}
      onClick={() => onLeida(aviso.id, !aviso.leida)}
    >
      <Icono nombre={iconoDeAviso(aviso.tipo || aviso.nivel)} />
      <span>
        <strong>{aviso.titulo}</strong>
        <span>{aviso.mensaje || aviso.texto}</span>
        <small>
          {fechaLegible(aviso.fecha)} · {aviso.leida ? "Leída" : "No leída"}
        </small>
      </span>
    </button>
  );
}
