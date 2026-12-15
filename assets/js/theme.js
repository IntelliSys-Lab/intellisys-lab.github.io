// Has to be in the head tag, otherwise a flicker effect will occur.
// Uses the visitor's saved choice ("light" or "dark") if they have toggled the
// theme; otherwise follows the operating-system setting. Nothing is saved until
// the visitor toggles (see dark_mode.js), so the system setting keeps applying.
let initTheme = (theme) => {
  if (theme !== 'light' && theme !== 'dark') {
    const userPref = window.matchMedia;
    theme = userPref && userPref('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  }
  document.documentElement.setAttribute('data-theme', theme);
}

initTheme(localStorage.getItem("theme"));
