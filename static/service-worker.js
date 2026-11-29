
// RECEIVE PUSH NOTIFICATIONS
self.addEventListener("push", function (event) {
    let data = {};

    if (event.data) {
        try {
            data = event.data.json();
        } catch (error) {
            data = {
                title: "PlantCare Reminder",
                body: event.data.text()
            };
        }
    }

    const title = data.title || "🌱 PlantCare Reminder";

    const options = {
        body: data.body || "It's time to take care of your plant!",
        data: {
            url: data.url || "/"
        }
    };

    event.waitUntil(
        self.registration.showNotification(title, options)
    );
});

// HANDLE NOTIFICATION CLICK
self.addEventListener("notificationclick", function (event) {
    event.notification.close();

    const url = event.notification.data.url || "/";

    event.waitUntil(
        clients.matchAll({
            type: "window",
            includeUncontrolled: true
        }).then(function (clientList) {
            for (const client of clientList) {
                if ("focus" in client) {
                    return client.focus();
                }
            }

            return clients.openWindow(url);
        })
    );
});
