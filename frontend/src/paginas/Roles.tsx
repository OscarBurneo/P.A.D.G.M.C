import { useEffect, useState } from "react";
import { api } from "../api";
import { useSesion } from "../sesion";

type Permiso = { codigo: string; nombre: string; descripcion: string; modulo: string };
type Rol = { codigo: string; nombre: string; descripcion: string; permisos: string[] };
type Respuesta = {
  estado_aprobacion: string;
  nota: string;
  matriz: { version: string; estado_aprobacion: string } | null;
  roles: Rol[];
};

export function Roles() {
  const { cuenta, recargar } = useSesion();
  const [roles, setRoles] = useState<Rol[]>([]);
  const [permisos, setPermisos] = useState<Permiso[]>([]);
  const [version, setVersion] = useState("");
  const [seleccion, setSeleccion] = useState("usuario");
  const [marcados, setMarcados] = useState<string[]>([]);
  const [mensaje, setMensaje] = useState("");
  const [error, setError] = useState("");
  const [creando, setCreando] = useState(false);
  const [editando, setEditando] = useState(false);
  const [borrando, setBorrando] = useState(false);
  const [nuevo, setNuevo] = useState({ codigo: "", nombre: "", descripcion: "" });
  const [clave, setClave] = useState("");
  const esAdmin = cuenta?.rol.codigo === "administrador";

  async function cargar() {
    const [catalogoRoles, catalogoPermisos] = await Promise.all([
      api<Respuesta>("/api/roles"),
      api<{ permisos: Permiso[] }>("/api/permisos"),
    ]);
    setRoles(catalogoRoles.roles);
    setVersion(catalogoRoles.matriz?.version ?? "");
    setPermisos(catalogoPermisos.permisos);
    const rol = catalogoRoles.roles.find((item) => item.codigo === seleccion) ?? catalogoRoles.roles[0];
    if (rol) {
      setSeleccion(rol.codigo);
      setMarcados(rol.permisos);
    }
  }

  useEffect(() => {
    void cargar().catch((causa: unknown) => setError(causa instanceof Error ? causa.message : "Error"));
  }, []);

  function elegir(codigo: string) {
    setSeleccion(codigo);
    setMarcados(roles.find((rol) => rol.codigo === codigo)?.permisos ?? []);
    setEditando(false);
    setMensaje("");
  }

  const rolActual = roles.find((rol) => rol.codigo === seleccion);

  function alternar(codigo: string) {
    setMarcados((actual) =>
      actual.includes(codigo) ? actual.filter((item) => item !== codigo) : [...actual, codigo],
    );
  }

  async function guardar() {
    setError("");
    setMensaje("");
    try {
      await api(`/api/roles/${seleccion}/permisos`, {
        method: "PUT",
        body: JSON.stringify({ permisos: marcados }),
      });
      setMensaje("Permisos guardados. Aplican en la siguiente solicitud y siguen pendientes de aprobación.");
      await cargar();
      await recargar();
    } catch (causa) {
      setError(causa instanceof Error ? causa.message : "No se pudieron guardar los permisos.");
    }
  }

  return (
    <section className="hoja">
      <p className="aviso">
        Matriz {version || "sin versión"}. Propuesta por rol, sin excepciones por cuenta. Estado: pendiente de aprobación (P-02, P-09).
      </p>
      {error ? <p className="error" role="alert">{error}</p> : null}
      {mensaje ? <p className="ok">{mensaje}</p> : null}
      {esAdmin ? (
        <button
          type="button"
          className="boton-ambar"
          onClick={() => {
            setNuevo({ codigo: "", nombre: "", descripcion: "" });
            setCreando(true);
            setEditando(false);
          }}
        >
          Crear rol
        </button>
      ) : null}
      {creando ? (
        <form
          className="panel"
          onSubmit={(evento) => {
            evento.preventDefault();
            void api("/api/roles", {
              method: "POST",
              body: JSON.stringify({ ...nuevo, permisos: ["sesion.cerrar"] }),
            }).then(() => {
              setCreando(false);
              return cargar();
            }).catch((causa: unknown) => setError(causa instanceof Error ? causa.message : "No se pudo crear el rol."));
          }}
        >
          <h2>Nuevo rol</h2>
          <label>Código<input value={nuevo.codigo} onChange={(evento) => setNuevo({ ...nuevo, codigo: evento.target.value })} required /></label>
          <label>Nombre<input value={nuevo.nombre} onChange={(evento) => setNuevo({ ...nuevo, nombre: evento.target.value })} required /></label>
          <label>Descripción<input value={nuevo.descripcion} onChange={(evento) => setNuevo({ ...nuevo, descripcion: evento.target.value })} /></label>
          <button type="submit" className="boton-ambar">
            Guardar rol
          </button>
          <button type="button" className="boton-ambar" onClick={() => setCreando(false)}>
            Cancelar
          </button>
        </form>
      ) : null}
      {editando && rolActual ? (
        <form
          className="panel"
          aria-label="Editar rol"
          onSubmit={(evento) => {
            evento.preventDefault();
            setError("");
            void api(`/api/roles/${rolActual.codigo}`, {
              method: "PATCH",
              body: JSON.stringify({ nombre: nuevo.nombre, descripcion: nuevo.descripcion }),
            })
              .then(() => {
                setEditando(false);
                setMensaje("Rol actualizado.");
                return cargar();
              })
              .catch((causa: unknown) => setError(causa instanceof Error ? causa.message : "No se pudo editar el rol."));
          }}
        >
          <h2>Editar rol</h2>
          <label>
            Nombre
            <input value={nuevo.nombre} onChange={(evento) => setNuevo({ ...nuevo, nombre: evento.target.value })} required />
          </label>
          <label>
            Descripción
            <input
              value={nuevo.descripcion}
              onChange={(evento) => setNuevo({ ...nuevo, descripcion: evento.target.value })}
            />
          </label>
          <button type="submit" className="boton-ambar">
            Guardar cambios
          </button>
          <button type="button" className="boton-ambar" onClick={() => setEditando(false)}>
            Cancelar
          </button>
        </form>
      ) : null}
      <div className="dos-columnas">
        <div className="lista-roles">
          {roles.map((rol) => (
            <button
              key={rol.codigo}
              type="button"
              aria-pressed={rol.codigo === seleccion}
              className={rol.codigo === seleccion ? "activo" : "secundario"}
              onClick={() => elegir(rol.codigo)}
            >
              <strong>{rol.nombre}</strong>
              <span>{rol.descripcion}</span>
            </button>
          ))}
        </div>
        <fieldset>
          <legend>Permisos de {seleccion}</legend>
          {permisos.map((permiso) => (
            <label key={permiso.codigo} className="check">
              <input
                type="checkbox"
                checked={marcados.includes(permiso.codigo)}
                onChange={() => alternar(permiso.codigo)}
              />
              <span>
                <strong>{permiso.nombre}</strong>
                <small>{permiso.descripcion}</small>
              </span>
            </label>
          ))}
          <button type="button" className="boton-ambar" onClick={() => void guardar()}>
            Guardar permisos
          </button>
          {esAdmin && rolActual ? (
            <button
              type="button"
              className="boton-ambar"
              onClick={() => {
                setNuevo({ codigo: rolActual.codigo, nombre: rolActual.nombre, descripcion: rolActual.descripcion });
                setEditando(true);
                setCreando(false);
              }}
            >
              Editar
            </button>
          ) : null}
          {esAdmin && seleccion !== "administrador" ? (
            <button type="button" className="boton-ambar" onClick={() => setBorrando(true)}>
              Eliminar rol
            </button>
          ) : null}
        </fieldset>
        {borrando ? (
          <form
            onSubmit={(evento) => {
              evento.preventDefault();
              void api(`/api/roles/${seleccion}/eliminar`, {
                method: "POST",
                body: JSON.stringify({ contrasena: clave }),
              }).then(() => {
                setBorrando(false);
                setClave("");
                return cargar();
              }).catch((causa: unknown) => setError(causa instanceof Error ? causa.message : "No se pudo eliminar el rol."));
            }}
          >
            <p role="alert">Eliminar «{seleccion}» no se puede deshacer. Confirme su contraseña.</p>
            <label>
              Contraseña
              <input type="password" value={clave} onChange={(evento) => setClave(evento.target.value)} required />
            </label>
            <button type="submit" className="boton-ambar">
              Confirmar eliminación
            </button>
          </form>
        ) : null}
      </div>
    </section>
  );
}
