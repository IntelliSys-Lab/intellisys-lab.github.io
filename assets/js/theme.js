// Has to be in the head tag, otherwise a flicker effect will occur.
//
// The site follows the operating system's light/dark setting, and switches
// live when that setting changes while a page is open (for example macOS
// "Auto" appearance at sunset). Clicking the toggle (dark_mode.js) overrides
// the system setting. The override is saved, and it ends when the system
// switches to the same mode or when the visitor toggles back; from then on the
// site follows the system again.
(function () {
  const root = document.documentElement;
  const query = window.matchMedia ? window.matchMedia('(prefers-color-scheme: dark)') : null;

  // localStorage throws when the browser blocks site storage.
  const store = {
    get: () => { try { return localStorage.getItem('theme'); } catch (e) { return null; } },
    set: (theme) => { try { localStorage.setItem('theme', theme); } catch (e) {} },
    clear: () => { try { localStorage.removeItem('theme'); } catch (e) {} },
  };

  const systemTheme = () => (query && query.matches ? 'dark' : 'light');

  // The visitor's override, or null when the site should follow the system.
  // An override that matches the system setting is no longer one, and older
  // versions of this script could save "null", so both are cleared here.
  const override = () => {
    const theme = store.get();
    if (theme === 'light' || theme === 'dark') {
      if (theme !== systemTheme()) return theme;
    }
    if (theme !== null) store.clear();
    return null;
  };

  const apply = (animate) => {
    if (animate) {
      root.classList.add('transition');
      window.setTimeout(() => root.classList.remove('transition'), 500);
    }
    root.setAttribute('data-theme', override() || systemTheme());
  };

  apply(false);

  if (query) {
    const onSystemChange = () => apply(true);
    if (query.addEventListener) query.addEventListener('change', onSystemChange);
    else if (query.addListener) query.addListener(onSystemChange); // Safari < 14
  }

  window.siteTheme = {
    // Switch to the other mode. Switching to the system's own mode drops the
    // override, so the site goes back to following the system.
    toggle: () => {
      const next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
      if (next === systemTheme()) store.clear(); else store.set(next);
      apply(true);
    },
  };
})();
