
// ==========================================
// PLANTCARE - MAIN JAVASCRIPT
// ==========================================

// ==========================================
// PLANT MODAL
// ==========================================

const modal = document.getElementById("plant-modal");
const openButton = document.getElementById("open-modal");
const closeButton = document.getElementById("close-modal");
const plantForm = document.getElementById("plant-form");
const plantsContainer = document.getElementById("plants-container");

let editingPlantId = null;

// Open Add Plant Popup
if (openButton) {
    openButton.addEventListener("click", () => {
        editingPlantId = null;
        plantForm.reset();

        document.querySelector("#plant-modal .modal-content h2").textContent =
            "Add a New Plant 🌱";

        plantForm.querySelector(".submit-button").textContent =
            "Add Plant 🌿";

        modal.classList.add("show");
    });
}

// Close Plant Popup
if (closeButton) {
    closeButton.addEventListener("click", () => {
        modal.classList.remove("show");
    });
}

if (modal) {
    modal.addEventListener("click", (event) => {
        if (event.target === modal) {
            modal.classList.remove("show");
        }
    });
}

// ==========================================
// LOAD PLANTS
// ==========================================

async function loadPlants() {
    if (!plantsContainer) return;

    try {
        const response = await fetch("/api/plants");

        if (!response.ok) {
            throw new Error("Unable to load plants");
        }

        const plants = await response.json();

        plantsContainer.innerHTML = "";

        const totalPlants = document.getElementById("total-plants");

        if (totalPlants) {
            totalPlants.textContent = plants.length;
        }

        if (plants.length === 0) {
            plantsContainer.innerHTML = `
                <p class="empty-message">
                    Your garden is waiting! Add your first plant 🌱
                </p>
            `;
            return;
        }

        plants.forEach((plant) => {
            const card = document.createElement("div");
            card.className = "plant-card";
            card.style.cursor = "pointer";

            card.addEventListener("click", (event) => {
                if (event.target.closest("button")) return;
                window.location.href = `/plant/${plant.id}`;
            });

            const image = document.createElement("div");
            image.className = "plant-image";

            if (plant.photo) {
                const img = document.createElement("img");
                img.src = `/static/uploads/${encodeURIComponent(plant.photo)}`;
                img.alt = plant.name;
                img.style.width = "100%";
                img.style.height = "100%";
                img.style.objectFit = "cover";
                image.appendChild(img);
            } else {
                image.textContent = plant.emoji || "🌿";
            }

            const info = document.createElement("div");
            info.className = "plant-info";

            const name = document.createElement("h3");
            name.textContent = plant.name;

            const type = document.createElement("p");
            type.textContent = plant.plant_type;

            const details = document.createElement("div");
            details.className = "plant-details";

            const water = document.createElement("span");
            water.className = "water";
            water.textContent = "💧 " + plant.water;

            const health = document.createElement("span");
            health.className = "health";
            health.textContent = "● " + plant.health;

            const actions = document.createElement("div");
            actions.className = "plant-actions";

            const editButton = document.createElement("button");
            editButton.className = "edit-button";
            editButton.textContent = "Edit";

            editButton.addEventListener("click", () => {
                editPlant(plant);
            });

            const deleteButton = document.createElement("button");
            deleteButton.className = "delete-button";
            deleteButton.textContent = "Delete";

            deleteButton.addEventListener("click", () => {
                deletePlant(plant.id);
            });

            actions.append(editButton, deleteButton);
            details.append(water, health);
            info.append(name, type, details, actions);
            card.append(image, info);

            plantsContainer.appendChild(card);
        });

    } catch (error) {
        plantsContainer.textContent =
            "Unable to load plants. Please refresh.";
        console.error(error);
    }
}

// ==========================================
// PLANT EMOJI
// ==========================================

function getPlantEmoji(type) {
    const emojis = {
        "Indoor Plant": "🪴",
        "Outdoor Plant": "🌿",
        "Flowering Plant": "🌸",
        "Succulent": "🌵",
        "Herb": "🌱"
    };

    return emojis[type] || "🌿";
}

// ==========================================
// ADD OR UPDATE PLANT
// ==========================================

if (plantForm) {
    plantForm.addEventListener("submit", async (event) => {
        event.preventDefault();

        const name = document.getElementById("plant-name").value.trim();
        const type = document.getElementById("plant-type").value;
        const water = document.getElementById("plant-water").value;

        if (!name) {
            alert("Please enter a plant name.");
            return;
        }

        const formData = new FormData();

        formData.append("name", name);
        formData.append("type", type);
        formData.append("water", water);
        formData.append(
            "sunlight",
            document.getElementById("plant-sunlight").value
        );
        formData.append(
            "soil",
            document.getElementById("plant-soil").value
        );
        formData.append(
            "temperature",
            document.getElementById("plant-temperature").value
        );
        formData.append("emoji", getPlantEmoji(type));

        const photo = document.getElementById("plant-photo").files[0];

        if (photo) {
            formData.append("photo", photo);
        }

        try {
            let url = "/api/plants";
            let method = "POST";

            if (editingPlantId !== null) {
                url = `/api/plants/${editingPlantId}`;
                method = "PUT";
            }

            const response = await fetch(url, {
                method,
                body: formData
            });

            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.error || "Unable to save plant");
            }

            plantForm.reset();
            modal.classList.remove("show");
            editingPlantId = null;

            await loadPlants();

        } catch (error) {
            alert(error.message);
            console.error(error);
        }
    });
}

// ==========================================
// EDIT PLANT
// ==========================================

function editPlant(plant) {
    editingPlantId = plant.id;

    document.getElementById("plant-name").value = plant.name;
    document.getElementById("plant-type").value = plant.plant_type;
    document.getElementById("plant-water").value = plant.water;

    document.getElementById("plant-sunlight").value =
        plant.sunlight || "Indirect sunlight";

    document.getElementById("plant-soil").value =
        plant.soil || "";

    document.getElementById("plant-temperature").value =
        plant.temperature || "";

    document.querySelector("#plant-modal .modal-content h2").textContent =
        "Edit Plant 🌿";

    plantForm.querySelector(".submit-button").textContent =
        "Save Changes";

    modal.classList.add("show");
}

// ==========================================
// DELETE PLANT
// ==========================================

async function deletePlant(id) {
    const confirmed = confirm(
        "Are you sure you want to delete this plant?"
    );

    if (!confirmed) return;

    try {
        const response = await fetch(`/api/plants/${id}`, {
            method: "DELETE"
        });

        if (!response.ok) {
            throw new Error("Unable to delete plant");
        }

        await loadPlants();

    } catch (error) {
        alert("Something went wrong while deleting the plant.");
        console.error(error);
    }
}

// ==========================================
// REMINDER SYSTEM
// ==========================================

const reminderModal = document.getElementById("reminder-modal");
const reminderForm = document.getElementById("reminder-form");
const openReminderButton = document.getElementById("open-reminder-modal");
const closeReminderButton = document.getElementById("close-reminder-modal");

if (openReminderButton) {
    openReminderButton.addEventListener("click", async () => {
        await loadReminderPlants();

        if (reminderModal) {
            reminderModal.classList.add("show");
        }
    });
}

if (closeReminderButton) {
    closeReminderButton.addEventListener("click", () => {
        reminderModal.classList.remove("show");
    });
}

async function loadReminderPlants() {
    try {
        const response = await fetch("/api/plants");

        if (!response.ok) {
            throw new Error("Unable to load plants");
        }

        const plants = await response.json();
        const select = document.getElementById("reminder-plant");

        if (!select) return;

        select.innerHTML = '<option value="">Choose a plant</option>';

        plants.forEach((plant) => {
            const option = document.createElement("option");
            option.value = plant.id;
            option.textContent = plant.name;
            select.appendChild(option);
        });

    } catch (error) {
        console.error("Error loading reminder plants:", error);
    }
}

// ==========================================
// LOAD REMINDERS
// ==========================================


async function loadReminders() {
    const list = document.getElementById("reminders-list");

    if (!list) return;

    try {
        const response = await fetch("/api/reminders");

        if (!response.ok) {
            throw new Error("Unable to load reminders: " + response.status);
        }

        const reminders = await response.json();

        // DISPLAY REMINDERS FIRST
        list.innerHTML = "";

        if (!reminders.length) {
            list.textContent = "No reminders yet 🌱";
        } else {
            reminders.forEach((reminder) => {
                const card = document.createElement("div");
                card.className = "reminder-card";

                const heading = document.createElement("h3");
                heading.textContent =
                    (reminder.reminder_type === "Watering" ? "💧 " : "🌸 ") +
                    reminder.reminder_type;

                const details = document.createElement("p");
                details.textContent =
                    reminder.plant_name + " | " +
                    reminder.reminder_date + " | " +
                    reminder.reminder_time;

                const status = document.createElement("p");
                status.textContent = reminder.completed
                    ? "Completed ✓"
                    : "Upcoming";

                card.append(heading, details, status);

               
if (!reminder.completed) {
    const button = document.createElement("button");
    button.textContent = "Mark Completed";
    button.className = "complete-button";

    button.addEventListener("click", async () => {
        const result = await fetch(
            `/api/reminders/${reminder.id}`,
            { method: "PATCH" }
        );

        if (result.ok) {

    const data = await result.json();

    await loadReminders();
    await loadRewardStats();

    if (data.coins_earned > 0) {
        alert(
            "🎉 Congratulations!\n\n" +
            "You completed 21 reminders!\n" +
            "You earned 10 PlantCare coins! 🪙"
        );
    }
}
    });

    card.appendChild(button);
}

// DELETE BUTTON - AVAILABLE FOR ALL REMINDERS
const deleteButton = document.createElement("button");
deleteButton.textContent = "🗑 Delete";
deleteButton.className = "delete-reminder-button";

deleteButton.addEventListener("click", async () => {
    await deleteReminder(reminder.id);
});

card.appendChild(deleteButton);

                list.appendChild(card);
            });
        }

        // UPDATE DASHBOARD SEPARATELY
        try {
            await updateDashboardWidgets(reminders);
        } catch (error) {
            console.error("Dashboard widget error:", error);
        }

    } catch (error) {
        list.textContent = "Unable to load reminders.";
        console.error("Reminder loading error:", error);
    }
}

async function deleteReminder(id) {
    const confirmed = confirm(
        "Are you sure you want to delete this reminder?"
    );

    if (!confirmed) return;

    try {
        const response = await fetch(`/api/reminders/${id}`, {
            method: "DELETE"
        });

        if (!response.ok) {
            throw new Error("Unable to delete reminder");
        }

        await loadReminders();

    } catch (error) {
        alert("Something went wrong while deleting the reminder.");
        console.error(error);
    }
}

// ==========================================
// SAVE REMINDER
// ==========================================

if (reminderForm) {
    reminderForm.addEventListener("submit", async (event) => {
        event.preventDefault();

        const reminderData = {
            plant_id: document.getElementById("reminder-plant").value,
            reminder_type: document.getElementById("reminder-type").value,
            reminder_date: document.getElementById("reminder-date").value,
            reminder_time: document.getElementById("reminder-time").value,
            notes: document.getElementById("reminder-notes").value
        };

        try {
            const response = await fetch("/api/reminders", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify(reminderData)
            });

            const result = await response.json();

            if (!response.ok) {
                throw new Error(result.error || "Unable to save reminder");
            }

            reminderForm.reset();
            reminderModal.classList.remove("show");

            await loadReminders();

            alert("Reminder saved successfully! 🌱");

        } catch (error) {
            alert(error.message);
            console.error(error);
        }
    });
}

// ==========================================
// PUSH NOTIFICATIONS
// ==========================================

// Your VAPID PUBLIC key
const publicKey =
    "BAPI4ldy0Qa6MFh28UFSrjzOwdbrchuiEXdjKzfI8b2hc0h7d7SIgO3-v2Gh6LApp8dy1ZSurulZPfNZgQDVGyk";

// Convert VAPID key
function urlBase64ToUint8Array(base64String) {
    const padding = "=".repeat((4 - base64String.length % 4) % 4);

    const base64 = (base64String + padding)
        .replace(/-/g, "+")
        .replace(/_/g, "/");

    const rawData = window.atob(base64);

    return Uint8Array.from(
        [...rawData].map(char => char.charCodeAt(0))
    );
}

// Register Service Worker
async function registerServiceWorker() {
    try {
        const registration = await navigator.serviceWorker.register(
            "/service-worker.js"
        );

        console.log("Service Worker Registered!");
        console.log("Scope:", registration.scope);

        return registration;

    } catch (error) {
        console.error("Service Worker registration failed:", error);
        return null;
    }
}

// Create notification button if it is missing
function createNotificationButton() {
    let button = document.getElementById("enable-notifications");

    if (button) return button;

    const reminderSection = document.getElementById("care-reminders");

    if (!reminderSection) return null;

    button = document.createElement("button");
    button.type = "button";
    button.id = "enable-notifications";
    button.textContent = "🔔 Enable Notifications";

    reminderSection.insertBefore(
        button,
        reminderSection.querySelector("#reminders-list")
    );

    return button;
}

// Enable Push Notifications
async function enablePushNotifications() {
    alert("Enable Notifications button clicked!");
    try {
        if (!("Notification" in window)) {
            alert("Notifications are not supported by this browser.");
            return;
        }

        if (!("serviceWorker" in navigator) ||
            !("PushManager" in window)) {
            alert("Push notifications are not supported.");
            return;
        }

        const permission = await Notification.requestPermission();
        console.log("Notification permission:", permission);
        alert("Permission status: " + permission);

        if (permission !== "granted") {
            alert("Please allow notifications in your browser.");
            return;
        }

       console.log("STEP 1: Waiting for service worker...");

const registration = await navigator.serviceWorker.ready;

console.log("STEP 2: Service worker ready!", registration);

let subscription =
    await registration.pushManager.getSubscription();

console.log("STEP 3: Existing subscription:", subscription);

if (!subscription) {
    console.log("STEP 4: Creating new subscription...");

    subscription = await registration.pushManager.subscribe({
        userVisibleOnly: true,
        applicationServerKey:
            urlBase64ToUint8Array(publicKey)
    });

    console.log("STEP 5: Subscription created!", subscription);
}

        if (!subscription) {
            subscription = await registration.pushManager.subscribe({
                userVisibleOnly: true,
                applicationServerKey:
                    urlBase64ToUint8Array(publicKey)
            });
        }
        console.log("STEP 6: Sending subscription to Flask...");
        const response = await fetch("/api/subscribe", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(subscription)
        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(
                result.error || "Unable to save notification subscription"
            );
        }

        alert("Push notifications enabled successfully! 🌱");

    } catch (error) {
        console.error("Push notification error:", error);
        alert("Unable to enable notifications: " + error.message);
    }
}

// Connect notification button
function setupNotificationButton() {
    const button = createNotificationButton();

    if (button) {
        button.addEventListener("click", enablePushNotifications);
    }
}

// ==========================================
// INITIAL LOAD
// ==========================================

document.addEventListener("DOMContentLoaded", async () => {
    await loadPlants();
    await loadReminderPlants();
    await loadReminders();
    await loadRewardStats();

    await registerServiceWorker();

    setupNotificationButton();
});

// ==========================================
// DYNAMIC DASHBOARD WIDGETS
// ==========================================

async function updateDashboardWidgets(reminders) {

    const schedule = document.getElementById("watering-schedule");
    const fertilizerSchedule = document.getElementById("fertilizer-schedule-list");
    const upcoming = document.getElementById("upcoming-reminders");
    const wateringToday = document.getElementById("watering-today");
    const upcomingTasks = document.getElementById("upcoming-tasks");
    const plantHealth = document.getElementById("plant-health");

    const now = new Date();

    const today = [
        now.getFullYear(),
        String(now.getMonth() + 1).padStart(2, "0"),
        String(now.getDate()).padStart(2, "0")
    ].join("-");

    const pending = reminders.filter(r => !r.completed);

    const todayWatering = pending.filter(r =>
        r.reminder_type === "Watering" &&
        r.reminder_date === today
    );

    if (wateringToday) {
        wateringToday.textContent = todayWatering.length;
    }

    if (upcomingTasks) {
        upcomingTasks.textContent = pending.length;
    }

    // PLANT HEALTH
    const plantsResponse = await fetch("/api/plants");
    const plants = await plantsResponse.json();

    const healthyPlants = plants.filter(p =>
        (p.health || "").toLowerCase() === "healthy"
    );

    const healthPercentage = plants.length
        ? Math.round((healthyPlants.length / plants.length) * 100)
        : 0;

    if (plantHealth) {
        plantHealth.textContent = healthPercentage + "%";
    }

    // WATERING SCHEDULE
    if (schedule) {

        schedule.innerHTML = "";

        const wateringReminders = pending.filter(r =>
            r.reminder_type === "Watering"
        );

        if (!wateringReminders.length) {
            schedule.innerHTML = `
                <p class="empty-message">
                    No watering reminders scheduled 💧
                </p>
            `;
        } else {

            wateringReminders.forEach(reminder => {

                const card = document.createElement("div");
                card.className = "task";

                const icon = document.createElement("span");
                icon.className = "task-icon";
                icon.textContent = "💧";

                const details = document.createElement("div");

                const name = document.createElement("strong");
                name.textContent = reminder.plant_name;

                const time = document.createElement("small");
                time.textContent =
                    reminder.reminder_date + " · " +
                    reminder.reminder_time;

                details.append(name, time);

                const status = document.createElement("span");
                status.className = "task-time";

                status.textContent =
                    reminder.reminder_date === today
                        ? "Today"
                        : reminder.reminder_date < today
                            ? "Overdue"
                            : "Upcoming";

                card.append(icon, details, status);
                schedule.appendChild(card);

            });
        }
    }
    
    // FERTILIZER SCHEDULE
    if (fertilizerSchedule) {

        fertilizerSchedule.innerHTML = "";

        const fertilizerReminders = pending.filter(r =>
            r.reminder_type === "Fertilizer"
        );

        if (!fertilizerReminders.length) {

            fertilizerSchedule.innerHTML = `
                <p class="empty-message">
                    No fertilizer reminders scheduled 🌸
                </p>
            `;

        } else {

            fertilizerReminders.forEach(reminder => {

                const card = document.createElement("div");
                card.className = "task";

                const icon = document.createElement("span");
                icon.className = "task-icon";
                icon.textContent = "🌸";

                const details = document.createElement("div");

                const name = document.createElement("strong");
                name.textContent = reminder.plant_name;

                const time = document.createElement("small");
                time.textContent =
                    reminder.reminder_date + " · " +
                    reminder.reminder_time;

                details.append(name, time);

                const status = document.createElement("span");
                status.className = "task-time";

                status.textContent =
                    reminder.reminder_date === today
                        ? "Today"
                        : reminder.reminder_date < today
                            ? "Overdue"
                            : "Upcoming";

                card.append(icon, details, status);
                fertilizerSchedule.appendChild(card);

            });
        }
    }

    // UPCOMING REMINDERS
    if (upcoming) {

        upcoming.innerHTML = "";

        if (!pending.length) {

            upcoming.innerHTML = `
                <p class="empty-message">
                    You're all caught up! 🌿
                </p>
            `;

        } else {

            pending.forEach(reminder => {

                const card = document.createElement("div");
                card.className = "reminder";

                const icon = document.createElement("span");

                icon.textContent =
                    reminder.reminder_type === "Watering"
                        ? "💧"
                        : "🌸";

                const details = document.createElement("div");

                const heading = document.createElement("strong");
                heading.textContent =
                    reminder.reminder_type + " · " +
                    reminder.plant_name;

                const time = document.createElement("small");
                time.textContent =
                    reminder.reminder_date + " · " +
                    reminder.reminder_time;

                details.append(heading, time);
                card.append(icon, details);

                upcoming.appendChild(card);

            });
        }
    }
}

// ==========================================
// PLANTCARE REWARD SYSTEM
// ==========================================

async function loadRewardStats() {

    const rewardBox = document.getElementById("reward-widget");

    if (!rewardBox) {
        console.error("Rewards section not found!");
        return;
    }

    try {
        const response = await fetch("/api/rewards");

        if (!response.ok) {
            throw new Error("Unable to load rewards: " + response.status);
        }

        const data = await response.json();

        const progress = data.progress;
        const percentage = (progress / 21) * 100;

        rewardBox.innerHTML = `
            <div class="reward-card">

                <div class="reward-stats">

                    <div>
                        <h3>${data.completed_count}</h3>
                        <p>Completed Reminders</p>
                    </div>

                    <div>
                        <h3>🪙 ${data.coins}</h3>
                        <p>Total Coins</p>
                    </div>

                </div>

                <h3>🌱 21 Reminder Challenge</h3>

                <p>${progress} / 21 reminders completed</p>

                <div class="reward-progress">
                    <div style="width: ${percentage}%"></div>
                </div>

                <p>
                    ${21 - progress} more reminders to earn
                    your next 10 coins!
                </p>

            </div>
        `;

    } catch (error) {
        rewardBox.textContent = "Unable to load rewards. Please refresh.";
        console.error("Reward loading error:", error);
    }
}

// ==========================================
// PLANTCARE WEATHER ASSISTANT
// ==========================================

const weatherButton = document.getElementById("weather-search-btn");

async function checkWeather() {

    const areaInput = document.getElementById("weather-area");
    const status = document.getElementById("weather-status");
    const results = document.getElementById("weather-results");

    if (!areaInput || !status || !results) return;

    const area = areaInput.value.trim();

    if (!area) {
        status.textContent = "Please enter your area.";
        results.hidden = true;
        return;
    }

    weatherButton.disabled = true;
    weatherButton.textContent = "Checking...";
    status.textContent = "Fetching your local weather... 🌤️";
    results.hidden = true;

    try {

        const response = await fetch(
            "/api/weather?area=" + encodeURIComponent(area)
        );

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Unable to fetch weather.");
        }

        document.getElementById("weather-location").textContent =
            data.location + (data.country ? ", " + data.country : "");

        document.getElementById("weather-temperature").textContent =
            data.temperature + "°C";

        document.getElementById("weather-description").textContent =
            data.description;

        document.getElementById("weather-humidity").textContent =
            data.humidity + "%";

        document.getElementById("weather-rain").textContent =
            data.rain + " mm";

        document.getElementById("weather-rain-probability").textContent =
            data.rain_probability + "%";

        document.getElementById("weather-wind").textContent =
            data.wind + " km/h";

        document.getElementById("weather-watering").textContent =
            data.watering;

        document.getElementById("weather-watering-text").textContent =
            data.watering_advice;

        document.getElementById("weather-fertilizer").textContent =
            data.fertilizer;

        document.getElementById("weather-fertilizer-text").textContent =
            data.fertilizer_advice;

        results.hidden = false;

        status.textContent = "Weather updated successfully! 🌿";

    } catch (error) {

        status.textContent = error.message;
        results.hidden = true;

        console.error("Weather error:", error);

    } finally {

        weatherButton.disabled = false;
        weatherButton.textContent = "Check Weather →";

    }
}

if (weatherButton) {
    weatherButton.addEventListener("click", checkWeather);
}

const weatherArea = document.getElementById("weather-area");

if (weatherArea) {
    weatherArea.addEventListener("keydown", function(event) {
        if (event.key === "Enter") {
            checkWeather();
        }
    });
}

// Load default area weather when dashboard opens
document.addEventListener("DOMContentLoaded", function() {
    checkWeather();
});
