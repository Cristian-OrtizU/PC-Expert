@app.route('/api/validar', methods=['POST'])
def validar_ensamble():
    try:
        data = request.json  # Recibimos los slots (CPUs, GPUs, etc.)
        errores = []
        advertencias = []

        cpu = data.get('CPUs')
        placa = data.get('Placas Base')
        gpu = data.get('GPUs')
        fuente = data.get('Fuentes')

        # REGLA 1: Compatibilidad de Marca (Simulada por nombre)
        if cpu and placa:
            # Si el CPU es Intel y la Placa dice AMD (o viceversa)
            if "Intel" in cpu['nombre'] and "AMD" in placa['nombre']:
                errores.append(f"Conflicto Crítico: El procesador {cpu['nombre']} no es físicamente compatible con la placa {placa['nombre']}.")
            if "AMD" in cpu['nombre'] and "Intel" in placa['nombre']:
                errores.append(f"Conflicto Crítico: La placa {placa['nombre']} es para Intel, no soporta {cpu['nombre']}.")

        # REGLA 2: Potencia de Fuente (Advertencia)
        if gpu and fuente:
            # Simulamos que si es una RTX 4090 y la fuente es de menos de 850W, avisamos
            if "4090" in gpu['nombre'] and "600W" in fuente['nombre']:
                advertencias.append("Riesgo de Energía: La GPU seleccionada consume mucha potencia para una fuente de 600W. Se recomienda 850W+.")

        # REGLA 3: Cuello de Botella (Gama Alta con Gama Baja)
        if cpu and gpu:
            if "i9" in cpu['nombre'] and "1650" in gpu['nombre']:
                advertencias.append("Optimización: Tienes un procesador de gama entusiasta con una gráfica de entrada. Habrá un cuello de botella importante.")

        return jsonify({
            "status": "success",
            "errores": errores,
            "advertencias": advertencias
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500