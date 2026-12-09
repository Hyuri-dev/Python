from numpy import rint
import pandas as pd
import openpyxl
from openpyxl.worksheet.worksheet import Worksheet
import os
import re

ruta_archivo_pedidos = "C:\\Users\\Personal\\python\\Python\\hello_python\\data_analisis\\convertidorPedidos\\src\\assets\\pedidos.xlsx"
ruta_plantilla_pedidos = "C:\\Users\\Personal\\python\\Python\\hello_python\\data_analisis\\convertidorPedidos\\src\\assets\\plantilla_pedidos.xlsx"
ruta_salida = "C:\\Users\\Personal\\Documents\\script_filtro"
ruta_modelo = ""



# Mapa de equivalencias para que la búsqueda tolere tildes, Ñ o el símbolo 
EQUIVALENCIAS = {
    "A": r"[AÁÀÄ\ufffd]",
    "E": r"[EÉÈË\ufffd]",
    "I": r"[IÍÌÏ\ufffd]",
    "O": r"[OÓÒÖ\ufffd]",
    "U": r"[UÚÙÜ\ufffd]",
    "Ñ": r"[ÑN\ufffd]",
}

def construir_patron(zona: str) -> str:
    partes = [EQUIVALENCIAS.get(c.upper(), re.escape(c)) for c in zona]
    patron = r"\b" + "".join(partes) + r"\b"
    
    # Si la zona es exactamente "CENTRO", ignorar si dice "CENTRO COMERCIAL"
    if zona.strip().upper() == "CENTRO":
        patron += r"(?!\s+COMERCIAL\b)"
        
    return patron

def extraer_zona_original(direccion: str, zonas: list[str]) -> str:
    if not isinstance(direccion, str) or not direccion.strip():
        return "Sin dirección"

    # Si la dirección menciona una ciudad específica junto a "SECTOR CENTRO", priorizar la ciudad
    for ciudad in ["CAGUA", "TURMERO", "SAN MATEO", "LA VICTORIA"]:
        match_ciudad = re.search(rf"\b{ciudad}\b", direccion, flags=re.IGNORECASE)
        if match_ciudad:
            return match_ciudad.group(0)

    for zona in sorted(zonas, key=len, reverse=True):
        patron = construir_patron(zona)
        match = re.search(patron, direccion, flags=re.IGNORECASE)
        if match:
            return match.group(0)

    # Respaldo ampliado hasta 7 palabras después de BARRIO / URB / SECTOR
    match_fallback = re.search(
        r"\b(?:BARRIO|URB(?:ANIZACION)?|SECTOR)\s+([^\s,]+(?:\s+[^\s,]+){0,6}?)(?=\s+(?:MARACAY|ARAGUA|EDO|ESTADO|ZONA|CALLE|AV|LOCAL|CASA|NRO|$))",
        direccion,
        flags=re.IGNORECASE,
    )
    if match_fallback:
        return match_fallback.group(1)

    return "Zona no identificada"

def procesar_pedidos(ruta_archivo: str, ruta_mapeo: str, ruta_salida: str, ruta_modelo: str, ruta_zonas: str) -> dict:
    # 1. Validar que los archivos existan antes de abrirlos
    for nombre, ruta in [("Pedidos", ruta_archivo), ("Mapeo", ruta_mapeo), ("Modelo", ruta_modelo), ("Zonas", ruta_zonas)]:
        if not os.path.exists(ruta):
            raise FileNotFoundError(f"No se encontró el archivo de {nombre} en la ruta configurada.")
    
    df_zonas = pd.read_excel(ruta_zonas,sheet_name="ZONAS")
    zonas_conocidas = (
      df_zonas.iloc[:,0].dropna().astype(str).str.strip().tolist()
    )
    if not zonas_conocidas:
      raise ValueError("El archivo de zonas esta vacio")

    # 2. Leer y validar columnas del archivo de pedidos
    try:
        df = pd.read_excel(ruta_archivo, skiprows=9)
    except Exception as e:
        raise ValueError(f"No se pudo leer el Excel de pedidos. Verifica que no esté corrupto. ({e})")

    df.columns = df.columns.astype(str).str.strip()

    columnas_requeridas = {'Nombre Cliente', 'Nombre Producto', '# Ref. Pedido', 'Cantidad Pedida', 'Comentarios'}
    faltantes = columnas_requeridas - set(df.columns)
    if faltantes:
        raise ValueError(f"Faltan columnas en el archivo de pedidos: {', '.join(faltantes)}")

    df = df.dropna(subset=['Nombre Cliente', 'Nombre Producto'])
    if df.empty:
        raise ValueError("El archivo no contiene pedidos válidos después de la fila 10.")

    df['Comentarios'] = df['Comentarios'].fillna('-')
    
    df['Zona'] = df['Dirección'].apply(lambda d: extraer_zona_original(d, zonas_conocidas))

    # 3. Pivot Table
    pivot = df.pivot_table(
        index=['Nombre Cliente', '# Ref. Pedido', 'Comentarios', 'Zona', 'Nombre Vendedor'],
        columns='Nombre Producto',
        values='Cantidad Pedida',
        aggfunc='sum',
        fill_value=0,
        sort=False
    ).reset_index()

    pivot['ref'] = pd.to_numeric(pivot['# Ref. Pedido'], errors='coerce')
    
    pivot = pivot.sort_values(by=['# Ref. Pedido', 'Nombre Cliente'], ascending=[False, True])

    # 4. Validar archivo de mapeo
    df_map = pd.read_excel(ruta_mapeo)
    if not {'PRODUCTOS-SISTEMA', 'COLUMNA-PLANTILLA'}.issubset(df_map.columns):
        raise ValueError("El archivo de mapeo debe tener las columnas 'PRODUCTOS-SISTEMA' y 'COLUMNA-PLANTILLA'.")

    mapeo_productos = dict(zip(df_map['PRODUCTOS-SISTEMA'], df_map['COLUMNA-PLANTILLA']))
    productos_en_pedido = set(df['Nombre Producto'].unique())
    no_mapeados = sorted(list(productos_en_pedido - set(mapeo_productos.keys())))

    # 5. Abrir plantilla y validar hoja
    wb_plantilla = openpyxl.load_workbook(ruta_modelo)
    if "DIACENCA" not in wb_plantilla.sheetnames:
        raise ValueError("La plantilla seleccionada no contiene la hoja 'DIACENCA'.")
    
    ws: Worksheet = wb_plantilla["DIACENCA"]  # type: ignore

    col_map = {
        str(ws.cell(row=1, column=col).value).strip().lower(): col
        for col in range(1, ws.max_column + 1)
        if ws.cell(row=1, column=col).value
    }

    col_ref_idx = col_map.get("# ref. pedido") or 7
    col_client_idx = col_map.get("cliente") or 9
    col_comentario_idx = col_map.get("comentario") or 2
    col_zona_idx = col_map.get("zona") or 6
    col_vendedor_idx = col_map.get("vendedor") or 4

    for i, (_, row) in enumerate(pivot.iterrows()):
        fila_actual = 2 + i
        ws.cell(row=fila_actual, column=col_client_idx, value=str(row['Nombre Cliente']))
        ws.cell(row=fila_actual, column=col_comentario_idx, value=str(row['Comentarios']))
        ws.cell(row=fila_actual, column=col_ref_idx, value=row['# Ref. Pedido'])
        ws.cell(row=fila_actual, column=col_zona_idx, value=row['Zona'])
        ws.cell(row=fila_actual, column=col_vendedor_idx, value=row['Nombre Vendedor'])

        for prod_sistema, header_plantilla in mapeo_productos.items():
            if prod_sistema in row and row[prod_sistema] > 0:
                col_idx = col_map.get(str(header_plantilla).strip().lower())
                if col_idx:
                    ws.cell(row=fila_actual, column=col_idx, value=row[prod_sistema])

    # 6. Guardar verificando si el archivo destino está abierto en Excel
    salida = os.path.join(ruta_salida, "pedidos_convertidos_diacenca.xlsx")
    try:
        wb_plantilla.save(salida)
    except PermissionError:
        raise PermissionError("Cierra 'pedidos_convertidos_diacenca.xlsx' en Excel antes de volver a generar el archivo.")

    # Retornamos un resumen estructurado hacia Flet
    return {
        "archivo_salida": salida,
        "total_clientes": len(pivot),
        "no_mapeados": no_mapeados
    }

#  NOVO
def procesar_pedidos_novo(ruta_archivo: str, ruta_mapeo: str, ruta_salida: str, ruta_modelo: str, ruta_zonas: str) -> dict:
    # 1. Validar que los archivos existan
    for nombre, ruta in [("Pedidos", ruta_archivo), ("Mapeo", ruta_mapeo), ("Modelo", ruta_modelo), ("Zonas", ruta_zonas)]:
        if not os.path.exists(ruta):
            raise FileNotFoundError(f"No se encontró el archivo de {nombre} en la ruta configurada.")

    df_zonas = pd.read_excel(ruta_zonas, sheet_name="ZONAS")
    zonas_conocidas = (
        df_zonas.iloc[:, 0].dropna().astype(str).str.strip().tolist()
    )
    if not zonas_conocidas:
        raise ValueError("El archivo de zonas está vacío.")

    # 2. Leer y validar archivo de pedidos
    try:
        df = pd.read_excel(ruta_archivo, skiprows=9)
    except Exception as e:
        raise ValueError(f"No se pudo leer el Excel de pedidos. Verifica que no esté corrupto. ({e})")

    df.columns = df.columns.astype(str).str.strip()

    columnas_requeridas = {'Nombre Cliente', 'Nombre Producto', '# Ref. Pedido', 'Cantidad Pedida', 'Comentarios', 'Dirección'}
    faltantes = columnas_requeridas - set(df.columns)
    if faltantes:
        raise ValueError(f"Faltan columnas en el archivo de pedidos: {', '.join(faltantes)}")

    df = df.dropna(subset=['Nombre Cliente', 'Nombre Producto'])
    if df.empty:
        raise ValueError("El archivo no contiene pedidos válidos después de la fila 10.")

    df['Comentarios'] = df['Comentarios'].fillna('-')
    df['Zona'] = df['Dirección'].apply(lambda d: extraer_zona_original(d, zonas_conocidas))

    # 3. Pivot Table (incluyendo 'Zona')
    pivot = df.pivot_table(
        index=['Nombre Cliente', '# Ref. Pedido', 'Comentarios', 'Zona', 'Nombre Vendedor'],
        columns='Nombre Producto',
        values='Cantidad Pedida',
        aggfunc='sum',
        fill_value=0,
        sort=False
    ).reset_index()

    pivot['ref'] = pd.to_numeric(pivot['# Ref. Pedido'], errors='coerce')
    pivot = pivot.sort_values(by=['# Ref. Pedido', 'Nombre Cliente'], ascending=[False, True])

    # 4. Diccionario de mapeo
    df_map = pd.read_excel(ruta_mapeo)
    if not {'PRODUCTOS-SISTEMA', 'COLUMNA-PLANTILLA'}.issubset(df_map.columns):
        raise ValueError("El archivo de mapeo debe tener las columnas 'PRODUCTOS-SISTEMA' y 'COLUMNA-PLANTILLA'.")

    mapeo_productos = dict(zip(df_map['PRODUCTOS-SISTEMA'], df_map['COLUMNA-PLANTILLA']))
    productos_en_pedido = set(df['Nombre Producto'].unique())
    no_mapeados = sorted(list(productos_en_pedido - set(mapeo_productos.keys())))

    # 5. Abrir plantilla y validar hoja NOVO
    wb_plantilla = openpyxl.load_workbook(ruta_modelo)
    if "NOVO" not in wb_plantilla.sheetnames:
        raise ValueError("La plantilla seleccionada no contiene la hoja 'NOVO'.")
    ws: Worksheet = wb_plantilla["NOVO"]  # type: ignore

    col_map = {
        str(ws.cell(row=1, column=col).value).strip().lower(): col
        for col in range(1, ws.max_column + 1)
        if ws.cell(row=1, column=col).value
    }

    col_ref_idx = col_map.get("# ref. pedido") or 7
    col_client_idx = col_map.get("cliente") or 9
    col_comentario_idx = col_map.get("comentario") or 2
    col_zona_idx = col_map.get("zona") or 6
    col_vendedor_idx = col_map.get("vendedor") or 4

    for i, (_, row) in enumerate(pivot.iterrows()):
        fila_actual = 2 + i
        ws.cell(row=fila_actual, column=col_client_idx, value=str(row['Nombre Cliente']))
        ws.cell(row=fila_actual, column=col_comentario_idx, value=str(row['Comentarios']))
        ws.cell(row=fila_actual, column=col_ref_idx, value=row['# Ref. Pedido'])
        ws.cell(row=fila_actual, column=col_zona_idx, value=row['Zona'])
        ws.cell(row= fila_actual, column= col_vendedor_idx, value=row['Nombre Vendedor'])

        for prod_sistema, header_plantilla in mapeo_productos.items():
            if prod_sistema in row and row[prod_sistema] > 0:
                col_idx = col_map.get(str(header_plantilla).strip().lower())
                if col_idx:
                    ws.cell(row=fila_actual, column=col_idx, value=row[prod_sistema])

    # 6. Guardar con nombre propio para NOVO y retornar resumen
    salida = os.path.join(ruta_salida, "pedidos_convertidos_novo.xlsx")
    try:
        wb_plantilla.save(salida)
    except PermissionError:
        raise PermissionError("Cierra 'pedidos_convertidos_novo.xlsx' en Excel antes de volver a generar el archivo.")

    return {
        "archivo_salida": salida,
        "total_clientes": len(pivot),
        "no_mapeados": no_mapeados
    }

# procesar_pedidos_novo("convertidorPedidos/src/assets/pedidos_sin_convertir_novo.xlsx")
#procesar_pedidos("convertidorPedidos/src/assets/pedidos_sin_convertir_diacenca.xlsx")
