
const form = document.querySelector(".flight-search");
const tableBody = document.querySelector(".table-wrap tbody");
const message = document.getElementById("search-message");
const pagination = document.querySelector(".flight-pagination");

let loading = false;

async function searchFlights(params) {
    if (loading || document.querySelector(".fav-toggle:disabled")) {
        return;
    }

    loading = true;
    message.textContent = "Loading flights...";

    const stars = document.querySelectorAll(".fav-toggle");
    stars.forEach(button => button.disabled = true);

    try {
        const [response, favResponse] = await Promise.all([
            fetch(`/api/flights?${params}`),
            fetch("/api/favorites")
        ]);

        if (response.status === 401 || favResponse.status === 401) {
            window.location.href = "/login";
            return;
        }

        const data = await response.json();
        const favorites = await favResponse.json();

        if (!response.ok || !favResponse.ok) {
            throw new Error(data.error || favorites.error || "Search failed.");
        }

        const favoriteIds = new Set(
            favorites.favorites.map(item => item.flight_id)
        );

        document.getElementById("fav-count").textContent = favorites.count;
        tableBody.replaceChildren();

        data.flights.forEach(flight => {
            const row = tableBody.insertRow();
            const isFavorite = favoriteIds.has(flight.id);

            // Favorite button
            const cell = row.insertCell();
            cell.className = "fav-cell";

            const button = document.createElement("button");
            button.type = "button";
            button.className = "fav-toggle";
            button.dataset.flightId = flight.id;
            button.dataset.flightNumber = flight.flight_number;
            button.textContent = isFavorite ? "★" : "☆";
            button.setAttribute("aria-pressed", String(isFavorite));
            button.setAttribute(
                "aria-label",
                isFavorite
                    ? `Remove ${flight.flight_number} from favorites`
                    : `Add ${flight.flight_number} to favorites`
            );

            cell.appendChild(button);

            // Flight information
            row.insertCell().textContent = flight.flight_number;
            row.insertCell().textContent = flight.destination;
            row.insertCell().textContent = flight.departure_time;
            row.insertCell().textContent = flight.arrival_time;

            // Flight status
            const statusCell = row.insertCell();
            const badge = document.createElement("span");

            badge.className = "badge badge-" +
                flight.status.toLowerCase().replaceAll(" ", "-");

            badge.textContent = flight.status;
            statusCell.appendChild(badge);

            if (flight.delay_minutes > 0) {
                const delay = document.createElement("span");
                delay.className = "delay-note";
                delay.textContent = `+${flight.delay_minutes} min`;
                statusCell.appendChild(delay);
            }
        });

        // No matching results
        if (data.flights.length === 0) {
            const cell = tableBody.insertRow().insertCell();
            cell.colSpan = 6;
            cell.className = "empty";
            cell.textContent = "No flights match your search.";
        }

        message.textContent = `${data.total} flights found.`;

        // Pagination
        pagination.replaceChildren();

        function addPageButton(label, page) {
            const button = document.createElement("button");
            button.type = "button";
            button.className = "btn";
            button.textContent = label;

            button.addEventListener("click", () => {
                const nextParams = new URLSearchParams(params);
                nextParams.set("page", page);
                searchFlights(nextParams);
            });

            pagination.appendChild(button);
        }

        if (data.page > 1) {
            addPageButton("Previous", data.page - 1);
        }

        if (data.total_pages > 0) {
            const label = document.createElement("span");
            label.textContent =
                `Page ${data.page} of ${data.total_pages}`;
            pagination.appendChild(label);
        }

        if (data.page < data.total_pages) {
            addPageButton("Next", data.page + 1);
        }

        const oldError = document.querySelector(".error");
        if (oldError) oldError.remove();

        const query = params.toString();
        history.replaceState(null, "", query ? `/?${query}` : "/");

    } catch (error) {
        message.textContent =
            error.message || "Unable to load flights.";
    } finally {
        stars.forEach(button => button.disabled = false);
        loading = false;
    }
}

// Search without refreshing the page
form.addEventListener("submit", event => {
    event.preventDefault();

    const params = new URLSearchParams(new FormData(form));
    params.set("page", 1);

    searchFlights(params);
});

// Clear search filters
const clearLink = form.querySelector(".flight-search-actions a");

clearLink.addEventListener("click", event => {
    event.preventDefault();

    if (loading || document.querySelector(".fav-toggle:disabled")) {
        return;
    }

    form.querySelectorAll("input, select").forEach(field => {
        field.value = "";
    });

    searchFlights(new URLSearchParams());
});

// Handle existing pagination links
pagination.addEventListener("click", event => {
    const link = event.target.closest("a");

    if (link) {
        event.preventDefault();
        const url = new URL(link.href);
        searchFlights(url.searchParams);
    }
});
