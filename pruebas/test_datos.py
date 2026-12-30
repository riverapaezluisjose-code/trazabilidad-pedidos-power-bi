import csv
import shutil
import sqlite3
import subprocess
import sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
DATOS = RAIZ / "datos"
ARCHIVOS = ("cotizaciones.csv", "pedidos.csv", "labores.csv", "centros.csv", "novedades_calidad.csv")
CORTE = date(2026, 11, 30)
FABRICACION = ("Preparación", "Proceso", "Trabajo manual")
ETAPAS = ("Cotización", "Planeación", "Espera de fabricación", "Fabricación", "Bodega", "Facturación", "Entrega")
PASOS = ("fin_planeacion", "fin_fabricacion", "salida_bodega", "factura", "entrega")


def leer(nombre):
    with open(DATOS / nombre, encoding="utf-8", newline="") as archivo:
        return list(csv.DictReader(archivo))


def fecha(texto):
    return date.fromisoformat(texto) if texto else None


@pytest.fixture(scope="module")
def generado(tmp_path_factory):
    """Copia los scripts y las consultas a otra carpeta y ejecuta todo desde cero."""
    destino = tmp_path_factory.mktemp("copia")
    shutil.copytree(RAIZ / "sql", destino / "sql")
    (destino / "datos").mkdir()
    for script in ("generar_datos.py", "extraer.py"):
        copia = shutil.copy(DATOS / script, destino / "datos")
        subprocess.run([sys.executable, copia], check=True, timeout=60)
    return destino / "datos"


@pytest.fixture(scope="module")
def base(generado):
    conexion = sqlite3.connect(generado / "sistemas.db")
    yield conexion
    conexion.close()


@pytest.fixture(scope="module")
def cotizaciones():
    return {c["cotizacion"]: c for c in leer("cotizaciones.csv")}


@pytest.fixture(scope="module")
def pedidos():
    return leer("pedidos.csv")


@pytest.fixture(scope="module")
def labores():
    return leer("labores.csv")


@pytest.fixture(scope="module")
def novedades():
    return leer("novedades_calidad.csv")


@pytest.fixture(scope="module")
def inicios(labores):
    """Primer día con horas válidas de fabricación de cada pedido."""
    primeros = {}
    for fila in labores:
        if fila["tipo"] in FABRICACION and fila["estado"] == "OK":
            dia = fecha(fila["fecha"])
            primeros[fila["pedido"]] = min(dia, primeros.get(fila["pedido"], dia))
    return primeros


def problemas(pedido, cotizacion, inicio):
    """Las mismas reglas de 'Qué corregir' del modelo."""
    creado, fin = fecha(pedido["fecha_pedido"]), fecha(pedido["fin_fabricacion"])
    entrega = fecha(pedido["entrega"])
    envio = fecha(cotizacion["envio"]) if cotizacion else None
    aprobacion = fecha(cotizacion["aprobacion"]) if cotizacion else None
    reglas = {
        "No dice de qué cotización viene": not pedido["cotizacion"],
        "El número de cotización no aparece en el CRM": bool(pedido["cotizacion"]) and cotizacion is None,
        "El CRM no dice cuándo se envió la cotización": cotizacion is not None and envio is None,
        "Aprobada antes de enviarse": envio and aprobacion and aprobacion < envio,
        "La planta empezó antes de crear el pedido": inicio and inicio < creado,
        "La fabricación termina antes de empezar": fin and inicio and fin < inicio,
        "Fabricado y sin horas en planta": fin and not inicio,
        "Entregado antes de terminar de fabricar": entrega and fin and entrega < fin,
        "Entregado y sin facturar": entrega and not pedido["factura"],
        "Lleva más de 120 días sin entregarse": not entrega and (CORTE - creado).days > 120,
    }
    return [nombre for nombre, falla in reglas.items() if falla]


@pytest.fixture(scope="module")
def revision(pedidos, cotizaciones, inicios):
    return {p["pedido"]: problemas(p, cotizaciones.get(p["cotizacion"]), inicios.get(p["pedido"])) for p in pedidos}


def etapa(pedido, inicios):
    if pedido["factura"]:
        return "Entrega"
    if pedido["salida_bodega"]:
        return "Facturación"
    if pedido["fin_fabricacion"]:
        return "Bodega"
    if pedido["pedido"] in inicios:
        return "Fabricación"
    return "Espera de fabricación" if pedido["fin_planeacion"] else "Planeación"


def test_volver_a_generar_y_extraer_da_los_mismos_archivos(generado):
    for nombre in ARCHIVOS:
        nuevo = (generado / nombre).read_bytes().replace(b"\r\n", b"\n")
        assert nuevo == (DATOS / nombre).read_bytes().replace(b"\r\n", b"\n"), nombre


@pytest.mark.parametrize("nombre, llave", [
    ("cotizaciones.csv", "cotizacion"), ("pedidos.csv", "pedido"), ("centros.csv", "id_centro"),
])
def test_llaves_unicas(nombre, llave):
    valores = [fila[llave] for fila in leer(nombre)]
    assert all(valores)
    assert len(valores) == len(set(valores))


def test_pedidos_coinciden_con_su_cotizacion(pedidos, cotizaciones):
    usos = Counter(p["cotizacion"] for p in pedidos if p["cotizacion"])
    assert max(usos.values()) == 1
    for p in pedidos:
        cotizacion = cotizaciones.get(p["cotizacion"])
        if cotizacion:
            assert cotizacion["estado"] == "Aprobada"
            assert cotizacion["cliente"] == p["cliente"]
        assert p["estado"] == ("Entregado" if p["entrega"] else "Abierto")


def test_labores_y_novedades_apuntan_a_algo_que_existe(pedidos, labores, novedades):
    numeros = {p["pedido"] for p in pedidos}
    centros = {c["id_centro"] for c in leer("centros.csv")}
    for fila in labores:
        assert fila["id_centro"] in centros
        if fila["tipo"] in FABRICACION:
            assert fila["pedido"] in numeros
        else:
            assert fila["pedido"] == ""
    assert {n["pedido"] for n in novedades} <= numeros


def test_no_hay_hechos_despues_del_corte(cotizaciones, pedidos, labores, novedades):
    columnas = [
        (cotizaciones.values(), ("solicitud", "envio", "aprobacion")),
        (pedidos, ("fecha_pedido", *PASOS)),
        (labores, ("fecha",)),
        (novedades, ("fecha",)),
    ]
    for filas, nombres in columnas:
        for fila in filas:
            for nombre in nombres:
                assert not fila[nombre] or date(2025, 1, 1) <= fecha(fila[nombre]) <= CORTE


def test_no_hay_actividad_en_domingo(pedidos, labores):
    fechas = [fecha(f["fecha"]) for f in labores]
    fechas += [fecha(p[c]) for p in pedidos for c in PASOS if p[c]]
    assert all(d.weekday() != 6 for d in fechas)


def test_pedidos_sanos_tienen_las_fechas_en_secuencia(pedidos, cotizaciones, inicios, revision):
    for p in pedidos:
        if revision[p["pedido"]]:
            continue
        c = cotizaciones[p["cotizacion"]]
        cadena = [fecha(c["solicitud"]), fecha(c["envio"]), fecha(c["aprobacion"]), fecha(p["fecha_pedido"]),
                  fecha(p["fin_planeacion"]), inicios.get(p["pedido"]), fecha(p["fin_fabricacion"]),
                  fecha(p["salida_bodega"]), fecha(p["factura"]), fecha(p["entrega"])]
        presentes = [d for d in cadena if d]
        assert presentes == sorted(presentes), p["pedido"]
        hecho = [bool(p[c]) for c in PASOS]
        assert hecho == sorted(hecho, reverse=True), p["pedido"]


def test_labores_de_pedidos_sanos_caen_dentro_de_la_fabricacion(pedidos, labores, revision):
    rangos = {p["pedido"]: (fecha(p["fin_planeacion"]), fecha(p["fin_fabricacion"]) or CORTE)
              for p in pedidos if not revision[p["pedido"]] and p["fin_planeacion"]}
    for fila in labores:
        if fila["pedido"] in rangos:
            desde, hasta = rangos[fila["pedido"]]
            assert desde <= fecha(fila["fecha"]) <= hasta


def test_casos_por_corregir(revision):
    afectados = [r for r in revision.values() if r]
    assert 0.04 <= len(afectados) / len(revision) <= 0.08
    casos = Counter(regla for r in afectados for regla in r)
    assert len(casos) == 10
    assert all(2 <= n <= 4 for n in casos.values()), casos


def test_horas_cuadran_y_no_se_cruzan(labores):
    por_dia = {}
    malos = 0
    for fila in labores:
        if fila["estado"] != "OK":
            malos += 1
            assert fila["horas"] == ""
            continue
        inicio, fin = (int(fila[c][:2]) * 60 + int(fila[c][3:]) for c in ("inicio", "fin"))
        assert 7 * 60 <= inicio < fin <= 16 * 60 + 30
        assert fin <= 12 * 60 or inicio >= 12 * 60 + 45
        assert float(fila["horas"]) == pytest.approx((fin - inicio) / 60, abs=0.006)
        por_dia.setdefault((fila["operario"], fila["fecha"]), []).append((inicio, fin))
    for tramos in por_dia.values():
        tramos.sort()
        assert all(anterior[1] <= siguiente[0] for anterior, siguiente in zip(tramos, tramos[1:]))
    assert 0.008 <= malos / len(labores) <= 0.016


def test_carga_semanal_pareja(labores):
    semanas = Counter()
    for fila in labores:
        dia = fecha(fila["fecha"])
        lunes = dia - timedelta(dia.weekday())
        if lunes.year == 2026 and fila["estado"] == "OK" and fila["tipo"] in FABRICACION:
            semanas[lunes] += float(fila["horas"])
    cargas = sorted(semanas.values())
    mediana = cargas[len(cargas) // 2]
    # Se toleran dos semanas flojas al año.
    assert cargas[2] > 0.6 * mediana
    assert cargas[-1] < 1.35 * mediana


def test_porcentajes_dentro_de_rango(cotizaciones, pedidos, labores, novedades):
    for vendedor in {c["vendedor"] for c in cotizaciones.values()}:
        propias = [c for c in cotizaciones.values() if c["vendedor"] == vendedor]
        aprobadas = sum(c["estado"] == "Aprobada" for c in propias)
        assert 0.27 <= aprobadas / len(propias) <= 0.53, vendedor

    entregados = [p for p in pedidos if p["entrega"]]
    a_tiempo = sum(p["entrega"] <= p["fecha_prometida"] for p in entregados)
    assert 0.77 <= a_tiempo / len(entregados) <= 0.86

    for centro in {f["id_centro"] for f in labores}:
        horas = Counter()
        for f in labores:
            if f["id_centro"] == centro and f["estado"] == "OK" and f["tipo"] in FABRICACION:
                horas[f["tipo"]] += float(f["horas"])
        assert 0.14 <= horas["Preparación"] / sum(horas.values()) <= 0.24, centro

    reclamados = {n["pedido"] for n in novedades if n["tipo"] == "Reclamo"}
    for anio in ("2025", "2026"):
        del_anio = {p["pedido"] for p in entregados if p["entrega"].startswith(anio)}
        assert 0.04 <= len(reclamados & del_anio) / len(del_anio) <= 0.06


def test_pedidos_abiertos(pedidos, inicios):
    abiertos = [p for p in pedidos if p["estado"] == "Abierto"]
    assert 45 <= len(abiertos) <= 60
    assert 6 <= sum(fecha(p["fecha_prometida"]) < CORTE for p in abiertos) <= 10
    assert 2 <= sum((CORTE - fecha(p["fecha_pedido"])).days > 75 for p in abiertos) <= 3
    assert len({etapa(p, inicios) for p in abiertos}) == 6


def test_pedido_de_muestra(pedidos, cotizaciones, labores, inicios, revision):
    muestra = next(p for p in pedidos if p["pedido"] == "P-1350")
    assert muestra["proyecto"] == "Habitaciones piso 3"
    assert muestra["cliente"] == "Hotel Bruma Alta"
    assert cotizaciones[muestra["cotizacion"]]["linea"] == "Hotelería"
    assert all(muestra.values()) and all(cotizaciones[muestra["cotizacion"]].values())
    assert not revision["P-1350"]
    assert (fecha(muestra["entrega"]) - fecha(muestra["fecha_prometida"])).days == 4
    assert 5 <= (inicios["P-1350"] - fecha(muestra["fin_planeacion"])).days <= 8
    assert 18 <= (fecha(muestra["fin_fabricacion"]) - inicios["P-1350"]).days <= 25
    propias = [f for f in labores if f["pedido"] == "P-1350"]
    assert len(propias) >= 40
    assert len({f["id_centro"] for f in propias}) == 6


def test_los_movimientos_anulados_no_llegan_a_los_archivos(base, pedidos):
    tipos = dict(zip(PASOS, ("Planeación", "Producto terminado", "Salida de bodega", "Factura", "Entrega")))
    vigentes = set(base.execute(
        "SELECT p.numero, m.tipo, m.fecha FROM erp_movimientos m JOIN erp_pedidos p ON p.id = m.pedido_id "
        "WHERE m.anulado = 0"))
    anulados = base.execute("SELECT COUNT(*) FROM erp_movimientos WHERE anulado = 1").fetchone()[0]
    assert anulados > 50
    assert {(p["pedido"], tipos[c], p[c]) for p in pedidos for c in PASOS if p[c]} == vigentes


def test_cuenta_el_primer_envio(base, cotizaciones):
    reenviadas = base.execute(
        "SELECT q.numero, MIN(b.fecha), MAX(b.fecha) FROM crm_bitacora b "
        "JOIN crm_cotizaciones q ON q.id = b.cotizacion_id WHERE b.evento = 'Envío' "
        "GROUP BY q.numero HAVING COUNT(*) > 1").fetchall()
    assert len(reenviadas) > 50
    assert any(primero < ultimo for _, primero, ultimo in reenviadas)
    for numero, primero, _ in reenviadas:
        assert cotizaciones[numero]["envio"] == primero


def test_cuellos_de_botella_coincide_con_el_calculo_en_python(base, pedidos, cotizaciones, inicios):
    dias = {}
    for p in pedidos:
        cotizacion = cotizaciones.get(p["cotizacion"])
        fechas = [fecha(cotizacion["solicitud"]) if cotizacion else None, fecha(p["fecha_pedido"]),
                  fecha(p["fin_planeacion"]), inicios.get(p["pedido"]), fecha(p["fin_fabricacion"]),
                  fecha(p["salida_bodega"]), fecha(p["factura"]), fecha(p["entrega"])]
        for nombre, desde, hasta in zip(ETAPAS, fechas, fechas[1:]):
            if desde and hasta and hasta >= desde:
                dias.setdefault((p["fecha_pedido"][:7], nombre), []).append((hasta - desde).days)

    cursor = base.execute((RAIZ / "sql" / "cuellos_de_botella.sql").read_text(encoding="utf-8"))
    columnas = [c[0] for c in cursor.description]
    filas = [dict(zip(columnas, fila)) for fila in cursor]
    assert {(f["mes"], f["etapa"]) for f in filas} == set(dias)

    for f in filas:
        propios = dias[f["mes"], f["etapa"]]
        promedio = sum(propios) / len(propios)
        todos = [d for (_, nombre), valores in dias.items() if nombre == f["etapa"] for d in valores]
        usual = sum(todos) / len(todos)
        del_mes = [sum(v) / len(v) for (mes, _), v in dias.items() if mes == f["mes"]]
        assert f["pedidos"] == len(propios)
        assert f["dias_promedio"] == pytest.approx(promedio, abs=0.006)
        assert f["dias_usuales"] == pytest.approx(usual, abs=0.006)
        assert f["frente_a_lo_usual"] == pytest.approx(promedio / usual, abs=0.006)
        assert f["puesto_en_el_mes"] == 1 + sum(otro > promedio + 1e-9 for otro in del_mes)
