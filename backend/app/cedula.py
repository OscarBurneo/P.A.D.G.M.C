"""Dígito verificador de la cédula ecuatoriana (módulo 10)."""

_COEFICIENTES = (2, 1, 2, 1, 2, 1, 2, 1, 2)

MENSAJE_CEDULA = (
    "La cédula no es válida. Debe tener 10 dígitos, provincia 01 a 24 o 30, "
    "tercer dígito menor que 6 y el dígito verificador del módulo 10."
)


def cedula_valida(valor: str) -> bool:
    cedula = valor.strip()
    if len(cedula) != 10 or not cedula.isdigit():
        return False
    provincia = int(cedula[:2])
    if not (1 <= provincia <= 24 or provincia == 30):
        return False
    if int(cedula[2]) >= 6:
        return False
    total = 0
    for digito, coeficiente in zip(cedula[:9], _COEFICIENTES, strict=True):
        producto = int(digito) * coeficiente
        if producto > 9:
            producto -= 9
        total += producto
    verificador = (10 - (total % 10)) % 10
    return verificador == int(cedula[9])
