// Wires the navbar light/dark button to the theme logic in theme.js.
$(document).ready(function() {
    const mode_toggle = document.getElementById("light-toggle");
    if (!mode_toggle || !window.siteTheme) return;

    mode_toggle.addEventListener("click", function() {
        window.siteTheme.toggle();
    });
});
