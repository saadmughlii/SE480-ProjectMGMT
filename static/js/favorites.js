// Star / unstar flights via /api/favorites. Works on the flights table and the favorites page.
(function () {
    const message = document.getElementById("fav-message");
    const countEl = document.getElementById("fav-count");

    function say(text) {
        if (message) message.textContent = text || "";
    }

    function setPressed(button, pressed) {
        const number = button.dataset.flightNumber || "flight";
        button.setAttribute("aria-pressed", String(pressed));
        button.textContent = pressed ? "\u2605" : "\u2606";
        button.setAttribute(
            "aria-label",
            pressed ? `Remove ${number} from favorites` : `Add ${number} to favorites`
        );
    }

    function syncButtons(flightId, pressed) {
        document
            .querySelectorAll(`.fav-toggle[data-flight-id="${flightId}"]`)
            .forEach((b) => setPressed(b, pressed));
    }

    async function toggle(button) {
        const flightId = button.dataset.flightId;
        const adding = button.getAttribute("aria-pressed") !== "true";
        button.disabled = true;
        say("");
        try {
            const response = await fetch(
                adding ? "/api/favorites" : `/api/favorites/${flightId}`,
                {
                    method: adding ? "POST" : "DELETE",
                    headers: { "Content-Type": "application/json", Accept: "application/json" },
                    body: adding ? JSON.stringify({ flight_id: Number(flightId) }) : undefined,
                }
            );
            const data = await response.json().catch(() => ({}));
            if (response.status === 401) {
                window.location.href = "/login";
                return;
            }
            // 409 on add means it is already a favorite: just show the star as on.
            if (!response.ok && !(adding && response.status === 409)) {
                say(data.error || "Something went wrong. Please try again.");
                return;
            }
            syncButtons(flightId, adding || response.status === 409);
            if (typeof data.count === "number" && countEl) countEl.textContent = data.count;

            if (!adding && button.hasAttribute("data-remove-row")) {
                const row = button.closest("tr");
                const body = row && row.parentElement;
                if (row) row.remove();
                if (body && body.children.length === 0) window.location.reload();
            }
        } catch {
            say("Network problem. Please try again.");
        } finally {
            button.disabled = false;
        }
    }

    document.addEventListener("click", (event) => {
        const button = event.target.closest(".fav-toggle");
        if (button) toggle(button);
    });
})();
