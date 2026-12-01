document.addEventListener("submit", function (event) {
    const form = event.target;

    if (form.dataset.confirm && !window.confirm(form.dataset.confirm)) {
        event.preventDefault();
    }
});

document.addEventListener("click", function (event) {
    const button = event.target.closest("[data-print-invoice]");

    if (button) {
        window.print();
    }
});
