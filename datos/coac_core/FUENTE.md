# Catálogo territorial de la zona de influencia

Este directorio alimenta HU-84. No contiene socios, cédulas, RUC ni archivos de la cooperativa.

## Censo INEC 2022

`zonas_inec_2022.json` lista parroquias reales de Loja, El Oro y Zamora Chinchipe. La población parroquial es la del VIII Censo de Población y VII de Vivienda 2022.

Totales provinciales usados para prorratear hogares:

| Provincia | Población | Hogares |
| --- | --- | --- |
| Loja | 485.421 | 148.760 |
| El Oro | 714.592 | 221.627 |
| Zamora Chinchipe | 110.973 | 32.872 |

`hogares_negocios_inec` prorratea el total provincial de hogares según la población de la parroquia. El censo publica hogares a nivel provincial; este catálogo no incluye un padrón de negocios.

Fuentes: [censoecuador.gob.ec](https://www.censoecuador.gob.ec/), infografías provinciales del INEC y tabulados de población parroquial del Censo 2022.

## Cantones

`cantones-influencia.geojson` recorta los 39 cantones de esas tres provincias. Parte de geoBoundaries gbOpen, Ecuador ADM2 (cantones), identificador `ECU-ADM2-8360857`, fuente INEC / OCHA ROLAC, año representado 2019. Licencia: **CC BY 3.0 IGO**. Las coordenadas se redondean a 4 decimales.

El script `herramientas/cargar_dataset_coac.py` ubica socios y sucursales dentro del cantón y comprueba que el punto caiga también en la provincia ADM1 ya versionada en el repositorio.
