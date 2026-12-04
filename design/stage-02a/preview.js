(() => {
  const artboards = [...document.querySelectorAll("[data-artboard]")];
  const tabs = [...document.querySelectorAll("[data-screen]")];
  const title = document.getElementById("current-title");
  const index = document.getElementById("current-index");
  const footer = document.getElementById("footer-screen");

  document.querySelectorAll("[data-icon]").forEach((node) => {
    const name = node.dataset.icon;
    const markup = window.DesktopPetIcons?.[name];
    if (markup) node.innerHTML = markup;
    node.setAttribute("aria-hidden", "true");
  });

  const showScreen = (screenName, updateAddress = true) => {
    const tab = tabs.find((candidate) => candidate.dataset.screen === screenName) ?? tabs[0];
    if (!tab) return;
    const selected = tab.dataset.screen;

    tabs.forEach((candidate) => {
      const active = candidate === tab;
      candidate.classList.toggle("is-active", active);
      candidate.setAttribute("aria-pressed", String(active));
    });
    artboards.forEach((artboard) => {
      const active = artboard.dataset.artboard === selected;
      artboard.hidden = !active;
      artboard.classList.toggle("is-current", active);
    });

    if (title) title.textContent = tab.dataset.title;
    if (index) index.textContent = tab.dataset.index;
    if (footer) footer.textContent = `${tab.dataset.index} · ${tab.dataset.title} 시안`;
    if (updateAddress) {
      const next = new URL(window.location.href);
      next.searchParams.set("screen", selected);
      window.history.replaceState({}, "", next);
    }
  };

  tabs.forEach((tab, position) => {
    tab.addEventListener("click", () => showScreen(tab.dataset.screen));
    tab.addEventListener("keydown", (event) => {
      if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
      event.preventDefault();
      const step = event.key === "ArrowDown" ? 1 : -1;
      const next = tabs[(position + step + tabs.length) % tabs.length];
      next.focus();
      showScreen(next.dataset.screen);
    });
  });

  const query = new URLSearchParams(window.location.search);
  if (query.get("export") === "1") document.body.classList.add("export-mode");
  showScreen(query.get("screen"), false);
})();
