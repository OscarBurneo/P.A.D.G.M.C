import { useEffect, useState } from "react";
import { api } from "../api";
import { formatoEntero } from "../formato";
import { Icono } from "./Icono";

type Conteos = {
  socios_leidos?: number;
  socios_insertados?: number;
  socios_actualizados?: number;
  sucursales?: number;
  zonas?: number;
  cartera?: number;
  visitas?: number;
  sincronizados?: number;
  actualizados?: number;
};

type LoteOracle = {
  id: string;
  actor?: string | null;
  fecha: string;
  estado: string;
  estado_codigo: string;
  conteos: Conteos;
  mensaje?: string | null;
  sincronizados: number;
  actualizados: number;
};

type EstadoOracle = {
  configurado: boolean;
  mensaje: string;
  ultimo: LoteOracle | null;
  historial: LoteOracle[];
};

export function SincronizarOracle({ onSincronizado }: { onSincronizado?: () => void }) {
  const [estado, setEstado] = useState<EstadoOracle | null>(null);
  const [error, setError] = useState("");
  const [ocupado, setOcupado] = useState(false);

  async function consultar() {
    const respuesta = await api<EstadoOracle>("/api/sincronizacion/oracle");
    setEstado(respuesta);
    return respuesta;
  }

  useEffect(() => {
    void consultar().catch((causa: unknown) => {
      setError(causa instanceof Error ? causa.message : "No se pudo consultar la sincronización con Oracle.");
    });
  }, []);

  async function sincronizar() {
    setOcupado(true);
    setError("");
    try {
      await api<LoteOracle>("/api/sincronizacion/oracle", { method: "POST" });
      await consultar();
      onSincronizado?.();
    } catch (causa: unknown) {
      setError(causa instanceof Error ? causa.message : "No se pudo sincronizar desde Oracle.");
      try {
        await consultar();
      } catch {
        /* El mensaje de la sincronización ya quedó visible. */
      }
    } finally {
      setOcupado(false);
    }
  }

  const ultimo = estado?.ultimo;
  const conteos = ultimo?.conteos ?? {};

  return (
    <section className="panel oracle-sync" aria-label="Sincronización desde Oracle">
      <div className="panel-title compact">
        <div>
          <span>COAC_CORE</span>
          <h2>Sincronizar desde Oracle</h2>
        </div>
        <Icono nombre="fuentes" />
      </div>
      <p className="nota-inline">
        Lee las vistas de solo lectura y actualiza PostGIS sin duplicar socios. La carga por CSV o XLSX sigue igual.
      </p>
      {!estado && !error ? <p className="estado">Consultando Oracle…</p> : null}
      {estado && estado.mensaje !== error ? <p className="nota-capa">{estado.mensaje}</p> : null}
      {error ? <p className="error">{error}</p> : null}
      {ultimo ? (
        <p className={ultimo.estado_codigo === "fallido" ? "error" : "ok"} role="status">
          Último lote: {ultimo.estado} · {formatoEntero(ultimo.sincronizados)} nuevos ·{" "}
          {formatoEntero(ultimo.actualizados)} actualizados
          {conteos.cartera != null ? ` · ${formatoEntero(conteos.cartera)} créditos` : ""}
          {conteos.visitas != null ? ` · ${formatoEntero(conteos.visitas)} visitas` : ""}
        </p>
      ) : null}
      <button type="button" className="primario" disabled={ocupado} onClick={() => void sincronizar()}>
        {ocupado ? "Sincronizando…" : "Sincronizar desde Oracle"}
      </button>
    </section>
  );
}
