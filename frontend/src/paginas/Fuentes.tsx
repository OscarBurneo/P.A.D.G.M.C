import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import { cargarTerritorio, invalidarTerritorio, type Territorio } from "../cobertura";
import { Icono } from "../componentes/Icono";
import { SincronizarOracle } from "../componentes/SincronizarOracle";
import { formatoEntero } from "../formato";

type LoteFuente = {
  id: string;
  nombre: string;
  creado_en: string;
  estado: string;
  estado_codigo: string;
  validos: number;
  rechazadas: number;
  cuenta_en_analisis: boolean;
};

const PASOS = [
  ["Ingreso", "CSV y formularios"],
  ["Normalización", "Formatos y duplicados"],
  ["Geocodificación", "Coordenadas válidas"],
  ["Modelo", "Índice de oportunidad"],
] as const;

function claseEstado(codigo: string) {
  if (codigo === "completado") {
    return undefined;
  }
  if (codigo === "finalizado_con_errores") {
    return "review";
  }
  return "neutro";
}

export function Fuentes() {
  const navigate = useNavigate();
  const [territorio, setTerritorio] = useState<Territorio | null>(null);
  const [notaImportacion, setNotaImportacion] = useState("");
  const [lotes, setLotes] = useState(0);
  const [filas, setFilas] = useState<LoteFuente[]>([]);
  const [consultaLotes, setConsultaLotes] = useState(true);
  const [error, setError] = useState("");
  const [mensaje, setMensaje] = useState("");
  const [lotesAbiertos, setLotesAbiertos] = useState(false);

  async function cargar() {
    invalidarTerritorio();
    const [cobertura, importaciones] = await Promise.all([
      cargarTerritorio(),
      api<{ nota: string; lotes: LoteFuente[] }>("/api/importaciones")
        .then((respuesta) => ({ ...respuesta, disponible: true }))
        .catch(() => ({
          nota: "La consulta de lotes no está disponible para este rol.",
          lotes: [] as LoteFuente[],
          disponible: false,
        })),
    ]);
    setTerritorio(cobertura);
    setNotaImportacion(importaciones.nota);
    setConsultaLotes(importaciones.disponible);
    setLotes(importaciones.lotes.length);
    setFilas(
      [...importaciones.lotes].sort(
        (a, b) => b.creado_en.localeCompare(a.creado_en) || b.id.localeCompare(a.id),
      ),
    );
  }

  useEffect(() => {
    void cargar().catch((causa: unknown) => setError(causa instanceof Error ? causa.message : "No se pudieron leer las fuentes."));
  }, []);

  const fuente = territorio?.fuente;
  const hayLotes = consultaLotes && filas.length > 0;

  return (
    <div className="sources-layout">
      {error ? <p className="error">{error}</p> : null}
      {mensaje ? <p className="ok">{mensaje}</p> : null}
      <section className="lineage panel">
        <div className="panel-title">
          <div>
            <span>Linaje</span>
            <h2>Recorrido de cada dato</h2>
          </div>
          <button
            type="button"
            onClick={() => {
              setMensaje("");
              void cargar()
                .then(() => setMensaje("Consulta actualizada. No hay un proceso de sincronización de lotes."))
                .catch((causa: unknown) => setError(causa instanceof Error ? causa.message : "No se pudo actualizar."));
            }}
          >
            Actualizar <Icono nombre="flecha" />
          </button>
        </div>
        <p className="nota-inline">
          {lotes === 0
            ? "Este recorrido es el proceso previsto. Todavía no hay lotes de socios que lo alimenten."
            : "Los lotes publicados alimentan la validación y el índice. Retirar un lote lo saca del análisis y conserva el archivo."}
        </p>
        <div className="flow">
          {PASOS.map(([titulo, detalle], indice) => (
            <div key={titulo}>
              <span>{String(indice + 1).padStart(2, "0")}</span>
              <b>{titulo}</b>
              <small>{detalle}</small>
            </div>
          ))}
        </div>
      </section>
      <SincronizarOracle onSincronizado={() => void cargar()} />
      <section className="source-stack">
        <article className="source-card">
          <div className="source-mark">Geo</div>
          <div>
            <span>Límites provinciales</span>
            <h2>{fuente?.nombre ?? "Cargando la ficha…"}</h2>
            {fuente ? (
              <>
                <p>Licencia {fuente.licencia}. La API no entrega un porcentaje de calidad para esta fuente.</p>
                <p>{fuente.cita}</p>
                <p className="enlaces-fuente">
                  <a href={fuente.url} target="_blank" rel="noreferrer">
                    Archivo de origen
                  </a>
                  {" · "}
                  <a href={fuente.doi} target="_blank" rel="noreferrer">
                    Publicación
                  </a>
                  {" · "}
                  <a href={fuente.licencia_url} target="_blank" rel="noreferrer">
                    Licencia
                  </a>
                </p>
              </>
            ) : (
              <p className="estado">Cargando la ficha de la fuente…</p>
            )}
          </div>
          <mark>Disponible</mark>
        </article>
        <article className="source-card">
          {hayLotes ? (
            <button
              type="button"
              className="boton-chevron"
              aria-expanded={lotesAbiertos}
              aria-controls="tabla-lotes-importados"
              aria-label={lotesAbiertos ? "Ocultar lotes" : "Mostrar lotes"}
              onClick={() => setLotesAbiertos((abierto) => !abierto)}
            >
              <svg viewBox="0 0 24 24" className="icono" aria-hidden="true">
                <path d="M6 9l6 6 6-6" />
              </svg>
            </button>
          ) : null}
          <div className="source-mark vacio">—</div>
          <div>
            <span>Registros de socios</span>
            <h2>{lotes === 0 ? "Sin lotes" : `${lotes} lotes`}</h2>
            <p>{notaImportacion || "Todavía no hay un archivo de socios cargado."}</p>
            <p>{lotes === 0 ? "0 lotes en el servidor." : `${lotes} lotes en el servidor.`}</p>
          </div>
          <mark className="review">Sin registros</mark>
        </article>
      </section>
      {hayLotes ? (
        <section id="tabla-lotes-importados" className="panel" aria-label="Lotes importados" hidden={!lotesAbiertos}>
          <div className="tabla-contenedor">
            <table>
              <caption>Lotes importados</caption>
              <thead>
                <tr>
                  <th>Identificador</th>
                  <th>Archivo</th>
                  <th>Fecha</th>
                  <th>Estado</th>
                  <th>Filas válidas</th>
                  <th>Filas rechazadas</th>
                  <th>Cuenta en el análisis</th>
                  <th>
                    <span className="sr">Acción</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {filas.map((lote) => (
                  <tr key={lote.id}>
                    <td>
                      <span title={lote.id}>{lote.id.slice(0, 8)}</span>
                    </td>
                    <td>{lote.nombre}</td>
                    <td>{new Date(lote.creado_en).toLocaleString("es-EC")}</td>
                    <td>
                      <mark className={claseEstado(lote.estado_codigo)}>{lote.estado}</mark>
                    </td>
                    <td>{formatoEntero(lote.validos)}</td>
                    <td>{formatoEntero(lote.rechazadas)}</td>
                    <td>
                      <mark className={lote.cuenta_en_analisis ? undefined : "neutro"}>
                        {lote.cuenta_en_analisis ? "Sí" : "No"}
                      </mark>
                    </td>
                    <td>
                      <button
                        type="button"
                        className="boton-ambar"
                        onClick={() => navigate(`/importar?lote=${encodeURIComponent(lote.id)}`)}
                      >
                        Ver detalle
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ) : null}
    </div>
  );
}
