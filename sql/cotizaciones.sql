-- Cotizaciones del CRM, una fila por cotización, con las fechas de su bitácora en columnas.
-- Si se envió varias veces cuenta el primer envío: es cuando el cliente tuvo el precio.
WITH eventos AS (
    SELECT cotizacion_id,
           MIN(CASE WHEN evento = 'Solicitud' THEN fecha END)  AS solicitud,
           MIN(CASE WHEN evento = 'Envío' THEN fecha END)      AS envio,
           MIN(CASE WHEN evento = 'Aprobación' THEN fecha END) AS aprobacion
    FROM crm_bitacora
    GROUP BY cotizacion_id
)
SELECT q.numero  AS cotizacion,
       c.nombre  AS cliente,
       q.linea,
       v.nombre  AS vendedor,
       q.estado,
       e.solicitud,
       e.envio,
       e.aprobacion
FROM crm_cotizaciones AS q
JOIN crm_clientes   AS c ON c.id = q.cliente_id
JOIN crm_vendedores AS v ON v.id = q.vendedor_id
LEFT JOIN eventos   AS e ON e.cotizacion_id = q.id
ORDER BY q.numero;
