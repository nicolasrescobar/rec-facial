import json
from fastapi.openapi.utils import get_openapi
import os
import sys
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.abspath(os.path.join(current_dir, '..'))
sys.path.append(parent_dir)

from app.api.personas import app


def exportar_documentacion():
    print("⏳ Generando esquema OpenAPI...")
    
    # 1. VOLVEMOS A CALCULAR LA RUTA AQUÍ (Para evitar el NameError)
    # Calculamos dónde estamos y dónde está la carpeta 'fichoface'
    ruta_actual = os.path.dirname(os.path.abspath(__file__))
    ruta_proyecto = os.path.abspath(os.path.join(ruta_actual, '..'))
    
    # 2. Definimos la carpeta destino: fichoface/documentacion
    output_dir = os.path.join(ruta_proyecto, "documentacion")
    
    # 3. Creamos la carpeta si no existe
    os.makedirs(output_dir, exist_ok=True)
    
    # --- Generación del JSON ---
    openapi_schema = get_openapi(
        title="API de CRUD de personas",
        version="2.0.0",
        description="""
        Documentación de la API del sistema de reconocimiento facial.

        **Sistema del Club (C):** Sistema desde el cual se realiza el registro de las personas y se persiste en una BD relacional.
        
        **Sistema de Reconocimiento Facial (RN):** Sistema con una BD vectorial paralela, la cual debe estar sincronizada con la BD del Sistema del Club.
        """,
        routes=app.routes,
    )

    json_path = os.path.join(output_dir, "openapi.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(openapi_schema, f, indent=2)
        
    # --- Generación del HTML ---
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head> <title>Docs API</title> <meta charset="utf-8"/> </head>
    <body>
        <div id="redoc-container"></div>
        <script src="https://cdn.redoc.ly/redoc/latest/bundles/redoc.standalone.js"></script>
        <script>
            const spec = {json.dumps(openapi_schema)};
            Redoc.init(spec, {{}}, document.getElementById('redoc-container'));
        </script>
    </body>
    </html>
    """

    html_path = os.path.join(output_dir, "documentacion_api_CRUD_personas.html")
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html_content)

    print(f"✅ ¡Listo! Archivos generados en: {output_dir}")

if __name__ == "__main__":
    exportar_documentacion()