-- Días por etapa y mes del pedido, comparados con lo que esa etapa suele tardar.
-- Solo entran etapas terminadas y con fechas coherentes; lo usual es el promedio de todo el periodo,
-- ponderado por pedidos, para que un mes con pocos casos no pese igual que uno lleno.
WITH pasos AS (
    SELECT pedido_id,
           MAX(CASE WHEN tipo = 'Planeación' THEN fecha END)         AS fin_planeacion,
           MAX(CASE WHEN tipo = 'Producto terminado' THEN fecha END) AS fin_fabricacion,
           MAX(CASE WHEN tipo = 'Salida de bodega' THEN fecha END)   AS salida_bodega,
           MAX(CASE WHEN tipo = 'Factura' THEN fecha END)            AS factura,
           MAX(CASE WHEN tipo = 'Entrega' THEN fecha END)            AS entrega
    FROM erp_movimientos
    WHERE anulado = 0
    GROUP BY pedido_id
),
solicitudes AS (
    SELECT q.numero, MIN(b.fecha) AS solicitud
    FROM crm_cotizaciones AS q
    JOIN crm_bitacora AS b ON b.cotizacion_id = q.id AND b.evento = 'Solicitud'
    GROUP BY q.numero
),
-- La fabricación empieza con la primera hora registrada contra el pedido.
inicios AS (
    SELECT pedido, MIN(fecha) AS inicio
    FROM planta_registros
    WHERE tipo IN ('Preparación', 'Proceso', 'Trabajo manual')
      AND hora_fin >= hora_inicio
    GROUP BY pedido
),
fechas AS (
    SELECT substr(p.fecha, 1, 7) AS mes,
           s.solicitud, p.fecha AS creado, m.fin_planeacion, i.inicio,
           m.fin_fabricacion, m.salida_bodega, m.factura, m.entrega
    FROM erp_pedidos AS p
    LEFT JOIN solicitudes AS s ON s.numero = p.cotizacion_ref  -- CRM: cuándo pidió el cliente
    LEFT JOIN pasos       AS m ON m.pedido_id = p.id           -- ERP: planeación, bodega, factura y entrega
    LEFT JOIN inicios     AS i ON i.pedido = p.numero          -- planta: primera hora de trabajo
),
tramos AS (
    SELECT mes, 1 AS paso, 'Cotización' AS etapa, julianday(creado) - julianday(solicitud) AS dias FROM fechas
    UNION ALL
    SELECT mes, 2, 'Planeación', julianday(fin_planeacion) - julianday(creado) FROM fechas
    UNION ALL
    SELECT mes, 3, 'Espera de fabricación', julianday(inicio) - julianday(fin_planeacion) FROM fechas
    UNION ALL
    SELECT mes, 4, 'Fabricación', julianday(fin_fabricacion) - julianday(inicio) FROM fechas
    UNION ALL
    SELECT mes, 5, 'Bodega', julianday(salida_bodega) - julianday(fin_fabricacion) FROM fechas
    UNION ALL
    SELECT mes, 6, 'Facturación', julianday(factura) - julianday(salida_bodega) FROM fechas
    UNION ALL
    SELECT mes, 7, 'Entrega', julianday(entrega) - julianday(factura) FROM fechas
),
por_mes AS (
    SELECT mes, paso, etapa,
           COUNT(*)  AS pedidos,
           SUM(dias) AS dias_totales,
           AVG(dias) AS dias_promedio
    FROM tramos
    WHERE dias >= 0
    GROUP BY mes, paso, etapa
),
comparado AS (
    SELECT *,
           SUM(dias_totales) OVER (PARTITION BY paso) / SUM(pedidos) OVER (PARTITION BY paso) AS dias_usuales,
           LAG(dias_promedio) OVER (PARTITION BY paso ORDER BY mes)                          AS mes_anterior,
           RANK() OVER (PARTITION BY mes ORDER BY dias_promedio DESC)                        AS puesto_en_el_mes
    FROM por_mes
)
SELECT mes,
       etapa,
       pedidos,
       ROUND(dias_promedio, 2)                AS dias_promedio,
       ROUND(dias_usuales, 2)                 AS dias_usuales,
       ROUND(dias_promedio / dias_usuales, 2) AS frente_a_lo_usual,
       ROUND(dias_promedio - mes_anterior, 2) AS cambio_frente_al_mes_anterior,
       puesto_en_el_mes
FROM comparado
ORDER BY mes, paso;
