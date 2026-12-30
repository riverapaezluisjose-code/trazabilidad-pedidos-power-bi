# Trazabilidad de pedidos en Power BI

[![Pruebas](https://github.com/riverapaezluisjose-code/trazabilidad-pedidos-power-bi/actions/workflows/pruebas.yml/badge.svg)](https://github.com/riverapaezluisjose-code/trazabilidad-pedidos-power-bi/actions/workflows/pruebas.yml)

Informe que sigue cada pedido desde la cotización hasta la entrega y señala en qué etapa se frena.

![Página Panorama](docs/imagenes/01_panorama.png)

## De dónde sale

El informe original se conecta con SQL al ERP y al CRM de una planta que fabrica por pedido. Cruza esos datos con las horas de producción y muestra dónde están los cuellos de botella, para decidir qué etapa atacar primero.

Este repositorio es una versión de demostración. Las consultas están escritas de nuevo sobre tablas inventadas, y los clientes, los pedidos, las personas y las cifras salen de [`datos/generar_datos.py`](datos/generar_datos.py). No contiene servidores, credenciales ni datos reales.

## El problema

La fecha de entrega se promete al comienzo y se incumple al final. En el medio el pedido pasa por comercial, planeación, producción, bodega y facturación, y cada área guarda su parte de la historia en un sistema distinto. Cuando alguien pregunta por qué un pedido se demoró dos meses, toca armar la respuesta a mano.

El informe parte la vida de cada pedido en siete etapas seguidas: cotización, planeación, espera de fabricación, fabricación, bodega, facturación y entrega. No quedan huecos ni días contados dos veces, y así se separa el tiempo en que alguien trabajó el pedido del tiempo en que solo esperó.

## Del ERP y el CRM al informe

```mermaid
%%{init: {"theme": "neutral"}}%%
flowchart LR
    CRM[(CRM)] --> C[cotizaciones.sql]
    ERP[(ERP)] --> P[pedidos.sql]
    PLANTA[(Horas de planta)] --> L[labores.sql]
    C --> M[Modelo en Power BI]
    P --> M
    L --> M
    M --> R[Cuellos de botella]
```

| Consulta | Qué resuelve |
|---|---|
| [`cotizaciones.sql`](sql/cotizaciones.sql) | Pasa la bitácora del CRM a columnas: solicitud, envío y aprobación. Si hubo reenvíos, cuenta el primero. |
| [`pedidos.sql`](sql/pedidos.sql) | Reúne las fechas de cada paso en el ERP y descarta los movimientos anulados. |
| [`labores.sql`](sql/labores.sql) | Calcula la duración de cada labor y marca los registros mal cerrados. |
| [`cuellos_de_botella.sql`](sql/cuellos_de_botella.sql) | Compara cada etapa, mes a mes, con lo que suele tardar. |

La última responde la pregunta central sin abrir el informe:

```sql
SELECT *,
       SUM(dias_totales) OVER (PARTITION BY paso) / SUM(pedidos) OVER (PARTITION BY paso) AS dias_usuales,
       LAG(dias_promedio) OVER (PARTITION BY paso ORDER BY mes)                          AS mes_anterior,
       RANK() OVER (PARTITION BY mes ORDER BY dias_promedio DESC)                        AS puesto_en_el_mes
FROM por_mes
```

Las tablas simuladas y la forma de conectar un servidor están en [docs/consultas-sql.md](docs/consultas-sql.md).

## Un ejemplo de lectura

En 2026 un pedido tarda en promedio 44,3 días desde la solicitud hasta la entrega. La etapa más larga es la cotización: 15,8 días, el 36 % del ciclo. Prepararla toma 4,5 días, la aprobación del cliente 9,9 y el resto se va en crear el pedido, así que hacerle seguimiento a la aprobación rinde más que cotizar más rápido.

El otro hallazgo no se ve en el promedio del año. La espera de fabricación suele estar por debajo de cuatro días y entre junio y agosto pasó de ocho. Las entregas a tiempo cayeron de 94 % en mayo a 54 % en julio, mientras que el tiempo de fabricación casi no cambió. Los pedidos se atrasaron esperando turno: hay que revisar el orden de entrada a la planta antes de pedirle más velocidad a producción.

La página también baja hasta el pedido y marca la etapa que se salió de lo normal. El P-1319, por ejemplo, ya está fabricado y lleva 184 días quieto en bodega.

![Página Cuellos de botella](docs/imagenes/05_cuellos_de_botella.png)

## Las páginas

| Página | Qué responde |
|---|---|
| Panorama | Cuánto tarda un pedido, qué etapa pesa más y cómo va cada línea |
| Pedidos abiertos | En qué etapa está cada pedido sin entregar y cuáles ya pasaron la fecha prometida |
| Día a día | En qué etapa estuvo cada pedido en cada día del mes |
| Un pedido | La historia completa de un solo pedido |
| Cuellos de botella | Qué etapa se atascó, en qué mes y en qué pedidos |
| Cotizaciones | Cuántas se vuelven pedido, por vendedor y por línea |
| Planta | Las horas por centro de trabajo y cuánto se va en preparar máquinas |
| Datos por corregir | Qué pedidos tienen fechas o enlaces mal y qué hay que arreglarles |

![Página Día a día](docs/imagenes/03_dia_a_dia.png)

![Página Un pedido](docs/imagenes/04_un_pedido.png)

## Cómo está hecho

- Es un proyecto PBIP: el modelo está en TMDL y las páginas en PBIR, todo en texto, para revisar cada cambio en el historial.
- Cada etapa empieza donde termina la anterior. Los días de un pedido siempre suman su ciclo, aunque le falten fechas.
- Los datos son una foto al 30 de noviembre de 2026. El informe usa esa fecha de corte y no la del día, para que abra igual en cualquier momento.
- Los errores de digitación no se esconden: diez reglas revisan las fechas y dicen qué corregir en cada pedido.

El diagrama de tablas y las medidas principales están en [docs/modelo.md](docs/modelo.md); el significado de cada columna, en [docs/diccionario-de-datos.md](docs/diccionario-de-datos.md).

## Cómo abrirlo

Para verlo basta con descargar [`Trazabilidad_Pedidos.pbix`](Trazabilidad_Pedidos.pbix) y abrirlo en Power BI Desktop. Trae los datos cargados.

Para trabajar sobre el proyecto, clone el repositorio, abra `informe/Trazabilidad_Pedidos.pbip` y pulse Actualizar. Los datos se leen de los CSV de este repositorio; si Power BI pregunta cómo conectarse, elija Anónimo. Para leerlos del disco, cambie el parámetro `RutaDatos` por la carpeta local, terminada en `\`.

Los CSV se vuelven a crear con dos comandos y siempre salen iguales:

```
python datos/generar_datos.py   # simula el CRM, el ERP y la planta
python datos/extraer.py         # corre las consultas de sql/
```

Las pruebas (`pytest`) revisan llaves, orden de fechas y totales, y comparan el resultado de los cuellos de botella con el mismo cálculo en Python.

## De dónde salen las horas

Este informe cierra una cadena de tres proyectos:

1. [reporte-horas-apps-script](https://github.com/riverapaezluisjose-code/reporte-horas-apps-script): los operarios registran su jornada desde el celular.
2. [reporte-horas-normalizacion](https://github.com/riverapaezluisjose-code/reporte-horas-normalizacion): un script en Python limpia y valida esos registros.
3. Este: las horas se cruzan con cotizaciones, pedidos, despachos y facturas.

## Licencia

MIT
