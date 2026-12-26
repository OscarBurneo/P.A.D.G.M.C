import { Fragment, useEffect, useMemo, useState, type FormEvent } from "react";
import { ErrorApi, api } from "../api";
import { MENSAJE_CEDULA, MENSAJE_CORREO, cedulaValida, correoValido } from "../cedula";
import { MapaEcuador, type CapasMapa } from "../componentes/MapaEcuador";
import { leerUbicacionActual, type LecturaUbicacion } from "../geolocalizacion";
import { puede, useSesion } from "../sesion";

type Provincia = { codigo: string; nombre: string };
type Canton = { provincia: string; canton: string };
type Catalogo = {
  identificador: string;
  actividades: string[];
  provincias: Provincia[];
  cantones: Canton[];
  nota_territorio: string;
  nota_actividad: string;
};
type Registro = {
  id: string;
  manual: boolean;
  identificador: string;
  nombre: string;
  actividad_economica: string;
  provincia: string;
  canton: string;
  barrio: string;
  cedula?: string;
  correo?: string;
  fecha: string;
  longitud: number;
  latitud: number;
};

const CAPAS: CapasMapa = { densidad: false, registros: false, agencias: true };

export function RegistroSocio() {
  const { cuenta } = useSesion();
  const autorizado = puede(cuenta, "registros.crear");
  const [catalogo, setCatalogo] = useState<Catalogo | null>(null);
  const [identificador, setIdentificador] = useState("");
  const [nombre, setNombre] = useState("");
  const [cedula, setCedula] = useState("");
  const [correo, setCorreo] = useState("");
  const [actividad, setActividad] = useState("");
  const [provincia, setProvincia] = useState("");
  const [canton, setCanton] = useState("");
  const [barrio, setBarrio] = useState("");
  const [marca, setMarca] = useState<{ longitud: number; latitud: number } | null>(null);
  const [ubicacionUsuario, setUbicacionUsuario] = useState<LecturaUbicacion | null>(null);
  const [avisoUbicacion, setAvisoUbicacion] = useState("");
  const [buscandoUbicacion, setBuscandoUbicacion] = useState(false);
  const [errores, setErrores] = useState<Record<string, string>>({});
  const [aviso, setAviso] = useState("");
  const [texto, setTexto] = useState("");
  const [consulta, setConsulta] = useState("");
  const [registros, setRegistros] = useState<Registro[]>([]);
  const [detalle, setDetalle] = useState<Registro | null>(null);
  const [pendiente, setPendiente] = useState<Registro | null>(null);

  useEffect(() => {
    void api<Catalogo>("/api/socios/catalogo")
      .then((respuesta) => {
        setCatalogo(respuesta);
        setIdentificador(respuesta.identificador);
      })
      .catch(() => setCatalogo(null));
  }, []);

  useEffect(() => {
    if (!autorizado) {
      setRegistros([]);
      return;
    }
    const parametro = consulta ? `?texto=${encodeURIComponent(consulta)}` : "";
    void api<{ registros: Registro[] }>(`/api/socios/recientes${parametro}`)
      .then((respuesta) => setRegistros(respuesta.registros ?? []))
      .catch(() => setRegistros([]));
  }, [autorizado, consulta, identificador]);

  const cantones = useMemo(
    () => (catalogo?.cantones ?? []).filter((par) => par.provincia === provincia),
    [catalogo, provincia],
  );
  const codigoProvincia = catalogo?.provincias.find((item) => item.nombre === provincia)?.codigo ?? null;

  function mensaje(campo: string) {
    return errores[campo] ?? "";
  }

  async function aplicarUbicacion(lectura: LecturaUbicacion) {
    setUbicacionUsuario(lectura);
    setMarca({ longitud: lectura.longitud, latitud: lectura.latitud });
    setErrores((actual) => {
      const siguiente = { ...actual };
      delete siguiente.latitud;
      delete siguiente.longitud;
      return siguiente;
    });
    try {
      const respuesta = await api<{ provincia: { codigo: string; nombre: string } | null }>(
        `/api/socios/provincia?latitud=${lectura.latitud}&longitud=${lectura.longitud}`,
      );
      if (respuesta.provincia) {
        setProvincia(respuesta.provincia.nombre);
        setCanton("");
        setAvisoUbicacion(
          `Ubicación aplicada en ${respuesta.provincia.nombre}. Elija el cantón: no hay geometría de cantones.`,
        );
        return;
      }
      setAvisoUbicacion("Ubicación aplicada. El punto no cae en una provincia del catálogo; elija la provincia.");
    } catch {
      setAvisoUbicacion("Ubicación aplicada. No se pudo reconocer la provincia; elíjala en la lista.");
    }
  }

  async function usarMiUbicacion() {
    if (!autorizado || buscandoUbicacion) {
      return;
    }
    setBuscandoUbicacion(true);
    setAvisoUbicacion("");
    try {
      const lectura = await leerUbicacionActual(navigator.geolocation, window.isSecureContext);
      await aplicarUbicacion(lectura);
    } catch (causa) {
      setAvisoUbicacion(causa instanceof Error ? causa.message : "No se pudo obtener la ubicación. Puede marcar el punto en el mapa.");
    } finally {
      setBuscandoUbicacion(false);
    }
  }

  async function guardar(evento: FormEvent) {
    evento.preventDefault();
    if (!autorizado) {
      return;
    }
    setAviso("");
    const locales: Record<string, string> = {};
    if (!cedulaValida(cedula)) {
      locales.cedula = MENSAJE_CEDULA;
    }
    if (!correoValido(correo)) {
      locales.correo = MENSAJE_CORREO;
    }
    if (Object.keys(locales).length > 0) {
      setErrores(locales);
      setAviso("La ficha no se guardó. Corrija los campos indicados.");
      return;
    }
    setErrores({});
    try {
      await api("/api/socios", {
        method: "POST",
        body: JSON.stringify({
          identificador,
          nombre,
          cedula,
          correo,
          actividad_economica: actividad,
          provincia,
          canton,
          barrio,
          latitud: marca?.latitud ?? null,
          longitud: marca?.longitud ?? null,
        }),
      });
      setNombre("");
      setCedula("");
      setCorreo("");
      setBarrio("");
      setMarca(null);
      setDetalle(null);
      setAviso("El registro quedó guardado y entra en el mapa de calor.");
      const nuevo = await api<Catalogo>("/api/socios/catalogo");
      setCatalogo(nuevo);
      setIdentificador(nuevo.identificador);
    } catch (causa) {
      if (causa instanceof ErrorApi) {
        const mapa: Record<string, string> = {};
        for (const error of causa.errores) {
          if (!mapa[error.campo]) {
            mapa[error.campo] = error.mensaje;
          }
        }
        setErrores(mapa);
        setAviso(causa.message);
        return;
      }
      setAviso("No se pudo guardar el registro.");
    }
  }

  async function eliminar() {
    if (!pendiente) {
      return;
    }
    await api(`/api/socios/${pendiente.id}`, { method: "DELETE" });
    setRegistros((actual) => actual.filter((fila) => fila.id !== pendiente.id));
    if (detalle?.id === pendiente.id) {
      setDetalle(null);
    }
    setPendiente(null);
  }

  return (
    <section className="panel ficha-socio-pagina">
      <h1>Registro de potenciales socios</h1>
      {autorizado ? null : (
        <p className="aviso" role="status">
          Necesitas autorización para registrar un potencial socio.
        </p>
      )}
      <p className="nota-capa">{catalogo?.nota_territorio}</p>
      <div className="ficha-socio">
        <form className="formulario" onSubmit={(evento) => void guardar(evento)}>
          <label>
            Identificador
            <input value={identificador} readOnly aria-readonly="true" />
            <small>Identificador provisional</small>
          </label>
          <label>
            Nombre
            <input
              value={nombre}
              maxLength={60}
              required
              disabled={!autorizado}
              aria-invalid={Boolean(mensaje("nombre"))}
              onChange={(evento) => setNombre(evento.target.value)}
            />
          </label>
          {mensaje("nombre") ? <p className="error">{mensaje("nombre")}</p> : null}
          <label>
            Cédula
            <input
              value={cedula}
              inputMode="numeric"
              maxLength={10}
              required
              disabled={!autorizado}
              aria-invalid={Boolean(mensaje("cedula"))}
              onChange={(evento) => setCedula(evento.target.value)}
            />
          </label>
          {mensaje("cedula") ? <p className="error">{mensaje("cedula")}</p> : null}
          <label>
            Correo
            <input
              type="email"
              value={correo}
              required
              disabled={!autorizado}
              aria-invalid={Boolean(mensaje("correo"))}
              onChange={(evento) => setCorreo(evento.target.value)}
            />
          </label>
          {mensaje("correo") ? <p className="error">{mensaje("correo")}</p> : null}
          <label>
            Actividad económica
            <select
              value={actividad}
              required
              disabled={!autorizado}
              aria-invalid={Boolean(mensaje("actividad_economica"))}
              onChange={(evento) => setActividad(evento.target.value)}
            >
              <option value="">Elegir</option>
              {(catalogo?.actividades ?? []).map((valor) => (
                <option key={valor} value={valor}>
                  {valor}
                </option>
              ))}
            </select>
          </label>
          <p className="nota-capa">{catalogo?.nota_actividad}</p>
          {mensaje("actividad_economica") ? <p className="error">{mensaje("actividad_economica")}</p> : null}
          <label>
            Provincia
            <select
              value={provincia}
              required
              disabled={!autorizado}
              aria-invalid={Boolean(mensaje("provincia"))}
              onChange={(evento) => {
                setProvincia(evento.target.value);
                setCanton("");
              }}
            >
              <option value="">Elegir</option>
              {(catalogo?.provincias ?? []).map((item) => (
                <option key={item.codigo} value={item.nombre}>
                  {item.nombre}
                </option>
              ))}
            </select>
          </label>
          {mensaje("provincia") ? <p className="error">{mensaje("provincia")}</p> : null}
          <label>
            Cantón
            <select
              value={canton}
              required
              disabled={!autorizado || !provincia}
              aria-invalid={Boolean(mensaje("canton"))}
              onChange={(evento) => setCanton(evento.target.value)}
            >
              <option value="">Elegir</option>
              {cantones.map((par) => (
                <option key={par.canton} value={par.canton}>
                  {par.canton}
                </option>
              ))}
            </select>
          </label>
          {mensaje("canton") ? <p className="error">{mensaje("canton")}</p> : null}
          <label>
            Barrio
            <input
              value={barrio}
              maxLength={80}
              required
              disabled={!autorizado}
              aria-invalid={Boolean(mensaje("barrio"))}
              onChange={(evento) => setBarrio(evento.target.value)}
            />
          </label>
          {mensaje("barrio") ? <p className="error">{mensaje("barrio")}</p> : null}
          <label>
            Latitud
            <input value={marca ? marca.latitud.toFixed(5) : ""} readOnly aria-readonly="true" />
          </label>
          {mensaje("latitud") ? <p className="error">{mensaje("latitud")}</p> : null}
          <label>
            Longitud
            <input value={marca ? marca.longitud.toFixed(5) : ""} readOnly aria-readonly="true" />
          </label>
          {mensaje("longitud") ? <p className="error">{mensaje("longitud")}</p> : null}
          <button type="button" disabled={!autorizado || buscandoUbicacion} onClick={() => void usarMiUbicacion()}>
            Usar mi ubicación
          </button>
          {avisoUbicacion ? (
            <p className={avisoUbicacion.startsWith("Ubicación aplicada") ? "nota" : "error"} role="status">
              {avisoUbicacion}
            </p>
          ) : null}
          {ubicacionUsuario?.precision != null ? (
            <p className="nota-capa">Precisión aproximada: {Math.round(ubicacionUsuario.precision)} m.</p>
          ) : null}
          <button type="submit" disabled={!autorizado}>
            Guardar registro
          </button>
          {aviso ? <p className="nota">{aviso}</p> : null}
        </form>
        <div>
          <MapaEcuador
            ejemplo={false}
            provincia={codigoProvincia}
            capas={CAPAS}
            celdas={[]}
            marcadorSocio={marca}
            mostrarAviso={false}
            mostrarGeolocalizacion={autorizado}
            ubicacionUsuario={ubicacionUsuario}
            onUbicacion={(lectura) => setUbicacionUsuario(lectura)}
            onErrorUbicacion={setAvisoUbicacion}
            onMarcar={
              autorizado ? (longitud, latitud) => setMarca({ longitud, latitud }) : undefined
            }
          />
          <p className="nota-capa">
            Haga clic en el mapa para marcar la ubicación del socio. El punto azul es su ubicación y el ámbar es la del socio.
          </p>
        </div>
      </div>

      <h2>Registros recientes</h2>
      <form
        className="busqueda-registros"
        onSubmit={(evento) => {
          evento.preventDefault();
          setConsulta(texto.trim());
        }}
      >
        <label>
          Buscar
          <input value={texto} disabled={!autorizado} onChange={(evento) => setTexto(evento.target.value)} />
        </label>
        <button type="submit" disabled={!autorizado}>
          Buscar
        </button>
      </form>
      <div className="tabla-contenedor">
        <table>
          <thead>
            <tr>
              <th>Identificador</th>
              <th>Nombre</th>
              <th>Actividad</th>
              <th>Provincia</th>
              <th>Cantón</th>
              <th>Barrio</th>
              <th>Acciones</th>
            </tr>
          </thead>
          <tbody>
            {registros.map((fila) => (
              <Fragment key={fila.id}>
                <tr>
                  <td>{fila.identificador}</td>
                  <td>{fila.nombre}</td>
                  <td>{fila.actividad_economica}</td>
                  <td>{fila.provincia}</td>
                  <td>{fila.canton}</td>
                  <td>{fila.barrio}</td>
                  <td>
                    <button type="button" aria-expanded={detalle?.id === fila.id} onClick={() => setDetalle(detalle?.id === fila.id ? null : fila)}>
                      Ver detalle
                    </button>
                    {fila.manual ? (
                      <button type="button" className="boton-peligro" onClick={() => setPendiente(fila)}>
                        Eliminar
                      </button>
                    ) : null}
                  </td>
                </tr>
                {detalle?.id === fila.id ? (
                  <tr>
                    <td colSpan={7}>
                      <section className="detalle-registro" aria-label="Detalle del registro">
                        <h2>Detalle del registro</h2>
                        <p>
                          {detalle.identificador} · {detalle.nombre}
                        </p>
                        <p>
                          {detalle.cedula || "Sin cédula"} · {detalle.correo || "Sin correo"}
                        </p>
                        <p>
                          {detalle.actividad_economica} · {detalle.provincia}, {detalle.canton}, {detalle.barrio || "sin barrio"}
                        </p>
                        <p>
                          {detalle.latitud.toFixed(5)}, {detalle.longitud.toFixed(5)} · {detalle.fecha}
                        </p>
                        <button type="button" onClick={() => setDetalle(null)}>
                          Cerrar detalle
                        </button>
                      </section>
                    </td>
                  </tr>
                ) : null}
              </Fragment>
            ))}
          </tbody>
        </table>
      </div>
      {pendiente ? (
        <div className="modal-fondo">
          <div className="panel modal-dialogo" role="dialog" aria-modal="true" aria-label="Confirmar eliminación">
            <p>¿Eliminar el registro {pendiente.identificador}? Esta acción no se deshace.</p>
            <div className="modal-acciones">
              <button type="button" className="boton-peligro" onClick={() => void eliminar()}>
                Confirmar eliminación
              </button>
              <button type="button" onClick={() => setPendiente(null)}>
                Cancelar
              </button>
            </div>
          </div>
        </div>
      ) : null}
    </section>
  );
}
