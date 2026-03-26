from flask import Flask, jsonify, request
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text

app = Flask(__name__)
CORS(app)

app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+pymysql://root:root@localhost:3308/pc_expert_db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

ORDEN_FORMATO = {'ATX': 3, 'Micro-ATX': 2, 'Mini-ITX': 1}

# ==========================================
# OBTENER PRODUCTOS
# ==========================================
@app.route('/api/productos', methods=['GET'])
def obtener_productos():
    try:
        with db.engine.connect() as conn:
            query = text("""
                SELECT p.id, p.nombre, p.precio, p.stock, c.nombre AS categoria, m.nombre AS marca
                FROM Productos p
                JOIN Categorias c ON p.id_categoria = c.id
                JOIN Marcas m ON p.id_marca = m.id
                WHERE p.activo = 1
            """)
            resultado = conn.execute(query)
            return jsonify([dict(row) for row in resultado.mappings()])
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# ==========================================
# OBTENER CASOS DE USO
# ==========================================
@app.route('/api/casos-uso', methods=['GET'])
def obtener_casos_uso():
    try:
        with db.engine.connect() as conn:
            query = text("SELECT id, nombre FROM Casos_Uso")
            resultado = conn.execute(query)
            return jsonify([dict(row) for row in resultado.mappings()]), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# ==========================================
# PROPUESTA AUTOMÁTICA 
# ==========================================
@app.route('/api/generar-propuesta', methods=['POST'])
def generar_propuesta():
    try:
        datos = request.json
        presupuesto = float(datos.get('presupuesto', 0))
        caso_uso_id = datos.get('caso_uso')

        if presupuesto <= 0 or not caso_uso_id:
            return jsonify({"error": "Datos inválidos"}), 400

        with db.engine.connect() as conn:
            req_query = text("SELECT nivel_gama_minimo_cpu, nivel_gama_minimo_gpu FROM Casos_Uso WHERE id = :id")
            requisitos = conn.execute(req_query, {"id": caso_uso_id}).mappings().fetchone()
            
            if not requisitos:
                return jsonify({"error": "Caso de uso no encontrado"}), 404

            min_cpu = requisitos['nivel_gama_minimo_cpu']
            min_gpu = requisitos['nivel_gama_minimo_gpu']

            presupuesto_virtual = presupuesto
            
            if min_gpu <= 1:  
                p_cpu, p_placa, p_ram, p_gpu, p_fuente, p_gab, p_dis = 0.40, 0.25, 0.15, 0.0, 0.10, 0.05, 0.05
                max_cpu = 2  
                max_gpu = 0 
                max_watts = 600
                if presupuesto_virtual > 600: presupuesto_virtual = 600 

            elif min_gpu == 2: # Gaming 1080p / Medio
                p_cpu, p_placa, p_ram, p_gpu, p_fuente, p_gab, p_dis = 0.25, 0.15, 0.10, 0.30, 0.10, 0.05, 0.05
                max_cpu = 4
                max_gpu = 3
                max_watts = 850
                if presupuesto_virtual > 1200: presupuesto_virtual = 1200

            else: # Gaming 4K / Diseño Pesado
                p_cpu, p_placa, p_ram, p_gpu, p_fuente, p_gab, p_dis = 0.20, 0.12, 0.08, 0.40, 0.10, 0.05, 0.05
                max_cpu = 5
                max_gpu = 5
                max_watts = 2000

            # Calculamos presupuestos meta basados en el presupuesto VIRTUAL
            b_cpu = presupuesto_virtual * p_cpu
            b_placa = presupuesto_virtual * p_placa
            b_ram = presupuesto_virtual * p_ram
            b_gpu = presupuesto_virtual * p_gpu
            b_fuente = presupuesto_virtual * p_fuente
            b_gabinete = presupuesto_virtual * p_gab
            b_disipador = presupuesto_virtual * p_dis

            piezas_seleccionadas = []
            precio_total = 0.0
            consumo_total_watts = 100 
            presupuesto_restante = presupuesto_virtual 

            def buscar_pieza(id_categoria, target_precio, max_precio, query_extra="", params=None):
                if params is None: params = {}
                sql = f"""
                    SELECT p.id, c.nombre as categoria, p.nombre, p.precio 
                    FROM Productos p
                    JOIN Categorias c ON p.id_categoria = c.id
                    {query_extra}
                    WHERE p.id_categoria = :id_categoria AND p.precio <= :max_precio AND p.stock > 0
                    ORDER BY ABS(p.precio - :target_precio) ASC LIMIT 1
                """
                params.update({"id_categoria": id_categoria, "max_precio": max_precio, "target_precio": target_precio})
                res = conn.execute(text(sql), params).mappings().fetchone()
                if res:
                    return {**res, 'precio': float(res['precio'])}
                return None

            # --- A) PROCESADOR ---
            q_cpu = "JOIN Specs_CPU s ON p.id = s.id_producto AND s.nivel_gama BETWEEN :min_cpu AND :max_cpu"
            cpu = buscar_pieza(1, b_cpu, presupuesto_restante, q_cpu, {"min_cpu": min_cpu, "max_cpu": max_cpu})
            if cpu:
                presupuesto_restante -= cpu['precio']
                s_cpu = conn.execute(text("SELECT socket, tdp_watts FROM Specs_CPU WHERE id_producto = :id"), {"id": cpu['id']}).mappings().fetchone()
                consumo_total_watts += s_cpu['tdp_watts']
                socket_cpu = s_cpu['socket']
            else:
                return jsonify({"error": f"El presupuesto de ${presupuesto} es demasiado bajo. No alcanza ni para el procesador."}), 400

            # --- B) PLACA BASE ---
            q_placa = "JOIN Specs_PlacaBase s ON p.id = s.id_producto AND s.socket = :socket_cpu"
            placa = buscar_pieza(2, b_placa, presupuesto_restante, q_placa, {"socket_cpu": socket_cpu})
            if placa:
                presupuesto_restante -= placa['precio']
                s_placa = conn.execute(text("SELECT tipo_ram FROM Specs_PlacaBase WHERE id_producto = :id"), {"id": placa['id']}).mappings().fetchone()
                tipo_ram = s_placa['tipo_ram']

            # --- C) MEMORIA RAM ---
            ram = None
            if placa:
                q_ram = "JOIN Specs_RAM s ON p.id = s.id_producto AND s.tipo_ram = :tipo_ram"
                ram = buscar_pieza(4, b_ram, presupuesto_restante, q_ram, {"tipo_ram": tipo_ram})
                if ram: presupuesto_restante -= ram['precio']

            # --- D) TARJETA GRÁFICA ---
            gpu = None
            longitud_gpu = 0
            # buscamos GPU si el caso de uso lo requiere (max_gpu > 0)
            if max_gpu > 0:
                q_gpu = "JOIN Specs_GPU s ON p.id = s.id_producto AND s.nivel_gama BETWEEN :min_gpu AND :max_gpu"
                gpu = buscar_pieza(3, b_gpu, presupuesto_restante, q_gpu, {"min_gpu": min_gpu, "max_gpu": max_gpu})
                if gpu:
                    presupuesto_restante -= gpu['precio']
                    s_gpu = conn.execute(text("SELECT longitud_mm, tdp_watts FROM Specs_GPU WHERE id_producto = :id"), {"id": gpu['id']}).mappings().fetchone()
                    consumo_total_watts += s_gpu['tdp_watts']
                    longitud_gpu = s_gpu['longitud_mm']

            # --- E) GABINETE ---
            q_gab = "JOIN Specs_Gabinete s ON p.id = s.id_producto AND s.max_longitud_gpu_mm >= :l_gpu"
            gabinete = buscar_pieza(6, b_gabinete, presupuesto_restante, q_gab, {"l_gpu": longitud_gpu})
            altura_max_disipador = 999
            if gabinete:
                presupuesto_restante -= gabinete['precio']
                s_gab = conn.execute(text("SELECT max_altura_disipador_mm FROM Specs_Gabinete WHERE id_producto = :id"), {"id": gabinete['id']}).mappings().fetchone()
                altura_max_disipador = s_gab['max_altura_disipador_mm']

            # --- F) FUENTE DE PODER ---
            watts_requeridos = consumo_total_watts + 150
            q_fuente = "JOIN Specs_Fuente s ON p.id = s.id_producto AND s.capacidad_watts BETWEEN :req_watts AND :max_watts"
            fuente = buscar_pieza(7, b_fuente, presupuesto_restante, q_fuente, {"req_watts": watts_requeridos, "max_watts": max_watts})
            if fuente: presupuesto_restante -= fuente['precio']

            # --- G) DISIPADOR ---
            q_dis = "JOIN Specs_Disipador s ON p.id = s.id_producto AND s.altura_mm <= :h_max"
            disipador = buscar_pieza(5, b_disipador, presupuesto_restante, q_dis, {"h_max": altura_max_disipador})
            if disipador: presupuesto_restante -= disipador['precio']

            # --- VALIDACIÓN FINAL ---
            piezas_esenciales = {
                "Placa Base": placa,
                "Memoria RAM": ram,
                "Gabinete": gabinete,
                "Fuente de Poder": fuente
            }
            
            piezas_faltantes = [nombre for nombre, pieza in piezas_esenciales.items() if pieza is None]

            if min_gpu >= 2 and gpu is None:
                piezas_faltantes.append("Tarjeta Gráfica")

            if piezas_faltantes:
                mensaje_error = f"El presupuesto es insuficiente. Faltó: {', '.join(piezas_faltantes)}. Intenta aumentarlo."
                return jsonify({"error": mensaje_error}), 400

            for pieza in [cpu, placa, ram, gpu, gabinete, fuente, disipador]:
                if pieza:
                    piezas_seleccionadas.append(pieza)
                    precio_total += pieza['precio']

            return jsonify({
                "total": round(precio_total, 2),
                "piezas": piezas_seleccionadas,
                "advertencias": [] 
            }), 200

    except Exception as e:
        print(f"Error en motor de propuesta: {e}")
        return jsonify({"error": "Error interno del motor de ensamble"}), 500

# ==========================================
# RUTA: VALIDAR ENSAMBLE
# ==========================================
@app.route('/api/validar', methods=['POST'])
def validar_ensamble():
    data = request.json
    errores = []
    advertencias = []
    consumo_watts = 100 

    try:
        with db.engine.connect() as conn:
            if data.get('Procesador') and data.get('Placa Base'):
                id_cpu = data['Procesador']['id']
                id_placa = data['Placa Base']['id']
                s_cpu = conn.execute(text("SELECT socket, tdp_watts FROM Specs_CPU WHERE id_producto = :id"), {"id": id_cpu}).fetchone()
                s_placa = conn.execute(text("SELECT socket, tipo_ram, formato FROM Specs_PlacaBase WHERE id_producto = :id"), {"id": id_placa}).fetchone()
                if s_cpu and s_placa:
                    if s_cpu[0] != s_placa[0]:
                        errores.append(f"Incompatibilidad de Socket: CPU ({s_cpu[0]}) y Placa ({s_placa[0]}) no encajan.")
                    consumo_watts += s_cpu[1]

            if data.get('Placa Base') and data.get('Memoria RAM'):
                t_placa = conn.execute(text("SELECT tipo_ram FROM Specs_PlacaBase WHERE id_producto = :id"), {"id": data['Placa Base']['id']}).fetchone()
                t_ram = conn.execute(text("SELECT tipo_ram FROM Specs_RAM WHERE id_producto = :id"), {"id": data['Memoria RAM']['id']}).fetchone()
                if t_placa and t_ram and t_placa[0] != t_ram[0]:
                    errores.append(f" Conflicto de RAM: La placa es {t_placa[0]} y la memoria es {t_ram[0]}.")

            if data.get('Gabinete'):
                gab = conn.execute(text("SELECT formato_maximo, max_altura_disipador_mm, max_longitud_gpu_mm FROM Specs_Gabinete WHERE id_producto = :id"), {"id": data['Gabinete']['id']}).fetchone()
                if data.get('Placa Base') and gab:
                    placa_f = conn.execute(text("SELECT formato FROM Specs_PlacaBase WHERE id_producto = :id"), {"id": data['Placa Base']['id']}).fetchone()
                    if placa_f and ORDEN_FORMATO.get(placa_f[0], 0) > ORDEN_FORMATO.get(gab[0], 0):
                        errores.append(f" El gabinete ({gab[0]}) es muy pequeño para esta placa ({placa_f[0]}).")
                if data.get('Tarjeta Gráfica') and gab:
                    gpu = conn.execute(text("SELECT longitud_mm, tdp_watts FROM Specs_GPU WHERE id_producto = :id"), {"id": data['Tarjeta Gráfica']['id']}).fetchone()
                    if gpu:
                        if gpu[0] > gab[2]:
                            errores.append(f" La GPU es demasiado larga ({gpu[0]}mm) para el gabinete ({gab[2]}mm).")
                        consumo_watts += gpu[1]
                if data.get('Disipador') and gab:
                    dis = conn.execute(text("SELECT altura_mm FROM Specs_Disipador WHERE id_producto = :id"), {"id": data['Disipador']['id']}).fetchone()
                    if dis and dis[0] > gab[1]:
                        errores.append(f" El disipador es muy alto ({dis[0]}mm) para el gabinete.")

            if data.get('Fuente de Poder'):
                fuente = conn.execute(text("SELECT capacidad_watts FROM Specs_Fuente WHERE id_producto = :id"), {"id": data['Fuente de Poder']['id']}).fetchone()
                if fuente:
                    if consumo_watts > fuente[0]:
                        errores.append(f" Energía Insuficiente: El PC consume {consumo_watts}W y la fuente es de {fuente[0]}W.")
                    elif consumo_watts > (fuente[0] * 0.85):
                        advertencias.append("⚠️ Advertencia: La fuente está al límite de su capacidad.")

    except Exception as e:
        return jsonify({"status": "error", "errores": [str(e)]}), 500

    return jsonify({"status": "success", "errores": errores, "advertencias": advertencias})

if __name__ == '__main__':
    app.run(debug=True, port=5000)