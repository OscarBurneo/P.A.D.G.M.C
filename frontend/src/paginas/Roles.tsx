import { FormEvent, MouseEvent, useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { api } from "../api";
import { Icono } from "../componentes/Icono";
import { useSesion } from "../sesion";

const ENFOCABLES =
  'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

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
  const [modo, setModo] = useState<"crear" | "editar" | null>(null);
  const [borrando, setBorrando] = useState(false);
  const [nuevo, setNuevo] = useState({ codigo: "", nombre: "", descripcion: "" });
  const [errorModal, setErrorModal] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [clave, setClave] = useState("");
  const dialogoRef = useRef<HTMLDivElement>(null);
  const disparadorRef = useRef<HTMLButtonElement>(null);
  const primerCampoRef = useRef<HTMLInputElement>(null);
  const enviandoRef = useRef(false);
  const esAdmin = cuenta?.rol.codigo === "administrador";
  enviandoRef.current = enviando;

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
    setMensaje("");
  }

  function cerrarModal() {
    if (enviandoRef.current) {
      return;
    }
    setModo(null);
    setErrorModal("");
  }

  function alFondo(evento: MouseEvent<HTMLDivElement>) {
    if (evento.target !== evento.currentTarget) {
      return;
    }
    cerrarModal();
  }

  useLayoutEffect(() => {
    if (!modo) {
      return;
    }
    const boton = disparadorRef.current;
    const dialogo = dialogoRef.current;
    const raiz = document.getElementById("raiz");
    document.body.classList.add("modal-abierto");
    raiz?.setAttribute("inert", "");
    raiz?.setAttribute("aria-hidden", "true");
    primerCampoRef.current?.focus();

    function tecla(evento: KeyboardEvent) {
      if (!dialogo) {
        return;
      }
      if (evento.key === "Escape") {
        evento.preventDefault();
        evento.stopPropagation();
        if (!enviandoRef.current) {
          setModo(null);
          setErrorModal("");
        }
        return;
      }
      if (evento.key !== "Tab") {
        return;
      }
      const enfocables = [...dialogo.querySelectorAll<HTMLElement>(ENFOCABLES)];
      if (enfocables.length === 0) {
        return;
      }
      const primero = enfocables[0];
      const ultimo = enfocables[enfocables.length - 1];
      const activo = document.activeElement;
      if (evento.shiftKey && (activo === primero || !dialogo.contains(activo))) {
        evento.preventDefault();
        ultimo.focus();
      } else if (!evento.shiftKey && (activo === ultimo || !dialogo.contains(activo))) {
        evento.preventDefault();
        primero.focus();
      }
    }

    document.addEventListener("keydown", tecla);
    return () => {
      document.removeEventListener("keydown", tecla);
      document.body.classList.remove("modal-abierto");
      raiz?.removeAttribute("inert");
      raiz?.removeAttribute("aria-hidden");
      boton?.focus();
    };
  }, [modo]);

  function guardarRol(evento: FormEvent) {
    evento.preventDefault();
    if (enviandoRef.current) {
      return;
    }
    if (!nuevo.descripcion.trim()) {
      setErrorModal("La descripción del rol es obligatoria.");
      return;
    }
    if (nuevo.descripcion.trim().length > 500) {
      setErrorModal("La descripción admite como máximo 500 caracteres.");
      return;
    }
    setEnviando(true);
    setErrorModal("");
    const peticion =
      modo === "crear"
        ? api("/api/roles", {
            method: "POST",
            body: JSON.stringify({ ...nuevo, permisos: ["sesion.cerrar"] }),
          })
        : api(`/api/roles/${nuevo.codigo}`, {
            method: "PATCH",
            body: JSON.stringify({ nombre: nuevo.nombre, descripcion: nuevo.descripcion }),
          });
    void peticion
      .then(() => {
        setModo(null);
        setMensaje(modo === "crear" ? "Rol creado." : "Rol actualizado.");
        return cargar();
      })
      .catch((causa: unknown) => setErrorModal(causa instanceof Error ? causa.message : "No se pudo guardar el rol."))
      .finally(() => setEnviando(false));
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
          ref={disparadorRef}
          onClick={() => {
            setNuevo({ codigo: "", nombre: "", descripcion: "" });
            setErrorModal("");
            setModo("crear");
          }}
        >
          Crear rol
        </button>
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
                setErrorModal("");
                setModo("editar");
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
      {modo
        ? createPortal(
            <div className="modal-fondo" onClick={alFondo}>
              <div
                className="panel modal-dialogo"
                role="dialog"
                aria-modal="true"
                aria-labelledby="titulo-rol"
                ref={dialogoRef}
                onClick={(evento) => evento.stopPropagation()}
              >
                <div className="modal-cabecera">
                  <h2 id="titulo-rol">{modo === "crear" ? "Nuevo rol" : "Editar rol"}</h2>
                  <button type="button" className="modal-cerrar" aria-label="Cerrar" onClick={cerrarModal} disabled={enviando}>
                    <Icono nombre="cerrar" />
                  </button>
                </div>
                <form className="formulario" onSubmit={guardarRol}>
                  {modo === "crear" ? (
                    <label>
                      Código
                      <input
                        ref={primerCampoRef}
                        value={nuevo.codigo}
                        onChange={(evento) => setNuevo({ ...nuevo, codigo: evento.target.value })}
                        required
                        disabled={enviando}
                      />
                    </label>
                  ) : null}
                  <label>
                    Nombre
                    <input
                      ref={modo === "editar" ? primerCampoRef : undefined}
                      value={nuevo.nombre}
                      onChange={(evento) => setNuevo({ ...nuevo, nombre: evento.target.value })}
                      required
                      disabled={enviando}
                    />
                  </label>
                  <label>
                    Descripción
                    <input
                      value={nuevo.descripcion}
                      maxLength={500}
                      onChange={(evento) => setNuevo({ ...nuevo, descripcion: evento.target.value })}
                      disabled={enviando}
                    />
                  </label>
                  {errorModal ? (
                    <p className="error" role="alert">
                      {errorModal}
                    </p>
                  ) : null}
                  <div className="modal-acciones">
                    <button type="button" className="secundario" onClick={cerrarModal} disabled={enviando}>
                      Cancelar
                    </button>
                    <button type="submit" disabled={enviando}>
                      {modo === "crear" ? "Crear rol" : "Guardar cambios"}
                    </button>
                  </div>
                </form>
              </div>
            </div>,
            document.body,
          )
        : null}
    </section>
  );
}
