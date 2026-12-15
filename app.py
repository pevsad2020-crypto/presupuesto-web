import os
import urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer
from supabase import create_client

URL = os.environ.get("SUPABASE_URL", "https://xlucdrsttzaxcgmnrctg.supabase.co")
KEY = os.environ.get("SUPABASE_KEY", "sb_publishable_w5MJ6Jl3NyCG3RPwHNO50w_l_V3422x")

supabase = create_client(URL, KEY)


def obtener_proyectos():
    resp = supabase.table("partidas").select("proyecto").execute()
    proyectos = sorted(
        list({r.get("proyecto") for r in (resp.data or []) if r.get("proyecto")})
    )
    return proyectos if proyectos else ["Obra Principal"]


def generar_html(proyecto_actual="", mensaje=""):
    proyectos = obtener_proyectos()
    if not proyecto_actual or proyecto_actual not in proyectos:
        if proyecto_actual and proyecto_actual not in proyectos:
            proyectos.append(proyecto_actual)
            proyectos.sort()
        else:
            proyecto_actual = proyectos[0]

    # Consultar solo las partidas del proyecto seleccionado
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
                    <button type="submit" style="background:#dc2626; padding:5px 10px; font-size:12px;">X</button>
                </form>
            </td>
        </tr>
        """

    alerta = f"<p style='color:green; font-weight:bold;'>{mensaje}</p>" if mensaje else ""
    proy_url = urllib.parse.quote(proyecto_actual)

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
        .barra-proyectos {{ display: flex; flex-wrap: wrap; gap: 10px; background: #e0e7ff; padding: 15px; border-radius: 6px; margin-bottom: 20px; align-items: center; }}
        .barra-proyectos form {{ display: flex; gap: 8px; align-items: center; margin: 0; }}
        select, input, button {{ padding: 9px; border: 1px solid #ccc; border-radius: 5px; font-size: 14px; }}
        .btn-azul {{ background: #1e3a8a; color: white; border: none; cursor: pointer; font-weight: bold; }}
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
                    {filas_html if filas_html else "<tr><td colspan='7' style='text-align:center;'>Este proyecto aún no tiene partidas. Agrega la primera arriba.</td></tr>"}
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

        self.send_response(200)
        self.send_header("Content-type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(generar_html(proyecto_actual=proyecto).encode("utf-8"))

    def do_POST(self):
        longitud = int(self.headers["Content-Length"])
        cuerpo = self.rfile.read(longitud).decode("utf-8")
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
