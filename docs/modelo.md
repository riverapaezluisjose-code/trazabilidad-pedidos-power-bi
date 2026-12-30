# El modelo

## Relaciones

Todas son de varios a uno y filtran en una sola dirección.

```mermaid
%%{init: {"theme": "neutral"}}%%
erDiagram
    Cotizaciones ||--o{ Pedidos : "Cotización"
    Calendario ||--o{ Pedidos : "Creado"
    Pedidos ||--o{ Recorrido : "Pedido"
    Etapas ||--o{ Recorrido : "Código"
    Pedidos ||--o{ Registros : "Pedido"
    Centros ||--o{ Registros : "Id centro"
    "Tipos de trabajo" ||--o{ Registros : "Tipo"
    Pedidos ||--o{ "Novedades de calidad" : "Pedido"
```

Pasos, Corte y las dos tablas del calendario mensual no se relacionan con nada: las medidas las leen directamente.

El Calendario solo filtra la fecha del pedido. Las páginas Planta y Cotizaciones filtran por el año de sus propias tablas (`Registros[Año]` y `Cotizaciones[Año]`), así no hay dos caminos para llegar a la misma fila.

## Las etapas se calculan en cadena

`Recorrido` tiene una fila por pedido y etapa. Cada etapa empieza en su fecha y termina el día en que empieza la siguiente, de la solicitud del cliente a la entrega: cotización, planeación, espera de fabricación, fabricación, bodega, facturación y entrega.

En la práctica las fechas no siempre llegan en orden: aparece una aprobación anterior al envío de la cotización, o la planta empieza antes de que el pedido exista. Si cada etapa restara sus dos fechas por separado habría días negativos o contados dos veces, y la suma no daría el ciclo. Por eso, cuando una fecha es anterior a la que la precede, se corre hasta ella y la etapa queda en cero días. Si una fecha falta, la etapa anterior sigue hasta la siguiente que sí se conoce. El dato mal registrado no se esconde: sale en la medida `Qué corregir` y en la página Datos por corregir.

Con esto, los días por etapa de un pedido suman su ciclo y se puede comparar cuánto pesa cada etapa.

Los promedios solo cuentan etapas terminadas. Un pedido que lleva cuatro meses quieto en bodega todavía no dice cuánto tarda la bodega, y mezclarlo la haría ver como el problema de todos. Ese pedido sale en la página Pedidos abiertos, que es donde hay que atenderlo.

## Fecha de corte en vez de HOY()

Los datos son una foto al 30/11/2026. Si el modelo tomara la fecha del día, los pedidos abiertos envejecerían cada día, los atrasos crecerían solos y el informe no mostraría lo mismo dos veces. La tabla `Corte` tiene esa única fecha y todo lo que necesita un "hoy" la lee de ahí. Con datos vivos bastaría con cambiar la definición de `Corte`.

## Medidas para mirar

| Medida | Qué hace |
|---|---|
| `Cuello de botella` | Nombra la etapa que más demora con sus días y su parte del ciclo. Es la pregunta central del informe. |
| `Días frente a lo usual` | Compara cada etapa en un mes con su propio promedio; así se ve cuándo se atascó, aunque sea una etapa corta. |
| `Exceso del pedido` | Cuántas veces lo usual tardó un pedido en una etapa. Señala al responsable del atraso en cada fila. |
| `Tono de la etapa`, `Tono del mapa`, `Tono del pedido` | Llevan las tres anteriores a la vista: resaltan la barra más larga y oscurecen los meses y los pedidos fuera de lo normal. |
| `Peso en el ciclo` | Parte del ciclo que se lleva cada etapa, para ver dónde se va el tiempo. |
| `Solicitud a entrega (días)` | De la solicitud a la entrega, solo en pedidos entregados. |
| `% a tiempo` | Entregas en la fecha prometida o antes, sobre las entregas que tenían promesa. |
| `Qué corregir` | Diez reglas que revisan las fechas de un pedido y devuelven en texto lo que no cuadra. |
| `Marca del día` | Escribe el número de la etapa el día en que empieza y "●" el día de la entrega. |
| `Paso · Días de diferencia` | Salta los pasos sin fecha y compara contra el último que sí la tiene. |
| `Días quietos en planta` | Días entre el inicio y el fin en planta en que nadie registró horas en el pedido. |
