"""Consulta los sistemas simulados y escribe los CSV que lee el informe.

Uso: python datos/generar_datos.py && python datos/extraer.py
"""
import csv
import sqlite3
from pathlib import Path

CARPETA = Path(__file__).resolve().parent
BASE = CARPETA / "sistemas.db"
CONSULTAS = CARPETA.parent / "sql"
# Cada archivo sale de la consulta del mismo nombre.
ARCHIVOS = ("cotizaciones", "pedidos", "labores", "centros", "novedades_calidad")


def consultar(base, nombre):
    cursor = base.execute((CONSULTAS / f"{nombre}.sql").read_text(encoding="utf-8"))
    columnas = [columna[0] for columna in cursor.description]
    return columnas, cursor.fetchall()


def escribir(nombre, columnas, filas):
    with open(CARPETA / f"{nombre}.csv", "w", encoding="utf-8", newline="\n") as archivo:
        salida = csv.writer(archivo, lineterminator="\n")
        salida.writerow(columnas)
        salida.writerows(filas)


def main():
    if not BASE.exists():
        raise SystemExit("Falta datos/sistemas.db. Ejecute primero: python datos/generar_datos.py")
    base = sqlite3.connect(BASE)
    for nombre in ARCHIVOS:
        escribir(nombre, *consultar(base, nombre))
    base.close()


if __name__ == "__main__":
    main()
