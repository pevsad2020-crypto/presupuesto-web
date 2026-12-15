import io
import os
import urllib.parse
from email.parser import BytesParser
from email.policy import default
from http.server import BaseHTTPRequestHandler, HTTPServer
import openpyxl
from supabase import create_client
import xlrd

URL = os.environ.get("SUPABASE_URL", "https://xlucdrsttzaxcgmnrctg.supabase.co")
KEY = os.environ.get("SUPABASE_KEY", "sb_publishable_w5MJ6Jl3NyCG3RPwHNO50w_l_V3422x")

supabase = create_client(URL, KEY)


def obtener_proyectos():
    resp = supabase.table("partidas").select("proyecto").execute()
    proyectos = sorted(
        list({r.get("proyecto") for r in (resp.data or []) if r.get("proyecto")})
    )
    return proyectos if proyectos else ["Obra Principal"]


def procesar_excel_subido(contenido_bytes, nombre_archivo, proyecto):
    partidas = []
    nombre_lower = nombre_archivo.lower()

    if nombre_lower.endswith(".xls") and not nombre_lower.endswith(".xlsx"):
        libro = xlrd.open_workbook(file_contents=contenido_bytes)
        hoja = libro.sheet_by_index(0)
        for idx in range(1, hoja.nrows):
            fila = hoja.row_values(idx)
            if len(fila) >= 5:
                item = str(fila[0]).strip()
                desc = str(fila[1]).strip().replace("\n", " ")
                und = str(fila[2]).strip()
                cant = fila[3]
                precio = fila[4]
                if und and cant != "" and precio != "":
                    try:
                        partidas.append({
                            "proyecto": proyecto,
                            "codigo": item,
                            "descripcion": desc,
                            "unidad": und,
                            "metrado": float(cant),
                            "precio_unitario": float(precio),
                        })
                    except ValueError:
                        continue
    else:
        wb = openpyxl.load_workbook(io.BytesIO(contenido_bytes), data_only=True)
        hoja = wb.active
        for fila in hoja.iter_rows(min_row=2, values_only=True):
            if fila and len(fila) >= 5:
                item = str(fila[0]).strip() if fila[0] is not None else ""
                desc = str(fila[1]).strip().replace("\n", " ") if fila[1] is not None else ""
                und = str(fila[2]).strip() if fila[2] is not None else ""
                cant = fila[3]
                precio = fila[4]
                if und and cant is not None and precio is not None:
                    try:
                        partidas.append({
                            "proyecto": proyecto,
                            "codigo": item,
                            "descripcion": desc,
                            "unidad": und,
                            "metrado": float(cant),
                            "precio_unitario": float(precio),
                        })
                    except ValueError:
                        continue

    if partidas:
        supabase.table("partidas").insert(partidas).execute()
    return len(partidas)


def generar_excel_descarga(proyecto):
    respuesta = (
        supabase.table("partidas")
        .select("*")
        .eq("proyecto", proyecto)
        .order("id", desc=False)
        .execute()
    )
    filas = respuesta.data or []

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Presupuesto"

    ws.append(["PROYECTO:", proyecto])
    ws.append([])
    ws.append(["Item", "Descripción", "Unid.", "Metrado", "Precio Unit.", "Parcial"])

    fila_inicio = 4
    for idx, f in enumerate(filas, start=fila_inicio):
        metrado = float(f.get("metrado") or 0)
        pu = float(f.get("precio_unitario") or 0)
        ws.append([
            f.get("codigo", ""),
            f.get("descripcion", ""),
            f.get("unidad", ""),
            metrado,
            pu,
            f"=D{idx}*E{idx}",
        ])

    fila_fin = fila_inicio + len(filas) - 1
    if filas:
        ws.append(["", "", "", "", "COSTO DIRECTO:", f"=SUM(F{fila_inicio}:F{fila_fin})"])

    salida = io.BytesIO()
    wb.save(salida)
    return salida.getvalue()
def generar_html(proyecto_actual="", mensaje=""):
    proyectos = obtener_proyectos()
    if not proyecto_actual or proyecto_actual not in proyectos:
        if proyecto_actual and proyecto_actual not in proyectos:
            proyectos.append(proyecto_actual)
            proyectos.sort()
        else:
            proyecto_actual = proyectos[0]

    respuesta = (
        supabase.table("partidas")
        .select("*")
        .eq("proyecto", proyecto_actual)
        .order("id", desc=False)
        .execute()
    )
    filas = respuesta.data or []

    opciones_html = ""
    for p in proyectos:
        selected = "selected" if p == proyecto_actual else ""
        opciones_html += f'<option value="{p}" {selected}>{p}</option>'

    filas_html = ""
    total_presupuesto = 0.0

    for f in filas:
        id_fila = f.get("id")
        metrado = float(f.get("metrado") or 0)
        pu = float(f.get("precio_unitario") or 0)
        parcial = metrado * pu
        total_presupuesto += parcial
        filas_html += f"""
        <tr>
            <td>{f.get('codigo', '')}</td>
            <td>{f.get('descripcion', '')}</td>
            <td>{f.get('unidad', '')}</td>
            <td style="text-align:right;">{metrado:,.2f}</td>
            <td style="text-align:right;">S/ {pu:,.2f}</td>
            <td style="text-align:right;"><strong>S/ {parcial:,.2f}</strong></td>
            <td style="text-align:center;">
                <form method="POST" action="/" style="margin:0; display:inline;">
                    <input type="hidden" name="accion" value="eliminar">
                    <input type="hidden" name="id" value="{id_fila}">
                    <input type="hidden" name="proyecto" value="{proyecto_actual}">
                    <button type="submit" style="background:#dc2626; color:white; border:none; border-radius:4px; padding:5px 10px; font-size:12px; cursor:pointer;">X</button>
                </form>
            </td>
        </tr>
        """

    alerta = f"<p style='color:#15803d; background:#dcfce7; padding:10px; border-radius:5px; font-weight:bold;'>{mensaje}</p>" if mensaje else ""
    proy_encoded = urllib.parse.quote(proyecto_actual)

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Gestor Multiproyecto - Presupuestos</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 20px; background: #f4f6f9; color: #222; }}
        .contenedor {{ max-width: 1100px; margin: auto; background: #fff; padding: 20px; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.1); }}
        h1 {{ color: #1e3a8a; margin-top: 0; font-size: 22px; }}
        .barra-proyectos {{ display: flex; flex-wrap: wrap; gap: 10px; background: #e0e7ff; padding: 15px; border-radius: 6px; margin-bottom: 15px; align-items: center; }}
        .barra-excel {{ display: flex; flex-wrap: wrap; gap: 10px; background: #f0fdf4; border: 1px solid #bbf7d0; padding: 12px 15px; border-radius: 6px; margin-bottom: 20px; align-items: center; justify-content: space-between; }}
        .barra-proyectos form, .barra-excel form {{ display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin: 0; }}
        select, input, button {{ padding: 9px; border: 1px solid #ccc; border-radius: 5px; font-size: 14px; }}
        .btn-azul {{ background: #1e3a8a; color: white; border: none; cursor: pointer; font-weight: bold; }}
        .btn-excel {{ background: #047857; color: white; border: none; cursor: pointer; font-weight: bold; text-decoration: none; padding: 9px 14px; border-radius: 5px; font-size: 14px; display: inline-block; }}
        .btn-excel:hover {{ background: #065f46; }}
        .form-agregar {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px; margin-bottom: 20px; }}
        .btn-guardar {{ background: #16a34a; color: white; border: none; cursor: pointer; font-weight: bold; grid-column: 1 / -1; }}
        .btn-guardar:hover {{ background: #15803d; }}
        table {{ width: 100%; border-collapse: collapse; margin-top: 15px; font-size: 14px; }}
        th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
        th {{ background: #1e3a8a; color: white; }}
        tr:nth-child(even) {{ background: #f9fafb; }}
        .total {{ text-align: right; font-size: 18px; margin-top: 15px; color: #1e3a8a; }}
    </style>
</head>
<body>
    <div class="contenedor">
        <h1>Presupuestos en la Nube — {proyecto_actual}</h1>
        {alerta}

        <div class="barra-proyectos">
            <form method="GET" action="/">
                <strong>Proyecto activo:</strong>
                <select name="proyecto" onchange="this.form.submit()">
                    {opciones_html}
                </select>
            </form>

            <form method="GET" action="/" style="margin-left:auto;">
                <input type="text" name="proyecto" placeholder="Nombre de nueva obra..." required>
                <button class="btn-azul" type="submit">+ Crear Proyecto</button>
            </form>
        </div>

        <div class="barra-excel">
            <form method="POST" action="/" enctype="multipart/form-data">
                <input type="hidden" name="accion" value="subir_excel">
                <input type="hidden" name="proyecto" value="{proyecto_actual}">
                <strong>Importar Excel (Delfin/S10):</strong>
                <input type="file" name="archivo_excel" accept=".xls,.xlsx" required style="background:white; padding:6px;">
                <button class="btn-excel" type="submit">Subir al Proyecto</button>
            </form>

            <a class="btn-excel" href="/descargar?proyecto={proy_encoded}">Descargar Excel (.xlsx)</a>
        </div>

        <form class="form-agregar" method="POST" action="/">
            <input type="hidden" name="accion" value="agregar">
            <input type="hidden" name="proyecto" value="{proyecto_actual}">
            <input type="text" name="codigo" placeholder="Código (ej. 01.01.01)" required>
            <input type="text" name="descripcion" placeholder="Descripción de la partida" required>
            <input type="text" name="unidad" placeholder="Und (m3, m2, kg)" required>
            <input type="number" step="0.01" name="metrado" placeholder="Metrado" required>
            <input type="number" step="0.01" name="precio_unitario" placeholder="Precio Unitario (S/)" required>
            <button class="btn-guardar" type="submit">+ Guardar Partida en "{proyecto_actual}"</button>
        </form>

        <div style="overflow-x:auto;">
            <table>
                <thead>
                    <tr>
                        <th>Código</th>
                        <th>Descripción</th>
                        <th>Unidad</th>
                        <th>Metrado</th>
                        <th>Precio Unit.</th>
                        <th>Parcial</th>
                        <th>Borrar</th>
                    </tr>
                </thead>
                <tbody>
                    {filas_html if filas_html else "<tr><td colspan='7' style='text-align:center;'>Este proyecto aún no tiene partidas. Sube un Excel o agrega la primera arriba.</td></tr>"}
                </tbody>
            </table>
        </div>

        <div class="total">
            <strong>COSTO DIRECTO ({proyecto_actual}): S/ {total_presupuesto:,.2f}</strong>
        </div>
    </div>
</body>
</html>"""
class ServidorPresupuesto(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        params = urllib.parse.parse_qs(parsed.query)
        proyecto = params.get("proyecto", [""])[0]

        if parsed.path == "/descargar":
            proyecto_descarga = proyecto or "Obra Principal"
            contenido_xlsx = generar_excel_descarga(proyecto_descarga)
            nombre_limpio = "".join(
                c if c.isalnum() or c in (" ", "-", "_") else "_" for c in proyecto_descarga
            ).strip() or "Presupuesto"

            self.send_response(200)
            self.send_header(
                "Content-Type",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
            self.send_header(
                "Content-Disposition",
                f'attachment; filename="{nombre_limpio}.xlsx"',
            )
            self.end_headers()
            self.wfile.write(contenido_xlsx)
            return

        self.send_response(200)
        self.send_header("Content-type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(generar_html(proyecto_actual=proyecto).encode("utf-8"))

    def do_POST(self):
        longitud = int(self.headers.get("Content-Length", 0))
        cuerpo_bytes = self.rfile.read(longitud)
        content_type = self.headers.get("Content-Type", "")

        if "multipart/form-data" in content_type:
            encabezado = f"Content-Type: {content_type}\r\n\r\n".encode("utf-8")
            mensaje_mime = BytesParser(policy=default).parsebytes(encabezado + cuerpo_bytes)

            proyecto = "Obra Principal"
            archivo_bytes = None
            nombre_archivo = ""

            for parte in mensaje_mime.iter_parts():
                nombre_campo = parte.get_param("name", header="content-disposition")
                if nombre_campo == "proyecto":
                    proyecto = parte.get_content().strip() or "Obra Principal"
                elif nombre_campo == "archivo_excel":
                    nombre_archivo = parte.get_filename() or "archivo.xlsx"
                    archivo_bytes = parte.get_payload(decode=True)

            if archivo_bytes:
                cantidad = procesar_excel_subido(archivo_bytes, nombre_archivo, proyecto)
                msg = f"Se importaron {cantidad} partidas desde '{nombre_archivo}' a {proyecto}."
            else:
                msg = "No se seleccionó ningún archivo válido."
        else:
            cuerpo = cuerpo_bytes.decode("utf-8")
            datos = urllib.parse.parse_qs(cuerpo)
            accion = datos.get("accion", ["agregar"])[0]
            proyecto = datos.get("proyecto", ["Obra Principal"])[0]

            if accion == "eliminar":
                id_borrar = int(datos.get("id", [0])[0])
                supabase.table("partidas").delete().eq("id", id_borrar).execute()
                msg = "Partida eliminada."
            else:
                nueva_partida = {
                    "proyecto": proyecto,
                    "codigo": datos.get("codigo", [""])[0],
                    "descripcion": datos.get("descripcion", [""])[0],
                    "unidad": datos.get("unidad", [""])[0],
                    "metrado": float(datos.get("metrado", [0])[0]),
                    "precio_unitario": float(datos.get("precio_unitario", [0])[0]),
                }
                supabase.table("partidas").insert(nueva_partida).execute()
                msg = f"Partida guardada en {proyecto}."

        self.send_response(200)
        self.send_header("Content-type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(generar_html(proyecto_actual=proyecto, mensaje=msg).encode("utf-8"))


if __name__ == "__main__":
    puerto = int(os.environ.get("PORT", 8000))
    servidor = HTTPServer(("0.0.0.0", puerto), ServidorPresupuesto)
    print(f"Servidor activo en puerto {puerto}")
    servidor.serve_forever()
