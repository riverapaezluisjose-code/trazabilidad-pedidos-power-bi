"""Simula los sistemas de la fábrica ficticia: CRM, ERP, registro de planta y calidad.

Uso: python datos/generar_datos.py
Deja las tablas en datos/sistemas.db; extraer.py las consulta y escribe los CSV.
La semilla es fija, así que cada ejecución produce los mismos datos.
"""
import math
import random
import sqlite3
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

SEMILLA = 2026
CARPETA = Path(__file__).resolve().parent
BASE = CARPETA / "sistemas.db"

CORTE = date(2026, 11, 30)
# El corte cae en lunes: las horas llegan al sábado para no dejar una semana de un solo día.
ULTIMO_DIA_HORAS = date(2026, 11, 28)

TOTAL_COTIZACIONES = 1150
PESO_MES = (0.55, 0.85, 1.0, 0.95, 1.0, 0.95, 1.0, 1.05, 1.1, 1.3, 1.4, 0.75)
PESO_ANIO = {2025: 1.25, 2026: 1.0}
# La demanda se dispara en el último trimestre de 2026.
ALZA_RECIENTE = (date(2026, 9, 1), 1.35)

# vendedor: conversión
VENDEDORES = {
    "Laura Quiroga": 0.51,
    "Andrés Pinilla": 0.45,
    "Paola Buitrago": 0.41,
    "Julián Cuéllar": 0.37,
    "Camila Saavedra": 0.33,
    "Ricardo Chaparro": 0.30,
}

# línea: (factor de conversión, factor de duración, plazo prometido en días calendario)
LINEAS = {
    "Oficina": (1.10, 0.82, 27),
    "Hotelería": (1.00, 1.00, 31),
    "Educación": (1.03, 0.97, 30),
    "Salud": (0.90, 1.22, 30),
    "Comercio": (0.95, 0.96, 29),
}

# cliente, línea, peso relativo en las solicitudes
CLIENTES = (
    ("Hotel Bruma Alta", "Hotelería", 7.8),
    ("Clínica Lumbre Nueva", "Salud", 7.2),
    ("Colegio Cometa Mayor", "Educación", 6.8),
    ("Grupo Empresarial Montelirio", "Oficina", 6.8),
    ("Cadena Tiendas La Plazuela", "Comercio", 6.0),
    ("Hotel Arroyuelo", "Hotelería", 3.6),
    ("Hostería Las Luciérnagas", "Hotelería", 2.6),
    ("Hotel Boutique El Zaguán", "Hotelería", 2.0),
    ("Aparta Hotel Nogalia", "Hotelería", 1.8),
    ("Centro Médico Tornasol", "Salud", 3.0),
    ("IPS Valdemora", "Salud", 2.0),
    ("Laboratorio Clínico Prisma", "Salud", 1.5),
    ("Odontología Sonrisa Amable", "Salud", 1.0),
    ("Liceo Valdeluna", "Educación", 3.2),
    ("Instituto Técnico Brújula", "Educación", 2.4),
    ("Fundación Universitaria Montejara", "Educación", 2.8),
    ("Jardín Infantil Garabatos", "Educación", 1.2),
    ("Firma Contable Olmedo y Asociados", "Oficina", 2.8),
    ("Cooperativa Progresar", "Oficina", 3.4),
    ("Constructora Murallones", "Oficina", 3.6),
    ("Aseguradora Velamar", "Oficina", 3.0),
    ("Agencia Tinta Fresca", "Oficina", 1.6),
    ("Centro Empresarial Calle Nueve", "Oficina", 2.2),
    ("Supermercados Canasta Feliz", "Comercio", 3.2),
    ("Farmacias Botiquín", "Comercio", 2.4),
    ("Café Canela", "Comercio", 1.8),
    ("Boutique Lino y Sal", "Comercio", 1.2),
)

# línea: (espacios que se repiten por piso o bloque, espacios únicos de cada sede)
ESPACIOS = {
    "Oficina": (("Oficinas", "Puestos de trabajo", "Sala de juntas", "Archivo", "Gerencia",
                 "Recepción y sala de espera", "Cafetería de empleados", "Área comercial"), ()),
    "Hotelería": (("Habitaciones", "Suites", "Closets de habitaciones", "Estares de huéspedes", "Salas de reuniones"),
                  ("Lobby y recepción", "Restaurante", "Bar", "Salón de eventos", "Zona de desayunos")),
    "Educación": (("Aulas", "Laboratorio", "Sala de profesores", "Sala de sistemas", "Casilleros"),
                  ("Biblioteca", "Rectoría", "Comedor escolar")),
    "Salud": (("Consultorios", "Recepción y sala de espera", "Estaciones de enfermería",
               "Habitaciones de pacientes", "Laboratorio"), ("Farmacia", "Urgencias", "Admisiones")),
    "Comercio": ((), ("Mostradores", "Exhibidores", "Punto de pago", "Vitrinas", "Bodega de tienda", "Probadores",
                      "Barra de atención", "Estantería", "Isla de atención", "Mesas de exhibición")),
}
PISOS = ("piso 2", "piso 3", "piso 4", "piso 5", "piso 6", "del bloque A", "del bloque B", "del bloque C",
         "torre norte", "torre sur", "ala oriental", "ala occidental")
SEDES = ("primer piso", "sede centro", "sede norte", "sede sur", "sede occidente", "sede oriente",
         "sede campestre", "fase 1", "fase 2", "ampliación")

# Duración de cada paso en días calendario: (mediana, dispersión)
DURACION = {
    "cotizar": (4.0, 0.45),
    "aprobar": (8.5, 0.7),
    "crear_pedido": (1.0, 0.6),
    "planeacion": (4.8, 0.4),
    "espera": (3.0, 0.45),
    "fabricacion": (10.8, 0.3),
    "bodega": (1.8, 0.6),
    "facturacion": (1.1, 0.6),
    "entrega": (2.0, 0.5),
}
PROB_OBRA_SIN_LISTA = 0.07
# De junio a agosto de 2026 Acabado no da abasto y los pedidos hacen fila antes de entrar a planta.
SATURACION = (date(2026, 6, 1), date(2026, 8, 31))
FILA_EXTRA = (5.0, 0.25)

PEDIDO_MUESTRA = 1350
CLIENTE_MUESTRA = "Hotel Bruma Alta"

# Fechas del pedido en el sentido del proceso. La etapa actual es la primera que falta.
FASES = ("fin_planeacion", "inicio_fabricacion", "fin_fabricacion", "salida_bodega", "factura", "entrega")
EN_BODEGA = 3
# Abiertos al corte por etapa, en el mismo sentido de FASES.
METAS_ABIERTOS = (12, 8, 15, 6, 4, 6)
# Pedidos viejos que esperan la obra del cliente: (creados desde, hasta, cuántos)
REZAGADOS = ((date(2026, 5, 1), date(2026, 7, 20), 2), (date(2026, 8, 20), date(2026, 9, 10), 1))
ATRASADOS_RECIENTES = 5

CENTROS = ("Corte", "Enchape", "Perforado", "Armado", "Tapizado", "Acabado", "Empaque")
# Tramo de la fabricación (0 a 1) en que trabaja cada centro.
AVANCE_CENTRO = {
    1: (0.00, 0.35), 2: (0.10, 0.50), 3: (0.20, 0.60), 4: (0.40, 0.80),
    5: (0.45, 0.85), 6: (0.55, 0.92), 7: (0.72, 1.00),
}
MAQUINAS = {
    1: ("Seccionadora 1", "Seccionadora 2", "Sierra circular"),
    2: ("Canteadora 1", "Canteadora 2"),
    3: ("Taladro múltiple", "Centro de perforado", "Taladro de bisagras"),
    4: ("Prensa de armado",),
    5: ("Máquina de coser",),
    6: ("Cabina de acabado 1", "Cabina de acabado 2", "Lijadora de banda"),
    7: ("Flejadora",),
}
# centro: (probabilidad de trabajo en máquina, peso de la preparación en las horas)
PERFIL_CENTRO = {
    1: (0.92, 0.175), 2: (0.90, 0.195), 3: (0.92, 0.22), 4: (0.55, 0.155),
    5: (0.55, 0.176), 6: (0.75, 0.212), 7: (0.50, 0.156),
}
PUESTOS = (1, 1, 1, 1, 2, 2, 2, 3, 3, 3, 4, 4, 4, 4, 4, 4, 5, 5, 6, 6, 6, 6, 6, 7, 7, 7, 7, 4)
APOYOS = {1: 2, 2: 3, 3: 2, 4: 7, 5: 4, 6: 4, 7: 4}
MAXIMO_REGISTROS_PEDIDO_DIA = 14
PROB_SIN_PEDIDO = 0.10
PROB_REGISTRO_MALO = 0.012

# La décima regla, abierto hace más de 120 días, la cumplen dos de los rezagados.
CASOS_POR_REGLA = {
    "sin_cotizacion": 3,
    "cotizacion_inexistente": 3,
    "sin_envio": 3,
    "aprobacion_antes_envio": 3,
    "inicio_antes_pedido": 3,
    "fin_antes_inicio": 3,
    "sin_horas": 3,
    "entrega_antes_fin": 3,
    "sin_factura": 3,
}

CAUSAS_NO_CONFORME = {
    "Corte": ("Medida fuera de tolerancia", "Despostillado en el corte", "Veta en sentido contrario"),
    "Enchape": ("Canto despegado", "Canto de otro color"),
    "Perforado": ("Perforación corrida", "Perforación que atraviesa la cara"),
    "Armado": ("Herraje faltante", "Mueble fuera de escuadra", "Puerta desalineada"),
    "Tapizado": ("Costura torcida", "Espuma de densidad equivocada"),
    "Acabado": ("Escurrido en la laca", "Diferencia de tono", "Superficie con grano"),
    "Empaque": ("Pieza sin rotular", "Protección insuficiente"),
}
CAUSAS_RECLAMO = {
    "Logística": ("Rayón en transporte", "Golpe en una esquina", "Entrega incompleta"),
    "Armado": ("Herraje faltante", "Puerta desalineada"),
    "Acabado": ("Diferencia de tono", "Superficie rayada"),
    "Ingeniería": ("Medida no ajusta en obra",),
}
TOTAL_NO_CONFORMES = 46
PARTE_CON_RECLAMO = 0.05

PROB_REENVIO = 0.16
PROB_ANULADO = 0.05
# fecha del pedido: tipo de movimiento que la registra en el ERP
MOVIMIENTOS = {
    "fin_planeacion": "Planeación",
    "fin_fabricacion": "Producto terminado",
    "salida_bodega": "Salida de bodega",
    "factura": "Factura",
    "entrega": "Entrega",
}

ESQUEMA = """
CREATE TABLE crm_clientes (id INTEGER PRIMARY KEY, nombre TEXT NOT NULL);
CREATE TABLE crm_vendedores (id INTEGER PRIMARY KEY, nombre TEXT NOT NULL);
CREATE TABLE crm_cotizaciones (
    id INTEGER PRIMARY KEY, numero TEXT NOT NULL UNIQUE, cliente_id INTEGER NOT NULL REFERENCES crm_clientes,
    vendedor_id INTEGER NOT NULL REFERENCES crm_vendedores, linea TEXT NOT NULL, estado TEXT NOT NULL);
CREATE TABLE crm_bitacora (
    cotizacion_id INTEGER NOT NULL REFERENCES crm_cotizaciones, evento TEXT NOT NULL, fecha TEXT NOT NULL);

CREATE TABLE erp_clientes (id INTEGER PRIMARY KEY, nombre TEXT NOT NULL);
CREATE TABLE erp_pedidos (
    id INTEGER PRIMARY KEY, numero TEXT NOT NULL UNIQUE, cotizacion_ref TEXT,
    cliente_id INTEGER NOT NULL REFERENCES erp_clientes, proyecto TEXT NOT NULL, estado TEXT NOT NULL,
    fecha TEXT NOT NULL, fecha_prometida TEXT NOT NULL);
CREATE TABLE erp_movimientos (
    id INTEGER PRIMARY KEY, pedido_id INTEGER NOT NULL REFERENCES erp_pedidos, tipo TEXT NOT NULL,
    fecha TEXT NOT NULL, anulado INTEGER NOT NULL DEFAULT 0);

CREATE TABLE planta_centros (id INTEGER PRIMARY KEY, nombre TEXT NOT NULL);
CREATE TABLE planta_registros (
    id INTEGER PRIMARY KEY, fecha TEXT NOT NULL, operario TEXT NOT NULL, pedido TEXT,
    centro_id INTEGER NOT NULL REFERENCES planta_centros, tipo TEXT NOT NULL, maquina TEXT,
    hora_inicio TEXT NOT NULL, hora_fin TEXT);

CREATE TABLE calidad_novedades (
    id INTEGER PRIMARY KEY, fecha TEXT NOT NULL, tipo TEXT NOT NULL, pedido TEXT NOT NULL,
    area TEXT NOT NULL, causa TEXT NOT NULL, estado TEXT NOT NULL);

CREATE INDEX ix_bitacora ON crm_bitacora (cotizacion_id);
CREATE INDEX ix_movimientos ON erp_movimientos (pedido_id);
CREATE INDEX ix_registros ON planta_registros (pedido);
"""


# Calendario laboral: lunes a sábado.

def es_habil(dia):
    return dia.weekday() != 6


def sumar(dia, dias):
    """Suma días calendario; si cae en domingo, corre al siguiente hábil en el mismo sentido."""
    resultado = dia + timedelta(dias)
    if not es_habil(resultado):
        resultado += timedelta(1 if dias >= 0 else -1)
    return resultado


def dias_habiles(desde, hasta):
    total = (hasta - desde).days + 1
    return [d for d in (desde + timedelta(n) for n in range(total)) if es_habil(d)]


def duracion(azar, paso, factor=1.0):
    mediana, dispersion = DURACION[paso]
    return max(1, round(mediana * factor * math.exp(azar.gauss(0, dispersion))))


# Cotizaciones

def fechas_solicitud(azar):
    meses = [(a, m) for a in (2025, 2026) for m in range(1, 13) if date(a, m, 1) <= CORTE]
    pesos = {(a, m): PESO_MES[m - 1] * PESO_ANIO[a] for a, m in meses}
    pesos = {(a, m): v * (ALZA_RECIENTE[1] if date(a, m, 1) >= ALZA_RECIENTE[0] else 1) for (a, m), v in pesos.items()}
    total_pesos = sum(pesos.values())
    fechas = []
    for anio, mes in meses:
        primero = date(anio, mes, 1)
        siguiente = date(anio + mes // 12, mes % 12 + 1, 1)
        habiles = dias_habiles(max(primero, date(2025, 1, 2)), min(siguiente - timedelta(1), CORTE))
        cantidad = round(TOTAL_COTIZACIONES * pesos[anio, mes] / total_pesos)
        fechas += sorted(azar.choice(habiles) for _ in range(cantidad))
    return fechas


def nueva_cotizacion(azar, solicitud, titulares):
    cliente, linea, _ = azar.choices(CLIENTES, weights=[c[2] for c in CLIENTES])[0]
    vendedor = titulares[cliente] if azar.random() < 0.82 else azar.choice(list(VENDEDORES))
    envio = sumar(solicitud, duracion(azar, "cotizar", LINEAS[linea][1]))
    aprobacion = sumar(envio, duracion(azar, "aprobar", LINEAS[linea][1]))
    return {
        "cliente": cliente, "linea": linea, "vendedor": vendedor, "solicitud": solicitud,
        "envio": envio, "aprobacion": aprobacion, "fecha_pedido": sumar(aprobacion, duracion(azar, "crear_pedido")),
    }


def escoger_ganadas(azar, cotizaciones):
    for vendedor, conversion in VENDEDORES.items():
        propias = [c for c in cotizaciones if c["vendedor"] == vendedor]
        posibles = [c for c in propias if c["fecha_pedido"] <= CORTE]
        # Muestreo sistemático en el tiempo: los pedidos no se amontonan en un solo mes.
        cuantas = round(len(propias) * conversion)
        paso = sum(LINEAS[c["linea"]][0] for c in posibles) / cuantas
        marca, acumulado = azar.random() * paso, 0.0
        for cotizacion in posibles:
            acumulado += LINEAS[cotizacion["linea"]][0]
            if acumulado > marca:
                cotizacion["ganada"] = True
                marca += paso


def cerrar_estado(azar, cotizacion):
    """Deja la cotización como se vería al corte."""
    if cotizacion.get("ganada"):
        cotizacion["estado"] = "Aprobada"
        return
    cotizacion["aprobacion"] = None
    if cotizacion["envio"] > CORTE:
        cotizacion["envio"], cotizacion["estado"] = None, "En elaboración"
    elif (CORTE - cotizacion["envio"]).days < azar.randint(20, 60) or azar.random() < 0.04:
        cotizacion["estado"] = "Enviada"
    else:
        cotizacion["estado"] = "Perdida"


# Pedidos

def programar_pedido(azar, cotizacion):
    """Plan completo del pedido, aunque parte caiga después del corte."""
    linea = cotizacion["linea"]
    factor = LINEAS[linea][1]
    creado = cotizacion["fecha_pedido"]
    saturado = SATURACION[0] <= creado <= SATURACION[1]

    fin_planeacion = sumar(creado, duracion(azar, "planeacion", factor))
    fila = duracion(azar, "espera")
    if saturado:
        fila += round(FILA_EXTRA[0] * math.exp(azar.gauss(0, FILA_EXTRA[1])))
    inicio = sumar(fin_planeacion, fila)
    fin = sumar(inicio, max(5, duracion(azar, "fabricacion", factor)))

    plazo = LINEAS[linea][2] + azar.randint(-3, 7)
    obra = 0
    if azar.random() < PROB_OBRA_SIN_LISTA:
        obra = azar.randint(8, 20)
        # La fecha se vuelve a pactar cuando el cliente avisa que la obra no está lista.
        if azar.random() < 0.8:
            plazo += obra + 2
    salida = sumar(fin, duracion(azar, "bodega") + obra)
    factura = sumar(salida, duracion(azar, "facturacion"))
    plan = dict(zip(FASES, (fin_planeacion, inicio, fin, salida, factura,
                            sumar(factura, duracion(azar, "entrega")))))
    return {
        "origen": cotizacion, "cliente": cotizacion["cliente"], "linea": linea, "fecha_pedido": creado,
        "fecha_prometida": sumar(creado, plazo), "plan": plan, "tamano": math.exp(azar.gauss(0, 0.45)),
        "tapizado": azar.random() < (0.6 if linea == "Hotelería" else 0.3),
    }


def pedido_muestra(azar, fecha_pedido, vendedor):
    """Pedido completo que se abre en la página Un pedido: fila larga y entrega 4 días tarde."""
    aprobacion = sumar(fecha_pedido, -1)
    envio = sumar(aprobacion, -10)
    cotizacion = {
        "cliente": CLIENTE_MUESTRA, "linea": "Hotelería", "vendedor": vendedor, "solicitud": sumar(envio, -4),
        "envio": envio, "aprobacion": aprobacion, "fecha_pedido": fecha_pedido, "ganada": True,
    }
    pedido = programar_pedido(azar, cotizacion)
    fechas = []
    dia = fecha_pedido
    for dias in (5, 6, 21, 2, 1, 3):
        dia = sumar(dia, dias)
        fechas.append(dia)
    pedido.update(proyecto="Habitaciones piso 3", plan=dict(zip(FASES, fechas)),
                  fecha_prometida=dia - timedelta(4), tamano=6.0, tapizado=False, muestra=True)
    return cotizacion, pedido


def asignar_proyectos(azar, pedidos):
    disponibles = {}
    for linea, (por_piso, por_sede) in ESPACIOS.items():
        nombres = [f"{e} {u}" for e in por_piso for u in PISOS + SEDES]
        nombres += [f"{e} {u}" for e in por_sede for u in SEDES]
        nombres = [n for n in nombres if n != "Habitaciones piso 3"]
        azar.shuffle(nombres)
        disponibles[linea] = nombres
    for pedido in pedidos:
        if not pedido.get("muestra"):
            pedido["proyecto"] = disponibles[pedido["linea"]].pop()


def etapa(pedido):
    """Posición en FASES de lo primero que falta; len(FASES) si ya se entregó."""
    return next((n for n, fase in enumerate(FASES) if pedido[fase] is None), len(FASES))


def cortar(pedido, posicion):
    for fase in FASES[posicion:]:
        pedido[fase] = None


def recortar_al_corte(pedido):
    """Borra lo que todavía no ha pasado."""
    pedido.update(pedido["plan"])
    for posicion, fase in enumerate(FASES):
        limite = ULTIMO_DIA_HORAS if fase == "inicio_fabricacion" else CORTE
        if pedido["plan"][fase] > limite:
            cortar(pedido, posicion)
            return


def dejar_rezagados(azar, pedidos):
    """Unos pocos pedidos viejos que siguen abiertos, como pasa en cualquier planta."""
    for desde, hasta, cuantos in REZAGADOS:
        candidatos = [p for p in pedidos if desde <= p["fecha_pedido"] <= hasta and not p.get("muestra")]
        for pedido in azar.sample(candidatos, cuantos):
            cortar(pedido, EN_BODEGA)
            pedido["rezagado"] = True


def completar_abiertos(azar, pedidos):
    """Con el pico de fin de año hay más pedidos represados en cada etapa."""
    propios = [p for p in pedidos if not p.get("muestra") and not p.get("rezagado")]
    for posicion, meta in enumerate(METAS_ABIERTOS):
        faltan = meta - sum(etapa(p) == posicion for p in pedidos)
        if faltan <= 0:
            continue
        candidatos = [p for p in propios if etapa(p) > posicion and (CORTE - p["fecha_pedido"]).days <= 74]
        candidatos.sort(key=lambda p: p["fecha_pedido"], reverse=True)
        for pedido in azar.sample(candidatos[:faltan * 2], min(faltan, len(candidatos))):
            cortar(pedido, posicion)


def ajustar_promesas(azar, pedidos):
    """Deja unos pocos atrasados recientes; a los demás abiertos ya se les pactó otra fecha."""
    abiertos = [p for p in pedidos
                if etapa(p) < len(FASES) and not p.get("muestra") and not p.get("rezagado")]
    antiguos = [p for p in abiertos if (CORTE - p["fecha_pedido"]).days >= 22]
    atrasados = [p["pedido"] for p in azar.sample(antiguos, ATRASADOS_RECIENTES)]
    for pedido in abiertos:
        if pedido["pedido"] in atrasados:
            pedido["fecha_prometida"] = sumar(CORTE, -azar.randint(2, 9))
        elif pedido["fecha_prometida"] < CORTE:
            pedido["fecha_prometida"] = sumar(CORTE, azar.randint(1, 14))


def sembrar_errores(azar, pedidos, cotizaciones):
    """Errores de digitación para la página de calidad, uno por pedido."""
    limpios = [p for p in pedidos if etapa(p) == len(FASES) and not p.get("muestra")]
    reglas = [regla for regla, casos in CASOS_POR_REGLA.items() for _ in range(casos)]
    for regla, pedido in zip(reglas, azar.sample(limpios, len(reglas))):
        cotizacion = pedido["origen"]
        pedido["error"] = regla
        if regla in ("sin_cotizacion", "cotizacion_inexistente"):
            cotizacion["borrada"] = True
            pedido["sin_referencia"] = regla == "sin_cotizacion"
        elif regla == "sin_envio":
            cotizacion["envio"] = None
        elif regla == "aprobacion_antes_envio":
            cotizacion["aprobacion"] = sumar(cotizacion["envio"], -azar.randint(1, 3))
        elif regla == "inicio_antes_pedido":
            pedido["plan"]["inicio_fabricacion"] = sumar(pedido["fecha_pedido"], -azar.randint(1, 4))
        elif regla == "fin_antes_inicio":
            pedido["fin_fabricacion"] = sumar(pedido["inicio_fabricacion"], -azar.randint(1, 3))
        elif regla == "entrega_antes_fin":
            pedido["fin_fabricacion"] = min(sumar(pedido["entrega"], azar.randint(2, 4)), CORTE)
        elif regla == "sin_factura":
            pedido["factura"] = None
    return [c for c in cotizaciones if not c.get("borrada")]


# Horas de planta

def crear_operarios(azar):
    operarios = []
    for numero, principal in enumerate(PUESTOS, start=1):
        apoyo = APOYOS[principal] if azar.random() < 0.55 else principal
        operarios.append((f"OP-{numero:02d}", principal, apoyo))
    return operarios


def trabajos_del_dia(pedidos, calendario, dia):
    """Por centro, los pedidos que ese día tienen trabajo allí."""
    por_centro = {centro: [] for centro in AVANCE_CENTRO}
    for pedido in pedidos:
        dias = calendario[pedido["pedido"]]
        if dia not in dias:
            continue
        avance = (dias[dia] + 0.5) / len(dias)
        for centro, (desde, hasta) in AVANCE_CENTRO.items():
            if desde <= avance <= hasta and (centro != 5 or pedido["tapizado"]):
                por_centro[centro].append(pedido)
    return por_centro


def jornada(azar, dia):
    """Bloques de trabajo en minutos, sin cruzar el almuerzo (12:00 a 12:45)."""
    manana = (7 * 60 + azar.choice((0, 0, 5, 10, 15)), 12 * 60 - azar.choice((0, 0, 5, 30, 60)))
    tarde = (12 * 60 + 45 + azar.choice((0, 0, 5, 15)), 16 * 60 + 30 - azar.choice((0, 0, 5, 30, 45)))
    if dia.weekday() == 5:
        return [manana] if azar.random() < 0.55 else []
    sorteo = azar.random()
    if sorteo < 0.26:
        return []
    if sorteo < 0.34:
        return [manana, tarde]
    return [manana] if sorteo < 0.70 else [tarde]


def registro(dia, operario, pedido, centro, tipo, maquina, desde, hasta):
    return {
        "fecha": dia, "operario": operario, "pedido": pedido, "id_centro": centro, "tipo": tipo,
        "maquina": maquina, "inicio": desde, "fin": hasta, "horas": hasta - desde, "estado": "OK",
    }


def registros_bloque(azar, dia, operario, centro, pedido, desde, hasta):
    prob_maquina, peso_preparacion = PERFIL_CENTRO[centro]
    if azar.random() >= prob_maquina:
        return [registro(dia, operario, pedido, centro, "Trabajo manual", "", desde, hasta)]
    maquina = azar.choice(MAQUINAS[centro])
    prob_preparar = 0.55
    if azar.random() >= prob_preparar:
        return [registro(dia, operario, pedido, centro, "Proceso", maquina, desde, hasta)]
    parte = peso_preparacion / (prob_maquina * prob_preparar) * azar.uniform(0.7, 1.3)
    cambio = desde + max(3, round((hasta - desde) * parte / 5)) * 5
    return [
        registro(dia, operario, pedido, centro, "Preparación", maquina, desde, cambio),
        registro(dia, operario, pedido, centro, "Proceso", maquina, cambio, hasta),
    ]


def registro_sin_pedido(azar, dia, operario, centro, desde, hasta):
    tipo = azar.choices(("Apoyo", "Detención", "Descanso"), weights=(6, 3, 1))[0]
    minutos = {"Apoyo": (45, 180), "Detención": (20, 100), "Descanso": (10, 20)}[tipo]
    largo = min(hasta - desde, azar.randrange(*minutos, 5))
    maquina = azar.choice(MAQUINAS[centro]) if tipo == "Detención" else ""
    return registro(dia, operario, "", centro, tipo, maquina, desde, desde + largo)


def labores_del_dia(azar, dia, operarios, trabajos, hechos, arrancan):
    filas, hoy = [], Counter()
    for operario, principal, apoyo in operarios:
        for desde, hasta in jornada(azar, dia):
            if arrancan:
                pedido = arrancan.pop()["pedido"]
                nuevas = registros_bloque(azar, dia, operario, 1, pedido, desde, hasta)
                nuevas[0]["primera"] = True
                hoy[pedido] += len(nuevas)
                hechos[pedido, 1] += 1
                filas += nuevas
                continue
            centro, otro = (principal, apoyo) if azar.random() < 0.8 else (apoyo, principal)
            # Si en sus centros no hay nada, el operario apoya donde sí hay trabajo.
            libres = []
            for opcion in (centro, otro, *sorted(trabajos, key=lambda c: -len(trabajos[c]))[:2]):
                libres = [p for p in trabajos[opcion]
                          if hoy[p["pedido"]] < MAXIMO_REGISTROS_PEDIDO_DIA * max(1, p["tamano"])]
                if libres:
                    centro = opcion
                    break
            if not libres or azar.random() < PROB_SIN_PEDIDO:
                filas.append(registro_sin_pedido(azar, dia, operario, centro, desde, hasta))
                continue
            # Primero los pedidos que aún no registran nada en ese centro.
            pesos = [p["tamano"] * (1 if hechos[p["pedido"], centro] else 4) for p in libres]
            pedido = azar.choices(libres, weights=pesos)[0]["pedido"]
            nuevas = registros_bloque(azar, dia, operario, centro, pedido, desde, hasta)
            hoy[pedido] += len(nuevas)
            hechos[pedido, centro] += 1
            filas += nuevas
    return filas


def danar_registro(azar, fila):
    fila["horas"] = None
    if azar.random() < 0.7:
        fila["fin"], fila["estado"] = None, "Sin hora de fin"
    else:
        # Error típico: digitar la hora de la tarde en formato de doce horas.
        fila["fin"] = max(60, fila["inicio"] - azar.randrange(30, 240, 5))
        fila["estado"] = "Fin antes del inicio"


def generar_labores(azar, pedidos, operarios):
    en_planta = [p for p in pedidos if p["inicio_fabricacion"] and p.get("error") != "sin_horas"]
    calendario = {}
    for pedido in en_planta:
        fin = pedido["plan"]["fin_fabricacion"]
        if not pedido["fin_fabricacion"] and etapa(pedido) < len(FASES):
            fin = max(fin, sumar(CORTE, azar.randint(2, 8)))
        dias = dias_habiles(pedido["plan"]["inicio_fabricacion"], fin)
        calendario[pedido["pedido"]] = {d: n for n, d in enumerate(dias)}

    filas, hechos = [], Counter()
    primer_dia = min(p["plan"]["inicio_fabricacion"] for p in en_planta)
    for dia in dias_habiles(primer_dia, ULTIMO_DIA_HORAS):
        arrancan = [p for p in en_planta if p["plan"]["inicio_fabricacion"] == dia]
        trabajos = trabajos_del_dia(en_planta, calendario, dia)
        filas += labores_del_dia(azar, dia, operarios, trabajos, hechos, arrancan)
    for fila in filas:
        protegida = fila.get("primera") or fila["pedido"] == f"P-{PEDIDO_MUESTRA}"
        if not protegida and azar.random() < PROB_REGISTRO_MALO:
            danar_registro(azar, fila)
    return filas


# Calidad de producto

def novedad(fecha, tipo, pedido, area, causa, azar):
    abierta = azar.random() < (0.65 if (CORTE - fecha).days < 30 else 0.04)
    return {"fecha": fecha, "tipo": tipo, "pedido": pedido, "area": area, "causa": causa,
            "estado": "Abierta" if abierta else "Cerrada"}


def generar_novedades(azar, pedidos):
    sanos = [p for p in pedidos if not p.get("error") and not p.get("muestra")]
    filas = []
    for anio in (2025, 2026):
        entregados = [p for p in sanos if p["entrega"] and p["entrega"].year == anio]
        for pedido in azar.sample(entregados, round(len(entregados) * PARTE_CON_RECLAMO)):
            area = azar.choices(list(CAUSAS_RECLAMO), weights=(5, 2, 2, 1))[0]
            fecha = min(sumar(pedido["entrega"], azar.randint(1, 15)), CORTE)
            filas.append(novedad(fecha, "Reclamo", pedido["pedido"], area, azar.choice(CAUSAS_RECLAMO[area]), azar))

    fabricados = [p for p in sanos if p["fin_fabricacion"]]
    pesos = [(1.8 if p["linea"] == "Salud" else 1.0) * p["tamano"] for p in fabricados]
    for pedido in azar.choices(fabricados, weights=pesos, k=TOTAL_NO_CONFORMES):
        saturado = SATURACION[0] <= pedido["fecha_pedido"] <= SATURACION[1]
        areas = list(CAUSAS_NO_CONFORME)
        area = azar.choices(areas, weights=[6 if saturado and a == "Acabado" else 2 for a in areas])[0]
        fecha = azar.choice(dias_habiles(pedido["inicio_fabricacion"], pedido["fin_fabricacion"]))
        filas.append(novedad(fecha, "No conforme", pedido["pedido"], area,
                             azar.choice(CAUSAS_NO_CONFORME[area]), azar))
    return sorted(filas, key=lambda f: (f["fecha"], f["pedido"], f["tipo"]))


# Sistemas simulados

def texto(valor):
    return valor.isoformat() if isinstance(valor, date) else valor


def hora(minutos):
    return None if minutos is None else f"{minutos // 60:02d}:{minutos % 60:02d}"


def insertar(base, tabla, filas):
    marcas = ", ".join("?" * len(filas[0]))
    base.executemany(f"INSERT INTO {tabla} VALUES ({marcas})", [[texto(v) for v in f] for f in filas])


def bitacora(azar, numero, cotizacion):
    """Eventos de una cotización. Algunas se reenvían; el que vale es el primer envío."""
    eventos = [(numero, "Solicitud", cotizacion["solicitud"])]
    envio, aprobacion = cotizacion["envio"], cotizacion["aprobacion"]
    if envio:
        eventos.append((numero, "Envío", envio))
        margen = ((aprobacion or CORTE) - envio).days
        if margen > 2 and azar.random() < PROB_REENVIO:
            for _ in range(azar.choice((1, 1, 2))):
                eventos.append((numero, "Envío", sumar(envio, azar.randint(1, margen - 2))))
    if aprobacion:
        eventos.append((numero, "Aprobación", aprobacion))
    return eventos


def llenar_crm(azar, base, cotizaciones):
    clientes = {c[0]: n for n, c in enumerate(CLIENTES, start=1)}
    vendedores = {v: n for n, v in enumerate(VENDEDORES, start=1)}
    insertar(base, "crm_clientes", [(n, c) for c, n in clientes.items()])
    insertar(base, "crm_vendedores", [(n, v) for v, n in vendedores.items()])
    insertar(base, "crm_cotizaciones",
             [(n, c["cotizacion"], clientes[c["cliente"]], vendedores[c["vendedor"]], c["linea"], c["estado"])
              for n, c in enumerate(cotizaciones, start=1)])
    insertar(base, "crm_bitacora",
             [e for n, c in enumerate(cotizaciones, start=1) for e in bitacora(azar, n, c)])


def movimientos(azar, pedidos):
    """Movimientos del ERP, con algunos anulados y vueltos a digitar."""
    filas = []
    for numero, pedido in enumerate(pedidos, start=1):
        for campo, tipo in MOVIMIENTOS.items():
            fecha = pedido[campo]
            anular = azar.random() < PROB_ANULADO or (campo == "factura" and pedido.get("error") == "sin_factura")
            if anular:
                equivocada = sumar(fecha or pedido["plan"][campo], azar.choice((-3, -2, 2, 4)))
                filas.append((numero, tipo, min(equivocada, CORTE), 1))
            if fecha:
                filas.append((numero, tipo, fecha, 0))
    return [(n, *fila) for n, fila in enumerate(filas, start=1)]


def llenar_erp(azar, base, pedidos):
    # El ERP lleva su propio maestro de clientes, con códigos distintos a los del CRM.
    clientes = {c: n for n, c in enumerate(sorted(c[0] for c in CLIENTES), start=1)}
    insertar(base, "erp_clientes", [(n, c) for c, n in clientes.items()])
    insertar(base, "erp_pedidos",
             [(n, p["pedido"], p["cotizacion"], clientes[p["cliente"]], p["proyecto"], p["estado"],
               p["fecha_pedido"], p["fecha_prometida"]) for n, p in enumerate(pedidos, start=1)])
    insertar(base, "erp_movimientos", movimientos(azar, pedidos))


def llenar_planta_y_calidad(base, labores, novedades):
    insertar(base, "planta_centros", list(enumerate(CENTROS, start=1)))
    insertar(base, "planta_registros",
             [(n, f["fecha"], f["operario"], f["pedido"] or None, f["id_centro"], f["tipo"],
               f["maquina"] or None, hora(f["inicio"]), hora(f["fin"])) for n, f in enumerate(labores, start=1)])
    insertar(base, "calidad_novedades",
             [(n, f["fecha"], f["tipo"], f["pedido"], f["area"], f["causa"], f["estado"])
              for n, f in enumerate(novedades, start=1)])


def llenar_sistemas(azar, cotizaciones, pedidos, labores, novedades):
    BASE.unlink(missing_ok=True)
    base = sqlite3.connect(BASE)
    with base:
        base.executescript(ESQUEMA)
        llenar_crm(azar, base, cotizaciones)
        llenar_erp(azar, base, pedidos)
        llenar_planta_y_calidad(base, labores, novedades)
    base.close()


def main():
    azar = random.Random(SEMILLA)
    titulares = {c[0]: list(VENDEDORES)[i % len(VENDEDORES)] for i, c in enumerate(CLIENTES)}
    cotizaciones = [nueva_cotizacion(azar, f, titulares) for f in fechas_solicitud(azar)]
    escoger_ganadas(azar, cotizaciones)

    ganadas = sorted((c for c in cotizaciones if c.get("ganada")), key=lambda c: c["fecha_pedido"])
    pedidos = [programar_pedido(azar, c) for c in ganadas]
    posicion = PEDIDO_MUESTRA - 1001
    cotizacion, muestra = pedido_muestra(azar, pedidos[posicion - 1]["fecha_pedido"], titulares[CLIENTE_MUESTRA])
    pedidos.insert(posicion, muestra)
    cotizaciones.append(cotizacion)

    for fila in cotizaciones:
        cerrar_estado(azar, fila)
    cotizaciones.sort(key=lambda c: c["solicitud"])
    for numero, fila in enumerate(cotizaciones, start=5001):
        fila["cotizacion"] = f"C-{numero}"

    asignar_proyectos(azar, pedidos)
    for numero, pedido in enumerate(pedidos, start=1001):
        pedido["pedido"] = f"P-{numero}"
        recortar_al_corte(pedido)
    dejar_rezagados(azar, pedidos)
    completar_abiertos(azar, pedidos)
    ajustar_promesas(azar, pedidos)
    cotizaciones = sembrar_errores(azar, pedidos, cotizaciones)

    labores = generar_labores(azar, pedidos, crear_operarios(azar))
    novedades = generar_novedades(azar, pedidos)

    for pedido in pedidos:
        pedido["estado"] = "Entregado" if pedido["entrega"] else "Abierto"
        pedido["cotizacion"] = None if pedido.get("sin_referencia") else pedido["origen"]["cotizacion"]
    llenar_sistemas(azar, cotizaciones, pedidos, labores, novedades)


if __name__ == "__main__":
    main()
