# Consultas SQL

El informe cruza tres fuentes: el CRM (cotizaciones), el ERP (pedidos) y el registro de horas de planta, más una tabla de novedades de calidad. En este repositorio esos sistemas son simulados: tablas inventadas en SQLite que se llenan con `datos/generar_datos.py`. Las consultas de `sql/` sí se ejecutan y son las que escriben los CSV.

```
python datos/generar_datos.py   # crea datos/sistemas.db
python datos/extraer.py         # corre sql/*.sql y escribe los CSV
```

## Tablas simuladas

```mermaid
%%{init: {"theme": "neutral"}}%%
erDiagram
    crm_clientes ||--o{ crm_cotizaciones : pide
    crm_vendedores ||--o{ crm_cotizaciones : atiende
    crm_cotizaciones ||--o{ crm_bitacora : registra
    erp_clientes ||--o{ erp_pedidos : compra
    erp_pedidos ||--o{ erp_movimientos : avanza
    crm_cotizaciones |o--o| erp_pedidos : "numero = cotizacion_ref"
    erp_pedidos ||--o{ planta_registros : "numero = pedido"
    planta_centros ||--o{ planta_registros : ocurre
    erp_pedidos ||--o{ calidad_novedades : "numero = pedido"

    crm_clientes {
        int id
        text nombre
    }
    crm_vendedores {
        int id
        text nombre
    }
    crm_cotizaciones {
        int id
        text numero
        int cliente_id
        int vendedor_id
        text linea
        text estado
    }
    crm_bitacora {
        int cotizacion_id
        text evento
        date fecha
    }
    erp_clientes {
        int id
        text nombre
    }
    erp_pedidos {
        int id
        text numero
        text cotizacion_ref
        int cliente_id
        text proyecto
        text estado
        date fecha
        date fecha_prometida
    }
    erp_movimientos {
        int id
        int pedido_id
        text tipo
        date fecha
        int anulado
    }
    planta_centros {
        int id
        text nombre
    }
    planta_registros {
        int id
        date fecha
        text operario
        text pedido
        int centro_id
        text tipo
        text maquina
        text hora_inicio
        text hora_fin
    }
    calidad_novedades {
        int id
        date fecha
        text tipo
        text pedido
        text area
        text causa
        text estado
    }
```

El CRM y el ERP no comparten llaves internas. El enlace es el número de cotización que queda escrito en el pedido, y por eso puede venir vacío o mal digitado.

## Qué hace cada consulta

| Archivo | Devuelve | Decisión que vale la pena saber |
|---|---|---|
| `cotizaciones.sql` | Una fila por cotización con solicitud, envío y aprobación | Los eventos de la bitácora pasan a columnas; si hubo reenvíos cuenta el primero |
| `pedidos.sql` | Una fila por pedido con la fecha de cada paso | Deja por fuera los movimientos anulados |
| `labores.sql` | Horas de planta con duración y estado | Los registros mal cerrados se marcan, no se corrigen |
| `centros.sql` | Centros de trabajo | |
| `novedades_calidad.sql` | No conformes y reclamos | |
| `cuellos_de_botella.sql` | Días promedio por etapa y mes del pedido | Compara cada mes con lo usual de la etapa y con el mes anterior, y clasifica las etapas dentro del mes |

`cuellos_de_botella.sql` no alimenta el informe: responde la misma pregunta directamente en la base. En su resultado, `frente_a_lo_usual` en 1,00 es lo normal y 2,00 es el doble de lo que la etapa suele tardar.

Algunos meses no dan exactamente lo mismo que el informe. La consulta descarta las etapas con una fecha faltante o al revés; el informe las acomoda, porque allá los días de cada pedido tienen que sumar su ciclo ([cómo lo hace](modelo.md#las-etapas-se-calculan-en-cadena)). Con fechas completas y en orden, los dos coinciden.

## Conexión a un servidor desde Power Query

Con un ERP en SQL Server, cada consulta se pega en Power Query y el informe la ejecuta al actualizar. El servidor y la base van en parámetros (`ServidorERP`, `BaseERP`), aquí con valores ficticios:

```
// Parámetros: ServidorERP = "servidor-erp", BaseERP = "erp_demo"
let
    Consulta = "SELECT numero, fecha, fecha_prometida FROM erp_pedidos",
    Origen = Sql.Database(ServidorERP, BaseERP, [Query = Consulta])
in
    Origen
```

Las credenciales se guardan en Power BI, nunca en el archivo del informe ni en el repositorio.

Las consultas de este repositorio usan funciones de SQLite (`julianday`, `printf`, `substr`). En otro motor se cambian por las equivalentes.
