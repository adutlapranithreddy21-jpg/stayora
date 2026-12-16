document.addEventListener("DOMContentLoaded", () => {
    // 1. Bootstrap client-side form validation
    document.querySelectorAll(".needs-validation").forEach((form) => {
        form.addEventListener("submit", (event) => {
            if (!form.checkValidity()) {
                event.preventDefault();
                event.stopPropagation();
            }
            form.classList.add("was-validated");
        });
    });

    // 2. Dynamic doctor time slots on Appointment Booking page
    const doctorSelect = document.getElementById("doctorSelect");
    const timeSelect = document.getElementById("appointmentTime");
    if (doctorSelect && timeSelect) {
        const updateSlots = () => {
            const option = doctorSelect.options[doctorSelect.selectedIndex];
            const slotsAttr = option ? option.getAttribute("data-slots") : "";
            if (!slotsAttr) return;
            const slots = slotsAttr.split(",").map((s) => s.trim()).filter(Boolean);
            timeSelect.innerHTML = "";
            slots.forEach((slot) => {
                const opt = document.createElement("option");
                opt.value = slot;
                opt.textContent = slot;
                timeSelect.appendChild(opt);
            });
        };
        doctorSelect.addEventListener("change", updateSlots);
        updateSlots();
    }

    // 3. Emergency Nearby Hospitals via Geolocation + Overpass API
    const findHospitalsBtn = document.getElementById("findHospitalsBtn");
    const hospitalsResult = document.getElementById("nearbyHospitalsResult");
    if (findHospitalsBtn && hospitalsResult) {
        findHospitalsBtn.addEventListener("click", () => {
            if (!navigator.geolocation) {
                hospitalsResult.innerHTML = `<span class="text-danger">Geolocation is not supported by your browser.</span>`;
                return;
            }
            hospitalsResult.innerHTML = `<div class="spinner-border spinner-border-sm text-danger me-2"></div>Requesting location and searching nearby hospitals...`;

            navigator.geolocation.getCurrentPosition(
                async (pos) => {
                    const { latitude, longitude } = pos.coords;
                    const mapsLink = `https://www.google.com/maps/search/hospitals+near+me/@${latitude},${longitude},14z`;
                    try {
                        const query = `[out:json][timeout:10];(node["amenity"="hospital"](around:6000,${latitude},${longitude});way["amenity"="hospital"](around:6000,${latitude},${longitude}););out center 5;`;
                        const resp = await fetch("https://overpass-api.de/api/interpreter", {
                            method: "POST",
                            body: query,
                        });
                        const data = await resp.json();
                        const elements = (data.elements || []).slice(0, 5);

                        if (elements.length === 0) {
                            hospitalsResult.innerHTML = `
                                <p class="mb-2">Location detected (${latitude.toFixed(4)}, ${longitude.toFixed(4)}).</p>
                                <a href="${mapsLink}" target="_blank" rel="noopener" class="btn btn-danger btn-sm">Open Nearby Hospitals in Google Maps</a>
                            `;
                            return;
                        }

                        const itemsHtml = elements
                            .map((el) => {
                                const name = (el.tags && el.tags.name) || "Hospital / Medical Center";
                                const lat = el.lat || (el.center && el.center.lat);
                                const lon = el.lon || (el.center && el.center.lon);
                                const dirUrl = `https://www.google.com/maps/dir/?api=1&destination=${lat},${lon}`;
                                return `
                                    <div class="d-flex justify-content-between align-items-center py-2 border-bottom">
                                        <div>
                                            <strong class="text-dark">${escapeHtml(name)}</strong>
                                            <div class="text-muted small">${(el.tags && el.tags["addr:street"]) || "Emergency & Inpatient Care"}</div>
                                        </div>
                                        <a href="${dirUrl}" target="_blank" rel="noopener" class="btn btn-outline-danger btn-sm">Directions</a>
                                    </div>
                                `;
                            })
                            .join("");

                        hospitalsResult.innerHTML = `
                            ${itemsHtml}
                            <div class="mt-2 text-end">
                                <a href="${mapsLink}" target="_blank" rel="noopener" class="small text-danger fw-semibold">View all on Google Maps &rarr;</a>
                            </div>
                        `;
                    } catch {
                        hospitalsResult.innerHTML = `
                            <p class="mb-2">Location detected. Open Google Maps for live hospital directions:</p>
                            <a href="${mapsLink}" target="_blank" rel="noopener" class="btn btn-danger btn-sm">Find Hospitals on Google Maps</a>
                        `;
                    }
                },
                () => {
                    hospitalsResult.innerHTML = `
                        <span class="text-danger">Location access was denied.</span>
                        <a href="https://www.google.com/maps/search/hospitals+near+me" target="_blank" rel="noopener" class="ms-2 fw-semibold">Search Hospitals on Maps</a>
                    `;
                }
            );
        });
    }

    // 4. AI Health Chatbot
    const chatForm = document.getElementById("chatForm");
    const chatInput = document.getElementById("chatInput");
    const chatWindow = document.getElementById("chatWindow");
    const clearChatBtn = document.getElementById("clearChatBtn");

    if (chatForm && chatInput && chatWindow) {
        chatWindow.scrollTop = chatWindow.scrollHeight;

        const appendBubble = (text, role, isEmergency = false) => {
            const div = document.createElement("div");
            div.className = `chat-bubble ${
                role === "user"
                    ? "chat-user"
                    : isEmergency
                    ? "chat-assistant chat-emergency"
                    : "chat-assistant"
            }`;
            div.textContent = text;
            chatWindow.appendChild(div);
            chatWindow.scrollTop = chatWindow.scrollHeight;
            return div;
        };

        const sendChat = async (message) => {
            appendBubble(message, "user");
            chatInput.value = "";
            const thinking = appendBubble("Care Connect AI is thinking...", "assistant");

            try {
                const resp = await fetch("/api/chat", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ message }),
                });
                const data = await resp.json();
                thinking.remove();

                if (!resp.ok) {
                    appendBubble(data.error || "Unable to process request.", "assistant");
                    return;
                }
                appendBubble(`${data.reply}\n\n${data.disclaimer}`, "assistant", data.is_emergency);
            } catch {
                thinking.remove();
                appendBubble("Network error. Please check your connection and try again.", "assistant");
            }
        };

        chatForm.addEventListener("submit", (e) => {
            e.preventDefault();
            const msg = chatInput.value.trim();
            if (msg) sendChat(msg);
        });

        document.querySelectorAll(".quick-chip[data-prompt]").forEach((chip) => {
            chip.addEventListener("click", () => {
                sendChat(chip.getAttribute("data-prompt"));
            });
        });

        if (clearChatBtn) {
            clearChatBtn.addEventListener("click", async () => {
                await fetch("/api/chat/clear", { method: "POST" });
                chatWindow.innerHTML = `
                    <div class="chat-bubble chat-assistant">
                        Chat cleared. Ask any general health question when you are ready.
                    </div>
                `;
            });
        }
    }

    // 5. Symptom Checker
    const symptomForm = document.getElementById("symptomForm");
    const symptomsInput = document.getElementById("symptomsInput");
    const symptomPlaceholder = document.getElementById("symptomPlaceholder");
    const symptomResultBody = document.getElementById("symptomResultBody");

    document.querySelectorAll(".symptom-tag").forEach((btn) => {
        btn.addEventListener("click", () => {
            const tag = btn.getAttribute("data-tag");
            if (!symptomsInput) return;
            const current = symptomsInput.value.trim();
            symptomsInput.value = current ? `${current}, ${tag}` : tag;
        });
    });

    if (symptomForm && symptomResultBody) {
        symptomForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            if (!symptomForm.checkValidity()) return;

            const analyzeBtn = document.getElementById("analyzeBtn");
            analyzeBtn.disabled = true;
            analyzeBtn.innerHTML = `<span class="spinner-border spinner-border-sm me-2"></span>Analyzing...`;

            try {
                const resp = await fetch("/api/symptom-check", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        symptoms: symptomsInput.value.trim(),
                        duration: document.getElementById("durationSelect").value,
                        severity: document.getElementById("severitySelect").value,
                        age_group: document.getElementById("ageGroupSelect").value,
                        conditions: document.getElementById("conditionsInput").value.trim(),
                    }),
                });
                const data = await resp.json();

                if (!resp.ok) {
                    alert(data.error || "Could not analyze symptoms.");
                    return;
                }

                const badgeClass =
                    data.urgency_level === "Emergency" || data.urgency_level === "Urgent"
                        ? "bg-danger"
                        : data.urgency_level === "Prompt Care"
                        ? "bg-warning text-dark"
                        : "bg-success";

                const explanations = (data.possible_explanations || [])
                    .map((item) => `<li>${escapeHtml(item)}</li>`)
                    .join("");
                const nextSteps = (data.recommended_next_steps || [])
                    .map((item) => `<li>${escapeHtml(item)}</li>`)
                    .join("");

                symptomPlaceholder.classList.add("d-none");
                symptomResultBody.classList.remove("d-none");
                symptomResultBody.innerHTML = `
                    <div class="d-flex justify-content-between align-items-center mb-3">
                        <h5 class="fw-bold mb-0">Assessment Summary</h5>
                        <span class="badge ${badgeClass} fs-6">${escapeHtml(data.urgency_level)}</span>
                    </div>
                    <div class="mb-3">
                        <h6 class="fw-semibold text-primary">Possible Explanations (Non-Diagnostic)</h6>
                        <ul class="small mb-0">${explanations}</ul>
                    </div>
                    <div class="mb-3">
                        <h6 class="fw-semibold text-success">Recommended Next Steps</h6>
                        <ul class="small mb-0">${nextSteps}</ul>
                    </div>
                    <div class="p-3 bg-light rounded-3 border mb-3">
                        <div class="small text-muted">Suggested Specialist</div>
                        <div class="fw-bold text-primary">${escapeHtml(data.recommended_specialty)}</div>
                        <a href="/doctors?specialty=${encodeURIComponent(data.recommended_specialty)}" class="btn btn-sm btn-cc-primary mt-2">
                            Find ${escapeHtml(data.recommended_specialty)}
                        </a>
                    </div>
                    <div class="alert alert-warning small mb-0">${escapeHtml(data.disclaimer)}</div>
                `;
            } catch {
                alert("Network error while analyzing symptoms.");
            } finally {
                analyzeBtn.disabled = false;
                analyzeBtn.innerHTML = `<i class="bi bi-search-heart me-2"></i>Analyze Symptoms`;
            }
        });
    }

    // 6. Medicine AI Lookup Fallback
    const askAiMedicineBtn = document.getElementById("askAiMedicineBtn");
    const aiMedicineResultBox = document.getElementById("aiMedicineResultBox");
    if (askAiMedicineBtn && aiMedicineResultBox) {
        askAiMedicineBtn.addEventListener("click", async () => {
            const q = askAiMedicineBtn.getAttribute("data-query");
            askAiMedicineBtn.disabled = true;
            askAiMedicineBtn.textContent = "Searching with AI...";
            try {
                const resp = await fetch(`/api/medicines/search?q=${encodeURIComponent(q)}`);
                const data = await resp.json();
                if (data.ai_result) {
                    const m = data.ai_result;
                    aiMedicineResultBox.innerHTML = `
                        <div class="cc-card p-4 text-start mx-auto" style="max-width: 640px;">
                            <div class="d-flex justify-content-between mb-2">
                                <h5 class="fw-bold mb-0">${escapeHtml(m.name)}</h5>
                                <span class="badge bg-info-subtle text-primary">${escapeHtml(m.otc_or_rx || "Reference")}</span>
                            </div>
                            <p class="small text-muted">Generic: ${escapeHtml(m.generic_name || "N/A")} &bull; ${escapeHtml(m.category || "")}</p>
                            <p class="small"><strong>Uses:</strong> ${escapeHtml(m.uses)}</p>
                            <p class="small text-danger-emphasis"><strong>Precautions:</strong> ${escapeHtml(m.precautions)}</p>
                            <p class="small text-muted mb-0"><strong>Possible Side Effects:</strong> ${escapeHtml(m.side_effects)}</p>
                        </div>
                    `;
                } else {
                    aiMedicineResultBox.innerHTML = `<div class="alert alert-info">No additional AI details available right now. Please consult a pharmacist or doctor.</div>`;
                }
            } catch {
                aiMedicineResultBox.innerHTML = `<div class="alert alert-danger">Failed to fetch medicine details.</div>`;
            } finally {
                askAiMedicineBtn.disabled = false;
                askAiMedicineBtn.textContent = `Look Up "${q}" with Care Connect AI`;
            }
        });
    }
});

function escapeHtml(str) {
    return String(str || "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}
