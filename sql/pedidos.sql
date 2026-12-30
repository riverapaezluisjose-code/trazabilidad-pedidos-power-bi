-- Pedidos del ERP, una fila por pedido, con la fecha de cada paso.
-- Los movimientos anulados se descartan antes de agrupar; si quedan dos vigentes vale el último.
WITH vigentes AS (
    SELECT pedido_id, tipo, fecha
    FROM erp_movimientos
    WHERE anulado = 0
),
pasos AS (
    SELECT pedido_id,
           MAX(CASE WHEN tipo = 'Planeación' THEN fecha END)         AS fin_planeacion,
           MAX(CASE WHEN tipo = 'Producto terminado' THEN fecha END) AS fin_fabricacion,
           MAX(CASE WHEN tipo = 'Salida de bodega' THEN fecha END)   AS salida_bodega,
           MAX(CASE WHEN tipo = 'Factura' THEN fecha END)            AS factura,
           MAX(CASE WHEN tipo = 'Entrega' THEN fecha END)            AS entrega
    FROM vigentes
    GROUP BY pedido_id
)
SELECT p.numero         AS pedido,
       p.cotizacion_ref AS cotizacion,
       c.nombre         AS cliente,
       p.proyecto,
       p.estado,
       p.fecha          AS fecha_pedido,
       p.fecha_prometida,
       s.fin_planeacion,
       s.fin_fabricacion,
       s.salida_bodega,
       s.factura,
       s.entrega
FROM erp_pedidos AS p
JOIN erp_clientes AS c ON c.id = p.cliente_id
LEFT JOIN pasos   AS s ON s.pedido_id = p.id
ORDER BY p.numero;
