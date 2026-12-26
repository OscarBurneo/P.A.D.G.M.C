/** Dígito verificador de la cédula ecuatoriana (módulo 10). */

const COEFICIENTES = [2, 1, 2, 1, 2, 1, 2, 1, 2];

export const MENSAJE_CEDULA =
  "La cédula no es válida. Debe tener 10 dígitos, provincia 01 a 24 o 30, tercer dígito menor que 6 y el dígito verificador del módulo 10.";

export const MENSAJE_CORREO = "El correo no tiene un formato válido.";

const CORREO = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

export function cedulaValida(valor: string): boolean {
  const cedula = valor.trim();
  if (!/^\d{10}$/.test(cedula)) {
    return false;
  }
  const provincia = Number(cedula.slice(0, 2));
  if (!((provincia >= 1 && provincia <= 24) || provincia === 30)) {
    return false;
  }
  if (Number(cedula[2]) >= 6) {
    return false;
  }
  let total = 0;
  for (let indice = 0; indice < 9; indice += 1) {
    let producto = Number(cedula[indice]) * COEFICIENTES[indice];
    if (producto > 9) {
      producto -= 9;
    }
    total += producto;
  }
  const verificador = (10 - (total % 10)) % 10;
  return verificador === Number(cedula[9]);
}

export function correoValido(valor: string): boolean {
  return CORREO.test(valor.trim());
}
