import os
import asyncio
import flet as ft
from convertidor import procesar_pedidos, procesar_pedidos_novo


async def main(page: ft.Page):
    page.align_items = ft.CrossAxisAlignment.CENTER
    page.vertical_alignment = ft.MainAxisAlignment.CENTER
    page.horizontal_alignment = ft.CrossAxisAlignment.CENTER

    archivos_seleccionados = {
        "diacenca": None,
        "novo": None,
    }

    CLAVE_MAPEO = "convertidor_app.rutas"
    CLAVE_SALIDA = "convertidor_app.ruta_salida"
    CLAVE_MODELO = "convertidor_app.ruta_modelo"
    CLAVE_ZONA = "convertidor_app.ruta_zonas"
    prefs = ft.SharedPreferences()

    ruta_mapeo_inicial = await prefs.get(CLAVE_MAPEO)
    ruta_salida_inicial = await prefs.get(CLAVE_SALIDA)
    ruta_modelo_inicial = await prefs.get(CLAVE_MODELO)
    ruta_zona_modelo_inicial = await prefs.get(CLAVE_ZONA)

    txt_ruta = ft.Text(
        value=f"Ruta de mapeo de productos: {ruta_mapeo_inicial or 'No configurada'}",
        selectable=True,
        color=ft.Colors.BLUE_700,
    )
    txt_ruta_salida = ft.Text(
        value=f"Ruta de salida de archivos: {ruta_salida_inicial or 'No configurada'}",
        selectable=True,
        color=ft.Colors.BLUE_700,
    )
    txt_ruta_modelo = ft.Text(
        value=f"Ruta del modelo: {ruta_modelo_inicial or 'No configurada'}",
        selectable=True,
        color=ft.Colors.BLUE_700,
    )
    txt_ruta_zonas = ft.Text(
        value=f"Ruta para las zonas: {ruta_zona_modelo_inicial or 'No configurada'}",
        selectable=True,
        color=ft.Colors.BLUE_700,
    )

    # Textos de estado para cada archivo
    txt_archivo_diacenca = ft.Text(
        value="Ningún archivo seleccionado de DIACENCA, seleccione uno",
        size=16,
    )
    txt_archivo_novo = ft.Text(
        value="Ningún archivo seleccionado de NOVO, seleccione uno",
        size=16,
    )

    # Mensaje global de progreso / éxito / error
    status_text = ft.Text(value="", size=18, weight=ft.FontWeight.W_500)

    # --- Selectores de archivos de pedidos ---
    async def on_diacenca_selected(e: ft.FilePickerResultEvent):
        if e.files:
            archivos_seleccionados["diacenca"] = e.files[0].path
            nombre = os.path.basename(e.files[0].path)
            txt_archivo_diacenca.value = f"DIACENCA seleccionado: {nombre}"
            txt_archivo_diacenca.color = ft.Colors.GREEN_700
            boton_convertir_diacenca.disabled = False
        else:
            archivos_seleccionados["diacenca"] = None
            txt_archivo_diacenca.value = "Ningún archivo seleccionado de DIACENCA, seleccione uno"
            txt_archivo_diacenca.color = None
            boton_convertir_diacenca.disabled = True
        page.update()

    async def on_novo_selected(e: ft.FilePickerResultEvent):
        if e.files:
            archivos_seleccionados["novo"] = e.files[0].path
            nombre = os.path.basename(e.files[0].path)
            txt_archivo_novo.value = f"NOVO seleccionado: {nombre}"
            txt_archivo_novo.color = ft.Colors.GREEN_700
            boton_convertir_novo.disabled = False
        else:
            archivos_seleccionados["novo"] = None
            txt_archivo_novo.value = "Ningún archivo seleccionado de NOVO, seleccione uno"
            txt_archivo_novo.color = None
            boton_convertir_novo.disabled = True
        page.update()

    # --- Selectores de configuración (AppBar) ---
    async def on_mapeo_selected(e: ft.ControlEvent):
        archivo = await ft.FilePicker().pick_files(
            allow_multiple=False,
            dialog_title="Seleccione el archivo de mapeo",
            allowed_extensions=["xlsx", "xls"],
        )
        if archivo:
            ruta = archivo[0].path
            await prefs.set(CLAVE_MAPEO, ruta)
            txt_ruta.value = f"Ruta de mapeo de productos: {ruta}"
            page.update()

    async def on_rutas_zonas_selected(e: ft.ControlEvent):
        archivo = await ft.FilePicker().pick_files(
            allow_multiple=False,
            allowed_extensions=["xlsx", "xls"],
            dialog_title="Seleccione el archivo de zonas",
        )
        if archivo:
            ruta = archivo[0].path
            await prefs.set(CLAVE_ZONA, ruta)
            txt_ruta_zonas.value = f"Ruta para las zonas: {ruta}"
            page.update()

    async def on_ruta_salida_selected(e: ft.ControlEvent):
        carpeta = await ft.FilePicker().get_directory_path(
            dialog_title="Seleccione la carpeta para guardar el archivo"
        )
        if carpeta:
            await prefs.set(CLAVE_SALIDA, carpeta)
            txt_ruta_salida.value = f"Ruta de salida de archivos: {carpeta}"
            page.update()

    async def on_ruta_modelo_selected(e: ft.ControlEvent):
        archivo = await ft.FilePicker().pick_files(
            allow_multiple=False,
            dialog_title="Seleccione el archivo del modelo",
            allowed_extensions=["xlsx", "xls"],
        )
        if archivo:
            ruta = archivo[0].path
            await prefs.set(CLAVE_MODELO, ruta)
            txt_ruta_modelo.value = f"Ruta del modelo: {ruta}"
            page.update()

    # --- Función unificada de ejecución para DIACENCA y NOVO ---
    async def ejecutar_conversion(tipo: str):
        ruta_pedidos = archivos_seleccionados[tipo]
        ruta_mapeo = await prefs.get(CLAVE_MAPEO)
        ruta_salida = await prefs.get(CLAVE_SALIDA)
        ruta_modelo = await prefs.get(CLAVE_MODELO)
        ruta_zonas = await prefs.get(CLAVE_ZONA)

        if not all([ruta_pedidos, ruta_mapeo, ruta_salida, ruta_modelo, ruta_zonas]):
            status_text.value = "⚠️ Faltan rutas por configurar en el menú superior."
            status_text.color = ft.Colors.AMBER_700
            page.update()
            return

        funcion_proceso = procesar_pedidos if tipo == "diacenca" else procesar_pedidos_novo
        nombre_salida = f"pedidos_convertidos_{tipo}.xlsx"

        status_text.value = f"Procesando pedidos {tipo.upper()}, espere..."
        status_text.color = ft.Colors.BLUE_700
        boton_convertir_diacenca.disabled = True
        boton_convertir_novo.disabled = True
        page.update()

        try:
            salida = await asyncio.to_thread(
                funcion_proceso,
                ruta_pedidos,
                ruta_mapeo,
                ruta_salida,
                ruta_modelo,
                ruta_zonas,
            )
            status_text.value = f"✅ ({tipo.upper()}) Guardado como: {nombre_salida} ({salida['total_clientes']} pedidos)"
            status_text.color = ft.Colors.GREEN_700

            if salida.get("no_mapeados"):
                lista_faltantes = "\n".join(f"• {p}" for p in salida["no_mapeados"])
                dlg = ft.AlertDialog(
                    title=ft.Text(f"⚠️ Productos omitidos en {tipo.upper()} (sin mapeo)"),
                    content=ft.Text(
                        f"El archivo se generó, pero estos productos no están en tu lista de mapeo:\n\n{lista_faltantes}",
                        selectable=True,
                    ),
                    actions=[
                        ft.TextButton("Entendido", on_click=lambda _: page.pop_dialog(dlg))
                    ],
                )
                page.show_dialog(dlg)
        except Exception as ex:
            status_text.value = f"❌ Error ({tipo.upper()}): {ex}"
            status_text.color = ft.Colors.RED_700
        finally:
            boton_convertir_diacenca.disabled = archivos_seleccionados["diacenca"] is None
            boton_convertir_novo.disabled = archivos_seleccionados["novo"] is None
            page.update()

    page.appbar = ft.AppBar(
        bgcolor=ft.Colors.GREY_900,
        leading=ft.Icon(ft.Icons.MENU),
        leading_width=20,
        title=ft.Text(
            "Convertidor de Pedidos",
            size=20,
            weight=ft.FontWeight.BOLD,
            color=ft.Colors.WHITE,
        ),
        elevation=0,
        actions=[
            ft.PopupMenuButton(
                key="popup",
                items=[
                    ft.PopupMenuItem(
                        content="Configurar ruta de plantilla",
                        on_click=on_mapeo_selected,
                    ),
                    ft.PopupMenuItem(
                        content="Configurar ruta de salida",
                        on_click=on_ruta_salida_selected,
                    ),
                    ft.PopupMenuItem(
                        content="Configurar ruta del modelo",
                        on_click=on_ruta_modelo_selected,
                    ),
                    ft.PopupMenuItem(
                        content="Configurar ruta para lectura de zonas",
                        on_click=on_rutas_zonas_selected,
                    ),
                ],
            )
        ],
    )

    title = ft.Text(
        value="Ingrese los archivos de pedidos a convertir",
        size=28,
        weight=ft.FontWeight.BOLD,
    )

    # FilePickers independientes
    picker_diacenca = ft.FilePicker(on_result=on_diacenca_selected)
    picker_novo = ft.FilePicker(on_result=on_novo_selected)
    page.services.extend([picker_diacenca, picker_novo])

    boton_buscar_diacenca = ft.Button(
        "Buscar DIACENCA",
        icon=ft.Icons.UPLOAD_FILE,
        action=ft.PickFiles(
            picker_diacenca,
            allow_multiple=False,
            dialog_title="Seleccione el archivo de pedidos DIACENCA",
            allowed_extensions=["xlsx", "xls"],
        ),
    )

    boton_buscar_novo = ft.Button(
        "Buscar NOVO",
        icon=ft.Icons.UPLOAD_FILE,
        action=ft.PickFiles(
            picker_novo,
            allow_multiple=False,
            dialog_title="Seleccione el archivo de pedidos NOVO",
            allowed_extensions=["xlsx", "xls"],
        ),
    )

    # Filas horizontales: Texto a la izquierda + Botón de buscar al lado
    fila_diacenca = ft.Row(
        controls=[txt_archivo_diacenca, boton_buscar_diacenca],
        alignment=ft.MainAxisAlignment.CENTER,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )

    fila_novo = ft.Row(
        controls=[txt_archivo_novo, boton_buscar_novo],
        alignment=ft.MainAxisAlignment.CENTER,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )

    # Botones de conversión independientes
    boton_convertir_diacenca = ft.Button(
        "Convertir Pedidos DIACENCA",
        icon=ft.Icons.PLAY_ARROW,
        disabled=True,
        on_click=lambda _: page.run_task(ejecutar_conversion, "diacenca"),
    )

    boton_convertir_novo = ft.Button(
        "Convertir Pedidos NOVO",
        icon=ft.Icons.PLAY_ARROW,
        disabled=True,
        on_click=lambda _: page.run_task(ejecutar_conversion, "novo"),
    )

    fila_botones_convertir = ft.Row(
        controls=[boton_convertir_diacenca, boton_convertir_novo],
        alignment=ft.MainAxisAlignment.CENTER,
        spacing=20,
    )

    page.add(
        title,
        fila_diacenca,
        fila_novo,
        status_text,
        ft.Divider(height=20, color=ft.Colors.BLUE_50),
        fila_botones_convertir,
        txt_ruta,
        txt_ruta_salida,
        txt_ruta_modelo,
        txt_ruta_zonas,
    )


ft.run(main)