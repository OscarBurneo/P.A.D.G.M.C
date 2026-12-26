import { useState, type ReactNode } from "react";
import { Icono } from "./Icono";

type Props = {
  id: string;
  children: ReactNode;
  className?: string;
};

export function AvisoCerrable({ id, children, className }: Props) {
  const clave = `padgmc-aviso-cerrado:${id}`;
  const [visible, setVisible] = useState(() => sessionStorage.getItem(clave) !== "1");
  if (!visible) {
    return null;
  }
  return (
    <div className={className ? `aviso aviso-cerrable ${className}` : "aviso aviso-cerrable"} role="status">
      <div>{children}</div>
      <button
        type="button"
        className="aviso-cerrar"
        aria-label="Cerrar aviso"
        onClick={() => {
          sessionStorage.setItem(clave, "1");
          setVisible(false);
        }}
      >
        <Icono nombre="cerrar" />
      </button>
    </div>
  );
}
