document.addEventListener("DOMContentLoaded", function () {
    var buttons = document.querySelectorAll(".practice-button");

    buttons.forEach(function (button) {
        button.addEventListener("click", function () {
            var card = button.closest(".practice");
            card.classList.toggle("done");

            if (card.classList.contains("done")) {
                button.textContent = "Выполнено ✓";
            } else {
                button.textContent = "Выполнено";
            }
        });
    });
});
