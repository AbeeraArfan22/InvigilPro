document.addEventListener("DOMContentLoaded", function () {
    var moveForm = document.getElementById("duty-move-form");
    if (moveForm) {
        var mode = document.getElementById("move-mode");
        var seat = document.getElementById("move-seat");
        var target = document.getElementById("move-target");
        var value = document.getElementById("move-value");
        var status = document.getElementById("move-status");
        var submit = document.getElementById("move-submit");
        var targetLabel = document.getElementById("move-target-label");
        var requestNumber = 0;

        function syncMoveTarget() {
            value.name = mode.value === "switch" ? "other" : "teacher";
            value.value = target.value;
            submit.disabled = !target.value;
        }

        async function loadMoveOptions() {
            var currentRequest = ++requestNumber;
            target.replaceChildren();
            target.disabled = true;
            submit.disabled = true;
            value.value = "";
            var switching = mode.value === "switch";
            targetLabel.textContent = switching ? "Eligible duties to switch with" : "Eligible teachers";
            submit.textContent = switching ? "Switch Duties" : "Transfer Duty";
            if (!seat.value) {
                status.textContent = "No duty selected.";
                return;
            }
            status.textContent = "Checking availability…";
            try {
                var params = new URLSearchParams({seat: seat.value, mode: mode.value});
                var response = await fetch(moveForm.dataset.optionsUrl + "?" + params.toString());
                if (!response.ok) throw new Error("Could not load choices");
                var data = await response.json();
                if (currentRequest !== requestNumber) return;
                data.options.forEach(function (item) {
                    var option = document.createElement("option");
                    option.value = switching ? JSON.stringify(item.value) : item.value;
                    option.textContent = item.label;
                    target.appendChild(option);
                });
                target.disabled = !data.options.length;
                status.textContent = data.options.length
                    ? data.options.length + " eligible choice(s)."
                    : (switching ? "No compatible duties to switch." : "No eligible teachers for this seat.");
                syncMoveTarget();
            } catch (error) {
                if (currentRequest === requestNumber) status.textContent = "Could not load choices. Select the seat again to retry.";
            }
        }
        seat.addEventListener("change", loadMoveOptions);
        mode.addEventListener("change", loadMoveOptions);
        target.addEventListener("change", syncMoveTarget);
        moveForm.addEventListener("submit", function (event) {
            syncMoveTarget();
            if (!value.value) event.preventDefault();
        });
        loadMoveOptions();
    }

    var confirmForms = document.querySelectorAll("form[data-confirm]");
    for (var i = 0; i < confirmForms.length; i++) {
        confirmForms[i].addEventListener("submit", function (event) {
            var message = event.currentTarget.getAttribute("data-confirm");
            if (!window.confirm(message)) {
                event.preventDefault();
            }
        });
    }

    var menuToggle = document.getElementById("menu-toggle");
    var sidebar = document.getElementById("sidebar");
    var backdrop = document.getElementById("sidebar-backdrop");

    function closeSidebar() {
        if (sidebar) {
            sidebar.classList.remove("open");
        }
        if (backdrop) {
            backdrop.classList.remove("open");
        }
        if (menuToggle) {
            menuToggle.setAttribute("aria-expanded", "false");
        }
    }

    if (menuToggle && sidebar && backdrop) {
        menuToggle.addEventListener("click", function () {
            var isOpen = sidebar.classList.toggle("open");
            backdrop.classList.toggle("open", isOpen);
            menuToggle.setAttribute("aria-expanded", isOpen ? "true" : "false");
        });

        backdrop.addEventListener("click", closeSidebar);

        document.addEventListener("keydown", function (event) {
            if (event.key === "Escape") {
                closeSidebar();
            }
        });

        window.addEventListener("resize", function () {
            if (window.innerWidth > 900) {
                closeSidebar();
            }
        });
    }

    var dayNames = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
    var dateInputs = document.querySelectorAll("input[data-day-target]");

    function syncDayFromDate(dateInput) {
        var targetId = dateInput.getAttribute("data-day-target");
        var dayInput = document.getElementById(targetId);
        if (!dayInput) {
            return;
        }
        var rawDate = dateInput.value.trim();
        if (rawDate === "") {
            dayInput.value = "";
            return;
        }
        var parsedDate = new Date(rawDate + "T00:00:00");
        if (isNaN(parsedDate.getTime())) {
            dayInput.value = "";
            return;
        }
        dayInput.value = dayNames[parsedDate.getDay()];
    }

    for (var j = 0; j < dateInputs.length; j++) {
        (function (input) {
            if (input.value.trim() !== "") {
                syncDayFromDate(input);
            }
            input.addEventListener("change", function () {
                syncDayFromDate(input);
            });
            input.addEventListener("input", function () {
                syncDayFromDate(input);
            });
        })(dateInputs[j]);
    }
});
