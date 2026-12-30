# Diccionario de datos

Todos los datos son ficticios. `datos/generar_datos.py` simula los sistemas con semilla fija y `datos/extraer.py` escribe estos archivos con las consultas de `sql/`. La foto es al 30/11/2026. Las tablas de origen están en [consultas-sql.md](consultas-sql.md).

Formato: CSV separado por comas, UTF-8, fechas AAAA-MM-DD, decimales con punto. Un campo vacío es un dato que no existe o que todavía no ocurre.

## cotizaciones.csv

Del CRM. Una fila por cotización.

| Columna | Contenido |
|---|---|
| cotizacion | Código (C-5001 en adelante), numerado según la solicitud |
| cliente | Nombre del cliente |
| linea | Oficina, Hotelería, Educación, Salud o Comercio |
| vendedor | Asesor comercial |
| estado | Aprobada, Enviada, Perdida o En elaboración |
| solicitud | Día en que el cliente pidió la cotización |
| envio | Primer envío de la cotización al cliente |
| aprobacion | Aprobación del cliente (solo en las aprobadas) |

## pedidos.csv

Del ERP. Una fila por pedido, con una sola entrega.

| Columna | Contenido |
|---|---|
| pedido | Número (P-1001 en adelante), numerado según su creación |
| cotizacion | Cotización de origen |
| cliente | Nombre del cliente |
| proyecto | Alcance del pedido |
| estado | Abierto o Entregado |
| fecha_pedido | Creación del pedido |
| fecha_prometida | Fecha de entrega acordada |
| fin_planeacion | Pedido planeado y listo para entrar a planta |
| fin_fabricacion | Producto terminado |
| salida_bodega | Salida de bodega |
| factura | Factura |
| entrega | Entrega al cliente |

El inicio de fabricación no viene del ERP: es el primer día con horas de fabricación en `labores.csv`.

## labores.csv

Registro de horas de planta. Una fila por labor.

| Columna | Contenido |
|---|---|
| fecha | Día de la labor |
| operario | Código del operario (OP-01 en adelante) |
| pedido | Pedido trabajado; vacío en apoyo, detenciones y descansos |
| id_centro | Centro de trabajo |
| tipo | Preparación, Proceso, Trabajo manual, Apoyo, Detención o Descanso |
| maquina | Máquina usada; vacía en trabajo manual |
| inicio | Hora de inicio (HH:MM) |
| fin | Hora de fin (HH:MM) |
| horas | Duración en horas; vacía si el registro está incompleto |
| estado | OK, Sin hora de fin o Fin antes del inicio |

## centros.csv

| Columna | Contenido |
|---|---|
| id_centro | Posición del centro en el proceso, de 1 a 7 |
| centro | Corte, Enchape, Perforado, Armado, Tapizado, Acabado, Empaque |

## novedades_calidad.csv

| Columna | Contenido |
|---|---|
| fecha | Día en que se registró |
| tipo | No conforme (en planta) o Reclamo (del cliente) |
| pedido | Pedido afectado |
| area | Área donde se originó |
| causa | Qué pasó |
| estado | Abierta o Cerrada |

## Errores a propósito

Cerca del 6 % de los pedidos trae un dato mal digitado o incompleto (cotización vacía, fechas cruzadas, pedido entregado sin factura y otros). Están ahí para que la página Datos por corregir tenga qué mostrar.
