import { useSearchParams } from "react-router-dom";
import { puede, useSesion } from "../sesion";
import { Roles } from "./Roles";
import { Usuarios } from "./Usuarios";

type Seccion = "cuentas" | "roles";

export function UsuariosRoles() {
  const { cuenta } = useSesion();
  const [params, setParams] = useSearchParams();
  const veCuentas = puede(cuenta, "usuarios.leer");
  const veRoles = puede(cuenta, "roles.leer");
  const pedida: Seccion = params.get("seccion") === "roles" ? "roles" : "cuentas";
  const activa: Seccion = pedida === "roles" && veRoles ? "roles" : veCuentas ? "cuentas" : "roles";

  function elegir(seccion: Seccion) {
    const siguientes = new URLSearchParams(params);
    if (seccion === "roles") {
      siguientes.set("seccion", "roles");
    } else {
      siguientes.delete("seccion");
    }
    setParams(siguientes, { replace: true });
  }

  return (
    <div className="usuarios-roles">
      <div className="pestanas" role="tablist" aria-label="Usuarios y roles">
        {veCuentas ? (
          <button type="button" role="tab" aria-selected={activa === "cuentas"} onClick={() => elegir("cuentas")}>
            Cuentas
          </button>
        ) : null}
        {veRoles ? (
          <button type="button" role="tab" aria-selected={activa === "roles"} onClick={() => elegir("roles")}>
            Roles y permisos
          </button>
        ) : null}
      </div>
      {activa === "cuentas" && veCuentas ? <Usuarios /> : null}
      {activa === "roles" && veRoles ? <Roles /> : null}
    </div>
  );
}
