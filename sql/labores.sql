-- Registro de horas de planta con su duración y su validez.
-- Un registro mal cerrado no se corrige ni se borra: sale sin horas y marcado, para revisarlo.
WITH revisados AS (
    SELECT *,
           CASE
               WHEN hora_fin IS NULL THEN 'Sin hora de fin'
               WHEN hora_fin < hora_inicio THEN 'Fin antes del inicio'
               ELSE 'OK'
           END AS estado,
           -- Minutos desde la medianoche, a partir del texto HH:MM.
           60 * substr(hora_inicio, 1, 2) + substr(hora_inicio, 4, 2) AS minuto_inicio,
           60 * substr(hora_fin, 1, 2) + substr(hora_fin, 4, 2)       AS minuto_fin
    FROM planta_registros
)
SELECT fecha,
       operario,
       pedido,
       centro_id   AS id_centro,
       tipo,
       maquina,
       hora_inicio AS inicio,
       hora_fin    AS fin,
       CASE WHEN estado = 'OK' THEN printf('%.2f', (minuto_fin - minuto_inicio) / 60.0) END AS horas,
       estado
FROM revisados
ORDER BY id;
