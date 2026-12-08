(function () {
  if (document.getElementById("bonamurChatWidget")) return;

  const INITIAL_CHIPS = [
    "¿Tienen punto en Chapinero?",
    "Algo no tan dulce",
    "Cotizar evento o caja",
    "Quiero ser aliado"
  ];

  const API_BASE =
    window.location.protocol === "file:" || window.location.port !== "3000"
      ? "http://127.0.0.1:3000"
      : "";

  const history = [];

  const root = document.createElement("div");
  root.id = "bonamurChatWidget";
  root.innerHTML = `
    <button type="button" class="bonamur-chat-launcher" id="bonamurChatLauncher" aria-label="Abrir chat Bonamûr">
      <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
        <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"></path>
      </svg>
      <span>Chat Bonamûr</span>
    </button>

    <section class="bonamur-chat-panel" id="bonamurChatPanel" aria-label="Asistente Bonamûr">
      <header class="bonamur-chat-header">
        <div class="bonamur-chat-title-wrap">
          <h3 class="bonamur-chat-title">Bonamûr</h3>
          <span class="bonamur-chat-subtitle">Ruta, Sommelier, Eventos y Aliados</span>
        </div>
        <button type="button" class="bonamur-chat-close" id="bonamurChatClose" aria-label="Cerrar chat">&times;</button>
      </header>

      <div class="bonamur-chat-messages" id="bonamurChatMessages"></div>

      <div class="bonamur-chips-bar" id="bonamurChipsBar"></div>

      <!-- Flujo 3: Pre-cotizador de Eventos y Cajas (4 pasos) -->
      <div class="bonamur-flow-card" id="bonamurCotizadorForm">
        <p class="bonamur-flow-title">Pre-cotizador de Eventos y Cajas (4 pasos)</p>
        <select id="cotOcasion">
          <option value="">1. ¿Para qué ocasión es?</option>
          <option value="Evento social / boda / fiesta">Evento social / boda / fiesta</option>
          <option value="Regalo corporativo">Regalo corporativo</option>
          <option value="Antojo en casa (domicilio)">Antojo en casa (domicilio)</option>
        </select>
        <select id="cotCantidad">
          <option value="">2. ¿Cuántas paletas necesitas?</option>
          <option value="Caja de 6 paletas">Caja de 6 paletas</option>
          <option value="Caja de 12 paletas">Caja de 12 paletas</option>
          <option value="Más de 50 paletas (evento)">Más de 50 paletas (evento)</option>
        </select>
        <input type="text" id="cotFechaZona" placeholder="3. Fecha y zona de entrega (ej. Sábado, Usaquén)" maxlength="90">
        <select id="cotEmpaque">
          <option value="">4. ¿Carrito congelador o empaque térmico?</option>
          <option value="Carrito congelador">Carrito congelador</option>
          <option value="Empaque térmico">Empaque térmico</option>
          <option value="Entrega estándar">Entrega estándar</option>
        </select>
        <div class="bonamur-asesor-actions">
          <button type="button" class="bonamur-asesor-submit" id="cotSubmitBtn">Generar cotización</button>
          <button type="button" class="bonamur-asesor-cancel" id="cotCancelBtn">Cerrar</button>
        </div>
      </div>

      <!-- Flujo 4: Captación de Nuevos Aliados Comerciales (B2B) -->
      <div class="bonamur-flow-card" id="bonamurAliadoForm">
        <p class="bonamur-flow-title">Quiero vender Bonamûr en mi local (B2B)</p>
        <input type="text" id="aliadoNegocio" placeholder="1. Nombre del negocio" maxlength="80">
        <input type="text" id="aliadoZona" placeholder="2. Barrio / Ciudad" maxlength="80">
        <select id="aliadoTipo">
          <option value="">3. Tipo de local</option>
          <option value="Restaurante">Restaurante</option>
          <option value="Café / Panadería">Café / Panadería</option>
          <option value="Tienda / Mercado">Tienda / Mercado</option>
          <option value="Hotel / Club">Hotel / Club</option>
        </select>
        <input type="text" id="aliadoTelefono" placeholder="4. Teléfono / WhatsApp de contacto" maxlength="40">
        <div class="bonamur-asesor-actions">
          <button type="button" class="bonamur-asesor-submit" id="aliadoSubmitBtn">Enviar datos</button>
          <button type="button" class="bonamur-asesor-cancel" id="aliadoCancelBtn">Cerrar</button>
        </div>
      </div>

      <!-- Escalamiento humano -->
      <div class="bonamur-asesor-form" id="bonamurAsesorForm">
        <input type="text" id="asesorNombre" placeholder="Tu nombre" maxlength="80">
        <input type="text" id="asesorContacto" placeholder="Tu WhatsApp o teléfono" maxlength="60">
        <textarea id="asesorMensaje" rows="2" placeholder="Cuéntanos tu pedido, evento o reclamo" maxlength="300"></textarea>
        <div class="bonamur-asesor-actions">
          <button type="button" class="bonamur-asesor-submit" id="asesorSubmitBtn">Enviar a asesor</button>
          <button type="button" class="bonamur-asesor-cancel" id="asesorCancelBtn">Cancelar</button>
        </div>
      </div>

      <div class="bonamur-human-bar" id="bonamurHumanBar">
        <button type="button" class="bonamur-human-btn" id="bonamurHumanBtn">
          <span>Hablar con un asesor</span>
        </button>
      </div>

      <form class="bonamur-chat-input-row" id="bonamurChatForm">
        <input type="text" class="bonamur-chat-input" id="bonamurChatInput" placeholder="Escribe tu barrio, antojo o consulta..." autocomplete="off">
        <button type="submit" class="bonamur-chat-send">Enviar</button>
      </form>
    </section>
  `;

  document.body.appendChild(root);

  const launcher = document.getElementById("bonamurChatLauncher");
  const panel = document.getElementById("bonamurChatPanel");
  const closeBtn = document.getElementById("bonamurChatClose");
  const messagesEl = document.getElementById("bonamurChatMessages");
  const chipsBar = document.getElementById("bonamurChipsBar");
  const chatForm = document.getElementById("bonamurChatForm");
  const chatInput = document.getElementById("bonamurChatInput");
  const humanBtn = document.getElementById("bonamurHumanBtn");
  const asesorForm = document.getElementById("bonamurAsesorForm");
  const cotizadorForm = document.getElementById("bonamurCotizadorForm");
  const aliadoForm = document.getElementById("bonamurAliadoForm");

  function closeAllSubforms() {
    asesorForm.classList.remove("open");
    cotizadorForm.classList.remove("open");
    aliadoForm.classList.remove("open");
  }

  function appendMessage(text, sender, actions) {
    const bubble = document.createElement("div");
    bubble.className = "bonamur-msg " + sender;
    bubble.textContent = text;
    messagesEl.appendChild(bubble);

    if (Array.isArray(actions) && actions.length > 0) {
      const actionsRow = document.createElement("div");
      actionsRow.className = "bonamur-actions-row";
      actions.forEach(function (act) {
        const a = document.createElement("a");
        a.className = "bonamur-action-link " + (act.type || "");
        a.href = act.url;
        a.target = "_blank";
        a.rel = "noopener noreferrer";
        a.textContent = act.label;
        actionsRow.appendChild(a);
      });
      messagesEl.appendChild(actionsRow);
    }

    messagesEl.scrollTop = messagesEl.scrollHeight;
  }

  function renderChips(chips) {
    chipsBar.innerHTML = "";
    (chips || []).forEach(function (label) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "bonamur-chip";
      btn.textContent = label;
      btn.addEventListener("click", function () {
        const low = label.toLowerCase();
        if (low.includes("hablar con un asesor")) {
          closeAllSubforms();
          asesorForm.classList.add("open");
          return;
        }
        sendMessage(label);
      });
      chipsBar.appendChild(btn);
    });
  }

  async function sendMessage(text) {
    const clean = text.trim();
    if (!clean) return;

    closeAllSubforms();
    appendMessage(clean, "user");
    chatInput.value = "";
    history.push({ role: "user", content: clean });

    try {
      const res = await fetch(API_BASE + "/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: clean, history: history.slice(-6) })
      });
      if (!res.ok) throw new Error("HTTP " + res.status);
      const data = await res.json();
      const reply = data.reply || "Toca 'Hablar con un asesor' para ayudarte.";
      appendMessage(reply, "bot", data.actions || []);
      history.push({ role: "assistant", content: reply });
      renderChips(data.chips || INITIAL_CHIPS);

      if (data.startFlow === "cotizador") {
        cotizadorForm.classList.add("open");
      } else if (data.startFlow === "aliado_b2b") {
        aliadoForm.classList.add("open");
      }
    } catch (_err) {
      appendMessage(
        "En Bonamûr convertimos postres en paleta (5 sabores top y 6 aliados).\n" +
        "Elige una opción abajo o toca 'Hablar con un asesor'.",
        "bot"
      );
      renderChips(INITIAL_CHIPS);
    }
  }

  launcher.addEventListener("click", function () {
    panel.classList.toggle("open");
    if (panel.classList.contains("open") && messagesEl.children.length === 0) {
      appendMessage(
        "¡Hola! Soy el asistente de Bonamûr.\n¿Buscas un punto aliado, recomendación de sabor, cotizar evento o ser aliado?",
        "bot"
      );
      renderChips(INITIAL_CHIPS);
    }
  });

  closeBtn.addEventListener("click", function () {
    panel.classList.remove("open");
  });

  chatForm.addEventListener("submit", function (e) {
    e.preventDefault();
    sendMessage(chatInput.value);
  });

  humanBtn.addEventListener("click", function () {
    const isOpen = asesorForm.classList.contains("open");
    closeAllSubforms();
    if (!isOpen) {
      asesorForm.classList.add("open");
      document.getElementById("asesorNombre").focus();
    }
  });

  document.getElementById("asesorCancelBtn").addEventListener("click", closeAllSubforms);
  document.getElementById("cotCancelBtn").addEventListener("click", closeAllSubforms);
  document.getElementById("aliadoCancelBtn").addEventListener("click", closeAllSubforms);

  document.getElementById("asesorSubmitBtn").addEventListener("click", async function () {
    const nombre = document.getElementById("asesorNombre").value.trim();
    const contacto = document.getElementById("asesorContacto").value.trim();
    const mensaje = document.getElementById("asesorMensaje").value.trim();
    if (!nombre || !contacto || !mensaje) {
      appendMessage("Por favor completa tu nombre, contacto y mensaje.", "bot");
      return;
    }
    try {
      const res = await fetch(API_BASE + "/api/asesor", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ nombre, contacto, mensaje })
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Error");
      appendMessage(data.reply, "bot");
      document.getElementById("asesorNombre").value = "";
      document.getElementById("asesorContacto").value = "";
      document.getElementById("asesorMensaje").value = "";
      closeAllSubforms();
    } catch (_err) {
      appendMessage("No pude enviar la solicitud. Verifica que el servidor esté encendido.", "bot");
    }
  });

  document.getElementById("cotSubmitBtn").addEventListener("click", async function () {
    const ocasion = document.getElementById("cotOcasion").value.trim();
    const cantidad = document.getElementById("cotCantidad").value.trim();
    const fechaZona = document.getElementById("cotFechaZona").value.trim();
    const empaque = document.getElementById("cotEmpaque").value.trim();
    if (!ocasion || !cantidad || !fechaZona || !empaque) {
      appendMessage("Completa los 4 pasos de la pre-cotización para generarla.", "bot");
      return;
    }
    try {
      const res = await fetch(API_BASE + "/api/cotizacion", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ocasion, cantidad, fechaZona, empaque })
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Error");
      appendMessage(data.reply, "bot", data.actions || []);
      closeAllSubforms();
    } catch (_err) {
      appendMessage("No pude generar la pre-cotización. Verifica el servidor local.", "bot");
    }
  });

  document.getElementById("aliadoSubmitBtn").addEventListener("click", async function () {
    const negocio = document.getElementById("aliadoNegocio").value.trim();
    const zona = document.getElementById("aliadoZona").value.trim();
    const tipoLocal = document.getElementById("aliadoTipo").value.trim();
    const telefono = document.getElementById("aliadoTelefono").value.trim();
    if (!negocio || !zona || !tipoLocal || !telefono) {
      appendMessage("Completa los 4 datos del negocio para enviarlo al equipo comercial.", "bot");
      return;
    }
    try {
      const res = await fetch(API_BASE + "/api/aliado-lead", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ negocio, zona, tipoLocal, telefono })
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Error");
      appendMessage(data.reply, "bot");
      closeAllSubforms();
    } catch (_err) {
      appendMessage("No pude enviar los datos B2B. Verifica el servidor local.", "bot");
    }
  });
})();
