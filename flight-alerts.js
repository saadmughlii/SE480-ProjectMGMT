const alertPanel = document.getElementById("flight-alerts");
const alertList = document.getElementById("flight-alert-list");
const alertError = document.getElementById("flight-alert-error");
const announcement = document.getElementById("flight-alert-announcement");
const displayedAlerts = new Set();
const refreshInterval = 30_000;
let refreshing = false;

function renderAlert(alert) {
    const item = document.createElement("li");
    const message = document.createElement("span");
    const dismiss = document.createElement("button");
    message.textContent = alert.message;
    dismiss.type = "button";
    dismiss.textContent = "Dismiss";
    dismiss.setAttribute("aria-label", `Dismiss alert: ${alert.message}`);

    dismiss.addEventListener("click", async () => {
        dismiss.disabled = true;
        alertError.hidden = true;
        try {
            const response = await fetch(alert.dismiss_url, { method: "PATCH" });
            if (!response.ok) {
                throw new Error("Could not dismiss the alert.");
            }
            item.remove();
            alertPanel.hidden = alertList.childElementCount === 0;
            if (!alertPanel.hidden) {
                alertList.querySelector("button:not(:disabled)")?.focus();
            }
        } catch {
            alertError.hidden = false;
            dismiss.disabled = false;
            dismiss.focus();
        }
    });

    item.append(message, dismiss);
    alertList.append(item);
    alertPanel.hidden = false;
}

async function refreshAlerts() {
    if (refreshing || document.hidden) {
        return;
    }
    refreshing = true;
    try {
        const response = await fetch(alertPanel.dataset.listUrl, {
            headers: { Accept: "application/json" },
            cache: "no-store",
        });
        if (!response.ok) {
            return;
        }

        const { notifications } = await response.json();
        const newMessages = [];
        for (const alert of notifications) {
            if (!displayedAlerts.has(alert.id)) {
                renderAlert(alert);
                displayedAlerts.add(alert.id);
                newMessages.push(alert.message);
            }
        }
        if (newMessages.length > 0) {
            announcement.textContent = newMessages.join(" ");
        }
    } catch {
        // A temporary network failure can be retried on the next refresh.
    } finally {
        refreshing = false;
    }
}

refreshAlerts();
setInterval(refreshAlerts, refreshInterval);
document.addEventListener("visibilitychange", refreshAlerts);
