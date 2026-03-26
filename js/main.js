// Variables globales para el estado de la aplicación
let todosLosProductos = [];
let piezasSeleccionadas = {};

// 1. Cargar productos y casos de uso al iniciar
document.addEventListener('DOMContentLoaded', () => {
    cargarProductos();
    cargarCasosUso(); 
    configurarFiltros();
});

// --- FUNCIÓN: CARGAR CASOS DE USO DESDE LA BD ---
async function cargarCasosUso() {
    const selectCasoUso = document.getElementById('select-caso-uso');
    try {
        const response = await fetch('http://127.0.0.1:5000/api/casos-uso');
        const casos = await response.json();
        
        selectCasoUso.innerHTML = '<option value="" disabled selected>Selecciona un uso...</option>';
        
        casos.forEach(caso => {
            selectCasoUso.innerHTML += `<option value="${caso.id}">${caso.nombre}</option>`;
        });
    } catch (error) {
        console.error("Error cargando casos de uso:", error);
        selectCasoUso.innerHTML = '<option value="">Error al cargar (Usa el modo libre)</option>';
    }
}

// --- FUNCIONES DE PRODUCTOS Y RENDERIZADO ---
async function cargarProductos() {
    try {
        const response = await fetch('http://127.0.0.1:5000/api/productos');
        todosLosProductos = await response.json();
        renderizarProductos(todosLosProductos);
    } catch (error) {
        console.error("Error cargando productos:", error);
        document.getElementById('contenedor-componentes').innerHTML = 
            '<p class="text-danger">Error al conectar con el servidor.</p>';
    }
}

function renderizarProductos(productos) {
    const contenedor = document.getElementById('contenedor-componentes');
    contenedor.innerHTML = "";

    if (productos.length === 0) {
        contenedor.innerHTML = '<p class="text-secondary">No hay productos disponibles.</p>';
        return;
    }

    productos.forEach(p => {
        const card = document.createElement('div');
        card.className = "col-md-4 animate__animated animate__fadeIn";
        card.innerHTML = `
            <div class="glass-card p-3 h-100 d-flex flex-column">
                <span class="badge bg-info mb-2">${p.categoria}</span>
                <h6 class="fw-bold">${p.nombre}</h6>
                <p class="text-info mt-auto mb-3 fw-bold">$${p.precio}</p>
                <button class="btn btn-outline-light btn-sm w-100" 
                    onclick="seleccionarPieza('${p.categoria}', ${p.id}, '${p.nombre}', ${p.precio})">
                    <i class="bi bi-plus-lg me-1"></i> Seleccionar
                </button>
            </div>
        `;
        contenedor.appendChild(card);
    });
}

function configurarFiltros() {
    const botones = document.querySelectorAll('#filtros-categorias button');
    botones.forEach(btn => {
        btn.onclick = () => {
            const cat = btn.getAttribute('data-categoria');
            
            botones.forEach(b => b.className = "btn btn-outline-info btn-sm");
            btn.className = "btn btn-neon btn-sm";

            if (cat === "Todos") {
                renderizarProductos(todosLosProductos);
            } else {
                const filtrados = todosLosProductos.filter(p => p.categoria === cat);
                renderizarProductos(filtrados);
            }
        };
    });
}

// --- SELECCIÓN Y CARRO DE COMPRAS ---
function seleccionarPieza(categoria, id, nombre, precio) {
    piezasSeleccionadas[categoria] = { id, nombre, precio };
    actualizarUI();
}

function actualizarUI() {
    const lista = document.getElementById('lista-piezas-seleccionadas');
    const totalUI = document.getElementById('precio-total-ui'); 
    let html = "";
    let total = 0;

    Object.keys(piezasSeleccionadas).forEach(cat => {
        const item = piezasSeleccionadas[cat];
        html += `<div class="d-flex justify-content-between mb-2 small">
                    <span><strong>${cat}:</strong> ${item.nombre}</span>
                    <span class="text-info">$${item.precio}</span>
                 </div>`;
        total += item.precio;
    });

    lista.innerHTML = html || '<p class="text-secondary small">Selecciona componentes...</p>';
    if (totalUI) totalUI.innerText = `$${total.toFixed(2)}`;
}

// --- BOTÓN ESCANEAR Y MODAL ---
document.getElementById('btn-escanear').onclick = async () => {
    if (Object.keys(piezasSeleccionadas).length === 0) {
        alert("Por favor selecciona al menos un componente antes de escanear.");
        return;
    }

    const modalLoad = new bootstrap.Modal(document.getElementById('valModal'));
    modalLoad.show();

    try {
        const response = await fetch('http://127.0.0.1:5000/api/validar', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(piezasSeleccionadas)
        });
        const resultado = await response.json();
        
        setTimeout(() => {
            modalLoad.hide();
            mostrarResultados(resultado);
            
            if (resultado.errores.length > 0 || resultado.advertencias.length > 0) {
                lanzarModalAdvertencia(resultado);
            } else {
                console.log("Sistema Óptimo. Listo para la compra.");
            }
        }, 1000);

    } catch (e) {
        console.error(e);
        modalLoad.hide();
        alert("Error de conexión con el motor de validación.");
    }
};

function lanzarModalAdvertencia(res) {
    const contenedorErrores = document.getElementById('modal-lista-errores');
    let htmlLista = "<ul class='mb-0 ps-3'>";
    
    res.errores.forEach(err => {
        htmlLista += `<li class="text-danger mb-1"><strong>Error:</strong> ${err}</li>`;
    });
    
    res.advertencias.forEach(adv => {
        htmlLista += `<li class="text-warning mb-1"><strong>Advertencia:</strong> ${adv}</li>`;
    });
    
    htmlLista += "</ul>";
    contenedorErrores.innerHTML = htmlLista;

    const warningModal = new bootstrap.Modal(document.getElementById('warningModal'));
    warningModal.show();
}

const btnContinuar = document.getElementById('btn-continuar-compra');
if (btnContinuar) {
    btnContinuar.onclick = () => {
        const warningModalElement = document.getElementById('warningModal');
        const warningModal = bootstrap.Modal.getInstance(warningModalElement);
        warningModal.hide();
        alert("Continuando con la compra bajo riesgo de incompatibilidad...");
    };
}

function mostrarResultados(res) {
    const panel = document.getElementById('panel-diagnostico');
    if (!panel) return;
    panel.innerHTML = ""; 

    if (res.errores.length === 0 && res.advertencias.length === 0) {
        panel.innerHTML = `
            <div class="alert alert-success animate__animated animate__fadeIn">
                <i class="bi bi-shield-check-fill fs-4 me-3 text-info"></i>
                <div>
                    <strong>SISTEMA ÓPTIMO</strong><br>
                    <span class="small">Todos los componentes son compatibles.</span>
                </div>
            </div>`;
        return;
    }

    res.errores.forEach(err => {
        panel.innerHTML += `
            <div class="alert alert-danger mb-2 animate__animated animate__shakeX">
                <div class="d-flex align-items-center">
                    <i class="bi bi-x-octagon-fill fs-4 me-3"></i>
                    <div><strong>ERROR:</strong> <span class="small">${err}</span></div>
                </div>
            </div>`;
    });

    res.advertencias.forEach(adv => {
        panel.innerHTML += `
            <div class="alert alert-warning mb-2 animate__animated animate__fadeIn">
                <div class="d-flex align-items-center">
                    <i class="bi bi-exclamation-triangle-fill fs-4 me-3"></i>
                    <div><strong>AVISO:</strong> <span class="small">${adv}</span></div>
                </div>
            </div>`;
    });
}

// --- BOTÓN GENERAR PROPUESTA AUTOMÁTICA (CON RESET UI Y MANEJO DE ERRORES CORREGIDO) ---
document.getElementById('btn-generar-propuesta').onclick = async () => {
    const presupuestoInput = document.getElementById('input-presupuesto');
    const casoUsoSelect = document.getElementById('select-caso-uso');
    
    const presupuesto = parseFloat(presupuestoInput.value);
    const casoUsoId = casoUsoSelect.value;
    const casoUsoNombre = casoUsoSelect.options[casoUsoSelect.selectedIndex]?.text;

    if (!presupuesto || presupuesto <= 0) {
        alert("Por favor, ingresa un presupuesto válido.");
        return;
    }
    if (!casoUsoId) {
        alert("Por favor, selecciona un caso de uso.");
        return;
    }

    const contenedor = document.getElementById('contenedor-propuesta');
    contenedor.style.display = "block";
    
    // UI: Mostrar estado de carga
    contenedor.innerHTML = `
        <div class="text-center p-5 glass-card animate__animated animate__fadeIn">
            <div class="spinner-border text-info mb-3" role="status"></div>
            <h5 class="text-info">Diseñando tu ensamble ideal...</h5>
            <p class="text-secondary small">Calculando compatibilidad para: ${casoUsoNombre}</p>
        </div>
    `;

    try {
        // Petición REAL al backend
        const response = await fetch('http://127.0.0.1:5000/api/generar-propuesta', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ 
                presupuesto: presupuesto, 
                caso_uso: casoUsoId 
            })
        });

        // Convertimos la respuesta a JSON sin importar si fue error o éxito
        const propuesta = await response.json();

        // Si el backend devolvió un error (ej. 400 por falta de presupuesto)
        if (!response.ok) {
            contenedor.innerHTML = `
                <div class="alert alert-danger p-4 animate__animated animate__shakeX mt-3 glass-card text-center">
                    <i class="bi bi-x-circle fs-3 me-2 text-danger"></i><br>
                    <strong>Error de Ensamble:</strong><br>
                    <span class="small text-light">${propuesta.error}</span>
                </div>`;
            return; // Detenemos la ejecución aquí
        }

        // Validación extra de seguridad por si el array viene vacío
        if (!propuesta.piezas || propuesta.piezas.length === 0) {
            contenedor.innerHTML = `
                <div class="alert alert-warning p-4 animate__animated animate__fadeIn mt-3 glass-card">
                    <i class="bi bi-exclamation-triangle fs-4 me-2"></i>
                    <strong>Presupuesto insuficiente.</strong> No encontramos componentes de gama adecuada para "${casoUsoNombre}" por $${presupuesto}. Te sugerimos aumentar el presupuesto.
                </div>`;
            return;
        }

        // Construir el HTML de la propuesta
        let htmlPropuesta = `
            <div class="glass-card p-4 animate__animated animate__fadeInUp border-info mt-3">
                <div class="d-flex justify-content-between align-items-center mb-3">
                    <h4 class="fw-bold text-info m-0"><i class="bi bi-stars me-2"></i>Propuesta Recomendada</h4>
                    <div class="text-end">
                        <span class="fs-4 fw-bold text-white">$${propuesta.total.toFixed(2)}</span><br>
                        <span class="small text-secondary">Presupuesto: $${presupuesto}</span>
                    </div>
                </div>
                <hr class="border-secondary">
                <div class="row">
        `;

        propuesta.piezas.forEach(pieza => {
            htmlPropuesta += `
                <div class="col-md-6 mb-2">
                    <div class="d-flex justify-content-between border-bottom border-secondary pb-1 small">
                        <span class="text-light"><strong>${pieza.categoria}:</strong> ${pieza.nombre}</span>
                        <span class="text-info">$${pieza.precio.toFixed(2)}</span>
                    </div>
                </div>
            `;
        });

        htmlPropuesta += `
                </div>
                <div class="mt-4 text-center">
                    <button class="btn btn-outline-info w-100" id="btn-transferir-ensamble">
                        <i class="bi bi-cart-plus me-2"></i>Añadir estas piezas a 'Tu Ensamble'
                    </button>
                </div>
            </div>
        `;

        contenedor.innerHTML = htmlPropuesta;

        // Lógica de transferencia y RESET a default
        document.getElementById('btn-transferir-ensamble').onclick = () => {
            // 1. Añadir al ensamble visual
            piezasSeleccionadas = {}; 
            propuesta.piezas.forEach(p => {
                seleccionarPieza(p.categoria, p.id, p.nombre, p.precio); 
            });
            
            // 2. Resetear inputs
            presupuestoInput.value = '';
            casoUsoSelect.selectedIndex = 0;
            
            // 3. Ocultar y limpiar el contenedor de propuesta
            contenedor.innerHTML = '';
            contenedor.style.display = "none";
            
            alert("¡Piezas transferidas con éxito! Revisa tu lista y ejecuta el escaneo de validación.");
        };

    } catch (error) {
        // Ahora esto SÓLO se ejecutará si Flask está apagado o hay un problema de red real
        console.error("Error obteniendo propuesta:", error);
        contenedor.innerHTML = `
            <div class="alert alert-danger p-3 glass-card mt-3 text-center">
                <i class="bi bi-wifi-off fs-4 mb-2"></i><br>
                Error de conexión. Verifica que el servidor Flask esté encendido.
            </div>`;
    }
};