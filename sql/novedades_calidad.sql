-- No conformes de planta y reclamos de clientes.
SELECT fecha,
       tipo,
       pedido,
       area,
       causa,
       estado
FROM calidad_novedades
ORDER BY id;
