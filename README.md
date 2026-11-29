# Licitaciones del 24/11/2026: web, software e IA

Licitaciones publicadas en España el 24 de noviembre de 2026 relacionadas con desarrollo web, software e inteligencia artificial, con presupuesto base sin IVA inferior a 70.000 €.

**[Abrir el visor](https://a1-soto.github.io/licitaciones-impulsax/)**

## Cómo revisarlo

1. **En el navegador:** abrir el [visor publicado con GitHub Pages](https://a1-soto.github.io/licitaciones-impulsax/). Permite filtrar, buscar, ordenar y consultar las incidencias.
2. **Leer en GitHub:** abrir [docs/licitaciones.md](docs/licitaciones.md) y, desde cada ficha, sus [incidencias](docs/incidencias.md). No hay que descargar nada.
3. **Sin conexión:** pulsar **Code → Download ZIP**, descomprimir y abrir `index.html` con doble clic. Permite filtrar, buscar y ordenar.

## Contenido

| Archivo | Qué es |
|---|---|
| [docs/licitaciones.md](docs/licitaciones.md) | Las 15 fichas con los 4 bloques: qué piden, cuánto pagan, baremo y cierre |
| [docs/incidencias.md](docs/incidencias.md) | Datos que faltan o con reserva, casos frontera, reanunciadas y descartadas |
| `index.html` | Visor de la base de datos. Se abre con doble clic, sin instalar nada |
| `data/` | `day.json` (datos de los feeds), `sheets.json` (los 4 bloques) y `tenders.js` (base de datos del visor) |
| `scripts/` | `fetch.py` descarga los feeds y `build.py` filtra y genera los documentos |

## Resultado

| Paso | Número |
|---|---|
| Entradas leídas en los tres feeds | 25.484 |
| Con su primer anuncio de licitación el 24/11 | 589 |
| Incluidas | 15: 1 sin incidencias, 9 solo con avisos y 5 con algún dato que falta |
| Casos frontera | 4 |
| Publicadas antes y con nuevo anuncio ese día | 9 |
| Revisadas y descartadas | 32 |

## Criterios

- **Fuente:** feeds ATOM de datos abiertos de la Plataforma de Contratación del Sector Público: perfiles del contratante, plataformas agregadas y contratos menores. Se recorrieron hasta el 29/11/2026, porque el feed ordena por última modificación.
- **Publicada el 24:** el primer anuncio de licitación (DOC_CN) tiene esa fecha.
- **Tema:** códigos CPV 72, 48, 73, 79342 y 79822500 o palabras clave en el título y los lotes, con revisión manual.
- **Importe:** presupuesto base sin IVA inferior a 70.000 €.

## Límites

- No se consultaron por separado TED ni las plataformas que no agregan al feed.
- Los números de página son los del PDF. Los pliegos se leyeron por secciones: antes de presentar una oferta hay que revisar el documento completo.
- El `robots.txt` del portal de la Plataforma prohíbe el rastreo general. Se usaron sus feeds de datos abiertos y se descargaron, de uno en uno, los pliegos que esos feeds enlazan.

## Regenerar

```bash
python3 scripts/build.py
```

Para volver a descargar los feeds (cuanto más tarde se ejecute, más páginas recorre). El segundo argumento es un paquete de certificados que incluya la raíz de la FNMT:

```bash
python3 scripts/fetch.py data/day.json /ruta/cacert.pem
```

## Autoría

© 2026 Angelica Soto. Todos los derechos reservados. Ver [LICENSE](LICENSE).
