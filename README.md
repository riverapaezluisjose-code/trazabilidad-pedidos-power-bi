# Trazabilidad de pedidos en Power BI

[![Pruebas](https://github.com/riverapaezluisjose-code/trazabilidad-pedidos-power-bi/actions/workflows/pruebas.yml/badge.svg)](https://github.com/riverapaezluisjose-code/trazabilidad-pedidos-power-bi/actions/workflows/pruebas.yml)

Informe de Power BI que cruza los datos del ERP y del CRM, extraídos con SQL, y muestra en qué etapa se frena cada pedido, desde la cotización hasta la entrega.

![Página Panorama](docs/imagenes/01_panorama.png)

## De dónde sale

Hice el informe original para una planta que fabrica por pedido. Se conecta con SQL al ERP y al CRM, los cruza con las horas de producción y sirve para decidir qué etapa atacar primero.

Este repositorio es una versión de demostración. Las consultas están escritas de nuevo sobre tablas inventadas, y los clientes, los pedidos, las personas y las cifras salen de [`datos/generar_datos.py`](datos/generar_datos.py). No contiene servidores, credenciales ni datos reales.

## El problema

Cuando un pedido se entrega tarde, cuesta saber dónde se perdió el tiempo. Pasó por comercial, planeación, producción, bodega y facturación, y la información queda repartida en sistemas distintos. Para explicar por qué se demoró dos meses toca armar la historia a mano.

El informe divide la vida de cada pedido en siete etapas seguidas: cotización, planeación, espera de fabricación, fabricación, bodega, facturación y entrega. Cada día cuenta en una sola etapa, así se ve cuánto tiempo estuvo en trabajo y cuánto estuvo esperando.

## Un ejemplo de lectura

En 2026 un pedido tarda en promedio 44,3 días desde la solicitud hasta la entrega. La etapa más larga es la cotización: 15,8 días, el 36 % del ciclo. En la página Cotizaciones se ve por qué: enviarla toma 4,5 días en promedio y el cliente tarda 9,9 en aprobarla, así que hacerle seguimiento a la aprobación rinde más que cotizar más rápido.

El otro hallazgo no se ve en el promedio del año. La espera de fabricación suele estar por debajo de cuatro días, pero entre junio y agosto superó los ocho. De los pedidos creados en mayo llegó a tiempo el 94 %; de los creados en julio, el 54 %. En esos meses ninguna otra etapa subió tantos días, así que primero hay que revisar el orden de entrada a la planta y después pedirle más velocidad a producción.

La página Cuellos de botella también muestra qué pedidos se frenaron. El P-1319, por ejemplo, ya está fabricado y lleva 184 días en bodega.

![Página Cuellos de botella](docs/imagenes/05_cuellos_de_botella.png)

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
    M --> R[Informe]
```

| Consulta | Qué resuelve |
|---|---|
| [`cotizaciones.sql`](sql/cotizaciones.sql) | Pasa la bitácora del CRM a columnas: solicitud, envío y aprobación. Si hubo reenvíos, cuenta el primero. |
| [`pedidos.sql`](sql/pedidos.sql) | Reúne las fechas de cada paso en el ERP y descarta los movimientos anulados. |
| [`labores.sql`](sql/labores.sql) | Calcula la duración de cada labor y marca los registros mal cerrados. |
| [`cuellos_de_botella.sql`](sql/cuellos_de_botella.sql) | Une CRM, ERP y planta, y compara cada etapa, mes a mes, con lo que suele tardar. No alimenta el informe: responde la misma pregunta directamente en la base. |

El CRM y el ERP no comparten llaves. El enlace es el número de cotización que queda escrito en el pedido. En el informe, ese cruce es una relación del modelo de Power BI; la última consulta lo hace en SQL:

```sql
FROM erp_pedidos AS p
LEFT JOIN solicitudes AS s ON s.numero = p.cotizacion_ref  -- CRM: cuándo pidió el cliente
LEFT JOIN pasos       AS m ON m.pedido_id = p.id           -- ERP: planeación, bodega, factura y entrega
LEFT JOIN inicios     AS i ON i.pedido = p.numero          -- planta: primera hora de trabajo
```

Las tablas simuladas y la forma de conectar un servidor están en [docs/consultas-sql.md](docs/consultas-sql.md).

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
- Los datos son una foto al 30 de noviembre de 2026. El informe usa esa fecha de corte y no la del día, así siempre muestra lo mismo.
- Diez reglas revisan las fechas y dicen qué corregir en cada pedido.

El diagrama de tablas y las medidas principales están en [docs/modelo.md](docs/modelo.md); el significado de cada columna, en [docs/diccionario-de-datos.md](docs/diccionario-de-datos.md).

## Cómo abrirlo

Para verlo basta con descargar [`Trazabilidad_Pedidos.pbix`](Trazabilidad_Pedidos.pbix) y abrirlo en Power BI Desktop. Trae los datos cargados.

Para trabajar sobre el proyecto hay que clonar el repositorio, abrir `informe/Trazabilidad_Pedidos.pbip` y pulsar Actualizar. Los datos se leen de los CSV de este repositorio; si Power BI pregunta cómo conectarse, la opción es Anónimo. Para leerlos del disco se cambia el parámetro `RutaDatos` por la carpeta local, terminada en `\`.

Los CSV se vuelven a crear con dos comandos y siempre salen iguales:

```
python datos/generar_datos.py   # simula el CRM, el ERP y la planta
python datos/extraer.py         # corre las consultas de sql/
```

Las pruebas (`pytest`) revisan llaves, orden de fechas y totales, y comparan el resultado de los cuellos de botella con el mismo cálculo en Python.

## De dónde salen las horas

Este informe cierra una cadena de tres proyectos:

1. [reporte-horas-apps-script](https://github.com/riverapaezluisjose-code/reporte-horas-apps-script): los operarios registran su jornada desde el celular.
2. [reporte-horas-normalizacion](https://github.com/riverapaezluisjose-code/reporte-horas-normalizacion): un ETL en Python limpia el histórico que venía del formulario anterior.
3. Este: las horas se cruzan con cotizaciones, pedidos, despachos y facturas.

## Licencia

[MIT](LICENSE)
